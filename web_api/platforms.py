"""Platform registry aligned with sau CLI names."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class PlatformInfo:
    id: str
    name: str
    supports_video: bool = True
    supports_note: bool = False
    supports_schedule: bool = True
    web_login: bool = True
    extra_fields: tuple[str, ...] = field(default_factory=tuple)


PLATFORMS: dict[str, PlatformInfo] = {
    "douyin": PlatformInfo(
        "douyin",
        "抖音",
        supports_note=True,
        extra_fields=(
            "declaration",
            "collection",
            "product_link",
            "product_title",
            "thumbnail_landscape",
            "thumbnail_portrait",
        ),
    ),
    "kuaishou": PlatformInfo(
        "kuaishou",
        "快手",
        supports_note=True,
        extra_fields=("collection",),
    ),
    "xiaohongshu": PlatformInfo(
        "xiaohongshu",
        "小红书",
        supports_note=True,
        extra_fields=(),
    ),
    "tencent": PlatformInfo(
        "tencent",
        "视频号",
        supports_note=False,
        extra_fields=(
            "draft",
            "short_title",
            "category",
            "collection",
            "thumbnail_landscape",
            "thumbnail_portrait",
        ),
    ),
    "bilibili": PlatformInfo(
        "bilibili",
        "B站",
        supports_note=False,
        supports_schedule=True,
        web_login=False,
        extra_fields=("tid",),
    ),
    "weibo": PlatformInfo(
        "weibo",
        "微博",
        supports_note=False,
        supports_schedule=False,
        extra_fields=("collection", "declaration", "content_type"),
    ),
    "baijiahao": PlatformInfo(
        "baijiahao",
        "百家号",
        supports_note=False,
        supports_schedule=False,
        extra_fields=("collection", "declaration"),
    ),
    "alipay": PlatformInfo(
        "alipay",
        "支付宝生活号",
        supports_note=False,
        supports_schedule=False,
        extra_fields=("collection", "declaration"),
    ),
    "hupu": PlatformInfo(
        "hupu",
        "虎扑",
        supports_note=False,
        supports_schedule=False,
        # Login defaults to headed in CLI; web still allows toggle.
        extra_fields=(),
    ),
}

SUPPORTED_PLATFORM_IDS = tuple(PLATFORMS.keys())


def get_platform(platform_id: str) -> PlatformInfo:
    try:
        return PLATFORMS[platform_id]
    except KeyError as exc:
        raise ValueError(
            f"Unsupported platform '{platform_id}'. "
            f"Supported: {', '.join(SUPPORTED_PLATFORM_IDS)}"
        ) from exc
