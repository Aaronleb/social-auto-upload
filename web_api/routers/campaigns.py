"""Campaign endpoints: 推广计划（一次推广 = 多账号执行同一模板）。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from web_api.schemas import ApiResponse, PublishJobRequest
from web_api.services import campaigns as campaign_service
from web_api.services.jobs import job_store
from web_api.services.validate import build_cli_hint

router = APIRouter(prefix="/campaigns", tags=["campaigns"])

CAMPAIGN_STATUSES = ("queued", "running", "success", "partial", "failed", "cancelled")


def _with_hints(item: dict) -> dict:
    jobs = item.get("jobs")
    if jobs:
        item["jobs"] = [{**job, "cli_hint": build_cli_hint(job.get("payload") or {})} for job in jobs]
    return item


@router.post("")
async def create_campaign(body: PublishJobRequest):
    try:
        data = await campaign_service.create(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(msg="queued", data=_with_hints(data))


@router.get("")
async def list_campaigns(
    platform: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    return ApiResponse(
        data=campaign_service.list_with_counts(
            platform=platform, status=status, limit=limit, offset=offset
        )
    )


@router.get("/statuses")
async def campaign_statuses():
    return ApiResponse(data=list(CAMPAIGN_STATUSES))


@router.get("/{campaign_id}")
async def get_campaign(campaign_id: str):
    data = campaign_service.get_detail(campaign_id)
    if not data:
        raise HTTPException(status_code=404, detail="campaign not found")
    return ApiResponse(data=_with_hints(data))


@router.post("/{campaign_id}/cancel")
async def cancel_campaign(campaign_id: str):
    try:
        data = await campaign_service.cancel(campaign_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(msg="cancelled", data=data)


@router.post("/{campaign_id}/retry")
async def retry_campaign(campaign_id: str):
    """对计划中失败/取消的子任务逐一重试。"""
    detail = campaign_service.get_detail(campaign_id)
    if not detail:
        raise HTTPException(status_code=404, detail="campaign not found")
    retried = 0
    for job in detail["jobs"]:
        if job["status"] in ("failed", "cancelled"):
            try:
                await job_store.retry_job(job["id"])
                retried += 1
            except (LookupError, ValueError):
                continue
    if not retried:
        raise HTTPException(status_code=400, detail="没有可重试的子任务")
    return ApiResponse(msg="queued", data=campaign_service.get_detail(campaign_id))
