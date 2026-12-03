"""Independent post library endpoints (待发表帖子库)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from web_api.schemas import ApiResponse, PostDraftRequest, PostPublishRequest
from web_api.services import posts as post_service

router = APIRouter(prefix="/posts", tags=["posts"])


@router.get("")
async def list_posts(
    status: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    return ApiResponse(data=post_service.list_posts(status=status, limit=limit, offset=offset))


@router.post("")
async def create_post(body: PostDraftRequest):
    try:
        data = post_service.create(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(msg="created", data=data)


@router.get("/{post_id}")
async def get_post(post_id: str):
    data = post_service.get(post_id)
    if not data:
        raise HTTPException(status_code=404, detail="post not found")
    return ApiResponse(data=data)


@router.put("/{post_id}")
async def update_post(post_id: str, body: PostDraftRequest):
    try:
        data = post_service.update(post_id, body)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(msg="updated", data=data)


@router.delete("/{post_id}")
async def delete_post(post_id: str):
    try:
        post_service.delete(post_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(msg="deleted")


@router.post("/{post_id}/publish")
async def publish_post(post_id: str, body: PostPublishRequest | None = None):
    check_cookie = True if body is None else body.check_cookie
    try:
        data = await post_service.publish(post_id, check_cookie=check_cookie)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(msg="queued", data=data)
