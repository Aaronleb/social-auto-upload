"""Account listing against cookies/{platform}_{account}.json."""
from __future__ import annotations

from pathlib import Path

from conf import BASE_DIR
from sau_commands.arguments import resolve_account_file
from sau_commands.alipay import check_alipay_account
from sau_commands.baijiahao import check_baijiahao_account
from sau_commands.bilibili import check_bilibili_account
from sau_commands.douyin import check_douyin_account
from sau_commands.hupu import check_hupu_account
from sau_commands.kuaishou import check_kuaishou_account
from sau_commands.tencent import check_tencent_account
from sau_commands.weibo import check_weibo_account
from sau_commands.xiaohongshu import check_xiaohongshu_account
from web_api.platforms import PLATFORMS, get_platform

CHECKERS = {
    "douyin": check_douyin_account,
    "kuaishou": check_kuaishou_account,
    "xiaohongshu": check_xiaohongshu_account,
    "tencent": check_tencent_account,
    "bilibili": check_bilibili_account,
    "weibo": check_weibo_account,
    "baijiahao": check_baijiahao_account,
    "alipay": check_alipay_account,
    "hupu": check_hupu_account,
}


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
    checker = CHECKERS[platform]
    account_file = resolve_account_file(platform, account)
    if not account_file.exists():
        return {
            "platform": platform,
            "account": account,
            "path": str(account_file),
            "valid": False,
            "status": "missing",
        }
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
