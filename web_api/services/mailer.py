"""Send a plain-text + HTML message through the configured SMTP server."""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from typing import Any

from web_api.services.mail_config import parse_recipients, validate_ready

SMTP_TIMEOUT_SECONDS = 20


def send_email(*, cfg: dict[str, Any], subject: str, text: str, html: str) -> list[str]:
    recipients = validate_ready(cfg)
    if "\n" in subject or "\r" in subject:
        raise ValueError("邮件主题不能包含换行")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = str(cfg["from_addr"]).strip()
    message["To"] = ", ".join(recipients)
    message.set_content(text)
    message.add_alternative(html, subtype="html")

    host = str(cfg["smtp_host"]).strip()
    port = int(cfg["smtp_port"])
    security = cfg.get("security") or "ssl"
    username = str(cfg.get("username") or "").strip()
    password = str(cfg.get("password") or "")

    context = ssl.create_default_context()
    if security == "ssl":
        client: smtplib.SMTP = smtplib.SMTP_SSL(
            host, port, timeout=SMTP_TIMEOUT_SECONDS, context=context
        )
    else:
        client = smtplib.SMTP(host, port, timeout=SMTP_TIMEOUT_SECONDS)
    try:
        client.ehlo()
        if security == "starttls":
            client.starttls(context=context)
            client.ehlo()
        if username:
            client.login(username, password)
        client.send_message(message)
    finally:
        try:
            client.quit()
        except Exception:
            try:
                client.close()
            except Exception:
                pass
    # validate_ready already parsed; return the same list the message used.
    return parse_recipients(str(cfg.get("to_addrs") or ""))
