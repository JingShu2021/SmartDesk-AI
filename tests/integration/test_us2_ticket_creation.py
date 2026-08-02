"""Integration test for User Story 2 (Ticket Creation):
a low-confidence KB question -> OTP verification -> confirmation
-> Jira ticket, driven entirely through interrupt()/Command(resume=...) turns,
matching how app.py actually drives the graph. OpenAI, SMTP, and Jira are all
mocked since no live credentials are available in this environment.
"""

from __future__ import annotations

import re
from unittest.mock import MagicMock, patch

import pytest
from langgraph.types import Command


@pytest.fixture
def compiled_app():
    """SQLite/Chroma isolation and cache-clearing is handled globally by the
    autouse fixture in tests/conftest.py."""
    from src.graph.checkpointer import get_checkpointer
    from src.graph.graph import build_graph

    yield build_graph().compile(checkpointer=get_checkpointer())


def _naive_ticket_draft_fields(context, category, previous_draft=None, feedback=None):
    """Stand-in for ticket_service.generate_ticket_draft_fields that doesn't hit a real
    LLM: mimics the pre-LLM naive-truncation shape for tests that only care that a draft
    reflects the underlying conversation content, not the specific wording an LLM would
    produce. `previous_draft`/`feedback` mirror the real function's revision-mode
    signature so tests exercising the revision path can pass a MagicMock/SimpleNamespace
    result through unchanged."""
    if previous_draft is not None and feedback:
        summary = previous_draft["summary"]
        description = f"{previous_draft['description']} (Updated: {feedback})"
        priority = previous_draft["priority"]
    else:
        summary = context if len(context) <= 80 else context[:77] + "..."
        description = context
        priority = "Medium"
    return MagicMock(summary=summary, description=description, priority=priority)


def test_short_typo_confirmations_are_recognized_as_affirmative():
    """Regression test for a real bug found in live testing: "ye" (a typo for "yes")
    wasn't a substring of any _AFFIRMATIVE_PHRASES entry ("yes", "yep", "yeah", ...),
    so it fell through as "not affirmative" and got treated as revision feedback
    instead — triggering a pointless LLM "regeneration" that just slightly reworded
    the same draft rather than submitting it. Also confirms the fix doesn't
    over-correct: "not yet" contains "ye" as a substring of "yet" and must still be
    recognized as a decline, not misread as affirmative."""
    from src.graph.nodes import _looks_affirmative

    for typo in ("ye", "Ye", "y", "Y", "ya", "yea", "yup", "aye", "ye.", "ye!"):
        assert _looks_affirmative(typo), f"{typo!r} should be recognized as affirmative"

    for decline in ("no", "not yet", "no, wait", "nope"):
        assert not _looks_affirmative(decline), f"{decline!r} should NOT be recognized as affirmative"


def test_full_ticket_creation_flow_via_interrupts(compiled_app):
    fake_router_decision = MagicMock(intent="ticket_creation", category="IT", spans_multiple_topics=False)
    sent_emails: list[str] = []

    def fake_send_email(to_address, subject, body):
        sent_emails.append(body)

    config = {"configurable": {"thread_id": "test-us2-1"}}

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.identity.verification._send_email", side_effect=fake_send_email),
        patch("src.tickets.jira_client.create_ticket") as mock_create_ticket,
        patch("src.graph.nodes.ticket_service.generate_ticket_draft_fields", side_effect=_naive_ticket_draft_fields),
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_create_ticket.return_value = {"key": "SMARTDESK-7", "id": "10007"}

        # Turn 1: employee reports an issue -> router sends straight to ticket_creation
        # -> identity_gate pauses asking for email.
        result = compiled_app.invoke(
            {
                "messages": [{"role": "user", "content": "My monitor won't turn on"}],
                "employee_email": None,
                "verified": False,
            },
            config=config,
        )
        state = compiled_app.get_state(config)
        assert state.tasks and state.tasks[0].interrupts  # paused
        prompt = state.tasks[0].interrupts[0].value["prompt"]
        assert "email" in prompt.lower()

        # Turn 2: provide email -> pauses asking for the OTP code.
        result = compiled_app.invoke(Command(resume="jane.doe@example.com"), config=config)
        state = compiled_app.get_state(config)
        assert state.tasks and state.tasks[0].interrupts
        assert len(sent_emails) == 1
        code_match = re.search(r"\b(\d{6})\b", sent_emails[0])
        assert code_match, f"no 6-digit code found in sent email body: {sent_emails[0]!r}"
        code = code_match.group(1)

        # Turn 3: provide the OTP code -> verified -> proceeds into ticket_creation
        # -> pauses asking for confirmation.
        result = compiled_app.invoke(Command(resume=code), config=config)
        state = compiled_app.get_state(config)
        assert state.tasks and state.tasks[0].interrupts
        confirm_prompt = state.tasks[0].interrupts[0].value["prompt"]
        assert "summary" in confirm_prompt.lower() or "confirm" in confirm_prompt.lower() or "go ahead" in confirm_prompt.lower()

        # Turn 4: confirm -> submits to (mocked) Jira -> returns the ticket key.
        result = compiled_app.invoke(Command(resume="yes, go ahead"), config=config)
        state = compiled_app.get_state(config)
        assert not (state.tasks and state.tasks[0].interrupts)  # graph completed

    assert result["verified"] is True
    assert result["employee_email"] == "jane.doe@example.com"
    assert "SMARTDESK-7" in result["response"]
    mock_create_ticket.assert_called_once()
    assert mock_create_ticket.call_args.kwargs["requester_email"] == "jane.doe@example.com"


