"""Daily digest content, SMTP settings, and send schedule."""
from __future__ import annotations

import os
import smtplib
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from web_api.services import inbox_db, job_db, mail_config
from web_api.services.campaign_db import init_db as init_campaign_db
from web_api.services.digest import build_digest, digest_subject, render_html, render_text
from web_api.services.digest_scheduler import digest_is_due
from web_api.services.log_db import describe
from web_api.services.mail_config import load_stored, save_settings, to_public
from web_api.services.mail_delivery import send_digest, send_test

TZ = ZoneInfo("Asia/Shanghai")
NOW = datetime(2026, 12, 3, 9, 0, tzinfo=TZ)


def _utc(local: datetime) -> str:
    return local.astimezone(timezone.utc).isoformat()


class _FakeSMTP:
    sent: list[EmailMessage] = []

    def __init__(self, host, port, timeout=None, context=None):
        self.host = host
        self.port = port
        self.context = context

    def ehlo(self):
        return None

    def starttls(self):
        return None

    def login(self, user, password):
        return None

    def send_message(self, message):
        self.sent.append(message)

    def quit(self):
        return None

    def close(self):
        return None


class MailConfigTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._db_patch = patch.object(mail_config, "DB_PATH", Path(self._tmpdir.name) / "web_mail.db")
        self._db_patch.start()
        self._env_patch = patch.dict(os.environ, {}, clear=False)
        self._env_patch.start()
        for key in (
            "SAU_DIGEST_ENABLED",
            "SAU_DIGEST_HOUR",
            "SAU_DIGEST_MINUTE",
            "SAU_SMTP_HOST",
            "SAU_SMTP_PORT",
            "SAU_SMTP_SECURITY",
            "SAU_SMTP_USER",
            "SAU_SMTP_PASSWORD",
            "SAU_SMTP_FROM",
            "SAU_SMTP_TO",
        ):
            os.environ.pop(key, None)

    def tearDown(self):
        self._env_patch.stop()
        self._db_patch.stop()
        self._tmpdir.cleanup()

    def _ready(self, **overrides):
        payload = {
            "enabled": False,
            "hour": 8,
            "minute": 30,
            "smtp_host": "smtp.example.com",
            "smtp_port": 465,
            "security": "ssl",
            "username": "me@example.com",
            "password": "secret-pass",
            "from_addr": "me@example.com",
            "to_addrs": "me@example.com, other@example.com",
        }
        payload.update(overrides)
        return save_settings(payload)

    def test_password_is_write_only_and_blank_keeps_saved_value(self):
        public = self._ready()
        self.assertNotIn("password", public)
        self.assertTrue(public["password_set"])
        self.assertEqual(public["to_addrs"], "me@example.com, other@example.com")

        again = save_settings({**self._ready(), "password": ""})
        self.assertTrue(again["password_set"])
        self.assertEqual(load_stored()["password"], "secret-pass")

    def test_env_override_is_not_written_back(self):
        self._ready()
        with patch.dict(os.environ, {"SAU_SMTP_HOST": "smtp.env.test"}):
            public = to_public()
            self.assertEqual(public["smtp_host"], "smtp.env.test")
            self.assertIn("smtp_host", public["locked"])
            save_settings(
                {
                    "enabled": False,
                    "hour": 9,
                    "minute": 0,
                    "smtp_host": "changed.example.com",
                    "smtp_port": 465,
                    "security": "ssl",
                    "username": "me@example.com",
                    "password": "",
                    "from_addr": "me@example.com",
                    "to_addrs": "me@example.com",
                }
            )
        self.assertEqual(load_stored()["smtp_host"], "smtp.example.com")
        self.assertEqual(load_stored()["hour"], 9)

    def test_enabling_without_smtp_host_is_rejected(self):
        with self.assertRaises(ValueError):
            save_settings({"enabled": True, "hour": 8, "minute": 0, "smtp_port": 465, "security": "ssl"})
        self.assertFalse(load_stored()["enabled"])

    def test_header_newline_is_rejected(self):
        with self.assertRaises(ValueError):
            self._ready(smtp_host="smtp.example.com\r\nBcc: x@example.com")

    def test_mail_db_is_owner_readable_only(self):
        self._ready()
        self.assertEqual(os.stat(mail_config.DB_PATH).st_mode & 0o777, 0o600)


class DigestContentTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        root = Path(self._tmpdir.name)
        self._job_patch = patch.object(job_db, "DB_PATH", root / "web_jobs.db")
        self._inbox_patch = patch.object(inbox_db, "DB_PATH", root / "web_inbox.db")
        self._accounts_patch = patch(
            "web_api.services.digest.list_cookie_accounts",
            return_value=[
                {"platform": "douyin"},
                {"platform": "douyin"},
                {"platform": "xiaohongshu"},
            ],
        )
        self._job_patch.start()
        self._inbox_patch.start()
        self._accounts_patch.start()
        job_db.init_db()
        init_campaign_db()
        inbox_db.init_db()
        self._seed()

    def tearDown(self):
        self._accounts_patch.stop()
        self._inbox_patch.stop()
        self._job_patch.stop()
        self._tmpdir.cleanup()

    def _seed(self):
        yesterday = datetime(2026, 12, 2, 15, 0, tzinfo=TZ)
        older = datetime(2026, 12, 1, 12, 0, tzinfo=TZ)
        today = datetime(2026, 12, 3, 8, 0, tzinfo=TZ)
        job_db.insert_job(
            {
                "id": "failed",
                "status": "failed",
                "created_at": _utc(yesterday),
                "updated_at": _utc(yesterday),
                "payload": {"platform": "douyin", "account": "acct", "title": "标题 <script>"},
                "result": None,
                "error": "上传超时",
            }
        )
        job_db.insert_job(
            {
                "id": "ok",
                "status": "success",
                "created_at": _utc(yesterday),
                "updated_at": _utc(yesterday + timedelta(minutes=5)),
                "payload": {"platform": "xiaohongshu", "account": "red", "title": "笔记"},
                "result": None,
                "error": None,
            }
        )
        job_db.insert_job(
            {
                "id": "old",
                "status": "success",
                "created_at": _utc(older),
                "updated_at": _utc(older),
                "payload": {"platform": "douyin", "title": "更早"},
                "result": None,
                "error": None,
            }
        )
        job_db.insert_job(
            {
                "id": "queued-today",
                "status": "queued",
                "created_at": _utc(today),
                "updated_at": _utc(today),
                "payload": {"platform": "douyin", "title": "今天"},
                "result": None,
                "error": None,
            }
        )
        from web_api.services import campaign_db

        campaign_db.create_campaign(
            platform="douyin",
            action="upload-video",
            title="昨日计划",
            description="",
            payload={},
            accounts=["acct", "acct2"],
        )
        # create_campaign stamps the real clock; move it into yesterday for the digest window.
        conn = job_db._connect()
        try:
            conn.execute(
                "UPDATE campaigns SET created_at = ?, updated_at = ?",
                (_utc(yesterday), _utc(yesterday)),
            )
            conn.commit()
        finally:
            conn.close()

        conn = inbox_db.connect()
        try:
            conn.execute(
                """
                INSERT INTO comments (platform, account, comment_id, content, synced_at)
                VALUES ('douyin', 'acct', 'c1', '早上好', '2026-12-02 10:00:00')
                """
            )
            conn.execute(
                """
                INSERT INTO comments (platform, account, comment_id, content, synced_at)
                VALUES ('douyin', 'acct', 'c2', '今天', '2026-12-03 01:00:00')
                """
            )
            conn.execute(
                """
                INSERT INTO dm_conversations
                    (platform, account, conv_id, unread_count, synced_at)
                VALUES ('douyin', 'acct', 'cv1', 4, '2026-12-02 11:00:00')
                """
            )
            conn.commit()
        finally:
            conn.close()

    def test_digest_covers_local_yesterday_only(self):
        digest = build_digest(NOW)
        self.assertEqual(digest["report_date"], "2026-12-02")
        self.assertEqual(digest["jobs"]["total"], 2)
        self.assertEqual(digest["jobs"]["by_status"]["failed"], 1)
        self.assertEqual(digest["jobs"]["by_status"]["success"], 1)
        self.assertEqual(digest["jobs"]["failures"][0]["title"], "标题 <script>")
        self.assertEqual(digest["campaigns"]["created"], 1)
        self.assertEqual(digest["inbox"]["comments_synced"], 1)
        self.assertEqual(digest["inbox"]["unread"], 4)
        self.assertEqual(digest["accounts"]["total"], 3)
        self.assertEqual(digest["queued_now"], 1)
        self.assertIn("成功 1，失败 1", digest_subject(digest))

        text = render_text(digest)
        self.assertIn("抖音", text)
        self.assertIn("上传超时", text)
        self.assertNotIn("更早", text)
        self.assertNotIn("今天", text)

        html = render_html(digest)
        self.assertIn("标题 &lt;script&gt;", html)
        self.assertNotIn("标题 <script>", html)


