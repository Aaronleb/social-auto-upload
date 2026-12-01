"""SQLite persistence for publish jobs."""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any

from conf import BASE_DIR

DB_PATH = Path(BASE_DIR) / "db" / "web_jobs.db"
_LOCK = threading.Lock()


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    result TEXT,
                    error TEXT
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)"
            )
            # Only mark in-flight runs as failed; queued jobs are re-enqueued by JobStore.start()
            from datetime import datetime, timezone

            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                """
                UPDATE jobs
                SET status = 'failed',
                    error = COALESCE(NULLIF(error, ''), 'interrupted by server restart'),
                    updated_at = ?
                WHERE status = 'running'
                """,
                (now,),
            )
            conn.commit()
        finally:
            conn.close()


def _row_to_job(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "payload": json.loads(row["payload"] or "{}"),
        "result": json.loads(row["result"]) if row["result"] else None,
        "error": row["error"],
    }


def insert_job(job: dict[str, Any]) -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO jobs (id, status, created_at, updated_at, payload, result, error)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job["id"],
                    job["status"],
                    job["created_at"],
                    job["updated_at"],
                    json.dumps(job.get("payload") or {}, ensure_ascii=False),
                    json.dumps(job["result"], ensure_ascii=False) if job.get("result") is not None else None,
                    job.get("error"),
                ),
            )
            conn.commit()
        finally:
            conn.close()


def update_job(job_id: str, **fields: Any) -> None:
    _update_job(job_id, expected_statuses=None, **fields)


def update_job_if_status(job_id: str, expected_statuses: set[str] | list[str], **fields: Any) -> bool:
    """Atomically update only when current status is one of expected_statuses."""
    return _update_job(job_id, expected_statuses=set(expected_statuses), **fields)


def _update_job(
    job_id: str,
    *,
    expected_statuses: set[str] | None,
    **fields: Any,
) -> bool:
    if not fields:
        return False
    allowed = {"status", "updated_at", "payload", "result", "error"}
    cols: list[str] = []
    values: list[Any] = []
    for key, value in fields.items():
        if key not in allowed:
            continue
        cols.append(f"{key} = ?")
        if key in {"payload", "result"} and value is not None and not isinstance(value, str):
            values.append(json.dumps(value, ensure_ascii=False))
        else:
            values.append(value)
    if not cols:
        return False

    with _LOCK:
        conn = _connect()
        try:
            if expected_statuses:
                status_list = list(expected_statuses)
                placeholders = ",".join("?" for _ in status_list)
                values.extend(status_list)
                values.append(job_id)
                cur = conn.execute(
                    f"UPDATE jobs SET {', '.join(cols)} WHERE status IN ({placeholders}) AND id = ?",
                    values,
                )
            else:
                values.append(job_id)
                cur = conn.execute(f"UPDATE jobs SET {', '.join(cols)} WHERE id = ?", values)
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def get_job(job_id: str) -> dict[str, Any] | None:
    with _LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return _row_to_job(row) if row else None
        finally:
            conn.close()


def list_jobs(limit: int = 50, status: str | None = None) -> list[dict[str, Any]]:
    with _LOCK:
        conn = _connect()
        try:
            if status:
                rows = conn.execute(
                    "SELECT * FROM jobs WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                    (status, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [_row_to_job(row) for row in rows]
        finally:
            conn.close()


def list_queued_ids() -> list[str]:
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute(
                "SELECT id FROM jobs WHERE status = 'queued' ORDER BY created_at ASC"
            ).fetchall()
            return [row["id"] for row in rows]
        finally:
            conn.close()
