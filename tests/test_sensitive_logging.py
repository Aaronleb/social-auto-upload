from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import uploader.alipay_uploader.main as alipay_main
import uploader.douyin_uploader.main as douyin_main


class SensitiveLoggingTests(unittest.TestCase):
    def test_sms_verification_code_never_reaches_logger(self):
        video = douyin_main.DouYinVideo("标题", "demo.mp4", [], 0, "account.json")
        secret = "938471"
        sms_input = MagicMock()
        sms_input.click = AsyncMock()
        sms_input.fill = AsyncMock()
        missing = MagicMock()
        missing.first = missing
        missing.count = AsyncMock(return_value=0)
        page = MagicMock()
        page.locator.return_value = missing
        page.get_by_text.return_value = missing
        page.wait_for_timeout = AsyncMock()
        page.keyboard.press = AsyncMock()

        with tempfile.TemporaryDirectory() as folder:
            code_file = Path(folder) / "verify_code.txt"
            code_file.write_text(secret, encoding="utf-8")
            with patch.object(douyin_main, "douyin_logger") as logger:
                asyncio.run(video._submit_sms_verify_code(page, sms_input, secret, str(code_file)))

        logged = repr(logger.method_calls)
        self.assertNotIn(secret, logged)
        sms_input.fill.assert_awaited_once_with(secret)

    def test_alipay_log_url_discards_query_and_fragment(self):
        self.assertTrue(hasattr(alipay_main, "_safe_url_for_log"))
        sanitize = alipay_main._safe_url_for_log

        self.assertEqual(
            sanitize("https://c.alipay.com/publish?access_token=secret&code=123#fragment"),
            "https://c.alipay.com/publish",
        )


if __name__ == "__main__":
    unittest.main()
