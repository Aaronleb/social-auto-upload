"""KOL account helpers: platform gate, profile normalize, CRUD wrappers."""
from __future__ import annotations

import re
from typing import Any

from web_api.platforms import get_platform
from web_api.services import kol_db
from web_api.services.capture_platforms import capture_catalog, get_capture_spec
from web_api.services.xhs_notes_extract import parse_xhs_profile

_RED_ID_RE = re.compile(r"^[0-9]{5,15}$")
_USER_ID_RE = re.compile(r"^[0-9A-Za-z]{16,32}$")


def kol_platforms() -> list[dict]:
    return [row for row in capture_catalog() if row.get("supports_profile")]


def assert_kol_platform(platform: str) -> str:
    get_platform(platform)
    spec = get_capture_spec(platform)
    if not spec.supports_profile:
        name = get_platform(platform).name
        raise ValueError(f"{name} 暂不支持红人主页，当前仅开放可填主页抓取的平台")
    return platform


def _compact(value: str) -> str:
    return re.sub(r"\s+", "", value).casefold()


def normalize_tags(tags: list[str] | str | None) -> str:
    if tags is None:
        return ""
    if isinstance(tags, str):
        parts = [part.strip() for part in tags.replace("，", ",").split(",")]
    else:
        parts = [str(part).strip() for part in tags]
    seen: set[str] = set()
    ordered: list[str] = []
    for part in parts:
        if not part or part in seen:
            continue
        seen.add(part)
        ordered.append(part)
    return ",".join(ordered)


def normalize_profile(platform: str, profile: str) -> tuple[str, str]:
    """Return (profile_key, profile_url_or_query) for storage and later capture.sync."""
    text = (profile or "").strip()
    if not text:
        raise ValueError("请填写主页链接、平台号或用户 ID")
    if any(char in text for char in "\n\r\t"):
        raise ValueError("主页信息不能包含换行或制表符")
    if platform == "xiaohongshu":
        try:
            user_id, url = parse_xhs_profile(text)
            return user_id, url
        except ValueError:
            pass
        if _USER_ID_RE.fullmatch(text):
            return text, f"https://www.xiaohongshu.com/user/profile/{text}"
        if _RED_ID_RE.fullmatch(text) or (len(text) <= 40 and not any(c in text for c in "\\/")):
            key = f"q:{_compact(text)}"
            return key, text
        raise ValueError("请填写小红书号、昵称、用户 ID 或主页链接")
    raise ValueError(f"暂不支持解析 {get_platform(platform).name} 的红人主页")


def create(
    *,
    platform: str,
    profile: str,
    display_name: str,
    avatar_url: str = "",
    tags: list[str] | str | None = None,
    notes: str = "",
    enabled: bool = True,
) -> dict[str, Any]:
    platform = assert_kol_platform(platform)
    name = (display_name or "").strip()
    if not name:
        raise ValueError("请填写显示名")
    profile_key, profile_url = normalize_profile(platform, profile)
    return kol_db.create_kol(
        platform=platform,
        profile_key=profile_key,
        profile_url=profile_url,
        display_name=name,
        avatar_url=(avatar_url or "").strip(),
        tags=normalize_tags(tags),
        notes=(notes or "").strip(),
        enabled=enabled,
    )


def update(
    kol_id: int,
    *,
    profile: str | None = None,
    display_name: str | None = None,
    avatar_url: str | None = None,
    tags: list[str] | str | None = None,
    notes: str | None = None,
    enabled: bool | None = None,
) -> dict[str, Any]:
    current = kol_db.get_kol(kol_id)
    if current is None:
        raise LookupError("没有这个红人")
    profile_key = None
    profile_url = None
    if profile is not None:
        profile_key, profile_url = normalize_profile(current["platform"], profile)
    name = None
    if display_name is not None:
        name = display_name.strip()
        if not name:
            raise ValueError("显示名不能为空")
    tag_text = None if tags is None else normalize_tags(tags)
    note_text = None if notes is None else notes.strip()
    avatar = None if avatar_url is None else avatar_url.strip()
    updated = kol_db.update_kol(
        kol_id,
        profile_key=profile_key,
        profile_url=profile_url,
        display_name=name,
        avatar_url=avatar,
        tags=tag_text,
        notes=note_text,
        enabled=enabled,
    )
    if updated is None:
        raise LookupError("没有这个红人")
    return updated


def delete(kol_id: int) -> None:
    if not kol_db.delete_kol(kol_id):
        raise LookupError("没有这个红人")


async def sync_kol(
    kol_id: int,
    *,
    account: str,
    headless: bool = True,
    min_liked: int | None = None,
    posted_from: str = "",
    posted_to: str = "",
) -> dict[str, Any]:
    current = kol_db.get_kol(kol_id)
    if current is None:
        raise LookupError("没有这个红人")
    if not current["enabled"]:
        raise ValueError("该红人已停用，请先启用再抓取")
    from web_api.services.capture_sync import sync_capture

    return await sync_capture(
        platform=current["platform"],
        account=account,
        profile=current["profile_url"],
        headless=headless,
        min_liked=min_liked,
        posted_from=posted_from,
        posted_to=posted_to,
    )
