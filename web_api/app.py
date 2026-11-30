"""FastAPI application for the SAU web admin."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from web_api.routers import accounts, jobs, media, settings
from web_api.schemas import ApiResponse
from web_api.services.jobs import job_store
from web_api.services.job_db import DB_PATH


@asynccontextmanager
async def lifespan(_: FastAPI):
    job_store.start()
    yield
    await job_store.stop()


app = FastAPI(
    title="social-auto-upload web admin",
    version="0.2.0",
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

app.include_router(accounts.router, prefix="/api")
app.include_router(media.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")
app.include_router(settings.router, prefix="/api")


@app.get("/")
async def root():
    return {
        "name": "social-auto-upload web admin",
        "docs": "/docs",
        "health": "/api/health",
        "frontend": "http://127.0.0.1:5173",
        "hint": "This is the API server. Open /docs for Swagger, or start sau_frontend for the UI.",
    }


@app.get("/api/health")
async def health():
    return ApiResponse(
        data={
            "status": "ok",
            "jobs_db": str(DB_PATH),
            "version": "0.2.0",
        }
    )
