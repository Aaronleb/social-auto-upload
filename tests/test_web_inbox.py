"""Unit tests for interaction-center extract + store."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from web_api.services import inbox_extract, inbox_store
from web_api.services.inbox_sync import SUPPORTED_COMMENT_PLATFORMS, SUPPORTED_DM_PLATFORMS, capabilities


class InboxExtractTests(unittest.TestCase):
    def test_extract_comments_from_nested_payload(self):
        payload = {
            "data": {
                "list": [
                    {
                        "comment_id": "c1",
                        "content": "很好看",
                        "nickname": "用户A",
                        "like_count": 3,
                        "aweme_id": "v1",
                        "title": "测试视频",
                    }
                ]
            }
        }
        comments = inbox_extract.extract_comments(payload)
        self.assertEqual(len(comments), 1)
        self.assertEqual(comments[0]["comment_id"], "c1")
        self.assertEqual(comments[0]["author"], "用户A")
        self.assertEqual(comments[0]["source_id"], "v1")

    def test_extract_conversations(self):
        payload = {
            "conversations": [
                {
                    "conversation_id": "cv1",
                    "nickname": "粉丝B",
                    "last_message": "你好",
                    "unread_count": 2,
                }
            ]
        }
        conversations = inbox_extract.extract_conversations(payload)
        self.assertEqual(len(conversations), 1)
        self.assertEqual(conversations[0]["conv_id"], "cv1")
        self.assertEqual(conversations[0]["unread_count"], 2)


class InboxStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "inbox.db"
        self.patcher = mock.patch("web_api.services.inbox_db.DB_PATH", self.db_path)
        self.patcher.start()
        # Re-bind store helpers to patched path by re-importing init
        from web_api.services.inbox_db import init_db

        init_db()

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def test_upsert_comments_and_stats(self):
        inserted, updated = inbox_store.upsert_comments(
            "douyin",
            "main",
            [
                {
                    "comment_id": "1",
                    "content": "hi",
                    "author": "a",
                    "like_count": 1,
                    "reply_count": 0,
                }
            ],
        )
        self.assertEqual(inserted, 1)
        self.assertEqual(updated, 0)
        inserted, updated = inbox_store.upsert_comments(
            "douyin",
            "main",
            [{"comment_id": "1", "content": "hi2", "author": "a"}],
        )
        self.assertEqual(inserted, 0)
        self.assertEqual(updated, 1)
        rows = inbox_store.list_comments(platform="douyin", account="main")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["content"], "hi2")
        self.assertGreaterEqual(inbox_store.stats()["comments"], 1)

    def test_sync_run_lifecycle(self):
        run = inbox_store.create_sync_run(kind="comments", platform="douyin", account="main")
        self.assertEqual(run["status"], "running")
        finished = inbox_store.finish_sync_run(
            run["id"], status="success", message="ok", scanned=3, inserted=2
        )
        self.assertEqual(finished["status"], "success")
        self.assertEqual(finished["scanned"], 3)


class InboxCapabilityTests(unittest.TestCase):
    def test_supported_platforms(self):
        self.assertIn("douyin", SUPPORTED_COMMENT_PLATFORMS)
        self.assertIn("xiaohongshu", SUPPORTED_DM_PLATFORMS)
        caps = capabilities()
        self.assertTrue(caps["comments"])
        self.assertTrue(caps["dms"])
        self.assertTrue(caps["notes"])


if __name__ == "__main__":
    unittest.main()
