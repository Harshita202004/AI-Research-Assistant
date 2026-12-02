import json
import logging
import re
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.config import get_settings
from app.database import connection, init_db, now_iso
from app.services.llm import GeminiRequestError, LLMConfigurationError
from app.services.agent import build_report
from app.services.pdf_processor import PDFProcessingError, extract_chunks, sha256_bytes
from app.services.rag import ask as rag_ask, compare as rag_compare, research_gaps as rag_gaps, summarize as rag_summarize
from app.services.vector_store import add_chunks, delete_document
from app.services.embedding_limits import embedding_usage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("research-assistant")
app = FastAPI(title="AI Research Assistant API", version="1.0.0", description="RAG API for uploaded research papers")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.on_event("startup")
def startup():
    init_db()


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    session_id: str | None = None
    document_ids: list[str] | None = None


class DocumentRequest(BaseModel):
    document_id: str


class CompareRequest(BaseModel):
    document_ids: list[str] = Field(min_length=2, max_length=10)


class GapsRequest(BaseModel):
    document_ids: list[str] = Field(min_length=1, max_length=10)


class AgentReportRequest(BaseModel):
    document_ids: list[str] = Field(min_length=1, max_length=5)


def _safe_filename(filename: str) -> str:
    base = Path(filename or "paper.pdf").name
    clean = re.sub(r"[^\w.() -]", "_", base).strip(" .")
    return (clean or "paper.pdf")[:180]


def _ready_ids(ids: list[str]) -> list[str]:
    if not ids:
        return []
    marks = ",".join("?" for _ in ids)
    with connection() as conn:
        rows = conn.execute(f"SELECT id FROM documents WHERE status='ready' AND id IN ({marks})", ids).fetchall()
    found = {row[0] for row in rows}
    if found != set(ids):
        raise HTTPException(404, "One or more selected documents are missing or not ready.")
    return ids


@app.get("/health")
def health():
    settings = get_settings()
    return {"status": "ok", "gemini_configured": bool(settings.gemini_api_key), "generation_model": settings.gemini_model, "embedding_model": settings.gemini_embedding_model}


@app.get("/usage/embeddings")
def embedding_usage_status():
    return embedding_usage()


