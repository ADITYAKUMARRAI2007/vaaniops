from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import settings

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS traces (
    probe_id TEXT PRIMARY KEY,
    run_id TEXT,
    session_id TEXT,
    mode TEXT,
    language TEXT,
    source TEXT,
    severity TEXT,
    failed INTEGER,
    created_at TEXT,
    trace_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_traces_session_created ON traces (session_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_traces_mode ON traces (mode, created_at DESC);

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    session_id TEXT,
    mode TEXT,
    route TEXT,
    source TEXT,
    created_at TEXT,
    response_json TEXT
);

CREATE TABLE IF NOT EXISTS cache (
    cache_key TEXT PRIMARY KEY,
    stage TEXT,
    created_at TEXT,
    response_json TEXT,
    hits INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS credit_ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT,
    day_ist TEXT,
    session_id TEXT,
    ip_hash TEXT,
    stage TEXT,
    estimated_credits REAL,
    status TEXT,
    request_id TEXT
);
CREATE INDEX IF NOT EXISTS idx_ledger_day ON credit_ledger (day_ist);

CREATE TABLE IF NOT EXISTS rate_limits (
    key TEXT,
    ts REAL
);
CREATE INDEX IF NOT EXISTS idx_rate_limits_key_ts ON rate_limits (key, ts);

CREATE TABLE IF NOT EXISTS documents (
    document_id TEXT PRIMARY KEY,
    session_id TEXT,
    mode TEXT,
    text TEXT,
    pages INTEGER,
    job_id TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS audio (
    audio_ref TEXT PRIMARY KEY,
    mime TEXT,
    file_path TEXT,
    duration_ms INTEGER,
    bytes_len INTEGER,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS human_labels (
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    label TEXT NOT NULL,
    notes TEXT,
    updated_at TEXT,
    PRIMARY KEY (target_type, target_id)
);
"""


def _configure_conn(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA synchronous=NORMAL;")


def init_db(db_path: Path | None = None, audio_dir: Path | None = None) -> None:
    target_db = db_path or settings.db_path
    target_audio = audio_dir or settings.audio_dir
    target_db.parent.mkdir(parents=True, exist_ok=True)
    target_audio.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target_db), timeout=15.0)
    try:
        _configure_conn(conn)
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


@contextmanager
def get_conn(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    target_db = db_path or settings.db_path
    conn = sqlite3.connect(str(target_db), timeout=15.0)
    conn.row_factory = sqlite3.Row
    try:
        _configure_conn(conn)
        yield conn
        conn.commit()
    finally:
        conn.close()
