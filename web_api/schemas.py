"""Pydantic request/response models for the web API."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ApiResponse(BaseModel):
    code: int = 200
    msg: str = "ok"
    data: Any = None


class AccountCheckRequest(BaseModel):
    platform: str
    account: str


class InboxSyncRequest(BaseModel):
    platform: str
    account: str
    headless: bool = True


class PublishJobRequest(BaseModel):
    platform: str
    action: Literal["upload-video", "upload-note"] = "upload-video"
    account: str = ""
    # When set, enqueue one job per account (same content fan-out).
    accounts: list[str] = Field(default_factory=list)
    title: str
    desc: str = ""
    note: str = ""
    tags: list[str] = Field(default_factory=list)
    file_id: str | None = None
    image_ids: list[str] = Field(default_factory=list)
    thumbnail_id: str | None = None
    thumbnail_landscape_id: str | None = None
    thumbnail_portrait_id: str | None = None
    schedule: str | None = None
    headless: bool = True
    debug: bool = False
    # platform extras
    tid: int | None = None
    draft: bool = False
    short_title: str | None = None
    category: str | None = None
    collection: str | None = None
    declaration: str | None = None
    bgm: str | None = None
    product_link: str | None = None
    product_title: str | None = None
    check_cookie: bool = True


class PostTarget(BaseModel):
    platform: str
    accounts: list[str] = Field(default_factory=list)


class PostDraftRequest(BaseModel):
    """Local draft post — content + multi-platform targets, not yet pushed."""

    action: Literal["upload-video", "upload-note"] = "upload-video"
    title: str
    desc: str = ""
    note: str = ""
    tags: list[str] = Field(default_factory=list)
    targets: list[PostTarget] = Field(default_factory=list)
    file_id: str | None = None
    image_ids: list[str] = Field(default_factory=list)
    thumbnail_id: str | None = None
    thumbnail_landscape_id: str | None = None
    thumbnail_portrait_id: str | None = None
    schedule: str | None = None
    headless: bool = True
    debug: bool = False
    tid: int | None = None
    draft: bool = False
    short_title: str | None = None
    category: str | None = None
    collection: str | None = None
    declaration: str | None = None
    bgm: str | None = None
    product_link: str | None = None
    product_title: str | None = None


class PostPublishRequest(BaseModel):
    check_cookie: bool = True
