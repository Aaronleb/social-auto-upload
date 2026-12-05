"""Unit tests for douyin-open-cli adapter and capture preference."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from utils import douyin_open_cli
from web_api.services import capture_db
from web_api.services.capture_sync import _try_douyin_open_cli, sync_capture


SAMPLE_LIST = {
    "ok": True,
    "data": {
        "ItemList": [
            {
                "aweme_id": "7123456789012345678",
                "title": "官方列表标题",
                "desc": "简介",
                "statistics": {
                    "digg_count": 9,
                    "comment_count": 2,
                    "collect_count": 1,
                    "share_count": 3,
                },
                "author": {"nickname": "测试号"},
                "cover": {"url_list": ["https://cdn.example.com/c.jpg"]},
                "share_url": "https://www.douyin.com/video/7123456789012345678",
                "create_time": 1700000000,
            }
        ]
    },
}


class NormalizeTests(unittest.TestCase):
    def test_normalize_publish_list(self):
        items = douyin_open_cli.normalize_video_list(SAMPLE_LIST)
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["item_id"], "7123456789012345678")
        self.assertEqual(item["title"], "官方列表标题")
        self.assertEqual(item["liked_count"], 9)
        self.assertEqual(item["share_count"], 3)
        self.assertEqual(item["cover_url"], "https://cdn.example.com/c.jpg")
        self.assertEqual(item["author"], "测试号")


class ProbeTests(unittest.TestCase):
    def test_default_disabled(self):
        env = {k: v for k, v in os.environ.items() if k != "SAU_DOUYIN_OPEN_CLI"}
        with mock.patch.dict("os.environ", env, clear=True):
            self.assertFalse(douyin_open_cli.enabled())

    def test_opt_in_enables(self):
        with mock.patch.dict("os.environ", {"SAU_DOUYIN_OPEN_CLI": "1"}, clear=False):
            self.assertTrue(douyin_open_cli.enabled())

    def test_probe_reports_disabled_flag(self):
        with mock.patch.dict("os.environ", {"SAU_DOUYIN_OPEN_CLI": "0"}, clear=False):
            with mock.patch.object(douyin_open_cli, "find_binary", return_value=Path("/bin/true")):
                with mock.patch.object(
                    douyin_open_cli,
                    "auth_status",
                    return_value={
                        "available": True,
                        "binary": "/bin/true",
                        "logged_in": True,
                        "credential_status": "ok",
                        "reauthorization_required": False,
                        "missing_scopes": [],
                        "raw": {},
                    },
                ):
                    probed = douyin_open_cli.probe()
        self.assertTrue(probed["logged_in"])
        self.assertFalse(probed["enabled"])
        self.assertEqual(probed["reason"], "disabled")

    def test_run_json_raises_on_ok_false(self):
        fake = {
            "ok": False,
            "error": {"code": "AUTH_REQUIRED", "message": "need login"},
        }
        with mock.patch.object(douyin_open_cli, "find_binary", return_value=Path("/bin/true")):
            with mock.patch("subprocess.run") as run:
                run.return_value = mock.Mock(stdout=json.dumps(fake), stderr="", returncode=0)
                with self.assertRaises(douyin_open_cli.DouyinOpenCliError) as ctx:
                    douyin_open_cli.run_json(["video", "list"])
        self.assertIn("AUTH_REQUIRED", str(ctx.exception))


class CapturePreferOpenCliTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "capture.db"
        self.patcher = mock.patch("web_api.services.capture_db.DB_PATH", self.db_path)
        self.patcher.start()
        capture_db.init_db()

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def test_try_open_cli_stores_items(self):
        with mock.patch("web_api.services.capture_sync.open_cli_available", return_value=True):
            with mock.patch(
                "web_api.services.capture_sync.open_cli_list_videos",
                return_value={"count": 1, "items": douyin_open_cli.normalize_video_list(SAMPLE_LIST)},
            ):
                result = _try_douyin_open_cli(
                    account="creator",
                    min_liked=None,
                    posted_from="",
                    posted_to="",
                )
        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result["source"], "open-cli")
        self.assertEqual(result["scanned"], 1)
        stored = capture_db.list_items(platform="douyin", viewer_account="creator", target_id="self")
        self.assertEqual(len(stored), 1)

    def test_try_open_cli_returns_none_on_error(self):
        with mock.patch("web_api.services.capture_sync.open_cli_available", return_value=True):
            with mock.patch(
                "web_api.services.capture_sync.open_cli_list_videos",
                side_effect=douyin_open_cli.DouyinOpenCliError("AUTH_REQUIRED"),
            ):
                self.assertIsNone(
                    _try_douyin_open_cli(account="creator", min_liked=None, posted_from="", posted_to="")
                )

    async def test_sync_capture_falls_back_to_browser(self):
        cookie = Path(self.tmp.name) / "douyin_creator.json"
        cookie.write_text("[{}]", encoding="utf-8")

        async def fake_collect(*_args, **_kwargs):
            return [SAMPLE_LIST["data"]]

        with mock.patch("web_api.services.capture_sync.open_cli_available", return_value=False):
            with mock.patch("web_api.services.capture_sync._cookie", return_value=cookie):
                with mock.patch(
                    "web_api.services.capture_sync.collect_json_from_page",
                    side_effect=fake_collect,
                ):
                    with mock.patch(
                        "web_api.services.capture_sync.extract_capture_items",
                        return_value=douyin_open_cli.normalize_video_list(SAMPLE_LIST),
                    ):
                        result = await sync_capture(platform="douyin", account="creator")
        self.assertEqual(result["source"], "browser")
        self.assertEqual(result["scanned"], 1)


if __name__ == "__main__":
    unittest.main()
