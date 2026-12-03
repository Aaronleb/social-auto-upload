"""SMTP settings for the daily digest. Stored locally; env vars override."""
from __future__ import annotations

import os
import re
import sqlite3
import threading
from pathlib import Path
from typing import Any

from conf import BASE_DIR

DB_PATH = Path(BASE_DIR) / "db" / "web_mail.db"
_LOCK = threading.Lock()

SECURITY_CHOICES = ("ssl", "starttls", "none")
_EMAIL_RE = re.compile(r"^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+$")
_HEADER_UNSAFE = re.compile(r"[\r\n]")

# Empty env value means "not set" so a blank shell export does not wipe the UI.
_ENV_FIELDS: tuple[tuple[str, str, str], ...] = (
    ("SAU_DIGEST_ENABLED", "enabled", "bool"),
    ("SAU_DIGEST_HOUR", "hour", "int"),
    ("SAU_DIGEST_MINUTE", "minute", "int"),
    ("SAU_SMTP_HOST", "smtp_host", "str"),
    ("SAU_SMTP_PORT", "smtp_port", "int"),
    ("SAU_SMTP_SECURITY", "security", "str"),
    ("SAU_SMTP_USER", "username", "str"),
    ("SAU_SMTP_PASSWORD", "password", "str"),
    ("SAU_SMTP_FROM", "from_addr", "str"),
    ("SAU_SMTP_TO", "to_addrs", "str"),
)

_DEFAULTS: dict[str, Any] = {
    "enabled": False,
    "hour": 8,
    "minute": 0,
    "smtp_host": "",
    "smtp_port": 465,
    "security": "ssl",
    "username": "",
    "password": "",
    "from_addr": "",
    "to_addrs": "",
    "last_sent_on": "",
    "last_sent_at": "",
    "last_error": "",
    "digest_attempt_at": "",
}


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        os.chmod(DB_PATH, 0o600)
    except OSError:
        pass
    return conn


