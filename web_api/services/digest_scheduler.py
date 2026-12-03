"""Send one local-day digest after the configured clock time."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta

from web_api.services.digest import in_zone, parse_timestamp
from web_api.services.mail_config import load_effective
from web_api.services.mail_delivery import public_send_error, send_digest

logger = logging.getLogger(__name__)

CHECK_INTERVAL_SECONDS = 30
RETRY_AFTER = timedelta(minutes=15)


def digest_is_due(now: datetime, cfg: dict) -> bool:
    if not cfg.get("enabled"):
        return False
    local = in_zone(now)
    if (cfg.get("last_sent_on") or "") == local.date().isoformat():
        return False
    scheduled = local.replace(
        hour=int(cfg.get("hour", 8)),
        minute=int(cfg.get("minute", 0)),
        second=0,
        microsecond=0,
    )
    if local < scheduled:
        return False
    if cfg.get("last_error"):
        attempt = parse_timestamp(cfg.get("digest_attempt_at"), assume=local)
        if attempt is not None and local - in_zone(attempt) < RETRY_AFTER:
            return False
    return True


class DigestScheduler:
    def __init__(self) -> None:
        self._task: asyncio.Task | None = None
        self._stop = asyncio.Event()

    def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop = asyncio.Event()
        self._task = asyncio.create_task(self._loop(), name="web-api-mail-digest")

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
            except Exception as exc:
                logger.error("daily digest tick failed: %s", public_send_error(exc))
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=CHECK_INTERVAL_SECONDS)
            except asyncio.TimeoutError:
                pass

    async def tick(self) -> None:
        cfg = load_effective()
        now = in_zone(None)
        if not digest_is_due(now, cfg):
            return
        try:
            result = await asyncio.to_thread(send_digest, now, scheduled=True)
            if not result.get("skipped"):
                logger.info("daily digest email sent for %s", now.date().isoformat())
        except Exception as exc:
            logger.error("daily digest email failed: %s", public_send_error(exc))


digest_scheduler = DigestScheduler()
