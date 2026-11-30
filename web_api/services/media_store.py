"""Filesystem-backed media library under media/web_uploads."""
from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from conf import BASE_DIR

MEDIA_ROOT = (Path(BASE_DIR) / "media" / "web_uploads").resolve()
INDEX_FILE = MEDIA_ROOT / "index.json"
MAX_UPLOAD_BYTES = 512 * 1024 * 1024  # 512 MiB

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")
_INDEX_LOCK = threading.Lock()


def _ensure_dirs() -> None:
    MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
    if not INDEX_FILE.exists():
        INDEX_FILE.write_text("[]", encoding="utf-8")


def _load_index_unlocked() -> list[dict]:
    _ensure_dirs()
    try:
        return json.loads(INDEX_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def _save_index_unlocked(items: list[dict]) -> None:
    _ensure_dirs()
    tmp = INDEX_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(INDEX_FILE)


def _safe_filename(name: str) -> str:
    cleaned = _SAFE_NAME.sub("_", Path(name).name).strip("._")
    return cleaned or "file"


def _assert_under_media_root(path: Path) -> Path:
    resolved = path.resolve()
    if not resolved.is_relative_to(MEDIA_ROOT):
        raise ValueError("Media path escapes media root")
    return resolved


def list_media() -> list[dict]:
    with _INDEX_LOCK:
        return list(reversed(_load_index_unlocked()))


def get_media(media_id: str) -> dict | None:
    with _INDEX_LOCK:
        for item in _load_index_unlocked():
            if item.get("id") == media_id:
                return dict(item)
    return None


def resolve_media_path(media_id: str) -> Path:
    item = get_media(media_id)
    if not item:
        raise FileNotFoundError(f"Media not found: {media_id}")
    path = _assert_under_media_root(Path(item["path"]))
    if not path.is_file():
        raise FileNotFoundError(f"Media file missing on disk: {path}")
    return path


def save_upload(filename: str, content: bytes, kind: str | None = None) -> dict:
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError(f"File exceeds max size of {MAX_UPLOAD_BYTES} bytes")

    _ensure_dirs()
    media_id = uuid.uuid4().hex
    safe_name = _safe_filename(filename)
    stored_name = f"{media_id}_{safe_name}"
    dest = _assert_under_media_root(MEDIA_ROOT / stored_name)
    dest.write_bytes(content)

    suffix = dest.suffix.lower()
    if kind is None:
        if suffix in {".mp4", ".mov", ".avi", ".mkv", ".webm", ".flv"}:
            kind = "video"
        elif suffix in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}:
            kind = "image"
        else:
            kind = "file"

    item = {
        "id": media_id,
        "name": safe_name,
        "filename": stored_name,
        "path": str(dest),
        "size": len(content),
        "kind": kind,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    with _INDEX_LOCK:
        items = _load_index_unlocked()
        items.append(item)
        _save_index_unlocked(items)
    return dict(item)


def delete_media(media_id: str) -> bool:
    with _INDEX_LOCK:
        items = _load_index_unlocked()
        kept: list[dict] = []
        removed: dict | None = None
        for item in items:
            if item.get("id") == media_id:
                removed = item
            else:
                kept.append(item)
        if removed is None:
            return False
        path = Path(removed.get("path", ""))
        try:
            if path.is_file():
                _assert_under_media_root(path).unlink()
        except ValueError:
            pass
        _save_index_unlocked(kept)
        return True
