"""Stored influencer (KOL) profiles per platform."""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from conf import BASE_DIR

DB_PATH = Path(BASE_DIR) / "db" / "web_kol.db"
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
                CREATE TABLE IF NOT EXISTS kol_accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    platform TEXT NOT NULL,
                    profile_key TEXT NOT NULL,
                    profile_url TEXT NOT NULL,
                    display_name TEXT NOT NULL,
                    avatar_url TEXT,
                    tags TEXT,
                    notes TEXT,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(platform, profile_key)
                );

                CREATE INDEX IF NOT EXISTS idx_kol_platform
                    ON kol_accounts(platform, enabled, updated_at DESC);
                """
            )
            conn.commit()
        finally:
            conn.close()


def _row(row: sqlite3.Row) -> dict[str, Any]:
    tags = (row["tags"] or "").strip()
    return {
        "id": int(row["id"]),
        "platform": row["platform"],
        "profile_key": row["profile_key"],
        "profile_url": row["profile_url"],
        "display_name": row["display_name"] or "",
        "avatar_url": row["avatar_url"] or "",
        "tags": [part for part in (t.strip() for t in tags.split(",")) if part] if tags else [],
        "notes": row["notes"] or "",
        "enabled": bool(row["enabled"]),
        "created_at": row["created_at"] or "",
        "updated_at": row["updated_at"] or "",
    }


def list_kols(
    *,
    platform: str | None = None,
    enabled: bool | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if platform:
        clauses.append("platform = ?")
        params.append(platform)
    if enabled is not None:
        clauses.append("enabled = ?")
        params.append(1 if enabled else 0)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with _LOCK:
        conn = connect()
        try:
            rows = conn.execute(
                f"""
                SELECT * FROM kol_accounts
                {where}
                ORDER BY enabled DESC, updated_at DESC, id DESC
                """,
                params,
            ).fetchall()
            return [_row(row) for row in rows]
        finally:
            conn.close()


def get_kol(kol_id: int) -> dict[str, Any] | None:
    with _LOCK:
        conn = connect()
        try:
            row = conn.execute("SELECT * FROM kol_accounts WHERE id = ?", (kol_id,)).fetchone()
            return _row(row) if row else None
        finally:
            conn.close()


def create_kol(
    *,
    platform: str,
    profile_key: str,
    profile_url: str,
    display_name: str,
    avatar_url: str = "",
    tags: str = "",
    notes: str = "",
    enabled: bool = True,
) -> dict[str, Any]:
    now = _now()
    with _LOCK:
        conn = connect()
        try:
            cur = conn.execute(
                """
                INSERT INTO kol_accounts (
                    platform, profile_key, profile_url, display_name,
                    avatar_url, tags, notes, enabled, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    platform,
                    profile_key,
                    profile_url,
                    display_name,
                    avatar_url or "",
                    tags or "",
                    notes or "",
                    1 if enabled else 0,
                    now,
                    now,
                ),
            )
            conn.commit()
            kol_id = int(cur.lastrowid)
        except sqlite3.IntegrityError as exc:
            raise ValueError("该平台已存在相同红人") from exc
        finally:
            conn.close()
    item = get_kol(kol_id)
    assert item is not None
    return item


def update_kol(
    kol_id: int,
    *,
    profile_key: str | None = None,
    profile_url: str | None = None,
    display_name: str | None = None,
    avatar_url: str | None = None,
    tags: str | None = None,
    notes: str | None = None,
    enabled: bool | None = None,
) -> dict[str, Any] | None:
    current = get_kol(kol_id)
    if current is None:
        return None
    next_key = profile_key if profile_key is not None else current["profile_key"]
    next_url = profile_url if profile_url is not None else current["profile_url"]
    next_name = display_name if display_name is not None else current["display_name"]
    next_avatar = avatar_url if avatar_url is not None else current["avatar_url"]
    next_tags = tags if tags is not None else ",".join(current["tags"])
    next_notes = notes if notes is not None else current["notes"]
    next_enabled = enabled if enabled is not None else current["enabled"]
    with _LOCK:
        conn = connect()
        try:
            conn.execute(
                """
                UPDATE kol_accounts SET
                    profile_key = ?,
                    profile_url = ?,
                    display_name = ?,
                    avatar_url = ?,
                    tags = ?,
                    notes = ?,
                    enabled = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    next_key,
                    next_url,
                    next_name,
                    next_avatar or "",
                    next_tags or "",
                    next_notes or "",
                    1 if next_enabled else 0,
                    _now(),
                    kol_id,
                ),
            )
            conn.commit()
        except sqlite3.IntegrityError as exc:
            raise ValueError("该平台已存在相同红人") from exc
        finally:
            conn.close()
    return get_kol(kol_id)


def delete_kol(kol_id: int) -> bool:
    with _LOCK:
        conn = connect()
        try:
            cur = conn.execute("DELETE FROM kol_accounts WHERE id = ?", (kol_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()
