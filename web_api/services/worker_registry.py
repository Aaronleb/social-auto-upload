"""In-memory registry of remote execution workers (heartbeats)."""
from __future__ import annotations

import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

_LOCK = threading.Lock()
_WORKERS: dict[str, dict[str, Any]] = {}
ONLINE_SECONDS = 90


def _now() -> datetime:
    return datetime.now(timezone.utc)


def register(name: str | None = None) -> dict[str, Any]:
    worker_id = uuid.uuid4().hex
    label = (name or "").strip() or f"worker-{worker_id[:8]}"
    return register_existing(worker_id, name=label)


def register_existing(worker_id: str, name: str | None = None) -> dict[str, Any]:
    label = (name or "").strip() or f"worker-{worker_id[:8]}"
    now = _now()
    with _LOCK:
        existing = _WORKERS.get(worker_id)
        record = {
            "id": worker_id,
            "name": label if not existing else existing.get("name") or label,
            "registered_at": (existing or {}).get("registered_at") or now.isoformat(),
            "last_seen_at": now.isoformat(),
        }
        _WORKERS[worker_id] = record
        return dict(record)


def touch(worker_id: str) -> dict[str, Any] | None:
    with _LOCK:
        record = _WORKERS.get(worker_id)
        if not record:
            return None
        record["last_seen_at"] = _now().isoformat()
        return dict(record)


def get(worker_id: str) -> dict[str, Any] | None:
    with _LOCK:
        record = _WORKERS.get(worker_id)
        return dict(record) if record else None


def list_workers(*, online_only: bool = False) -> list[dict[str, Any]]:
    cutoff = _now() - timedelta(seconds=ONLINE_SECONDS)
    with _LOCK:
        items = [dict(v) for v in _WORKERS.values()]
    out: list[dict[str, Any]] = []
    for item in items:
        try:
            seen = datetime.fromisoformat(item["last_seen_at"])
        except (KeyError, TypeError, ValueError):
            seen = None
        online = bool(seen and seen >= cutoff)
        item["online"] = online
        if online_only and not online:
            continue
        out.append(item)
    out.sort(key=lambda x: x.get("last_seen_at") or "", reverse=True)
    return out


def online_count() -> int:
    return len(list_workers(online_only=True))


def reset() -> None:
    """Test helper."""
    with _LOCK:
        _WORKERS.clear()
