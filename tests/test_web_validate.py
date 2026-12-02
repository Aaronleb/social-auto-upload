"""Tests for pre-publish validation and CLI hint builders."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from web_api.services import validate as validate_mod


class WebValidateTests(unittest.TestCase):
    def test_build_cli_hint_includes_extras(self):
        with patch.object(
            validate_mod,
            "resolve_media_path",
            side_effect=lambda media_id: Path(f"/tmp/{media_id}.mp4"),
        ):
            hint = validate_mod.build_cli_hint(
                {
                    "platform": "douyin",
                    "action": "upload-video",
                    "account": "mine",
                    "title": "hello",
                    "desc": "body",
                    "tags": ["a", "b"],
                    "file_id": "vid1",
                    "thumbnail_id": "th1",
                    "thumbnail_landscape_id": "ls1",
                    "product_link": "https://x",
                    "product_title": "sku",
                    "declaration": "原创",
                    "collection": "合集1",
                    "headless": False,
                    "debug": True,
                }
            )
        self.assertIn('sau douyin upload-video', hint)
        self.assertIn('--headed', hint)
        self.assertIn('--debug', hint)
        self.assertIn('--product-link "https://x"', hint)
        self.assertIn('--declaration "原创"', hint)
        self.assertIn('--thumbnail-landscape', hint)

    def test_validate_rejects_missing_cookie_file(self):
        async def run():
            with patch(
                "sau_commands.arguments.resolve_account_file",
                return_value=Path("/tmp/missing_cookie.json"),
            ):
                with self.assertRaises(ValueError) as ctx:
                    await validate_mod.validate_publish_payload(
                        {
                            "platform": "douyin",
                            "action": "upload-video",
                            "account": "x",
                            "file_id": "f1",
                        },
                        check_cookie=False,
                    )
            self.assertIn("cookie", str(ctx.exception).lower())

        import asyncio

        asyncio.run(run())

    def test_validate_rejects_non_video_kind(self):
        async def run():
            with tempfile.TemporaryDirectory() as tmp:
                cookie = Path(tmp) / "douyin_x.json"
                cookie.write_text("[]", encoding="utf-8")
                image = Path(tmp) / "a.png"
                image.write_bytes(b"x")

                with patch(
                    "sau_commands.arguments.resolve_account_file",
                    return_value=cookie,
                ), patch.object(
                    validate_mod,
                    "get_media",
                    return_value={"id": "img1", "kind": "image", "path": str(image)},
                ), patch.object(
                    validate_mod,
                    "resolve_media_path",
                    return_value=image,
                ):
                    with self.assertRaises(ValueError) as ctx:
                        await validate_mod.validate_publish_payload(
                            {
                                "platform": "douyin",
                                "action": "upload-video",
                                "account": "x",
                                "file_id": "img1",
                            },
                            check_cookie=False,
                        )
                self.assertIn("视频", str(ctx.exception))

        import asyncio

        asyncio.run(run())

    def test_validate_requires_bilibili_tid(self):
        async def run():
            with tempfile.TemporaryDirectory() as tmp:
                cookie = Path(tmp) / "bilibili_x.json"
                cookie.write_text("[]", encoding="utf-8")
                with patch(
                    "sau_commands.arguments.resolve_account_file",
                    return_value=cookie,
                ):
                    with self.assertRaises(ValueError) as ctx:
                        await validate_mod.validate_publish_payload(
                            {
                                "platform": "bilibili",
                                "action": "upload-video",
                                "account": "x",
                                "file_id": "v1",
                            },
                            check_cookie=False,
                        )
                self.assertIn("tid", str(ctx.exception))

        import asyncio

        asyncio.run(run())

    def test_validate_thumbnail_must_be_image(self):
        async def run():
            with tempfile.TemporaryDirectory() as tmp:
                cookie = Path(tmp) / "douyin_x.json"
                cookie.write_text("[]", encoding="utf-8")
                video = Path(tmp) / "a.mp4"
                video.write_bytes(b"v")
                bad_thumb = Path(tmp) / "t.mp4"
                bad_thumb.write_bytes(b"t")

                def get_media(media_id):
                    if media_id == "vid":
                        return {"id": "vid", "kind": "video", "path": str(video)}
                    return {"id": "thumb", "kind": "video", "path": str(bad_thumb)}

                def resolve(media_id):
                    return video if media_id == "vid" else bad_thumb

                with patch(
                    "sau_commands.arguments.resolve_account_file",
                    return_value=cookie,
                ), patch.object(validate_mod, "get_media", side_effect=get_media), patch.object(
                    validate_mod, "resolve_media_path", side_effect=resolve
                ):
                    with self.assertRaises(ValueError) as ctx:
                        await validate_mod.validate_publish_payload(
                            {
                                "platform": "douyin",
                                "action": "upload-video",
                                "account": "x",
                                "file_id": "vid",
                                "thumbnail_id": "thumb",
                            },
                            check_cookie=False,
                        )
                self.assertIn("封面", str(ctx.exception))

        import asyncio

        asyncio.run(run())


if __name__ == "__main__":
    unittest.main()
