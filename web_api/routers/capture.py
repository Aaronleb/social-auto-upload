"""Collect published items from each connected platform."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from sau_commands.arguments import validate_account_name
from web_api.platforms import get_platform
from web_api.schemas import ApiResponse, CaptureSyncRequest
from web_api.services import capture_db
from web_api.services.capture_filter import parse_posted_bound
from web_api.services.capture_platforms import capture_catalog, get_capture_spec
from web_api.services.capture_sync import sync_capture

router = APIRouter(prefix="/capture", tags=["capture"])


def _account(account: str | None) -> str | None:
    if not account:
        return None
    try:
        return validate_account_name(account)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _platform(platform: str) -> str:
    try:
        get_platform(platform)
        get_capture_spec(platform)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return platform


@router.get("/platforms")
async def list_capture_platforms():
    return ApiResponse(data=capture_catalog())


@router.get("/sources")
async def list_sources(platform: str | None = None, account: str | None = None):
    if platform:
        platform = _platform(platform)
    return ApiResponse(data=capture_db.list_sources(platform, _account(account)))


def _bounds(posted_from: str | None, posted_to: str | None) -> tuple[str, str]:
    try:
        start = parse_posted_bound(posted_from, end=False)
        end = parse_posted_bound(posted_to, end=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if start and end and start > end:
        raise HTTPException(status_code=400, detail="创建时间的开始不能晚于结束")
    return start, end


@router.get("/items")
async def list_items(
    platform: str | None = None,
    account: str | None = None,
    target_id: str | None = None,
    min_liked: int | None = Query(None, ge=0, le=100_000_000),
    posted_from: str | None = None,
    posted_to: str | None = None,
    limit: int = Query(100, ge=1, le=200),
):
    if platform:
        platform = _platform(platform)
    start, end = _bounds(posted_from, posted_to)
    return ApiResponse(
        data=capture_db.list_items(
            platform=platform,
            viewer_account=_account(account),
            target_id=(target_id or "").strip() or None,
            min_liked=min_liked,
            posted_from=start,
            posted_to=end,
            limit=limit,
        )
    )


@router.post("/sync")
async def sync(body: CaptureSyncRequest):
    from web_api.services.execution import reject_remote_browser

    reject_remote_browser()
    _platform(body.platform)
    try:
        start, end = _bounds(body.posted_from, body.posted_to)
        data = await sync_capture(
            platform=body.platform,
            account=body.account,
            profile=body.profile,
            headless=body.headless,
            min_liked=body.min_liked,
            posted_from=start,
            posted_to=end,
        )
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=data, msg=data["message"])


@router.delete("/sources")
async def remove_source(
    platform: str = Query(...),
    account: str = Query(...),
    target_id: str = Query(...),
):
    platform = _platform(platform)
    account = _account(account) or ""
    removed = capture_db.delete_source(platform, account, target_id.strip())
    if not removed:
        raise HTTPException(status_code=404, detail="没有这条采集记录")
    return ApiResponse(msg="已移除")
