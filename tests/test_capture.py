"""Multi-platform capture parsing and local storage."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from web_api.platforms import PLATFORMS
from web_api.services import capture_db
from web_api.services.capture_extract import extract_capture_items
from web_api.services.capture_filter import filter_message, matches_capture_filter, parse_posted_bound
from web_api.services.capture_platforms import CAPTURE_SPECS, capture_catalog
from web_api.services.capture_sync import sync_capture
from web_api.services.log_db import describe
from web_api.services.xhs_profile_resolve import extract_search_users, pick_search_user, resolve_xhs_profile


DOUYIN = {
    "aweme_list": [
        {
            "aweme_id": "7123456789012345678",
            "desc": "今天的视频",
            "statistics": {"digg_count": 12, "comment_count": 3, "collect_count": 1, "share_count": 4},
            "author": {"nickname": "阿强"},
            "share_url": "https://www.douyin.com/video/7123456789012345678",
            "cover": {"url_list": ["https://cdn.example.com/a.jpg"]},
        },
        {
            "comment_id": "998877665544",
            "text": "好看",
            "aweme_id": "7123456789012345678",
        },
    ]
}


class CaptureCatalogTests(unittest.TestCase):
    def test_every_web_platform_has_a_page(self):
        self.assertEqual(set(CAPTURE_SPECS), set(PLATFORMS))
        catalog = capture_catalog()
        self.assertEqual(len(catalog), len(PLATFORMS))
        xhs = next(item for item in catalog if item["id"] == "xiaohongshu")
        self.assertTrue(xhs["supports_profile"])
        douyin = next(item for item in catalog if item["id"] == "douyin")
        self.assertFalse(douyin["supports_profile"])

    def test_log_action(self):
        self.assertEqual(describe("POST", "/api/capture/sync"), ("抓取平台数据", ""))


class CaptureExtractTests(unittest.TestCase):
    def test_douyin_work_list_skips_comments(self):
        payload = {
            **DOUYIN,
            "comments": [
                {
                    "cid": "7123456789012345000",
                    "aweme_id": "7123456789012345678",
                    "text": "好看",
                    "digg_count": 2,
                    "create_time": 1700000000,
                }
            ],
        }
        items = extract_capture_items(payload, "douyin")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["item_id"], "7123456789012345678")
        self.assertEqual(items[0]["title"], "今天的视频")
        self.assertEqual(items[0]["author"], "阿强")
        self.assertEqual(items[0]["liked_count"], 12)
        self.assertEqual(items[0]["share_count"], 4)
        self.assertEqual(items[0]["cover_url"], "https://cdn.example.com/a.jpg")

    def test_keeps_child_work_when_parent_is_not_a_post(self):
        payload = {
            "item_id": "7123456789012345678",
            "text": "审核通过",
            "note_id": "64b0a1c2d3e4f5a6b7c8d9e0",
            "type": "video",
            "display_title": "笔记",
            "interact_info": {"liked_count": 1},
            "aweme": {
                "aweme_id": "7123456789012345678",
                "desc": "真正的标题",
                "statistics": {"digg_count": 9},
            },
        }
        items = extract_capture_items(payload, "douyin")
        self.assertEqual([item["title"] for item in items], ["真正的标题"])
        self.assertEqual(items[0]["liked_count"], 9)
        notes = extract_capture_items(payload, "xiaohongshu")
        self.assertEqual([item["title"] for item in notes], ["笔记"])

    def test_weibo_status_not_nested_media_or_user(self):
        payload = {
            "statuses": [
                {
                    "idstr": "5012345678901234",
                    "text_raw": "微博正文",
                    "created_at": "Thu Dec 03 08:00:00 +0800 2026",
                    "user": {
                        "idstr": "1234567890",
                        "screen_name": "阿强",
                        "description": "个人简介",
                        "created_at": "Thu Dec 03 08:00:00 +0800 2026",
                    },
                    "video": {"video_id": "v123456789012", "title": "片源"},
                }
            ]
        }
        items = extract_capture_items(payload, "weibo")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["item_id"], "5012345678901234")
        self.assertEqual(items[0]["title"], "微博正文")

    def test_menu_label_is_not_a_work(self):
        self.assertEqual(
            extract_capture_items({"content_id": "menu_home_banner", "text": "去发布"}, "alipay"),
            [],
        )


class CaptureStoreTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._patch = patch.object(capture_db, "DB_PATH", Path(self._tmpdir.name) / "web_capture.db")
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        self._tmpdir.cleanup()

    def test_upsert_then_update(self):
        inserted, updated = capture_db.upsert_items(
            platform="douyin",
            viewer_account="demo",
            target_id="self",
            profile_url="https://creator.douyin.com/creator-micro/content/manage",
            items=extract_capture_items(DOUYIN, "douyin"),
            status="success",
            message="抓到 1 条",
        )
        self.assertEqual((inserted, updated), (1, 0))
        inserted, updated = capture_db.upsert_items(
            platform="douyin",
            viewer_account="demo",
            target_id="self",
            profile_url="https://creator.douyin.com/creator-micro/content/manage",
            items=extract_capture_items(DOUYIN, "douyin"),
            status="success",
            message="抓到 1 条",
        )
        self.assertEqual((inserted, updated), (0, 1))
        rows = capture_db.list_items(platform="douyin", viewer_account="demo", target_id="self")
        self.assertEqual(len(rows), 1)
        self.assertTrue(capture_db.delete_source("douyin", "demo", "self"))
        self.assertEqual(capture_db.list_sources(platform="douyin"), [])

    def test_sync_rejects_profile_on_own_works_platform(self):
        with self.assertRaises(ValueError):
            import asyncio

            asyncio.run(
                sync_capture(platform="douyin", account="demo", profile="https://www.douyin.com/user/abc")
            )

    def test_sync_stores_intercepted_list(self):
        cookie = Path(self._tmpdir.name) / "cookie.json"
        cookie.write_text("{}", encoding="utf-8")
        with (
            patch("web_api.services.capture_sync._cookie", return_value=cookie),
            patch(
                "web_api.services.capture_sync.collect_json_from_page",
                new=AsyncMock(return_value=[DOUYIN]),
            ),
        ):
            import asyncio

            result = asyncio.run(sync_capture(platform="douyin", account="demo", headless=True))
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["target_id"], "self")
        self.assertEqual(result["inserted"], 1)
        self.assertEqual(len(capture_db.list_items(platform="douyin")), 1)

    def test_list_filters_likes_and_time(self):
        capture_db.upsert_items(
            platform="douyin",
            viewer_account="demo",
            target_id="self",
            profile_url="https://creator.douyin.com/creator-micro/content/manage",
            items=[
                {
                    "item_id": "7123456789012345678",
                    "title": "今天的视频",
                    "author": "阿强",
                    "desc": "",
                    "item_type": "video",
                    "cover_url": "",
                    "item_url": "",
                    "liked_count": 12,
                    "collected_count": 1,
                    "comment_count": 3,
                    "posted_at": "2026-09-26 19:10:04",
                }
            ],
            status="success",
            message="抓到 1 条",
        )
        self.assertEqual(len(capture_db.list_items(platform="douyin", min_liked=100)), 0)
        self.assertEqual(
            len(capture_db.list_items(platform="douyin", min_liked=10, posted_from="2026-01-01 00:00:00")),
            1,
        )
        self.assertEqual(len(capture_db.list_items(platform="douyin", posted_to="2025-01-01 23:59:59")), 0)


SEARCH_USERS = {
    "data": {
        "users": [
            {
                "id": "67e1109c000000000e01f15c",
                "red_id": "26251808757",
                "nickname": "Route AI副业实录",
            },
            {
                "user_id": "5f3e8a1b2c3d4e5f6a7b8c9d",
                "red_id": "10001",
                "nickname": "另一个人",
            },
        ]
    }
}


class CaptureFilterTests(unittest.TestCase):
    def test_match_likes_and_created_time(self):
        item = {"liked_count": 113, "posted_at": "2025-08-07 19:02:29"}
        self.assertTrue(matches_capture_filter(item, min_liked=100, posted_from="2025-08-01 00:00:00", posted_to="2025-08-31 23:59:59"))
        self.assertFalse(matches_capture_filter(item, min_liked=200))
        self.assertFalse(matches_capture_filter(item, posted_from="2026-01-01 00:00:00"))
        self.assertEqual(parse_posted_bound("2026-09-26", end=True), "2026-09-26 23:59:59")
        self.assertIn("符合筛选 2 条", filter_message(6, 2, filtered=True))

    def test_reject_bad_date(self):
        with self.assertRaises(ValueError):
            parse_posted_bound("09/26/2026", end=False)


class XhsAccountResolveTests(unittest.TestCase):
    def test_pick_red_id_or_nickname(self):
        users = extract_search_users(SEARCH_USERS)
        picked = pick_search_user(users, "26251808757")
        self.assertEqual(picked["user_id"], "67e1109c000000000e01f15c")
        picked = pick_search_user(users, "Route AI 副业实录")
        self.assertEqual(picked["nickname"], "Route AI副业实录")

    def test_reject_ambiguous_nickname(self):
        users = extract_search_users(SEARCH_USERS)
        users.append({"user_id": "64b0a1c2d3e4f5a6b7c8d9e0", "nickname": "Route AI副业实录二号", "red_id": "20002"})
        with self.assertRaises(ValueError):
            pick_search_user(users, "Route")

    def test_direct_user_id_does_not_search(self):
        import asyncio

        user_id, url = asyncio.run(resolve_xhs_profile("67e1109c000000000e01f15c", Path("missing-cookie")))
        self.assertEqual(user_id, "67e1109c000000000e01f15c")
        self.assertIn("/user/profile/67e1109c000000000e01f15c", url)
