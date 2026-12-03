"""Stored items collected from each platform's creator or profile page."""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from conf import BASE_DIR

DB_PATH = Path(BASE_DIR) / "db" / "web_capture.db"
_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    with _LOCK:
        conn = connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS capture_sources (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform TEXT NOT NULL,
                    viewer_account TEXT NOT NULL,
                    target_id TEXT NOT NULL,
                    profile_url TEXT NOT NULL,
                    author TEXT,
                    last_synced_at TEXT,
                    last_status TEXT,
                    last_message TEXT,
                    item_count INTEGER DEFAULT 0,
                    UNIQUE(platform, viewer_account, target_id)
                );

                CREATE TABLE IF NOT EXISTS capture_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform TEXT NOT NULL,
                    viewer_account TEXT NOT NULL,
                    target_id TEXT NOT NULL,
                    author TEXT,
                    item_id TEXT NOT NULL,
                    title TEXT,
                    desc TEXT,
                    item_type TEXT,
                    cover_url TEXT,
                    item_url TEXT,
                    liked_count INTEGER DEFAULT 0,
                    collected_count INTEGER DEFAULT 0,
                    comment_count INTEGER DEFAULT 0,
                    share_count INTEGER DEFAULT 0,
                    posted_at TEXT,
                    synced_at TEXT NOT NULL,
                    UNIQUE(platform, viewer_account, target_id, item_id)
                );

                CREATE INDEX IF NOT EXISTS idx_capture_items_lookup
                    ON capture_items(platform, viewer_account, target_id, synced_at DESC);
                """
            )
            columns = {row[1] for row in conn.execute("PRAGMA table_info(capture_items)")}
            if "share_count" not in columns:
                conn.execute("ALTER TABLE capture_items ADD COLUMN share_count INTEGER DEFAULT 0")
            conn.commit()
        finally:
            conn.close()


def _source(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "platform": row["platform"],
        "viewer_account": row["viewer_account"],
        "target_id": row["target_id"],
        "profile_url": row["profile_url"],
        "author": row["author"] or "",
        "last_synced_at": row["last_synced_at"] or "",
        "last_status": row["last_status"] or "",
        "last_message": row["last_message"] or "",
        "item_count": int(row["item_count"] or 0),
    }


def _item(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "platform": row["platform"],
        "viewer_account": row["viewer_account"],
        "target_id": row["target_id"],
        "author": row["author"] or "",
        "item_id": row["item_id"],
        "title": row["title"] or "",
        "desc": row["desc"] or "",
        "item_type": row["item_type"] or "",
        "cover_url": row["cover_url"] or "",
        "item_url": row["item_url"] or "",
        "liked_count": int(row["liked_count"] or 0),
        "collected_count": int(row["collected_count"] or 0),
        "comment_count": int(row["comment_count"] or 0),
        "share_count": int(row["share_count"] or 0) if "share_count" in row.keys() else 0,
        "posted_at": row["posted_at"] or "",
        "synced_at": row["synced_at"],
    }


def upsert_items(
    *,
    platform: str,
    viewer_account: str,
    target_id: str,
    profile_url: str,
    items: list[dict[str, Any]],
    status: str,
    message: str,
) -> tuple[int, int]:
    init_db()
    synced_at = _now()
    author = next((item.get("author") or "" for item in items if item.get("author")), "")
    inserted = 0
    updated = 0
    with _LOCK:
        conn = connect()
        try:
            for item in items:
                existing = conn.execute(
                    """
                    SELECT id FROM capture_items
                    WHERE platform = ? AND viewer_account = ? AND target_id = ? AND item_id = ?
                    """,
                    (platform, viewer_account, target_id, item["item_id"]),
                ).fetchone()
                values = (
                    item.get("author") or author,
                    item.get("title") or "",
                    item.get("desc") or "",
                    item.get("item_type") or "",
                    item.get("cover_url") or "",
                    item.get("item_url") or "",
                    int(item.get("liked_count") or 0),
                    int(item.get("collected_count") or 0),
                    int(item.get("comment_count") or 0),
                    int(item.get("share_count") or 0),
                    item.get("posted_at") or "",
                    synced_at,
                    platform,
                    viewer_account,
                    target_id,
                    item["item_id"],
                )
                if existing:
                    conn.execute(
                        """
                        UPDATE capture_items SET
                            author = ?, title = ?, desc = ?, item_type = ?, cover_url = ?,
                            item_url = ?, liked_count = ?, collected_count = ?, comment_count = ?,
                            share_count = ?, posted_at = ?, synced_at = ?
                        WHERE platform = ? AND viewer_account = ? AND target_id = ? AND item_id = ?
                        """,
                        values,
                    )
                    updated += 1
                else:
                    conn.execute(
                        """
                        INSERT INTO capture_items (
                            author, title, desc, item_type, cover_url, item_url,
                            liked_count, collected_count, comment_count, share_count, posted_at, synced_at,
                            platform, viewer_account, target_id, item_id
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        values,
                    )
                    inserted += 1
            total = conn.execute(
                """
                SELECT COUNT(*) AS c FROM capture_items
                WHERE platform = ? AND viewer_account = ? AND target_id = ?
                """,
                (platform, viewer_account, target_id),
            ).fetchone()["c"]
            conn.execute(
                """
                INSERT INTO capture_sources (
                    platform, viewer_account, target_id, profile_url, author,
                    last_synced_at, last_status, last_message, item_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(platform, viewer_account, target_id) DO UPDATE SET
                    profile_url = excluded.profile_url,
                    author = CASE WHEN excluded.author != '' THEN excluded.author ELSE capture_sources.author END,
                    last_synced_at = excluded.last_synced_at,
                    last_status = excluded.last_status,
                    last_message = excluded.last_message,
                    item_count = excluded.item_count
                """,
                (
                    platform,
                    viewer_account,
                    target_id,
                    profile_url,
                    author,
                    synced_at,
                    status,
                    message[:300],
                    int(total),
                ),
            )
            conn.commit()
        finally:
            conn.close()
    return inserted, updated