def test_wrong_otp_code_retries_then_succeeds_without_corrupting_intent(compiled_app):
    """Regression test for a real bug found in live testing: a single wrong code used
    to end the turn immediately (no retry loop for OTP, unlike the email step), so the
    employee's next message — their correct code, retyped — went through a brand-new
    invocation starting at router_node. router_node only ever sees a bare 6-digit
    string with zero context that we're expecting an OTP code, so it misclassified it
    (e.g. as ticket_status) and overwrote `state["intent"]` — meaning once
    verification *did* succeed, `route_after_identity` sent the employee to the wrong
    node entirely (listing tickets instead of creating one, exactly as observed). A
    wrong-but-numeric guess must now re-pause for another attempt within the same
    interrupt()/resume chain, never falling through to router_node at all."""
    fake_router_decision = MagicMock(intent="ticket_creation", category="IT", spans_multiple_topics=False)
    sent_emails: list[str] = []

    def fake_send_email(to_address, subject, body):
        sent_emails.append(body)

    config = {"configurable": {"thread_id": "test-us2-otp-retry"}}

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.identity.verification._send_email", side_effect=fake_send_email),
        patch("src.graph.nodes.ticket_service.generate_ticket_draft_fields", side_effect=_naive_ticket_draft_fields),
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )

        compiled_app.invoke(
            {
                "messages": [{"role": "user", "content": "need a new monitor"}],
                "employee_email": None,
                "verified": False,
            },
            config=config,
        )
        compiled_app.invoke(Command(resume="jane.doe@example.com"), config=config)
        code_match = re.search(r"\b(\d{6})\b", sent_emails[0])
        assert code_match, f"no 6-digit code found in sent email body: {sent_emails[0]!r}"
        code = code_match.group(1)

        # Wrong (but numeric) guess -> must re-pause for another attempt, not end the turn.
        result = compiled_app.invoke(Command(resume="000000"), config=config)
        state = compiled_app.get_state(config)
        assert result["verified"] is False
        assert state.tasks and state.tasks[0].interrupts  # still paused, not fallen through to router
        assert "doesn't match" in state.tasks[0].interrupts[0].value["prompt"].lower()

        # Now submit the actual correct code -> verifies, and — the actual regression —
        # must still proceed into ticket_creation, not get misrouted to ticket_status.
        result = compiled_app.invoke(Command(resume=code), config=config)
        state = compiled_app.get_state(config)

    assert result["verified"] is True
    assert state.tasks and state.tasks[0].interrupts
    confirm_prompt = state.tasks[0].interrupts[0].value["prompt"]
    assert (
        "summary" in confirm_prompt.lower()
        or "confirm" in confirm_prompt.lower()
        or "go ahead" in confirm_prompt.lower()
    )


def test_non_numeric_otp_reply_is_recognized_as_not_a_code_attempt(compiled_app):
    """Mirrors the analogous email-step test: a reply with no digits at all (e.g. "no")
    almost certainly isn't an attempted code — must bail immediately (ending the turn)
    rather than spending the retry budget or getting rejected as if it were a guess."""
    fake_router_decision = MagicMock(intent="ticket_creation", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us2-otp-non-numeric"}}

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.identity.verification._send_email"),
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )

        compiled_app.invoke(
            {
                "messages": [{"role": "user", "content": "need a new monitor"}],
                "employee_email": None,
                "verified": False,
            },
            config=config,
        )
        compiled_app.invoke(Command(resume="jane.doe@example.com"), config=config)
        result = compiled_app.invoke(Command(resume="no"), config=config)
        state = compiled_app.get_state(config)

    assert result["verified"] is False
    assert not (state.tasks and state.tasks[0].interrupts)  # ended the turn immediately
    assert "else" in result["response"].lower()


