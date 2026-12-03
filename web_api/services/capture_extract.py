"""Turn intercepted creator-list JSON into a common item shape.

Each platform only accepts its own work id. Comments, audit wrappers, and
menu labels are left out. An empty result means the payload did not contain
that list, not that the page was invented.
"""
from __future__ import annotations

import re
from typing import Any

from web_api.services.xhs_notes_extract import extract_user_notes

_COMMENT_KEYS = ("comment_id", "commentId", "cid", "reply_id", "replyId")
_DIGIT_ID = re.compile(r"^[0-9]{8,24}$")
_BVID = re.compile(r"^BV[0-9A-Za-z]{10}$")
_ALNUM_ID = re.compile(r"^[0-9A-Za-z]{12,40}$")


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
    if isinstance(value, bool) or value is None or isinstance(value, dict):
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


def _first(item: dict, keys: tuple[str, ...]) -> str:
    for key in keys:
        found = _text(item.get(key))
        if found:
            return found
    return ""


def _cover(item: dict) -> str:
    cover = item.get("cover") or item.get("cover_url") or item.get("thumbnail")
    if isinstance(cover, str) and cover.startswith("https://"):
        return cover
    if isinstance(cover, dict):
        for key in ("url_default", "url", "url_list"):
            found = cover.get(key)
            if isinstance(found, str) and found.startswith("https://"):
                return found
            if isinstance(found, list) and found and isinstance(found[0], str) and found[0].startswith("https://"):
                return found[0]
    return ""


_TITLE_KEYS = {
    "douyin": ("desc", "title"),
    "kuaishou": ("caption", "title"),
    "tencent": ("desc", "description", "title"),
    "bilibili": ("title",),
    "weibo": ("text_raw", "text"),
    "baijiahao": ("title",),
    "alipay": ("title",),
    "hupu": ("title",),
}


def _stats(item: dict) -> dict:
    for key in ("statistics", "stat", "interact_info"):
        found = item.get(key)
        if isinstance(found, dict) and found:
            return found
    return {}


def _looks_like_work(item: dict, platform: str, item_id: str) -> bool:
    if any(item.get(key) for key in _COMMENT_KEYS):
        return False
    title = _first(item, _TITLE_KEYS.get(platform, ("title",)))
    if len(title) < 1 or not item_id:
        return False
    has_signal = any(
        (
            _cover(item),
            _stats(item),
            item.get("create_time"),
            item.get("publish_time"),
            item.get("created_at"),
            item.get("ctime"),
            item.get("pubdate"),
            item.get("timestamp"),
            item.get("digg_count"),
            item.get("like_count"),
            item.get("liked_count"),
            item.get("comment_count"),
            item.get("play_count"),
            item.get("view_count"),
        )
    )
    return bool(has_signal)


def _from_xhs(note: dict) -> dict:
    return {
        "item_id": note["note_id"],
        "title": note.get("title") or "",
        "desc": note.get("desc") or "",
        "item_type": note.get("note_type") or "",
        "author": note.get("author") or "",
        "cover_url": note.get("cover_url") or "",
        "item_url": note.get("note_url") or "",
        "liked_count": note.get("liked_count") or 0,
        "collected_count": note.get("collected_count") or 0,
        "comment_count": note.get("comment_count") or 0,
        "share_count": note.get("share_count") or 0,
        "posted_at": note.get("posted_at") or "",
    }


def _score(item: dict) -> tuple[int, int]:
    engagement = int(item.get("liked_count") or 0) + int(item.get("collected_count") or 0) + int(item.get("comment_count") or 0)
    return engagement, len(item.get("title") or "") + len(item.get("desc") or "")


def _from_work(item: dict, platform: str, item_id: str) -> dict:
    stats = _stats(item)
    author = ""
    user = item.get("author") if isinstance(item.get("author"), dict) else item.get("user")
    if isinstance(user, dict):
        author = _first(user, ("nickname", "nick_name", "name", "screen_name"))
    elif isinstance(item.get("author"), str):
        author = item["author"].strip()
    title = _first(item, _TITLE_KEYS.get(platform, ("title",)))
    desc = _text(item.get("desc") or item.get("description") or item.get("text_raw") or "")
    if desc == title:
        desc = ""
    url = _first(item, ("share_url", "url", "link", "detail_url"))
    return {
        "item_id": item_id,
        "title": title[:300],
        "desc": desc[:4000],
        "item_type": _text(item.get("type") or item.get("media_type"))[:40],
        "author": author,
        "cover_url": _cover(item),
        "item_url": url if url.startswith("https://") else "",
        "liked_count": _count(
            stats.get("liked_count", stats.get("digg_count", stats.get("like", item.get("like_count", item.get("digg_count")))))
        ),
        "collected_count": _count(stats.get("collected_count", stats.get("collect_count", item.get("collect_count")))),
        "comment_count": _count(stats.get("comment_count", stats.get("comment", item.get("comment_count")))),
        "share_count": _count(
            stats.get(
                "share_count",
                stats.get("forward_count", stats.get("repost_count", item.get("share_count", item.get("forward_count")))),
            )
        ),
        "posted_at": _first(item, ("create_time", "publish_time", "posted_at", "created_at")),
    }


def _id_for(platform: str, item: dict) -> str:
    if platform == "douyin":
        return _text(item.get("aweme_id")) if _DIGIT_ID.match(_text(item.get("aweme_id"))) else ""
    if platform == "kuaishou":
        raw = _text(item.get("photo_id") or item.get("photoId"))
        return raw if _DIGIT_ID.match(raw) else ""
    if platform == "tencent":
        raw = _text(item.get("object_id") or item.get("objectId") or item.get("export_id") or item.get("exportId"))
        return raw if _ALNUM_ID.match(raw) else ""
    if platform == "bilibili":
        raw = _text(item.get("bvid"))
        return raw if _BVID.match(raw) else ""
    if platform == "weibo":
        raw = _text(item.get("idstr") or item.get("mblogid"))
        return raw if _DIGIT_ID.match(raw) or re.fullmatch(r"[0-9A-Za-z]{8,16}", raw) else ""
    if platform == "baijiahao":
        raw = _text(item.get("article_id") or item.get("nid"))
        return raw if _DIGIT_ID.match(raw) else ""
    if platform == "alipay":
        raw = _text(item.get("content_id") or item.get("contentId"))
        return raw if _DIGIT_ID.match(raw) else ""
    if platform == "hupu":
        raw = _text(item.get("tid"))
        return raw if _DIGIT_ID.match(raw) else ""
    return ""


def extract_capture_items(payload: Any, platform: str) -> list[dict]:
    found: dict[str, dict] = {}
    if platform == "xiaohongshu":
        for note in extract_user_notes(payload):
            item = _from_xhs(note)
            previous = found.get(item["item_id"])
            if previous is None or _score(item) > _score(previous):
                found[item["item_id"]] = item
        return list(found.values())[:50]
    for item in _walk(payload):
        if not isinstance(item, dict):
            continue
        item_id = _id_for(platform, item)
        if not item_id or not _looks_like_work(item, platform, item_id):
            continue
        parsed = _from_work(item, platform, item_id)
        previous = found.get(item_id)
        if previous is None or _score(parsed) > _score(previous):
            found[item_id] = parsed
    return list(found.values())[:50]
