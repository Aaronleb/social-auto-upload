"""Remote execution worker protocol (方案 B)."""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from web_api.schemas import ApiResponse
from web_api.services import job_db, media_store, worker_registry
from web_api.services.execution import execution_mode, is_remote, lease_seconds

router = APIRouter(prefix="/worker", tags=["worker"])


class WorkerRegisterRequest(BaseModel):
    name: str = ""


class WorkerResultRequest(BaseModel):
    worker_id: str
    status: Literal["success", "failed", "cancelled"]
    result: Any = None
    error: str | None = None


class WorkerHeartbeatRequest(BaseModel):
    worker_id: str


def _require_remote() -> None:
    if not is_remote():
        raise HTTPException(
            status_code=400,
            detail="当前不是远程执行模式。服务器请设置 SAU_EXECUTION_MODE=remote。",
        )


def _media_refs(payload: dict[str, Any]) -> list[dict[str, str]]:
    ids: list[str] = []
    for key in (
        "file_id",
        "thumbnail_id",
        "thumbnail_landscape_id",
        "thumbnail_portrait_id",
    ):
        value = payload.get(key)
        if value:
            ids.append(str(value))
    for value in payload.get("image_ids") or []:
        if value:
            ids.append(str(value))
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    for media_id in ids:
        if media_id in seen:
            continue
        seen.add(media_id)
        item = media_store.get_media(media_id)
        if not item:
            continue
        out.append(
            {
                "id": media_id,
                "filename": str(item.get("name") or item.get("filename") or media_id),
                "path": f"/api/media/{media_id}/file",
            }
        )
    return out


@router.get("/status")
async def worker_status():
    workers = worker_registry.list_workers()
    return ApiResponse(
        data={
            "execution_mode": execution_mode(),
            "lease_seconds": lease_seconds(),
            "queued_jobs": job_db.count_queued(),
            "workers_online": worker_registry.online_count(),
            "workers": workers,
        }
    )


@router.post("/register")
async def register_worker(body: WorkerRegisterRequest):
    _require_remote()
    worker = worker_registry.register(body.name)
    return ApiResponse(
        data={
            **worker,
            "lease_seconds": lease_seconds(),
            "poll_hint_seconds": 3,
        },
        msg="registered",
    )


class WorkerClaimRequest(BaseModel):
    worker_id: str = Field(..., min_length=8)


def _ensure_worker(worker_id: str) -> None:
    """Accept known registry entries, or a worker that still owns a SQLite lease."""
    if worker_registry.touch(worker_id):
        return
    # Control-plane restart drops the in-memory registry; revive from an active lease.
    from web_api.services.job_db import list_jobs

    owned = [
        j
        for j in list_jobs(limit=20, status="running")
        if j.get("lease_owner") == worker_id
    ]
    if not owned:
        raise HTTPException(status_code=404, detail="未知执行节点，请先 register")
    worker_registry.register_existing(worker_id, name=f"revived-{worker_id[:8]}")


@router.post("/claim")
async def claim_job(body: WorkerClaimRequest):
    _require_remote()
    _ensure_worker(body.worker_id)
    job_db.reclaim_expired_leases()
    job = job_db.claim_next_queued(body.worker_id, lease_seconds())
    if not job:
        return ApiResponse(data=None, msg="empty")
    payload = dict(job.get("payload") or {})
    return ApiResponse(
        data={
            "job": job,
            "media": _media_refs(payload),
            "lease_seconds": lease_seconds(),
        }
    )


@router.post("/{job_id}/heartbeat")
async def heartbeat(job_id: str, body: WorkerHeartbeatRequest):
    _require_remote()
    _ensure_worker(body.worker_id)
    job = job_db.get_job(job_id)
    if job and job.get("status") == "cancelled":
        raise HTTPException(status_code=409, detail="任务已取消")
    ok = job_db.refresh_lease(job_id, body.worker_id, lease_seconds())
    if not ok:
        raise HTTPException(status_code=409, detail="租约无效或任务已不在执行中")
    return ApiResponse(msg="ok", data={"lease_seconds": lease_seconds()})


@router.post("/{job_id}/result")
async def submit_result(job_id: str, body: WorkerResultRequest):
    _require_remote()
    _ensure_worker(body.worker_id)
    ok = job_db.finish_leased_job(
        job_id,
        body.worker_id,
        status=body.status,
        result=body.result,
        error=body.error,
    )
    if not ok:
        raise HTTPException(status_code=409, detail="无法提交结果：租约不匹配或任务已结束")
    return ApiResponse(msg="accepted", data=job_db.get_job(job_id))
