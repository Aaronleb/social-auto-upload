"""Turn a Xiaohongshu profile link, user id, 小红书号, or nickname into a profile URL.

Direct ids and official profile links stay local. A 小红书号 or nickname is
resolved with the already logged-in cookie by reading the user-search response.
"""
from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any
from urllib.parse import quote

from web_api.services.inbox_browser import open_storage_context
from web_api.services.xhs_notes_extract import parse_xhs_profile

_USER_ID_RE = re.compile(r"^[0-9A-Za-z]{16,32}$")
_RED_ID_RE = re.compile(r"^[0-9]{5,15}$")
_SEARCH_PAGE = "https://www.xiaohongshu.com/search_result?keyword={keyword}&source=web_search_result_notes"


def _text(value: Any) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(int(value) if isinstance(value, float) and value.is_integer() else value)
    return ""


def _walk(value: Any):
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from _walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk(item)


def _compact(value: str) -> str:
    return re.sub(r"\s+", "", value).casefold()


def extract_search_users(payload: Any) -> list[dict[str, str]]:
    found: dict[str, dict[str, str]] = {}
    for item in _walk(payload):
        red_id = _text(item.get("red_id") or item.get("redId"))
        user_id = _text(item.get("user_id") or item.get("userId"))
        if not _USER_ID_RE.match(user_id) and red_id:
            user_id = _text(item.get("id"))
        if not _USER_ID_RE.match(user_id):
            continue
        nickname = _text(item.get("nickname") or item.get("nick_name"))
        if not nickname and red_id:
            nickname = _text(item.get("name"))
        if not nickname and not red_id:
            continue
        slot = found.setdefault(user_id, {"user_id": user_id, "nickname": "", "red_id": ""})
        if nickname and not slot["nickname"]:
            slot["nickname"] = nickname
        if red_id and not slot["red_id"]:
            slot["red_id"] = red_id
    return list(found.values())


def pick_search_user(users: list[dict[str, str]], query: str) -> dict[str, str]:
    text = query.strip()
    compact = _compact(text)
    if _RED_ID_RE.fullmatch(text):
        hits = [user for user in users if user.get("red_id") == text]
    else:
        exact = [user for user in users if _compact(user.get("nickname") or "") == compact]
        hits = exact or [user for user in users if compact and compact in _compact(user.get("nickname") or "")]
    unique: dict[str, dict[str, str]] = {}
    for user in hits:
        unique.setdefault(user["user_id"], user)
    if len(unique) == 1:
        return next(iter(unique.values()))
    if not unique:
        raise ValueError("没有找到这个小红书账号，请改用小红书号或主页链接")
    raise ValueError("找到多个账号，请改用小红书号或主页链接")


def _profile_url(user_id: str) -> str:
    return f"https://www.xiaohongshu.com/user/profile/{user_id}"


async def _search_user(query: str, cookie: Path) -> dict[str, str]:
    keyword = quote(query.strip(), safe="")
    playwright = browser = context = None
    try:
        playwright, browser, context = await open_storage_context(cookie, headless=True)
        page = await context.new_page()
        payloads: list[Any] = []
        page.on("response", lambda response: asyncio.create_task(_keep(response, payloads)))
        await page.goto(_SEARCH_PAGE.format(keyword=keyword), wait_until="domcontentloaded", timeout=60_000)
        current = str(page.url or "").lower()
        if "login" in current or "passport" in current:
            raise RuntimeError("登录已失效，请先在账号管理重新扫码登录")
        user_tab = page.get_by_text("用户", exact=True)
        if await user_tab.count():
            await user_tab.first.click(timeout=5_000)
        deadline = asyncio.get_running_loop().time() + 8
        while asyncio.get_running_loop().time() < deadline and not payloads:
            await asyncio.sleep(0.25)
        await asyncio.sleep(0.8)
        users: list[dict[str, str]] = []
        for response in payloads:
            try:
                users.extend(extract_search_users(await response.json()))
            except Exception:  # noqa: BLE001
                continue
        if not users:
            raise ValueError("没有打开到用户搜索结果，请改用主页链接")
        return pick_search_user(users, query)
    finally:
        if context is not None:
            await context.close()
        if browser is not None:
            await browser.close()
        if playwright is not None:
            await playwright.stop()


async def _keep(response, payloads: list) -> None:
    url = str(getattr(response, "url", "") or "")
    if "search/usersearch" in url:
        payloads.append(response)


async def resolve_xhs_profile(profile: str, cookie: Path) -> tuple[str, str]:
    text = (profile or "").strip()
    if not text:
        raise ValueError("请填写小红书号、昵称、用户 ID 或主页链接")
    if "://" in text or text.startswith("//") or _USER_ID_RE.fullmatch(text):
        return parse_xhs_profile(text)
    if any(char in text for char in "\n\r\t\\/") or len(text) > 40:
        raise ValueError("请填写小红书号、昵称、用户 ID 或主页链接")
    found = await _search_user(text, cookie)
    return found["user_id"], _profile_url(found["user_id"])
