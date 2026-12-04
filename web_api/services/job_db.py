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
                    error TEXT,
                    campaign_id TEXT,
                    lease_owner TEXT,
                    lease_expires_at TEXT
                )
                """
            )
            # 老库补列（幂等）
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(jobs)")}
            if "campaign_id" not in cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN campaign_id TEXT")
            if "lease_owner" not in cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN lease_owner TEXT")
            if "lease_expires_at" not in cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN lease_expires_at TEXT")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_jobs_campaign ON jobs(campaign_id)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)"
            )
            from datetime import datetime, timezone

            from web_api.services.execution import is_remote

            now = datetime.now(timezone.utc).isoformat()
            if is_remote():
                # Remote leases: expired → re-queue; unexpired keep running for the worker.
                conn.execute(
                    """
                    UPDATE jobs
                    SET status = 'queued',
                        lease_owner = NULL,
                        lease_expires_at = NULL,
                        error = NULL,
                        updated_at = ?
                    WHERE status = 'running'
                      AND (lease_expires_at IS NULL OR lease_expires_at <= ?)
                    """,
                    (now, now),
                )
            else:
                # Local in-process worker: mark in-flight runs as failed on restart.
                conn.execute(
                    """
                    UPDATE jobs
                    SET status = 'failed',
                        error = COALESCE(NULLIF(error, ''), 'interrupted by server restart'),
                        lease_owner = NULL,
                        lease_expires_at = NULL,
                        updated_at = ?
                    WHERE status = 'running'
                    """,
                    (now,),
                )
            conn.commit()
        finally:
            conn.close()


def _row_to_job(row: sqlite3.Row) -> dict[str, Any]:
    keys = row.keys()
    return {
        "id": row["id"],
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "payload": json.loads(row["payload"] or "{}"),
        "result": json.loads(row["result"]) if row["result"] else None,
        "error": row["error"],
        "campaign_id": row["campaign_id"] if "campaign_id" in keys else None,
        "lease_owner": row["lease_owner"] if "lease_owner" in keys else None,
        "lease_expires_at": row["lease_expires_at"] if "lease_expires_at" in keys else None,
    }


def insert_job(job: dict[str, Any]) -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO jobs
                    (id, status, created_at, updated_at, payload, result, error,
                     campaign_id, lease_owner, lease_expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job["id"],
                    job["status"],
                    job["created_at"],
                    job["updated_at"],
                    json.dumps(job.get("payload") or {}, ensure_ascii=False),
                    json.dumps(job["result"], ensure_ascii=False) if job.get("result") is not None else None,
                    job.get("error"),
                    job.get("campaign_id"),
                    job.get("lease_owner"),
                    job.get("lease_expires_at"),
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
    allowed = {
        "status",
        "updated_at",
        "payload",
        "result",
        "error",
        "lease_owner",
        "lease_expires_at",
    }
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


def reclaim_expired_leases(now_iso: str | None = None) -> int:
    """Return expired remote leases to the queue. Returns number of rows touched."""
    from datetime import datetime, timezone

    now = now_iso or datetime.now(timezone.utc).isoformat()
    with _LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                UPDATE jobs
                SET status = 'queued',
                    lease_owner = NULL,
                    lease_expires_at = NULL,
                    error = NULL,
                    updated_at = ?
                WHERE status = 'running'
                  AND lease_expires_at IS NOT NULL
                  AND lease_expires_at <= ?
                """,
                (now, now),
            )
            conn.commit()
            return int(cur.rowcount or 0)
        finally:
            conn.close()


def claim_next_queued(worker_id: str, lease_seconds: int) -> dict[str, Any] | None:
    """Atomically claim the oldest queued job for a remote worker."""
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    expires = (now + timedelta(seconds=lease_seconds)).isoformat()
    now_iso = now.isoformat()
    with _LOCK:
        conn = _connect()
        try:
            row = conn.execute(
                """
                SELECT id FROM jobs
                WHERE status = 'queued'
                ORDER BY created_at ASC
                LIMIT 1
                """
            ).fetchone()
            if not row:
                return None
            job_id = row["id"]
            cur = conn.execute(
                """
                UPDATE jobs
                SET status = 'running',
                    lease_owner = ?,
                    lease_expires_at = ?,
                    error = NULL,
                    updated_at = ?
                WHERE id = ? AND status = 'queued'
                """,
                (worker_id, expires, now_iso, job_id),
            )
            conn.commit()
            if cur.rowcount != 1:
                return None
            claimed = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return _row_to_job(claimed) if claimed else None
        finally:
            conn.close()


