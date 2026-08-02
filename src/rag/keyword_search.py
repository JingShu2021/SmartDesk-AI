"""SQLite FTS5-backed keyword (BM25) search over KB chunks — the sparse half of hybrid
retrieval, alongside Chroma's dense/semantic search (src/rag/vectorstore.py).
Lives in the same SQLite database already used for the audit log/OTP/memory (src/db.py)
rather than adding a new search-engine dependency (Simplicity & YAGNI).
"""

from __future__ import annotations

import re

from src.db import get_connection

# FTS5's MATCH syntax treats quotes and operator-like tokens (AND, OR, NOT, NEAR, -, ^,
# etc.) specially; a natural-language employee question containing any of these as plain
# words or punctuation would otherwise raise a syntax error. Anything other than a word
# character is stripped per-token, then each token is quoted as its own phrase — FTS5
# still matches each quoted term individually (implicit AND between phrases), just
# without interpreting punctuation as query syntax.
_NON_WORD_RE = re.compile(r"[^\w]+")


def _sanitize_fts_query(query: str) -> str:
    tokens = (t for t in re.split(r"\s+", query.strip()) if t)
    cleaned = (_NON_WORD_RE.sub("", t) for t in tokens)
    return " ".join(f'"{t}"' for t in cleaned if t)


def index_chunk(
    chunk_id: str,
    article_id: str,
    category: str,
    title: str,
    subcategory: str,
    last_updated: str,
    source: str,
    content: str,
) -> None:
    """Insert or replace a chunk's keyword-search entry. FTS5 has no native UPSERT, so
    an existing row for this `chunk_id` is deleted first — mirrors Chroma's `add_texts`
    upsert-by-id behavior for a re-ingested, edited chunk."""
    conn = get_connection()
    conn.execute("DELETE FROM kb_chunks_fts WHERE chunk_id = ?", (chunk_id,))
    conn.execute(
        "INSERT INTO kb_chunks_fts (chunk_id, article_id, category, title, subcategory, "
        "last_updated, source, content) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (chunk_id, article_id, category, title, subcategory, last_updated, source, content),
    )
    conn.commit()


def delete_article_chunks(category: str, article_id: str) -> None:
    """Mirrors src/rag/ingest.py's Chroma-side `_delete_article_chunks` — called from the
    same `--clear-existing` path so a shrunk/deleted source file's stale chunks don't
    linger in keyword search after they're gone from Chroma."""
    conn = get_connection()
    conn.execute("DELETE FROM kb_chunks_fts WHERE category = ? AND article_id = ?", (category, article_id))
    conn.commit()


def search(query: str, category: str, k: int) -> list[dict]:
    """Up to `k` chunks matching `query` (BM25-ranked, best first) scoped to `category`.
    Each result dict has the same fields captured by `index_chunk` plus `content`.
    Returns `[]` if the sanitized query has no searchable tokens (e.g. a message that's
    all punctuation) — FTS5's MATCH raises on an empty query string.

    SQLite's `bm25()` returns *negative* scores where more negative means more relevant
    (its documented convention) — `ORDER BY score` ascending therefore puts the best
    matches first without needing to negate anything here.
    """
    fts_query = _sanitize_fts_query(query)
    if not fts_query:
        return []

    conn = get_connection()
    rows = conn.execute(
        "SELECT chunk_id, article_id, category, title, subcategory, last_updated, source, "
        "content, bm25(kb_chunks_fts) AS score FROM kb_chunks_fts "
        "WHERE kb_chunks_fts MATCH ? AND category = ? ORDER BY score LIMIT ?",
        (fts_query, category, k),
    ).fetchall()
    return [dict(row) for row in rows]