def init_db() -> None:
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS mail_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    enabled INTEGER NOT NULL DEFAULT 0,
                    hour INTEGER NOT NULL DEFAULT 8,
                    minute INTEGER NOT NULL DEFAULT 0,
                    smtp_host TEXT NOT NULL DEFAULT '',
                    smtp_port INTEGER NOT NULL DEFAULT 465,
                    security TEXT NOT NULL DEFAULT 'ssl',
                    username TEXT NOT NULL DEFAULT '',
                    password TEXT NOT NULL DEFAULT '',
                    from_addr TEXT NOT NULL DEFAULT '',
                    to_addrs TEXT NOT NULL DEFAULT '',
                    last_sent_on TEXT NOT NULL DEFAULT '',
                    last_sent_at TEXT NOT NULL DEFAULT '',
                    last_error TEXT NOT NULL DEFAULT '',
                    digest_attempt_at TEXT NOT NULL DEFAULT ''
                )
                """
            )
            cols = {row["name"] for row in conn.execute("PRAGMA table_info(mail_settings)")}
            if "digest_attempt_at" not in cols:
                conn.execute(
                    "ALTER TABLE mail_settings ADD COLUMN digest_attempt_at TEXT NOT NULL DEFAULT ''"
                )
            conn.execute(
                "INSERT OR IGNORE INTO mail_settings (id) VALUES (1)"
            )
            conn.commit()
        finally:
            conn.close()


def _clean_text(value: Any, *, limit: int = 320) -> str:
    text = str(value or "").strip()
    if _HEADER_UNSAFE.search(text):
        raise ValueError("邮件字段不能包含换行")
    if len(text) > limit:
        raise ValueError("邮件字段过长")
    return text


def parse_recipients(raw: str) -> list[str]:
    parts = [part for part in re.split(r"[,;\s]+", (raw or "").strip()) if part]
    if not parts:
        raise ValueError("请至少填写一个收件人")
    invalid = [part for part in parts if not _EMAIL_RE.match(part)]
    if invalid:
        raise ValueError("收件人邮箱格式不正确")
    # Preserve order, drop duplicates.
    seen: set[str] = set()
    unique: list[str] = []
    for part in parts:
        key = part.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(part)
    return unique


def _parse_env(kind: str, raw: str) -> Any:
    if kind == "bool":
        return raw.lower() in {"1", "true", "yes", "on"}
    if kind == "int":
        return int(raw)
    return raw


def env_overrides() -> dict[str, Any]:
    """Fields currently forced by environment variables."""
    found: dict[str, Any] = {}
    for env_name, field, kind in _ENV_FIELDS:
        raw = os.environ.get(env_name)
        if raw is None or not str(raw).strip():
            continue
        try:
            found[field] = _parse_env(kind, str(raw).strip())
        except ValueError:
            continue
    if "security" in found and found["security"] not in SECURITY_CHOICES:
        found.pop("security")
    if "hour" in found and not 0 <= int(found["hour"]) <= 23:
        found.pop("hour")
    if "minute" in found and not 0 <= int(found["minute"]) <= 59:
        found.pop("minute")
    if "smtp_port" in found and not 1 <= int(found["smtp_port"]) <= 65535:
        found.pop("smtp_port")
    return found


def _row_to_settings(row: sqlite3.Row | None) -> dict[str, Any]:
    data = dict(_DEFAULTS)
    if row is None:
        return data
    data.update(
        {
            "enabled": bool(row["enabled"]),
            "hour": int(row["hour"]),
            "minute": int(row["minute"]),
            "smtp_host": row["smtp_host"] or "",
            "smtp_port": int(row["smtp_port"]),
            "security": row["security"] or "ssl",
            "username": row["username"] or "",
            "password": row["password"] or "",
            "from_addr": row["from_addr"] or "",
            "to_addrs": row["to_addrs"] or "",
            "last_sent_on": row["last_sent_on"] or "",
            "last_sent_at": row["last_sent_at"] or "",
            "last_error": row["last_error"] or "",
            "digest_attempt_at": row["digest_attempt_at"] or "",
        }
    )
    return data


def load_stored() -> dict[str, Any]:
    init_db()
    with _LOCK:
        conn = _connect()
        try:
            row = conn.execute("SELECT * FROM mail_settings WHERE id = 1").fetchone()
        finally:
            conn.close()
    return _row_to_settings(row)


def load_effective() -> dict[str, Any]:
    """Stored settings with environment variables applied on top."""
    data = load_stored()
    data.update(env_overrides())
    data["enabled"] = bool(data["enabled"])
    data["hour"] = int(data["hour"])
    data["minute"] = int(data["minute"])
    data["smtp_port"] = int(data["smtp_port"])
    return data


def to_public(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    data = dict(cfg or load_effective())
    password = data.pop("password", "")
    data["password_set"] = bool(password)
    data["locked"] = sorted(env_overrides().keys())
    return data


def validate_schedule(cfg: dict[str, Any]) -> None:
    if cfg.get("security") not in SECURITY_CHOICES:
        raise ValueError("加密方式只能是 ssl、starttls 或 none")
    hour = int(cfg.get("hour", 8))
    minute = int(cfg.get("minute", 0))
    port = int(cfg.get("smtp_port", 465))
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        raise ValueError("发送时间不正确")
    if not 1 <= port <= 65535:
        raise ValueError("SMTP 端口不正确")
    _clean_text(cfg.get("smtp_host") or "", limit=255)
    _clean_text(cfg.get("username") or "")
    _clean_text(cfg.get("from_addr") or "")
    _clean_text(cfg.get("to_addrs") or "", limit=2000)
    if cfg.get("from_addr") and not _EMAIL_RE.match(str(cfg["from_addr"]).strip()):
        raise ValueError("发件人邮箱格式不正确")
    if str(cfg.get("to_addrs") or "").strip():
        parse_recipients(str(cfg["to_addrs"]))


def validate_ready(cfg: dict[str, Any]) -> list[str]:
    """Return recipient addresses when the config can actually send."""
    validate_schedule(cfg)
    if not str(cfg.get("smtp_host") or "").strip():
        raise ValueError("请填写 SMTP 服务器")
    if not str(cfg.get("from_addr") or "").strip():
        raise ValueError("请填写发件人")
    recipients = parse_recipients(str(cfg.get("to_addrs") or ""))
    if str(cfg.get("username") or "").strip() and not str(cfg.get("password") or ""):
        raise ValueError("已填写 SMTP 用户名，请同时填写授权码")
    return recipients


def save_settings(patch: dict[str, Any]) -> dict[str, Any]:
    """Persist editable fields. Blank password keeps the stored one. Env fields stay untouched."""
    init_db()
    stored = load_stored()
    locked = set(env_overrides().keys())
    updated = dict(stored)
    text_fields = ("smtp_host", "security", "username", "from_addr", "to_addrs")
    for key in ("enabled", "hour", "minute", "smtp_port", *text_fields):
        if key not in patch or key in locked:
            continue
        updated[key] = patch[key]
    if "password" in patch and "password" not in locked:
        password = _clean_text(patch.get("password") or "", limit=512)
        if password:
            updated["password"] = password
    updated["smtp_host"] = _clean_text(updated.get("smtp_host") or "", limit=255)
    updated["username"] = _clean_text(updated.get("username") or "")
    updated["from_addr"] = _clean_text(updated.get("from_addr") or "")
    updated["to_addrs"] = _clean_text(updated.get("to_addrs") or "", limit=2000)
    updated["security"] = _clean_text(updated.get("security") or "ssl") or "ssl"
    updated["enabled"] = bool(updated.get("enabled"))
    updated["hour"] = int(updated.get("hour", 8))
    updated["minute"] = int(updated.get("minute", 0))
    updated["smtp_port"] = int(updated.get("smtp_port", 465))

    effective = dict(updated)
    effective.update(env_overrides())
    validate_schedule(effective)
    if effective["enabled"]:
        validate_ready(effective)

    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                """
                UPDATE mail_settings SET
                    enabled = ?, hour = ?, minute = ?, smtp_host = ?, smtp_port = ?,
                    security = ?, username = ?, password = ?, from_addr = ?, to_addrs = ?
                WHERE id = 1
                """,
                (
                    1 if updated["enabled"] else 0,
                    updated["hour"],
                    updated["minute"],
                    updated["smtp_host"],
                    updated["smtp_port"],
                    updated["security"],
                    updated["username"],
                    updated["password"],
                    updated["from_addr"],
                    updated["to_addrs"],
                ),
            )
            conn.commit()
        finally:
            conn.close()
    return to_public()


def record_digest_result(
    *,
    sent_on: str = "",
    sent_at: str = "",
    error: str = "",
    attempt_at: str = "",
    touch_attempt: bool = True,
) -> None:
    init_db()
    with _LOCK:
        conn = _connect()
        try:
            if sent_on:
                conn.execute(
                    """
                    UPDATE mail_settings
                    SET last_sent_on = ?, last_sent_at = ?, last_error = '', digest_attempt_at = ?
                    WHERE id = 1
                    """,
                    (sent_on, sent_at, attempt_at or sent_at),
                )
            elif touch_attempt:
                conn.execute(
                    """
                    UPDATE mail_settings
                    SET last_error = ?, digest_attempt_at = ?
                    WHERE id = 1
                    """,
                    (error[:500], attempt_at),
                )
            else:
                conn.execute(
                    "UPDATE mail_settings SET last_error = ? WHERE id = 1",
                    (error[:500],),
                )
            conn.commit()
        finally:
            conn.close()


def clear_digest_error() -> None:
    init_db()
    with _LOCK:
        conn = _connect()
        try:
            conn.execute(
                "UPDATE mail_settings SET last_error = '', digest_attempt_at = '' WHERE id = 1"
            )
            conn.commit()
        finally:
            conn.close()
