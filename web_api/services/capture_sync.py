"""Open one platform page with a saved cookie and store the first list payload."""
from __future__ import annotations

from sau_commands.arguments import resolve_account_file, validate_account_name
from web_api.platforms import get_platform
from web_api.services.capture_db import upsert_items
from web_api.services.capture_extract import extract_capture_items
from web_api.services.capture_filter import filter_message, matches_capture_filter, parse_posted_bound
from web_api.services.capture_platforms import get_capture_spec
from web_api.services.inbox_browser import collect_json_from_page
from web_api.services.xhs_profile_resolve import resolve_xhs_profile


def _cookie(platform: str, account: str):
    path = resolve_account_file(platform, account)
    if not path.exists() or path.stat().st_size < 8:
        name = get_platform(platform).name
        raise FileNotFoundError(f"{name}账号 {account} 还没有登录，请先在账号管理扫码")
    return path


async def sync_capture(
    *,
    platform: str,
    account: str,
    profile: str = "",
    headless: bool = True,
    min_liked: int | None = None,
    posted_from: str = "",
    posted_to: str = "",
) -> dict:
    get_platform(platform)
    spec = get_capture_spec(platform)
    account = validate_account_name(account)
    profile = (profile or "").strip()
    if profile and not spec.supports_profile:
        raise ValueError(f"{get_platform(platform).name} 目前只抓取当前登录账号的作品，不用填写主页")
    posted_from = parse_posted_bound(posted_from, end=False)
    posted_to = parse_posted_bound(posted_to, end=True)
    if posted_from and posted_to and posted_from > posted_to:
        raise ValueError("创建时间的开始不能晚于结束")
    cookie = _cookie(platform, account)
    if profile and platform == "xiaohongshu":
        target_id, page_url = await resolve_xhs_profile(profile, cookie)
        markers = ("/api/sns/web/v1/user_posted",)
    else:
        target_id = "self"
        page_url = spec.works_page
        markers = spec.markers
    payloads = await collect_json_from_page(
        cookie,
        page_url=page_url,
        url_markers=markers,
        headless=headless,
        settle_seconds=8.0,
    )
    items: list[dict] = []
    seen: set[str] = set()
    for payload in payloads:
        for item in extract_capture_items(payload, platform):
            if item["item_id"] in seen:
                continue
            seen.add(item["item_id"])
            items.append(item)
    filtered = min_liked is not None or bool(posted_from or posted_to)
    matched = [
        item
        for item in items
        if matches_capture_filter(item, min_liked=min_liked, posted_from=posted_from, posted_to=posted_to)
    ]
    if items:
        status = "success"
        message = filter_message(len(items), len(matched), filtered=filtered)
    else:
        status = "empty"
        message = filter_message(0, 0, filtered=filtered)
    inserted, updated = upsert_items(
        platform=platform,
        viewer_account=account,
        target_id=target_id,
        profile_url=page_url,
        items=items,
        status=status,
        message=message,
    )
    return {
        "platform": platform,
        "viewer_account": account,
        "target_id": target_id,
        "profile_url": page_url,
        "status": status,
        "message": message,
        "scanned": len(items),
        "matched": len(matched),
        "inserted": inserted,
        "updated": updated,
        "author": next((item["author"] for item in items if item.get("author")), ""),
    }
