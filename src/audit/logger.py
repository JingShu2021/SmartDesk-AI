"""Append-only audit log.

Every action the agent takes on behalf of an employee is recorded here:
timestamp, requesting email, action, target, outcome. Rows are never updated
or deleted by application code.
"""

from __future__ import annotations

from datetime import UTC, datetime

from src.db import get_connection
from src.models.schemas import AuditAction, AuditLogEntry


def log_action(
    requesting_email: str,
    action: AuditAction,
    target: str,
    outcome: str,
) -> AuditLogEntry:
    """Write one immutable audit row and return it."""
    entry = AuditLogEntry(
        timestamp=datetime.now(UTC),
        requesting_email=requesting_email,
        action=action,
        target=target,
        outcome=outcome,
    )
    conn = get_connection()
    conn.execute(
        "INSERT INTO audit_log (timestamp, requesting_email, action, target, outcome) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            entry.timestamp.isoformat(),
            entry.requesting_email,
            entry.action.value,
            entry.target,
            entry.outcome,
        ),
    )
    conn.commit()
    return entry


def get_audit_log(requesting_email: str | None = None) -> list[AuditLogEntry]:
    """Read audit rows, optionally filtered by requester — used for compliance review, never
    exposed directly to employees in the chat UI."""
    conn = get_connection()
    if requesting_email:
        rows = conn.execute(
            "SELECT * FROM audit_log WHERE requesting_email = ? ORDER BY id", (requesting_email,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM audit_log ORDER BY id").fetchall()
    return [
        AuditLogEntry(
            timestamp=datetime.fromisoformat(row["timestamp"]),
            requesting_email=row["requesting_email"],
            action=AuditAction(row["action"]),
            target=row["target"],
            outcome=row["outcome"],
        )
        for row in rows
    ]
