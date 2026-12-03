"""Media upload library endpoints."""
from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from web_api.schemas import ApiResponse
from web_api.services import media_store
from web_api.services.media_store import MAX_UPLOAD_BYTES

router = APIRouter(prefix="/media", tags=["media"])


@router.get("")
async def list_media(
    kind: str | None = Query(None, description="video | image | file"),
    q: str | None = Query(None, description="按文件名模糊搜索"),
    limit: int | None = Query(None, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    items = media_store.list_media()
    if kind:
        items = [item for item in items if item.get("kind") == kind]
    if q:
        keyword = q.strip().lower()
        items = [item for item in items if keyword in str(item.get("name", "")).lower()]
    total = len(items)
    items = items[offset:]
    if limit:
        items = items[:limit]
    return ApiResponse(data=items, msg=f"total={total}")


@router.post("")
async def upload_media(file: UploadFile = File(...)):
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="empty file")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"file too large (max {MAX_UPLOAD_BYTES} bytes)")
    try:
        item = media_store.save_upload(file.filename or "upload.bin", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(msg="uploaded", data=item)


@router.get("/{media_id}/file")
async def download_media(media_id: str):
    try:
        path = media_store.resolve_media_path(media_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="media not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    item = media_store.get_media(media_id)
    return FileResponse(path, filename=item["name"] if item else path.name)


@router.delete("/{media_id}")
async def delete_media(media_id: str):
    deleted = media_store.delete_media(media_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="media not found")
    return ApiResponse(msg="deleted", data={"id": media_id})