def test_repeated_wrong_otp_codes_eventually_stop_reprompting(compiled_app):
    """Mirrors the analogous email-step test: a wrong-but-numeric code is a plausible
    typo/mis-read and gets the full retry budget before the node gives up."""
    from src.graph.nodes import _MAX_INVALID_OTP_ATTEMPTS

    fake_router_decision = MagicMock(intent="ticket_creation", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us2-otp-cap"}}

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.identity.verification._send_email"),
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )

        compiled_app.invoke(
            {
                "messages": [{"role": "user", "content": "need a new monitor"}],
                "employee_email": None,
                "verified": False,
            },
            config=config,
        )
        compiled_app.invoke(Command(resume="jane.doe@example.com"), config=config)

        result = None
        for i in range(_MAX_INVALID_OTP_ATTEMPTS + 1):
            result = compiled_app.invoke(Command(resume=f"{i:06d}"), config=config)
        state = compiled_app.get_state(config)

    assert result["verified"] is False
    assert not (state.tasks and state.tasks[0].interrupts)
    assert "pause here" in result["response"].lower()


def test_malformed_or_off_domain_email_is_rejected_and_reprompted(compiled_app):
    """quickstart.md Scenario 4: malformed / non-organisational email."""
    fake_router_decision = MagicMock(intent="ticket_creation", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us2-3"}}
    sent_emails: list[str] = []

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.identity.verification._send_email", side_effect=lambda *a, **k: sent_emails.append(1)),
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )

        compiled_app.invoke(
            {
                "messages": [{"role": "user", "content": "need a new mouse"}],
                "employee_email": None,
                "verified": False,
            },
            config=config,
        )
        # Turn 2: malformed-but-attempted email (has "@", so it's retried rather
        # than treated as "clearly not an email attempt" — see
        # test_message_with_no_at_sign_is_recognized_as_not_an_email_attempt
        # for that separate, stricter case).
        compiled_app.invoke(Command(resume="bob@localhost"), config=config)
        state = compiled_app.get_state(config)
        assert state.tasks and state.tasks[0].interrupts
        assert "valid" in state.tasks[0].interrupts[0].value["prompt"].lower()
        assert sent_emails == []

        # Turn 3: off-domain email -> also re-prompted, still no OTP sent.
        compiled_app.invoke(Command(resume="jane@othercorp.com"), config=config)
        state = compiled_app.get_state(config)
        assert state.tasks and state.tasks[0].interrupts
        assert "example.com" in state.tasks[0].interrupts[0].value["prompt"]
        assert sent_emails == []

        # Turn 4: valid email finally accepted -> OTP sent.
        compiled_app.invoke(Command(resume="jane@example.com"), config=config)
        assert sent_emails == [1]


def test_message_with_no_at_sign_is_recognized_as_not_an_email_attempt(compiled_app):
    """Regression test for a real trap bug: an unbounded `while not is_valid`
    loop meant that once an employee was asked for their email, EVERY
    subsequent message — including an unrelated new question typed instead of
    an email — kept getting re-validated as a bad email attempt and rejected,
    over and over, with no way out. A message containing no "@" at all is
    almost certainly not an attempted email (this is the actual scenario that
    surfaced the bug: "Can I stay connected to the VPN all day?" got rejected
    as "not a valid email" instead of being recognized as clearly not an
    attempt at one) — it must now end the turn immediately on the very first
    such message, not make the employee sit through repeated rejections."""
    fake_router_decision = MagicMock(intent="ticket_creation", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us2-5"}}

    with patch("src.graph.nodes._get_llm") as mock_router_llm:
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )

        compiled_app.invoke(
            {
                "messages": [{"role": "user", "content": "my monitor is broken"}],
                "employee_email": None,
                "verified": False,
            },
            config=config,
        )

        result = compiled_app.invoke(
            Command(resume="can I stay connected to the VPN all day?"), config=config
        )
        state = compiled_app.get_state(config)

    # Ends the turn immediately (not another interrupt) on the very first
    # clearly-not-an-email message.
    assert not (state.tasks and state.tasks[0].interrupts)
    assert result["verified"] is False
    assert "else" in result["response"].lower()

    # The next message is freely routed again (not trapped re-asking for email).
    with patch("src.graph.nodes._get_llm") as mock_router_llm2:
        mock_router_llm2.return_value.with_structured_output.return_value.invoke.return_value = (
            MagicMock(intent="ticket_status", category="IT", spans_multiple_topics=False)
        )
        compiled_app.invoke(
            {"messages": [{"role": "user", "content": "what's the status of my ticket?"}]},
            config=config,
        )
        state2 = compiled_app.get_state(config)

    assert state2.tasks and state2.tasks[0].interrupts
    assert "email" in state2.tasks[0].interrupts[0].value["prompt"].lower()


