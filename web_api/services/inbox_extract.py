"""Parse creator-center JSON payloads into unified comment / DM records.

Inspired by open-source ops tools that intercept list APIs in the browser;
this module is an original, generic extractor for SAU.
"""
from __future__ import annotations

from typing import Any


def _walk_dicts(value: Any):
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from _walk_dicts(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_dicts(item)


def _first(item: dict, keys: tuple[str, ...]) -> str:
    for key in keys:
        value = item.get(key)
        if isinstance(value, (str, int, float)) and str(value).strip():
            return str(value).strip()
    return ""


def _first_int(item: dict, keys: tuple[str, ...]) -> int:
    raw = _first(item, keys)
    if not raw:
        return 0
    try:
        return int(float(raw))
    except (TypeError, ValueError):
        return 0


def extract_comments(payload: Any) -> list[dict]:
    comments: list[dict] = []
    seen: set[str] = set()
    for item in _walk_dicts(payload):
        content = _first(item, ("content", "text", "comment_content", "comment", "desc"))
        if not content or len(content) < 1:
            continue
        # Skip obvious non-comment blobs.
        if "password" in item or "access_token" in item:
            continue
        comment_id = _first(item, ("comment_id", "commentId", "cid", "id"))
        if not comment_id:
            fingerprint = "|".join(
                (
                    content,
                    _first(item, ("nickname", "user_name", "userName", "author", "name")),
                    _first(item, ("create_time", "createTime", "time")),
                )
            )
            comment_id = f"c-{abs(hash(fingerprint))}"
        if comment_id in seen:
            continue
        seen.add(comment_id)
        author = _first(
            item,
            ("nickname", "user_name", "userName", "author", "name", "nick_name"),
        )
        # Prefer nested user dicts when present.
        user = item.get("user") if isinstance(item.get("user"), dict) else None
        if user and not author:
            author = _first(user, ("nickname", "name", "nick_name"))
        comments.append(
            {
                "comment_id": comment_id,
                "author": author,
                "content": content[:2000],
                "created_at_platform": _first(
                    item, ("create_time", "createTime", "publish_time", "time", "created_at")
                ),
                "like_count": _first_int(item, ("like_count", "likeCount", "digg_count", "diggCount")),
                "reply_count": _first_int(item, ("reply_count", "replyCount", "sub_comment_count")),
                "source_title": _first(
                    item, ("note_title", "title", "video_title", "aweme_title", "item_title")
                ),
                "source_id": _first(
                    item, ("note_id", "aweme_id", "item_id", "object_id", "post_id", "video_id")
                ),
            }
        )
    return comments


def extract_conversations(payload: Any) -> list[dict]:
    conversations: list[dict] = []
    seen: set[str] = set()
    for item in _walk_dicts(payload):
        conv_id = _first(
            item,
            (
                "conversation_id",
                "conversationId",
                "conv_id",
                "con_short_id",
                "chat_id",
                "session_id",
                "thread_id",
            ),
        )
        peer = _first(
            item,
            (
                "nickname",
                "nick_name",
                "user_name",
                "peer_name",
                "name",
                "title",
                "remark_name",
            ),
        )
        last_text = _first(
            item,
            (
                "last_message",
                "last_msg",
                "last_content",
                "content",
                "text",
                "preview",
                "summary",
            ),
        )
        if not conv_id and not (peer and last_text):
            continue
        if not conv_id:
            conv_id = f"conv-{abs(hash(peer + '|' + last_text))}"
        if conv_id in seen:
            continue
        # Heuristic: require something chat-like
        if not peer and not last_text and "participant" not in str(item.keys()).lower():
            if not any(k in item for k in ("unread_count", "unreadCount", "last_message_time")):
                continue
        seen.add(conv_id)
        conversations.append(
            {
                "conv_id": conv_id,
                "peer_name": peer,
                "peer_id": _first(
                    item, ("user_id", "userId", "peer_id", "sec_uid", "uid", "open_id")
                ),
                "last_text": (last_text or "")[:1000],
                "last_time": _first(
                    item,
                    (
                        "last_message_time",
                        "last_msg_time",
                        "update_time",
                        "updated_at",
                        "create_time",
                        "time",
                    ),
                ),
                "unread_count": _first_int(item, ("unread_count", "unreadCount", "badge")),
            }
        )
    return conversations


def extract_messages(payload: Any, *, conv_id: str | None = None) -> list[dict]:
    messages: list[dict] = []
    seen: set[str] = set()
    for item in _walk_dicts(payload):
        text = _first(item, ("content", "text", "body", "msg_content", "message"))
        msg_id = _first(item, ("message_id", "msg_id", "client_message_id", "server_message_id", "id"))
        if not text and not msg_id:
            continue
        if not msg_id:
            msg_id = f"m-{abs(hash((text or '') + _first(item, ('create_time', 'time'))))}"
        if msg_id in seen:
            continue
        # Skip comment-looking blobs without chat markers when extracting DMs
        if "comment_id" in item and "conversation_id" not in item and "msg_type" not in item:
            continue
        seen.add(msg_id)
        direction = "in"
        is_self = item.get("is_self") or item.get("isSelf") or item.get("from_me")
        if is_self in (True, 1, "1", "true", "True"):
            direction = "out"
        sender = str(item.get("sender") or item.get("from_user") or "").lower()
        if sender in ("self", "me", "owner", "creator"):
            direction = "out"
        messages.append(
            {
                "conv_id": conv_id
                or _first(item, ("conversation_id", "conversationId", "conv_id", "chat_id")),
                "msg_id": msg_id,
                "direction": direction,
                "msg_type": _first(item, ("msg_type", "message_type", "type")) or "text",
                "text": (text or "")[:4000],
                "created_at_platform": _first(
                    item, ("create_time", "created_at", "send_time", "time", "timestamp")
                ),
            }
        )
    return [m for m in messages if m.get("conv_id") or conv_id]
