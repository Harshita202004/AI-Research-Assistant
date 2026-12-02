"""Cross-process pacing and rolling Gemini embedding request budget."""
import sqlite3
import time

from app.config import get_settings


class EmbeddingBudgetExceeded(RuntimeError):
    pass


def reserve_embedding_request() -> None:
    """Reserve an API request slot, enforcing a conservative rolling 60s/24h cap."""
    settings = get_settings()
    rpm = max(1, settings.gemini_embedding_rpm)
    rpd = max(1, settings.gemini_embedding_rpd)
    interval = 60.0 / rpm
    db = sqlite3.connect(settings.sqlite_path, timeout=60, isolation_level=None)
    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS gemini_embedding_requests (requested_at REAL NOT NULL)")
        now = time.time()
        db.execute("DELETE FROM gemini_embedding_requests WHERE requested_at <= ?", (now - 86400,))
        recent = db.execute("SELECT COUNT(*) FROM gemini_embedding_requests WHERE requested_at > ?", (now - 86400,)).fetchone()[0]
        if recent >= rpd:
            db.execute("ROLLBACK")
            raise EmbeddingBudgetExceeded(f"Gemini embedding daily safety limit reached ({recent}/{rpd} requests in the last 24 hours). Retry after older requests expire.")
        latest = db.execute("SELECT MAX(requested_at) FROM gemini_embedding_requests").fetchone()[0]
        scheduled = max(now, (latest or now) + interval)
        db.execute("INSERT INTO gemini_embedding_requests(requested_at) VALUES(?)", (scheduled,))
        db.execute("COMMIT")
    except Exception:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    finally:
        db.close()
    delay = scheduled - time.time()
    if delay > 0:
        time.sleep(delay)


def embedding_usage() -> dict[str, int]:
    settings = get_settings()
    db = sqlite3.connect(settings.sqlite_path, timeout=30)
    try:
        now = time.time()
        try:
            count = db.execute("SELECT COUNT(*) FROM gemini_embedding_requests WHERE requested_at > ?", (now - 86400,)).fetchone()[0]
        except sqlite3.OperationalError:
            count = 0
        return {"requests_last_24h": count, "rpm_limit": settings.gemini_embedding_rpm, "rpd_limit": settings.gemini_embedding_rpd}
    finally:
        db.close()
