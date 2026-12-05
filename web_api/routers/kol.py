"""Influencer (KOL) account CRUD and capture sync bridge."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from sau_commands.arguments import validate_account_name
from web_api.schemas import ApiResponse, KolCreateRequest, KolSyncRequest, KolUpdateRequest
from web_api.services import kol, kol_db
from web_api.services.capture_filter import parse_posted_bound

router = APIRouter(prefix="/kol", tags=["kol"])


def _platform(platform: str | None) -> str | None:
    if not platform:
        return None
    try:
        return kol.assert_kol_platform(platform)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _account(account: str) -> str:
    try:
        return validate_account_name(account)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _bounds(posted_from: str | None, posted_to: str | None) -> tuple[str, str]:
    try:
        start = parse_posted_bound(posted_from, end=False)
        end = parse_posted_bound(posted_to, end=True)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if start and end and start > end:
        raise HTTPException(status_code=400, detail="创建时间的开始不能晚于结束")
    return start, end


@router.get("/platforms")
async def list_platforms():
    return ApiResponse(data=kol.kol_platforms())


@router.get("")
async def list_kols(
    platform: str | None = None,
    enabled: bool | None = Query(None),
):
    platform = _platform(platform)
    return ApiResponse(data=kol_db.list_kols(platform=platform, enabled=enabled))


@router.post("")
async def create_kol(body: KolCreateRequest):
    try:
        data = kol.create(
            platform=body.platform,
            profile=body.profile,
            display_name=body.display_name,
            avatar_url=body.avatar_url,
            tags=body.tags,
            notes=body.notes,
            enabled=body.enabled,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=data, msg="已添加红人")


@router.put("/{kol_id}")
async def update_kol(kol_id: int, body: KolUpdateRequest):
    try:
        data = kol.update(
            kol_id,
            profile=body.profile,
            display_name=body.display_name,
            avatar_url=body.avatar_url,
            tags=body.tags,
            notes=body.notes,
            enabled=body.enabled,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=data, msg="已更新")


@router.delete("/{kol_id}")
async def delete_kol(kol_id: int):
    try:
        kol.delete(kol_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(msg="已删除")


@router.post("/{kol_id}/sync")
async def sync_kol(kol_id: int, body: KolSyncRequest):
    account = _account(body.account)
    try:
        start, end = _bounds(body.posted_from, body.posted_to)
        data = await kol.sync_kol(
            kol_id,
            account=account,
            headless=body.headless,
            min_liked=body.min_liked,
            posted_from=start,
            posted_to=end,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=data, msg=data.get("message") or "抓取完成")
