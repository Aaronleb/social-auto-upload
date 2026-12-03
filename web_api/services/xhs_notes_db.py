"""Local store for Xiaohongshu profile notes fetched with a logged-in cookie."""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from conf import BASE_DIR

DB_PATH = Path(BASE_DIR) / "db" / "web_xhs_notes.db"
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
                CREATE TABLE IF NOT EXISTS xhs_sources (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    viewer_account TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    profile_url TEXT NOT NULL,
                    author TEXT,
                    last_synced_at TEXT,
                    last_status TEXT,
                    last_message TEXT,
                    note_count INTEGER DEFAULT 0,
                    UNIQUE(viewer_account, user_id)
                );

                CREATE TABLE IF NOT EXISTS xhs_notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    viewer_account TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    author TEXT,
                    note_id TEXT NOT NULL,
                    title TEXT,
                    desc TEXT,
                    note_type TEXT,
                    cover_url TEXT,
                    note_url TEXT,
                    liked_count INTEGER DEFAULT 0,
                    collected_count INTEGER DEFAULT 0,
                    comment_count INTEGER DEFAULT 0,
                    posted_at TEXT,
                    synced_at TEXT NOT NULL,
                    UNIQUE(viewer_account, user_id, note_id)
                );

                CREATE INDEX IF NOT EXISTS idx_xhs_notes_user
                    ON xhs_notes(viewer_account, user_id, synced_at DESC);
                """
            )
            conn.commit()
        finally:
            conn.close()


def _source_row(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "viewer_account": row["viewer_account"],
        "user_id": row["user_id"],
        "profile_url": row["profile_url"],
        "author": row["author"] or "",
        "last_synced_at": row["last_synced_at"] or "",
        "last_status": row["last_status"] or "",
        "last_message": row["last_message"] or "",
        "note_count": int(row["note_count"] or 0),
    }


def _note_row(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "viewer_account": row["viewer_account"],
        "user_id": row["user_id"],
        "author": row["author"] or "",
        "note_id": row["note_id"],
        "title": row["title"] or "",
        "desc": row["desc"] or "",
        "note_type": row["note_type"] or "",
        "cover_url": row["cover_url"] or "",
        "note_url": row["note_url"] or "",
        "liked_count": int(row["liked_count"] or 0),
        "collected_count": int(row["collected_count"] or 0),
        "comment_count": int(row["comment_count"] or 0),
        "posted_at": row["posted_at"] or "",
        "synced_at": row["synced_at"],
    }


def upsert_notes(
    *,
    viewer_account: str,
    user_id: str,
    profile_url: str,
    notes: list[dict[str, Any]],
    status: str,
    message: str,
) -> tuple[int, int]:
    init_db()
    synced_at = _now()
    author = next((note.get("author") or "" for note in notes if note.get("author")), "")
    inserted = 0
    updated = 0
    with _LOCK:
        conn = connect()
        try:
            for note in notes:
                existing = conn.execute(
                    """
                    SELECT id FROM xhs_notes
                    WHERE viewer_account = ? AND user_id = ? AND note_id = ?
                    """,
                    (viewer_account, user_id, note["note_id"]),
                ).fetchone()
                values = (
                    note.get("author") or author,
                    note.get("title") or "",
                    note.get("desc") or "",
                    note.get("note_type") or "",
                    note.get("cover_url") or "",
                    note.get("note_url") or "",
                    int(note.get("liked_count") or 0),
                    int(note.get("collected_count") or 0),
                    int(note.get("comment_count") or 0),
                    note.get("posted_at") or "",
                    synced_at,
                    viewer_account,
                    user_id,
                    note["note_id"],
                )
                if existing:
                    conn.execute(
                        """
                        UPDATE xhs_notes SET
                            author = ?, title = ?, desc = ?, note_type = ?, cover_url = ?,
                            note_url = ?, liked_count = ?, collected_count = ?, comment_count = ?,
                            posted_at = ?, synced_at = ?
                        WHERE viewer_account = ? AND user_id = ? AND note_id = ?
                        """,
                        values,
                    )
                    updated += 1
                else:
                    conn.execute(
                        """
                        INSERT INTO xhs_notes (
                            author, title, desc, note_type, cover_url, note_url,
                            liked_count, collected_count, comment_count, posted_at, synced_at,
                            viewer_account, user_id, note_id
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        values,
                    )
                    inserted += 1
            total = conn.execute(
                "SELECT COUNT(*) AS c FROM xhs_notes WHERE viewer_account = ? AND user_id = ?",
                (viewer_account, user_id),
            ).fetchone()["c"]
            conn.execute(
                """
                INSERT INTO xhs_sources (
                    viewer_account, user_id, profile_url, author, last_synced_at,
                    last_status, last_message, note_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(viewer_account, user_id) DO UPDATE SET
                    profile_url = excluded.profile_url,
                    author = CASE WHEN excluded.author != '' THEN excluded.author ELSE xhs_sources.author END,
                    last_synced_at = excluded.last_synced_at,
                    last_status = excluded.last_status,
                    last_message = excluded.last_message,
                    note_count = excluded.note_count
                """,
                (viewer_account, user_id, profile_url, author, synced_at, status, message[:300], int(total)),
            )
            conn.commit()
        finally:
            conn.close()
    return inserted, updated


def list_sources(viewer_account: str | None = None) -> list[dict[str, Any]]:
    init_db()
    sql = "SELECT * FROM xhs_sources"
    params: tuple[Any, ...] = ()
    if viewer_account:
        sql += " WHERE viewer_account = ?"
        params = (viewer_account,)
    sql += " ORDER BY last_synced_at DESC, id DESC"
    with _LOCK:
        conn = connect()
        try:
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()
    return [_source_row(row) for row in rows]


def list_notes(
    *,
    viewer_account: str | None = None,
    user_id: str | None = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    init_db()
    clauses: list[str] = []
    params: list[Any] = []
    if viewer_account:
        clauses.append("viewer_account = ?")
        params.append(viewer_account)
    if user_id:
        clauses.append("user_id = ?")
        params.append(user_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    sql = f"""
        SELECT * FROM xhs_notes
        {where}
        ORDER BY liked_count DESC, synced_at DESC, id DESC
        LIMIT ?
    """
    with _LOCK:
        conn = connect()
        try:
            rows = conn.execute(sql, tuple(params)).fetchall()
        finally:
            conn.close()
    return [_note_row(row) for row in rows]


def delete_source(viewer_account: str, user_id: str) -> bool:
    init_db()
    with _LOCK:
        conn = connect()
        try:
            cur = conn.execute(
                "DELETE FROM xhs_sources WHERE viewer_account = ? AND user_id = ?",
                (viewer_account, user_id),
            )
            conn.execute(
                "DELETE FROM xhs_notes WHERE viewer_account = ? AND user_id = ?",
                (viewer_account, user_id),
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()
