"""Local schedules that pull post metrics, comments, and direct messages."""
from __future__ import annotations

import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from conf import BASE_DIR

DB_PATH = Path(BASE_DIR) / "db" / "web_schedule.db"
_LOCK = threading.Lock()
MIN_INTERVAL_MINUTES = 15
MAX_INTERVAL_MINUTES = 24 * 60


def _now() -> datetime:
    return datetime.now(timezone.utc).astimezone().replace(microsecond=0)


def _stamp(value: datetime | None = None) -> str:
    return (value or _now()).strftime("%Y-%m-%d %H:%M:%S")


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
                CREATE TABLE IF NOT EXISTS pull_schedules (
                    id TEXT PRIMARY KEY,
                    platform TEXT NOT NULL,
                    account TEXT NOT NULL,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    interval_minutes INTEGER NOT NULL,
                    pull_metrics INTEGER NOT NULL DEFAULT 1,
                    pull_comments INTEGER NOT NULL DEFAULT 0,
                    pull_messages INTEGER NOT NULL DEFAULT 0,
                    headless INTEGER NOT NULL DEFAULT 1,
                    next_run_at TEXT,
                    last_run_at TEXT,
                    last_status TEXT,
                    last_message TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(platform, account)
                );

                CREATE TABLE IF NOT EXISTS pull_runs (
                    id TEXT PRIMARY KEY,
                    schedule_id TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    account TEXT NOT NULL,
                    status TEXT NOT NULL,
                    message TEXT,
                    started_at TEXT NOT NULL,
                    finished_at TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_pull_runs_started
                    ON pull_runs(started_at DESC);
                """
            )
            conn.commit()
        finally:
            conn.close()


def _flag(value: Any) -> bool:
    return bool(int(value or 0))


def _schedule(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "platform": row["platform"],
        "account": row["account"],
        "enabled": _flag(row["enabled"]),
        "interval_minutes": int(row["interval_minutes"]),
        "pull_metrics": _flag(row["pull_metrics"]),
        "pull_comments": _flag(row["pull_comments"]),
        "pull_messages": _flag(row["pull_messages"]),
        "headless": _flag(row["headless"]),
        "next_run_at": row["next_run_at"] or "",
        "last_run_at": row["last_run_at"] or "",
        "last_status": row["last_status"] or "",
        "last_message": row["last_message"] or "",
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _run(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "schedule_id": row["schedule_id"],
        "platform": row["platform"],
        "account": row["account"],
        "status": row["status"],
        "message": row["message"] or "",
        "started_at": row["started_at"],
        "finished_at": row["finished_at"] or "",
    }


def _check_interval(minutes: int) -> int:
    if minutes < MIN_INTERVAL_MINUTES or minutes > MAX_INTERVAL_MINUTES:
        raise ValueError(f"间隔需要在 {MIN_INTERVAL_MINUTES} 到 {MAX_INTERVAL_MINUTES} 分钟之间")
    return minutes


def _check_flags(metrics: bool, comments: bool, messages: bool) -> None:
    if not (metrics or comments or messages):
        raise ValueError("至少选择一种拉取内容")


def list_schedules() -> list[dict[str, Any]]:
    init_db()
    with _LOCK:
        conn = connect()
        try:
            rows = conn.execute(
                "SELECT * FROM pull_schedules ORDER BY created_at DESC, platform, account"
            ).fetchall()
        finally:
            conn.close()
    return [_schedule(row) for row in rows]


def get_schedule(schedule_id: str) -> dict[str, Any] | None:
    init_db()
    with _LOCK:
        conn = connect()
        try:
            row = conn.execute("SELECT * FROM pull_schedules WHERE id = ?", (schedule_id,)).fetchone()
        finally:
            conn.close()
    return _schedule(row) if row else None


def create_schedule(
    *,
    platform: str,
    account: str,
    interval_minutes: int,
    pull_metrics: bool,
    pull_comments: bool,
    pull_messages: bool,
    headless: bool,
    enabled: bool,
) -> dict[str, Any]:
    init_db()
    interval_minutes = _check_interval(interval_minutes)
    _check_flags(pull_metrics, pull_comments, pull_messages)
    now = _now()
    schedule_id = uuid.uuid4().hex
    next_run = _stamp(now + timedelta(minutes=interval_minutes)) if enabled else ""
    with _LOCK:
        conn = connect()
        try:
            conn.execute(
                """
                INSERT INTO pull_schedules (
                    id, platform, account, enabled, interval_minutes,
                    pull_metrics, pull_comments, pull_messages, headless,
                    next_run_at, last_run_at, last_status, last_message,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', '', ?, ?)
                """,
                (
                    schedule_id,
                    platform,
                    account,
                    int(enabled),
                    interval_minutes,
                    int(pull_metrics),
                    int(pull_comments),
                    int(pull_messages),
                    int(headless),
                    next_run,
                    _stamp(now),
                    _stamp(now),
                ),
            )
            conn.commit()
        except sqlite3.IntegrityError as exc:
            raise ValueError("这个平台和账号已经有定时任务") from exc
        finally:
            conn.close()
    found = get_schedule(schedule_id)
    if not found:
        raise RuntimeError("定时任务没有写入")
    return found


def update_schedule(schedule_id: str, **fields: Any) -> dict[str, Any] | None:
    current = get_schedule(schedule_id)
    if not current:
        return None
    interval = _check_interval(int(fields.get("interval_minutes", current["interval_minutes"])))
    metrics = bool(fields.get("pull_metrics", current["pull_metrics"]))
    comments = bool(fields.get("pull_comments", current["pull_comments"]))
    messages = bool(fields.get("pull_messages", current["pull_messages"]))
    _check_flags(metrics, comments, messages)
    enabled = bool(fields.get("enabled", current["enabled"]))
    headless = bool(fields.get("headless", current["headless"]))
    now = _now()
    next_run = current["next_run_at"]
    if not enabled:
        next_run = ""
    elif not next_run or interval != current["interval_minutes"]:
        next_run = _stamp(now + timedelta(minutes=interval))
    with _LOCK:
        conn = connect()
        try:
            conn.execute(
                """
                UPDATE pull_schedules SET
                    enabled = ?, interval_minutes = ?, pull_metrics = ?, pull_comments = ?,
                    pull_messages = ?, headless = ?, next_run_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    int(enabled),
                    interval,
                    int(metrics),
                    int(comments),
                    int(messages),
                    int(headless),
                    next_run,
                    _stamp(now),
                    schedule_id,
                ),
            )
            conn.commit()
        finally:
            conn.close()
    return get_schedule(schedule_id)


