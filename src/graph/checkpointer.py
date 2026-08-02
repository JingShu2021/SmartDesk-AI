"""LangGraph SqliteSaver checkpointing, sharing the app's SQLite store.

Persisting graph state here (rather than a second database) is what lets
LangGraph's interrupt()/resume flow survive Streamlit's
per-message reruns: the same thread_id resumes from its last checkpoint.
"""

from __future__ import annotations

from functools import lru_cache

from langgraph.checkpoint.sqlite import SqliteSaver

from src.db import get_connection


@lru_cache
def get_checkpointer() -> SqliteSaver:
    conn = get_connection()
    saver = SqliteSaver(conn)
    saver.setup()
    return saver
