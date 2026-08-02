"""Shared SQLite connection and schema for SmartDesk AI.

Owns tables for verification codes, the audit log, and cross-session memory
summaries. LangGraph's own SqliteSaver (src/graph/checkpointer.py) manages its
checkpoint tables in the same database file separately via its own setup().
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from src.config import get_settings

_SCHEMA = """
CREATE TABLE IF NOT EXISTS verification_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    code_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    used INTEGER NOT NULL DEFAULT 0,
    attempt_count INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_verification_codes_email
    ON verification_codes (email);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    requesting_email TEXT NOT NULL,
    action TEXT NOT NULL,
    target TEXT NOT NULL,
    outcome TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS memory_summaries (
    employee_email TEXT PRIMARY KEY,
    summary TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- Sparse (keyword/BM25) half of hybrid KB retrieval — the dense/semantic half
-- lives in Chroma (src/rag/vectorstore.py). Kept in this already-shared SQLite database
-- rather than adding a separate search-engine dependency (Simplicity & YAGNI). All
-- columns except `content` are UNINDEXED: stored for reconstructing a result, but not
-- part of the full-text index itself, so `category`/`article_id` can still be used as
-- plain equality filters alongside a MATCH query.
CREATE VIRTUAL TABLE IF NOT EXISTS kb_chunks_fts USING fts5(
    chunk_id UNINDEXED,
    article_id UNINDEXED,
    category UNINDEXED,
    title UNINDEXED,
    subcategory UNINDEXED,
    last_updated UNINDEXED,
    source UNINDEXED,
    content
);
"""


def get_connection() -> sqlite3.Connection:
    """Open a connection to the shared SQLite store, creating the schema on first use.

    This file is
    shared by many short-lived connections (audit/identity/memory operations,
    each calling this function fresh) plus one long-lived connection held by
    the LangGraph checkpointer (src/graph/checkpointer.py, cached). SQLite's
    default rollback-journal mode serializes all writers and can raise
    "database is locked" under concurrent access from multiple Streamlit
    sessions; WAL mode allows concurrent readers alongside a single writer,
    and busy_timeout makes any remaining lock contention wait-and-retry
    instead of failing immediately.
    """
    settings = get_settings()
    db_path = Path(settings.sqlite_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    # busy_timeout MUST be set before anything that can itself contend for a lock
    # (journal_mode=WAL, schema creation below) — otherwise those statements can
    # throw "database is locked" immediately instead of waiting.
    conn.execute("PRAGMA busy_timeout=5000")
    try:
        conn.execute("PRAGMA journal_mode=WAL")
    except sqlite3.OperationalError:
        # Best-effort: WAL mode is a persistent, one-time property of the file, so
        # under many simultaneous first-ever connections the brief exclusive lock
        # needed to convert it can itself contend faster than busy_timeout retries
        # (observed with 25 concurrent first connections to a brand-new file).
        # It's a performance optimization, not a correctness requirement — if this
        # connection loses the race, whichever connection wins sets it for the
        # file going forward, and this connection proceeds in the current mode.
        pass
    conn.executescript(_SCHEMA)
    conn.commit()
    return conn
