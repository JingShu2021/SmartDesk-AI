"""Ticket-creation and ticket-status service logic.

Keeps Jira wire-format details out of the graph nodes: gathers/validates
fields, and enforces the ownership check before any status data is returned.
"""

from __future__ import annotations

import logging
from typing import Literal

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from src.config import get_settings
from src.llm_utils import invoke_with_retry
from src.tickets import jira_client

logger = logging.getLogger(__name__)

_VALID_PRIORITIES = {"Low", "Medium", "High"}


class TicketDraftFields(BaseModel):
    summary: str = Field(
        description="A concise, single-line ticket title (ideally under 80 characters) "
        "summarizing the issue or request — suitable as a Jira issue summary. Never just the "
        "employee's raw message copy-pasted verbatim."
    )
    description: str = Field(
        description="A clear description of the issue or request, in full sentences, based "
        "only on information the employee actually provided. Never invent specifics (an error "
        "message, device model, date, etc.) that weren't mentioned."
    )
    priority: Literal["Low", "Medium", "High"] = Field(
        description="Low: minor inconvenience, no work impact. Medium: inconvenient but "
        "workable — use this if unclear. High: blocking the employee's work."
    )


_TICKET_DRAFT_SYSTEM_PROMPT = """You are drafting an internal IT/HR support ticket on behalf of
an employee, based on what they told a help desk assistant. Write a proper ticket summary and
description — do not just copy the employee's message verbatim into both fields. Only use
information the employee actually provided; never invent details that weren't mentioned."""


def generate_ticket_draft_fields(
    context: str,
    category: str,
    previous_draft: dict | None = None,
    feedback: str | None = None,
) -> TicketDraftFields:
    """Uses an LLM to turn the employee's issue description into a proper ticket
    summary/description/priority, rather than reusing the raw message verbatim as both
    fields. When `previous_draft` and `feedback` are both given, revises that
    draft according to the feedback instead of drafting from scratch — used when the
    employee declines a confirmation with an actual change request (e.g. "no, it's about
    my mouse, not my keyboard") rather than a bare "no."

    May raise `LLMUnavailableError` (src.llm_utils) after retries are exhausted; callers
    must handle degrading gracefully since ticket creation must still work
    even when this enhancement can't run.
    """
    settings = get_settings()
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0, api_key=settings.openai_api_key)
    structured_llm = llm.with_structured_output(TicketDraftFields)

    if previous_draft is not None and feedback:
        prompt = (
            f"{_TICKET_DRAFT_SYSTEM_PROMPT}\n\nCategory: {category}\n\n"
            f"Previous draft:\nSummary: {previous_draft['summary']}\n"
            f"Description: {previous_draft['description']}\n"
            f"Priority: {previous_draft['priority']}\n\n"
            f"The employee asked for this change: {feedback}\n\n"
            f"Write the revised draft, keeping anything the employee didn't ask to change."
        )
    else:
        prompt = f"{_TICKET_DRAFT_SYSTEM_PROMPT}\n\nCategory: {category}\n\nEmployee's message: {context}"

    return invoke_with_retry(structured_llm, prompt)


def build_ticket_draft(
    requester_email: str,
    category: str,
    summary: str,
    description: str,
    priority: str = "Medium",
) -> dict:
    """Gathers the fields needed before presenting a confirmation summary."""
    if priority not in _VALID_PRIORITIES:
        priority = "Medium"
    return {
        "requester_email": requester_email,
        "category": category,
        # Jira's `summary` field must be single-line plain text — collapse any
        # newlines/internal whitespace runs (e.g. from a multi-line employee
        # question used verbatim as the summary) rather than just stripping
        # the ends. `description` is allowed to keep its original line breaks.
        "summary": " ".join(summary.split()),
        "description": description.strip(),
        "priority": priority,
    }


def render_confirmation_summary(draft: dict) -> str:
    """Human-readable summary shown before submission."""
    return (
        f"Here's what I'll submit:\n"
        f"- Category: {draft['category']}\n"
        f"- Summary: {draft['summary']}\n"
        f"- Description: {draft['description']}\n"
        f"- Priority: {draft['priority']}\n\n"
        f"Shall I go ahead and create this ticket?"
    )


def submit_ticket(draft: dict) -> tuple[bool, dict | None, str]:
    """FR-010, FR-011, FR-013. Returns (ok, ticket_result, message_for_employee)."""
    try:
        result = jira_client.create_ticket(
            requester_email=draft["requester_email"],
            category=draft["category"],
            # Re-sanitize defensively here, not just in build_ticket_draft: a
            # draft preserved across a retry (state["ticket_draft"] carried
            # forward after a prior failed submission — see
            # src/graph/nodes.py ticket_creation_node) skips build_ticket_draft
            # entirely on retry, so a draft built before this newline fix
            # existed would otherwise keep failing the same way forever.
            summary=" ".join(draft["summary"].split()),
            description=draft["description"],
            priority=draft["priority"],
        )
    except Exception:  # noqa: BLE001 — any Jira/network failure must be caught here
        logger.exception("Ticket creation failed for draft: %s", draft)
        return (
            False,
            None,
            "I couldn't submit that ticket right now (the ticketing system may be "
            "unavailable). I've kept your details so you don't have to repeat them — "
            "want me to try again?",
        )
    return (
        True,
        result,
        f"Done — I've created ticket {result['key']}. You can ask me for its status any time.",
    )


def get_ticket_status(jira_key: str, requester_email: str) -> tuple[dict | None, str]:
    """FR-014, FR-015. Ownership-checked single-ticket lookup.

    Returns (ticket_or_None, message_for_employee). Deliberately responds
    identically whether the ticket doesn't exist or belongs to someone else —
    never confirms another employee's ticket exists (contracts/jira-ticketing.md).
    """
    try:
        ticket = jira_client.get_ticket(jira_key)
    except Exception:  # noqa: BLE001
        logger.exception("Ticket status lookup failed for key: %s", jira_key)
        return None, "I couldn't reach the ticketing system right now. Please try again shortly."

    if ticket is None or ticket["requester_email"] != requester_email:
        return None, f"I couldn't find a ticket {jira_key} associated with your account."

    return (
        ticket,
        f"{ticket['jira_key']} ({ticket['summary']}): {ticket['status']}, "
        f"last updated {ticket['updated_at']}.",
    )


def list_my_tickets(requester_email: str) -> tuple[list[dict], str]:
    """FR-014. 'List my tickets' — server-side JQL filtering means every result already
    belongs to `requester_email` (research.md §3)."""
    try:
        tickets = jira_client.list_tickets_for_requester(requester_email)
    except Exception:  # noqa: BLE001
        logger.exception("Ticket list lookup failed for requester: %s", requester_email)
        return [], "I couldn't reach the ticketing system right now. Please try again shortly."

    if not tickets:
        return [], "You don't have any tickets on file."

    lines = [f"- {t['jira_key']} ({t['summary']}): {t['status']}" for t in tickets]
    return tickets, "Here are your tickets:\n" + "\n".join(lines)
