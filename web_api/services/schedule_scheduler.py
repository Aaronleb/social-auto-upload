"""Check due pull schedules without overlapping browser runs."""
from __future__ import annotations

import asyncio
import logging

from web_api.services import schedule_db
from web_api.services.schedule_runner import busy, execute

logger = logging.getLogger(__name__)

CHECK_INTERVAL_SECONDS = 30


class PullScheduler:
    def __init__(self) -> None:
        self._task: asyncio.Task | None = None
        self._stop = asyncio.Event()

    def start(self) -> None:
        if self._task and not self._task.done():
            return
        schedule_db.recover_interrupted()
        self._stop = asyncio.Event()
        self._task = asyncio.create_task(self._loop(), name="web-api-pull-schedule")

    async def stop(self) -> None:
        self._stop.set()
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._task = None

    async def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                await self.tick()
            except Exception:
                logger.exception("pull schedule tick failed")
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=CHECK_INTERVAL_SECONDS)
            except asyncio.TimeoutError:
                pass

    async def tick(self) -> None:
        if busy():
            return
        schedule = schedule_db.try_begin(None)
        if not schedule:
            return
        result = await execute(schedule)
        logger.info(
            "scheduled pull %s/%s %s",
            schedule["platform"],
            schedule["account"],
            result.get("status"),
        )


pull_scheduler = PullScheduler()