def list_sources(platform: str | None = None, viewer_account: str | None = None) -> list[dict[str, Any]]:
    init_db()
    clauses: list[str] = []
    params: list[Any] = []
    if platform:
        clauses.append("platform = ?")
        params.append(platform)
    if viewer_account:
        clauses.append("viewer_account = ?")
        params.append(viewer_account)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with _LOCK:
        conn = connect()
        try:
            rows = conn.execute(
                f"SELECT * FROM capture_sources {where} ORDER BY last_synced_at DESC, id DESC",
                tuple(params),
            ).fetchall()
        finally:
            conn.close()
    return [_source(row) for row in rows]


def list_items(
    *,
    platform: str | None = None,
    viewer_account: str | None = None,
    target_id: str | None = None,
    min_liked: int | None = None,
    posted_from: str = "",
    posted_to: str = "",
    limit: int = 100,
) -> list[dict[str, Any]]:
    init_db()
    clauses: list[str] = []
    params: list[Any] = []
    if platform:
        clauses.append("platform = ?")
        params.append(platform)
    if viewer_account:
        clauses.append("viewer_account = ?")
        params.append(viewer_account)
    if target_id:
        clauses.append("target_id = ?")
        params.append(target_id)
    if min_liked is not None:
        clauses.append("liked_count >= ?")
        params.append(min_liked)
    if posted_from:
        clauses.append("posted_at >= ?")
        params.append(posted_from)
    if posted_to:
        clauses.append("posted_at != ''")
        clauses.append("posted_at <= ?")
        params.append(posted_to)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    with _LOCK:
        conn = connect()
        try:
            rows = conn.execute(
                f"""
                SELECT * FROM capture_items
                {where}
                ORDER BY liked_count DESC, synced_at DESC, id DESC
                LIMIT ?
                """,
                tuple(params),
            ).fetchall()
        finally:
            conn.close()
    return [_item(row) for row in rows]


def delete_source(platform: str, viewer_account: str, target_id: str) -> bool:
    init_db()
    with _LOCK:
        conn = connect()
        try:
            cur = conn.execute(
                """
                DELETE FROM capture_sources
                WHERE platform = ? AND viewer_account = ? AND target_id = ?
                """,
                (platform, viewer_account, target_id),
            )
            conn.execute(
                """
                DELETE FROM capture_items
                WHERE platform = ? AND viewer_account = ? AND target_id = ?
                """,
                (platform, viewer_account, target_id),
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()
