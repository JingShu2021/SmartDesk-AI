"""SQLite-backed OTP storage: generate/hash/expire/rate-limit.

Codes are stored only as a hash, never in plaintext.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from src.config import get_settings
from src.db import get_connection


def _hash_code(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def issue_code(email: str) -> str:
    """Generate + store a fresh 6-digit code for `email`. Returns the plaintext
    code so the caller can send it — it is never persisted in plaintext."""
    settings = get_settings()
    code = f"{secrets.randbelow(1_000_000):06d}"
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.otp_expiry_minutes)

    conn = get_connection()
    conn.execute(
        "INSERT INTO verification_codes (email, code_hash, created_at, expires_at, used, "
        "attempt_count) VALUES (?, ?, ?, ?, 0, 0)",
        (email, _hash_code(code), now.isoformat(), expires_at.isoformat()),
    )
    conn.commit()
    return code


def has_valid_pending_code(email: str) -> bool:
    """True if the latest code for `email` is unused and not yet expired.

    Used to make `verification.start_verification` idempotent across
    LangGraph node re-executions on `interrupt()` resume (a node re-runs from
    its top on every resume — see src/graph/nodes.py identity_verification_node
    — so without this check, a second pass through the node would issue a
    *second* OTP and invalidate the one already sent before the employee
    could submit it).
    """
    conn = get_connection()
    row = conn.execute(
        "SELECT expires_at, used FROM verification_codes WHERE email = ? "
        "ORDER BY id DESC LIMIT 1",
        (email,),
    ).fetchone()
    if row is None or row["used"]:
        return False
    return datetime.now(UTC) <= datetime.fromisoformat(row["expires_at"])


def check_rate_limit(email: str) -> tuple[bool, str | None]:
    """Rate limiting: at most `otp_max_attempts_per_hour` codes issued per email
    per rolling hour."""
    settings = get_settings()
    since = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    conn = get_connection()
    (count,) = conn.execute(
        "SELECT COUNT(*) FROM verification_codes WHERE email = ? AND created_at >= ?",
        (email, since),
    ).fetchone()
    if count >= settings.otp_max_attempts_per_hour:
        return False, "Too many verification attempts for that email. Please try again later."
    return True, None


def check_code(email: str, submitted_code: str) -> str:
    """Returns one of: "ok", "expired", "wrong", "no_pending_code". On "ok", marks the
    code used."""
    conn = get_connection()
    row = conn.execute(
        "SELECT id, code_hash, expires_at, used FROM verification_codes "
        "WHERE email = ? ORDER BY id DESC LIMIT 1",
        (email,),
    ).fetchone()
    if row is None or row["used"]:
        return "no_pending_code"

    conn.execute(
        "UPDATE verification_codes SET attempt_count = attempt_count + 1 WHERE id = ?",
        (row["id"],),
    )
    conn.commit()

    expires_at = datetime.fromisoformat(row["expires_at"])
    if datetime.now(UTC) > expires_at:
        return "expired"

    if _hash_code(submitted_code) != row["code_hash"]:
        return "wrong"

    conn.execute("UPDATE verification_codes SET used = 1 WHERE id = ?", (row["id"],))
    conn.commit()
    return "ok"