def test_repeated_at_sign_containing_typos_eventually_stop_reprompting(compiled_app):
    """A malformed-but-attempted email (contains "@") is a plausible typo and
    still gets the full retry budget before the node gives up — unlike the
    immediate bail for a message with no "@" at all (see test above)."""
    from src.graph.nodes import _MAX_INVALID_EMAIL_ATTEMPTS

    fake_router_decision = MagicMock(intent="ticket_creation", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us2-6"}}

    with patch("src.graph.nodes._get_llm") as mock_router_llm:
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )

        compiled_app.invoke(
            {
                "messages": [{"role": "user", "content": "my monitor is broken"}],
                "employee_email": None,
                "verified": False,
            },
            config=config,
        )

        # First attempt is validated before the loop starts, then the loop
        # tolerates _MAX_INVALID_EMAIL_ATTEMPTS more before giving up — so it
        # takes _MAX_INVALID_EMAIL_ATTEMPTS + 1 total bad-but-@-containing
        # inputs to trigger it.
        for i in range(_MAX_INVALID_EMAIL_ATTEMPTS + 1):
            result = compiled_app.invoke(Command(resume=f"bob{i}@localhost"), config=config)

        state = compiled_app.get_state(config)

    assert not (state.tasks and state.tasks[0].interrupts)
    assert result["verified"] is False
    assert "try again" in result["response"].lower()


def test_expired_otp_code_is_rejected(compiled_app):
    """quickstart.md Scenario 4: OTP code sat unused past its expiry window."""
    from datetime import UTC, datetime, timedelta

    from src.identity import store

    code = store.issue_code("jane@example.com")
    # Force the just-issued code into the past so it reads as expired.
    conn = store.get_connection()
    conn.execute(
        "UPDATE verification_codes SET expires_at = ? WHERE email = ?",
        ((datetime.now(UTC) - timedelta(minutes=1)).isoformat(), "jane@example.com"),
    )
    conn.commit()

    outcome = store.check_code("jane@example.com", code)
    assert outcome == "expired"


def test_already_verified_employees_kb_explanation_carries_into_ticket_confirmation(compiled_app):
    """Regression test: an already-verified employee asking a question the KB can't answer
    should see the KB agent's explanation *before* the ticket confirmation summary, not just
    "Here's what I'll submit" with no context for why a ticket is being offered. This is the
    same class of bug as the identity-gate hand-off fix, but on ticket_creation_node's own
    interrupt(), which never carried `state["response"]` forward for an already-verified
    employee (identity_verification_node's short-circuit for `verified=True` is a pure
    passthrough, so it can't supply the lead-in the way the unverified-employee path does)."""
    fake_router_decision = MagicMock(intent="kb_query", category="HR", spans_multiple_topics=False)

    config = {"configurable": {"thread_id": "test-us2-lead-in"}}

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.answer_question") as mock_answer_question,
        patch("src.graph.nodes.cache.get_cached_answer", return_value=None),
        patch("src.graph.nodes.cache.store_answer"),
        patch("src.graph.nodes.ticket_service.generate_ticket_draft_fields", side_effect=_naive_ticket_draft_fields),
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_answer_question.return_value = {
            "answer": "The Employee Handbook does not mention a dress code policy.",
            "sources": [],
            "confident": False,
        }

        result = compiled_app.invoke(
            {
                "messages": [{"role": "user", "content": "Does the company have a formal dress code policy?"}],
                "employee_email": "jane.doe@example.com",
                "verified": True,
            },
            config=config,
        )
        state = compiled_app.get_state(config)

    assert state.tasks and state.tasks[0].interrupts  # paused for ticket confirmation
    confirm_prompt = state.tasks[0].interrupts[0].value["prompt"]
    assert "dress code policy" in confirm_prompt
    assert "summary" in confirm_prompt.lower() or "confirm" in confirm_prompt.lower() or "go ahead" in confirm_prompt.lower()


