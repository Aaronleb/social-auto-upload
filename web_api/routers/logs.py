"""Operation log endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Query

from web_api.schemas import ApiResponse
from web_api.services import log_db

router = APIRouter(prefix="/logs", tags=["logs"])


@router.get("")
async def list_logs(
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    action: str | None = Query(None),
    ok: bool | None = Query(None),
):
    items = log_db.list_logs(limit=limit, offset=offset, action=action, ok=ok)
    return ApiResponse(data={"items": items, "total": log_db.count_logs()})
