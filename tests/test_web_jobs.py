"""Tests for persistent job store cancel / retry / restart requeue."""
from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from web_api.services import job_db
from web_api.services.jobs import JobStore


class WebJobsTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "web_jobs.db"
        self._db_patch = patch.object(job_db, "DB_PATH", self.db_path)
        self._db_patch.start()
        job_db.init_db()

    def tearDown(self):
        self._db_patch.stop()
        self._tmpdir.cleanup()

    def test_init_db_marks_running_failed_keeps_queued(self):
        job_db.insert_job(
            {
                "id": "q1",
                "status": "queued",
                "created_at": "t0",
                "updated_at": "t0",
                "payload": {"title": "a"},
                "result": None,
                "error": None,
            }
        )
        job_db.insert_job(
            {
                "id": "r1",
                "status": "running",
                "created_at": "t0",
                "updated_at": "t0",
                "payload": {"title": "b"},
                "result": None,
                "error": None,
            }
        )
        job_db.init_db()
        self.assertEqual(job_db.get_job("q1")["status"], "queued")
        self.assertEqual(job_db.get_job("r1")["status"], "failed")
        self.assertIn("interrupted", job_db.get_job("r1")["error"])

    def test_cancel_queued_job(self):
        async def run():
            store = JobStore()
            job = await store.enqueue({"platform": "douyin", "title": "t"})
            cancelled = await store.cancel_job(job["id"])
            self.assertEqual(cancelled["status"], "cancelled")
            self.assertEqual(job_db.get_job(job["id"])["status"], "cancelled")

        asyncio.run(run())

    def test_retry_creates_new_queued_job(self):
        async def run():
            store = JobStore()
            job = await store.enqueue({"platform": "douyin", "title": "t"})
            await store.cancel_job(job["id"])
            retried = await store.retry_job(job["id"])
            self.assertNotEqual(retried["id"], job["id"])
            self.assertEqual(retried["status"], "queued")
            self.assertEqual(retried["payload"]["title"], "t")

        asyncio.run(run())

    def test_start_requeues_persisted_queued_jobs(self):
        job_db.insert_job(
            {
                "id": "persist-q",
                "status": "queued",
                "created_at": "t0",
                "updated_at": "t0",
                "payload": {"title": "keep"},
                "result": None,
                "error": None,
            }
        )

        async def run():
            store = JobStore()
            with patch(
                "web_api.services.publisher.run_publish_job",
                new=AsyncMock(return_value={"ok": True}),
            ):
                store.start()
                # allow worker to claim and finish
                for _ in range(50):
                    job = job_db.get_job("persist-q")
                    if job and job["status"] in {"success", "failed", "cancelled"}:
                        break
                    await asyncio.sleep(0.02)
                await store.stop()
            job = job_db.get_job("persist-q")
            self.assertEqual(job["status"], "success")

        asyncio.run(run())

    def test_update_job_if_status_is_conditional(self):
        job_db.insert_job(
            {
                "id": "c1",
                "status": "queued",
                "created_at": "t0",
                "updated_at": "t0",
                "payload": {},
                "result": None,
                "error": None,
            }
        )
        ok = job_db.update_job_if_status(
            "c1",
            {"queued"},
            status="cancelled",
            updated_at="t1",
            error="cancelled by user",
        )
        self.assertTrue(ok)
        self.assertEqual(job_db.get_job("c1")["status"], "cancelled")
        skipped = job_db.update_job_if_status(
            "c1",
            {"queued"},
            status="running",
            updated_at="t2",
        )
        self.assertFalse(skipped)
        self.assertEqual(job_db.get_job("c1")["status"], "cancelled")


if __name__ == "__main__":
    unittest.main()