def delete_schedule(schedule_id: str) -> bool:
    init_db()
    with _LOCK:
        conn = connect()
        try:
            cur = conn.execute("DELETE FROM pull_schedules WHERE id = ?", (schedule_id,))
            conn.execute("DELETE FROM pull_runs WHERE schedule_id = ?", (schedule_id,))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()


def recover_interrupted() -> None:
    init_db()
    with _LOCK:
        conn = connect()
        try:
            conn.execute(
                """
                UPDATE pull_schedules
                SET last_status = 'failed', last_message = '上次执行被中断', updated_at = ?
                WHERE last_status = 'running'
                """,
                (_stamp(),),
            )
            conn.commit()
        finally:
            conn.close()


def try_begin(schedule_id: str | None, now: datetime | None = None) -> dict[str, Any] | None:
    """Mark one schedule running. Pass an id for a manual run, or none for the next due job."""
    init_db()
    moment = now or _now()
    stamp = _stamp(moment)
    with _LOCK:
        conn = connect()
        try:
            if schedule_id:
                row = conn.execute("SELECT * FROM pull_schedules WHERE id = ?", (schedule_id,)).fetchone()
            else:
                row = conn.execute(
                    """
                    SELECT * FROM pull_schedules
                    WHERE enabled = 1
                      AND IFNULL(last_status, '') != 'running'
                      AND next_run_at != ''
                      AND next_run_at <= ?
                    ORDER BY next_run_at, created_at
                    LIMIT 1
                    """,
                    (stamp,),
                ).fetchone()
            if not row or row["last_status"] == "running":
                return None
            interval = int(row["interval_minutes"])
            conn.execute(
                """
                UPDATE pull_schedules
                SET last_status = 'running', last_message = '执行中',
                    next_run_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (_stamp(moment + timedelta(minutes=interval)), stamp, row["id"]),
            )
            conn.commit()
            begun = conn.execute("SELECT * FROM pull_schedules WHERE id = ?", (row["id"],)).fetchone()
        finally:
            conn.close()
    return _schedule(begun) if begun else None


def finish_run(
    schedule: dict[str, Any],
    *,
    status: str,
    message: str,
    started_at: str,
) -> dict[str, Any]:
    init_db()
    finished = _stamp()
    run_id = uuid.uuid4().hex
    text = message[:500]
    with _LOCK:
        conn = connect()
        try:
            conn.execute(
                """
                UPDATE pull_schedules
                SET last_run_at = ?, last_status = ?, last_message = ?, updated_at = ?
                WHERE id = ?
                """,
                (finished, status, text, finished, schedule["id"]),
            )
            conn.execute(
                """
                INSERT INTO pull_runs (
                    id, schedule_id, platform, account, status, message, started_at, finished_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    schedule["id"],
                    schedule["platform"],
                    schedule["account"],
                    status,
                    text,
                    started_at,
                    finished,
                ),
            )
            conn.execute(
                """
                DELETE FROM pull_runs
                WHERE id NOT IN (
                    SELECT id FROM pull_runs ORDER BY started_at DESC LIMIT 200
                )
                """
            )
            conn.commit()
            row = conn.execute("SELECT * FROM pull_runs WHERE id = ?", (run_id,)).fetchone()
        finally:
            conn.close()
    return _run(row)


def list_runs(limit: int = 30) -> list[dict[str, Any]]:
    init_db()
    with _LOCK:
        conn = connect()
        try:
            rows = conn.execute(
                "SELECT * FROM pull_runs ORDER BY started_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        finally:
            conn.close()
    return [_run(row) for row in rows]
