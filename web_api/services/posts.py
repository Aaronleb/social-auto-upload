"""Post library business logic: draft CRUD + publish → campaigns."""
from __future__ import annotations

from typing import Any

from sau_commands.arguments import validate_account_name
from web_api.platforms import get_platform
from web_api.schemas import PublishJobRequest
from web_api.services import campaigns as campaign_service
from web_api.services import post_db


def _as_dict(item: Any) -> dict[str, Any]:
    if isinstance(item, dict):
        return item
    if hasattr(item, "model_dump"):
        return item.model_dump()
    return {
        "platform": getattr(item, "platform", ""),
        "accounts": list(getattr(item, "accounts", None) or []),
    }


def _normalize_targets(raw: list[Any] | None) -> list[dict[str, Any]]:
    targets: list[dict[str, Any]] = []
    seen_platform: set[str] = set()
    for item in raw or []:
        data = _as_dict(item)
        platform = str(data.get("platform") or "").strip()
        if not platform:
            continue
        get_platform(platform)
        accounts: list[str] = []
        seen_acc: set[str] = set()
        for acc in data.get("accounts") or []:
            name = validate_account_name(str(acc).strip())
            if name in seen_acc:
                continue
            seen_acc.add(name)
            accounts.append(name)
        # Allow empty accounts while drafting; publish will require them.
        key = platform
        if key in seen_platform:
            # Merge accounts into existing target of same platform
            for t in targets:
                if t["platform"] == platform:
                    for name in accounts:
                        if name not in t["accounts"]:
                            t["accounts"].append(name)
                    break
            continue
        seen_platform.add(key)
        targets.append({"platform": platform, "accounts": accounts})
    return targets


def _content_from_body(body: Any) -> dict[str, Any]:
    extras = {
        "tid": getattr(body, "tid", None),
        "draft": bool(getattr(body, "draft", False)),
        "short_title": getattr(body, "short_title", None),
        "category": getattr(body, "category", None),
        "collection": getattr(body, "collection", None),
        "declaration": getattr(body, "declaration", None),
        "content_type": getattr(body, "content_type", None),
        "bgm": getattr(body, "bgm", None),
        "product_link": getattr(body, "product_link", None),
        "product_title": getattr(body, "product_title", None),
    }
    return {
        "file_id": getattr(body, "file_id", None),
        "image_ids": list(getattr(body, "image_ids", None) or []),
        "thumbnail_id": getattr(body, "thumbnail_id", None),
        "thumbnail_landscape_id": getattr(body, "thumbnail_landscape_id", None),
        "thumbnail_portrait_id": getattr(body, "thumbnail_portrait_id", None),
        "schedule": getattr(body, "schedule", None),
        "headless": bool(getattr(body, "headless", True)),
        "debug": bool(getattr(body, "debug", False)),
        "extras": extras,
    }


def create(body: Any) -> dict[str, Any]:
    title = (body.title or "").strip()
    if not title:
        raise ValueError("标题不能为空")
    targets = _normalize_targets(body.targets)
    return post_db.create_post(
        action=body.action,
        title=title,
        description=body.desc or body.note or "",
        tags=list(body.tags or []),
        content=_content_from_body(body),
        targets=targets,
        status="draft",
    )


def update(post_id: str, body: Any) -> dict[str, Any]:
    existing = post_db.get_post(post_id)
    if not existing:
        raise LookupError("post not found")
    title = (body.title or "").strip()
    if not title:
        raise ValueError("标题不能为空")
    targets = _normalize_targets(body.targets)
    updated = post_db.update_post(
        post_id,
        {
            "action": body.action,
            "title": title,
            "description": body.desc or body.note or "",
            "tags": list(body.tags or []),
            "content": _content_from_body(body),
            "targets": targets,
            # Editing a published post returns it to draft for re-publish
            "status": "draft" if existing["status"] in ("published", "partial") else existing["status"],
        },
    )
    if not updated:
        raise LookupError("post not found")
    return updated


def list_posts(*, status: str | None = None, limit: int = 50, offset: int = 0) -> list[dict]:
    return post_db.list_posts(status=status, limit=limit, offset=offset)


def get(post_id: str) -> dict[str, Any] | None:
    return post_db.get_post(post_id)


def delete(post_id: str) -> None:
    if not post_db.delete_post(post_id):
        raise LookupError("post not found")


async def publish(post_id: str, *, check_cookie: bool = True) -> dict[str, Any]:
    post = post_db.get_post(post_id)
    if not post:
        raise LookupError("post not found")
    if not post["targets"]:
        raise ValueError("请至少配置一个目标平台")
    for target in post["targets"]:
        if not target.get("accounts"):
            raise ValueError(f"平台 {target['platform']} 未选择账号")

    content = post["content"] or {}
    extras = content.get("extras") or {}
    post_db.update_post(post_id, {"status": "publishing", "content": content, "targets": post["targets"]})

    campaigns: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    campaign_ids = list(post.get("campaign_ids") or [])

    for target in post["targets"]:
        platform = target["platform"]
        accounts = target["accounts"]
        try:
            req = PublishJobRequest(
                platform=platform,
                action=post["action"],
                accounts=accounts,
                account=accounts[0],
                title=post["title"],
                desc=post["description"],
                note=post["description"],
                tags=post["tags"],
                file_id=content.get("file_id"),
                image_ids=list(content.get("image_ids") or []),
                thumbnail_id=content.get("thumbnail_id"),
                thumbnail_landscape_id=content.get("thumbnail_landscape_id"),
                thumbnail_portrait_id=content.get("thumbnail_portrait_id"),
                schedule=content.get("schedule"),
                headless=bool(content.get("headless", True)),
                debug=bool(content.get("debug", False)),
                tid=extras.get("tid"),
                draft=bool(extras.get("draft", False)),
                short_title=extras.get("short_title"),
                category=extras.get("category"),
                collection=extras.get("collection"),
                declaration=extras.get("declaration"),
                content_type=extras.get("content_type"),
                bgm=extras.get("bgm"),
                product_link=extras.get("product_link"),
                product_title=extras.get("product_title"),
                check_cookie=check_cookie,
            )
            result = await campaign_service.create(req)
            campaigns.append(result)
            campaign_ids.append(result["id"])
        except ValueError as exc:
            errors.append({"platform": platform, "error": str(exc)})

    if not campaigns:
        post_db.update_post(
            post_id,
            {
                "status": "draft",
                "content": content,
                "targets": post["targets"],
                "campaign_ids": campaign_ids,
            },
        )
        detail = errors[0]["error"] if errors else "未能创建任何推广计划"
        raise ValueError(detail)

    status = "published" if not errors else "partial"
    updated = post_db.update_post(
        post_id,
        {
            "status": status,
            "content": content,
            "targets": post["targets"],
            "campaign_ids": campaign_ids,
        },
    )
    return {
        **(updated or post),
        "campaigns": campaigns,
        "errors": errors,
        "queued_count": sum(int(c.get("queued_count") or 0) for c in campaigns),
        "campaign_count": len(campaigns),
        "error_count": len(errors),
    }
