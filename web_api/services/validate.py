"""Pre-publish validation helpers."""
from __future__ import annotations

from pathlib import Path

from sau_commands.arguments import resolve_account_file
from web_api.platforms import get_platform
from web_api.services import accounts as account_service
from web_api.services.media_store import get_media, resolve_media_path


async def validate_publish_payload(payload: dict, *, check_cookie: bool = True) -> None:
    platform = payload["platform"]
    action = payload["action"]
    account = payload["account"]
    info = get_platform(platform)

    if action == "upload-note" and not info.supports_note:
        raise ValueError(f"{platform} does not support notes")
    if action == "upload-video" and not info.supports_video:
        raise ValueError(f"{platform} does not support video")
    if action == "upload-video" and not payload.get("file_id"):
        raise ValueError("file_id is required for upload-video")
    if action == "upload-note" and not payload.get("image_ids"):
        raise ValueError("image_ids is required for upload-note")

    if platform == "bilibili" and action == "upload-video":
        tid = payload.get("tid")
        if tid is None:
            raise ValueError("tid is required for bilibili upload-video")

    account_file = resolve_account_file(platform, account)
    if not account_file.exists():
        raise ValueError(
            f"账号未登录或 cookie 不存在：{platform}/{account}。"
            f"请先在账号管理扫码登录，或执行 `sau {platform} login --account {account}`"
        )

    if check_cookie:
        result = await account_service.check_account(platform, account)
        if not result.get("valid"):
            raise ValueError(
                f"账号 cookie 无效或已过期：{platform}/{account}，请重新登录"
            )

    if action == "upload-video":
        media = get_media(payload["file_id"])
        if not media:
            raise ValueError("视频素材不存在，请重新上传")
        if media.get("kind") not in {"video", "file"}:
            raise ValueError("upload-video 需要视频类素材")
        path = resolve_media_path(payload["file_id"])
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".webp"}:
            raise ValueError("选中的素材是图片，请选择视频文件")

    thumbnail_id = payload.get("thumbnail_id")
    if thumbnail_id:
        thumb = get_media(thumbnail_id)
        if not thumb:
            raise ValueError("封面素材不存在，请重新选择")
        if thumb.get("kind") != "image":
            raise ValueError("封面需要图片素材")
        resolve_media_path(thumbnail_id)

    if action == "upload-note":
        for image_id in payload.get("image_ids") or []:
            media = get_media(image_id)
            if not media:
                raise ValueError(f"图片素材不存在：{image_id}")
            if media.get("kind") != "image":
                raise ValueError(f"upload-note 需要图片素材，当前为 {media.get('kind')}")
            resolve_media_path(image_id)


def build_cli_hint(payload: dict) -> str:
    platform = payload.get("platform", "")
    action = payload.get("action", "upload-video")
    account = payload.get("account", "")
    title = payload.get("title", "")
    tags = payload.get("tags") or []
    tag_str = ",".join(tags) if isinstance(tags, list) else str(tags)
    schedule = payload.get("schedule")
    parts = [f"sau {platform} {action}", f"--account {account}", f'--title "{title}"']
    if tag_str:
        parts.append(f'--tags "{tag_str}"')
    if schedule:
        parts.append(f'--schedule "{schedule}"')
    if action == "upload-video":
        file_id = payload.get("file_id")
        path = ""
        try:
            path = str(resolve_media_path(file_id)) if file_id else "<video>"
        except Exception:  # noqa: BLE001
            path = "<video>"
        parts.append(f'--file "{path}"')
        if platform == "bilibili" and payload.get("tid") is not None:
            parts.append(f"--tid {payload['tid']}")
    else:
        paths: list[str] = []
        for image_id in payload.get("image_ids") or []:
            try:
                paths.append(str(resolve_media_path(image_id)))
            except Exception:  # noqa: BLE001
                paths.append("<image>")
        if paths:
            parts.append("--images " + " ".join(f'"{p}"' for p in paths))
        note = payload.get("note") or payload.get("desc") or ""
        if note:
            parts.append(f'--note "{note}"')
    return " ".join(parts)
