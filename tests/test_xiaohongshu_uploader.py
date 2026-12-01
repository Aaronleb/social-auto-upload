import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import uploader.xiaohongshu_uploader.main as xhs_main


class FakeLocator:
    def __init__(self, name, count=0, src=None, children=None, visible=True, box=None):
        self.name = name
        self._count = count
        self._src = src
        self._children = children or {}
        self._visible = visible
        self._box = box

    @property
    def first(self):
        return self

    def locator(self, selector):
        return self._children.get(selector, FakeLocator(selector))

    def get_by_text(self, text, exact=False):
        key = f"text:{text}"
        if key in self._children:
            return self._children[key]
        if not exact:
            for child_key, child in self._children.items():
                if child_key.startswith("text:") and text in child_key[len("text:") :]:
                    return child
        return FakeLocator(text)

    def filter(self, **kwargs):
        return self

    def nth(self, index):
        return self

    async def count(self):
        return self._count

    async def wait_for(self, **kwargs):
        return None

    async def is_visible(self):
        return self._visible

    async def bounding_box(self):
        return self._box

    async def get_attribute(self, name, timeout=None):
        if name == "src":
            return self._src
        if name == "class":
            return self.name
        return None

    async def fill(self, value):
        return None

    async def click(self):
        return None


class RecordingKeyboard:
    def __init__(self):
        self.actions = []

    async def press(self, key):
        self.actions.append(("press", key))

    async def type(self, text, delay=None):
        self.actions.append(("type", text, delay))


class RecordingLocator(FakeLocator):
    def __init__(self, name):
        super().__init__(name, count=1)
        self.actions = []

    async def fill(self, value):
        self.actions.append(("fill", value))

    async def click(self):
        self.actions.append(("click",))

    async def wait_for(self, **kwargs):
        self.actions.append(("wait_for", kwargs))


class RecordingPage:
    def __init__(self):
        self.keyboard = RecordingKeyboard()
        self.locators = {
            'input[placeholder*="填写标题"]': RecordingLocator("title"),
            'p[data-placeholder*="输入正文描述"]': RecordingLocator("desc"),
            '#creator-editor-topic-container': RecordingLocator("topic-container"),
            '#creator-editor-topic-container .item': RecordingLocator("topic-item"),
        }

    def locator(self, selector):
        return self.locators[selector]


