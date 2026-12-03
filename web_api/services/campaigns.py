"""Campaign orchestration: 一次推广 = 一个计划 + N 个账号执行明细。"""
from __future__ import annotations

from typing import Any

from sau_commands.arguments import validate_account_name
from web_api.services import campaign_db, job_db
from web_api.services.jobs import job_store
from web_api.services.validate import validate_publish_payload

ACTIVE_STATUSES = ("queued", "running")


def derive_status(by_status: dict[str, int]) -> str:
    """由子任务状态推导计划状态。"""
    if not by_status:
        return "empty"
    total = sum(by_status.values())
    running = by_status.get("running", 0)
    queued = by_status.get("queued", 0)
    success = by_status.get("success", 0)
    failed = by_status.get("failed", 0)
    cancelled = by_status.get("cancelled", 0)

    if running:
        return "running"
    if queued:
        return "queued" if not success and not failed else "running"
    if success == total:
        return "success"
    if success and (failed or cancelled):
        return "partial"
    if failed:
        return "failed"
    if cancelled:
        return "cancelled"
    return "unknown"


def counts_of(by_status: dict[str, int]) -> dict[str, int]:
    return {
        "total": sum(by_status.values()),
        "queued": by_status.get("queued", 0),
        "running": by_status.get("running", 0),
        "success": by_status.get("success", 0),
        "failed": by_status.get("failed", 0),
        "cancelled": by_status.get("cancelled", 0),
    }


def enrich(campaign: dict[str, Any], by_status: dict[str, int] | None = None) -> dict[str, Any]:
    by_status = by_status if by_status is not None else {}
    status = derive_status(by_status)
    data = dict(campaign)
    data["counts"] = counts_of(by_status)
    data["status"] = status
    data["progress"] = (
        round((data["counts"]["success"] / data["counts"]["total"]) * 100)
        if data["counts"]["total"]
        else 0
    )
    return data


def _resolve_accounts(raw: list[str], fallback: str = "") -> list[str]:
    items = list(raw or [])
    if fallback:
        items.insert(0, fallback)
    seen: set[str] = set()
    accounts: list[str] = []
    for item in items:
        name = (item or "").strip()
        if not name or name in seen:
            continue
        seen.add(name)
        accounts.append(validate_account_name(name))
    if not accounts:
        raise ValueError("至少选择一个账号")
    return accounts


async def create(body: Any) -> dict[str, Any]:
    """创建推广计划并逐账号入队；返回计划 + 子任务 + 失败明细。"""
    try:
        accounts = _resolve_accounts(body.accounts, body.account)
    except ValueError as exc:
        raise ValueError(str(exc)) from exc

    base_payload = body.model_dump()
    base_payload.pop("accounts", None)
    base_payload.pop("account", None)

    campaign = campaign_db.create_campaign(
        platform=body.platform,
        action=body.action,
        title=body.title,
        description=body.desc or body.note or "",
        payload=base_payload,
        accounts=accounts,
    )

    queued: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for account in accounts:
        payload = dict(base_payload)
        payload["account"] = account
        try:
            await validate_publish_payload(payload, check_cookie=body.check_cookie)
            job = await job_store.enqueue(payload, campaign_id=campaign["id"])
            queued.append(job)
        except (ValueError, FileNotFoundError) as exc:
            errors.append({"account": account, "error": str(exc)})

    if not queued:
        # 一个账号都没入队时不留孤儿计划
        campaign_db.delete_campaign(campaign["id"])
        detail = errors[0]["error"] if errors else "未能入队任何任务"
        raise ValueError(detail)

    by_status = job_db.status_map_by_campaign([campaign["id"]]).get(campaign["id"], {})
    campaign["status"] = derive_status(by_status)
    campaign_db.update_status(campaign["id"], campaign["status"], bump=True)

    return {
        **enrich(campaign, by_status),
        "jobs": queued,
        "errors": errors,
        "queued_count": len(queued),
        "error_count": len(errors),
    }


def list_with_counts(
    platform: str | None = None,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict[str, Any]]:
    rows = campaign_db.list_campaigns(platform=platform, status=status, limit=limit, offset=offset)
    if not rows:
        return []
    status_map = job_db.status_map_by_campaign([row["id"] for row in rows])
    items = [enrich(row, status_map.get(row["id"], {})) for row in rows]
    # 状态在读取时由子任务推导，允许按推导后的状态二次过滤
    if status:
        items = [item for item in items if item["status"] == status]
    return items


def get_detail(campaign_id: str) -> dict[str, Any] | None:
    campaign = campaign_db.get_campaign(campaign_id)
    if not campaign:
        return None
    jobs = job_store.list_jobs(limit=200, campaign_id=campaign_id)
    by_status: dict[str, int] = {}
    for job in jobs:
        by_status[job["status"]] = by_status.get(job["status"], 0) + 1
    data = enrich(campaign, by_status)
    data["jobs"] = jobs
    return data


async def cancel(campaign_id: str) -> dict[str, Any]:
    detail = get_detail(campaign_id)
    if not detail:
        raise LookupError("campaign not found")
    cancelled = 0
    for job in detail["jobs"]:
        if job["status"] in ACTIVE_STATUSES:
            try:
                await job_store.cancel_job(job["id"])
                cancelled += 1
            except (LookupError, ValueError):
                continue
    campaign_db.update_status(campaign_id, "cancelled", bump=True)
    return {"cancelled": cancelled, **get_detail(campaign_id)}
