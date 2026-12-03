"""Like-count and publish-time filters for captured works."""
from __future__ import annotations

import re
from typing import Any

_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME = re.compile(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2})?$")


def parse_posted_bound(value: str | None, *, end: bool) -> str:
    text = (value or "").strip()
    if not text:
        return ""
    if _DATE.fullmatch(text):
        return f"{text} {'23:59:59' if end else '00:00:00'}"
    if _DATETIME.fullmatch(text):
        text = text.replace("T", " ")
        if len(text) == 16:
            text = f"{text}:00"
        return text
    raise ValueError("创建时间请用 YYYY-MM-DD")


def matches_capture_filter(
    item: dict[str, Any],
    *,
    min_liked: int | None = None,
    posted_from: str = "",
    posted_to: str = "",
) -> bool:
    if min_liked is not None and int(item.get("liked_count") or 0) < min_liked:
        return False
    posted = str(item.get("posted_at") or "").strip()
    if posted_from or posted_to:
        if len(posted) < 19:
            return False
        if posted_from and posted < posted_from:
            return False
        if posted_to and posted > posted_to:
            return False
    return True


def filter_message(scanned: int, matched: int, *, filtered: bool) -> str:
    if scanned == 0:
        return "页面已打开，但没有解析到作品列表。可关闭无头模式再试一次"
    if not filtered:
        return f"抓到 {scanned} 条"
    if matched == 0:
        return f"抓到 {scanned} 条，没有符合点赞或创建时间条件的作品"
    if matched == scanned:
        return f"抓到 {matched} 条，全部符合筛选"
    return f"抓到 {scanned} 条，符合筛选 {matched} 条"
