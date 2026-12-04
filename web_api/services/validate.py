"""Pre-publish validation helpers."""
from __future__ import annotations

from web_api.platforms import get_platform
from web_api.services import accounts as account_service
from web_api.services.media_store import get_media, resolve_media_path

_VIDEO_SUFFIXES = {
    ".mp4",
    ".mov",
    ".avi",
    ".mkv",
    ".flv",
    ".webm",
    ".m4v",
    ".mpeg",
    ".mpg",
}


def _require_image_media(media_id: str, label: str) -> None:
    media = get_media(media_id)
    if not media:
        raise ValueError(f"{label}不存在，请重新选择")
    if media.get("kind") != "image":
        raise ValueError(f"{label}需要图片素材")
    resolve_media_path(media_id)


def _media_path_or(media_id: str | None, fallback: str) -> str:
    if not media_id:
        return fallback
    try:
        return str(resolve_media_path(media_id))
    except Exception:  # noqa: BLE001
        return fallback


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
    if payload.get("schedule") and not info.supports_schedule:
        raise ValueError(f"{platform} does not support scheduled publish")

    if platform == "bilibili" and action == "upload-video":
        tid = payload.get("tid")
        if tid is None:
            raise ValueError("tid is required for bilibili upload-video")

    from web_api.services.execution import is_remote

    # Remote control plane has no cookies/browser; the local sau worker validates them.
    if not is_remote():
        from sau_commands.arguments import resolve_account_file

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
        if media.get("kind") != "video":
            raise ValueError("upload-video 需要视频类素材（请上传 mp4/mov 等）")
        path = resolve_media_path(payload["file_id"])
        if path.suffix.lower() not in _VIDEO_SUFFIXES:
            raise ValueError(f"不支持的视频格式：{path.suffix or '(无后缀)'}")

    for key, label in (
        ("thumbnail_id", "封面"),
        ("thumbnail_landscape_id", "横版封面"),
        ("thumbnail_portrait_id", "竖版封面"),
    ):
        media_id = payload.get(key)
        if media_id:
            _require_image_media(media_id, label)

    if action == "upload-note":
        for image_id in payload.get("image_ids") or []:
            _require_image_media(image_id, f"图片素材 {image_id}")


def build_cli_hint(payload: dict) -> str:
    platform = payload.get("platform", "")
    action = payload.get("action", "upload-video")
    account = payload.get("account", "")
    title = payload.get("title", "")
    tags = payload.get("tags") or []
    tag_str = ",".join(tags) if isinstance(tags, list) else str(tags)
    schedule = payload.get("schedule")
    parts = [f"sau {platform} {action}", f"--account {account}", f'--title "{title}"']

    desc = payload.get("desc") or ""
    if action == "upload-video" and desc:
        parts.append(f'--desc "{desc}"')

    if tag_str:
        parts.append(f'--tags "{tag_str}"')
    if schedule:
        parts.append(f'--schedule "{schedule}"')
    if payload.get("headless") is False:
        parts.append("--headed")
    if payload.get("debug"):
        parts.append("--debug")

    if action == "upload-video":
        parts.append(f'--file "{_media_path_or(payload.get("file_id"), "<video>")}"')
        thumb = _media_path_or(payload.get("thumbnail_id"), "")
        if thumb:
            parts.append(f'--thumbnail "{thumb}"')
        landscape = _media_path_or(payload.get("thumbnail_landscape_id"), "")
        if landscape:
            parts.append(f'--thumbnail-landscape "{landscape}"')
        portrait = _media_path_or(payload.get("thumbnail_portrait_id"), "")
        if portrait:
            parts.append(f'--thumbnail-portrait "{portrait}"')
        if platform == "bilibili" and payload.get("tid") is not None:
            parts.append(f"--tid {payload['tid']}")
        if payload.get("declaration"):
            parts.append(f'--declaration "{payload["declaration"]}"')
        if payload.get("content_type"):
            parts.append(f'--content-type "{payload["content_type"]}"')
        if payload.get("collection"):
            parts.append(f'--collection "{payload["collection"]}"')
        if payload.get("product_link"):
            parts.append(f'--product-link "{payload["product_link"]}"')
        if payload.get("product_title"):
            parts.append(f'--product-title "{payload["product_title"]}"')
        if payload.get("draft"):
            parts.append("--draft")
        if payload.get("short_title"):
            parts.append(f'--short-title "{payload["short_title"]}"')
        if payload.get("category"):
            parts.append(f'--category "{payload["category"]}"')
    else:
        paths: list[str] = []
        for image_id in payload.get("image_ids") or []:
            paths.append(_media_path_or(image_id, "<image>"))
        if paths:
            parts.append("--images " + " ".join(f'"{p}"' for p in paths))
        note = payload.get("note") or payload.get("desc") or ""
        if note:
            parts.append(f'--note "{note}"')
        if payload.get("bgm"):
            parts.append(f'--bgm "{payload["bgm"]}"')
    return " ".join(parts)
