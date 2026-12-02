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
from web_api.routers import accounts, inbox, jobs, media, settings
from web_api.schemas import ApiResponse
from web_api.services.inbox_db import DB_PATH as INBOX_DB_PATH
from web_api.services.inbox_db import init_db as init_inbox_db
from web_api.services.jobs import job_store
from web_api.services.job_db import DB_PATH

FRONTEND_DIST = Path(BASE_DIR) / "sau_frontend" / "dist"
APP_VERSION = "0.4.0"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_inbox_db()
    job_store.start()
    yield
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

app.include_router(accounts.router, prefix="/api")
app.include_router(media.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")
app.include_router(settings.router, prefix="/api")
app.include_router(inbox.router, prefix="/api")


@app.get("/api/health")
async def health():
    return ApiResponse(
        data={
            "status": "ok",
            "jobs_db": str(DB_PATH),
            "inbox_db": str(INBOX_DB_PATH),
            "version": APP_VERSION,
            "frontend_dist": FRONTEND_DIST.is_dir(),
            "auth_required": auth_required(),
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
