from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import sau_commands.alipay as alipay_cli
import sau_commands.baijiahao as baijiahao_cli
import sau_commands.weibo as weibo_cli
import web_api.services.publisher as publisher
from uploader.alipay_uploader.main import AlipayVideo
from uploader.baijiahao_uploader.main import BaiJiaHaoVideo
from uploader.weibo_uploader.main import WeiBoVideo


class DeclarationDefaultTests(unittest.TestCase):
    def test_baijiahao_leaves_declaration_untouched_when_omitted(self):
        video = BaiJiaHaoVideo("标题", "demo.mp4", [], "account.json")
        page = MagicMock()

        asyncio.run(video._check_ai_declaration(page))

        page.locator.assert_not_called()

    def test_alipay_leaves_declaration_untouched_when_omitted(self):
        video = AlipayVideo("标题", "demo.mp4", [], "account.json")
        page = MagicMock()

        asyncio.run(video.check_ai_label(page))

        page.locator.assert_not_called()

    def test_weibo_leaves_type_and_declaration_untouched_when_omitted(self):
        video = WeiBoVideo("标题", "demo.mp4", [], "account.json")
        page = MagicMock()
        locator = MagicMock()
        locator.first = locator
        locator.last = locator
        locator.locator.return_value = locator
        locator.count = AsyncMock(return_value=1)
        for method in ("wait_for", "click", "check"):
            setattr(locator, method, AsyncMock())
        page.locator.return_value = locator
        page.wait_for_timeout = AsyncMock()

        asyncio.run(video._select_type(page))
        asyncio.run(video._select_declaration(page))

        page.locator.assert_not_called()

class ExplicitDeclarationTests(unittest.TestCase):
    def test_alipay_missing_selected_declaration_blocks_publish(self):
        video = AlipayVideo("标题", "demo.mp4", [], "account.json", declaration="内容由AI生成")
        option = MagicMock()
        option.first = option
        option.count = AsyncMock(return_value=0)
        page = MagicMock()
        page.locator.return_value = option

        with self.assertRaisesRegex(RuntimeError, "声明"):
            asyncio.run(video.check_ai_label(page))

    def test_weibo_unconfirmed_declaration_blocks_publish(self):
        video = WeiBoVideo("标题", "demo.mp4", [], "account.json", declaration="含AI生成内容")
        locator = MagicMock()
        locator.first = locator
        locator.last = locator
        locator.locator.return_value = locator
        locator.count = AsyncMock(return_value=0)
        locator.wait_for = AsyncMock()
        locator.click = AsyncMock()
        page = MagicMock()
        page.locator.return_value = locator
        page.wait_for_timeout = AsyncMock()

        with self.assertRaisesRegex(RuntimeError, "未激活"):
            asyncio.run(video._select_declaration(page))

    def test_cli_requests_forward_explicit_declarations(self):
        cases = (
            (
                baijiahao_cli,
                baijiahao_cli.BaijiahaoVideoUploadRequest,
                "BaiJiaHaoVideo",
                "baijiahao_setup",
                "upload_baijiahao_video",
                {"declaration": "含AI生成内容"},
            ),
            (
                alipay_cli,
                alipay_cli.AlipayVideoUploadRequest,
                "AlipayVideo",
                "alipay_setup",
                "upload_alipay_video",
                {"declaration": "内容由AI生成"},
            ),
            (
                weibo_cli,
                weibo_cli.WeiboVideoUploadRequest,
                "WeiBoVideo",
                "weibo_setup",
                "upload_weibo_video",
                {"declaration": "含AI生成内容", "content_type": "原创"},
            ),
        )
        for module, request_type, uploader_name, setup_name, upload_name, extras in cases:
            with self.subTest(platform=module.__name__):
                for field in extras:
                    self.assertIn(field, request_type.__dataclass_fields__)
                request = request_type(
                    account_name="creator",
                    video_file=Path("demo.mp4"),
                    title="标题",
                    description="简介",
                    tags=[],
                    **extras,
                )
                uploader = MagicMock()
                uploader.main = AsyncMock()
                with (
                    patch.object(module, setup_name, new=AsyncMock(return_value=True)),
                    patch.object(module, uploader_name, return_value=uploader) as uploader_type,
                ):
                    asyncio.run(getattr(module, upload_name)(request))
                for field, value in extras.items():
                    self.assertEqual(uploader_type.call_args.kwargs[field], value)

    def test_web_publisher_forwards_explicit_declarations(self):
        cases = (
            ("baijiahao", "upload_baijiahao_video", {"declaration": "含AI生成内容"}),
            ("alipay", "upload_alipay_video", {"declaration": "内容由AI生成"}),
            ("weibo", "upload_weibo_video", {"declaration": "含AI生成内容", "content_type": "原创"}),
        )
        for platform, function_name, extras in cases:
            with self.subTest(platform=platform):
                upload = AsyncMock()
                with patch.object(publisher, function_name, new=upload):
                    asyncio.run(publisher._upload_video(
                        platform=platform,
                        account="creator",
                        video_file=Path("demo.mp4"),
                        title="标题",
                        description="简介",
                        tags=[],
                        publish_date=0,
                        headless=True,
                        debug=False,
                        payload=extras,
                    ))
                request = upload.await_args.args[0]
                for field, value in extras.items():
                    self.assertEqual(getattr(request, field), value)


if __name__ == "__main__":
    unittest.main()
