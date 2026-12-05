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


class ScheduleUpsertRequest(BaseModel):
    platform: str
    account: str
    interval_minutes: int = Field(60, ge=15, le=1440)
    pull_metrics: bool = True
    pull_comments: bool = False
    pull_messages: bool = False
    headless: bool = True
    enabled: bool = True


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
    content_type: str | None = None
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
    content_type: str | None = None
    bgm: str | None = None
    product_link: str | None = None
    product_title: str | None = None


class PostPublishRequest(BaseModel):
    check_cookie: bool = True


class MailSettingsUpdate(BaseModel):
    enabled: bool = False
    hour: int = Field(8, ge=0, le=23)
    minute: int = Field(0, ge=0, le=59)
    smtp_host: str = ""
    smtp_port: int = Field(465, ge=1, le=65535)
    security: Literal["ssl", "starttls", "none"] = "ssl"
    username: str = ""
    password: str = ""
    from_addr: str = ""
    to_addrs: str = ""


class XhsNoteSyncRequest(BaseModel):
    account: str
    profile: str
    headless: bool = True


class CaptureSyncRequest(BaseModel):
    platform: str
    account: str
    profile: str = ""
    headless: bool = True
    min_liked: int | None = Field(None, ge=0, le=100_000_000)
    posted_from: str = ""
    posted_to: str = ""


class KolCreateRequest(BaseModel):
    platform: str
    profile: str
    display_name: str
    avatar_url: str = ""
    tags: list[str] = Field(default_factory=list)
    notes: str = ""
    enabled: bool = True


class KolUpdateRequest(BaseModel):
    profile: str | None = None
    display_name: str | None = None
    avatar_url: str | None = None
    tags: list[str] | None = None
    notes: str | None = None
    enabled: bool | None = None


class KolSyncRequest(BaseModel):
    account: str
    headless: bool = True
    min_liked: int | None = Field(None, ge=0, le=100_000_000)
    posted_from: str = ""
    posted_to: str = ""

