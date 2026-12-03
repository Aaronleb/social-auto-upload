"""Playwright helpers for interaction-center sync."""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

from patchright.async_api import async_playwright

from web_api.services.inbox_extract import extract_comments, extract_conversations


async def open_storage_context(
    account_file: Path,
    *,
    headless: bool = True,
):
    playwright = await async_playwright().start()
    browser = await playwright.chromium.launch(
        headless=headless,
        channel="chromium",
        args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
    )
    context = await browser.new_context(
        storage_state=str(account_file),
        viewport={"width": 1440, "height": 960},
    )
    return playwright, browser, context


async def collect_json_from_page(
    account_file: Path,
    *,
    page_url: str,
    url_markers: tuple[str, ...],
    headless: bool = True,
    settle_seconds: float = 5.0,
    max_responses: int = 40,
) -> list[Any]:
    """Open a creator page and capture JSON responses matching URL markers.

    Waits for the first matching response then drains briefly, instead of always
    sleeping the full settle window (major sync latency win).
    """
    playwright = browser = context = None
    try:
        playwright, browser, context = await open_storage_context(
            account_file, headless=headless
        )
        page = await context.new_page()
        captured: list[Any] = []

        def on_response(response) -> None:
            url = str(getattr(response, "url", "") or "")
            if any(marker in url for marker in url_markers):
                captured.append(response)

        page.on("response", on_response)
        await page.goto(page_url, wait_until="domcontentloaded", timeout=60_000)
        current = str(page.url or "").lower()
        if "login" in current or "passport" in current:
            raise RuntimeError("登录已失效，请先在账号管理重新扫码登录")

        # Early-exit: once we see a hit, wait a short drain window then stop.
        deadline = asyncio.get_running_loop().time() + max(settle_seconds, 1.0)
        saw_hit = False
        while asyncio.get_running_loop().time() < deadline:
            if captured and not saw_hit:
                saw_hit = True
                # Allow a couple more sibling list responses to land.
                await asyncio.sleep(1.2)
                break
            await asyncio.sleep(0.25)
        if not saw_hit:
            # No marker hit yet — brief extra grace, then return whatever we have.
            await asyncio.sleep(min(1.5, settle_seconds))

        payloads: list[Any] = []
        for response in captured[-max_responses:]:
            try:
                payloads.append(await response.json())
            except Exception:  # noqa: BLE001
                continue
        return payloads
    finally:
        if context is not None:
            await context.close()
        if browser is not None:
            await browser.close()
        if playwright is not None:
            await playwright.stop()


async def collect_with_parser(
    account_file: Path,
    *,
    page_url: str,
    url_markers: tuple[str, ...],
    parser: Callable[[Any], list[dict]],
    headless: bool = True,
    settle_seconds: float = 5.0,
) -> list[dict]:
    payloads = await collect_json_from_page(
        account_file,
        page_url=page_url,
        url_markers=url_markers,
        headless=headless,
        settle_seconds=settle_seconds,
    )
    items: list[dict] = []
    for payload in payloads:
        items.extend(parser(payload))
    # de-dupe by primary key field
    unique: dict[str, dict] = {}
    for item in items:
        key = (
            item.get("comment_id")
            or item.get("conv_id")
            or item.get("msg_id")
            or str(abs(hash(str(item))))
        )
        unique.setdefault(str(key), item)
    return list(unique.values())


async def collect_comments(
    account_file: Path,
    *,
    page_url: str,
    url_markers: tuple[str, ...],
    headless: bool = True,
) -> list[dict]:
    return await collect_with_parser(
        account_file,
        page_url=page_url,
        url_markers=url_markers,
        parser=extract_comments,
        headless=headless,
    )


async def collect_conversations(
    account_file: Path,
    *,
    page_url: str,
    url_markers: tuple[str, ...],
    headless: bool = True,
) -> list[dict]:
    return await collect_with_parser(
        account_file,
        page_url=page_url,
        url_markers=url_markers,
        parser=extract_conversations,
        headless=headless,
        settle_seconds=6.0,
    )

