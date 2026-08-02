"""Unit tests for src/audit."""

from __future__ import annotations

from src.audit.logger import get_audit_log, log_action
from src.memory import store as memory_store
from src.models.schemas import AuditAction


class TestAuditLogger:
    def test_log_action_is_retrievable(self):
        log_action("a@example.com", AuditAction.KB_ANSWER, target="VPN article", outcome="success")

        entries = get_audit_log("a@example.com")

        assert len(entries) == 1
        assert entries[0].requesting_email == "a@example.com"
        assert entries[0].action == AuditAction.KB_ANSWER
        assert entries[0].target == "VPN article"
        assert entries[0].outcome == "success"

    def test_get_audit_log_filters_by_requester(self):
        log_action("a@example.com", AuditAction.KB_ANSWER, target="x", outcome="success")
        log_action("b@example.com", AuditAction.TICKET_CREATED, target="HELPDESK-1", outcome="success")

        entries_a = get_audit_log("a@example.com")
        entries_b = get_audit_log("b@example.com")

        assert len(entries_a) == 1
        assert len(entries_b) == 1
        assert entries_a[0].requesting_email == "a@example.com"

    def test_get_audit_log_without_filter_returns_all(self):
        log_action("a@example.com", AuditAction.KB_ANSWER, target="x", outcome="success")
        log_action("b@example.com", AuditAction.TICKET_CREATED, target="y", outcome="success")

        assert len(get_audit_log()) == 2


class TestMemoryStore:
    def test_no_summary_initially(self):
        assert memory_store.get_summary("new@example.com") is None

    def test_update_then_get_round_trip(self):
        memory_store.update_summary("a@example.com", "asked about VPN reset")
        assert memory_store.get_summary("a@example.com") == "asked about VPN reset"

    def test_update_overwrites_not_appends(self):
        """update_summary replaces the stored summary; append-style accumulation
        is the caller's responsibility (see src/graph/nodes.py _remember)."""
        memory_store.update_summary("a@example.com", "first")
        memory_store.update_summary("a@example.com", "first\n- second")
        assert memory_store.get_summary("a@example.com") == "first\n- second"

    def test_summary_truncated_to_bounded_length(self):
        huge = "x" * 5000
        memory_store.update_summary("a@example.com", huge)
        stored = memory_store.get_summary("a@example.com")
        assert len(stored) <= memory_store._MAX_SUMMARY_CHARS

    def test_summaries_scoped_per_employee(self):
        memory_store.update_summary("a@example.com", "a's summary")
        memory_store.update_summary("b@example.com", "b's summary")
        assert memory_store.get_summary("a@example.com") == "a's summary"
        assert memory_store.get_summary("b@example.com") == "b's summary"
