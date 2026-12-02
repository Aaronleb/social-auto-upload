"""CRUD helpers for the interaction center."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from web_api.services.inbox_db import connect, init_db

init_db()


def _now() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")


def create_sync_run(*, kind: str, platform: str, account: str) -> dict:
    run_id = uuid.uuid4().hex
    created = _now()
    with connect() as conn:
        conn.execute(
            """
            INSERT INTO sync_runs (id, kind, platform, account, status, message, created_at)
            VALUES (?, ?, ?, ?, 'running', '', ?)
            """,
            (run_id, kind, platform, account, created),
        )
    return {
        "id": run_id,
        "kind": kind,
        "platform": platform,
        "account": account,
        "status": "running",
        "message": "",
        "inserted": 0,
        "updated": 0,
        "scanned": 0,
        "created_at": created,
        "finished_at": None,
    }


def finish_sync_run(
    run_id: str,
    *,
    status: str,
    message: str = "",
    inserted: int = 0,
    updated: int = 0,
    scanned: int = 0,
) -> dict | None:
    finished = _now()
    with connect() as conn:
        conn.execute(
            """
            UPDATE sync_runs
            SET status=?, message=?, inserted=?, updated=?, scanned=?, finished_at=?
            WHERE id=?
            """,
            (status, message, inserted, updated, scanned, finished, run_id),
        )
    return get_sync_run(run_id)


def get_sync_run(run_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM sync_runs WHERE id=?", (run_id,)).fetchone()
    return dict(row) if row else None


def list_sync_runs(limit: int = 30) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM sync_runs ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def upsert_comments(platform: str, account: str, comments: list[dict]) -> tuple[int, int]:
    inserted = updated = 0
    synced_at = _now()
    with connect() as conn:
        for item in comments:
            comment_id = str(item.get("comment_id") or "").strip()
            content = str(item.get("content") or "").strip()
            if not comment_id or not content:
                continue
            existing = conn.execute(
                "SELECT id FROM comments WHERE platform=? AND account=? AND comment_id=?",
                (platform, account, comment_id),
            ).fetchone()
            conn.execute(
                """
                INSERT INTO comments (
                    platform, account, comment_id, source_id, source_title, author,
                    content, like_count, reply_count, created_at_platform, synced_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(platform, account, comment_id) DO UPDATE SET
                    source_id=excluded.source_id,
                    source_title=excluded.source_title,
                    author=excluded.author,
                    content=excluded.content,
                    like_count=excluded.like_count,
                    reply_count=excluded.reply_count,
                    created_at_platform=excluded.created_at_platform,
                    synced_at=excluded.synced_at
                """,
                (
                    platform,
                    account,
                    comment_id,
                    str(item.get("source_id") or ""),
                    str(item.get("source_title") or ""),
                    str(item.get("author") or ""),
                    content,
                    int(item.get("like_count") or 0),
                    int(item.get("reply_count") or 0),
                    str(item.get("created_at_platform") or ""),
                    synced_at,
                ),
            )
            if existing:
                updated += 1
            else:
                inserted += 1
    return inserted, updated


def list_comments(
    *,
    platform: str | None = None,
    account: str | None = None,
    limit: int = 100,
) -> list[dict]:
    clauses: list[str] = []
    args: list[Any] = []
    if platform:
        clauses.append("platform=?")
        args.append(platform)
    if account:
        clauses.append("account=?")
        args.append(account)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with connect() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM comments
            {where}
            ORDER BY synced_at DESC, id DESC
            LIMIT ?
            """,
            (*args, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def upsert_conversations(platform: str, account: str, conversations: list[dict]) -> tuple[int, int]:
    inserted = updated = 0
    synced_at = _now()
    with connect() as conn:
        for item in conversations:
            conv_id = str(item.get("conv_id") or "").strip()
            if not conv_id:
                continue
            existing = conn.execute(
                "SELECT id FROM dm_conversations WHERE platform=? AND account=? AND conv_id=?",
                (platform, account, conv_id),
            ).fetchone()
            conn.execute(
                """
                INSERT INTO dm_conversations (
                    platform, account, conv_id, peer_name, peer_id,
                    last_text, last_time, unread_count, synced_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(platform, account, conv_id) DO UPDATE SET
                    peer_name=excluded.peer_name,
                    peer_id=excluded.peer_id,
                    last_text=excluded.last_text,
                    last_time=excluded.last_time,
                    unread_count=excluded.unread_count,
                    synced_at=excluded.synced_at
                """,
                (
                    platform,
                    account,
                    conv_id,
                    str(item.get("peer_name") or ""),
                    str(item.get("peer_id") or ""),
                    str(item.get("last_text") or ""),
                    str(item.get("last_time") or ""),
                    int(item.get("unread_count") or 0),
                    synced_at,
                ),
            )
            if existing:
                updated += 1
            else:
                inserted += 1
    return inserted, updated


def upsert_messages(platform: str, account: str, messages: list[dict]) -> tuple[int, int]:
    inserted = updated = 0
    synced_at = _now()
    with connect() as conn:
        for item in messages:
            conv_id = str(item.get("conv_id") or "").strip()
            msg_id = str(item.get("msg_id") or "").strip()
            if not conv_id or not msg_id:
                continue
            existing = conn.execute(
                """
                SELECT id FROM dm_messages
                WHERE platform=? AND account=? AND conv_id=? AND msg_id=?
                """,
                (platform, account, conv_id, msg_id),
            ).fetchone()
            conn.execute(
                """
                INSERT INTO dm_messages (
                    platform, account, conv_id, msg_id, direction, msg_type,
                    text, created_at_platform, synced_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(platform, account, conv_id, msg_id) DO UPDATE SET
                    direction=excluded.direction,
                    msg_type=excluded.msg_type,
                    text=excluded.text,
                    created_at_platform=excluded.created_at_platform,
                    synced_at=excluded.synced_at
                """,
                (
                    platform,
                    account,
                    conv_id,
                    msg_id,
                    str(item.get("direction") or "in"),
                    str(item.get("msg_type") or "text"),
                    str(item.get("text") or ""),
                    str(item.get("created_at_platform") or ""),
                    synced_at,
                ),
            )
            if existing:
                updated += 1
            else:
                inserted += 1
    return inserted, updated


def list_conversations(
    *,
    platform: str | None = None,
    account: str | None = None,
    limit: int = 100,
) -> list[dict]:
    clauses: list[str] = []
    args: list[Any] = []
    if platform:
        clauses.append("platform=?")
        args.append(platform)
    if account:
        clauses.append("account=?")
        args.append(account)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with connect() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM dm_conversations
            {where}
            ORDER BY last_time DESC, synced_at DESC, id DESC
            LIMIT ?
            """,
            (*args, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def list_messages(
    *,
    platform: str,
    account: str,
    conv_id: str,
    limit: int = 200,
) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM dm_messages
            WHERE platform=? AND account=? AND conv_id=?
            ORDER BY created_at_platform ASC, id ASC
            LIMIT ?
            """,
            (platform, account, conv_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def stats() -> dict:
    with connect() as conn:
        comments = conn.execute("SELECT COUNT(*) AS c FROM comments").fetchone()["c"]
        conversations = conn.execute("SELECT COUNT(*) AS c FROM dm_conversations").fetchone()["c"]
        messages = conn.execute("SELECT COUNT(*) AS c FROM dm_messages").fetchone()["c"]
        unread = conn.execute(
            "SELECT COALESCE(SUM(unread_count), 0) AS c FROM dm_conversations"
        ).fetchone()["c"]
    return {
        "comments": comments,
        "conversations": conversations,
        "messages": messages,
        "unread": unread,
    }
