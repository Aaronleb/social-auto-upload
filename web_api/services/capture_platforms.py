"""Where each platform's content list lives.

Pages are the same creator backends this repo already opens for publish and inbox.
Xiaohongshu can also take a public profile URL; the list shape matches ReaJason/xhs
``get_user_notes`` (``/api/sns/web/v1/user_posted``).
"""
from __future__ import annotations

from dataclasses import dataclass

from web_api.platforms import PLATFORMS


@dataclass(frozen=True, slots=True)
class CaptureSpec:
    platform: str
    works_page: str
    markers: tuple[str, ...]
    supports_profile: bool
    profile_hint: str


CAPTURE_SPECS: dict[str, CaptureSpec] = {
    "douyin": CaptureSpec(
        "douyin",
        "https://creator.douyin.com/creator-micro/content/manage",
        ("aweme/v1/creator", "work_list", "janus/douyin/creator"),
        False,
        "默认用创作者后台 Cookie 抓取本账号作品；设置 SAU_DOUYIN_OPEN_CLI=1 后可优先走本机 douyin-open-cli",
    ),
    "xiaohongshu": CaptureSpec(
        "xiaohongshu",
        "https://creator.xiaohongshu.com/creator/notes",
        ("/api/sns/web/v1/user_posted", "note/user/posted"),
        True,
        "填写小红书号、昵称、用户 ID 或主页链接后点开始抓取。可按最低点赞和创建时间筛选。留空则抓当前登录账号的笔记管理页",
    ),
    "kuaishou": CaptureSpec(
        "kuaishou",
        "https://cp.kuaishou.com/article/manage/video",
        ("photo/list", "works/v2", "/rest/cp/works/"),
        False,
        "抓取当前登录账号的作品管理列表",
    ),
    "tencent": CaptureSpec(
        "tencent",
        "https://channels.weixin.qq.com/platform/post/list",
        ("post_list", "post/list"),
        False,
        "抓取当前登录视频号的内容列表",
    ),
    "bilibili": CaptureSpec(
        "bilibili",
        "https://member.bilibili.com/platform/upload-manager/article",
        ("/x/web/archives",),
        False,
        "抓取当前登录账号的稿件列表",
    ),
    "weibo": CaptureSpec(
        "weibo",
        "https://weibo.com/",
        ("statuses/mymblog",),
        False,
        "抓取当前登录账号自己发的微博",
    ),
    "baijiahao": CaptureSpec(
        "baijiahao",
        "https://baijiahao.baidu.com/builder/rc/home",
        ("article/list", "content/list"),
        False,
        "抓取当前登录百家号的内容列表",
    ),
    "alipay": CaptureSpec(
        "alipay",
        "https://c.alipay.com/page/content-creation/posts",
        ("content-creation", "life-account", "content/list"),
        False,
        "抓取当前登录生活号的内容列表",
    ),
    "hupu": CaptureSpec(
        "hupu",
        "https://www.hupu.com/",
        ("user/threads", "my/threads"),
        False,
        "抓取当前登录虎扑账号的帖子",
    ),
}


def capture_catalog() -> list[dict]:
    rows = []
    for platform_id, info in PLATFORMS.items():
        spec = CAPTURE_SPECS[platform_id]
        rows.append(
            {
                "id": platform_id,
                "name": info.name,
                "works_page": spec.works_page,
                "supports_profile": spec.supports_profile,
                "profile_hint": spec.profile_hint,
            }
        )
    return rows


def get_capture_spec(platform: str) -> CaptureSpec:
    try:
        return CAPTURE_SPECS[platform]
    except KeyError as exc:
        raise ValueError(f"平台 {platform} 不支持数据采集") from exc
