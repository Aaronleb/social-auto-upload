"""SQLite persistence for comments and private messages (互动中心)."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from conf import BASE_DIR

DB_PATH = Path(BASE_DIR) / "db" / "web_inbox.db"


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db() -> None:
    conn = connect()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sync_runs (
                id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                platform TEXT NOT NULL,
                account TEXT NOT NULL,
                status TEXT NOT NULL,
                message TEXT,
                inserted INTEGER DEFAULT 0,
                updated INTEGER DEFAULT 0,
                scanned INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                finished_at TEXT
            );

            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform TEXT NOT NULL,
                account TEXT NOT NULL,
                comment_id TEXT NOT NULL,
                source_id TEXT,
                source_title TEXT,
                author TEXT,
                content TEXT NOT NULL,
                like_count INTEGER DEFAULT 0,
                reply_count INTEGER DEFAULT 0,
                created_at_platform TEXT,
                synced_at TEXT NOT NULL,
                UNIQUE(platform, account, comment_id)
            );

            CREATE TABLE IF NOT EXISTS dm_conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform TEXT NOT NULL,
                account TEXT NOT NULL,
                conv_id TEXT NOT NULL,
                peer_name TEXT,
                peer_id TEXT,
                last_text TEXT,
                last_time TEXT,
                unread_count INTEGER DEFAULT 0,
                synced_at TEXT NOT NULL,
                UNIQUE(platform, account, conv_id)
            );

            CREATE TABLE IF NOT EXISTS dm_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform TEXT NOT NULL,
                account TEXT NOT NULL,
                conv_id TEXT NOT NULL,
                msg_id TEXT NOT NULL,
                direction TEXT NOT NULL,
                msg_type TEXT DEFAULT 'text',
                text TEXT,
                created_at_platform TEXT,
                synced_at TEXT NOT NULL,
                UNIQUE(platform, account, conv_id, msg_id)
            );

            CREATE INDEX IF NOT EXISTS idx_comments_lookup
                ON comments(platform, account, synced_at DESC);
            CREATE INDEX IF NOT EXISTS idx_dm_conv_lookup
                ON dm_conversations(platform, account, last_time DESC);
            CREATE INDEX IF NOT EXISTS idx_dm_msg_lookup
                ON dm_messages(platform, account, conv_id, created_at_platform DESC);
            """
        )
    finally:
        conn.close()
