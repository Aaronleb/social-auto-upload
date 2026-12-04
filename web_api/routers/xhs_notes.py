"""Read public Xiaohongshu notes for profiles the operator chooses."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from sau_commands.arguments import validate_account_name
from web_api.schemas import ApiResponse, XhsNoteSyncRequest
from web_api.services import xhs_notes_db
from web_api.services.xhs_notes_extract import parse_xhs_profile
from web_api.services.xhs_notes_sync import sync_profile

router = APIRouter(prefix="/xhs/notes", tags=["xhs-notes"])


@router.get("/sources")
async def list_sources(account: str | None = None):
    if account:
        try:
            account = validate_account_name(account)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=xhs_notes_db.list_sources(account))


@router.get("")
async def list_notes(
    account: str | None = None,
    user_id: str | None = None,
    limit: int = Query(100, ge=1, le=200),
):
    if account:
        try:
            account = validate_account_name(account)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    if user_id:
        try:
            user_id, _ = parse_xhs_profile(user_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=xhs_notes_db.list_notes(viewer_account=account, user_id=user_id, limit=limit))


@router.post("/sync")
async def sync_notes(body: XhsNoteSyncRequest):
    from web_api.services.execution import reject_remote_browser

    reject_remote_browser()
    try:
        data = await sync_profile(account=body.account, profile=body.profile, headless=body.headless)
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=data, msg=data["message"])


@router.delete("/sources")
async def remove_source(account: str = Query(...), user_id: str = Query(...)):
    try:
        account = validate_account_name(account)
        user_id, _ = parse_xhs_profile(user_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    removed = xhs_notes_db.delete_source(account, user_id)
    if not removed:
        raise HTTPException(status_code=404, detail="没有这个已抓取的主页")
    return ApiResponse(msg="已移除")
