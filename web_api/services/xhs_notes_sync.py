"""Fetch one Xiaohongshu profile's public notes with an existing SAU cookie."""
from __future__ import annotations

from sau_commands.arguments import resolve_account_file, validate_account_name
from web_api.services.inbox_browser import collect_json_from_page
from web_api.services.xhs_notes_db import upsert_notes
from web_api.services.xhs_notes_extract import extract_user_notes, parse_xhs_profile

USER_POSTED_MARKERS = ("/api/sns/web/v1/user_posted",)


def _cookie(account: str):
    path = resolve_account_file("xiaohongshu", account)
    if not path.exists() or path.stat().st_size < 8:
        raise FileNotFoundError(f"小红书账号 {account} 还没有登录，请先在账号管理扫码")
    return path


async def sync_profile(
    *,
    account: str,
    profile: str,
    headless: bool = True,
) -> dict:
    account = validate_account_name(account)
    user_id, profile_url = parse_xhs_profile(profile)
    cookie = _cookie(account)
    payloads = await collect_json_from_page(
        cookie,
        page_url=profile_url,
        url_markers=USER_POSTED_MARKERS,
        headless=headless,
        settle_seconds=8.0,
    )
    notes: list[dict] = []
    seen: set[str] = set()
    for payload in payloads:
        for note in extract_user_notes(payload):
            if note["note_id"] in seen:
                continue
            seen.add(note["note_id"])
            notes.append(note)
    if notes:
        status = "success"
        message = f"抓到 {len(notes)} 条笔记"
    else:
        status = "empty"
        message = "页面已打开，但没有拦截到笔记列表。确认主页链接，或关闭无头模式再试一次"
    inserted, updated = upsert_notes(
        viewer_account=account,
        user_id=user_id,
        profile_url=profile_url,
        notes=notes,
        status=status,
        message=message,
    )
    return {
        "viewer_account": account,
        "user_id": user_id,
        "profile_url": profile_url,
        "status": status,
        "message": message,
        "scanned": len(notes),
        "inserted": inserted,
        "updated": updated,
        "author": next((note["author"] for note in notes if note.get("author")), ""),
    }
