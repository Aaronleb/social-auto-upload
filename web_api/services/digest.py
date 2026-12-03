"""Build yesterday's local-time summary from jobs, campaigns, inbox, and accounts."""
from __future__ import annotations

import html
import json
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from conf import BASE_DIR
from web_api.platforms import PLATFORMS
from web_api.services import inbox_db
from web_api.services.job_db import _connect as connect_jobs

STATUS_LABELS = {
    "queued": "排队",
    "running": "执行中",
    "success": "成功",
    "failed": "失败",
    "cancelled": "已取消",
    "partial": "部分成功",
}
_FAILURE_LIMIT = 12
_ERROR_LIMIT = 180


def list_cookie_accounts() -> list[dict[str, str]]:
    """Count saved cookie files without importing browser uploaders."""
    cookies_dir = Path(BASE_DIR) / "cookies"
    if not cookies_dir.is_dir():
        return []
    accounts: list[dict[str, str]] = []
    for platform_id, info in PLATFORMS.items():
        prefix = f"{platform_id}_"
        for path in sorted(cookies_dir.glob(f"{prefix}*.json")):
            account_name = path.stem[len(prefix) :]
            if not account_name:
                continue
            accounts.append(
                {
                    "platform": platform_id,
                    "platform_name": info.name,
                    "account": account_name,
                }
            )
    return accounts


def platform_name(platform_id: str | None) -> str:
    if not platform_id:
        return "未知渠道"
    info = PLATFORMS.get(platform_id)
    return info.name if info else platform_id


def status_label(status: str | None) -> str:
    if not status:
        return "未知"
    return STATUS_LABELS.get(status, status)


def in_zone(now: datetime | None = None) -> datetime:
    """Keep an aware timestamp in its own zone. Only a missing clock uses the machine zone."""
    if now is None:
        return datetime.now().astimezone()
    if now.tzinfo is None or now.tzinfo.utcoffset(now) is None:
        return now.replace(tzinfo=datetime.now().astimezone().tzinfo)
    return now


def local_yesterday_window(now: datetime | None = None) -> tuple[datetime, datetime]:
    current = in_zone(now)
    today = current.replace(hour=0, minute=0, second=0, microsecond=0)
    return today - timedelta(days=1), today


def parse_timestamp(value: str | None, *, assume: datetime | None = None) -> datetime | None:
    if not value or not str(value).strip():
        return None
    text = str(value).strip()
    parsed: datetime | None = None
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                parsed = datetime.strptime(text, fmt)
                break
            except ValueError:
                continue
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        zone = (assume or datetime.now().astimezone()).tzinfo
        parsed = parsed.replace(tzinfo=zone)
    return parsed


def _in_window(value: str | None, start: datetime, end: datetime) -> bool:
    parsed = parse_timestamp(value, assume=start)
    if parsed is None:
        return False
    return start <= parsed.astimezone(start.tzinfo) < end