@app.post("/upload")
async def upload(files: list[UploadFile] = File(...)):
    if not files:
        raise HTTPException(400, "Choose at least one PDF.")
    if len(files) > 10:
        raise HTTPException(413, "Upload up to 10 PDFs per request.")
    results = []
    settings = get_settings()
    max_size = settings.max_upload_mb * 1024 * 1024
    for file in files:
        filename = _safe_filename(file.filename or "paper.pdf")
        content = await file.read(max_size + 1)
        await file.close()
        received_bytes = len(content)
        if len(content) > max_size:
            results.append({"filename": filename, "status": "rejected", "received_bytes": received_bytes, "error": f"File exceeds {settings.max_upload_mb} MB."})
            continue
        if received_bytes == 0:
            results.append({"filename": filename, "status": "rejected", "received_bytes": 0, "error": "The API received an empty file (0 bytes). Re-select the PDF and retry."})
            continue
        if not filename.lower().endswith(".pdf") or not content.startswith(b"%PDF-"):
            results.append({"filename": filename, "status": "rejected", "received_bytes": received_bytes, "error": "Only valid PDF files are accepted; the received bytes do not start with the PDF signature."})
            continue
        logger.info("Received PDF %s (%d bytes)", filename, received_bytes)
        digest = sha256_bytes(content)
        retry_id = None
        with connection() as conn:
            prior = conn.execute("SELECT id, status FROM documents WHERE sha256=?", (digest,)).fetchone()
            if prior and prior["status"] == "ready":
                results.append({"document_id": prior["id"], "filename": filename, "status": "duplicate", "existing_status": prior["status"], "received_bytes": received_bytes})
                continue
            if prior:
                doc_id = retry_id = prior["id"]
            else:
                doc_id = str(uuid.uuid4())
            target = settings.uploads_dir / f"{doc_id}.pdf"
            target.write_bytes(content)
            if retry_id:
                conn.execute("UPDATE documents SET filename=?,stored_path=?,file_size_bytes=?,status='processing',error=NULL WHERE id=?", (filename, str(target), received_bytes, doc_id))
            else:
                conn.execute("INSERT INTO documents(id,filename,stored_path,sha256,file_size_bytes,status,created_at) VALUES(?,?,?,?,?,?,?)", (doc_id, filename, str(target), digest, received_bytes, "processing", now_iso()))
        try:
            pages, chunks, pdf_metadata = extract_chunks(target, filename, doc_id)
            if not chunks:
                raise PDFProcessingError("No selectable text was found. Scanned PDFs need OCR before they can be searched.")
            logger.info("Extracted %d pages into %d chunks for %s", pages, len(chunks), doc_id)
            logger.info("Extracted text; embedding %d chunks in batches for %s", len(chunks), doc_id)
            vector_result = add_chunks(doc_id, chunks)
            if len(chunks) != (vector_result["stored"] + vector_result["reused"]):
                raise RuntimeError("ChromaDB did not confirm all document chunks; document remains unindexed.")
            logger.info("ChromaDB confirmed %d chunks (%d reused) for %s", len(chunks), vector_result["reused"], doc_id)
            with connection() as conn:
                conn.execute("UPDATE documents SET status='ready',page_count=?,error=NULL WHERE id=?", (pages, doc_id))
                conn.execute("""INSERT OR REPLACE INTO document_metadata
                    (document_id,title,author,subject,keywords,creator,producer,creation_date,modified_date,pdf_format)
                    VALUES(?,?,?,?,?,?,?,?,?,?)""", (doc_id, pdf_metadata.get("title"), pdf_metadata.get("author"), pdf_metadata.get("subject"), pdf_metadata.get("keywords"), pdf_metadata.get("creator"), pdf_metadata.get("producer"), pdf_metadata.get("creation_date"), pdf_metadata.get("modified_date"), pdf_metadata.get("pdf_format")))
            results.append({"document_id": doc_id, "filename": filename, "status": "ready", "received_bytes": received_bytes, "page_count": pages, "chunk_count": len(chunks), "embedded_chunks": vector_result["stored"], "reused_chunks": vector_result["reused"], "metadata": pdf_metadata})
        except LLMConfigurationError as exc:
            logger.warning("Document indexing requires Gemini configuration: %s", exc)
            with connection() as conn:
                conn.execute("UPDATE documents SET status='error',error=? WHERE id=?", (str(exc), doc_id))
            results.append({"document_id": doc_id, "filename": filename, "status": "error", "received_bytes": received_bytes, "error": str(exc)})
        except GeminiRequestError as exc:
            logger.warning("Gemini indexing failed for %s: %s", doc_id, exc)
            with connection() as conn:
                conn.execute("UPDATE documents SET status='error',error=? WHERE id=?", (str(exc), doc_id))
            results.append({"document_id": doc_id, "filename": filename, "status": "error", "received_bytes": received_bytes, "error": str(exc)})
        except PDFProcessingError as exc:
            logger.warning("PDF processing failed for %s: %s", doc_id, exc)
            with connection() as conn:
                conn.execute("UPDATE documents SET status='error',error=? WHERE id=?", (str(exc), doc_id))
            results.append({"document_id": doc_id, "filename": filename, "status": "error", "received_bytes": received_bytes, "error": str(exc)})
        except Exception as exc:
            logger.exception("Failed to process uploaded document %s", doc_id)
            safe_error = str(exc).replace(settings.gemini_api_key, "[redacted]")[:500] if settings.gemini_api_key else str(exc)[:500]
            with connection() as conn:
                conn.execute("UPDATE documents SET status='error',error=? WHERE id=?", (safe_error, doc_id))
            results.append({"document_id": doc_id, "filename": filename, "status": "error", "received_bytes": received_bytes, "error": safe_error or "Document processing failed; see backend logs for details."})
    return {"results": results}


@app.get("/documents")
def documents():
    with connection() as conn:
        rows = conn.execute("""SELECT d.id,d.filename,d.page_count,d.file_size_bytes,d.status,d.error,d.created_at,
            m.title,m.author,m.subject,m.keywords,m.creator,m.producer,m.creation_date,m.modified_date,m.pdf_format
            FROM documents d LEFT JOIN document_metadata m ON m.document_id=d.id
            ORDER BY d.created_at DESC""").fetchall()
    return {"documents": [dict(row) for row in rows]}


