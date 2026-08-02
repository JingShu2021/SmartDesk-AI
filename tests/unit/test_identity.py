"""Unit tests for src/identity. SQLite isolation is handled by
the autouse fixture in tests/conftest.py."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from src.identity import store, verification


class TestEmailValidation:
    def test_valid_org_email_accepted(self):
        ok, reason = verification.validate_email_format_and_domain("jane.doe@example.com")
        assert ok is True
        assert reason is None

    def test_malformed_email_rejected(self):
        ok, reason = verification.validate_email_format_and_domain("not-an-email")
        assert ok is False
        assert reason is not None

    def test_empty_email_rejected(self):
        ok, _reason = verification.validate_email_format_and_domain("")
        assert ok is False

    def test_off_domain_email_rejected(self):
        ok, reason = verification.validate_email_format_and_domain("jane@othercorp.com")
        assert ok is False
        assert "example.com" in reason

    def test_domain_check_is_case_insensitive(self):
        ok, _reason = verification.validate_email_format_and_domain("jane@EXAMPLE.COM")
        assert ok is True


class TestOtpStore:
    def test_correct_code_verifies_and_is_single_use(self):
        code = store.issue_code("a@example.com")
        assert store.check_code("a@example.com", code) == "ok"
        assert store.check_code("a@example.com", code) == "no_pending_code"

    def test_wrong_code_rejected_without_consuming_the_real_one(self):
        code = store.issue_code("b@example.com")
        assert store.check_code("b@example.com", "000000") == "wrong"
        assert store.check_code("b@example.com", code) == "ok"

    def test_no_pending_code_for_unknown_email(self):
        assert store.check_code("nobody@example.com", "123456") == "no_pending_code"

    def test_expired_code_rejected(self):
        code = store.issue_code("c@example.com")
        conn = store.get_connection()
        conn.execute(
            "UPDATE verification_codes SET expires_at = ? WHERE email = ?",
            ((datetime.now(UTC) - timedelta(seconds=1)).isoformat(), "c@example.com"),
        )
        conn.commit()
        assert store.check_code("c@example.com", code) == "expired"

    def test_has_valid_pending_code(self):
        assert store.has_valid_pending_code("d@example.com") is False
        store.issue_code("d@example.com")
        assert store.has_valid_pending_code("d@example.com") is True

    def test_rate_limit_blocks_after_max_attempts_per_hour(self, monkeypatch):
        import src.config as config_module

        monkeypatch.setenv("OTP_MAX_ATTEMPTS_PER_HOUR", "2")
        config_module.get_settings.cache_clear()

        assert store.check_rate_limit("e@example.com")[0] is True
        store.issue_code("e@example.com")
        assert store.check_rate_limit("e@example.com")[0] is True
        store.issue_code("e@example.com")
        allowed, message = store.check_rate_limit("e@example.com")
        assert allowed is False
        assert message


class TestStartVerificationIdempotency:
    def test_does_not_reissue_while_a_valid_code_is_pending(self, monkeypatch):
        """Guards the fix described in src/identity/verification.py: a LangGraph node
        re-executing on interrupt() resume must not get a second, invalidating code."""
        sent = []
        monkeypatch.setattr(
            verification, "_send_email", lambda to, subject, body: sent.append(body)
        )

        ok1, _ = verification.start_verification("f@example.com")
        ok2, _ = verification.start_verification("f@example.com")

        assert ok1 is True
        assert ok2 is True
        assert len(sent) == 1  # second call did not send a new code
