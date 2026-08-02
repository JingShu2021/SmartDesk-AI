"""Cross-session memory summaries:

Stores a short rolling summary per employee — not raw transcripts, to limit
retained PII — keyed by their OTP-verified email.
Only ever loaded after that same email re-verifies in a new conversation, 
never merely because it was typed.
"""

from __future__ import annotations

from datetime import UTC, datetime

from src.db import get_connection

_MAX_SUMMARY_CHARS = 2000


def get_summary(employee_email: str) -> str | None:
    """Only call this after `employee_email` has been OTP-verified for the
    current conversation (see src/graph/nodes.py identity_verification_node)."""
    conn = get_connection()
    row = conn.execute(
        "SELECT summary FROM memory_summaries WHERE employee_email = ?", (employee_email,)
    ).fetchone()
    return row["summary"] if row else None


def update_summary(employee_email: str, summary: str) -> None:
    """Replace the stored rolling summary for `employee_email`, truncated to a
    bounded length so this never grows into a full transcript archive."""
    truncated = summary[-_MAX_SUMMARY_CHARS:]
    conn = get_connection()
    conn.execute(
        "INSERT INTO memory_summaries (employee_email, summary, updated_at) VALUES (?, ?, ?) "
        "ON CONFLICT(employee_email) DO UPDATE SET summary = excluded.summary, "
        "updated_at = excluded.updated_at",
        (employee_email, truncated, datetime.now(UTC).isoformat()),
    )
    conn.commit()
