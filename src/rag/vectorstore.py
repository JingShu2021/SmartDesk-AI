"""Shared Chroma vector store access.

One collection holds all KB articles; retrieval is scoped by `category`
metadata (IT/HR) rather than separate collections —
Chroma's metadata filtering already gives the router the scoping it needs
without operating multiple collections.
"""

from __future__ import annotations

import os
from functools import lru_cache

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")

import chromadb
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings

from src.config import get_settings

KB_COLLECTION = "kb_articles"
CACHE_COLLECTION = "semantic_cache"

def _client_settings() -> chromadb.config.Settings:
    """A *fresh* Settings object per call — deliberately not a shared module-level
    constant, and deliberately setting `is_persistent=True` explicitly.

    chromadb's SharedSystemClient caches System instances in a class-level
    dict keyed by an identifier derived from `settings.persist_directory` —
    but only when `settings.is_persistent` is True; otherwise the identifier
    collapses to the literal string "ephemeral" for every call, regardless of
    persist_directory. langchain_chroma only sets `is_persistent=True`
    automatically when *no* `client_settings` is passed in; since we pass one
    (to disable telemetry), we must set it ourselves — omitting it was
    observed to make every Chroma store in a process share one "ephemeral"
    system, silently leaking data across different persist_directory values.
    Telemetry is disabled here too — this app may hold HR-sensitive context in
    memory, so outbound telemetry defaults off rather than relying on
    Chroma's own opt-out default.
    """
    return chromadb.config.Settings(anonymized_telemetry=False, is_persistent=True)


# Chroma defaults new collections to L2 distance. langchain_chroma's
# similarity_search_with_relevance_scores() converts distance -> relevance via
# `1 - distance`, which is only a valid [0,1] mapping for *cosine* distance —
# under L2 it can (and does) produce out-of-range/negative "relevance" scores,
# which would silently miscalibrate retriever.py's SIMILARITY_THRESHOLD
# confidence gate. Explicitly requesting cosine space keeps that gate meaningful.
_COSINE_SPACE = {"hnsw:space": "cosine"}


@lru_cache
def get_embeddings() -> OpenAIEmbeddings:
    settings = get_settings()
    return OpenAIEmbeddings(model="text-embedding-3-small", api_key=settings.openai_api_key)


@lru_cache
def get_kb_store() -> Chroma:
    settings = get_settings()
    return Chroma(
        collection_name=KB_COLLECTION,
        embedding_function=get_embeddings(),
        persist_directory=settings.chroma_persist_dir,
        client_settings=_client_settings(),
        collection_metadata=_COSINE_SPACE,
    )


@lru_cache
def get_cache_store() -> Chroma:
    settings = get_settings()
    return Chroma(
        collection_name=CACHE_COLLECTION,
        embedding_function=get_embeddings(),
        persist_directory=settings.chroma_persist_dir,
        client_settings=_client_settings(),
        collection_metadata=_COSINE_SPACE,
    )