@app.delete("/documents/{document_id}")
def remove_document(document_id: str):
    with connection() as conn:
        row = conn.execute("SELECT stored_path FROM documents WHERE id=?", (document_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Document not found.")
    try:
        delete_document(document_id)
    except Exception as exc:
        logger.exception("Vector deletion failed for %s", document_id)
        raise HTTPException(500, "Could not remove document vectors.") from exc
    with connection() as conn:
        conn.execute("DELETE FROM documents WHERE id=?", (document_id,))
    Path(row["stored_path"]).unlink(missing_ok=True)
    return {"deleted": True, "document_id": document_id}


@app.get("/documents/{document_id}/file")
def document_file(document_id: str):
    with connection() as conn:
        row = conn.execute("SELECT filename,stored_path FROM documents WHERE id=?", (document_id,)).fetchone()
    if not row or not Path(row["stored_path"]).is_file():
        raise HTTPException(404, "Document file not found.")
    return FileResponse(row["stored_path"], media_type="application/pdf", filename=row["filename"], content_disposition_type="inline")


@app.post("/ask")
def ask(payload: AskRequest):
    ids = _ready_ids(payload.document_ids) if payload.document_ids else None
    try:
        return rag_ask(payload.question, payload.session_id, ids)
    except LLMConfigurationError as exc:
        raise HTTPException(503, str(exc)) from exc
    except GeminiRequestError as exc:
        raise HTTPException(502, str(exc)) from exc
    except Exception as exc:
        logger.exception("Question answering failed")
        raise HTTPException(502, "The AI service could not complete the request.") from exc


@app.post("/summarize")
def summarize(payload: DocumentRequest):
    _ready_ids([payload.document_id])
    try:
        return rag_summarize(payload.document_id)
    except LLMConfigurationError as exc:
        raise HTTPException(503, str(exc)) from exc
    except GeminiRequestError as exc:
        raise HTTPException(502, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        logger.exception("Summarization failed")
        raise HTTPException(502, "The AI service could not complete the request.") from exc


@app.post("/compare")
def compare(payload: CompareRequest):
    _ready_ids(payload.document_ids)
    try:
        return rag_compare(payload.document_ids)
    except LLMConfigurationError as exc:
        raise HTTPException(503, str(exc)) from exc
    except GeminiRequestError as exc:
        raise HTTPException(502, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        logger.exception("Paper comparison failed")
        raise HTTPException(502, "The AI service could not complete the request.") from exc


@app.post("/research-gaps")
def gaps(payload: GapsRequest):
    _ready_ids(payload.document_ids)
    try:
        return rag_gaps(payload.document_ids)
    except LLMConfigurationError as exc:
        raise HTTPException(503, str(exc)) from exc
    except GeminiRequestError as exc:
        raise HTTPException(502, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        logger.exception("Research gap analysis failed")
        raise HTTPException(502, "The AI service could not complete the request.") from exc


@app.post("/agent/report")
def agent_report(payload: AgentReportRequest):
    _ready_ids(payload.document_ids)
    try:
        return build_report(payload.document_ids)
    except LLMConfigurationError as exc:
        raise HTTPException(503, str(exc)) from exc
    except GeminiRequestError as exc:
        raise HTTPException(502, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        logger.exception("Research agent workflow failed")
        raise HTTPException(502, "The research workflow could not complete.") from exc


@app.get("/history")
def history():
    with connection() as conn:
        sessions = conn.execute("SELECT * FROM chat_sessions ORDER BY updated_at DESC").fetchall()
        output = []
        for session in sessions:
            msgs = conn.execute("SELECT role,content,sources_json,created_at FROM chat_messages WHERE session_id=? ORDER BY id", (session["id"],)).fetchall()
            output.append({**dict(session), "messages": [{**dict(msg), "sources": json.loads(msg["sources_json"])} for msg in msgs]})
    return {"sessions": output}


@app.delete("/history/{session_id}")
def delete_history(session_id: str):
    with connection() as conn:
        result = conn.execute("DELETE FROM chat_sessions WHERE id=?", (session_id,))
        if result.rowcount == 0:
            raise HTTPException(404, "Chat session not found.")
    return {"deleted": True, "session_id": session_id}
