"""Email identification + OTP verification.

No SSO/login system — the employee's identity is a self-reported email,
confirmed by proving they control the mailbox via a one-time code.
"""

from __future__ import annotations

import re
import smtplib
from email.mime.text import MIMEText

from src.config import get_settings
from src.identity import store

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")


def validate_email_format_and_domain(email: str) -> tuple[bool, str | None]:
    """Returns (is_valid, error_reason)."""
    email = (email or "").strip()
    if not _EMAIL_RE.match(email):
        return False, "That doesn't look like a valid email address."
    settings = get_settings()
    domain = email.split("@", 1)[1].lower()
    if domain != settings.org_email_domain.lower():
        return False, f"Please use your @{settings.org_email_domain} organisation email."
    return True, None


def _send_email(to_address: str, subject: str, body: str) -> None:
    settings = get_settings()
    if not settings.smtp_host:
        # No SMTP configured (e.g. local dev without credentials) — surface the
        # code via logs instead of silently failing, never over chat (would
        # defeat the point of proving mailbox ownership).
        print(f"[DEV MODE — no SMTP configured] Would send to {to_address}: {subject}\n{body}")
        return
    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = settings.smtp_from_address
    msg["To"] = to_address
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
        server.starttls()
        if settings.smtp_user:
            server.login(settings.smtp_user, settings.smtp_password)
        server.sendmail(settings.smtp_from_address, [to_address], msg.as_string())


def start_verification(email: str) -> tuple[bool, str]:
    """Validate + send an OTP. Returns (ok, message_for_employee).

    Idempotent per email: if a valid, unused code was already issued (e.g. this
    is being called again because the containing graph node re-executed on
    `interrupt()` resume — see src/graph/nodes.py), it does NOT issue/send a
    second code, which would invalidate the one the employee is about to type.
    """
    is_valid, reason = validate_email_format_and_domain(email)
    if not is_valid:
        return False, reason

    if store.has_valid_pending_code(email):
        return True, f"I've already sent a verification code to {email}. What's the code?"

    allowed, rate_limit_message = store.check_rate_limit(email)
    if not allowed:
        return False, rate_limit_message

    code = store.issue_code(email)
    _send_email(
        email,
        subject="Your SmartDesk AI verification code",
        body=(
            f"Your one-time verification code is {code}. It expires in "
            f"{get_settings().otp_expiry_minutes} minutes and can only be used once."
        ),
    )
    return True, f"I've sent a verification code to {email}. What's the code?"


def confirm_verification(email: str, submitted_code: str) -> tuple[bool, str, str]:
    """Returns (verified, message_for_employee, outcome) where outcome is one of
    "ok"/"wrong"/"expired"/"no_pending_code" (src.identity.store.check_code) — callers use
    it to decide whether a retry can possibly succeed (only "wrong" can; "expired" and
    "no_pending_code" mean no submitted guess will ever validate against this code)."""
    outcome = store.check_code(email, submitted_code)
    if outcome == "ok":
        return True, "Thanks, you're verified for this conversation.", outcome
    if outcome == "expired":
        return False, "That code has expired. Would you like me to send a new one?", outcome
    if outcome == "no_pending_code":
        return False, "I don't have a pending code for that email. Want me to send a new one?", outcome
    return False, "That code doesn't match. Please double-check and try again.", outcome