def test_declining_a_ticket_then_asking_a_new_question_does_not_reuse_the_old_draft(compiled_app):
    """Regression test: after declining a ticket for question A, asking an unrelated
    question B (which also turns out to be unanswerable) must build a *new* ticket draft
    for B — not silently re-show/re-confirm the stale draft still built for A. Real bug:
    ticket_creation_node reused `state["ticket_draft"]` unconditionally whenever present,
    so a declined draft from a previous, unrelated topic kept getting re-offered verbatim
    (same summary/description) no matter what the employee asked next."""
    dress_code_decision = MagicMock(intent="kb_query", category="HR", spans_multiple_topics=False)
    security_retention_decision = MagicMock(intent="kb_query", category="IT", spans_multiple_topics=False)

    config = {"configurable": {"thread_id": "test-us2-stale-draft"}}

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.answer_question") as mock_answer_question,
        patch("src.graph.nodes.cache.get_cached_answer", return_value=None),
        patch("src.graph.nodes.cache.store_answer"),
        patch("src.graph.nodes.ticket_service.generate_ticket_draft_fields", side_effect=_naive_ticket_draft_fields),
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.side_effect = [
            dress_code_decision,
            security_retention_decision,
        ]
        mock_answer_question.side_effect = [
            {
                "answer": "The Employee Handbook does not mention a dress code policy.",
                "sources": [],
                "confident": False,
            },
            {
                "answer": "The Security & MFA Handbook does not state a retention period "
                "for security incident investigation records.",
                "sources": [],
                "confident": False,
            },
        ]

        # Turn 1: ask about dress code -> not confident -> pauses for ticket confirmation.
        compiled_app.invoke(
            {
                "messages": [{"role": "user", "content": "Does the company have a formal dress code policy?"}],
                "employee_email": "jane.doe@example.com",
                "verified": True,
            },
            config=config,
        )

        # Turn 2: decline -> draft is preserved in state, turn ends (no pending interrupt).
        result = compiled_app.invoke(Command(resume="no thanks"), config=config)
        state = compiled_app.get_state(config)
        assert not (state.tasks and state.tasks[0].interrupts)
        assert result["ticket_draft"] is not None
        assert "dress code" in result["ticket_draft"]["summary"].lower()

        # Turn 3: ask a new, unrelated, also-unanswerable question -> must build a *new*
        # draft for this question, not re-confirm the stale dress-code draft from turn 1.
        compiled_app.invoke(
            {
                "messages": [
                    {"role": "user", "content": "Does the company have a formal dress code policy?"},
                    {"role": "assistant", "content": result["response"]},
                    {"role": "user", "content": "no thanks"},
                    {"role": "assistant", "content": result["response"]},
                    {"role": "user", "content": "How long are security incident investigation records retained?"},
                ],
                "employee_email": "jane.doe@example.com",
                "verified": True,
            },
            config=config,
        )
        state = compiled_app.get_state(config)

    assert state.tasks and state.tasks[0].interrupts
    confirm_prompt = state.tasks[0].interrupts[0].value["prompt"]
    assert "security incident investigation records" in confirm_prompt.lower()
    assert "dress code" not in confirm_prompt.lower()


def test_a_valid_email_sent_right_after_a_bailed_out_attempt_is_recognized_not_misrouted(compiled_app):
    """Regression test: identity_verification_node's "clearly not an email" bail-out
    (see test_message_with_no_at_sign_is_recognized_as_not_an_email_attempt) ends the
    turn — deliberately, so the employee isn't trapped — but that means the graph is no
    longer paused, so the employee's *next* message goes through a brand-new invocation
    starting at router_node. Real bug: if that next message actually is the valid email
    being asked for, router_node only ever sees the bare message text with zero memory
    that we were mid-verification, so the LLM router — given nothing but an email
    string — misclassified it as if the address itself were a new topic/KB question,
    bouncing the employee right back into "what's your email?" despite answering
    correctly. It must instead be recognized and proceed straight to sending the OTP."""
    fake_router_decision = MagicMock(intent="ticket_creation", category="HR", spans_multiple_topics=False)
    sent_emails: list[str] = []

    def fake_send_email(to_address, subject, body):
        sent_emails.append(body)

    config = {"configurable": {"thread_id": "test-us2-email-after-bailout"}}

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.identity.verification._send_email", side_effect=fake_send_email),
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )

        # Turn 1: reports an issue -> pauses asking for email.
        compiled_app.invoke(
            {
                "messages": [{"role": "user", "content": "Does the company have a formal dress code policy?"}],
                "employee_email": None,
                "verified": False,
            },
            config=config,
        )

        # Turn 2: "shujing" has no "@" -> bails out immediately, ends the turn (not paused).
        result = compiled_app.invoke(Command(resume="shujing"), config=config)
        state = compiled_app.get_state(config)
        assert not (state.tasks and state.tasks[0].interrupts)
        assert result["verified"] is False

        # Turn 3: a genuinely valid work email, sent as a fresh (non-resume) invocation
        # since the graph isn't paused anymore — must be recognized as the answer to the
        # pending identity request, not misrouted through the LLM classifier as a new topic.
        compiled_app.invoke(
            {
                "messages": [
                    {"role": "user", "content": "Does the company have a formal dress code policy?"},
                    {"role": "assistant", "content": result["response"]},
                    {"role": "user", "content": "shujing"},
                    {"role": "assistant", "content": result["response"]},
                    {"role": "user", "content": "jane.doe@example.com"},
                ],
            },
            config=config,
        )
        state = compiled_app.get_state(config)

        assert state.tasks and state.tasks[0].interrupts
        otp_prompt = state.tasks[0].interrupts[0].value["prompt"]
        # Proceeded straight to the OTP-code prompt, not back to "what's your email".
        assert "email address" not in otp_prompt.lower()
        assert len(sent_emails) == 1


