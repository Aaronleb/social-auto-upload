"""Remote execution worker protocol (方案 B)."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from web_api.services import job_db, worker_registry
from web_api.services.execution import execution_mode, is_remote, lease_seconds
from web_api.services.jobs import JobStore


class ExecutionModeTests(unittest.TestCase):
    def test_default_local(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SAU_EXECUTION_MODE", None)
            self.assertEqual(execution_mode(), "local")
            self.assertFalse(is_remote())

    def test_remote_aliases(self):
        for value in ("remote", "worker", "distributed", "REMOTE"):
            with mock.patch.dict(os.environ, {"SAU_EXECUTION_MODE": value}):
                self.assertTrue(is_remote())

    def test_lease_bounds(self):
        with mock.patch.dict(os.environ, {"SAU_WORKER_LEASE_SECONDS": "5"}):
            self.assertEqual(lease_seconds(), 30)
        with mock.patch.dict(os.environ, {"SAU_WORKER_LEASE_SECONDS": "99999"}):
            self.assertEqual(lease_seconds(), 3600)


class WorkerLeaseTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self.db_path = Path(self._tmpdir.name) / "jobs.db"
        self._patcher = mock.patch.object(job_db, "DB_PATH", self.db_path)
        self._patcher.start()
        self.addCleanup(self._patcher.stop)
        worker_registry.reset()
        with mock.patch.dict(os.environ, {"SAU_EXECUTION_MODE": "remote"}):
            job_db.init_db()

    def test_claim_heartbeat_and_result(self):
        store = JobStore()
        with mock.patch.dict(os.environ, {"SAU_EXECUTION_MODE": "remote"}):
            import asyncio

            job = asyncio.run(
                store.enqueue({"platform": "xiaohongshu", "action": "upload-note", "account": "a", "title": "t"})
            )
        worker = worker_registry.register("mac")
        claimed = job_db.claim_next_queued(worker["id"], 60)
        self.assertIsNotNone(claimed)
        self.assertEqual(claimed["id"], job["id"])
        self.assertEqual(claimed["status"], "running")
        self.assertEqual(claimed["lease_owner"], worker["id"])
        self.assertTrue(job_db.refresh_lease(job["id"], worker["id"], 60))
        self.assertTrue(
            job_db.finish_leased_job(job["id"], worker["id"], status="success", result={"ok": True})
        )
        done = job_db.get_job(job["id"])
        self.assertEqual(done["status"], "success")
        self.assertIsNone(done["lease_owner"])

    def test_expired_lease_requeues(self):
        import asyncio
        from datetime import datetime, timedelta, timezone

        store = JobStore()
        with mock.patch.dict(os.environ, {"SAU_EXECUTION_MODE": "remote"}):
            job = asyncio.run(
                store.enqueue({"platform": "douyin", "action": "upload-video", "account": "a", "title": "t"})
            )
        worker = worker_registry.register("mac")
        claimed = job_db.claim_next_queued(worker["id"], 60)
        self.assertIsNotNone(claimed)
        past = (datetime.now(timezone.utc) - timedelta(seconds=10)).isoformat()
        job_db.update_job(job["id"], lease_expires_at=past)
        n = job_db.reclaim_expired_leases()
        self.assertEqual(n, 1)
        again = job_db.get_job(job["id"])
        self.assertEqual(again["status"], "queued")
        self.assertIsNone(again["lease_owner"])

    def test_wrong_worker_cannot_finish(self):
        import asyncio

        store = JobStore()
        with mock.patch.dict(os.environ, {"SAU_EXECUTION_MODE": "remote"}):
            job = asyncio.run(
                store.enqueue({"platform": "weibo", "action": "upload-video", "account": "a", "title": "t"})
            )
        owner = worker_registry.register("a")
        other = worker_registry.register("b")
        job_db.claim_next_queued(owner["id"], 60)
        self.assertFalse(
            job_db.finish_leased_job(job["id"], other["id"], status="success", result={})
        )


class RemoteValidateTests(unittest.TestCase):
    def test_remote_skips_cookie_and_browser_check(self):
        import asyncio

        from web_api.services.validate import validate_publish_payload

        payload = {
            "platform": "xiaohongshu",
            "action": "upload-note",
            "account": "any",
            "title": "t",
            "image_ids": ["img1"],
        }

        async def _run() -> None:
            with mock.patch.dict(os.environ, {"SAU_EXECUTION_MODE": "remote"}):
                with mock.patch("web_api.services.validate.get_media", return_value={"kind": "image", "id": "img1"}):
                    with mock.patch("web_api.services.validate.resolve_media_path", return_value=Path("/tmp/a.jpg")):
                        with mock.patch("web_api.services.accounts.check_account") as check:
                            await validate_publish_payload(payload, check_cookie=True)
                            check.assert_not_called()

        asyncio.run(_run())

    def test_media_refs_include_portrait(self):
        from web_api.routers.worker import _media_refs

        with mock.patch(
            "web_api.routers.worker.media_store.get_media",
            side_effect=lambda mid: {"id": mid, "name": f"{mid}.jpg"},
        ):
            refs = _media_refs({"thumbnail_portrait_id": "p1", "file_id": "v1"})
        ids = {r["id"] for r in refs}
        self.assertIn("p1", ids)
        self.assertIn("v1", ids)


class RemoteJobStoreTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self.db_path = Path(self._tmpdir.name) / "jobs.db"
        self._patcher = mock.patch.object(job_db, "DB_PATH", self.db_path)
        self._patcher.start()
        self.addCleanup(self._patcher.stop)

    def test_remote_start_does_not_drain_queue(self):
        import asyncio

        async def _run() -> None:
            store = JobStore()
            store.start()
            self.assertIsNone(store._worker_task)
            self.assertIsNotNone(store._reclaim_task)
            await store.stop()

        with mock.patch.dict(os.environ, {"SAU_EXECUTION_MODE": "remote"}):
            asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
