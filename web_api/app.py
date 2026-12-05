"""FastAPI application for the SAU web admin."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from conf import BASE_DIR
from web_api.auth import auth_required, enforce_token_auth
from web_api.routers import (
    accounts,
    campaigns,
    capture,
    inbox,
    kol,
    schedules,
    jobs,
    logs,
    mail,
    media,
    posts,
    settings,
    worker,
    xhs_notes,
)
from web_api.schemas import ApiResponse
from web_api.services.inbox_db import DB_PATH as INBOX_DB_PATH
from web_api.services.campaign_db import init_db as init_campaign_db
from web_api.services.inbox_db import init_db as init_inbox_db
from web_api.services.log_db import init_db as init_log_db
from web_api.services.digest_scheduler import digest_scheduler
from web_api.services.schedule_db import init_db as init_schedule_db
from web_api.services.schedule_scheduler import pull_scheduler
from web_api.services.post_db import DB_PATH as POSTS_DB_PATH
from web_api.services.post_db import init_db as init_post_db
from web_api.services.capture_db import init_db as init_capture_db
from web_api.services.kol_db import init_db as init_kol_db
from web_api.services.xhs_notes_db import init_db as init_xhs_notes_db
from web_api.services.execution import execution_mode, is_remote
from web_api.services.jobs import job_store
from web_api.services.job_db import DB_PATH
from web_api.services import worker_registry

FRONTEND_DIST = Path(BASE_DIR) / "sau_frontend" / "dist"
APP_VERSION = "0.5.0"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_inbox_db()
    init_campaign_db()
    init_post_db()
    init_xhs_notes_db()
    init_capture_db()
    init_kol_db()
    init_schedule_db()
    init_log_db()
    job_store.start()
    digest_scheduler.start()
    # Remote control plane never opens Chromium for scheduled pulls.
    if not is_remote():
        pull_scheduler.start()
    yield
    if not is_remote():
        await pull_scheduler.stop()
    await digest_scheduler.stop()
    await job_store.stop()


app = FastAPI(
    title="social-auto-upload web admin",
    version=APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.middleware("http")(enforce_token_auth)


@app.middleware("http")
async def record_operation(request, call_next):
    """记录写操作的审计日志（只记 POST/PUT/PATCH/DELETE）。"""
    import time as _time

    from web_api.services import log_db

    start = _time.perf_counter()
    response = await call_next(request)
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.url.path.startswith("/api/"):
        try:
            action, target = log_db.describe(request.method, request.url.path)
            log_db.insert_log(
                method=request.method,
                path=request.url.path,
                action=action,
                target=target,
                status_code=response.status_code,
                duration_ms=int((_time.perf_counter() - start) * 1000),
            )
        except Exception:  # 日志失败不能影响主流程
            pass
    return response

app.include_router(accounts.router, prefix="/api")
app.include_router(media.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")
app.include_router(campaigns.router, prefix="/api")
app.include_router(logs.router, prefix="/api")
app.include_router(settings.router, prefix="/api")
app.include_router(mail.router, prefix="/api")
app.include_router(posts.router, prefix="/api")
app.include_router(inbox.router, prefix="/api")
app.include_router(xhs_notes.router, prefix="/api")
app.include_router(capture.router, prefix="/api")
app.include_router(kol.router, prefix="/api")
app.include_router(schedules.router, prefix="/api")
app.include_router(worker.router, prefix="/api")


@app.get("/api/health")
async def health():
    return ApiResponse(
        data={
            "status": "ok",
            "jobs_db": str(DB_PATH),
            "inbox_db": str(INBOX_DB_PATH),
            "posts_db": str(POSTS_DB_PATH),
            "version": APP_VERSION,
            "frontend_dist": FRONTEND_DIST.is_dir(),
            "auth_required": auth_required(),
            "execution_mode": execution_mode(),
            "workers_online": worker_registry.online_count(),
        }
    )


if FRONTEND_DIST.is_dir():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/")
    async def spa_index():
        # Frontend uses hash history; only index + /assets are required.
        return FileResponse(FRONTEND_DIST / "index.html")

    favicon = FRONTEND_DIST / "vite.svg"
    if favicon.is_file():

        @app.get("/vite.svg")
        async def spa_favicon():
            return FileResponse(favicon)
else:

    @app.get("/")
    async def root():
        return {
            "name": "social-auto-upload web admin",
            "docs": "/docs",
            "health": "/api/health",
            "frontend": "http://127.0.0.1:5173",
            "hint": "API only. Build sau_frontend/dist or run Vite for the UI.",
        }
