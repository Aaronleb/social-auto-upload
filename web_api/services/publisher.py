"""Map web publish payloads onto sau_commands upload helpers."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from sau_commands.alipay import AlipayVideoUploadRequest, upload_alipay_video
from sau_commands.arguments import SCHEDULE_FORMAT, parse_schedule, resolve_account_file
from sau_commands.baijiahao import BaijiahaoVideoUploadRequest, upload_baijiahao_video
from sau_commands.bilibili import BilibiliVideoUploadRequest, upload_bilibili_video
from sau_commands.douyin import (
    DOUYIN_PUBLISH_STRATEGY_IMMEDIATE,
    DOUYIN_PUBLISH_STRATEGY_SCHEDULED,
    DouyinNoteUploadRequest,
    DouyinVideoUploadRequest,
    upload_note as douyin_upload_note,
    upload_video as douyin_upload_video,
)
from sau_commands.hupu import HupuVideoUploadRequest, upload_hupu_video
from sau_commands.kuaishou import (
    KUAISHOU_PUBLISH_STRATEGY_IMMEDIATE,
    KUAISHOU_PUBLISH_STRATEGY_SCHEDULED,
    KuaishouNoteUploadRequest,
    KuaishouVideoUploadRequest,
    upload_kuaishou_note,
    upload_kuaishou_video,
)
from sau_commands.tencent import (
    TENCENT_PUBLISH_STRATEGY_IMMEDIATE,
    TENCENT_PUBLISH_STRATEGY_SCHEDULED,
    TencentVideoUploadRequest,
    upload_tencent_video,
)
from sau_commands.weibo import WeiboVideoUploadRequest, upload_weibo_video
from sau_commands.xiaohongshu import (
    XIAOHONGSHU_PUBLISH_STRATEGY_IMMEDIATE,
    XIAOHONGSHU_PUBLISH_STRATEGY_SCHEDULED,
    XiaohongshuNoteUploadRequest,
    XiaohongshuVideoUploadRequest,
    upload_xiaohongshu_note,
    upload_xiaohongshu_video,
)
from web_api.platforms import get_platform
from web_api.services.media_store import resolve_media_path
from utils.base_social_media import account_file_lock

SCHEDULE_FORMAT_HELP = SCHEDULE_FORMAT


def _publish_date(schedule: str | None) -> datetime | int:
    if not schedule:
        return 0
    return parse_schedule(schedule)


def _tags(raw: list[str] | str | None) -> list[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [part.strip().lstrip("#") for part in raw.split(",") if part.strip()]
    return [str(tag).strip().lstrip("#") for tag in raw if str(tag).strip()]


def _optional_media(media_id: str | None) -> Path | None:
    if not media_id:
        return None
    return resolve_media_path(media_id)


async def run_publish_job(payload: dict) -> dict:
    account_file = resolve_account_file(payload["platform"], payload["account"])
    async with account_file_lock(account_file):
        return await _run_publish_job(payload)


async def _run_publish_job(payload: dict) -> dict:
    platform = payload["platform"]
    action = payload["action"]
    account = payload["account"]
    title = payload["title"]
    desc = payload.get("desc") or ""
    note = payload.get("note") or desc
    tags = _tags(payload.get("tags"))
    schedule = payload.get("schedule")
    publish_date = _publish_date(schedule)
    headless = bool(payload.get("headless", True))
    debug = bool(payload.get("debug", False))

    info = get_platform(platform)
    if action == "upload-note" and not info.supports_note:
        raise ValueError(f"Platform {platform} does not support upload-note")

    if action == "upload-video":
        file_id = payload.get("file_id")
        if not file_id:
            raise ValueError("file_id is required for upload-video")
        video_file = resolve_media_path(file_id)
        account_file = await _upload_video(
            platform=platform,
            account=account,
            video_file=video_file,
            title=title,
            description=desc,
            tags=tags,
            publish_date=publish_date,
            headless=headless,
            debug=debug,
            payload=payload,
        )
        return {
            "platform": platform,
            "action": action,
            "account": account,
            "account_file": str(account_file),
            "file": str(video_file),
            "scheduled": bool(schedule),
            "schedule": schedule,
        }

    if action == "upload-note":
        image_ids = payload.get("image_ids") or []
        if not image_ids:
            raise ValueError("image_ids is required for upload-note")
        image_files = [resolve_media_path(image_id) for image_id in image_ids]
        account_file = await _upload_note(
            platform=platform,
            account=account,
            image_files=image_files,
            title=title,
            note=note,
            tags=tags,
            publish_date=publish_date,
            headless=headless,
            debug=debug,
            payload=payload,
        )
        return {
            "platform": platform,
            "action": action,
            "account": account,
            "account_file": str(account_file),
            "images": [str(path) for path in image_files],
            "scheduled": bool(schedule),
            "schedule": schedule,
        }

    raise ValueError(f"Unsupported action: {action}")


async def _upload_video(
    *,
    platform: str,
    account: str,
    video_file: Path,
    title: str,
    description: str,
    tags: list[str],
    publish_date: datetime | int,
    headless: bool,
    debug: bool,
    payload: dict,
) -> Path:
    scheduled = isinstance(publish_date, datetime)
    thumbnail = _optional_media(payload.get("thumbnail_id"))
    thumbnail_landscape = _optional_media(payload.get("thumbnail_landscape_id"))
    thumbnail_portrait = _optional_media(payload.get("thumbnail_portrait_id"))
    collection = payload.get("collection") or None
    declaration = payload.get("declaration") or None

    if platform == "douyin":
        request = DouyinVideoUploadRequest(
            account_name=account,
            video_file=video_file,
            title=title,
            description=description,
            tags=tags,
            publish_date=publish_date,
            thumbnail_file=thumbnail,
            thumbnail_landscape_file=thumbnail_landscape,
            thumbnail_portrait_file=thumbnail_portrait,
            product_link=payload.get("product_link") or "",
            product_title=payload.get("product_title") or "",
            publish_strategy=(
                DOUYIN_PUBLISH_STRATEGY_SCHEDULED if scheduled else DOUYIN_PUBLISH_STRATEGY_IMMEDIATE
            ),
            headless=headless,
            debug=debug,
            declaration=declaration,
            collection_name=collection,
        )
        return await douyin_upload_video(request)

    if platform == "kuaishou":
        request = KuaishouVideoUploadRequest(
            account_name=account,
            video_file=video_file,
            title=title,
            description=description,
            tags=tags,
            publish_date=publish_date,
            thumbnail_file=thumbnail,
            publish_strategy=(
                KUAISHOU_PUBLISH_STRATEGY_SCHEDULED if scheduled else KUAISHOU_PUBLISH_STRATEGY_IMMEDIATE
            ),
            headless=headless,
            debug=debug,
            collection_name=collection,
        )
        return await upload_kuaishou_video(request)

    if platform == "xiaohongshu":
        request = XiaohongshuVideoUploadRequest(
            account_name=account,
            video_file=video_file,
            title=title,
            description=description,
            tags=tags,
            publish_date=publish_date,
            thumbnail_file=thumbnail,
            publish_strategy=(
                XIAOHONGSHU_PUBLISH_STRATEGY_SCHEDULED
                if scheduled
                else XIAOHONGSHU_PUBLISH_STRATEGY_IMMEDIATE
            ),
            headless=headless,
            debug=debug,
        )
        return await upload_xiaohongshu_video(request)

    if platform == "tencent":
        request = TencentVideoUploadRequest(
            account_name=account,
            video_file=video_file,
            title=title,
            description=description,
            tags=tags,
            publish_date=publish_date,
            thumbnail_file=thumbnail,
            thumbnail_landscape_file=thumbnail_landscape,
            thumbnail_portrait_file=thumbnail_portrait,
            short_title=payload.get("short_title") or None,
            category=payload.get("category") or None,
            is_draft=bool(payload.get("draft")),
            publish_strategy=(
                TENCENT_PUBLISH_STRATEGY_SCHEDULED if scheduled else TENCENT_PUBLISH_STRATEGY_IMMEDIATE
            ),
            headless=headless,
            debug=debug,
            collection_name=collection,
        )
        return await upload_tencent_video(request)

    if platform == "bilibili":
        tid = payload.get("tid")
        if tid is None:
            raise ValueError("tid is required for bilibili")
        request = BilibiliVideoUploadRequest(
            account_name=account,
            video_file=video_file,
            title=title,
            description=description or title,
            tid=int(tid),
            tags=tags,
            publish_date=publish_date,
            thumbnail_file=thumbnail,
        )
        return await upload_bilibili_video(request)

    if platform == "weibo":
        request = WeiboVideoUploadRequest(
            account_name=account,
            video_file=video_file,
            title=title,
            description=description,
            tags=tags,
            thumbnail_file=thumbnail,
            collection_name=collection,
            headless=headless,
            debug=debug,
            declaration=declaration,
            content_type=payload.get("content_type") or None,
        )
        return await upload_weibo_video(request)

    if platform == "baijiahao":
        request = BaijiahaoVideoUploadRequest(
            account_name=account,
            video_file=video_file,
            title=title,
            description=description,
            tags=tags,
            thumbnail_file=thumbnail,
            collection_name=collection,
            headless=headless,
            debug=debug,
            declaration=declaration,
        )
        return await upload_baijiahao_video(request)

    if platform == "alipay":
        request = AlipayVideoUploadRequest(
            account_name=account,
            video_file=video_file,
            title=title,
            description=description,
            tags=tags,
            thumbnail_file=thumbnail,
            collection_name=collection,
            headless=headless,
            debug=debug,
            declaration=declaration,
        )
        return await upload_alipay_video(request)

    if platform == "hupu":
        request = HupuVideoUploadRequest(
            account_name=account,
            video_file=video_file,
            title=title,
            description=description,
            tags=tags,
            thumbnail_file=thumbnail,
            headless=headless,
            debug=debug,
        )
        return await upload_hupu_video(request)

    raise ValueError(f"Unsupported platform for video: {platform}")


async def _upload_note(
    *,
    platform: str,
    account: str,
    image_files: list[Path],
    title: str,
    note: str,
    tags: list[str],
    publish_date: datetime | int,
    headless: bool,
    debug: bool,
    payload: dict,
) -> Path:
    scheduled = isinstance(publish_date, datetime)
    bgm = payload.get("bgm") or ""

    if platform == "douyin":
        request = DouyinNoteUploadRequest(
            account_name=account,
            image_files=image_files,
            title=title,
            note=note,
            tags=tags,
            publish_date=publish_date,
            publish_strategy=(
                DOUYIN_PUBLISH_STRATEGY_SCHEDULED if scheduled else DOUYIN_PUBLISH_STRATEGY_IMMEDIATE
            ),
            headless=headless,
            debug=debug,
            bgm=bgm,
        )
        return await douyin_upload_note(request)

    if platform == "kuaishou":
        request = KuaishouNoteUploadRequest(
            account_name=account,
            image_files=image_files,
            title=title,
            note=note,
            tags=tags,
            publish_date=publish_date,
            publish_strategy=(
                KUAISHOU_PUBLISH_STRATEGY_SCHEDULED if scheduled else KUAISHOU_PUBLISH_STRATEGY_IMMEDIATE
            ),
            headless=headless,
            debug=debug,
        )
        return await upload_kuaishou_note(request)

    if platform == "xiaohongshu":
        request = XiaohongshuNoteUploadRequest(
            account_name=account,
            image_files=image_files,
            title=title,
            note=note,
            tags=tags,
            publish_date=publish_date,
            publish_strategy=(
                XIAOHONGSHU_PUBLISH_STRATEGY_SCHEDULED
                if scheduled
                else XIAOHONGSHU_PUBLISH_STRATEGY_IMMEDIATE
            ),
            headless=headless,
            debug=debug,
        )
        return await upload_xiaohongshu_note(request)

    raise ValueError(f"Unsupported platform for note: {platform}")
