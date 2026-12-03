"""SQLite persistence for the independent post library (待发表帖子库)."""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from conf import BASE_DIR

DB_PATH = Path(BASE_DIR) / "db" / "web_posts.db"
_LOCK = threading.Lock()

STATUSES = ("draft", "publishing", "published", "partial")


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS posts (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    action TEXT NOT NULL,
                    title TEXT NOT NULL,
                    description TEXT,
                    tags TEXT NOT NULL,
                    content TEXT NOT NULL,
                    targets TEXT NOT NULL,
                    campaign_ids TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_posts_updated ON posts(updated_at DESC);
                CREATE INDEX IF NOT EXISTS idx_posts_status ON posts(status);
                """
            )
            conn.commit()
        finally:
            conn.close()


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")


def _row_to_post(row: sqlite3.Row) -> dict[str, Any]:
    content = json.loads(row["content"] or "{}")
    return {
        "id": row["id"],
        "status": row["status"],
        "action": row["action"],
        "title": row["title"],
        "description": row["description"] or "",
        "tags": json.loads(row["tags"] or "[]"),
        "content": content,
        "targets": json.loads(row["targets"] or "[]"),
        "campaign_ids": json.loads(row["campaign_ids"] or "[]"),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        # Flatten common content fields for API consumers
        "file_id": content.get("file_id"),
        "image_ids": content.get("image_ids") or [],
        "thumbnail_id": content.get("thumbnail_id"),
        "thumbnail_landscape_id": content.get("thumbnail_landscape_id"),
        "thumbnail_portrait_id": content.get("thumbnail_portrait_id"),
        "schedule": content.get("schedule"),
        "headless": bool(content.get("headless", True)),
        "debug": bool(content.get("debug", False)),
        "extras": content.get("extras") or {},
    }


def create_post(
    *,
    action: str,
    title: str,
    description: str,
    tags: list[str],
    content: dict[str, Any],
    targets: list[dict[str, Any]],
    status: str = "draft",
) -> dict[str, Any]:
    post_id = uuid.uuid4().hex
    ts = now_iso()
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO posts
                    (id, status, action, title, description, tags, content, targets, campaign_ids, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    post_id,
                    status,
                    action,
                    title,
                    description,
                    json.dumps(tags, ensure_ascii=False),
                    json.dumps(content, ensure_ascii=False),
                    json.dumps(targets, ensure_ascii=False),
                    "[]",
                    ts,
                    ts,
                ),
            )
            conn.commit()
        finally:
            conn.close()
    return get_post(post_id)  # type: ignore[return-value]


def update_post(post_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
    existing = get_post(post_id)
    if not existing:
        return None
    action = fields.get("action", existing["action"])
    title = fields.get("title", existing["title"])
    description = fields.get("description", existing["description"])
    tags = fields.get("tags", existing["tags"])
    content = fields.get("content", existing["content"])
    targets = fields.get("targets", existing["targets"])
    status = fields.get("status", existing["status"])
    campaign_ids = fields.get("campaign_ids", existing["campaign_ids"])
    ts = now_iso()
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                UPDATE posts SET
                    status=?, action=?, title=?, description=?, tags=?,
                    content=?, targets=?, campaign_ids=?, updated_at=?
                WHERE id=?
                """,
                (
                    status,
                    action,
                    title,
                    description,
                    json.dumps(tags, ensure_ascii=False),
                    json.dumps(content, ensure_ascii=False),
                    json.dumps(targets, ensure_ascii=False),
                    json.dumps(campaign_ids, ensure_ascii=False),
                    ts,
                    post_id,
                ),
            )
            conn.commit()
        finally:
            conn.close()
    return get_post(post_id)


def get_post(post_id: str) -> dict[str, Any] | None:
    with _LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM posts WHERE id=?", (post_id,)).fetchone()
        finally:
            conn.close()
    return _row_to_post(row) if row else None


def list_posts(
    *,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    args: list[Any] = []
    if status:
        clauses.append("status=?")
        args.append(status)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute(
                f"""
                SELECT * FROM posts
                {where}
                ORDER BY updated_at DESC, created_at DESC
                LIMIT ? OFFSET ?
                """,
                (*args, limit, offset),
            ).fetchall()
        finally:
            conn.close()
    return [_row_to_post(row) for row in rows]


def delete_post(post_id: str) -> bool:
    with _LOCK:
        conn = _connect()
        try:
            cur = conn.execute("DELETE FROM posts WHERE id=?", (post_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()
