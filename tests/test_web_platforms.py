"""Smoke checks for expanded Web platform registry."""
from __future__ import annotations

import unittest

from web_api.platforms import PLATFORMS, SUPPORTED_PLATFORM_IDS, get_platform
from web_api.services.accounts import CHECKER_TARGETS
from web_api.services.login import LOGIN_TARGETS


class WebPlatformsTests(unittest.TestCase):
    def test_expanded_platforms_registered(self):
        for pid in ("weibo", "baijiahao", "alipay", "hupu"):
            self.assertIn(pid, PLATFORMS)
            info = get_platform(pid)
            self.assertTrue(info.supports_video)
            self.assertFalse(info.supports_note)
            self.assertFalse(info.supports_schedule)

    def test_login_and_check_hooks_cover_qr_platforms(self):
        for pid in ("weibo", "baijiahao", "alipay", "hupu", "douyin", "xiaohongshu"):
            self.assertIn(pid, LOGIN_TARGETS)
            self.assertIn(pid, CHECKER_TARGETS)

    def test_bilibili_still_cli_login(self):
        self.assertFalse(get_platform("bilibili").web_login)
        self.assertNotIn("bilibili", LOGIN_TARGETS)
        self.assertIn("bilibili", CHECKER_TARGETS)

    def test_supported_ids_match_registry(self):
        self.assertEqual(SUPPORTED_PLATFORM_IDS, tuple(PLATFORMS.keys()))


if __name__ == "__main__":
    unittest.main()