def test_ticket_context_survives_a_mid_verification_bail_out_and_retry(compiled_app):
    """Regression test for a real bug found in live testing: `messages` only advances
    on a *fresh* graph invocation (never on Command(resume=...) — see app.py), so once
    a malformed email ("、shujing", no "@") bails out and ends the turn, the *next*
    message (the actual valid email) arrives via a fresh invoke and becomes the new
    tail of `messages`. ticket_creation_node used to derive its draft context from
    `_last_user_message(state)` at draft-build time — by then `messages` had already
    moved on to the email address (and, after OTP, would have moved on again to the
    code), so the drafted ticket was about "an issue with their email account" instead
    of the employee's actual original question. The fix captures the issue text once,
    into a dedicated `ticket_context` field, at the moment it's genuinely known."""
    fake_router_decision = MagicMock(intent="kb_query", category="IT", spans_multiple_topics=False)
    sent_emails: list[str] = []

    def fake_send_email(to_address, subject, body):
        sent_emails.append(body)

    config = {"configurable": {"thread_id": "test-us2-ticket-context-survives"}}
    original_question = "How often does the company conduct software license compliance audits?"

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.answer_question") as mock_answer_question,
        patch("src.graph.nodes.cache.get_cached_answer", return_value=None),
        patch("src.graph.nodes.cache.store_answer"),
        patch("src.identity.verification._send_email", side_effect=fake_send_email),
        patch("src.graph.nodes.ticket_service.generate_ticket_draft_fields") as mock_generate,
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_answer_question.return_value = {
            "answer": "The knowledge base does not cover audit frequency for software licenses.",
            "sources": [],
            "confident": False,
        }
        mock_generate.return_value = MagicMock(
            summary="Question about software license audit frequency",
            description="Employee is asking how often the company conducts software license "
            "compliance audits.",
            priority="Medium",
        )

        # Turn 1: the actual question -> not confident -> pauses asking for email.
        compiled_app.invoke(
            {"messages": [{"role": "user", "content": original_question}], "employee_email": None, "verified": False},
            config=config,
        )

        # Turn 2: garbled reply, no "@" -> bails out immediately, ends the turn.
        result = compiled_app.invoke(Command(resume="、shujing"), config=config)
        assert result["verified"] is False

        # Turn 3: the actual valid email -> a *fresh* invocation (not paused anymore),
        # so `messages`'s tail is now this email address, not the original question.
        compiled_app.invoke(
            {
                "messages": [
                    {"role": "user", "content": original_question},
                    {"role": "assistant", "content": result["response"]},
                    {"role": "user", "content": "、shujing"},
                    {"role": "assistant", "content": result["response"]},
                    {"role": "user", "content": "jane.doe@example.com"},
                ],
            },
            config=config,
        )
        code_match = re.search(r"\b(\d{6})\b", sent_emails[0])
        assert code_match
        code = code_match.group(1)

        # Turn 4: the OTP code -> verifies -> proceeds into ticket_creation, whose draft
        # must be built from the *original question*, not "jane.doe@example.com".
        compiled_app.invoke(Command(resume=code), config=config)

    mock_generate.assert_called_once()
    assert mock_generate.call_args.kwargs["context"] == original_question
    assert "jane.doe@example.com" not in mock_generate.call_args.kwargs["context"]