def refresh_lease(job_id: str, worker_id: str, lease_seconds: int) -> bool:
    from datetime import datetime, timedelta, timezone

    now = datetime.now(timezone.utc)
    expires = (now + timedelta(seconds=lease_seconds)).isoformat()
    with _LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                UPDATE jobs
                SET lease_expires_at = ?,
                    updated_at = ?
                WHERE id = ?
                  AND status = 'running'
                  AND lease_owner = ?
                """,
                (expires, now.isoformat(), job_id, worker_id),
            )
            conn.commit()
            return cur.rowcount == 1
        finally:
            conn.close()


def finish_leased_job(
    job_id: str,
    worker_id: str,
    *,
    status: str,
    result: Any = None,
    error: str | None = None,
) -> bool:
    from datetime import datetime, timezone

    if status not in {"success", "failed", "cancelled"}:
        raise ValueError("status must be success, failed, or cancelled")
    with _LOCK:
        conn = _connect()
        try:
            cur = conn.execute(
                """
                UPDATE jobs
                SET status = ?,
                    result = ?,
                    error = ?,
                    lease_owner = NULL,
                    lease_expires_at = NULL,
                    updated_at = ?
                WHERE id = ?
                  AND status = 'running'
                  AND lease_owner = ?
                """,
                (
                    status,
                    json.dumps(result, ensure_ascii=False) if result is not None else None,
                    error,
                    datetime.now(timezone.utc).isoformat(),
                    job_id,
                    worker_id,
                ),
            )
            conn.commit()
            return cur.rowcount == 1
        finally:
            conn.close()


def count_queued() -> int:
    with _LOCK:
        conn = _connect()
        try:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM jobs WHERE status = 'queued'"
            ).fetchone()
            return int(row["n"] if row else 0)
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


def list_jobs(
    limit: int = 50,
    status: str | None = None,
    platform: str | None = None,
    offset: int = 0,
    campaign_id: str | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if status:
        clauses.append("status = ?")
        params.append(status)
    if platform:
        clauses.append("json_extract(payload, '$.platform') = ?")
        params.append(platform)
    if campaign_id:
        clauses.append("campaign_id = ?")
        params.append(campaign_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.extend([limit, offset])
    sql = f"SELECT * FROM jobs {where} ORDER BY created_at DESC LIMIT ? OFFSET ?"
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute(sql, tuple(params)).fetchall()
            return [_row_to_job(row) for row in rows]
        finally:
            conn.close()


def status_map_by_campaign(campaign_ids: list[str] | None = None) -> dict[str, dict[str, int]]:
    """campaign_id → {status: count}，用于聚合计划进度。"""
    sql = (
        "SELECT campaign_id, status, COUNT(*) AS n FROM jobs "
        "WHERE campaign_id IS NOT NULL"
    )
    params: tuple[Any, ...] = ()
    if campaign_ids:
        placeholders = ",".join("?" for _ in campaign_ids)
        sql += f" AND campaign_id IN ({placeholders})"
        params = tuple(campaign_ids)
    sql += " GROUP BY campaign_id, status"
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()
    out: dict[str, dict[str, int]] = {}
    for row in rows:
        out.setdefault(row["campaign_id"], {})[row["status"]] = int(row["n"])
    return out


def job_stats(platform: str | None = None) -> dict[str, Any]:
    """按平台/状态聚合任务数，供渠道视图与汇总视图共用。"""
    params: list[Any] = []
    where = ""
    if platform:
        where = "WHERE json_extract(payload, '$.platform') = ?"
        params.append(platform)
    sql = (
        "SELECT COALESCE(json_extract(payload, '$.platform'), 'unknown') AS platform, "
        "status, COUNT(*) AS n FROM jobs "
        f"{where} GROUP BY platform, status"
    )
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute(sql, tuple(params)).fetchall()
        finally:
            conn.close()

    by_platform: dict[str, dict[str, Any]] = {}
    by_status: dict[str, int] = {}
    total = 0
    for row in rows:
        plat, st, n = row["platform"], row["status"], int(row["n"])
        total += n
        by_status[st] = by_status.get(st, 0) + n
        bucket = by_platform.setdefault(plat, {"total": 0, "by_status": {}})
        bucket["total"] += n
        bucket["by_status"][st] = bucket["by_status"].get(st, 0) + n
    return {"total": total, "by_status": by_status, "by_platform": by_platform}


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
