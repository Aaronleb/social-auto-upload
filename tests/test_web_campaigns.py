"""Tests for campaign model: 计划聚合、状态推导、取消/重试。"""
from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from web_api.services import campaign_db, job_db
from web_api.services import campaigns as campaign_service
from web_api.services.jobs import JobStore


def _payload(account: str = "acc") -> dict:
    return {"platform": "douyin", "action": "upload-video", "title": "t", "account": account}


class CampaignStatusTests(unittest.TestCase):
    def test_derive_status(self):
        self.assertEqual(campaign_service.derive_status({}), "empty")
        self.assertEqual(campaign_service.derive_status({"queued": 2}), "queued")
        self.assertEqual(campaign_service.derive_status({"running": 1, "queued": 1}), "running")
        self.assertEqual(campaign_service.derive_status({"success": 2}), "success")
        self.assertEqual(campaign_service.derive_status({"success": 1, "failed": 1}), "partial")
        self.assertEqual(campaign_service.derive_status({"failed": 2}), "failed")
        self.assertEqual(campaign_service.derive_status({"cancelled": 1}), "cancelled")

    def test_counts_and_progress(self):
        data = campaign_service.enrich(
            {"id": "c1", "platform": "douyin", "action": "upload-video", "title": "t"},
            {"success": 3, "failed": 1},
        )
        self.assertEqual(data["counts"], {
            "total": 4, "queued": 0, "running": 0, "success": 3, "failed": 1, "cancelled": 0,
        })
        self.assertEqual(data["progress"], 75)
        self.assertEqual(data["status"], "partial")


class CampaignStoreTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "web_jobs.db"
        self._db_patch = patch.object(job_db, "DB_PATH", self.db_path)
        self._db_patch.start()
        job_db.init_db()
        campaign_db.init_db()

    def tearDown(self):
        self._db_patch.stop()
        self._tmpdir.cleanup()

    def _insert_job(self, campaign_id: str, account: str, status: str) -> None:
        job_db.insert_job({
            "id": f"{campaign_id}-{account}",
            "status": status,
            "created_at": "t0",
            "updated_at": "t0",
            "payload": _payload(account),
            "result": None,
            "error": None,
            "campaign_id": campaign_id,
        })

    def test_create_list_and_detail(self):
        body = SimpleNamespace(
            platform="douyin",
            action="upload-video",
            accounts=["a1", "a2"],
            account="",
            title="春季上新",
            desc="d",
            note="",
            check_cookie=False,
            model_dump=lambda: {"platform": "douyin", "action": "upload-video", "title": "春季上新"},
        )

        with patch.object(campaign_service, "validate_publish_payload", AsyncMock(return_value=None)):
            created = asyncio.run(campaign_service.create(body))

        self.assertEqual(created["queued_count"], 2)
        cid = created["id"]

        listed = campaign_service.list_with_counts(platform="douyin")
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["counts"]["total"], 2)
        self.assertEqual(listed[0]["status"], "queued")

        # 一个成功一个失败 → partial
        created_jobs = job_db.list_jobs(limit=10, campaign_id=cid)
        self.assertEqual(len(created_jobs), 2)
        job_db.update_job(created_jobs[0]["id"], status="success")
        job_db.update_job(created_jobs[1]["id"], status="failed", error="boom")
        detail = campaign_service.get_detail(cid)
        self.assertEqual(detail["status"], "partial")
        self.assertEqual(detail["counts"]["success"], 1)
        self.assertEqual(detail["counts"]["failed"], 1)
        self.assertEqual(len(detail["jobs"]), 2)

    def test_retry_preserves_campaign_membership(self):
        campaign = campaign_db.create_campaign(
            platform="douyin",
            action="upload-video",
            title="重试计划",
            description="",
            payload=_payload(),
            accounts=["a1"],
        )
        self._insert_job(campaign["id"], "a1", "failed")

        retried = asyncio.run(JobStore().retry_job(f"{campaign['id']}-a1"))

        self.assertEqual(retried["campaign_id"], campaign["id"])
        detail = campaign_service.get_detail(campaign["id"])
        self.assertEqual(detail["counts"]["queued"], 1)
        self.assertEqual(detail["counts"]["failed"], 1)

    def test_create_rolls_back_when_nothing_queued(self):
        body = SimpleNamespace(
            platform="douyin",
            action="upload-video",
            accounts=["a1"],
            account="",
            title="失败计划",
            desc="",
            note="",
            check_cookie=True,
            model_dump=lambda: {"platform": "douyin", "action": "upload-video", "title": "失败计划"},
        )
        with patch.object(
            campaign_service,
            "validate_publish_payload",
            AsyncMock(side_effect=ValueError("cookie missing")),
        ):
            with self.assertRaises(ValueError):
                asyncio.run(campaign_service.create(body))

        self.assertEqual(campaign_db.list_campaigns(), [])

    def test_cancel_marks_children(self):
        cid = "c-cancel"
        campaign_db.create_campaign(
            platform="douyin",
            action="upload-video",
            title="取消我",
            description="",
            payload=_payload(),
            accounts=["a1"],
        )
        # 用真实 id 覆盖，保证 detail 能查到子任务
        real = campaign_db.list_campaigns()[0]["id"]
        self._insert_job(real, "a1", "queued")

        with patch.object(campaign_service.job_store, "cancel_job", AsyncMock(return_value={})):
            result = asyncio.run(campaign_service.cancel(real))

        self.assertEqual(result["cancelled"], 1)
        self.assertEqual(campaign_db.get_campaign(real)["status"], "cancelled")
        self.assertTrue(cid)


if __name__ == "__main__":
    unittest.main()
