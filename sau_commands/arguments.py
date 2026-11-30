"""CLI 共用的路径、标签和时间参数规则。"""
from __future__ import annotations
import argparse
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Iterable
from conf import BASE_DIR

SCHEDULE_FORMAT = "%Y-%m-%d %H:%M"
_ACCOUNT_NAME_RE = re.compile(r"^[^\s\\/]+$")


def has_interactive_terminal() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def validate_account_name(account_name: str) -> str:
    name = (account_name or "").strip()
    if (
        not name
        or not _ACCOUNT_NAME_RE.fullmatch(name)
        or ".." in name
        or Path(name).name != name
    ):
        raise ValueError(
            "Invalid account name. Do not use spaces, slashes, or '..'."
        )
    return name


def resolve_account_file(platform: str, account_name: str) -> Path:
    safe_name = validate_account_name(account_name)
    cookies_dir = (Path(BASE_DIR) / "cookies").resolve()
    account_file = (cookies_dir / f"{platform}_{safe_name}.json").resolve()
    if not account_file.is_relative_to(cookies_dir):
        raise ValueError("Resolved account path escapes cookies directory")
    account_file.parent.mkdir(exist_ok=True)
    return account_file


def parse_tags(raw_tags: str | None) -> list[str]:
    if not raw_tags:
        return []

    tags: list[str] = []
    for item in raw_tags.split(","):
        cleaned = item.strip().lstrip("#")
        if cleaned:
            tags.append(cleaned)
    return tags


def parse_image_files(raw_files: Iterable[Path]) -> list[Path]:
    return [Path(file) for file in raw_files]


def parse_schedule(raw_schedule: str | None) -> datetime | int:
    if not raw_schedule:
        return 0
    return datetime.strptime(raw_schedule, SCHEDULE_FORMAT)


def existing_file_path(value: str) -> Path:
    path = Path(value)
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"File not found: {value}")
    return path


def schedule_value(value: str):
    try:
        return parse_schedule(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Invalid schedule '{value}'. Expected format: {SCHEDULE_FORMAT}"
        ) from exc


def add_runtime_flags(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")
    headless_group = parser.add_mutually_exclusive_group()
    headless_group.add_argument("--headed", dest="headless", action="store_false", help="Run with browser UI")
    headless_group.add_argument("--headless", dest="headless", action="store_true", help="Run in headless mode")
    parser.set_defaults(headless=True)