def _rows(sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
    conn = connect_jobs()
    try:
        return list(conn.execute(sql, params).fetchall())
    finally:
        conn.close()


def _between(column: str, start: datetime, end: datetime) -> tuple[str, tuple[str, str]]:
    if column not in {"updated_at", "created_at"}:
        raise ValueError("unsupported timestamp column")
    # Pad the SQL window, then apply the real zone window in Python.
    # Stored values mix ISO-8601 and "YYYY-MM-DD HH:MM:SS".
    lo = (start - timedelta(days=2)).strftime("%Y-%m-%d")
    hi = (end + timedelta(days=2)).strftime("%Y-%m-%d")
    return f"{column} >= ? AND {column} < ?", (lo, hi)


def _job_rows(start: datetime, end: datetime) -> list[sqlite3.Row]:
    clause, params = _between("updated_at", start, end)
    return _rows(f"SELECT * FROM jobs WHERE {clause}", params)


def _campaign_rows(start: datetime, end: datetime) -> list[sqlite3.Row]:
    clause, params = _between("created_at", start, end)
    return _rows(f"SELECT * FROM campaigns WHERE {clause}", params)


def _live_counts() -> tuple[int, int]:
    rows = _rows(
        "SELECT status, COUNT(*) AS n FROM jobs WHERE status IN ('queued', 'running') GROUP BY status"
    )
    counts = {row["status"]: int(row["n"]) for row in rows}
    return counts.get("queued", 0), counts.get("running", 0)


def _inbox_count(table: str, start: datetime, end: datetime) -> int:
    if table not in {"comments", "dm_messages"} or not inbox_db.DB_PATH.exists():
        return 0
    start_text = start.strftime("%Y-%m-%d %H:%M:%S")
    end_text = end.strftime("%Y-%m-%d %H:%M:%S")
    sql = {
        "comments": "SELECT COUNT(*) AS c FROM comments WHERE synced_at >= ? AND synced_at < ?",
        "dm_messages": "SELECT COUNT(*) AS c FROM dm_messages WHERE synced_at >= ? AND synced_at < ?",
    }[table]
    conn = inbox_db.connect()
    try:
        row = conn.execute(sql, (start_text, end_text)).fetchone()
        return int(row["c"] if row else 0)
    finally:
        conn.close()


def _inbox_unread() -> int:
    if not inbox_db.DB_PATH.exists():
        return 0
    conn = inbox_db.connect()
    try:
        row = conn.execute(
            "SELECT COALESCE(SUM(unread_count), 0) AS c FROM dm_conversations"
        ).fetchone()
        return int(row["c"] if row else 0)
    finally:
        conn.close()


def build_digest(now: datetime | None = None) -> dict[str, Any]:
    current = in_zone(now)
    start, end = local_yesterday_window(current)
    jobs = []
    by_status: dict[str, int] = defaultdict(int)
    by_platform: dict[str, dict[str, int]] = {}
    failures: list[dict[str, str]] = []
    queued_now, running_now = _live_counts()

    for row in _job_rows(start, end):
        status = row["status"] or ""
        if not _in_window(row["updated_at"], start, end):
            continue
        try:
            payload = json.loads(row["payload"] or "{}")
        except (TypeError, ValueError):
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        platform = str(payload.get("platform") or "")
        title = str(payload.get("title") or "未命名")
        account = str(payload.get("account") or "")
        item = {
            "status": status,
            "platform": platform,
            "platform_name": platform_name(platform),
            "account": account,
            "title": title,
            "error": str(row["error"] or ""),
            "updated_at": row["updated_at"] or "",
        }
        jobs.append(item)
        by_status[status] += 1
        bucket = by_platform.setdefault(platform, defaultdict(int))
        bucket["total"] += 1
        bucket[status] += 1
        if status == "failed":
            failures.append(item)

    failures.sort(key=lambda item: item["updated_at"], reverse=True)
    platform_rows = []
    for platform, counts in sorted(by_platform.items(), key=lambda pair: (-pair[1]["total"], pair[0])):
        platform_rows.append(
            {
                "platform": platform,
                "name": platform_name(platform),
                "total": counts["total"],
                "success": counts.get("success", 0),
                "failed": counts.get("failed", 0),
                "cancelled": counts.get("cancelled", 0),
                "other": counts["total"]
                - counts.get("success", 0)
                - counts.get("failed", 0)
                - counts.get("cancelled", 0),
            }
        )

    campaigns = []
    for row in _campaign_rows(start, end):
        if not _in_window(row["created_at"], start, end):
            continue
        try:
            accounts = json.loads(row["accounts"] or "[]")
        except (TypeError, ValueError):
            accounts = []
        if not isinstance(accounts, list):
            accounts = []
        campaigns.append(
            {
                "title": row["title"] or "未命名",
                "platform_name": platform_name(row["platform"]),
                "status": status_label(row["status"]),
                "accounts": len(accounts) if isinstance(accounts, list) else 0,
            }
        )

    account_counts: dict[str, int] = defaultdict(int)
    try:
        accounts = list_cookie_accounts()
    except OSError:
        accounts = []
    for account in accounts:
        account_counts[str(account.get("platform") or "")] += 1
    account_rows = [
        {"name": platform_name(platform), "count": count}
        for platform, count in sorted(account_counts.items(), key=lambda pair: (-pair[1], pair[0]))
    ]

    zone = current.tzname() or "local"
    return {
        "report_date": start.date().isoformat(),
        "generated_at": current.isoformat(timespec="seconds"),
        "timezone": zone,
        "window_start": start.strftime("%Y-%m-%d %H:%M"),
        "window_end": end.strftime("%Y-%m-%d %H:%M"),
        "jobs": {
            "total": len(jobs),
            "by_status": dict(by_status),
            "by_platform": platform_rows,
            "failures": [
                {
                    "platform_name": item["platform_name"],
                    "account": item["account"],
                    "title": item["title"],
                    "error": item["error"][:_ERROR_LIMIT],
                }
                for item in failures[:_FAILURE_LIMIT]
            ],
            "failure_count": len(failures),
        },
        "campaigns": {"created": len(campaigns), "items": campaigns[:20]},
        "inbox": {
            "comments_synced": _inbox_count("comments", start, end),
            "messages_synced": _inbox_count("dm_messages", start, end),
            "unread": _inbox_unread(),
        },
        "accounts": {"total": len(accounts), "by_platform": account_rows},
        "queued_now": queued_now,
        "running_now": running_now,
    }


def digest_subject(digest: dict[str, Any]) -> str:
    jobs = digest["jobs"]
    if not jobs["total"]:
        return f"SAU 日报 {digest['report_date']} · 昨日无发布"
    success = jobs["by_status"].get("success", 0)
    failed = jobs["by_status"].get("failed", 0)
    return f"SAU 日报 {digest['report_date']} · 成功 {success}，失败 {failed}"


def _count_line(digest: dict[str, Any]) -> str:
    jobs = digest["jobs"]
    if not jobs["total"]:
        return "昨日没有更新过的发布任务。"
    parts = [f"{status_label(status)} {count}" for status, count in sorted(jobs["by_status"].items())]
    return f"发布任务 {jobs['total']}（{' · '.join(parts)}）"


def render_text(digest: dict[str, Any]) -> str:
    lines = [
        f"SAU 每日汇总 · {digest['report_date']}",
        f"统计区间：{digest['window_start']} 至 {digest['window_end']}（{digest['timezone']}）",
        "",
        _count_line(digest),
    ]
    if digest["jobs"]["by_platform"]:
        lines.append("")
        lines.append("按渠道")
        for row in digest["jobs"]["by_platform"]:
            lines.append(
                f"  {row['name']}  成功 {row['success']} / 失败 {row['failed']} / 合计 {row['total']}"
            )
    failures = digest["jobs"]["failures"]
    if failures:
        lines.append("")
        lines.append("失败明细")
        for item in failures:
            account = f" {item['account']}" if item["account"] else ""
            lines.append(f"  · [{item['platform_name']}]{account} — {item['title']}")
            if item["error"]:
                lines.append(f"    {item['error']}")
        hidden = digest["jobs"]["failure_count"] - len(failures)
        if hidden > 0:
            lines.append(f"  另有 {hidden} 条失败未列出")

    lines.append("")
    lines.append(f"新建推广计划 {digest['campaigns']['created']}")
    for item in digest["campaigns"]["items"]:
        lines.append(f"  · {item['title']}（{item['platform_name']}，{item['accounts']} 个账号，{item['status']}）")

    inbox = digest["inbox"]
    lines.extend(
        [
            "",
            f"新同步评论 {inbox['comments_synced']}",
            f"新同步私信 {inbox['messages_synced']}",
            f"当前未读 {inbox['unread']}",
            "",
            f"账号文件 {digest['accounts']['total']}",
        ]
    )
    if digest["accounts"]["by_platform"]:
        lines.append(
            "  " + " · ".join(f"{row['name']} {row['count']}" for row in digest["accounts"]["by_platform"])
        )
    lines.extend(
        [
            "",
            f"当前排队 {digest['queued_now']}，执行中 {digest['running_now']}",
            "",
            "这封邮件由本机 social-auto-upload 后台发出。",
        ]
    )
    return "\n".join(lines)


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def render_html(digest: dict[str, Any]) -> str:
    platform_rows = "".join(
        "<tr>"
        f"<td>{_esc(row['name'])}</td>"
        f"<td>{row['success']}</td>"
        f"<td>{row['failed']}</td>"
        f"<td>{row['total']}</td>"
        "</tr>"
        for row in digest["jobs"]["by_platform"]
    ) or "<tr><td colspan='4'>昨日没有发布任务</td></tr>"
    failure_rows = "".join(
        "<li>"
        f"<strong>[{_esc(item['platform_name'])}]</strong> "
        f"{_esc(item['account'])} {_esc(item['title'])}"
        + (f"<br><span style='color:#9a3412'>{_esc(item['error'])}</span>" if item["error"] else "")
        + "</li>"
        for item in digest["jobs"]["failures"]
    )
    failure_block = (
        f"<h3 style='font-size:15px;margin:20px 0 8px'>失败明细</h3><ul style='padding-left:18px;margin:0'>{failure_rows}</ul>"
        if failure_rows
        else ""
    )
    campaign_rows = "".join(
        f"<li>{_esc(item['title'])}（{_esc(item['platform_name'])}，{item['accounts']} 个账号，{_esc(item['status'])}）</li>"
        for item in digest["campaigns"]["items"]
    )
    campaign_block = (
        f"<ul style='padding-left:18px;margin:8px 0 0'>{campaign_rows}</ul>" if campaign_rows else ""
    )
    account_bits = " · ".join(
        f"{_esc(row['name'])} {row['count']}" for row in digest["accounts"]["by_platform"]
    )
    inbox = digest["inbox"]
    return f"""<!doctype html>
<html><body style="margin:0;padding:24px;background:#f4f4f5;color:#18181b;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0"><tr><td align="center">
    <table role="presentation" width="600" cellspacing="0" cellpadding="0" style="max-width:600px;background:#fff;border-radius:12px;padding:24px">
      <tr><td>
        <p style="margin:0;color:#71717a;font-size:12px;letter-spacing:.04em">SOCIAL AUTO UPLOAD</p>
        <h1 style="margin:6px 0 4px;font-size:22px">每日汇总 · {_esc(digest['report_date'])}</h1>
        <p style="margin:0 0 16px;color:#52525b;font-size:13px">{_esc(digest['window_start'])} 至 {_esc(digest['window_end'])}（{_esc(digest['timezone'])}）</p>
        <p style="margin:0 0 16px;font-size:15px">{_esc(_count_line(digest))}</p>
        <table width="100%" cellspacing="0" cellpadding="8" style="border-collapse:collapse;font-size:14px">
          <tr style="background:#fafafa;text-align:left"><th>渠道</th><th>成功</th><th>失败</th><th>合计</th></tr>
          {platform_rows}
        </table>
        {failure_block}
        <h3 style="font-size:15px;margin:20px 0 8px">新建推广计划 {digest['campaigns']['created']}</h3>
        {campaign_block}
        <p style="margin:16px 0 0;font-size:14px">新同步评论 {inbox['comments_synced']} · 新同步私信 {inbox['messages_synced']} · 当前未读 {inbox['unread']}</p>
        <p style="margin:8px 0 0;font-size:14px">账号文件 {digest['accounts']['total']} {account_bits}</p>
        <p style="margin:8px 0 0;font-size:14px">当前排队 {digest['queued_now']} · 执行中 {digest['running_now']}</p>
        <p style="margin:20px 0 0;color:#a1a1aa;font-size:12px">这封邮件由本机 social-auto-upload 后台发出。</p>
      </td></tr>
    </table>
  </td></tr></table>
</body></html>"""


def test_message() -> tuple[str, str, str]:
    subject = "SAU 邮件测试"
    text = (
        "这是一封测试邮件。\n"
        "如果收到它，说明 SMTP 配置可用。开启每日汇总后，后台会在设定时间之后发送昨天的发布与互动汇总。\n"
    )
    html_body = """<!doctype html>
<html><body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;color:#18181b">
  <h1 style="font-size:20px">SAU 邮件测试</h1>
  <p>SMTP 配置可用。开启每日汇总后，后台会在设定时间之后发送昨天的发布与互动汇总。</p>
</body></html>"""
    return subject, text, html_body

