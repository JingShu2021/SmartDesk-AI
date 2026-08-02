"""Unit tests for src/tickets."""

from __future__ import annotations

from unittest.mock import patch

from src.tickets import jira_client, service


class TestBuildTicketDraft:
    def test_valid_priority_kept(self):
        draft = service.build_ticket_draft("a@example.com", "IT", "s", "d", priority="High")
        assert draft["priority"] == "High"

    def test_invalid_priority_defaults_to_medium(self):
        draft = service.build_ticket_draft("a@example.com", "IT", "s", "d", priority="Urgent!!")
        assert draft["priority"] == "Medium"

    def test_summary_newlines_collapsed(self):
        """Jira's `summary` field rejects newline characters (real bug: an
        auto-derived summary taken verbatim from a multi-line employee message
        got rejected by the Jira API with 'summary is invalid because it
        contains newline characters')."""
        draft = service.build_ticket_draft(
            "a@example.com", "IT", "line one\nline two\n\nline three", "d"
        )
        assert "\n" not in draft["summary"]
        assert draft["summary"] == "line one line two line three"

    def test_description_newlines_preserved(self):
        draft = service.build_ticket_draft("a@example.com", "IT", "s", "line one\nline two")
        assert draft["description"] == "line one\nline two"

    def test_fields_are_stripped(self):
        draft = service.build_ticket_draft("a@example.com", "IT", "  s  ", "  d  ")
        assert draft["summary"] == "s"
        assert draft["description"] == "d"


class TestRenderConfirmationSummary:
    def test_includes_all_fields(self):
        draft = service.build_ticket_draft("a@example.com", "HR", "Benefits Q", "detail", "Low")
        text = service.render_confirmation_summary(draft)
        assert "HR" in text
        assert "Benefits Q" in text
        assert "detail" in text
        assert "Low" in text


class TestSubmitTicket:
    def test_success_returns_key_and_message(self):
        draft = service.build_ticket_draft("a@example.com", "IT", "s", "d")
        with patch("src.tickets.jira_client.create_ticket", return_value={"key": "SMARTDESK-1", "id": "1"}):
            ok, result, message = service.submit_ticket(draft)
        assert ok is True
        assert result["key"] == "SMARTDESK-1"
        assert "SMARTDESK-1" in message

    def test_failure_preserves_details_and_does_not_raise(self):
        draft = service.build_ticket_draft("a@example.com", "IT", "s", "d")
        with patch("src.tickets.jira_client.create_ticket", side_effect=ConnectionError("jira down")):
            ok, result, message = service.submit_ticket(draft)
        assert ok is False
        assert result is None
        assert "couldn't submit" in message.lower() or "try again" in message.lower()

    def test_submit_sanitizes_summary_even_for_a_pretainted_draft(self):
        """A draft carried forward across a retry (preserved in graph state after
        a prior failure) skips build_ticket_draft entirely, so submit_ticket must
        sanitize the summary itself too — regression test for a real bug where a
        stale multi-line-summary draft kept failing Jira's validation on every
        retry even after build_ticket_draft was fixed."""
        tainted_draft = {
            "requester_email": "a@example.com",
            "category": "IT",
            "summary": "line one\nline two",  # bypassed build_ticket_draft's own sanitization
            "description": "d",
            "priority": "Medium",
        }
        with patch("src.tickets.jira_client.create_ticket", return_value={"key": "SMARTDESK-1", "id": "1"}) as mock_create:
            ok, _result, _message = service.submit_ticket(tainted_draft)
        assert ok is True
        assert "\n" not in mock_create.call_args.kwargs["summary"]


class TestGetTicketStatus:
    def test_owned_ticket_returns_status(self):
        with patch(
            "src.tickets.jira_client.get_ticket",
            return_value={
                "jira_key": "SMARTDESK-1",
                "requester_email": "a@example.com",
                "summary": "s",
                "status": "Open",
                "created_at": "x",
                "updated_at": "y",
            },
        ):
            ticket, message = service.get_ticket_status("SMARTDESK-1", "a@example.com")
        assert ticket is not None
        assert "Open" in message

    def test_ticket_owned_by_someone_else_is_hidden(self):
        with patch(
            "src.tickets.jira_client.get_ticket",
            return_value={
                "jira_key": "SMARTDESK-1",
                "requester_email": "someone.else@example.com",
                "summary": "secret",
                "status": "Open",
                "created_at": "x",
                "updated_at": "y",
            },
        ):
            ticket, message = service.get_ticket_status("SMARTDESK-1", "a@example.com")
        assert ticket is None
        assert "secret" not in message
        assert "couldn't find" in message.lower()

    def test_nonexistent_ticket(self):
        with patch("src.tickets.jira_client.get_ticket", return_value=None):
            ticket, message = service.get_ticket_status("SMARTDESK-404", "a@example.com")
        assert ticket is None
        assert "couldn't find" in message.lower()

    def test_jira_failure_does_not_raise(self):
        with patch("src.tickets.jira_client.get_ticket", side_effect=ConnectionError("down")):
            ticket, message = service.get_ticket_status("SMARTDESK-1", "a@example.com")
        assert ticket is None
        assert message


class TestListMyTickets:
    def test_empty_list_has_friendly_message(self):
        with patch("src.tickets.jira_client.list_tickets_for_requester", return_value=[]):
            tickets, message = service.list_my_tickets("a@example.com")
        assert tickets == []
        assert "don't have any" in message.lower()

    def test_nonempty_list_formats_each_ticket(self):
        with patch(
            "src.tickets.jira_client.list_tickets_for_requester",
            return_value=[
                {"jira_key": "SMARTDESK-1", "summary": "s1", "status": "Open"},
                {"jira_key": "SMARTDESK-2", "summary": "s2", "status": "Resolved"},
            ],
        ):
            tickets, message = service.list_my_tickets("a@example.com")
        assert len(tickets) == 2
        assert "SMARTDESK-1" in message
        assert "SMARTDESK-2" in message


class TestJiraClientFieldMapping:
    def test_create_ticket_sends_requester_email_in_custom_field(self):
        with patch("src.tickets.jira_client.Jira") as mock_jira_cls:
            mock_jira_cls.return_value.issue_create.return_value = {"key": "SMARTDESK-9", "id": "9"}
            result = jira_client.create_ticket("a@example.com", "IT", "s", "d", "Medium")

        assert result == {"key": "SMARTDESK-9", "id": "9"}
        sent_fields = mock_jira_cls.return_value.issue_create.call_args.kwargs["fields"]
        assert sent_fields["customfield_10050"] == "a@example.com"
        assert sent_fields["project"] == {"key": "SMARTDESK"}

    def test_get_ticket_returns_none_on_404(self):
        with patch("src.tickets.jira_client.Jira") as mock_jira_cls:
            mock_jira_cls.return_value.issue.side_effect = Exception("404 Client Error: Not Found")
            assert jira_client.get_ticket("SMARTDESK-404") is None

    def test_get_ticket_reraises_non_404_errors(self):
        with patch("src.tickets.jira_client.Jira") as mock_jira_cls:
            mock_jira_cls.return_value.issue.side_effect = Exception("500 Server Error")
            try:
                jira_client.get_ticket("SMARTDESK-1")
                assert False, "expected an exception to propagate"
            except Exception as exc:
                assert "500" in str(exc)
