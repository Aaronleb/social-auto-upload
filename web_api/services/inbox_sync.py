"""Orchestrate comment / DM sync for logged-in creator accounts.

Capability model mirrors CreatorHub / FlowOps-style ops consoles:
read own comments and private messages into a local unified inbox using
existing SAU cookie files. Implementations are original to this repo.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from sau_commands.arguments import resolve_account_file, validate_account_name
from web_api.platforms import get_platform
from web_api.services import inbox_store
from web_api.services.inbox_browser import collect_comments, collect_conversations

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class InboxTarget:
    platform: str
    comment_page: str | None = None
    comment_markers: tuple[str, ...] = ()
    dm_page: str | None = None
    dm_markers: tuple[str, ...] = ()


# Creator-center / main-site pages used for network interception.
INBOX_TARGETS: dict[str, InboxTarget] = {
    "douyin": InboxTarget(
        platform="douyin",
        comment_page="https://creator.douyin.com/creator-micro/interactive/comment",
        comment_markers=(
            "/janus/douyin/creator/pc/comment",
            "/comment/list",
            "/interactive/comment",
        ),
        dm_page="https://creator.douyin.com/creator-micro/data/following/chat",
        dm_markers=(
            "/im/",
            "/message",
            "/conversation",
            "/chat",
            "frontier",
        ),
    ),
    "xiaohongshu": InboxTarget(
        platform="xiaohongshu",
        comment_page="https://creator.xiaohongshu.com/creator/notes",
        comment_markers=(
            "/api/galaxy/creator/comment",
            "/web_api/sns/v2/comment",
            "/creator/comment",
            "/comment/page",
        ),
        # Main-site chat holds real user DMs (not professional-message pool).
        dm_page="https://www.xiaohongshu.com/chat",
        dm_markers=(
            "/api/im/",
            "/api/sns/web/v1/im",
            "/chat",
            "/message",
            "/conversation",
        ),
    ),
    "tencent": InboxTarget(
        platform="tencent",
        comment_page="https://channels.weixin.qq.com/platform/post/comment",
        comment_markers=("/post/comment", "/comment/list", "/comment"),
        dm_page="https://channels.weixin.qq.com/platform/private_msg",
        dm_markers=("/private_msg", "/message", "/chat", "/conversation"),
    ),
    "kuaishou": InboxTarget(
        platform="kuaishou",
        comment_page="https://cp.kuaishou.com/article/manage/video",
        comment_markers=("/comment", "/photo/comment"),
        dm_page=None,
        dm_markers=(),
    ),
}

SUPPORTED_COMMENT_PLATFORMS = tuple(
    pid for pid, t in INBOX_TARGETS.items() if t.comment_page
)
SUPPORTED_DM_PLATFORMS = tuple(pid for pid, t in INBOX_TARGETS.items() if t.dm_page)


def _cookie_path(platform: str, account: str) -> Path:
    path = resolve_account_file(platform, account)
    if not path.exists() or path.stat().st_size < 8:
        raise FileNotFoundError(f"账号 cookie 不存在：{platform}/{account}，请先扫码登录")
    return path


def capabilities() -> dict:
    return {
        "comments": [
            {
                "id": pid,
                "name": get_platform(pid).name,
                "page": INBOX_TARGETS[pid].comment_page,
            }
            for pid in SUPPORTED_COMMENT_PLATFORMS
        ],
        "dms": [
            {
                "id": pid,
                "name": get_platform(pid).name,
                "page": INBOX_TARGETS[pid].dm_page,
            }
            for pid in SUPPORTED_DM_PLATFORMS
        ],
        "notes": [
            "基于本机 Cookie + 浏览器拦截创作者后台接口同步，不依赖官方开放平台资质",
            "抖音作品列表默认浏览器同步；可选 SAU_DOUYIN_OPEN_CLI=1 后优先本机 douyin-open-cli。评论/私信仍走浏览器",
            "能力模型参考 CreatorHub / FlowOps 等开源运营台，实现为本仓库独立代码",
            "平台改版可能导致同步为空；届时需重新登录或更新页面选择器/接口特征",
            "当前为只读同步；回复评论/私信将在后续迭代接入",
        ],
    }


async def sync_comments(
    platform: str,
    account: str,
    *,
    headless: bool = True,
    run_id: str | None = None,
) -> dict:
    get_platform(platform)
    account = validate_account_name(account)
    target = INBOX_TARGETS.get(platform)
    if not target or not target.comment_page:
        raise ValueError(f"平台 {platform} 暂不支持评论同步")

    run = (
        inbox_store.get_sync_run(run_id)
        if run_id
        else inbox_store.create_sync_run(kind="comments", platform=platform, account=account)
    )
    run_id = run["id"]
    try:
        cookie = _cookie_path(platform, account)
        comments = await collect_comments(
            cookie,
            page_url=target.comment_page,
            url_markers=target.comment_markers,
            headless=headless,
        )
        inserted, updated = inbox_store.upsert_comments(platform, account, comments)
        return inbox_store.finish_sync_run(
            run_id,
            status="success",
            message=f"同步评论 {len(comments)} 条",
            inserted=inserted,
            updated=updated,
            scanned=len(comments),
        ) or {}
    except Exception as exc:  # noqa: BLE001
        logger.exception("comment sync failed: %s/%s", platform, account)
        return inbox_store.finish_sync_run(
            run_id,
            status="failed",
            message=str(exc),
        ) or {}


async def sync_dms(
    platform: str,
    account: str,
    *,
    headless: bool = True,
    run_id: str | None = None,
) -> dict:
    get_platform(platform)
    account = validate_account_name(account)
    target = INBOX_TARGETS.get(platform)
    if not target or not target.dm_page:
        raise ValueError(f"平台 {platform} 暂不支持私信同步")

    run = (
        inbox_store.get_sync_run(run_id)
        if run_id
        else inbox_store.create_sync_run(kind="dms", platform=platform, account=account)
    )
    run_id = run["id"]
    try:
        cookie = _cookie_path(platform, account)
        conversations = await collect_conversations(
            cookie,
            page_url=target.dm_page,
            url_markers=target.dm_markers,
            headless=headless,
        )
        inserted, updated = inbox_store.upsert_conversations(platform, account, conversations)
        return inbox_store.finish_sync_run(
            run_id,
            status="success",
            message=f"同步会话 {len(conversations)} 个",
            inserted=inserted,
            updated=updated,
            scanned=len(conversations),
        ) or {}
    except Exception as exc:  # noqa: BLE001
        logger.exception("dm sync failed: %s/%s", platform, account)
        return inbox_store.finish_sync_run(
            run_id,
            status="failed",
            message=str(exc),
        ) or {}
