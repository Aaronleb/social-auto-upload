"""Unified comments + DM inbox endpoints."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Query

from sau_commands.arguments import validate_account_name
from web_api.platforms import get_platform
from web_api.schemas import ApiResponse, InboxSyncRequest
from web_api.services import inbox_store
from web_api.services.inbox_sync import (
    SUPPORTED_COMMENT_PLATFORMS,
    SUPPORTED_DM_PLATFORMS,
    capabilities,
    sync_comments,
    sync_dms,
)

router = APIRouter(prefix="/inbox", tags=["inbox"])


@router.get("/capabilities")
async def inbox_capabilities():
    return ApiResponse(data=capabilities())


@router.get("/stats")
async def inbox_stats():
    return ApiResponse(data=inbox_store.stats())


@router.get("/comments")
async def get_comments(
    platform: str | None = None,
    account: str | None = None,
    limit: int = Query(100, ge=1, le=500),
):
    return ApiResponse(
        data=inbox_store.list_comments(platform=platform, account=account, limit=limit)
    )


@router.get("/conversations")
async def get_conversations(
    platform: str | None = None,
    account: str | None = None,
    limit: int = Query(100, ge=1, le=500),
):
    return ApiResponse(
        data=inbox_store.list_conversations(platform=platform, account=account, limit=limit)
    )


@router.get("/messages")
async def get_messages(
    platform: str = Query(...),
    account: str = Query(...),
    conv_id: str = Query(...),
    limit: int = Query(200, ge=1, le=500),
):
    return ApiResponse(
        data=inbox_store.list_messages(
            platform=platform, account=account, conv_id=conv_id, limit=limit
        )
    )


@router.get("/sync-runs")
async def get_sync_runs(limit: int = Query(30, ge=1, le=100)):
    return ApiResponse(data=inbox_store.list_sync_runs(limit=limit))


@router.get("/sync-runs/{run_id}")
async def get_sync_run(run_id: str):
    run = inbox_store.get_sync_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="sync run not found")
    return ApiResponse(data=run)


@router.post("/sync/comments")
async def trigger_comment_sync(body: InboxSyncRequest):
    from web_api.services.execution import reject_remote_browser

    reject_remote_browser()
    try:
        get_platform(body.platform)
        account = validate_account_name(body.account)
        if body.platform not in SUPPORTED_COMMENT_PLATFORMS:
            raise ValueError(f"{body.platform} 暂不支持评论同步")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    run = inbox_store.create_sync_run(kind="comments", platform=body.platform, account=account)

    async def _job() -> None:
        await sync_comments(
            body.platform, account, headless=body.headless, run_id=run["id"]
        )

    asyncio.create_task(_job())
    return ApiResponse(msg="sync started", data=run)


@router.post("/sync/dms")
async def trigger_dm_sync(body: InboxSyncRequest):
    from web_api.services.execution import reject_remote_browser

    reject_remote_browser()
    try:
        get_platform(body.platform)
        account = validate_account_name(body.account)
        if body.platform not in SUPPORTED_DM_PLATFORMS:
            raise ValueError(f"{body.platform} 暂不支持私信同步")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    run = inbox_store.create_sync_run(kind="dms", platform=body.platform, account=account)

    async def _job() -> None:
        await sync_dms(body.platform, account, headless=body.headless, run_id=run["id"])

    asyncio.create_task(_job())
    return ApiResponse(msg="sync started", data=run)
