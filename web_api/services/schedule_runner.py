"""Run one pull schedule with the existing capture and inbox sync."""
from __future__ import annotations

import asyncio
import logging

from web_api.services import schedule_db
from web_api.services.capture_sync import sync_capture
from web_api.services.inbox_sync import (
    SUPPORTED_COMMENT_PLATFORMS,
    SUPPORTED_DM_PLATFORMS,
    sync_comments,
    sync_dms,
)

logger = logging.getLogger(__name__)

_RUN_LOCK = asyncio.Lock()


def busy() -> bool:
    return _RUN_LOCK.locked()


async def execute(schedule: dict) -> dict:
    """Pull the kinds selected on a schedule that is already marked running."""
    async with _RUN_LOCK:
        started = schedule_db._stamp()
        try:
            status, message = await _pull(schedule)
        except Exception as exc:  # noqa: BLE001
            logger.exception("scheduled pull failed: %s/%s", schedule.get("platform"), schedule.get("account"))
            status, message = "failed", str(exc)
        return schedule_db.finish_run(schedule, status=status, message=message, started_at=started)


async def _pull(schedule: dict) -> tuple[str, str]:
    platform = schedule["platform"]
    account = schedule["account"]
    headless = bool(schedule.get("headless", True))
    notes: list[str] = []
    failed = False

    if schedule.get("pull_metrics"):
        try:
            result = await sync_capture(platform=platform, account=account, headless=headless)
            notes.append(f"作品：{result.get('message') or result.get('status') or '完成'}")
        except Exception as exc:  # noqa: BLE001
            failed = True
            notes.append(f"作品失败：{exc}")

    if schedule.get("pull_comments"):
        if platform not in SUPPORTED_COMMENT_PLATFORMS:
            notes.append("评论：该平台暂不支持")
        else:
            result = await sync_comments(platform, account, headless=headless)
            if result.get("status") == "failed":
                failed = True
            notes.append(f"评论：{result.get('message') or result.get('status') or '完成'}")

    if schedule.get("pull_messages"):
        if platform not in SUPPORTED_DM_PLATFORMS:
            notes.append("私信：该平台暂不支持")
        else:
            result = await sync_dms(platform, account, headless=headless)
            if result.get("status") == "failed":
                failed = True
            notes.append(f"私信：{result.get('message') or result.get('status') or '完成'}")

    if not notes:
        return "failed", "没有可执行的拉取内容"
    return ("failed" if failed else "success"), "；".join(notes)
