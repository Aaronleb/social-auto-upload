"""Persistent publish job queue.

local mode  — single in-process asyncio worker (default)
remote mode — queue only; `sau worker` claims jobs via /api/worker/*
"""
from __future__ import annotations

import asyncio
import logging
import traceback
import uuid
from datetime import datetime, timezone
from typing import Any

from web_api.services import job_db
from web_api.services.execution import is_remote

logger = logging.getLogger(__name__)


class JobStore:
    def __init__(self) -> None:
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._worker_task: asyncio.Task | None = None
        self._reclaim_task: asyncio.Task | None = None
        self._current_run_task: asyncio.Task | None = None
        self._lock = asyncio.Lock()
        self._current_job_id: str | None = None
        self._started = False
        self._stopping = False

    def start(self) -> None:
        self._stopping = False
        job_db.init_db()
        if is_remote():
            if self._reclaim_task is None or self._reclaim_task.done():
                self._reclaim_task = asyncio.create_task(
                    self._reclaim_loop(), name="web-api-lease-reclaim"
                )
            if not self._started:
                self._started = True
                logger.info(
                    "Remote execution mode: publish jobs wait for sau worker (%s queued)",
                    job_db.count_queued(),
                )
            return

        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(self._worker_loop(), name="web-api-job-worker")
        if not self._started:
            self._started = True
            for job_id in job_db.list_queued_ids():
                self._queue.put_nowait(job_id)
            logger.info("Re-queued %s pending jobs after startup", self._queue.qsize())

    async def stop(self) -> None:
        self._stopping = True
        if self._current_run_task and not self._current_run_task.done():
            self._current_run_task.cancel()
            try:
                await self._current_run_task
            except asyncio.CancelledError:
                pass
        if self._current_job_id and not is_remote():
            job = job_db.get_job(self._current_job_id)
            if job and job.get("status") == "running":
                await self._set_status(
                    self._current_job_id,
                    "failed",
                    error="interrupted by worker stop",
                )
            self._current_job_id = None
        for task in (self._worker_task, self._reclaim_task):
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

    def list_jobs(
        self,
        limit: int = 50,
        status: str | None = None,
        platform: str | None = None,
        offset: int = 0,
        campaign_id: str | None = None,
    ) -> list[dict]:
        return job_db.list_jobs(
            limit=limit,
            status=status,
            platform=platform,
            offset=offset,
            campaign_id=campaign_id,
        )

    def stats(self, platform: str | None = None) -> dict:
        return job_db.job_stats(platform=platform)

    def get_job(self, job_id: str) -> dict | None:
        return job_db.get_job(job_id)

    async def enqueue(self, payload: dict[str, Any], campaign_id: str | None = None) -> dict:
        job_id = uuid.uuid4().hex
        now = datetime.now(timezone.utc).isoformat()
        job = {
            "id": job_id,
            "status": "queued",
            "created_at": now,
            "updated_at": now,
            "payload": payload,
            "result": None,
            "error": None,
            "campaign_id": campaign_id,
            "lease_owner": None,
            "lease_expires_at": None,
        }
        async with self._lock:
            job_db.insert_job(job)
        if not is_remote():
            await self._queue.put(job_id)
        return dict(job)

    async def cancel_job(self, job_id: str) -> dict:
        job = job_db.get_job(job_id)
        if not job:
            raise LookupError("job not found")
        if job["status"] not in {"queued", "running"}:
            raise ValueError("only queued or running jobs can be cancelled")

        updated = job_db.update_job_if_status(
            job_id,
            {"queued", "running"},
            status="cancelled",
            error="cancelled by user",
            result=None,
            lease_owner=None,
            lease_expires_at=None,
            updated_at=datetime.now(timezone.utc).isoformat(),
        )
        if not updated:
            refreshed = job_db.get_job(job_id)
            raise ValueError(f"unable to cancel job in status {refreshed and refreshed.get('status')}")

        if self._current_job_id == job_id and self._current_run_task and not self._current_run_task.done():
            self._current_run_task.cancel()
        refreshed = job_db.get_job(job_id)
        assert refreshed is not None
        return refreshed

    async def retry_job(self, job_id: str) -> dict:
        job = job_db.get_job(job_id)
        if not job:
            raise LookupError("job not found")
        if job["status"] not in {"failed", "cancelled"}:
            raise ValueError("only failed or cancelled jobs can be retried")
        payload = dict(job.get("payload") or {})
        if not payload:
            raise ValueError("job payload is empty")
        return await self.enqueue(payload, campaign_id=job.get("campaign_id"))

    async def _set_status(self, job_id: str, status: str, **extra: Any) -> None:
        async with self._lock:
            fields: dict[str, Any] = {
                "status": status,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            if "result" in extra:
                fields["result"] = extra["result"]
            if "error" in extra:
                fields["error"] = extra["error"]
            job_db.update_job(job_id, **fields)

    async def _reclaim_loop(self) -> None:
        while True:
            try:
                n = job_db.reclaim_expired_leases()
                if n:
                    logger.info("Reclaimed %s expired worker lease(s)", n)
            except Exception:  # noqa: BLE001
                logger.exception("Lease reclaim failed")
            await asyncio.sleep(15)

    async def _worker_loop(self) -> None:
        while True:
            job_id = await self._queue.get()
            try:
                job = job_db.get_job(job_id)
                if not job or job.get("status") != "queued":
                    continue

                claimed = job_db.update_job_if_status(
                    job_id,
                    {"queued"},
                    status="running",
                    error=None,
                    updated_at=datetime.now(timezone.utc).isoformat(),
                )
                if not claimed:
                    continue

                self._current_job_id = job_id
                # 懒加载发布栈：控制面（只查列表/统计）不必加载 patchright/cv2 等重依赖
                from web_api.services.publisher import run_publish_job

                run_task = asyncio.create_task(run_publish_job(job["payload"]))
                self._current_run_task = run_task
                try:
                    result = await run_task
                    current = job_db.get_job(job_id)
                    if current and current.get("status") == "cancelled":
                        continue
                    job_db.update_job_if_status(
                        job_id,
                        {"running"},
                        status="success",
                        result=result,
                        error=None,
                        updated_at=datetime.now(timezone.utc).isoformat(),
                    )
                except asyncio.CancelledError:
                    if self._stopping:
                        job_db.update_job_if_status(
                            job_id,
                            {"running", "cancelled"},
                            status="failed",
                            error="interrupted by worker stop",
                            result=None,
                            updated_at=datetime.now(timezone.utc).isoformat(),
                        )
                        raise
                    current = job_db.get_job(job_id)
                    if current and current.get("status") != "cancelled":
                        job_db.update_job_if_status(
                            job_id,
                            {"running"},
                            status="cancelled",
                            error="cancelled",
                            result=None,
                            updated_at=datetime.now(timezone.utc).isoformat(),
                        )
                except Exception as exc:  # noqa: BLE001
                    current = job_db.get_job(job_id)
                    if current and current.get("status") == "cancelled":
                        continue
                    logger.exception("Publish job %s failed\n%s", job_id, traceback.format_exc())
                    job_db.update_job_if_status(
                        job_id,
                        {"running"},
                        status="failed",
                        error=str(exc),
                        result=None,
                        updated_at=datetime.now(timezone.utc).isoformat(),
                    )
                finally:
                    self._current_run_task = None
                    self._current_job_id = None
            finally:
                self._queue.task_done()


job_store = JobStore()
