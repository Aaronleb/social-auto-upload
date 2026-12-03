"""Unit tests for the independent post library."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from web_api.schemas import PostDraftRequest, PostTarget
from web_api.services import post_db, posts


class PostLibraryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "posts.db"
        self.patcher = mock.patch("web_api.services.post_db.DB_PATH", self.db_path)
        self.patcher.start()
        post_db.init_db()

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def test_create_list_update_delete(self):
        body = PostDraftRequest(
            title="测试帖子",
            desc="简介",
            tags=["a", "b"],
            action="upload-video",
            file_id="vid-1",
            targets=[PostTarget(platform="douyin", accounts=["main"])],
        )
        created = posts.create(body)
        self.assertEqual(created["status"], "draft")
        self.assertEqual(created["title"], "测试帖子")
        self.assertEqual(created["targets"][0]["platform"], "douyin")

        listed = posts.list_posts(status="draft")
        self.assertEqual(len(listed), 1)

        body.title = "改标题"
        updated = posts.update(created["id"], body)
        self.assertEqual(updated["title"], "改标题")

        posts.delete(created["id"])
        self.assertIsNone(posts.get(created["id"]))

    async def test_publish_requires_accounts(self):
        body = PostDraftRequest(
            title="无账号",
            targets=[PostTarget(platform="douyin", accounts=[])],
            file_id="vid-1",
        )
        created = posts.create(body)
        with self.assertRaises(ValueError):
            await posts.publish(created["id"])

    async def test_publish_fans_out_campaigns(self):
        body = PostDraftRequest(
            title="双平台",
            action="upload-video",
            file_id="vid-1",
            targets=[
                PostTarget(platform="douyin", accounts=["a1"]),
                PostTarget(platform="xiaohongshu", accounts=["x1"]),
            ],
        )
        created = posts.create(body)

        async def fake_create(req):
            return {
                "id": f"camp-{req.platform}",
                "platform": req.platform,
                "queued_count": len(req.accounts or [req.account]),
                "error_count": 0,
                "jobs": [],
                "errors": [],
            }

        with mock.patch("web_api.services.posts.campaign_service.create", side_effect=fake_create):
            result = await posts.publish(created["id"], check_cookie=False)

        self.assertEqual(result["status"], "published")
        self.assertEqual(result["campaign_count"], 2)
        self.assertEqual(result["queued_count"], 2)
        self.assertEqual(len(result["campaign_ids"]), 2)


if __name__ == "__main__":
    unittest.main()
