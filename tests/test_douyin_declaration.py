# Language: 中文
import asyncio
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from uploader.douyin_uploader import main as douyin_main
from uploader.douyin_uploader.main import DouYinVideo


class DouyinDeclarationTests(unittest.TestCase):
    def test_upload_only_sets_explicit_declaration(self):
        video = DouYinVideo(
            "标题", "/tmp/demo.mp4", [], 0, "/tmp/cookie.json",
            declaration="已确认声明原文",
        )
        self.assertEqual(video.declaration, "已确认声明原文")

    def test_missing_declaration_does_not_fall_back_to_personal_opinion(self):
        video = DouYinVideo("标题", "/tmp/demo.mp4", [], 0, "/tmp/cookie.json")
        self.assertIsNone(video.declaration)

    def test_legacy_positional_runtime_flags_keep_their_meaning(self):
        video = DouYinVideo(
            "标题", "/tmp/demo.mp4", [], 0, "/tmp/cookie.json",
            None, "", "", None, "",
            "scheduled", False, False,
        )
        self.assertEqual(video.publish_strategy, "scheduled")
        self.assertFalse(video.debug)
        self.assertFalse(video.headless)
        self.assertIsNone(video.declaration)

    def test_apply_declaration_skips_when_unspecified(self):
        video = DouYinVideo("标题", "/tmp/demo.mp4", [], 0, "/tmp/cookie.json")
        video.set_self_declaration = AsyncMock()
        asyncio.run(video.apply_self_declaration(object()))
        video.set_self_declaration.assert_not_awaited()

    def test_apply_declaration_uses_exact_explicit_text(self):
        page = object()
        video = DouYinVideo(
            "标题", "/tmp/demo.mp4", [], 0, "/tmp/cookie.json",
            declaration="已确认声明原文",
        )
        video.set_self_declaration = AsyncMock(return_value=True)
        asyncio.run(video.apply_self_declaration(page))
        video.set_self_declaration.assert_awaited_once_with(page, "已确认声明原文")

    def test_explicit_declaration_failure_blocks_publish(self):
        video = DouYinVideo(
            "标题", "/tmp/demo.mp4", [], 0, "/tmp/cookie.json",
            declaration="已确认声明原文",
        )
        video.set_self_declaration = AsyncMock(return_value=False)
        with self.assertRaisesRegex(RuntimeError, "自主声明"):
            asyncio.run(video.apply_self_declaration(object()))

    def test_declaration_failure_closes_browser_resources(self):
        video = DouYinVideo(
            "标题", "/tmp/demo.mp4", [], 0, "/tmp/cookie.json",
            declaration="已确认声明原文",
        )
        video.validate_upload_args = AsyncMock()
        video.fill_title_and_description = AsyncMock()
        video.set_thumbnail = AsyncMock()
        video.apply_self_declaration = AsyncMock(side_effect=RuntimeError("抖音自主声明设置失败"))

        locator = MagicMock()
        locator.first = locator
        locator.set_input_files = AsyncMock()
        locator.wait_for = AsyncMock()
        locator.count = AsyncMock(return_value=1)
        page = MagicMock()
        page.goto = AsyncMock()
        page.wait_for_url = AsyncMock()
        page.wait_for_selector = AsyncMock()
        page.locator.return_value = locator
        page.wait_for_timeout = AsyncMock()

        context = MagicMock()
        context.new_page = AsyncMock(return_value=page)
        context.close = AsyncMock(side_effect=OSError("close failed"))
        browser = MagicMock()
        browser.new_context = AsyncMock(return_value=context)
        browser.close = AsyncMock()
        playwright = MagicMock()
        playwright.chromium.launch = AsyncMock(return_value=browser)

        with (
            patch.object(
                douyin_main, "create_browser_context", AsyncMock(return_value=context)
            ),
            patch.object(douyin_main.asyncio, "sleep", AsyncMock()),
            self.assertRaisesRegex(RuntimeError, "自主声明"),
        ):
            asyncio.run(video.upload(playwright))

        context.close.assert_awaited_once()
        browser.close.assert_awaited_once()


class DouyinQrRefreshTests(unittest.TestCase):
    """抖音约每分钟静默换码，页面上没有「二维码失效」文案，只能靠 src 变化触发重推。"""

    @staticmethod
    def _page():
        page = MagicMock()
        page.url = "https://creator.douyin.com/"
        expired = MagicMock()
        expired.count = AsyncMock(return_value=0)
        expired.is_visible = AsyncMock(return_value=False)
        page.get_by_text.return_value.locator.return_value.first = expired
        return page

    def test_qr_refresh_is_repushed_when_src_changes(self):
        srcs = iter(["src-a", "src-b"])
        latest = {"src": "src-a"}
        saved = []

        async def fake_read(_page):
            latest["src"] = next(srcs, "src-b")
            return latest["src"]

        async def fake_save(_page, _account, previous=None, qrcode_callback=None):
            saved.append(previous)
            # 真实实现保存的就是页面上的同一张码
            return {
                "image_path": f"/tmp/qr-{len(saved)}.png",
                "image_data_url": latest["src"],
            }

        calls = {"n": 0}

        async def fake_completed(_page):
            calls["n"] += 1
            return calls["n"] > 5

        qrcode_info = {"image_path": "/tmp/qr-0.png", "image_data_url": "src-a"}
        with (
            patch.object(douyin_main, "_read_douyin_qrcode_src", fake_read),
            patch.object(douyin_main, "_save_douyin_qrcode", fake_save),
            patch.object(douyin_main, "_is_douyin_login_completed", fake_completed),
            patch.object(douyin_main.asyncio, "sleep", AsyncMock()),
        ):
            result = asyncio.run(
                douyin_main._wait_for_douyin_login(
                    self._page(),
                    "account.json",
                    qrcode_info,
                    poll_interval=0,
                    max_checks=10,
                )
            )

        self.assertTrue(result["success"])
        self.assertEqual(len(saved), 1, "src 变化只应触发一次重推")
        self.assertEqual(saved[0], Path("/tmp/qr-0.png"))

    def test_no_repush_when_src_is_stable(self):
        saved = []

        async def fake_read(_page):
            return "src-a"

        async def fake_save(*args, **kwargs):
            saved.append(args)

        calls = {"n": 0}

        async def fake_completed(_page):
            calls["n"] += 1
            return calls["n"] > 4

        qrcode_info = {"image_path": "/tmp/qr-0.png", "image_data_url": "src-a"}
        with (
            patch.object(douyin_main, "_read_douyin_qrcode_src", fake_read),
            patch.object(douyin_main, "_save_douyin_qrcode", fake_save),
            patch.object(douyin_main, "_is_douyin_login_completed", fake_completed),
            patch.object(douyin_main.asyncio, "sleep", AsyncMock()),
        ):
            result = asyncio.run(
                douyin_main._wait_for_douyin_login(
                    self._page(),
                    "account.json",
                    qrcode_info,
                    poll_interval=0,
                    max_checks=10,
                )
            )

        self.assertTrue(result["success"])
        self.assertEqual(saved, [])


if __name__ == "__main__":
    unittest.main()
