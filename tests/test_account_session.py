from __future__ import annotations

import asyncio
import os
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import sau_cli
import utils.base_social_media as social_media
import web_api.services.accounts as accounts_service
import web_api.services.login as login_service
import web_api.services.publisher as publisher


class AccountSessionTests(unittest.TestCase):
    def test_storage_state_is_atomic_and_private(self):
        self.assertTrue(hasattr(social_media, "save_storage_state"))
        save = social_media.save_storage_state

        async def scenario(account_file: Path):
            context = AsyncMock()
            context.storage_state.side_effect = lambda path: Path(path).write_text('{"cookies": []}', encoding="utf-8")
            await save(context, account_file)
            await save(context, account_file)

        with tempfile.TemporaryDirectory() as folder:
            account_file = Path(folder) / "account.json"
            asyncio.run(scenario(account_file))
            self.assertEqual(account_file.read_text(encoding="utf-8"), '{"cookies": []}')
            if os.name != "nt":
                self.assertEqual(account_file.stat().st_mode & 0o777, 0o600)
            self.assertEqual(list(Path(folder).glob("*.tmp")), [])

    def test_same_account_lock_prevents_overlap(self):
        self.assertTrue(hasattr(social_media, "account_file_lock"))
        lock_factory = social_media.account_file_lock

        async def scenario(account_file: Path):
            active = 0
            maximum = 0

            async def use_account():
                nonlocal active, maximum
                async with lock_factory(account_file):
                    active += 1
                    maximum = max(maximum, active)
                    await asyncio.sleep(0.01)
                    active -= 1

            await asyncio.gather(*(use_account() for _ in range(4)))
            return maximum

        with tempfile.TemporaryDirectory() as folder:
            maximum = asyncio.run(scenario(Path(folder) / "account.json"))
        self.assertEqual(maximum, 1)

class _LockContext:
    def __init__(self):
        self.entered = 0

    async def __aenter__(self):
        self.entered += 1
        return self

    async def __aexit__(self, *args):
        return None


class AccountLockIntegrationTests(unittest.TestCase):
    def _lock(self):
        context = _LockContext()
        factory = MagicMock(return_value=context)
        return factory, context

    def test_cli_dispatch_locks_selected_account(self):
        self.assertTrue(hasattr(sau_cli, "account_file_lock"))
        factory, context = self._lock()
        args = Namespace(platform="xiaohongshu", action="check", account="creator")
        with (
            patch.object(sau_cli, "account_file_lock", factory),
            patch("sau_commands.xiaohongshu.check_xiaohongshu_account", new=AsyncMock(return_value=True)),
        ):
            asyncio.run(sau_cli.dispatch(args))

        factory.assert_called_once()
        self.assertEqual(context.entered, 1)

    def test_web_publish_locks_selected_account(self):
        self.assertTrue(hasattr(publisher, "account_file_lock"))
        factory, context = self._lock()
        payload = {
            "platform": "xiaohongshu",
            "action": "upload-note",
            "account": "creator",
            "title": "标题",
            "image_ids": ["image"],
        }
        with (
            patch.object(publisher, "account_file_lock", factory),
            patch.object(publisher, "resolve_media_path", return_value=Path("1.png")),
            patch.object(publisher, "_upload_note", new=AsyncMock(return_value=Path("account.json"))),
        ):
            asyncio.run(publisher.run_publish_job(payload))

        factory.assert_called_once()
        self.assertEqual(context.entered, 1)

    def test_web_login_locks_selected_account(self):
        self.assertTrue(hasattr(login_service, "account_file_lock"))
        factory, context = self._lock()
        login = AsyncMock(return_value={"success": True, "status": "ok", "message": "ok"})

        async def scenario():
            with (
                patch.object(login_service, "account_file_lock", factory),
                patch.object(login_service, "get_login_func", return_value=login),
            ):
                return [event async for event in login_service.login_event_stream("douyin", "creator")]

        events = asyncio.run(scenario())
        self.assertTrue(any("event: success" in event for event in events))
        factory.assert_called_once()
        self.assertEqual(context.entered, 1)

    def test_web_account_check_locks_selected_account(self):
        self.assertTrue(hasattr(accounts_service, "account_file_lock"))
        factory, context = self._lock()
        checker = AsyncMock(return_value=True)
        with tempfile.TemporaryDirectory() as folder:
            account_file = Path(folder) / "account.json"
            account_file.write_text('{"cookies": []}', encoding="utf-8")
            with (
                patch.object(accounts_service, "account_file_lock", factory),
                patch.object(accounts_service, "resolve_account_file", return_value=account_file),
                patch.object(accounts_service, "get_checker", return_value=checker),
            ):
                result = asyncio.run(accounts_service.check_account("douyin", "creator"))

        self.assertTrue(result["valid"])
        factory.assert_called_once()
        self.assertEqual(context.entered, 1)
        checker.assert_awaited_once_with("creator")


if __name__ == "__main__":
    unittest.main()
