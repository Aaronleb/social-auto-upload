from __future__ import annotations

import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import uploader.douyin_uploader.main as douyin_main
import uploader.hupu_uploader.main as hupu_main
import uploader.ks_uploader.main as ks_main
import uploader.tencent_uploader.main as tencent_main
import uploader.xiaohongshu_uploader.main as xhs_main
import uploader.youtube_uploader.main as youtube_main


def _locator(*, count: int = 1) -> MagicMock:
    locator = MagicMock()
    locator.first = locator
    locator.count = AsyncMock(return_value=count)
    locator.click = AsyncMock()
    locator.wait_for = AsyncMock()
    locator.is_visible = AsyncMock(return_value=True)
    locator.is_disabled = AsyncMock(return_value=False)
    locator.get_attribute = AsyncMock(return_value="")
    locator.set_input_files = AsyncMock()
    return locator


def _browser(playwright: MagicMock, context: MagicMock) -> MagicMock:
    browser = MagicMock()
    browser.close = AsyncMock()
    browser.new_context = AsyncMock(return_value=context)
    playwright.chromium.launch = AsyncMock(return_value=browser)
    return browser


class SubmissionSafetyTests(unittest.TestCase):
    def test_douyin_video_does_not_click_again_after_submission_timeout(self):
        video = douyin_main.DouYinVideo("标题", "demo.mp4", [], 0, "account.json", debug=False)
        video.validate_upload_args = AsyncMock()
        video.fill_title_and_description = AsyncMock()
        video.apply_self_declaration = AsyncMock()
        video.apply_collection = AsyncMock()
        video.set_thumbnail = AsyncMock()
        video.handle_auto_video_cover = AsyncMock()

        upload_input = _locator()
        upload_done = _locator()
        empty = _locator(count=0)
        publish = _locator()
        page = MagicMock()
        page.goto = AsyncMock()
        page.wait_for_timeout = AsyncMock()
        page.evaluate = AsyncMock()
        page.wait_for_url = AsyncMock(side_effect=[None, None, TimeoutError("timeout"), None])

        def locator(selector: str):
            if "upload-btn-input" in selector:
                return upload_input
            if "long-card" in selector:
                return upload_done
            return empty

        page.locator.side_effect = locator
        page.get_by_role.return_value = publish
        context = MagicMock()
        context.new_page = AsyncMock(return_value=page)
        context.storage_state = AsyncMock()
        context.close = AsyncMock()
        playwright = MagicMock()
        browser = _browser(playwright, context)

        with (
            patch.object(douyin_main, "create_browser_context", AsyncMock(return_value=context)),
            patch.object(douyin_main.asyncio, "sleep", AsyncMock()),
            self.assertRaisesRegex(RuntimeError, "结果未知"),
        ):
            asyncio.run(video.upload(playwright))

        self.assertEqual(publish.click.await_count, 1)
        self.assertIsNone(video.declaration)
        context.close.assert_awaited_once()
        browser.close.assert_awaited_once()

    def test_douyin_note_does_not_click_again_after_submission_timeout(self):
        note = douyin_main.DouYinNote(["1.png"], "正文", [], 0, "account.json", title="标题", debug=False)
        note.fill_title_and_description = AsyncMock()
        switch = _locator()
        upload_input = _locator()
        publish = _locator()
        page = MagicMock()
        page.wait_for_timeout = AsyncMock()
        page.wait_for_url = AsyncMock(side_effect=[None, TimeoutError("timeout"), None])
        page.get_by_text.return_value = switch
        page.get_by_role.return_value = publish
        page.locator.return_value = upload_input

        with self.assertRaisesRegex(RuntimeError, "结果未知"):
            asyncio.run(note.upload_note_content(page))

        self.assertEqual(publish.click.await_count, 1)

    def test_xiaohongshu_video_does_not_click_again_after_submission_timeout(self):
        video = xhs_main.XiaoHongShuVideo("标题", "demo.mp4", [], 0, "account.json", debug=False)
        video.fill_meta = AsyncMock()
        video.set_thumbnail = AsyncMock()
        video.check_original_declaration = AsyncMock()
        upload_input = _locator()
        preview = MagicMock()
        preview.inner_text = AsyncMock(return_value="上传成功")
        upload_input.query_selector = AsyncMock(return_value=preview)
        publish = _locator()
        page = MagicMock()
        page.goto = AsyncMock()
        page.wait_for_selector = AsyncMock(return_value=upload_input)
        page.wait_for_url = AsyncMock(side_effect=[None, TimeoutError("timeout"), None])

        def locator(selector: str):
            if "upload-content" in selector:
                return upload_input
            if selector == 'button:has-text("发布")':
                return publish
            return _locator(count=0)

        page.locator.side_effect = locator
        with (
            patch.object(xhs_main.asyncio, "sleep", AsyncMock()),
            self.assertRaisesRegex(RuntimeError, "结果未知"),
        ):
            asyncio.run(video.upload_video_content(page))

        self.assertEqual(publish.click.await_count, 1)

    def test_xiaohongshu_note_does_not_click_again_after_submission_timeout(self):
        note = xhs_main.XiaoHongShuNote(["1.png"], "正文", [], 0, "account.json", title="标题", debug=False)
        note.fill_meta = AsyncMock()
        note.check_original_declaration = AsyncMock()
        upload_input = _locator()
        title_input = _locator()
        publish = _locator()
        page = MagicMock()
        page.goto = AsyncMock()
        page.wait_for_url = AsyncMock(side_effect=[None, TimeoutError("timeout"), None])

        def locator(selector: str):
            if 'input[type="file"]' in selector:
                return upload_input
            if "填写标题" in selector:
                return title_input
            if selector == 'button:has-text("发布")':
                return publish
            return _locator(count=0)

        page.locator.side_effect = locator
        with (
            patch.object(xhs_main.asyncio, "sleep", AsyncMock()),
            self.assertRaisesRegex(RuntimeError, "结果未知"),
        ):
            asyncio.run(note.upload_note_content(page))

        self.assertEqual(publish.click.await_count, 1)

    def test_kuaishou_note_does_not_click_again_after_submission_timeout(self):
        note = ks_main.KSNote(["1.png"], "正文", [], 0, "account.json", title="标题", debug=False)
        note.close_guide_overlay = AsyncMock()
        tab = _locator()
        upload = _locator()
        upload.filter.return_value = upload
        idle = _locator(count=0)
        publish = _locator()
        confirm = _locator(count=0)
        file_chooser = MagicMock()
        file_chooser.set_files = AsyncMock()
        class ChooserInfo:
            @property
            def value(self):
                async def result():
                    return file_chooser

                return result()

        class FileChooser:
            async def __aenter__(self):
                return ChooserInfo()

            async def __aexit__(self, *args):
                return None

        page = MagicMock()
        page.wait_for_timeout = AsyncMock()
        page.expect_file_chooser.return_value = FileChooser()
        page.keyboard.press = AsyncMock()
        page.keyboard.type = AsyncMock()
        page.wait_for_url = AsyncMock(side_effect=[TimeoutError("timeout"), None])

        def locator(selector: str):
            if "tablist" in selector:
                return tab
            if "upload-btn" in selector:
                return upload
            return idle

        page.locator.side_effect = locator

        def get_by_text(text: str, exact: bool = False):
            return publish if text == "发布" else confirm

        page.get_by_text.side_effect = get_by_text
        with (
            patch.object(ks_main, "_focus_desc_editor", AsyncMock()),
            patch.object(ks_main.asyncio, "sleep", AsyncMock()),
            self.assertRaisesRegex(RuntimeError, "结果未知"),
        ):
            asyncio.run(note.upload_note_content(page))

        self.assertEqual(publish.click.await_count, 1)

    def test_tencent_does_not_click_again_after_submission_timeout(self):
        uploader = tencent_main.TencentBaseUploader(0, "account.json", debug=False)
        uploader._dismiss_switch_account_dialog = AsyncMock()
        publish = _locator()
        page = MagicMock()
        page.url = "https://channels.weixin.qq.com/platform/post/create"
        page.evaluate = AsyncMock()
        page.get_by_role.return_value = publish

        with (
            patch.object(tencent_main.asyncio, "sleep", AsyncMock()),
            self.assertRaisesRegex(RuntimeError, "结果未知"),
        ):
            asyncio.run(uploader.submit_publish(page))

        self.assertEqual(publish.click.await_count, 1)
        publish.evaluate.assert_not_called()

    def test_youtube_missing_publish_button_is_not_success(self):
        self.assertTrue(hasattr(youtube_main.YouTubeVideo, "submit_publish"))
        video = youtube_main.YouTubeVideo("标题", "demo.mp4", [], "account.json")
        button = _locator()
        button.wait_for = AsyncMock(side_effect=TimeoutError("missing"))
        page = MagicMock()
        page.locator.return_value = button
        with self.assertRaisesRegex(RuntimeError, "尚未提交"):
            asyncio.run(video.submit_publish(page))

    def test_youtube_missing_result_url_is_submission_unknown(self):
        self.assertTrue(hasattr(youtube_main.YouTubeVideo, "submit_publish"))
        video = youtube_main.YouTubeVideo("标题", "demo.mp4", [], "account.json")
        button = _locator()
        link = _locator(count=0)
        page = MagicMock()
        page.wait_for_timeout = AsyncMock()
        page.locator.side_effect = lambda selector: button if selector == "#done-button" else link
        with self.assertRaisesRegex(RuntimeError, "结果未知"):
            asyncio.run(video.submit_publish(page))

    def test_hupu_timeout_is_submission_unknown(self):
        video = hupu_main.HuPuVideo("标题", "demo.mp4", [], "account.json")
        publish = _locator()
        page = MagicMock()
        page.url = "https://bbs.hupu.com/post/publish"
        page.get_by_label.return_value.get_by_text.return_value = publish
        page.wait_for_timeout = AsyncMock()
        timer = MagicMock()
        timer.monotonic.side_effect = [0, 61]
        with (
            patch.object(hupu_main, "time", timer),
            self.assertRaisesRegex(RuntimeError, "结果未知"),
        ):
            asyncio.run(video._submit_publish(page))

        publish.click.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