class XiaohongshuUploaderTests(unittest.TestCase):
    def test_creator_urls_keep_xiaohongshu_domain_by_default(self):
        with patch.dict(os.environ, {"SAU_XHS_CREATOR_BASE_URL": ""}):
            self.assertEqual(
                xhs_main._build_xhs_creator_url("/login"),
                "https://creator.xiaohongshu.com/login",
            )

    def test_creator_urls_use_configured_rednote_domain(self):
        with patch.dict(
            os.environ,
            {"SAU_XHS_CREATOR_BASE_URL": "https://creator.rednote.com/"},
        ):
            self.assertEqual(
                xhs_main._build_xhs_creator_url("/login"),
                "https://creator.rednote.com/login",
            )
            self.assertEqual(
                xhs_main._build_xhs_creator_url(
                    "/publish/publish?from=homepage&target=video"
                ),
                "https://creator.rednote.com/publish/publish?from=homepage&target=video",
            )

    def test_find_xhs_qrcode_locator_prefers_scan_sibling_inside_login_box(self):
        qrcode_locator = FakeLocator("qrcode", count=1, src="data:image/png;base64,abc")
        title_locator = FakeLocator(
            "scan-title",
            count=1,
            visible=True,
            children={
                "xpath=following-sibling::div//img": qrcode_locator,
            },
        )
        login_box_locator = FakeLocator(
            "login-box",
            count=1,
            children={
                "text:APP扫一扫登录": title_locator,
            },
        )
        page = FakeLocator(
            "page",
            children={
                "div[class*='login-box']": login_box_locator,
                ".login-box-container": login_box_locator,
            },
        )

        locator = asyncio.run(xhs_main._find_xhs_qrcode_locator(page))
        self.assertIs(locator, qrcode_locator)

    def test_setup_returns_detail_when_cookie_invalid_without_handle(self):
        with patch("uploader.xiaohongshu_uploader.main.os.path.exists", return_value=False):
            result = asyncio.run(
                xhs_main.xiaohongshu_setup(
                    "missing.json",
                    handle=False,
                    return_detail=True,
                )
            )
        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "cookie_invalid")

    def test_setup_uses_login_flow_when_handle_is_true(self):
        login_result = {
            "success": True,
            "status": "success",
            "message": "ok",
            "account_file": "account.json",
            "qrcode": {"image_path": "qrcode.png"},
            "current_url": "https://creator.xiaohongshu.com/",
        }
        with patch("uploader.xiaohongshu_uploader.main.os.path.exists", return_value=False):
            with patch(
                "uploader.xiaohongshu_uploader.main.xiaohongshu_cookie_gen",
                new=AsyncMock(return_value=login_result),
            ) as mock_login:
                result = asyncio.run(
                    xhs_main.xiaohongshu_setup(
                        "account.json",
                        handle=True,
                        return_detail=True,
                    )
                )
        self.assertTrue(result["success"])
        mock_login.assert_awaited_once()

    def test_video_validate_upload_args_normalizes_video_and_thumbnail(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            video_path = Path(tmp_dir) / "demo.mp4"
            thumbnail_path = Path(tmp_dir) / "demo.png"
            cookie_path = Path(tmp_dir) / "account.json"
            video_path.write_bytes(b"video")
            thumbnail_path.write_bytes(b"image")
            cookie_path.write_text("{}")

            app = xhs_main.XiaoHongShuVideo(
                title="demo",
                file_path=str(video_path),
                tags=["xhs"],
                publish_date=0,
                account_file=str(cookie_path),
                thumbnail_path=str(thumbnail_path),
            )

            with patch(
                "uploader.xiaohongshu_uploader.main.cookie_auth",
                new=AsyncMock(return_value=True),
            ):
                asyncio.run(app.validate_upload_args())

        self.assertTrue(app.file_path.endswith("demo.mp4"))
        self.assertTrue(app.thumbnail_path.endswith("demo.png"))

    def test_note_uploader_exists_and_validates_required_fields(self):
        note_cls = getattr(xhs_main, "XiaoHongShuNote")
        app = note_cls(
            image_paths=[],
            note="",
            tags=[],
            publish_date=0,
            account_file="account.json",
        )

        with patch.object(app, "validate_base_args", new=AsyncMock(return_value=None)):
            with self.assertRaises(ValueError):
                asyncio.run(app.validate_upload_args())

    def test_video_fill_meta_uses_desc_then_first_tag(self):
        app = xhs_main.XiaoHongShuVideo(
            title="标题内容",
            file_path="demo.mp4",
            tags=["话题1"],
            publish_date=0,
            account_file="account.json",
            desc="描述内容",
        )
        page = RecordingPage()

        asyncio.run(app.fill_meta(page))

        self.assertEqual(
            page.locators['input[placeholder*="填写标题"]'].actions,
            [("fill", "标题内容")],
        )
        self.assertEqual(
            page.locators['p[data-placeholder*="输入正文描述"]'].actions,
            [("click",)],
        )
        self.assertIn(("type", "描述内容", None), page.keyboard.actions)
        self.assertIn(("type", "#话题1", 30), page.keyboard.actions)
        self.assertEqual(
            page.locators['#creator-editor-topic-container .item'].actions,
            [("wait_for", {"state": "visible", "timeout": 4000}), ("click",)],
        )

    def test_video_fill_meta_can_fill_first_tag_without_desc(self):
        app = xhs_main.XiaoHongShuVideo(
            title="标题内容",
            file_path="demo.mp4",
            tags=["话题1"],
            publish_date=0,
            account_file="account.json",
        )
        page = RecordingPage()

        asyncio.run(app.fill_meta(page))

        self.assertEqual(
            page.locators['p[data-placeholder*="输入正文描述"]'].actions,
            [("click",)],
        )
        self.assertNotIn(("type", "", None), page.keyboard.actions)
        self.assertIn(("type", "#话题1", 30), page.keyboard.actions)

    def test_note_title_defaults_do_not_override_explicit_title(self):
        app = xhs_main.XiaoHongShuNote(
            image_paths=["a.png"],
            note="正文",
            tags=[],
            publish_date=0,
            account_file="account.json",
            title="显式标题",
            desc="图文正文",
        )

        self.assertEqual(app.title, "显式标题")
        self.assertEqual(app.desc, "图文正文")


RISK_CONTROL_URL = (
    "https://www.xiaohongshu.com/website-login/error?redirectPath="
    "https://creator.xiaohongshu.com/login&uuid=abc&error_code=300012"
    "&error_msg=%E5%BD%93%E5%89%8D%E7%BD%91%E7%BB%9C%E5%AD%98%E5%9C%A8%E9%A3%8E%E9%99%A9"
    "%EF%BC%8C%E8%AF%B7%E5%88%87%E6%8D%A2%E5%8F%AF%E9%9D%A0%E7%BD%91%E7%BB%9C%E5%90%8E%E9%87%8D%E8%AF%95"
)


class FakeQrcodeImage:
    """最小化的二维码 <img> 替身。"""

    def __init__(self, src="", visible=True):
        self._src = src
        self._visible = visible
        self.src_reads = 0

    async def get_attribute(self, name, timeout=None):
        if name != "src":
            return None
        self.src_reads += 1
        return self._src

    async def wait_for(self, **kwargs):
        if not self._visible:
            raise RuntimeError("not visible")
        return None


class FakeQrcodePage:
    def __init__(self, url=""):
        self.url = url


class FakeBrowser:
    def __init__(self, version="145.0.0.0"):
        self.version = version
        self.context_kwargs = None
        self.init_scripts = []

    async def new_context(self, **kwargs):
        self.context_kwargs = kwargs
        browser = self

        class FakeContext:
            async def add_init_script(self, path=None):
                browser.init_scripts.append(path)

        return FakeContext()


class XiaohongshuRiskControlTests(unittest.TestCase):
    def test_desktop_user_agent_replaces_headless_marker(self):
        from utils.base_social_media import desktop_chrome_user_agent

        ua = desktop_chrome_user_agent("145.0.0.0")
        self.assertNotIn("HeadlessChrome", ua)
        self.assertIn("Chrome/145.0.0.0", ua)
        self.assertIn("AppleWebKit/537.36", ua)

    def test_headless_context_uses_desktop_user_agent(self):
        from utils.base_social_media import create_browser_context

        browser = FakeBrowser()
        asyncio.run(create_browser_context(browser, headless=True))

        self.assertNotIn("HeadlessChrome", browser.context_kwargs["user_agent"])
        self.assertIn("Chrome/145.0.0.0", browser.context_kwargs["user_agent"])
        self.assertEqual(browser.context_kwargs["locale"], "zh-CN")
        self.assertEqual(browser.context_kwargs["timezone_id"], "Asia/Shanghai")
        self.assertTrue(browser.init_scripts)

    def test_headed_context_keeps_native_user_agent(self):
        from utils.base_social_media import create_browser_context

        browser = FakeBrowser()
        asyncio.run(create_browser_context(browser, headless=False))

        self.assertNotIn("user_agent", browser.context_kwargs)

    def test_risk_control_message_decodes_error_page(self):
        message = xhs_main._xhs_risk_control_message(RISK_CONTROL_URL)
        self.assertIsNotNone(message)
        self.assertIn("300012", message)
        self.assertIn("当前网络存在风险", message)

    def test_risk_control_message_ignores_normal_login_page(self):
        self.assertIsNone(
            xhs_main._xhs_risk_control_message("https://creator.xiaohongshu.com/login")
        )

    def test_wait_qrcode_img_ready_returns_data_url(self):
        img = FakeQrcodeImage(src="data:image/png;base64,abc")
        src = asyncio.run(xhs_main._wait_qrcode_img_ready(img, timeout_ms=100))
        self.assertEqual(src, "data:image/png;base64,abc")

    def test_wait_qrcode_img_ready_fails_fast_on_risk_control_redirect(self):
        img = FakeQrcodeImage(src="")
        page = FakeQrcodePage(url=RISK_CONTROL_URL)

        with self.assertRaises(RuntimeError) as ctx:
            asyncio.run(
                xhs_main._wait_qrcode_img_ready(img, timeout_ms=30000, page=page)
            )

        self.assertIn("风控拦截", str(ctx.exception))
        self.assertIn("300012", str(ctx.exception))
        # 不能干等 30 秒：错误页要立刻暴露
        self.assertEqual(img.src_reads, 0)

    def test_wait_qrcode_img_ready_reports_api_failure_on_timeout(self):
        img = FakeQrcodeImage(src="")
        failures = ['HTTP 461 {"code":300012,"msg":"当前网络存在风险"}']

        with self.assertRaises(RuntimeError) as ctx:
            asyncio.run(
                xhs_main._wait_qrcode_img_ready(
                    img,
                    timeout_ms=60,
                    page=FakeQrcodePage(url="https://creator.xiaohongshu.com/login"),
                    api_failures=failures,
                )
            )

        self.assertIn("二维码未就绪", str(ctx.exception))
        self.assertIn("300012", str(ctx.exception))

    def test_save_qrcode_passes_risk_control_details(self):
        img = FakeQrcodeImage(src="")
        page = FakeLocator(
            "page",
            children={
                "div[class*='login-box']": FakeLocator("login-box", count=1),
                ".login-box-container": FakeLocator("login-box", count=1),
            },
        )
        page.url = RISK_CONTROL_URL
        page.wait_for_timeout = AsyncMock(return_value=None)

        async def fake_find(_page, api_failures=None, find_timeout_ms=15000):
            return img

        with patch.object(xhs_main, "_find_xhs_qrcode_locator", new=fake_find):
            with self.assertRaises(RuntimeError) as ctx:
                asyncio.run(
                    xhs_main._save_xhs_qrcode(
                        page,
                        "account.json",
                        api_failures=['HTTP 461 {"code":300012}'],
                    )
                )

        self.assertIn("风控拦截", str(ctx.exception))


class _VanishingLocator(FakeLocator):
    """模拟风控跳转后登录框直接消失。"""

    async def wait_for(self, **kwargs):
        raise RuntimeError("element is not visible")

    async def count(self):
        return 0


class XiaohongshuRiskControlLocatorTests(unittest.TestCase):
    @staticmethod
    def _page(login_container) -> FakeLocator:
        login_box = FakeLocator(
            "login-box",
            count=1,
            children={
                "text:APP扫一扫登录": FakeLocator(
                    "scan-title", count=1, visible=True
                ),
            },
        )
        page = FakeLocator(
            "page",
            children={
                "div[class*='login-box']": login_box,
                ".login-box-container": login_container,
            },
        )
        page.wait_for_timeout = AsyncMock(return_value=None)
        return page

    def test_find_qrcode_locator_surfaces_risk_control_when_login_box_vanishes(self):
        page = self._page(_VanishingLocator("login-box", count=0))
        page.url = RISK_CONTROL_URL

        with self.assertRaises(RuntimeError) as ctx:
            asyncio.run(
                xhs_main._find_xhs_qrcode_locator(
                    page,
                    api_failures=['HTTP 461 {"code":300012}'],
                )
            )

        message = str(ctx.exception)
        self.assertIn("风控拦截", message)
        self.assertIn("300012", message)

    def test_find_qrcode_locator_reports_missing_image_without_risk_control(self):
        page = self._page(FakeLocator("login-box", count=1))
        page.url = "https://creator.xiaohongshu.com/login"

        with self.assertRaises(RuntimeError) as ctx:
            asyncio.run(xhs_main._find_xhs_qrcode_locator(page, find_timeout_ms=50))

        self.assertIn("未在扫一扫登录区域找到小红书二维码图片", str(ctx.exception))


NAV_ERROR = (
    "Locator.count: Execution context was destroyed, "
    "most likely because of a navigation."
)


class _NavigatingLocator(FakeLocator):
    """模拟页面重载时 locator 调用被打断（自身即所有子查询结果）。"""

    def get_by_text(self, text, exact=False):
        return self

    def locator(self, selector):
        return self

    async def count(self):
        raise RuntimeError(NAV_ERROR)


class _BrokenLocator(FakeLocator):
    def get_by_text(self, text, exact=False):
        return self

    def locator(self, selector):
        return self

    async def count(self):
        raise ValueError("boom")


class _FlakyTitle(FakeLocator):
    """前 N 次调用抛导航错误，之后正常返回。"""

    def __init__(self, page, failures):
        super().__init__("scan-title", count=1, visible=True)
        self.page = page
        self.failures = failures

    async def count(self):
        if self.failures:
            self.failures -= 1
            raise RuntimeError(NAV_ERROR)
        return 1


class _SwitchIcon:
    def __init__(self, page):
        self.page = page

    @property
    def first(self):
        return self

    async def count(self):
        return 1

    async def click(self):
        if self.page.click_failures:
            self.page.click_failures -= 1
            raise RuntimeError(
                "Locator.click: Execution context was destroyed, "
                "most likely because of a navigation."
            )
        self.page.clicks += 1
        self.page.panel_visible = True


class _PanelTitle:
    def __init__(self, page):
        self.page = page

    @property
    def first(self):
        return self

    async def count(self):
        return 1 if self.page.panel_visible else 0

    async def is_visible(self):
        return self.page.panel_visible


class _PanelLoginBox:
    def __init__(self, page):
        self.page = page

    @property
    def first(self):
        return self

    async def count(self):
        return 1

    def get_by_text(self, text, exact=False):
        return _PanelTitle(self.page)

    def locator(self, selector):
        return _SwitchIcon(self.page)


class _PanelPage:
    url = "https://creator.xiaohongshu.com/login"

    def __init__(self, click_failures=0):
        self.panel_visible = False
        self.click_failures = click_failures
        self.clicks = 0

    def locator(self, selector):
        return _PanelLoginBox(self)


class XiaohongshuNavigationResilienceTests(unittest.TestCase):
    def test_qrcode_panel_visible_swallows_navigation_error(self):
        visible = asyncio.run(xhs_main._qrcode_panel_visible(_NavigatingLocator("box")))
        self.assertFalse(visible)

    def test_locate_qrcode_img_returns_none_while_navigating(self):
        self.assertIsNone(
            asyncio.run(xhs_main._locate_qrcode_img(_NavigatingLocator("box")))
        )

    def test_locate_qrcode_img_reraises_unexpected_error(self):
        with self.assertRaises(ValueError):
            asyncio.run(xhs_main._locate_qrcode_img(_BrokenLocator("box")))

    def test_open_qrcode_panel_retries_after_navigation_error(self):
        page = _PanelPage(click_failures=1)

        asyncio.run(xhs_main._open_xhs_qrcode_panel(page, timeout_ms=3000))

        self.assertTrue(page.panel_visible)
        self.assertEqual(page.clicks, 1)

    def test_find_qrcode_locator_retries_after_navigation_error(self):
        qrcode_img = FakeLocator("qrcode", count=1, src="data:image/png;base64,abc")
        title = _FlakyTitle(None, failures=1)
        title._children = {"xpath=following-sibling::div//img": qrcode_img}
        login_box = FakeLocator(
            "login-box",
            count=1,
            children={"text:APP扫一扫登录": title},
        )
        page = FakeLocator(
            "page",
            children={
                "div[class*='login-box']": login_box,
                ".login-box-container": login_box,
            },
        )
        page.url = "https://creator.xiaohongshu.com/login"

        locator = asyncio.run(
            xhs_main._find_xhs_qrcode_locator(page, find_timeout_ms=3000)
        )

        self.assertIs(locator, qrcode_img)

    def test_probe_login_page_returns_none_while_navigating(self):
        page = FakeLocator(
            "page",
            children={"div[class*='login-box']": _NavigatingLocator("login-box")},
        )
        page.url = "https://creator.xiaohongshu.com/publish/publish"

        self.assertIsNone(asyncio.run(xhs_main._probe_xhs_login_page(page)))

    def test_probe_login_page_reraises_unexpected_error(self):
        page = FakeLocator(
            "page",
            children={"div[class*='login-box']": _BrokenLocator("login-box")},
        )
        page.url = "https://creator.xiaohongshu.com/publish/publish"

        with self.assertRaises(ValueError):
            asyncio.run(xhs_main._probe_xhs_login_page(page))

    def test_login_not_marked_completed_while_page_navigates(self):
        page = FakeLocator(
            "page",
            children={"div[class*='login-box']": _NavigatingLocator("login-box")},
        )
        page.url = "https://creator.xiaohongshu.com/publish/publish"

        self.assertFalse(asyncio.run(xhs_main._is_xhs_login_completed(page)))

    def test_login_completed_when_login_box_gone(self):
        page = FakeLocator(
            "page",
            children={"div[class*='login-box']": FakeLocator("login-box", count=0)},
        )
        page.url = "https://creator.xiaohongshu.com/publish/publish"

        self.assertTrue(asyncio.run(xhs_main._is_xhs_login_completed(page)))

    def test_login_detected_when_login_box_visible(self):
        page = FakeLocator(
            "page",
            children={
                "div[class*='login-box']": FakeLocator(
                    "login-box", count=1, visible=True
                )
            },
        )
        page.url = "https://creator.xiaohongshu.com/publish/publish"

        self.assertFalse(asyncio.run(xhs_main._is_xhs_login_completed(page)))


if __name__ == "__main__":
    unittest.main()