class ScheduleTests(unittest.TestCase):
    def _cfg(self, **overrides):
        cfg = {
            "enabled": True,
            "hour": 8,
            "minute": 0,
            "last_sent_on": "",
            "last_error": "",
            "digest_attempt_at": "",
        }
        cfg.update(overrides)
        return cfg

    def test_due_after_local_clock_time_once_per_day(self):
        self.assertFalse(digest_is_due(datetime(2026, 12, 3, 7, 59, tzinfo=TZ), self._cfg()))
        self.assertTrue(digest_is_due(NOW, self._cfg()))
        self.assertFalse(digest_is_due(NOW, self._cfg(last_sent_on="2026-12-03")))

    def test_recent_failure_waits_before_retry(self):
        recent = (NOW - timedelta(minutes=5)).isoformat()
        old = (NOW - timedelta(minutes=20)).isoformat()
        self.assertFalse(digest_is_due(NOW, self._cfg(last_error="smtp down", digest_attempt_at=recent)))
        self.assertTrue(digest_is_due(NOW, self._cfg(last_error="smtp down", digest_attempt_at=old)))


class MailDeliveryTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        root = Path(self._tmpdir.name)
        self._patches = [
            patch.object(mail_config, "DB_PATH", root / "web_mail.db"),
            patch.object(job_db, "DB_PATH", root / "web_jobs.db"),
            patch.object(inbox_db, "DB_PATH", root / "web_inbox.db"),
            patch("web_api.services.digest.list_cookie_accounts", return_value=[]),
        ]
        for item in self._patches:
            item.start()
        self._saved_env = {
            key: os.environ.pop(key)
            for key in list(os.environ)
            if key.startswith("SAU_SMTP_") or key.startswith("SAU_DIGEST_")
        }
        job_db.init_db()
        from web_api.services.campaign_db import init_db as init_campaign_db

        init_campaign_db()
        _FakeSMTP.sent = []
        save_settings(
            {
                "enabled": True,
                "hour": 8,
                "minute": 0,
                "smtp_host": "smtp.example.com",
                "smtp_port": 465,
                "security": "ssl",
                "username": "me@example.com",
                "password": "secret-pass",
                "from_addr": "me@example.com",
                "to_addrs": "me@example.com",
            }
        )

    def tearDown(self):
        os.environ.update(self._saved_env)
        for item in reversed(self._patches):
            item.stop()
        self._tmpdir.cleanup()

    def test_successful_digest_marks_today_sent(self):
        with patch("web_api.services.mailer.smtplib.SMTP_SSL", _FakeSMTP):
            result = send_digest(NOW)
        self.assertEqual(result["report_date"], "2026-12-02")
        self.assertEqual(result["to"], ["me@example.com"])
        stored = load_stored()
        self.assertEqual(stored["last_sent_on"], "2026-12-03")
        self.assertEqual(stored["last_error"], "")
        self.assertEqual(len(_FakeSMTP.sent), 1)
        self.assertIn("昨日无发布", _FakeSMTP.sent[0]["Subject"])

    def test_smtp_failure_keeps_the_day_unsent_and_hides_password(self):
        def boom(*_args, **_kwargs):
            raise smtplib.SMTPException("auth failed secret-pass")

        with patch("web_api.services.mailer.smtplib.SMTP_SSL", side_effect=boom):
            with self.assertRaises(smtplib.SMTPException):
                send_digest(NOW)
        stored = load_stored()
        self.assertEqual(stored["last_sent_on"], "")
        self.assertIn("******", stored["last_error"])
        self.assertNotIn("secret-pass", stored["last_error"])

    def test_scheduled_resend_is_skipped_after_today_was_sent(self):
        with patch("web_api.services.mailer.smtplib.SMTP_SSL", _FakeSMTP):
            send_digest(NOW)
            _FakeSMTP.sent.clear()
            result = send_digest(NOW, scheduled=True)
        self.assertTrue(result["skipped"])
        self.assertEqual(_FakeSMTP.sent, [])

    def test_database_error_does_not_count_as_sent(self):
        with patch(
            "web_api.services.digest.connect_jobs",
            side_effect=sqlite3.OperationalError("database is locked"),
        ):
            with self.assertRaises(sqlite3.OperationalError):
                send_digest(NOW)
        stored = load_stored()
        self.assertEqual(stored["last_sent_on"], "")
        self.assertIn("database is locked", stored["last_error"])

    def test_test_mail_does_not_count_as_daily_digest(self):
        with patch("web_api.services.mailer.smtplib.SMTP_SSL", _FakeSMTP):
            send_test()
        stored = load_stored()
        self.assertEqual(stored["last_sent_on"], "")
        self.assertEqual(_FakeSMTP.sent[0]["Subject"], "SAU 邮件测试")


class MailLogTests(unittest.TestCase):
    def test_describe_mail_actions(self):
        self.assertEqual(describe("POST", "/api/mail/test"), ("发送测试邮件", ""))
        self.assertEqual(describe("POST", "/api/mail/digest"), ("发送每日汇总", ""))
        self.assertEqual(describe("PUT", "/api/mail"), ("修改邮件", ""))


if __name__ == "__main__":
    unittest.main()
