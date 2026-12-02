# AI Research Assistant

**Live Demo:** [https://research-assistant-ui-zkt8.onrender.com](https://research-assistant-ui-zkt8.onrender.com)

**AI Research Assistant** is a document-grounded research workspace for exploring papers, asking questions with page-level citations, generating structured summaries, comparing studies, and surfacing research gaps. It combines a responsive Streamlit interface, a FastAPI REST service, SQLite metadata, persistent Chroma vectors, PyMuPDF extraction, and Google Gemini embeddings and generation.

## Problem and approach

Research papers are long and difficult to compare consistently. This app indexes uploaded PDFs into overlapping page-level passages, retrieves the most relevant passages for a task, and asks Gemini to respond using only those excerpts. Retrieved filenames, page numbers, and passage text travel with responses so users can inspect the evidence.

## Features

- Multiple PDF uploads with PDF signature, file-size, and duplicate-content checks.
- Page-preserving text extraction and overlapping chunking.
- Semantic search across papers with Gemini embeddings and ChromaDB.
- RAG chat, structured paper summaries, paper comparisons, and research-gap analysis.
- Source snippets tied to the original PDF filename and page.
- SQLite chat sessions with message citations, revisit and delete controls.
- Bounded research report workflow that composes summarization, comparison, and gap-analysis tools.
- Responsive Streamlit workspace with a persistent light/dark theme, collapsible sidebar navigation, searchable paper library, and actual library/activity metrics.
- Theme preference persists in the `theme` URL parameter across refreshes and workspace navigation.
- Sequential multi-PDF processing, batched Gemini embeddings, rolling request pacing, exponential backoff, and reusable Chroma vectors.

The Streamlit interface uses a shared design-token palette for both themes. The single application theme switch is in the top navigation bar; the selected theme is stored in the URL so it survives refreshes and workspace navigation. The sidebar contains grouped workspace, AI tools, and history navigation and uses Streamlit's collapsible navigation drawer on narrow screens.

## Technology stack

Python 3.11+, Streamlit, FastAPI, Uvicorn, Google Gemini (`google-genai`), ChromaDB, SQLite, PyMuPDF, and LangChain text splitters. SQLite is managed with Python's built-in `sqlite3` module.

## Architecture

```text
Streamlit UI ── REST ──> FastAPI
                            ├── PDF processor (PyMuPDF + overlapping splitter)
                            ├── Gemini embeddings (batched, paced) ──> ChromaDB persistent collection
                            ├── Retriever ──> Gemini grounded generation
                            └── SQLite (documents, sessions, messages, citations, embedding request ledger)
```

### RAG workflow

1. Validate PDF extension, signature, and size. SHA-256 prevents repeated processing of identical content.
2. Extract each page independently; split its text into overlapping passages while retaining filename, page, and chunk metadata.
3. Embed passages with Gemini and store vectors and metadata in ChromaDB.
4. Embed the user's question and retrieve the closest matching passages across ready documents.
5. Provide excerpts and numbered source labels to Gemini with an instruction to answer only from evidence.
6. Return the answer with matching source passage metadata, and persist the question, response, and source references in SQLite.

## Project structure

```text
app/
  config.py                 environment-backed settings
  database.py               SQLite schema and connection helper
  main.py                   REST routes and request validation
  services/
    agent.py                bounded report workflow
    embedding_limits.py     rolling Gemini embedding request budget and pacing
    llm.py                  Gemini embeddings and generation
    pdf_processor.py        PDF extraction and chunking
    rag.py                  retrieval, chat, summaries, comparisons, gaps
    vector_store.py         Chroma persistence and semantic search
streamlit_app.py            responsive Streamlit interface and theme design system
render.yaml                 separate Render API and UI services
```

## Local installation

1. Install Python 3.11 or newer.
2. Create and activate a virtual environment.
3. Install dependencies and set your Gemini key:

```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env   # Windows; use cp on macOS/Linux
```

Set `GEMINI_API_KEY` in `.env`. The key is used by the backend only and is never returned by the API or sent to the browser.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `GEMINI_API_KEY` | empty | Required key for Gemini embeddings and generation |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Gemini generation model |
| `GEMINI_EMBEDDING_MODEL` | `gemini-embedding-001` | Gemini embedding model |
| `GEMINI_EMBEDDING_BATCH_SIZE` | `50` | Text passages per Gemini embedding request (maximum 100) |
| `GEMINI_EMBEDDING_RPM` | `90` | Conservative shared request pace; stays under a 100 RPM provider limit |
| `GEMINI_EMBEDDING_RPD` | `1000` | Maximum embedding requests allowed in a rolling 24-hour window |
| `DATA_DIR` | `./data` | Persistent directory for SQLite, Chroma, and uploaded PDFs |
| `MAX_UPLOAD_MB` | `30` | Maximum size for each PDF |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `150` | Passage split size and overlap |
| `TOP_K` | `6` | Default number of passages retrieved for chat |
| `API_BASE_URL` | `http://127.0.0.1:8001` | FastAPI address used by Streamlit |

Scanned PDFs without selectable text are reported with an actionable error; OCR is not included in this version.

## Run locally

Start the API in one terminal:

```bash
uvicorn app.main:app --reload --port 8001
```

Start the UI in another terminal:

```bash
streamlit run streamlit_app.py --server.port 8502
```

Open `http://localhost:8502`. FastAPI's interactive endpoint docs are at `http://localhost:8001/docs`.

## REST API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/upload` | Upload one or more PDFs (`files` multipart field) |
| `GET` | `/usage/embeddings` | Read embedding requests used in the last 24 hours and configured safety limits |
| `GET` | `/documents` | List documents and processing states |
| `DELETE` | `/documents/{document_id}` | Remove a PDF, its vector chunks, and metadata |
| `GET` | `/documents/{document_id}/file` | View the stored PDF; page fragments can target cited pages |
| `POST` | `/ask` | Ask a question; optional `session_id` and `document_ids` |
| `POST` | `/summarize` | Summarize one `document_id` |
| `POST` | `/compare` | Compare two to ten `document_ids` |
| `POST` | `/research-gaps` | Analyze one to ten `document_ids` |
| `POST` | `/agent/report` | Run the bounded report workflow over one to five papers |
| `GET` | `/history` | List sessions, messages, and source references |
| `DELETE` | `/history/{session_id}` | Delete a chat and its messages |
| `GET` | `/health` | Service health check |

Responses use JSON. Invalid input returns 4xx; missing Gemini configuration returns 503; AI provider failures return 502. See the OpenAPI docs for schemas and example payloads.

## Render deployment

`render.yaml` defines separate API and Streamlit web services. Create the services from the blueprint, then set `GEMINI_API_KEY` in the API service's environment. The API mounts a persistent disk at `/var/data`, which contains the SQLite database, Chroma collection, and uploaded PDFs. The frontend receives the API private host through `API_BASE_URL`.

The blueprint uses Render Starter services and a 10 GB persistent disk; adjust the plan and disk size to your expected use. Keep the disk attached to the API service. For an AWS deployment, place `DATA_DIR` on durable storage or migrate PDFs to S3 and use a durable vector/database service while retaining the same service boundaries.

## Testing and verification

Run the API and UI, then use the checklist below. A live Gemini key is needed to verify embedding and generation calls end to end.

- Upload one and multiple PDFs, then confirm filenames, page counts, and ready states.
- Upload the same PDF again and verify it is recognized as a duplicate.
- Upload an invalid or corrupted file and confirm a per-file error without crashing the API.
- Ask a question answered by the papers and inspect cited filename, page, and passage.
- Ask about absent information and confirm the response says it was not found.
- Generate a summary, compare two papers, and identify gaps; inspect source evidence.
- Delete a document and confirm it disappears from the library and retrieval results.
- Ask multiple questions, revisit the chat from history, and delete the session.
- Check the UI at narrow mobile widths in portrait and landscape; Streamlit's sidebar collapses behind its menu control.
- Stop and restart the API and verify data remains available when `DATA_DIR` is persistent.

## Future enhancements

- OCR for scanned papers and richer table extraction.
- Streaming answers, PDF page preview links, and per-document access controls.
- Automated integration tests with mocked Gemini calls and a broader mobile browser matrix.
- S3-backed uploads and managed storage options for larger AWS deployments.
