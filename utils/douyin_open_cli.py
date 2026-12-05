"""Thin wrapper around the official ``douyin-open-cli`` binary.

Current official CLI (1.0.12) exposes auth + video list/text + favorites.
Upload and comment APIs are not available here; SAU keeps browser automation
for publish / inbox comments and uses this path only for read-side fallbacks.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

_DIGIT_ID = re.compile(r"^\d{5,32}$")
_DEFAULT_TIMEOUT = 60


class DouyinOpenCliError(RuntimeError):
    def __init__(self, message: str, *, payload: dict[str, Any] | None = None):
        super().__init__(message)
        self.payload = payload or {}


def enabled() -> bool:
    """Opt-in flag for automatic open-cli reads (e.g. Web capture).

    Default off. Set ``SAU_DOUYIN_OPEN_CLI=1`` to prefer open-cli for Douyin
    self-list capture. Explicit ``sau douyin list-videos`` still works without it.
    """
    raw = (os.environ.get("SAU_DOUYIN_OPEN_CLI") or "0").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def find_binary() -> Path | None:
    configured = (os.environ.get("SAU_DOUYIN_OPEN_CLI_BIN") or "").strip()
    if configured:
        path = Path(configured).expanduser()
        return path if path.is_file() and os.access(path, os.X_OK) else None
    which = shutil.which("douyin-open-cli")
    if which:
        return Path(which)
    fallback = Path.home() / ".local" / "bin" / "douyin-open-cli"
    if fallback.is_file() and os.access(fallback, os.X_OK):
        return fallback
    return None


def available() -> bool:
    return enabled() and find_binary() is not None


def run_json(args: list[str], *, timeout: int = _DEFAULT_TIMEOUT) -> dict[str, Any]:
    binary = find_binary()
    if binary is None:
        raise DouyinOpenCliError("未找到 douyin-open-cli，请先按官方指南安装")
    try:
        completed = subprocess.run(
            [str(binary), *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise DouyinOpenCliError(f"douyin-open-cli 超时（{timeout}s）") from exc
    stdout = (completed.stdout or "").strip()
    stderr = (completed.stderr or "").strip()
    if not stdout:
        raise DouyinOpenCliError(stderr or f"douyin-open-cli 无输出（exit {completed.returncode}）")
    try:
        payload = json.loads(stdout)
    except json.JSONDecodeError as exc:
        raise DouyinOpenCliError(f"douyin-open-cli 返回非 JSON：{stdout[:200]}") from exc
    if not isinstance(payload, dict):
        raise DouyinOpenCliError("douyin-open-cli 返回格式异常", payload={"raw": payload})
    if payload.get("ok") is False:
        err = payload.get("error") if isinstance(payload.get("error"), dict) else {}
        code = str(err.get("code") or "ERROR")
        message = str(err.get("message") or code)
        raise DouyinOpenCliError(f"{code}: {message}", payload=payload)
    return payload


def auth_status() -> dict[str, Any]:
    payload = run_json(["auth", "status"])
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    return {
        "available": True,
        "binary": str(find_binary() or ""),
        "logged_in": bool(data.get("logged_in")),
        "credential_status": str(data.get("credential_status") or ""),
        "reauthorization_required": bool(data.get("reauthorization_required")),
        "missing_scopes": list(data.get("missing_scopes") or []),
        "raw": data,
    }


def probe() -> dict[str, Any]:
    """Report install/auth even when the opt-in flag is off (for diagnostics)."""
    flag_on = enabled()
    binary = find_binary()
    if binary is None:
        return {
            "available": False,
            "enabled": flag_on,
            "binary": "",
            "logged_in": False,
            "reason": "not_installed",
        }
    try:
        status = auth_status()
        status["enabled"] = flag_on
        if not flag_on:
            status["reason"] = "disabled"
        else:
            status["reason"] = "ok" if status["logged_in"] else "auth_required"
        return status
    except DouyinOpenCliError as exc:
        return {
            "available": True,
            "enabled": flag_on,
            "binary": str(binary),
            "logged_in": False,
            "reason": "disabled" if not flag_on else str(exc),
        }


def list_videos(*, count: int = 20) -> dict[str, Any]:
    count = max(1, min(int(count), 30))
    payload = run_json(["video", "list", "--count", str(count), "--output", "json"])
    items = normalize_video_list(payload)
    return {"count": len(items), "items": items, "raw": payload.get("data")}


def video_text(*, video_id: str) -> dict[str, Any]:
    text = str(video_id or "").strip()
    if not text:
        raise DouyinOpenCliError("请填写 video-id")
    payload = run_json(["video", "text", "--video-id", text, "--output", "json"])
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    high = ""
    if isinstance(data.get("high_quality_text"), str):
        high = data["high_quality_text"].strip()
    elif isinstance(data, dict):
        for key in ("text", "content", "title"):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                high = value.strip()
                break
    return {"video_id": text, "text": high, "raw": data}


def _walk(value: Any):
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from _walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk(item)


def _text(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(int(value) if isinstance(value, float) and value.is_integer() else value)
    return ""


def _count(value: Any) -> int:
    text = _text(value)
    if not text:
        return 0
    try:
        return int(float(text))
    except (TypeError, ValueError):
        return 0


def _item_id(item: dict[str, Any]) -> str:
    for key in ("aweme_id", "item_id", "ItemId", "video_id", "VideoId", "media_id"):
        raw = _text(item.get(key))
        if _DIGIT_ID.match(raw):
            return raw
    return ""


def _cover(item: dict[str, Any]) -> str:
    for key in ("cover", "cover_url", "Cover", "poster", "origin_cover"):
        value = item.get(key)
        if isinstance(value, str) and value.startswith("https://"):
            return value
        if isinstance(value, dict):
            for nested in ("url_list", "urlList", "url"):
                urls = value.get(nested)
                if isinstance(urls, list) and urls:
                    first = _text(urls[0])
                    if first.startswith("https://"):
                        return first
                first = _text(urls)
                if first.startswith("https://"):
                    return first
    return ""


def normalize_video_list(payload: Any) -> list[dict[str, Any]]:
    """Map open-cli / OpenAPI publish_list JSON into capture-style items."""
    root = payload.get("data") if isinstance(payload, dict) and isinstance(payload.get("data"), dict) else payload
    found: dict[str, dict[str, Any]] = {}
    for item in _walk(root):
        if not isinstance(item, dict):
            continue
        item_id = _item_id(item)
        if not item_id:
            continue
        title = _text(item.get("title") or item.get("Title") or item.get("desc") or item.get("caption"))
        if not title and not item.get("statistics") and not item.get("cover") and not item.get("Cover"):
            # Skip bare id shells / nested references without content fields.
            if not any(k in item for k in ("create_time", "CreateTime", "share_url", "ShareUrl", "media_type")):
                continue
        stats = item.get("statistics") if isinstance(item.get("statistics"), dict) else {}
        author = ""
        user = item.get("author") if isinstance(item.get("author"), dict) else None
        if user:
            author = _text(user.get("nickname") or user.get("name"))
        if not author:
            author = _text(item.get("nickname") or item.get("author_name"))
        url = _text(item.get("share_url") or item.get("ShareUrl") or item.get("url"))
        if url and not url.startswith("https://"):
            url = ""
        if not url:
            url = f"https://www.douyin.com/video/{item_id}"
        posted = _text(item.get("create_time") or item.get("CreateTime") or item.get("publish_time"))
        parsed = {
            "item_id": item_id,
            "title": (title or "无标题")[:300],
            "desc": _text(item.get("desc") or item.get("caption"))[:4000],
            "item_type": _text(item.get("media_type") or item.get("type") or "video")[:40] or "video",
            "author": author,
            "cover_url": _cover(item),
            "item_url": url,
            "liked_count": _count(
                stats.get("digg_count", stats.get("like_count", item.get("digg_count", item.get("like_count"))))
            ),
            "collected_count": _count(
                stats.get("collect_count", stats.get("collected_count", item.get("collect_count")))
            ),
            "comment_count": _count(stats.get("comment_count", item.get("comment_count"))),
            "share_count": _count(stats.get("share_count", item.get("share_count"))),
            "posted_at": posted,
        }
        previous = found.get(item_id)
        score = parsed["liked_count"] + parsed["comment_count"] + (1 if parsed["cover_url"] else 0)
        prev_score = 0
        if previous:
            prev_score = previous["liked_count"] + previous["comment_count"] + (1 if previous["cover_url"] else 0)
        if previous is None or score >= prev_score:
            found[item_id] = parsed
    return list(found.values())[:50]
