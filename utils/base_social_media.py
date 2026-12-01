from __future__ import annotations

import sys
from pathlib import Path
from typing import List

from conf import BASE_DIR

SOCIAL_MEDIA_DOUYIN = "douyin"
SOCIAL_MEDIA_TENCENT = "tencent"
SOCIAL_MEDIA_TIKTOK = "tiktok"
SOCIAL_MEDIA_BILIBILI = "bilibili"
SOCIAL_MEDIA_KUAISHOU = "kuaishou"


def get_supported_social_media() -> List[str]:
    return [SOCIAL_MEDIA_DOUYIN, SOCIAL_MEDIA_TENCENT, SOCIAL_MEDIA_TIKTOK, SOCIAL_MEDIA_KUAISHOU]


def get_cli_action() -> List[str]:
    return ["upload", "login", "watch"]


def _desktop_platform_fragment() -> str:
    if sys.platform == "darwin":
        return "Macintosh; Intel Mac OS X 10_15_7"
    if sys.platform.startswith("win"):
        return "Windows NT 10.0; Win64; x64"
    return "X11; Linux x86_64"


def desktop_chrome_user_agent(browser_version: str = "") -> str:
    """拼一个真实桌面 Chrome UA。

    无头 chromium 的 UA 里带 ``HeadlessChrome/``，小红书等站点的风控会直接据此
    拒绝登录二维码接口（HTTP 461 / code 300012，表现是二维码 <img> 的 src 永远为空）。
    """
    version = (browser_version or "").strip() or "145.0.0.0"
    return (
        f"Mozilla/5.0 ({_desktop_platform_fragment()}) AppleWebKit/537.36 "
        f"(KHTML, like Gecko) Chrome/{version} Safari/537.36"
    )


async def set_init_script(context):
    stealth_js_path = Path(BASE_DIR / "utils/stealth.min.js")
    await context.add_init_script(path=stealth_js_path)
    return context


async def create_browser_context(
    browser,
    *,
    headless: bool = True,
    storage_state=None,
    **context_options,
):
    """创建带反检测 init script 的浏览器上下文。

    无头模式下统一改写 UA（去掉 ``HeadlessChrome``）：不少站点的风控按 UA 判定
    自动化流量，命中后登录二维码接口直接失败。可见模式保留浏览器原生 UA，
    除非调用方显式传 ``user_agent``。
    """
    options = dict(context_options)
    if headless:
        options.setdefault(
            "user_agent",
            desktop_chrome_user_agent(getattr(browser, "version", "") or ""),
        )
        options.setdefault("viewport", {"width": 1920, "height": 1080})
    options.setdefault("locale", "zh-CN")
    options.setdefault("timezone_id", "Asia/Shanghai")
    if storage_state is not None:
        options["storage_state"] = storage_state

    context = await browser.new_context(**options)
    return await set_init_script(context)
