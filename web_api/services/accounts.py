"""Account listing against cookies/{platform}_{account}.json."""
from __future__ import annotations

from __future__ import annotations

import importlib
from pathlib import Path

from conf import BASE_DIR
from sau_commands.arguments import resolve_account_file
from utils.base_social_media import account_file_lock
from web_api.platforms import PLATFORMS, get_platform

# 校验函数按需导入：控制面（列表/统计）启动时不加载 patchright / cv2 等重依赖
CHECKER_TARGETS = {
    "douyin": ("sau_commands.douyin", "check_douyin_account"),
    "kuaishou": ("sau_commands.kuaishou", "check_kuaishou_account"),
    "xiaohongshu": ("sau_commands.xiaohongshu", "check_xiaohongshu_account"),
    "tencent": ("sau_commands.tencent", "check_tencent_account"),
    "bilibili": ("sau_commands.bilibili", "check_bilibili_account"),
    "weibo": ("sau_commands.weibo", "check_weibo_account"),
    "baijiahao": ("sau_commands.baijiahao", "check_baijiahao_account"),
    "alipay": ("sau_commands.alipay", "check_alipay_account"),
    "hupu": ("sau_commands.hupu", "check_hupu_account"),
}


def get_checker(platform: str):
    """按平台懒加载校验函数（首次校验时才引入浏览器栈）。"""
    module_name, func_name = CHECKER_TARGETS[platform]
    return getattr(importlib.import_module(module_name), func_name)


def list_cookie_accounts() -> list[dict]:
    cookies_dir = Path(BASE_DIR) / "cookies"
    cookies_dir.mkdir(exist_ok=True)
    accounts: list[dict] = []
    for platform_id, info in PLATFORMS.items():
        prefix = f"{platform_id}_"
        for path in sorted(cookies_dir.glob(f"{prefix}*.json")):
            account_name = path.stem[len(prefix) :]
            if not account_name:
                continue
            accounts.append(
                {
                    "platform": platform_id,
                    "platform_name": info.name,
                    "account": account_name,
                    "path": str(path),
                    "exists": path.is_file(),
                    "status": "unknown",
                    "web_login": info.web_login,
                }
            )
    return accounts


async def check_account(platform: str, account: str) -> dict:
    get_platform(platform)
    checker = get_checker(platform)
    account_file = resolve_account_file(platform, account)
    if not account_file.exists():
        return {
            "platform": platform,
            "account": account,
            "path": str(account_file),
            "valid": False,
            "status": "missing",
        }
    async with account_file_lock(account_file):
        valid = await checker(account)
    return {
        "platform": platform,
        "account": account,
        "path": str(account_file),
        "valid": bool(valid),
        "status": "valid" if valid else "invalid",
    }


async def list_accounts(validate: bool = False) -> list[dict]:
    accounts = list_cookie_accounts()
    if not validate:
        return accounts
    checked: list[dict] = []
    for item in accounts:
        result = await check_account(item["platform"], item["account"])
        checked.append({**item, **result})
    return checked


def delete_account(platform: str, account: str) -> bool:
    get_platform(platform)
    account_file = resolve_account_file(platform, account)
    if not account_file.exists():
        return False
    account_file.unlink()
    return True
