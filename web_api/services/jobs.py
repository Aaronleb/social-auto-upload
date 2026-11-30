"""Persistent publish job queue with a single asyncio worker."""
from __future__ import annotations

import asyncio
import logging
import traceback
import uuid
from datetime import datetime, timezone
from typing import Any

from web_api.services import job_db
from web_api.services.publisher import run_publish_job

logger = logging.getLogger(__name__)


class JobStore:
    def __init__(self) -> None:
        self._queue: asyncio.Queue[str] = asyncio.Queue()
        self._worker_task: asyncio.Task | None = None
        self._lock = asyncio.Lock()
        self._current_job_id: str | None = None
        self._started = False

    def start(self) -> None:
        job_db.init_db()
        if self._worker_task is None or self._worker_task.done():
            self._worker_task = asyncio.create_task(self._worker_loop(), name="web-api-job-worker")
        if not self._started:
            self._started = True
            # Queued jobs from previous process were marked failed on init_db.
            # Nothing to re-queue.

    async def stop(self) -> None:
        if self._current_job_id:
            await self._set_status(self._current_job_id, "failed", error="worker stopped")
            self._current_job_id = None
        if self._worker_task and not self._worker_task.done():
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass

    def list_jobs(self, limit: int = 50, status: str | None = None) -> list[dict]:
        return job_db.list_jobs(limit=limit, status=status)

    def get_job(self, job_id: str) -> dict | None:
        return job_db.get_job(job_id)

    async def enqueue(self, payload: dict[str, Any]) -> dict:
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
        }
        async with self._lock:
            job_db.insert_job(job)
        await self._queue.put(job_id)
        return dict(job)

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

    async def _worker_loop(self) -> None:
        while True:
            job_id = await self._queue.get()
            job = job_db.get_job(job_id)
            if not job or job.get("status") == "cancelled":
                self._queue.task_done()
                continue
            self._current_job_id = job_id
            await self._set_status(job_id, "running", error=None)
            try:
                result = await run_publish_job(job["payload"])
                await self._set_status(job_id, "success", result=result, error=None)
            except asyncio.CancelledError:
                await self._set_status(job_id, "cancelled", error="cancelled", result=None)
                raise
            except Exception as exc:  # noqa: BLE001
                logger.exception("Publish job %s failed\n%s", job_id, traceback.format_exc())
                await self._set_status(job_id, "failed", error=str(exc), result=None)
            finally:
                self._current_job_id = None
                self._queue.task_done()


job_store = JobStore()
