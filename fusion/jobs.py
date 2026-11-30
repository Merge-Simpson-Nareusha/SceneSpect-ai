"""Persistent single-worker job queue used by the Fusion HTTP service."""

import json
import os
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path


DATA_DIR = Path(os.environ.get("FUSION_DATA_DIR", "/data"))
JOBS_DIR = DATA_DIR / "jobs"
DB_PATH = DATA_DIR / "jobs.sqlite3"
RETENTION_DAYS = int(os.environ.get("FUSION_RETENTION_DAYS", "7"))


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA busy_timeout = 30000")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def initialize() -> None:
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("""
            CREATE TABLE IF NOT EXISTS analyses (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                filename TEXT NOT NULL,
                input_path TEXT NOT NULL,
                result_path TEXT NOT NULL,
                error_code TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        columns = {row[1] for row in db.execute("PRAGMA table_info(analyses)")}
        for name, ddl in (("external_id", "TEXT"),
                          ("callback_status", "TEXT NOT NULL DEFAULT 'none'"),
                          ("callback_attempts", "INTEGER NOT NULL DEFAULT 0"),
                          ("callback_next_at", "TEXT")):
            if name not in columns:
                db.execute(f"ALTER TABLE analyses ADD COLUMN {name} {ddl}")
        db.execute("CREATE TABLE IF NOT EXISTS service_state (key TEXT PRIMARY KEY, value TEXT NOT NULL)")


def add_job(job_id: str, filename: str, input_path: Path, result_path: Path,
            max_pending: int, external_id: str | None = None) -> None:
    stamp = now()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        count = db.execute(
            "SELECT COUNT(*) FROM analyses WHERE status IN ('queued', 'running')"
        ).fetchone()[0]
        if count >= max_pending:
            raise OverflowError("Analysis queue is full")
        db.execute(
            "INSERT INTO analyses (id, status, filename, input_path, result_path, "
            "created_at, updated_at, external_id) VALUES (?, 'queued', ?, ?, ?, ?, ?, ?)",
            (job_id, filename, str(input_path), str(result_path), stamp, stamp, external_id),
        )


def pending_count() -> int:
    with connect() as db:
        return db.execute(
            "SELECT COUNT(*) FROM analyses WHERE status IN ('queued', 'running')"
        ).fetchone()[0]


def get_job(job_id: str) -> dict | None:
    with connect() as db:
        row = db.execute("SELECT * FROM analyses WHERE id = ?", (job_id,)).fetchone()
        return dict(row) if row else None


def requeue_interrupted() -> None:
    """The deployment intentionally runs one worker, so interrupted work is safe to retry."""
    with connect() as db:
        db.execute(
            "UPDATE analyses SET status = 'queued', updated_at = ? WHERE status = 'running'",
            (now(),),
        )


def cleanup_expired(now: datetime | None = None) -> int:
    """Delete result files and records for terminal jobs older than retention."""
    if RETENTION_DAYS <= 0:
        raise ValueError("FUSION_RETENTION_DAYS must be positive")
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=RETENTION_DAYS)
    cutoff_text = cutoff.isoformat(timespec="seconds")
    with connect() as db:
        expired = db.execute(
            "SELECT id FROM analyses "
            "WHERE status IN ('succeeded', 'failed') AND updated_at < ? "
            "AND callback_status != 'pending'",
            (cutoff_text,),
        ).fetchall()

    deleted = 0
    for row in expired:
        try:
            shutil.rmtree(JOBS_DIR / row["id"])
        except FileNotFoundError:
            pass
        except OSError as exc:
            print(f"Could not remove expired analysis {row['id']}: {exc}", flush=True)
            continue
        with connect() as db:
            result = db.execute(
                "DELETE FROM analyses WHERE id = ? "
                "AND status IN ('succeeded', 'failed') AND updated_at < ?",
                (row["id"], cutoff_text),
            )
            deleted += result.rowcount
    return deleted


def mark_worker_heartbeat() -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO service_state VALUES ('worker_heartbeat', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (now(),),
        )


def worker_is_alive(max_age_seconds: int = 45) -> bool:
    with connect() as db:
        row = db.execute(
            "SELECT value FROM service_state WHERE key = 'worker_heartbeat'"
        ).fetchone()
    if not row:
        return False
    return (datetime.now(timezone.utc) - datetime.fromisoformat(row[0])).total_seconds() < max_age_seconds


def claim_next() -> dict | None:
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT * FROM analyses WHERE status = 'queued' ORDER BY created_at LIMIT 1"
        ).fetchone()
        if row:
            db.execute(
                "UPDATE analyses SET status = 'running', updated_at = ? WHERE id = ?",
                (now(), row["id"]),
            )
        db.commit()
        return dict(row) if row else None


def finish(job_id: str, status: str, error_code: str | None = None) -> None:
    stamp = now()
    pending = bool(os.environ.get("FUSION_RESULT_CALLBACK_URL"))
    with connect() as db:
        db.execute(
            "UPDATE analyses SET status = ?, error_code = ?, updated_at = ?, "
            "callback_status = ?, callback_next_at = ? WHERE id = ?",
            (status, error_code, stamp, "pending" if pending else "none",
             stamp if pending else None, job_id),
        )


def load_result(job: dict) -> dict:
    """Stored result with the sanitized filename; same object for pull and callback."""
    result = json.loads(Path(job["result_path"]).read_text(encoding="utf-8"))
    result["video"] = job["filename"]
    return result


def set_state(key: str, value: str) -> None:
    with connect() as db:
        db.execute(
            "INSERT INTO service_state VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))


def get_state(key: str) -> str | None:
    with connect() as db:
        row = db.execute("SELECT value FROM service_state WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None
