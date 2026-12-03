"""Parse Xiaohongshu profile notes from the web user_posted payload.

The list shape follows ReaJason/xhs ``get_user_notes`` (MIT):
https://github.com/ReaJason/xhs
``GET /api/sns/web/v1/user_posted`` returns ``{cursor, has_more, notes: [...]}``.
This module only reads that JSON. It does not sign requests or bypass checks.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qs, quote, urlparse

_PROFILE_RE = re.compile(r"/user/profile/([0-9A-Za-z]+)")
_USER_ID_RE = re.compile(r"^[0-9A-Za-z]{16,32}$")
_NOTE_TYPES = {"normal", "video"}
_XHS_HOSTS = {"www.xiaohongshu.com", "xiaohongshu.com"}


def parse_xhs_profile(value: str) -> tuple[str, str]:
    text = (value or "").strip()
    if not text or any(char in text for char in "\n\r\t "):
        raise ValueError("请填写小红书用户 ID 或主页链接")
    token = ""
    if "://" in text or text.startswith("//"):
        parsed = urlparse(text)
        if parsed.scheme != "https" or (parsed.hostname or "").lower() not in _XHS_HOSTS:
            raise ValueError("请填写小红书官网的用户主页链接")
        match = _PROFILE_RE.search(parsed.path or "")
        if not match or not _USER_ID_RE.match(match.group(1)):
            raise ValueError("请填写小红书用户 ID 或主页链接，例如 https://www.xiaohongshu.com/user/profile/…")
        user_id = match.group(1)
        token = (parse_qs(parsed.query).get("xsec_token") or [""])[0].strip()
    elif _USER_ID_RE.match(text):
        user_id = text
    else:
        raise ValueError("请填写小红书用户 ID 或主页链接，例如 https://www.xiaohongshu.com/user/profile/…")
    url = f"https://www.xiaohongshu.com/user/profile/{user_id}"
    if token:
        url = f"{url}?xsec_token={quote(token, safe='')}"
    return user_id, url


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
        return str(value)
    return ""


def _count(value: Any) -> int:
    if isinstance(value, bool) or value is None:
        return 0
    if isinstance(value, (int, float)):
        return max(int(value), 0)
    text = _text(value).replace(",", "")
    if text.endswith("万"):
        try:
            return int(float(text[:-1]) * 10000)
        except ValueError:
            return 0
    try:
        return max(int(float(text)), 0)
    except ValueError:
        return 0


def _cover_url(cover: Any) -> str:
    if isinstance(cover, str):
        return cover.strip()
    if not isinstance(cover, dict):
        return ""
    for key in ("url_default", "url", "url_pre"):
        found = _text(cover.get(key))
        if found.startswith("http"):
            return found
    info_list = cover.get("info_list")
    if isinstance(info_list, list):
        for item in info_list:
            if isinstance(item, dict):
                found = _text(item.get("url"))
                if found.startswith("http"):
                    return found
    return ""


def _posted_at(item: dict) -> str:
    raw = item.get("time") or item.get("last_update_time")
    if isinstance(raw, (int, float)) and raw > 10**11:
        return datetime.fromtimestamp(raw / 1000, tz=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(raw, (int, float)) and raw > 10**9:
        return datetime.fromtimestamp(raw, tz=timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")
    return _text(raw)


def _note_from_item(item: dict) -> dict | None:
    note_id = _text(item.get("note_id") or item.get("noteId"))
    if not _USER_ID_RE.match(note_id) and not re.fullmatch(r"[0-9A-Za-z]{16,32}", note_id):
        return None
    title = _text(item.get("display_title") or item.get("title"))
    note_type = _text(item.get("type"))
    if note_type not in _NOTE_TYPES and not title and "interact_info" not in item and "cover" not in item:
        return None
    interact = item.get("interact_info") if isinstance(item.get("interact_info"), dict) else {}
    user = item.get("user") if isinstance(item.get("user"), dict) else {}
    token = _text(item.get("xsec_token"))
    url = f"https://www.xiaohongshu.com/explore/{note_id}"
    if token:
        url = f"{url}?xsec_token={quote(token, safe='')}"
    return {
        "note_id": note_id,
        "title": title[:300],
        "desc": _text(item.get("desc"))[:4000],
        "note_type": note_type or "normal",
        "author": _text(user.get("nickname") or user.get("nick_name")),
        "author_id": _text(user.get("user_id") or user.get("userId")),
        "cover_url": _cover_url(item.get("cover")),
        "note_url": url,
        "liked_count": _count(interact.get("liked_count", item.get("liked_count"))),
        "collected_count": _count(interact.get("collected_count", item.get("collected_count"))),
        "comment_count": _count(interact.get("comment_count", item.get("comment_count"))),
        "share_count": _count(interact.get("share_count", item.get("share_count"))),
        "posted_at": _posted_at(item),
    }


def extract_user_notes(payload: Any) -> list[dict]:
    found: dict[str, dict] = {}
    for item in _walk(payload):
        note = _note_from_item(item)
        if note:
            found.setdefault(note["note_id"], note)
    return list(found.values())
