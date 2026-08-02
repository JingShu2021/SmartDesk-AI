"""Integration test for User Story 3 (Ticket Status Check):
verify identity, look up a specific ticket, list all of one's tickets,
and confirm the ownership check refuses to disclose another employee's ticket.
Jira and SMTP are mocked; no live credentials are available in this environment.
"""

from __future__ import annotations

import re
from unittest.mock import MagicMock, patch

from langgraph.types import Command


def _build_app():
    from src.graph.checkpointer import get_checkpointer
    from src.graph.graph import build_graph

    return build_graph().compile(checkpointer=get_checkpointer())


def _verify_identity(app, config, mock_send_email_list, email="jane.doe@example.com"):
    """Drives the shared identity_gate to completion, returning nothing — caller's
    next .invoke()/Command(resume=...) continues into the now-verified action."""
    app.invoke(Command(resume=email), config=config)
    body = mock_send_email_list[-1]
    code = re.search(r"\b(\d{6})\b", body).group(1)
    app.invoke(Command(resume=code), config=config)


def test_ticket_status_lookup_for_own_ticket():
    fake_router_decision = MagicMock(intent="ticket_status", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us3-1"}}
    sent_emails: list[str] = []

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.identity.verification._send_email", side_effect=lambda to, subject, body: sent_emails.append(body)),
        patch("src.tickets.jira_client.get_ticket") as mock_get_ticket,
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_get_ticket.return_value = {
            "jira_key": "SMARTDESK-42",
            "requester_email": "jane.doe@example.com",
            "summary": "VPN broken",
            "status": "In Progress",
            "created_at": "2026-07-01T00:00:00Z",
            "updated_at": "2026-07-09T00:00:00Z",
        }

        app = _build_app()
        app.invoke(
            {
                "messages": [{"role": "user", "content": "what's the status of SMARTDESK-42?"}],
                "employee_email": None,
                "verified": False,
            },
            config=config,
        )
        _verify_identity(app, config, sent_emails)
        # Resuming after verification lands directly on ticket_status (no further
        # interrupt in that node), so the graph completes immediately.
        state = app.get_state(config)

    assert not (state.tasks and state.tasks[0].interrupts)
    assert state.values["verified"] is True
    assert "SMARTDESK-42" in state.values["response"]
    assert "In Progress" in state.values["response"]
    mock_get_ticket.assert_called_once_with("SMARTDESK-42")


def test_ticket_status_does_not_disclose_another_employees_ticket():
    fake_router_decision = MagicMock(intent="ticket_status", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us3-2"}}
    sent_emails: list[str] = []

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.identity.verification._send_email", side_effect=lambda to, subject, body: sent_emails.append(body)),
        patch("src.tickets.jira_client.get_ticket") as mock_get_ticket,
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        # Ticket exists, but belongs to a DIFFERENT employee.
        mock_get_ticket.return_value = {
            "jira_key": "SMARTDESK-99",
            "requester_email": "someone.else@example.com",
            "summary": "Payroll question",
            "status": "Open",
            "created_at": "2026-07-01T00:00:00Z",
            "updated_at": "2026-07-01T00:00:00Z",
        }

        app = _build_app()
        app.invoke(
            {
                "messages": [{"role": "user", "content": "status of SMARTDESK-99 please"}],
                "employee_email": None,
                "verified": False,
            },
            config=config,
        )
        _verify_identity(app, config, sent_emails, email="jane.doe@example.com")
        state = app.get_state(config)

    # Respond as if the ticket doesn't exist — the ticket
    # key the employee already typed may appear back in the message, but none of the
    # *other* employee's ticket content (status, summary) may ever be disclosed.
    response = state.values["response"]
    assert "Payroll question" not in response
    assert "Open" not in response
    assert "someone.else@example.com" not in response
    assert "couldn't find" in response.lower()


def test_list_my_tickets():
    fake_router_decision = MagicMock(intent="ticket_status", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us3-3"}}
    sent_emails: list[str] = []

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.identity.verification._send_email", side_effect=lambda to, subject, body: sent_emails.append(body)),
        patch("src.tickets.jira_client.list_tickets_for_requester") as mock_list,
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_list.return_value = [
            {
                "jira_key": "SMARTDESK-1",
                "requester_email": "jane.doe@example.com",
                "summary": "Laptop request",
                "status": "Resolved",
                "created_at": "x",
                "updated_at": "y",
            },
            {
                "jira_key": "SMARTDESK-2",
                "requester_email": "jane.doe@example.com",
                "summary": "Benefits question",
                "status": "Open",
                "created_at": "x",
                "updated_at": "y",
            },
        ]

        app = _build_app()
        app.invoke(
            {
                "messages": [{"role": "user", "content": "what's the status of my tickets?"}],
                "employee_email": None,
                "verified": False,
            },
            config=config,
        )
        _verify_identity(app, config, sent_emails)
        state = app.get_state(config)

    response = state.values["response"]
    assert "SMARTDESK-1" in response
    assert "SMARTDESK-2" in response
    mock_list.assert_called_once_with("jane.doe@example.com")


def test_ticket_status_nonexistent_ticket():
    fake_router_decision = MagicMock(intent="ticket_status", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us3-4"}}
    sent_emails: list[str] = []

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.identity.verification._send_email", side_effect=lambda to, subject, body: sent_emails.append(body)),
        patch("src.tickets.jira_client.get_ticket", return_value=None),
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )

        app = _build_app()
        app.invoke(
            {
                "messages": [{"role": "user", "content": "status of SMARTDESK-404?"}],
                "employee_email": None,
                "verified": False,
            },
            config=config,
        )
        _verify_identity(app, config, sent_emails)
        state = app.get_state(config)

    assert "couldn't find" in state.values["response"].lower()
