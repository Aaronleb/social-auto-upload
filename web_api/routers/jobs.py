"""Publish job endpoints."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from sau_commands.arguments import parse_schedule, validate_account_name
from web_api.platforms import get_platform
from web_api.schemas import ApiResponse, PublishJobRequest
from web_api.services.jobs import job_store
from web_api.services.publisher import SCHEDULE_FORMAT_HELP
from web_api.services.validate import build_cli_hint, validate_publish_payload

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _with_cli_hint(job: dict) -> dict:
    data = dict(job)
    data["cli_hint"] = build_cli_hint(job.get("payload") or {})
    return data


@router.get("")
async def list_jobs(
    limit: int = Query(50, ge=1, le=200),
    status: str | None = Query(None),
):
    return ApiResponse(data=job_store.list_jobs(limit=limit, status=status))


@router.get("/{job_id}")
async def get_job(job_id: str):
    job = job_store.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return ApiResponse(data=_with_cli_hint(job))


@router.post("/{job_id}/cancel")
async def cancel_job(job_id: str):
    try:
        job = await job_store.cancel_job(job_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(msg="cancelled", data=_with_cli_hint(job))


@router.post("/{job_id}/retry")
async def retry_job(job_id: str):
    try:
        job = await job_store.retry_job(job_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(msg="queued", data=_with_cli_hint(job))


@router.post("/publish")
async def create_publish_job(body: PublishJobRequest):
    try:
        get_platform(body.platform)
        account = validate_account_name(body.account)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if body.schedule:
        try:
            parse_schedule(body.schedule)
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid schedule. Expected format: {SCHEDULE_FORMAT_HELP}",
            ) from exc

    payload = body.model_dump()
    payload["account"] = account
    try:
        await validate_publish_payload(payload, check_cookie=body.check_cookie)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    job = await job_store.enqueue(payload)
    return ApiResponse(msg="queued", data=_with_cli_hint(job))
