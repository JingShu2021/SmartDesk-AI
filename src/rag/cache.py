"""Semantic cache for repeated/near-duplicate KB queries.

Reuses the KB's own Chroma+embeddings infrastructure instead of a separate
caching system (Simplicity & YAGNI). The cache threshold is deliberately
stricter than KB retrieval's SIMILARITY_THRESHOLD, so a subtly different
question is never served a stale cached answer for a different one.

Each cache entry embeds the *query* text (for similarity matching against
future queries); the cached answer/sources are stored as metadata alongside it.
"""

from __future__ import annotations

import datetime as dt
import json
import uuid

from src.rag.vectorstore import get_cache_store

CACHE_SIMILARITY_THRESHOLD = 0.92


def get_cached_answer(query: str, category: str) -> dict | None:
    store = get_cache_store()
    results = store.similarity_search_with_relevance_scores(
        query, k=1, filter={"category": category}
    )
    if not results:
        return None
    doc, score = results[0]
    if score < CACHE_SIMILARITY_THRESHOLD:
        return None
    return {
        "answer": doc.metadata["answer"],
        "sources": json.loads(doc.metadata["sources"]),
        "confident": True,
    }


def store_answer(query: str, category: str, answer: str, sources: list[str]) -> None:
    store = get_cache_store()
    store.add_texts(
        texts=[query],
        metadatas=[
            {
                "category": category,
                "answer": answer,
                "sources": json.dumps(sources),
                "created_at": dt.datetime.now(dt.UTC).isoformat(),
            }
        ],
        ids=[str(uuid.uuid4())],
    )


def clear_cache(category: str) -> None:
    """Wipe all cached answers for `category`. Cache entries never expire and are
    keyed by query-embedding similarity, not by which KB article produced them, so
    there's no way to selectively invalidate just the entries a specific article
    edit made stale — re-ingesting a changed article (even via `--clear-existing`,
    which only touches the KB collection) otherwise leaves old cached answers/
    citations being served indefinitely for any question that embeds close enough
    to a previously-cached one. Called from ingest_directory's clear_existing path."""
    store = get_cache_store()
    store._collection.delete(where={"category": category})
