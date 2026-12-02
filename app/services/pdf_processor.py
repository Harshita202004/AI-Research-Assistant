import hashlib
import re
import uuid
from pathlib import Path

import fitz
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import get_settings


class PDFProcessingError(ValueError):
    pass


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def extract_chunks(path: Path, filename: str, document_id: str) -> tuple[int, list[dict], dict[str, str | None]]:
    try:
        pdf = fitz.open(path)
    except Exception as exc:
        raise PDFProcessingError("The file could not be opened as a PDF.") from exc
    if pdf.is_encrypted:
        pdf.close()
        raise PDFProcessingError("Password-protected PDFs are not supported.")
    info = pdf.metadata or {}
    metadata = {
        "title": info.get("title"),
        "author": info.get("author"),
        "subject": info.get("subject"),
        "keywords": info.get("keywords"),
        "creator": info.get("creator"),
        "producer": info.get("producer"),
        "creation_date": info.get("creationDate"),
        "modified_date": info.get("modDate"),
        "pdf_format": info.get("format"),
    }
    splitter = RecursiveCharacterTextSplitter(chunk_size=get_settings().chunk_size, chunk_overlap=get_settings().chunk_overlap, length_function=len, separators=["\n\n", "\n", ". ", " ", ""])
    chunks = []
    try:
        for page_idx, page in enumerate(pdf, start=1):
            text = re.sub(r"\s+", " ", page.get_text("text")).strip()
            if not text:
                continue
            for chunk_idx, content in enumerate(splitter.split_text(text)):
                if content.strip():
                    text = content.strip()
                    stable_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"research-assistant:{document_id}:{page_idx}:{chunk_idx}:{text}"))
                    chunks.append({"id": stable_id, "filename": filename, "page": page_idx, "chunk_index": chunk_idx, "text": text})
        return len(pdf), chunks, metadata
    finally:
        pdf.close()
