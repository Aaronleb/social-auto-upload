"""操作日志：记录写操作（POST/PUT/PATCH/DELETE）的审计轨迹。"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from typing import Any

from web_api.services.job_db import _connect

_LOCK = threading.Lock()

_MAX_ROWS = 5000

# 路径模式 → (动作名, 目标提取规则)
ACTION_RULES: list[tuple[str, str]] = [
    ("/api/campaigns", "推广计划"),
    ("/api/posts", "帖子库"),
    ("/api/capture", "数据采集"),
    ("/api/kol", "红人账号"),
    ("/api/schedules", "定时任务"),
    ("/api/xhs/notes", "小红书笔记"),
    ("/api/jobs/publish", "发布任务"),
    ("/api/jobs", "任务"),
    ("/api/worker", "执行节点"),
    ("/api/accounts/login", "账号登录"),
    ("/api/accounts/check", "账号校验"),
    ("/api/accounts", "账号"),
    ("/api/media", "素材"),
    ("/api/inbox/sync", "互动同步"),
    ("/api/mail", "邮件"),
    ("/api/settings", "设置"),
]


def init_db() -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS operation_logs (
                    id TEXT PRIMARY KEY,
                    ts TEXT NOT NULL,
                    method TEXT NOT NULL,
                    path TEXT NOT NULL,
                    action TEXT NOT NULL,
                    target TEXT,
                    status_code INTEGER NOT NULL,
                    ok INTEGER NOT NULL,
                    duration_ms INTEGER NOT NULL,
                    detail TEXT
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_operation_logs_ts ON operation_logs(ts DESC)"
            )
            conn.commit()
        finally:
            conn.close()


def _row_to_log(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "ts": row["ts"],
        "method": row["method"],
        "path": row["path"],
        "action": row["action"],
        "target": row["target"] or "",
        "status_code": row["status_code"],
        "ok": bool(row["ok"]),
        "duration_ms": row["duration_ms"],
        "detail": json.loads(row["detail"]) if row["detail"] else None,
    }


def insert_log(
    *,
    method: str,
    path: str,
    action: str,
    target: str,
    status_code: int,
    duration_ms: int,
    detail: dict[str, Any] | None = None,
) -> None:
    ts = datetime.now(timezone.utc).isoformat()
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                INSERT INTO operation_logs
                    (id, ts, method, path, action, target, status_code, ok, duration_ms, detail)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uuid.uuid4().hex,
                    ts,
                    method,
                    path,
                    action,
                    target,
                    status_code,
                    1 if 200 <= status_code < 400 else 0,
                    duration_ms,
                    json.dumps(detail, ensure_ascii=False) if detail else None,
                ),
            )
            # 控制体积：只保留最近 N 条
            conn.execute(
                "DELETE FROM operation_logs WHERE id NOT IN "
                "(SELECT id FROM operation_logs ORDER BY ts DESC LIMIT ?)",
                (_MAX_ROWS,),
            )
            conn.commit()
        finally:
            conn.close()


def list_logs(
    limit: int = 100,
    offset: int = 0,
    action: str | None = None,
    ok: bool | None = None,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if action:
        clauses.append("action = ?")
        params.append(action)
    if ok is not None:
        clauses.append("ok = ?")
        params.append(1 if ok else 0)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.extend([limit, offset])
    with _LOCK:
        conn = _connect()
        try:
            rows = conn.execute(
                f"SELECT * FROM operation_logs {where} ORDER BY ts DESC LIMIT ? OFFSET ?",
                tuple(params),
            ).fetchall()
        finally:
            conn.close()
    return [_row_to_log(row) for row in rows]


def count_logs() -> int:
    with _LOCK:
        conn = _connect()
        try:
            return int(conn.execute("SELECT COUNT(*) FROM operation_logs").fetchone()[0])
        finally:
            conn.close()


def describe(method: str, path: str) -> tuple[str, str]:
    """把请求映射成「动作 + 对象」，用于日志可读性。"""
    entity = next((name for prefix, name in ACTION_RULES if path.startswith(prefix)), "其他")
    suffix = path.replace("/api/", "")
    parts = [p for p in suffix.split("/") if p]

    if entity == "推广计划" and len(parts) >= 3:
        action = {"cancel": "取消推广计划", "retry": "重试推广计划"}.get(parts[2], "操作推广计划")
    elif entity == "任务" and len(parts) >= 3:
        action = {"cancel": "取消任务", "retry": "重试任务"}.get(parts[2], "操作任务")
    elif entity == "邮件" and parts[-1:] == ["test"]:
        action = "发送测试邮件"
    elif entity == "邮件" and parts[-1:] == ["digest"]:
        action = "发送每日汇总"
    elif entity == "小红书笔记" and parts[-1:] == ["sync"]:
        action = "同步小红书笔记"
    elif entity == "数据采集" and parts[-1:] == ["sync"]:
        action = "抓取平台数据"
    elif entity == "定时任务" and parts[-1:] == ["run"]:
        action = "执行定时任务"
    elif method == "POST":
        action = f"新建{entity}"
    elif method == "DELETE":
        action = f"删除{entity}"
    elif method == "PUT" or method == "PATCH":
        action = f"修改{entity}"
    else:
        action = f"操作{entity}"

    # 目标：取路径里最后一段；集合名（campaigns/jobs...）不算目标
    _COLLECTIONS = {"campaigns", "jobs", "accounts", "media", "logs", "inbox", "settings", "publish"}
    target = parts[-1] if parts and parts[-1] not in _COLLECTIONS else ""
    if entity in {"邮件", "小红书笔记", "数据采集", "定时任务", "执行节点"}:
        target = ""
    if entity == "推广计划" and len(parts) >= 2 and parts[1] in ("cancel", "retry"):
        target = parts[0]
    return action, target
