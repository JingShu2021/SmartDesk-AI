"""Shared LangGraph state schema for the SmartDesk AI graph."""

from __future__ import annotations

from typing import Any, TypedDict


class GraphState(TypedDict, total=False):
    # Conversation
    messages: list[dict[str, str]]  # [{"role": "user"|"assistant", "content": str}]
    employee_email: str | None
    verified: bool

    # Router
    intent: str | None  # "kb_query" | "ticket_creation" | "ticket_status"
    category: str | None  # "IT" | "HR" — drives which specialized agent/retrieval scope is used

    # KB query (US1)
    answer: str | None
    sources: list[str]
    confident: bool | None

    # Identity verification (US2)
    pending_verification_email: str | None
    verification_message: str | None

    # Ticket creation (US2)
    ticket_draft: dict[str, Any] | None
    ticket_confirmed: bool | None
    ticket_result: dict[str, Any] | None
    ticket_revision_count: int  # bounds LLM-regeneration rounds when the employee requests edits
    # Captured once, at the moment the employee's issue/request is first known (router_node's
    # direct ticket_creation classification, or kb_agent_node's low-confidence hand-off) — NOT
    # re-derived from `messages` later. `messages` only advances on a fresh (non-resume) graph
    # invocation (see app.py); a mid-verification bail-out-and-retry (e.g. a malformed email,
    # or a wrong OTP code) forces the *next* reply through a fresh invoke, whose tail becomes
    # that housekeeping reply (the email address, the OTP code) rather than the original issue.
    # ticket_creation_node building its draft from "the last user message" at that point would
    # draft a ticket about the email address/OTP code instead of the real issue.
    ticket_context: str | None

    # Ticket status (US3)
    ticket_status_query: str | None
    ticket_status_result: dict[str, Any] | list[dict[str, Any]] | None

    # Cross-session memory, loaded only after `employee_email` re-verifies
    memory_summary: str | None

    # Final response surfaced to the UI
    response: str | None
