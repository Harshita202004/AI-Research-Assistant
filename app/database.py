import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from app.config import get_settings


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS documents (
 id TEXT PRIMARY KEY, filename TEXT NOT NULL, stored_path TEXT NOT NULL,
 sha256 TEXT NOT NULL UNIQUE, page_count INTEGER NOT NULL DEFAULT 0,
 file_size_bytes INTEGER NOT NULL DEFAULT 0,
 status TEXT NOT NULL, error TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS document_metadata (
 document_id TEXT PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
 title TEXT, author TEXT, subject TEXT, keywords TEXT, creator TEXT, producer TEXT,
 creation_date TEXT, modified_date TEXT, pdf_format TEXT
);
CREATE TABLE IF NOT EXISTS chat_sessions (
 id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS chat_messages (
 id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
 role TEXT NOT NULL CHECK(role IN ('user','assistant')), content TEXT NOT NULL,
 sources_json TEXT NOT NULL DEFAULT '[]', created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messages_session ON chat_messages(session_id, id);
CREATE INDEX IF NOT EXISTS idx_documents_hash ON documents(sha256);
"""


@contextmanager
def connection():
    conn = sqlite3.connect(get_settings().sqlite_path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with connection() as conn:
        conn.executescript(SCHEMA)
        columns = {row[1] for row in conn.execute("PRAGMA table_info(documents)")}
        if "file_size_bytes" not in columns:
            conn.execute("ALTER TABLE documents ADD COLUMN file_size_bytes INTEGER NOT NULL DEFAULT 0")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
