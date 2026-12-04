"""Schedules that pull likes, comments, shares, comment details, and messages."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Query

from sau_commands.arguments import resolve_account_file, validate_account_name
from web_api.platforms import PLATFORMS, get_platform
from web_api.schemas import ApiResponse, ScheduleUpsertRequest
from web_api.services import schedule_db
from web_api.services.inbox_sync import SUPPORTED_COMMENT_PLATFORMS, SUPPORTED_DM_PLATFORMS
from web_api.services.schedule_runner import busy, execute

router = APIRouter(prefix="/schedules", tags=["schedules"])


def _capabilities() -> dict:
    return {
        "metrics": [{"id": pid, "name": spec.name} for pid, spec in PLATFORMS.items()],
        "comments": [{"id": pid, "name": get_platform(pid).name} for pid in SUPPORTED_COMMENT_PLATFORMS],
        "messages": [{"id": pid, "name": get_platform(pid).name} for pid in SUPPORTED_DM_PLATFORMS],
        "min_interval_minutes": schedule_db.MIN_INTERVAL_MINUTES,
        "max_interval_minutes": schedule_db.MAX_INTERVAL_MINUTES,
    }


def _prepare(body: ScheduleUpsertRequest) -> tuple[str, str]:
    try:
        get_platform(body.platform)
        account = validate_account_name(body.account)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    cookie = resolve_account_file(body.platform, account)
    if not cookie.exists() or cookie.stat().st_size < 8:
        raise HTTPException(status_code=400, detail="这个账号还没有登录，请先到管理里的账号页扫码")
    return body.platform, account


@router.get("/capabilities")
async def capabilities():
    return ApiResponse(data=_capabilities())


@router.get("")
async def list_schedules():
    return ApiResponse(data=schedule_db.list_schedules())


@router.get("/runs")
async def list_runs(limit: int = Query(30, ge=1, le=100)):
    return ApiResponse(data=schedule_db.list_runs(limit=limit))


@router.post("")
async def create_schedule(body: ScheduleUpsertRequest):
    from web_api.services.execution import reject_remote_browser

    reject_remote_browser()
    platform, account = _prepare(body)
    try:
        created = schedule_db.create_schedule(
            platform=platform,
            account=account,
            interval_minutes=body.interval_minutes,
            pull_metrics=body.pull_metrics,
            pull_comments=body.pull_comments,
            pull_messages=body.pull_messages,
            headless=body.headless,
            enabled=body.enabled,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(msg="已保存定时任务", data=created)


@router.put("/{schedule_id}")
async def update_schedule(schedule_id: str, body: ScheduleUpsertRequest):
    platform, account = _prepare(body)
    current = schedule_db.get_schedule(schedule_id)
    if not current:
        raise HTTPException(status_code=404, detail="定时任务不存在")
    if current["platform"] != platform or current["account"] != account:
        raise HTTPException(status_code=400, detail="不能改定时任务的平台或账号，请新建一条")
    if current["last_status"] == "running":
        raise HTTPException(status_code=409, detail="任务正在执行，稍后再改")
    try:
        updated = schedule_db.update_schedule(
            schedule_id,
            interval_minutes=body.interval_minutes,
            pull_metrics=body.pull_metrics,
            pull_comments=body.pull_comments,
            pull_messages=body.pull_messages,
            headless=body.headless,
            enabled=body.enabled,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(msg="已更新", data=updated)


@router.delete("/{schedule_id}")
async def remove_schedule(schedule_id: str):
    current = schedule_db.get_schedule(schedule_id)
    if not current:
        raise HTTPException(status_code=404, detail="定时任务不存在")
    if current["last_status"] == "running":
        raise HTTPException(status_code=409, detail="任务正在执行，不能删除")
    schedule_db.delete_schedule(schedule_id)
    return ApiResponse(msg="已删除")


@router.post("/{schedule_id}/run")
async def run_now(schedule_id: str):
    from web_api.services.execution import reject_remote_browser

    reject_remote_browser()
    if busy():
        raise HTTPException(status_code=409, detail="已有定时任务在执行")
    schedule = schedule_db.try_begin(schedule_id)
    if not schedule:
        current = schedule_db.get_schedule(schedule_id)
        if not current:
            raise HTTPException(status_code=404, detail="定时任务不存在")
        raise HTTPException(status_code=409, detail="任务正在执行")

    async def _job() -> None:
        await execute(schedule)

    asyncio.create_task(_job())
    return ApiResponse(msg="已开始拉取", data=schedule)
