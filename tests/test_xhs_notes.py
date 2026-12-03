"""Xiaohongshu profile note parsing and local storage."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from web_api.services import xhs_notes_db
from web_api.services.log_db import describe
from web_api.services.xhs_notes_extract import extract_user_notes, parse_xhs_profile
from web_api.services.xhs_notes_sync import sync_profile


SAMPLE = {
    "success": True,
    "data": {
        "cursor": "abc",
        "has_more": True,
        "notes": [
            {
                "note_id": "64b0a1c2d3e4f5a6b7c8d9e0",
                "display_title": "周末穿搭",
                "type": "normal",
                "xsec_token": "tok en",
                "user": {"user_id": "5f3e8a1b2c3d4e5f6a7b8c9d", "nickname": "小林"},
                "interact_info": {"liked_count": "1.2万", "collected_count": "30", "comment_count": "4"},
                "cover": {"url_default": "https://cdn.example.com/cover.webp"},
                "time": 1700000000000,
            },
            {
                "note_id": "64b0a1c2d3e4f5a6b7c8d9e1",
                "display_title": "厨房 vlog",
                "type": "video",
                "user": {"nickname": "小林"},
                "interact_info": {"liked_count": 3},
            },
        ],
    },
}


class XhsNoteExtractTests(unittest.TestCase):
    def test_parse_profile_url_and_id(self):
        user_id, url = parse_xhs_profile(
            "https://www.xiaohongshu.com/user/profile/5f3e8a1b2c3d4e5f6a7b8c9d?xsec_token=abc"
        )
        self.assertEqual(user_id, "5f3e8a1b2c3d4e5f6a7b8c9d")
        self.assertIn("/user/profile/5f3e8a1b2c3d4e5f6a7b8c9d", url)

        user_id, url = parse_xhs_profile("5f3e8a1b2c3d4e5f6a7b8c9d")
        self.assertEqual(url, "https://www.xiaohongshu.com/user/profile/5f3e8a1b2c3d4e5f6a7b8c9d")

    def test_reject_non_profile(self):
        with self.assertRaises(ValueError):
            parse_xhs_profile("https://www.xiaohongshu.com/explore/abc")

    def test_reject_offsite_profile_url(self):
        with self.assertRaises(ValueError):
            parse_xhs_profile("https://evil.example/user/profile/5f3e8a1b2c3d4e5f6a7b8c9d")
        with self.assertRaises(ValueError):
            parse_xhs_profile("http://127.0.0.1:9222/json/user/profile/5f3e8a1b2c3d4e5f6a7b8c9d")

    def test_rebuilds_official_profile_url(self):
        _, url = parse_xhs_profile(
            "https://xiaohongshu.com/user/profile/5f3e8a1b2c3d4e5f6a7b8c9d?xsec_token=tok%20en#frag"
        )
        self.assertEqual(
            url,
            "https://www.xiaohongshu.com/user/profile/5f3e8a1b2c3d4e5f6a7b8c9d?xsec_token=tok%20en",
        )

    def test_extract_user_posted_notes(self):
        notes = extract_user_notes(SAMPLE)
        self.assertEqual(len(notes), 2)
        first = notes[0]
        self.assertEqual(first["title"], "周末穿搭")
        self.assertEqual(first["author"], "小林")
        self.assertEqual(first["liked_count"], 12000)
        self.assertEqual(first["cover_url"], "https://cdn.example.com/cover.webp")
        self.assertIn("xsec_token=tok%20en", first["note_url"])
        self.assertTrue(first["posted_at"])


class XhsNoteStoreTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._patch = patch.object(xhs_notes_db, "DB_PATH", Path(self._tmpdir.name) / "web_xhs_notes.db")
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        self._tmpdir.cleanup()

    def test_upsert_then_update(self):
        notes = extract_user_notes(SAMPLE)
        inserted, updated = xhs_notes_db.upsert_notes(
            viewer_account="creator",
            user_id="5f3e8a1b2c3d4e5f6a7b8c9d",
            profile_url="https://www.xiaohongshu.com/user/profile/5f3e8a1b2c3d4e5f6a7b8c9d",
            notes=notes,
            status="success",
            message="抓到 2 条笔记",
        )
        self.assertEqual((inserted, updated), (2, 0))
        inserted, updated = xhs_notes_db.upsert_notes(
            viewer_account="creator",
            user_id="5f3e8a1b2c3d4e5f6a7b8c9d",
            profile_url="https://www.xiaohongshu.com/user/profile/5f3e8a1b2c3d4e5f6a7b8c9d",
            notes=notes[:1],
            status="success",
            message="抓到 1 条笔记",
        )
        self.assertEqual((inserted, updated), (0, 1))
        stored = xhs_notes_db.list_notes(viewer_account="creator", user_id="5f3e8a1b2c3d4e5f6a7b8c9d")
        self.assertEqual(len(stored), 2)
        self.assertEqual(xhs_notes_db.list_sources()[0]["note_count"], 2)
        self.assertTrue(xhs_notes_db.delete_source("creator", "5f3e8a1b2c3d4e5f6a7b8c9d"))
        self.assertEqual(xhs_notes_db.list_notes(), [])

    def test_sync_uses_captured_payload(self):
        async def run():
            with patch("web_api.services.xhs_notes_sync._cookie", return_value=Path("cookie.json")), patch(
                "web_api.services.xhs_notes_sync.collect_json_from_page",
                new=AsyncMock(return_value=[SAMPLE]),
            ):
                return await sync_profile(account="creator", profile="5f3e8a1b2c3d4e5f6a7b8c9d", headless=True)

        import asyncio

        result = asyncio.run(run())
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["scanned"], 2)
        self.assertEqual(result["inserted"], 2)


class XhsLogTests(unittest.TestCase):
    def test_describe_sync(self):
        self.assertEqual(describe("POST", "/api/xhs/notes/sync"), ("同步小红书笔记", ""))


if __name__ == "__main__":
    unittest.main()
