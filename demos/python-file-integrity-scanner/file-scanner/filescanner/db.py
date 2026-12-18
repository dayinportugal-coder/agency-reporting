"""SQLite storage. One row per (scan root, relative path); rescans update rows in place."""
from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    root TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    files_seen INTEGER DEFAULT 0,
    files_hashed INTEGER DEFAULT 0,
    files_reused INTEGER DEFAULT 0,
    files_new INTEGER DEFAULT 0,
    files_changed INTEGER DEFAULT 0,
    files_missing INTEGER DEFAULT 0,
    errors INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    root TEXT NOT NULL,
    rel_path TEXT NOT NULL,
    path TEXT NOT NULL,
    name TEXT NOT NULL,
    size INTEGER,
    mtime REAL,
    sha256 TEXT,
    status TEXT NOT NULL DEFAULT 'ok',      -- ok | error | missing
    error TEXT,
    first_seen_at TEXT NOT NULL,
    last_scanned_at TEXT NOT NULL,
    last_scan_id INTEGER,
    UNIQUE (root, rel_path)
);
CREATE INDEX IF NOT EXISTS idx_files_sha ON files (root, sha256);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn
