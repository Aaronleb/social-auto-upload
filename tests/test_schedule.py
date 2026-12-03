"""Scheduled pulls reuse capture and inbox sync instead of a new scraper."""
from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from web_api.services import schedule_db
from web_api.services.log_db import describe
from web_api.services.schedule_runner import _pull


class ScheduleStoreTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._patch = patch.object(schedule_db, "DB_PATH", Path(self._tmpdir.name) / "web_schedule.db")
        self._patch.start()

    def tearDown(self):
        self._patch.stop()
        self._tmpdir.cleanup()

    def _create(self, **overrides):
        payload = {
            "platform": "xiaohongshu",
            "account": "demo",
            "interval_minutes": 60,
            "pull_metrics": True,
            "pull_comments": True,
            "pull_messages": False,
            "headless": True,
            "enabled": True,
        }
        payload.update(overrides)
        return schedule_db.create_schedule(**payload)

    def test_rejects_empty_or_too_frequent(self):
        with self.assertRaises(ValueError):
            self._create(interval_minutes=5)
        with self.assertRaises(ValueError):
            self._create(pull_metrics=False, pull_comments=False, pull_messages=False)

    def test_due_job_is_claimed_once(self):
        created = self._create()
        self.assertIsNone(schedule_db.try_begin(None))
        with schedule_db._LOCK:
            conn = schedule_db.connect()
            conn.execute(
                "UPDATE pull_schedules SET next_run_at = ? WHERE id = ?",
                ("2000-01-01 00:00:00", created["id"]),
            )
            conn.commit()
            conn.close()
        begun = schedule_db.try_begin(None)
        self.assertEqual(begun["id"], created["id"])
        self.assertEqual(begun["last_status"], "running")
        self.assertIsNone(schedule_db.try_begin(None))
        self.assertIsNone(schedule_db.try_begin(created["id"]))

    def test_log_action(self):
        self.assertEqual(describe("POST", "/api/schedules"), ("新建定时任务", ""))
        self.assertEqual(describe("POST", "/api/schedules/abc/run"), ("执行定时任务", ""))


class SchedulePullTests(unittest.TestCase):
    def test_unsupported_inbox_is_reported_without_calling_it(self):
        schedule = {
            "platform": "weibo",
            "account": "demo",
            "headless": True,
            "pull_metrics": True,
            "pull_comments": True,
            "pull_messages": True,
        }

        async def run():
            with (
                patch(
                    "web_api.services.schedule_runner.sync_capture",
                    new=AsyncMock(return_value={"status": "success", "message": "抓到 1 条"}),
                ),
                patch("web_api.services.schedule_runner.sync_comments", new=AsyncMock()) as comments,
                patch("web_api.services.schedule_runner.sync_dms", new=AsyncMock()) as messages,
            ):
                status, message = await _pull(schedule)
                comments.assert_not_called()
                messages.assert_not_called()
                return status, message

        status, message = asyncio.run(run())
        self.assertEqual(status, "success")
        self.assertIn("作品：抓到 1 条", message)
        self.assertIn("评论：该平台暂不支持", message)
        self.assertIn("私信：该平台暂不支持", message)
