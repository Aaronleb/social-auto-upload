"""Publish job endpoints."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from sau_commands.arguments import SCHEDULE_FORMAT as SCHEDULE_FORMAT_HELP
from sau_commands.arguments import parse_schedule, validate_account_name
from web_api.platforms import get_platform
from web_api.schemas import ApiResponse, PublishJobRequest
from web_api.services.jobs import job_store
from web_api.services.validate import build_cli_hint, validate_publish_payload

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _with_cli_hint(job: dict) -> dict:
    data = dict(job)
    data["cli_hint"] = build_cli_hint(job.get("payload") or {})
    return data


def _resolve_accounts(body: PublishJobRequest) -> list[str]:
    raw = list(body.accounts or [])
    if body.account:
        raw.insert(0, body.account)
    seen: set[str] = set()
    accounts: list[str] = []
    for item in raw:
        name = (item or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        accounts.append(validate_account_name(name))
    if not accounts:
        raise ValueError("至少选择一个账号")
    return accounts


@router.get("")
async def list_jobs(
    limit: int = Query(50, ge=1, le=200),
    status: str | None = Query(None),
    platform: str | None = Query(None),
    offset: int = Query(0, ge=0),
):
    return ApiResponse(
        data=job_store.list_jobs(limit=limit, status=status, platform=platform, offset=offset)
    )


@router.get("/stats")
async def job_stats(platform: str | None = Query(None)):
    return ApiResponse(data=job_store.stats(platform=platform))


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
        accounts = _resolve_accounts(body)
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

    base_payload = body.model_dump()
    base_payload.pop("accounts", None)

    queued: list[dict] = []
    errors: list[dict] = []
    for account in accounts:
        payload = dict(base_payload)
        payload["account"] = account
        try:
            await validate_publish_payload(payload, check_cookie=body.check_cookie)
            job = await job_store.enqueue(payload)
            queued.append(_with_cli_hint(job))
        except (ValueError, FileNotFoundError) as exc:
            errors.append({"account": account, "error": str(exc)})

    if not queued:
        detail = errors[0]["error"] if errors else "未能入队任何任务"
        raise HTTPException(status_code=400, detail=detail)

    # Backward compatible: single-account callers still get data.id
    primary = queued[0]
    return ApiResponse(
        msg="queued",
        data={
            **primary,
            "jobs": queued,
            "errors": errors,
            "queued_count": len(queued),
            "error_count": len(errors),
        },
    )
