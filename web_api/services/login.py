"""Login flows with SSE-friendly QR callbacks, timeout and cancel."""
from __future__ import annotations

import asyncio
import importlib
import json
import logging
import time
from typing import AsyncIterator

from sau_commands.arguments import resolve_account_file
from utils.base_social_media import account_file_lock
from web_api.platforms import get_platform

logger = logging.getLogger(__name__)

# 扫码登录函数按需导入：仅真正登录时才加载浏览器栈
LOGIN_TARGETS = {
    "douyin": ("sau_commands.douyin", "login_douyin_account"),
    "kuaishou": ("sau_commands.kuaishou", "login_kuaishou_account"),
    "xiaohongshu": ("sau_commands.xiaohongshu", "login_xiaohongshu_account"),
    "tencent": ("sau_commands.tencent", "login_tencent_account"),
    "weibo": ("sau_commands.weibo", "login_weibo_account"),
    "baijiahao": ("sau_commands.baijiahao", "login_baijiahao_account"),
    "alipay": ("sau_commands.alipay", "login_alipay_account"),
    "hupu": ("sau_commands.hupu", "login_hupu_account"),
}


def get_login_func(platform: str):
    module_name, func_name = LOGIN_TARGETS[platform]
    return getattr(importlib.import_module(module_name), func_name)

# Bilibili login is interactive TTY-only; web returns guidance instead.
LOGIN_TIMEOUT_SECONDS = 300


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def login_event_stream(
    platform: str,
    account: str,
    headless: bool = True,
    timeout_seconds: int = LOGIN_TIMEOUT_SECONDS,
    cancel_event: asyncio.Event | None = None,
) -> AsyncIterator[str]:
    info = get_platform(platform)
    if platform == "bilibili":
        yield _sse(
            "error",
            {
                "message": (
                    "B站登录需在本地终端执行："
                    f"`sau bilibili login --account {account}`。"
                    "完成后刷新账号列表即可发布。"
                ),
                "status": "cli_required",
            },
        )
        return

    if platform not in LOGIN_TARGETS:
        yield _sse("error", {"message": f"平台 {info.name} 暂不支持网页扫码登录"})
        return

    login_fn = get_login_func(platform)
    queue: asyncio.Queue[tuple[str, dict] | None] = asyncio.Queue()

    async def qrcode_callback(payload: dict) -> None:
        await queue.put(
            (
                "qrcode",
                {
                    "image_data_url": payload.get("image_data_url") or "",
                    "image_path": payload.get("image_path") or "",
                },
            )
        )

    async def runner() -> None:
        try:
            async with account_file_lock(resolve_account_file(platform, account)):
                result = await login_fn(account, headless=headless, qrcode_callback=qrcode_callback)
            if result.get("success"):
                await queue.put(
                    (
                        "success",
                        {
                            "message": result.get("message") or "login ok",
                            "account_file": result.get("account_file") or "",
                            "status": result.get("status") or "ok",
                        },
                    )
                )
            else:
                await queue.put(
                    (
                        "error",
                        {
                            "message": result.get("message") or "login failed",
                            "status": result.get("status") or "failed",
                        },
                    )
                )
        except asyncio.CancelledError:
            try:
                await queue.put(("error", {"message": "登录已取消", "status": "cancelled"}))
            except Exception:  # noqa: BLE001
                pass
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("Login failed for %s/%s", platform, account)
            await queue.put(("error", {"message": str(exc)}))
        finally:
            await queue.put(None)

    yield _sse(
        "status",
        {
            "message": "starting login",
            "platform": platform,
            "account": account,
            "timeout_seconds": timeout_seconds,
        },
    )
    task = asyncio.create_task(runner())
    timed_out = False
    cancelled = False
    deadline = time.monotonic() + timeout_seconds
    try:
        while True:
            if cancel_event and cancel_event.is_set():
                cancelled = True
                yield _sse("error", {"message": "登录已取消", "status": "cancelled"})
                break

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                timed_out = True
                yield _sse(
                    "error",
                    {
                        "message": f"登录超时（{timeout_seconds}s），请重试",
                        "status": "timeout",
                    },
                )
                break

            get_task = asyncio.create_task(queue.get())
            waiters: set[asyncio.Task] = {get_task}
            cancel_waiter: asyncio.Task | None = None
            if cancel_event is not None:
                cancel_waiter = asyncio.create_task(cancel_event.wait())
                waiters.add(cancel_waiter)

            done, pending = await asyncio.wait(
                waiters,
                timeout=min(remaining, 1.0),
                return_when=asyncio.FIRST_COMPLETED,
            )
            for pending_task in pending:
                pending_task.cancel()
                try:
                    await pending_task
                except asyncio.CancelledError:
                    pass

            if cancel_waiter is not None and cancel_waiter in done:
                cancelled = True
                get_task.cancel()
                try:
                    await get_task
                except asyncio.CancelledError:
                    pass
                yield _sse("error", {"message": "登录已取消", "status": "cancelled"})
                break

            if not done:
                # poll interval elapsed; re-check deadline / cancel
                get_task.cancel()
                try:
                    await get_task
                except asyncio.CancelledError:
                    pass
                continue

            if get_task not in done:
                continue

            item = get_task.result()
            if item is None:
                break
            event, data = item
            yield _sse(event, data)
    finally:
        if not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            except Exception:  # noqa: BLE001
                logger.exception("Error while cancelling login task")
        if timed_out:
            logger.info("Login timed out for %s/%s", platform, account)
        if cancelled:
            logger.info("Login cancelled for %s/%s", platform, account)
