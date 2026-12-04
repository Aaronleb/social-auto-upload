"""Control-plane vs local execution mode.

local  — API process runs publish jobs itself (default, current behavior)
remote — API only queues jobs; a `sau worker` claims and executes them
"""
from __future__ import annotations

import os

ENV_MODE = "SAU_EXECUTION_MODE"
LEASE_SECONDS_ENV = "SAU_WORKER_LEASE_SECONDS"
DEFAULT_LEASE_SECONDS = 120


def execution_mode() -> str:
    raw = (os.environ.get(ENV_MODE) or "local").strip().lower()
    return "remote" if raw in {"remote", "worker", "distributed"} else "local"


def is_remote() -> bool:
    return execution_mode() == "remote"


def lease_seconds() -> int:
    raw = (os.environ.get(LEASE_SECONDS_ENV) or "").strip()
    try:
        value = int(raw) if raw else DEFAULT_LEASE_SECONDS
    except ValueError:
        value = DEFAULT_LEASE_SECONDS
    return max(30, min(value, 3600))


def remote_browser_blocked_message() -> str:
    return (
        "当前是远程执行模式：服务器不跑浏览器。"
        "请在本机启动 sau worker，或把 SAU_EXECUTION_MODE 改回 local。"
    )


def reject_remote_browser() -> None:
    """Raise 503 when this API would open Chromium on a control-plane host."""
    if not is_remote():
        return
    from fastapi import HTTPException

    raise HTTPException(status_code=503, detail=remote_browser_blocked_message())