def test_ticket_draft_uses_llm_generated_fields_not_raw_message(compiled_app):
    """The initial draft's summary/description must come from
    ticket_service.generate_ticket_draft_fields, not a naive truncation of the raw
    employee message — verifies the LLM-drafting wiring actually runs and its output
    reaches the confirmation prompt."""
    fake_router_decision = MagicMock(intent="ticket_creation", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us2-llm-draft"}}

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.ticket_service.generate_ticket_draft_fields") as mock_generate,
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_generate.return_value = MagicMock(
            summary="Monitor not powering on",
            description="Employee reports their office monitor does not turn on.",
            priority="High",
        )

        compiled_app.invoke(
            {
                "messages": [{"role": "user", "content": "my monitor won't turn on, this is urgent"}],
                "employee_email": "jane.doe@example.com",
                "verified": True,
            },
            config=config,
        )
        state = compiled_app.get_state(config)

    mock_generate.assert_called_once()
    assert mock_generate.call_args.kwargs["context"] == "my monitor won't turn on, this is urgent"
    assert mock_generate.call_args.kwargs["category"] == "IT"
    confirm_prompt = state.tasks[0].interrupts[0].value["prompt"]
    assert "Monitor not powering on" in confirm_prompt
    assert "Employee reports their office monitor does not turn on." in confirm_prompt
    assert "High" in confirm_prompt


def test_declining_with_feedback_regenerates_draft_and_reconfirms_on_the_next_turn(compiled_app):
    """The core feature request: declining with actual feedback (not a bare "no") must
    regenerate the draft via the LLM and re-present it for confirmation. The revised
    draft's confirmation is settled by the *next* fresh message directly (see
    ticket_creation_node's docstring) rather than a second interrupt() — otherwise the
    employee's "yes, go ahead" reply would be silently ignored and they'd have to
    confirm the same draft twice."""
    fake_router_decision = MagicMock(intent="ticket_creation", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us2-revise"}}

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.ticket_service.generate_ticket_draft_fields") as mock_generate,
        patch("src.tickets.jira_client.create_ticket") as mock_create_ticket,
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_create_ticket.return_value = {"key": "SMARTDESK-9", "id": "10009"}
        keyboard_fields = MagicMock(
            summary="Keyboard not working", description="Employee's keyboard is unresponsive.", priority="Medium"
        )
        mouse_fields = MagicMock(
            summary="Mouse not working", description="Employee's mouse is unresponsive, not the keyboard.", priority="Medium"
        )
        # LangGraph replays a node from the top on every interrupt()/resume, so the
        # *initial* draft build (called before the only interrupt() in this node) runs
        # once for the original pause and once more on the replay that resolves it —
        # see ticket_creation_node's docstring. Both calls compute the same draft.
        mock_generate.side_effect = [keyboard_fields, keyboard_fields, mouse_fields]

        turn1_messages = [{"role": "user", "content": "my keyboard isn't working"}]
        compiled_app.invoke(
            {"messages": turn1_messages, "employee_email": "jane.doe@example.com", "verified": True},
            config=config,
        )
        state = compiled_app.get_state(config)
        assert "Keyboard not working" in state.tasks[0].interrupts[0].value["prompt"]

        # Decline with actual feedback -> resolves the pending interrupt from turn 1.
        result = compiled_app.invoke(
            Command(resume="no, it's my mouse that's broken, not my keyboard"), config=config
        )
        state = compiled_app.get_state(config)
        assert not (state.tasks and state.tasks[0].interrupts)  # turn ended, not re-paused
        assert "Mouse not working" in result["response"]
        assert "Keyboard not working" not in result["response"]

        assert mock_generate.call_count == 3
        revision_call = mock_generate.call_args_list[2]
        assert revision_call.kwargs["feedback"] == "it's my mouse that's broken, not my keyboard"
        assert revision_call.kwargs["previous_draft"]["summary"] == "Keyboard not working"

        # Next message is a fresh invocation (nothing pending) — settles the revised
        # draft's confirmation directly, without a redundant re-ask.
        turn3_messages = turn1_messages + [
            {"role": "assistant", "content": result["response"]},
            {"role": "user", "content": "yes, go ahead"},
        ]
        result = compiled_app.invoke(
            {"messages": turn3_messages, "employee_email": "jane.doe@example.com", "verified": True},
            config=config,
        )
        state = compiled_app.get_state(config)
        assert not (state.tasks and state.tasks[0].interrupts)

    assert "SMARTDESK-9" in result["response"]
    assert mock_create_ticket.call_args.kwargs["summary"] == "Mouse not working"
    assert mock_generate.call_count == 3  # confirming the revised draft needs no further draft-gen call


def test_short_affirmative_reply_after_a_revision_confirms_without_router_misclassification(compiled_app):
    """Regression test for a real bug found in live testing: after a revision round ends
    the turn (see ticket_creation_node's docstring — the next reply is a fresh invocation
    through router_node, not a resume), a bare "ok" reply — unambiguously a confirmation
    in context — got classified by the LLM router as intent=off_topic (in isolation, "ok"
    reads like generic filler/small talk), producing a cheerful greeting reply instead of
    submitting the ticket, even with router_node's "pending ticket draft" prompt hint.
    router_node must recognize an affirmative reply deterministically when a ticket_draft
    is pending, bypassing the LLM classifier (and its residual misclassification risk)
    entirely for this unambiguous case."""
    fake_router_decision = MagicMock(intent="ticket_creation", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us2-ok-after-revision"}}

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.ticket_service.generate_ticket_draft_fields") as mock_generate,
        patch("src.tickets.jira_client.create_ticket") as mock_create_ticket,
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_create_ticket.return_value = {"key": "SMARTDESK-8", "id": "10008"}
        original_fields = MagicMock(
            summary="Inquiry about software license types",
            description="Employee is asking about licensing models.",
            priority="Medium",
        )
        revised_fields = MagicMock(
            summary="Inquiry about software license types",
            description="Employee is asking about licensing models.",
            priority="High",
        )
        mock_generate.side_effect = [original_fields, original_fields, revised_fields]

        turn1_messages = [{"role": "user", "content": "what license types does the company use?"}]
        compiled_app.invoke(
            {"messages": turn1_messages, "employee_email": "jane.doe@example.com", "verified": True},
            config=config,
        )

        # Revision round -> ends the turn (nothing pending).
        result = compiled_app.invoke(
            Command(resume="please change the priority to High"), config=config
        )
        state = compiled_app.get_state(config)
        assert not (state.tasks and state.tasks[0].interrupts)

        # Turn 1 (a real fresh invoke) needed real classification — one call so far.
        calls_before_ok = mock_router_llm.return_value.with_structured_output.return_value.invoke.call_count
        assert calls_before_ok == 1

        # Fresh invocation with a bare "ok" — must confirm and submit directly, never
        # reaching the (mocked) LLM router classifier a second time for this reply.
        turn3_messages = turn1_messages + [
            {"role": "assistant", "content": result["response"]},
            {"role": "user", "content": "ok"},
        ]
        result = compiled_app.invoke(
            {"messages": turn3_messages, "employee_email": "jane.doe@example.com", "verified": True},
            config=config,
        )
        state = compiled_app.get_state(config)

    assert not (state.tasks and state.tasks[0].interrupts)
    assert "SMARTDESK-8" in result["response"]
    assert mock_router_llm.return_value.with_structured_output.return_value.invoke.call_count == calls_before_ok


def test_bare_decline_does_not_trigger_regeneration(compiled_app):
    """A bare "no thanks" carries no actionable feedback — must fall back to the
    generic "let me know what to change" message and end the turn, without calling
    the LLM to "regenerate" from nothing."""
    fake_router_decision = MagicMock(intent="ticket_creation", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us2-bare-decline"}}

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.ticket_service.generate_ticket_draft_fields") as mock_generate,
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_generate.return_value = MagicMock(
            summary="Keyboard not working", description="Employee's keyboard is unresponsive.", priority="Medium"
        )

        compiled_app.invoke(
            {
                "messages": [{"role": "user", "content": "my keyboard isn't working"}],
                "employee_email": "jane.doe@example.com",
                "verified": True,
            },
            config=config,
        )

        result = compiled_app.invoke(Command(resume="no thanks"), config=config)
        state = compiled_app.get_state(config)

    assert not (state.tasks and state.tasks[0].interrupts)  # turn ended, not re-paused
    # 2, not 1: the initial draft build (before this node's only interrupt()) replays
    # once for the original pause and once more resolving it — no *additional* call
    # is made for the bare decline itself, since there's no feedback to act on.
    assert mock_generate.call_count == 2
    assert "let me know what to change" in result["response"].lower()


def test_exceeding_max_ticket_revisions_ends_the_turn(compiled_app):
    """The revise-and-reconfirm negotiation must be bounded — repeated feedback beyond
    _MAX_TICKET_REVISIONS ends the turn with the generic message instead of allowing
    unlimited (paid, real) LLM regeneration calls."""
    from src.graph.nodes import _MAX_TICKET_REVISIONS

    fake_router_decision = MagicMock(intent="ticket_creation", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us2-max-revisions"}}

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.ticket_service.generate_ticket_draft_fields") as mock_generate,
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_generate.return_value = MagicMock(
            summary="Keyboard not working", description="Employee's keyboard is unresponsive.", priority="Medium"
        )

        messages = [{"role": "user", "content": "my keyboard isn't working"}]
        compiled_app.invoke(
            {"messages": messages, "employee_email": "jane.doe@example.com", "verified": True},
            config=config,
        )

        result = None
        for i in range(_MAX_TICKET_REVISIONS + 1):
            feedback_text = f"no, change detail {i}"
            if i == 0:
                # Resolves the pending interrupt left by the initial invoke above.
                result = compiled_app.invoke(Command(resume=feedback_text), config=config)
            else:
                # Every subsequent round is a fresh invocation (the prior turn always
                # ends via `return`, never leaves anything pending to resume).
                messages = messages + [
                    {"role": "assistant", "content": result["response"]},
                    {"role": "user", "content": feedback_text},
                ]
                result = compiled_app.invoke(
                    {"messages": messages, "employee_email": "jane.doe@example.com", "verified": True},
                    config=config,
                )
        state = compiled_app.get_state(config)

    assert not (state.tasks and state.tasks[0].interrupts)
    assert "let me know what to change" in result["response"].lower()


def test_initial_draft_degrades_gracefully_when_llm_unavailable(compiled_app):
    """If draft generation itself is unavailable, ticket creation must
    still work — falling back to a naive truncation of the raw message rather than
    failing the whole turn."""
    from src.llm_utils import LLMUnavailableError

    fake_router_decision = MagicMock(intent="ticket_creation", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us2-draft-llm-down"}}

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.ticket_service.generate_ticket_draft_fields") as mock_generate,
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_generate.side_effect = LLMUnavailableError("draft generation unavailable")

        compiled_app.invoke(
            {
                "messages": [{"role": "user", "content": "my monitor won't turn on"}],
                "employee_email": "jane.doe@example.com",
                "verified": True,
            },
            config=config,
        )
        state = compiled_app.get_state(config)

    assert state.tasks and state.tasks[0].interrupts
    confirm_prompt = state.tasks[0].interrupts[0].value["prompt"]
    assert "my monitor won't turn on" in confirm_prompt
