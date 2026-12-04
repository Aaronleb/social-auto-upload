"""Account and login endpoints."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from sau_commands.arguments import validate_account_name
from web_api.platforms import PLATFORMS, get_platform
from web_api.schemas import AccountCheckRequest, ApiResponse
from web_api.services import accounts as account_service
from web_api.services.login import login_event_stream

router = APIRouter(prefix="/accounts", tags=["accounts"])


def _require_platform(platform: str) -> None:
    try:
        get_platform(platform)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _require_account(account: str) -> str:
    try:
        return validate_account_name(account)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/platforms")
async def list_platforms():
    data = [
        {
            "id": item.id,
            "name": item.name,
            "supports_video": item.supports_video,
            "supports_note": item.supports_note,
            "supports_schedule": item.supports_schedule,
            "web_login": item.web_login,
            "extra_fields": list(item.extra_fields),
        }
        for item in PLATFORMS.values()
    ]
    return ApiResponse(data=data)


@router.get("")
async def list_accounts(validate: bool = Query(False)):
    if validate:
        from web_api.services.execution import reject_remote_browser

        reject_remote_browser()
    data = await account_service.list_accounts(validate=validate)
    return ApiResponse(data=data)


@router.post("/check")
async def check_account(body: AccountCheckRequest):
    from web_api.services.execution import reject_remote_browser

    reject_remote_browser()
    _require_platform(body.platform)
    account = _require_account(body.account)
    data = await account_service.check_account(body.platform, account)
    return ApiResponse(data=data)


@router.delete("/{platform}/{account}")
async def delete_account(platform: str, account: str):
    _require_platform(platform)
    account = _require_account(account)
    deleted = account_service.delete_account(platform, account)
    if not deleted:
        raise HTTPException(status_code=404, detail="account not found")
    return ApiResponse(msg="deleted", data={"platform": platform, "account": account})


@router.get("/login/stream")
async def login_stream(
    request: Request,
    platform: str = Query(...),
    account: str = Query(...),
    headless: bool = Query(True),
):
    from web_api.services.execution import reject_remote_browser

    reject_remote_browser()
    _require_platform(platform)
    account = _require_account(account)

    async def event_generator():
        cancel_event = asyncio.Event()

        async def watch_disconnect() -> None:
            while not cancel_event.is_set():
                if await request.is_disconnected():
                    cancel_event.set()
                    return
                await asyncio.sleep(0.4)

        watcher = asyncio.create_task(watch_disconnect())
        try:
            async for chunk in login_event_stream(
                platform=platform,
                account=account,
                headless=headless,
                cancel_event=cancel_event,
            ):
                if cancel_event.is_set() or await request.is_disconnected():
                    cancel_event.set()
                    break
                yield chunk
        finally:
            cancel_event.set()
            watcher.cancel()
            try:
                await watcher
            except asyncio.CancelledError:
                pass

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
