"""SQLite persistence for campaigns (一次推广 = 多账号 + 同一份内容模板)."""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from typing import Any

from web_api.services.job_db import DB_PATH, _connect

_LOCK = threading.Lock()


def init_db() -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS campaigns (
                    id TEXT PRIMARY KEY,
                    platform TEXT NOT NULL,
                    action TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT,
                    payload TEXT NOT NULL,
                    accounts TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_campaigns_created ON campaigns(created_at DESC)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_campaigns_platform ON campaigns(platform)"
            )
            conn.commit()
        finally:
            conn.close()


def _row_to_campaign(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "platform": row["platform"],
        "action": row["action"],
        "title": row["title"],
        "description": row["description"] or "",
        "payload": json.loads(row["payload"] or "{}"),
        "accounts": json.loads(row["accounts"] or "[]"),
        "status": row["status"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_campaign(
    *,
    platform: str,
    action: str,
    title: str,
    description: str,
    payload: dict[str, Any],
    accounts: list[str],
) -> dict[str, Any]:
    campaign_id = uuid.uuid4().hex
    ts = now_iso()
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO campaigns
                    (id, platform, action, title, description, payload, accounts, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'queued', ?, ?)
                """,
                (
                    campaign_id,
                    platform,
                    action,
                    title,
                    description,
                    json.dumps(payload, ensure_ascii=False),
                    json.dumps(accounts, ensure_ascii=False),
                    ts,
                    ts,
                ),
            )
            conn.commit()
        finally:
            conn.close()
    return {
        "id": campaign_id,
        "platform": platform,
        "action": action,
        "title": title,
        "description": description,
        "payload": payload,
        "accounts": accounts,
        "status": "queued",
        "created_at": ts,
        "updated_at": ts,
    }


def get_campaign(campaign_id: str) -> dict[str, Any] | None:
    with _LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM campaigns WHERE id = ?", (campaign_id,)).fetchone()
        finally:
            conn.close()
    return _row_to_campaign(row) if row else None


def list_campaigns(
    platform: str | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if platform:
        clauses.append("platform = ?")
        params.append(platform)
    if status:
        clauses.append("status = ?")
        params.append(status)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.extend([limit, offset])
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute(
                f"SELECT * FROM campaigns {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
                tuple(params),
            ).fetchall()
        finally:
            conn.close()
    return [_row_to_campaign(row) for row in rows]


def delete_campaign(campaign_id: str) -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.execute("DELETE FROM campaigns WHERE id = ?", (campaign_id,))
            conn.commit()
        finally:
            conn.close()


def update_status(campaign_id: str, status: str, *, bump: bool = False) -> None:
    with _LOCK:
        conn = _connect()
        try:
            if bump:
                conn.execute(
                    "UPDATE campaigns SET status = ?, updated_at = ? WHERE id = ?",
                    (status, now_iso(), campaign_id),
                )
            else:
                conn.execute("UPDATE campaigns SET status = ? WHERE id = ?", (status, campaign_id))
            conn.commit()
        finally:
            conn.close()
