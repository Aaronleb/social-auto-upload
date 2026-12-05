"""Unit tests for KOL account storage and helpers."""
from __future__ import annotations

import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from web_api.services import kol, kol_db


class KolServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "kol.db"
        self.patcher = mock.patch("web_api.services.kol_db.DB_PATH", self.db_path)
        self.patcher.start()
        kol_db.init_db()

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def test_platforms_only_profile_capable(self):
        rows = kol.kol_platforms()
        self.assertTrue(rows)
        self.assertTrue(all(row["supports_profile"] for row in rows))
        self.assertTrue(any(row["id"] == "xiaohongshu" for row in rows))

    def test_create_list_update_delete_by_profile_url(self):
        user_id = "64a1b2c3d4e5f678901234ab"
        created = kol.create(
            platform="xiaohongshu",
            profile=f"https://www.xiaohongshu.com/user/profile/{user_id}",
            display_name="测试红人",
            avatar_url="https://example.com/a.png",
            tags=["美妆", "测评"],
            notes="备注",
        )
        self.assertEqual(created["profile_key"], user_id)
        self.assertEqual(created["display_name"], "测试红人")
        self.assertEqual(created["tags"], ["美妆", "测评"])
        self.assertTrue(created["enabled"])

        listed = kol_db.list_kols(platform="xiaohongshu", enabled=True)
        self.assertEqual(len(listed), 1)

        updated = kol.update(created["id"], display_name="新名字", enabled=False, tags=["穿搭"])
        self.assertEqual(updated["display_name"], "新名字")
        self.assertFalse(updated["enabled"])
        self.assertEqual(updated["tags"], ["穿搭"])
        self.assertEqual(len(kol_db.list_kols(platform="xiaohongshu", enabled=True)), 0)

        kol.delete(created["id"])
        self.assertIsNone(kol_db.get_kol(created["id"]))

    def test_duplicate_profile_rejected(self):
        user_id = "64a1b2c3d4e5f678901234cd"
        kol.create(
            platform="xiaohongshu",
            profile=user_id,
            display_name="A",
        )
        with self.assertRaises(ValueError):
            kol.create(
                platform="xiaohongshu",
                profile=f"https://www.xiaohongshu.com/user/profile/{user_id}",
                display_name="B",
            )

    def test_nickname_query_key(self):
        created = kol.create(
            platform="xiaohongshu",
            profile="小红书达人甲",
            display_name="达人甲",
        )
        self.assertTrue(created["profile_key"].startswith("q:"))
        self.assertEqual(created["profile_url"], "小红书达人甲")

    def test_reject_non_profile_platform(self):
        with self.assertRaises(ValueError):
            kol.create(platform="douyin", profile="https://example.com", display_name="x")

    async def test_sync_requires_enabled(self):
        created = kol.create(
            platform="xiaohongshu",
            profile="64a1b2c3d4e5f678901234ef",
            display_name="停用红人",
            enabled=False,
        )
        with self.assertRaises(ValueError):
            await kol.sync_kol(created["id"], account="creator")

    async def test_sync_delegates_to_capture(self):
        created = kol.create(
            platform="xiaohongshu",
            profile="64a1b2c3d4e5f678901234ff",
            display_name="可同步",
        )

        async def fake_sync(**kwargs):
            self.assertEqual(kwargs["platform"], "xiaohongshu")
            self.assertEqual(kwargs["account"], "creator")
            self.assertIn("64a1b2c3d4e5f678901234ff", kwargs["profile"])
            return {"message": "ok", "matched": 1}

        fake_mod = types.ModuleType("web_api.services.capture_sync")
        fake_mod.sync_capture = fake_sync
        with mock.patch.dict(sys.modules, {"web_api.services.capture_sync": fake_mod}):
            data = await kol.sync_kol(created["id"], account="creator", headless=True)
        self.assertEqual(data["matched"], 1)


if __name__ == "__main__":
    unittest.main()
