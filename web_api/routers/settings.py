"""Local settings / health extras for the web admin."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter

from conf import BASE_DIR
from web_api.auth import ENV_TOKEN, auth_required
from web_api.platforms import PLATFORMS
from web_api.schemas import ApiResponse
from web_api.services.job_db import DB_PATH
from web_api.services.media_store import MEDIA_ROOT, MAX_UPLOAD_BYTES

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
async def get_settings():
    return ApiResponse(
        data={
            "bind_hint": "python -m web_api --host 127.0.0.1 --port 5409",
            "docs_url": "http://127.0.0.1:5409/docs",
            "cookies_dir": str(Path(BASE_DIR) / "cookies"),
            "media_dir": str(MEDIA_ROOT),
            "jobs_db": str(DB_PATH),
            "max_upload_bytes": MAX_UPLOAD_BYTES,
            "default_headless": True,
            "auth_required": auth_required(),
            "auth_env": ENV_TOKEN,
            "platforms": [
                {
                    "id": p.id,
                    "name": p.name,
                    "web_login": p.web_login,
                    "supports_note": p.supports_note,
                    "supports_schedule": p.supports_schedule,
                    "extra_fields": list(p.extra_fields),
                }
                for p in PLATFORMS.values()
            ],
        }
    )
