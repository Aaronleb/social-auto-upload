"""Send the daily digest or a configuration test through SMTP."""
from __future__ import annotations

import threading
from datetime import datetime
from typing import Any

from web_api.services.digest import (
    build_digest,
    digest_subject,
    in_zone,
    render_html,
    render_text,
    test_message,
)
from web_api.services.mail_config import (
    clear_digest_error,
    load_effective,
    record_digest_result,
)
from web_api.services.mailer import send_email

_SEND_LOCK = threading.Lock()


def public_send_error(exc: Exception) -> str:
    text = str(exc).strip() or exc.__class__.__name__
    password = str(load_effective().get("password") or "")
    if password:
        text = text.replace(password, "******")
    return text[:300]


def send_digest(now: datetime | None = None, *, scheduled: bool = False) -> dict[str, Any]:
    current = in_zone(now)
    attempt_at = current.isoformat(timespec="seconds")
    with _SEND_LOCK:
        cfg = load_effective()
        if scheduled and (cfg.get("last_sent_on") or "") == current.date().isoformat():
            return {"skipped": True, "subject": "", "report_date": "", "to": []}
        try:
            digest = build_digest(current)
            subject = digest_subject(digest)
            recipients = send_email(
                cfg=cfg,
                subject=subject,
                text=render_text(digest),
                html=render_html(digest),
            )
        except Exception as exc:
            record_digest_result(error=public_send_error(exc), attempt_at=attempt_at)
            raise
        record_digest_result(
            sent_on=current.date().isoformat(),
            sent_at=attempt_at,
            attempt_at=attempt_at,
        )
        return {
            "subject": subject,
            "report_date": digest["report_date"],
            "to": recipients,
        }


def send_test() -> dict[str, Any]:
    with _SEND_LOCK:
        cfg = load_effective()
        subject, text, html = test_message()
        try:
            recipients = send_email(cfg=cfg, subject=subject, text=text, html=html)
        except Exception as exc:
            record_digest_result(error=public_send_error(exc), attempt_at="", touch_attempt=False)
            raise
        clear_digest_error()
        return {"subject": subject, "to": recipients}
