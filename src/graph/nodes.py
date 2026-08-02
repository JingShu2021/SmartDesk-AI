"""LangGraph node implementations.

Router classifies intent + category with a single structured LLM call.
Specialized nodes are added incrementally per user story:
- it_agent / hr_agent: User Story 1
- identity verification interrupt: User Story 2
- ticket creation + confirmation interrupt: User Story 2
- ticket status lookup: User Story 3
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Literal

from langchain_openai import ChatOpenAI
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from src.audit.logger import log_action
from src.config import get_settings
from src.graph.state import GraphState
from src.identity import verification
from src.llm_utils import LLMUnavailableError, invoke_with_retry
from src.memory import store as memory_store
from src.models.schemas import AuditAction
from src.rag import cache
from src.rag.retriever import answer_question
from src.tickets import service as ticket_service

_ROUTER_SYSTEM_PROMPT = """You are an intent router for an IT & HR help desk agent.
Classify the employee's latest message along these dimensions:

intent — exactly one of:
- kb_query: a general IT/HR question that might be answered from a knowledge base
- ticket_creation: the employee wants to report an issue, request something, or has already
  been told their question needs a support ticket
- ticket_status: the employee is asking about the status of a ticket they already raised, or
  wants to list their open tickets
- off_topic: greetings, small talk, thanks, or anything else that is not an actual IT/HR
  question or request (e.g. "how are you doing", "hello", "thanks!", "what's the weather like")

category — exactly one of:
- IT: technical/systems/equipment/access topics
- HR: people/policy/benefits/payroll/onboarding topics
(for intent=off_topic, category is unused — pick either one, it will be ignored)

If a single request naturally touches both (e.g. "my HR portal login isn't working"), that is
NOT multiple topics — it's one request; pick whichever category the core need is about.

spans_multiple_topics — true ONLY if the message bundles together two or more distinct,
unrelated questions or requests that do not share one clear category/intent and would need to
be handled independently (e.g. an IT question about VPN access AND an unrelated HR question
about parental leave, in the same message). This is different from one request that happens to
touch both domains — only set this true when there are clearly separate asks, not a single
request with dual aspects.

off_topic_reply — ONLY if intent is off_topic: a short, warm, natural reply to what the
employee actually said (e.g. answer "how are you doing" back genuinely, say "you're welcome"
for thanks, or briefly respond to small talk) — never the same canned sentence every time —
then gently note you're here to help with IT/HR questions. Leave this as an empty string for
every other intent."""


class RouterDecision(BaseModel):
    intent: Literal["kb_query", "ticket_creation", "ticket_status", "off_topic"]
    category: Literal["IT", "HR"]
    spans_multiple_topics: bool = Field(
        description="True only if the message bundles two or more distinct, unrelated questions "
        "or requests together, rather than one request that happens to touch both IT and HR."
    )
    off_topic_reply: str = Field(
        default="",
        description="If intent is off_topic, a short, natural reply to what the employee "
        "actually said, ending with a gentle nudge back to IT/HR topics. Empty string otherwise.",
    )


def _last_user_message(state: GraphState) -> str:
    messages = state.get("messages", [])
    return next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")


def _get_llm(temperature: float = 0.0) -> ChatOpenAI:
    settings = get_settings()
    return ChatOpenAI(model="gpt-4o-mini", temperature=temperature, api_key=settings.openai_api_key)


def router_node(state: GraphState) -> GraphState:
    """Classify the latest user message into intent + category.

    Retries transient failures (llm_utils.invoke_with_retry); if the
    LLM service is still unreachable after retrying, ends the turn with a clear
    message instead of letting the exception crash the request.
    """
    last_user_message = _last_user_message(state)

    # Real bug this guards against: identity_verification_node's own retry loop
    # deliberately *ends the turn* (rather than re-interrupting) when a message
    # clearly isn't an email attempt, so the employee isn't trapped forever
    # (_MAX_INVALID_EMAIL_ATTEMPTS / clearly_not_an_email). But ending the turn
    # means the graph is no longer paused — the employee's *next* message goes
    # through a brand-new invocation starting here, and router_node only ever
    # sees the bare message text with zero memory that we were mid-verification.
    # So if that next message happens to be the valid email being asked for, the
    # LLM router — given nothing but an email string, no question — misclassifies
    # it as if the address itself were a new topic, and the employee gets bounced
    # right back into "what's your email?" despite having just answered correctly.
    # Short-circuiting past LLM classification whenever there's still a pending
    # intent that needs identity keeps this turn on the identity_gate path and
    # treats the message as the requested email instead.
    pending_intent = state.get("intent")
    if (
        not state.get("verified")
        and not state.get("employee_email")
        and pending_intent in ("ticket_creation", "ticket_status")
        and verification.validate_email_format_and_domain(last_user_message.strip())[0]
    ):
        return {**state, "employee_email": last_user_message.strip(), "response": None}

    # A pending ticket_draft means ticket_creation_node ended a prior turn waiting on a
    # confirm/decline/edit reply (see its docstring on why that negotiation spans turns
    # rather than staying in one interrupt() chain). Real bug this guards against: a
    # bare "ok" reply — unambiguously a confirmation in context — was still classified
    # by the LLM router as intent=off_topic (read in isolation, "ok" looks like generic
    # filler/small talk) despite the prompt hint below, producing a cheerful greeting
    # reply instead of submitting the ticket. An affirmative or bare-decline reply while
    # a draft is pending can only sensibly mean "submit"/"don't submit yet" — there's no
    # real ambiguity — so these are recognized deterministically here (the same checks
    # ticket_creation_node itself uses) rather than left to an LLM judgment call with no
    # real conversation history to go on. A freeform edit instruction ("change the
    # priority to High") still isn't covered by this — it carries real topical content a
    # human could plausibly ask about out of context, so that case is left to the LLM
    # classifier below, aided by the hint.
    if (
        state.get("verified")
        and state.get("ticket_draft")
        and (_looks_affirmative(last_user_message) or _extract_revision_feedback(last_user_message) is None)
    ):
        return {**state, "intent": "ticket_creation", "response": None}

    # This message is very likely a reply to that pending draft ("go ahead", "no,
    # change X") rather than a new topic, but router_node only ever sees the bare
    # message text with no conversation history to infer that from — so give it an
    # explicit hint for this one situation, without overriding its judgment for a
    # message that's clearly a distinct new question.
    pending_draft_hint = (
        "\n\nNote: the employee has a ticket draft awaiting confirmation or a revision from "
        "an earlier message. If this message reads as confirming, declining, or requesting an "
        "edit to that draft, classify it as ticket_creation — unless it clearly introduces an "
        "unrelated new topic."
        if state.get("ticket_draft")
        else ""
    )

    llm = _get_llm()
    structured_llm = llm.with_structured_output(RouterDecision)
    try:
        decision: RouterDecision = invoke_with_retry(
            structured_llm,
            f"{_ROUTER_SYSTEM_PROMPT}\n\nEmployee message: {last_user_message}{pending_draft_hint}",
        )
    except LLMUnavailableError:
        return {
            **state,
            "intent": "llm_unavailable",
            "response": "I'm having trouble reaching the AI service right now. Please try "
            "again in a moment.",
        }
    # `response` (and other per-turn fields) persist across separate graph
    # invocations under LangGraph's checkpointing — a node that doesn't
    # explicitly overwrite a key just keeps whatever was there from a much
    # earlier turn (confirmed by direct testing). router_node runs once at the
    # start of every *new* turn (never on interrupt() resumes, which continue
    # from wherever they paused instead), so clearing `response` here is what
    # lets identity_verification_node safely treat a leftover `response` value
    # as "set earlier in *this* turn" (e.g. kb_agent_node's low-confidence
    # hand-off) rather than stale noise from an unrelated past turn.
    if decision.intent == "off_topic":
        # Real bug this guards against: a casual greeting/small-talk message
        # (e.g. "how are you doing") was being routed into kb_query, where
        # retrieval's low SIMILARITY_THRESHOLD (0.25) let some loosely-related
        # KB chunk clear the confidence gate — producing a generic, ungrounded
        # reply that still carried a "_Source: ..._" citation implying it came
        # from that document, when it didn't really answer anything. Off-topic
        # messages are handled here, before kb_query ever runs, with no citation.
        #
        # The reply itself comes from `decision.off_topic_reply` — generated by
        # the same structured-output call as the classification, so it responds
        # naturally to what was actually said (e.g. "I'm doing well, thanks!" vs
        # "You're welcome!") instead of repeating one fixed sentence every time.
        # Falls back to a fixed reply only if the model left it empty.
        return {
            **state,
            "intent": "off_topic",
            "response": decision.off_topic_reply
            or "Happy to chat, but I'm best used for IT and HR questions — is there "
            "something I can help you with there?",
        }
    if decision.spans_multiple_topics:
        # Real bug this guards against: a message bundling two unrelated
        # questions (e.g. an unanswerable IT question + an unanswerable HR
        # question) got classified into a single category and, on escalation,
        # both questions were crammed into one ticket under whichever category
        # happened to be picked. Ending the turn here — before kb_query/
        # identity_gate ever run — asks the employee to split it instead of
        # silently producing a wrong-category, mixed-topic ticket.
        return {
            **state,
            "intent": "multiple_topics",
            "response": "It looks like you're asking about a couple of different things — could "
            "you send them one at a time so I can help with each one properly?",
        }
    # Capture the issue/request text now, while `last_user_message` is still reliably
    # the employee's actual message (see GraphState.ticket_context for why this can't
    # be safely re-derived later) — but only for a *new* ticket_creation classification
    # (no draft pending yet). If a draft already exists, this message is a continuation
    # (confirm/decline/edit) routed back here by the pending-draft hint below, not a new
    # issue description, so the original ticket_context must be left untouched.
    ticket_context_update = (
        {"ticket_context": last_user_message}
        if decision.intent == "ticket_creation" and not state.get("ticket_draft")
        else {}
    )
    return {
        **state,
        "intent": decision.intent,
        "category": decision.category,
        "response": None,
        **ticket_context_update,
    }


def route_by_intent(state: GraphState) -> str:
    """Conditional-edge selector reading the intent the router just set."""
    return state.get("intent", "kb_query")


def kb_agent_node(state: GraphState) -> GraphState:
    """Shared IT/HR knowledge-base agent: checks the semantic cache, then retrieves +
    generates a grounded answer scoped to `state['category']`."""
    query = _last_user_message(state)
    category = state.get("category") or "IT"

    try:
        cached = cache.get_cached_answer(query, category)
    except Exception:  # noqa: BLE001 — cache is a pure optimization; a failure here
        cached = None  # should just mean "no hit," never block the actual answer

    if cached:
        result = cached
    else:
        result = answer_question(query, category)
        if result["confident"]:
            try:
                cache.store_answer(query, category, result["answer"], result["sources"])
            except Exception:  # noqa: BLE001 — best-effort; never fail the turn over caching
                pass

    requesting_email = state.get("employee_email") or "anonymous"

    # kb_agent_node only runs when the router freshly classified *this* message
    # as a new question (route_by_intent reads the intent router_node just set)
    # — as opposed to a "go ahead"/edit-instruction continuation of a pending
    # ticket draft, which the router sends straight to ticket_creation without
    # passing through here. So reaching this node at all means any previously
    # preserved `ticket_draft`/`ticket_context` (e.g. from a prior question the
    # employee declined to ticket) is for a now-stale, unrelated topic and must
    # not be reused — otherwise a fresh unanswerable question ends up confirmed
    # against the old draft's summary/description instead of its own (real bug:
    # asking a new question right after declining a ticket for a different one
    # silently re-showed the old draft untouched).
    stale_draft_cleared = (
        {"ticket_draft": None, "ticket_context": None} if state.get("ticket_draft") else {}
    )

    if result["confident"]:
        citations = "; ".join(result["sources"])
        response = f"{result['answer']}\n\n_Source: {citations}_"
        log_action(requesting_email, AuditAction.KB_ANSWER, target=citations, outcome="success")
        if state.get("employee_email"):
            _remember(state["employee_email"], f"Asked about: {query}")
        return {
            **state,
            **stale_draft_cleared,
            "answer": result["answer"],
            "sources": result["sources"],
            "confident": result["confident"],
            "response": response,
        }

    # `result["answer"]` may hold a specific partial explanation from the LLM
    # (e.g. "the VPN Guide mentions the IT Service Desk but doesn't list a
    # phone number") even though confident=False — surface that instead of a
    # generic "I don't know" when we have it. Retrieval finding nothing at all
    # above SIMILARITY_THRESHOLD leaves `answer` as None (the early-return
    # path in answer_question), where the generic message is all we have.
    partial_note = result.get("answer")
    lead_in = f"{partial_note} " if partial_note else "I don't have a confident answer for that from our knowledge base. "
    response = f"{lead_in}I can create a support ticket for you instead — let's get that started."
    log_action(requesting_email, AuditAction.KB_ANSWER, target=query, outcome="no_confident_answer")
    return {
        **state,
        **stale_draft_cleared,
        "answer": None,
        "sources": [],
        "confident": False,
        "intent": "ticket_creation",  # so post-identity routing lands on ticket_creation
        # Captured here — the reliable moment `query` is genuinely the employee's issue
        # description — rather than re-derived from `messages` inside ticket_creation_node,
        # which may run several turns later after a mid-verification bail-out-and-retry has
        # already moved `messages`'s tail on to an email address or OTP code (see
        # GraphState.ticket_context).
        "ticket_context": query,
        "response": response,
    }


def route_after_kb_query(state: GraphState) -> str:
    """If the KB agent couldn't answer confidently, hand off into the identity-check
    gate (ticket creation requires a verified employee) within the same turn rather
    than waiting for a second user message (User Story 2: 'gracefully handle
    questions it cannot answer')."""
    return "identity_gate" if not state.get("confident") else "end"


_MAX_INVALID_EMAIL_ATTEMPTS = 3
_MAX_INVALID_OTP_ATTEMPTS = 3


def identity_verification_node(state: GraphState) -> GraphState:
    """
    IMPORTANT: LangGraph re-executes a node from the top on every interrupt()
    resume, replaying every line above the next unresolved interrupt() call.
    Every side effect in this function must therefore be safe to repeat with
    the same inputs (validate_email_format_and_domain is pure;
    start_verification is made idempotent in src/identity/verification.py
    specifically so replays here don't invalidate an OTP already sent).
    """
    if state.get("verified") and state.get("employee_email"):
        return state  # already verified this conversation

    email = state.get("employee_email")
    if not email:
        # Prepend this turn's prior message (e.g. kb_agent_node's low-confidence
        # explanation on hand-off) so it isn't silently dropped — without this,
        # the UI only ever displayed this interrupt's own prompt for a same-turn
        # hand-off, hiding whatever explanation came before it (see router_node
        # for why `state.get("response")` is safe to treat as "from this turn").
        lead_in = f"{state['response']} " if state.get("response") else ""
        email = interrupt({"prompt": f"{lead_in}To continue, what's your work email address?"})

    is_valid, reason = verification.validate_email_format_and_domain(email)
    invalid_attempts = 0
    while not is_valid:
        invalid_attempts += 1
        # A message with no "@" at all almost certainly isn't an attempted
        # email — most likely the employee typed an unrelated new question
        # instead (the actual scenario that surfaced this bug: "Can I stay
        # connected to the VPN all day?" got rejected as "not a valid email"
        # instead of being recognized as clearly not an attempt at one). Bail
        # out immediately for that case rather than making them sit through
        # _MAX_INVALID_EMAIL_ATTEMPTS rounds of the same rejection; a
        # malformed-but-attempted email (has "@", wrong domain/format) still
        # gets the full retry budget, since that's a plausible typo.
        clearly_not_an_email = "@" not in email
        if clearly_not_an_email or invalid_attempts > _MAX_INVALID_EMAIL_ATTEMPTS:
            # Real trap bug this guards against: an unbounded loop here meant
            # that once an employee was asked for their email, EVERY subsequent
            # message — including an unrelated new question typed instead of an
            # email — kept getting re-validated as an email attempt and
            # rejected, forever, with no way out. Returning (ending the turn)
            # instead of interrupt()-ing again lets the *next* message go
            # through normal routing from scratch rather than being trapped.
            message = (
                "That doesn't look like an email address — if you meant to ask something else, "
                "go ahead; otherwise let me know your work email to continue."
                if clearly_not_an_email
                else "I'm still not getting a valid work email from you. Let's pause here — feel "
                "free to ask me something else, or say you'd like to open a ticket to try again."
            )
            return {
                **state,
                "employee_email": None,
                "verified": False,
                "response": message,
            }
        email = interrupt({"prompt": reason})
        is_valid, reason = verification.validate_email_format_and_domain(email)

    ok, msg = verification.start_verification(email)
    if not ok:
        return {**state, "response": msg, "employee_email": None, "verified": False}

    code = interrupt({"prompt": msg})
    verified_ok, confirm_msg, outcome = verification.confirm_verification(email, code)
    invalid_code_attempts = 0
    while not verified_ok:
        # Real bug this guards against: with no retry loop here (unlike the email
        # step above), a single wrong code ended the turn immediately — meaning the
        # graph was no longer paused, so the employee's *next* message (their actual
        # correct code, retyped) went through a brand-new invocation starting at
        # router_node. Router_node only ever sees a bare 6-digit string with zero
        # context that we're expecting an OTP code, so it misclassified it (e.g. as
        # ticket_status) and overwrote `state["intent"]` — meaning once verification
        # *did* eventually succeed, `route_after_identity` sent the employee to the
        # wrong node entirely (listing tickets instead of creating one). Keeping the
        # retry inside this same interrupt()/resume chain, mirroring the email retry
        # loop above, avoids router_node ever seeing the code at all.
        if outcome in ("expired", "no_pending_code"):
            # Guessing again can never succeed once the code itself is gone — end the
            # turn so the employee can explicitly ask for a new one, rather than
            # looping on a code that will never validate.
            return {**state, "employee_email": None, "verified": False, "response": confirm_msg}

        invalid_code_attempts += 1
        # A reply with no digits at all almost certainly isn't an attempted code —
        # most likely "no"/"cancel" or an unrelated new question typed instead (this
        # is the actual scenario that surfaced this bug). Bail out immediately for
        # that case rather than spending the retry budget on it; a wrong-but-numeric
        # guess still gets the full budget, since that's a plausible typo/mis-read.
        clearly_not_a_code = not any(ch.isdigit() for ch in code)
        if clearly_not_a_code or invalid_code_attempts > _MAX_INVALID_OTP_ATTEMPTS:
            message = (
                "That doesn't look like a verification code — if you meant to ask "
                "something else, go ahead; otherwise let me know the code to continue."
                if clearly_not_a_code
                else "I'm still not getting the right code from you. Let's pause here — "
                "feel free to ask me something else, or say you'd like a new code."
            )
            return {**state, "employee_email": None, "verified": False, "response": message}

        code = interrupt({"prompt": confirm_msg})
        verified_ok, confirm_msg, outcome = verification.confirm_verification(email, code)

    memory_summary = memory_store.get_summary(email)
    if memory_summary:
        confirm_msg += " I recall some context from your last conversation."

    return {
        **state,
        "employee_email": email,
        "verified": True,
        "memory_summary": memory_summary,
        "response": confirm_msg,
    }


def _remember(email: str, note: str) -> None:
    """Append a short note to the employee's rolling cross-session summary.
    Stores a summary line, not the raw conversation, to limit retained PII."""
    prior = memory_store.get_summary(email) or ""
    stamp = datetime.now(UTC).date().isoformat()
    memory_store.update_summary(email, f"{prior}\n- {stamp}: {note}".strip())


def route_after_identity(state: GraphState) -> str:
    """Only proceed into the intent-appropriate action once verified (dispatching
    on the intent the router — or the KB-query low-confidence handoff — set);
    otherwise end the turn so the employee's next message (e.g. retrying the OTP)
    re-enters this same gate."""
    if not state.get("verified"):
        return "end"
    return state.get("intent", "ticket_creation")


_AFFIRMATIVE_PHRASES = ("yes", "yep", "yeah", "confirm", "go ahead", "sure", "do it", "ok", "okay", "correct")
# Short typos/shorthand for "yes" ("ye", "y", ...) — matched by *exact* equality against
# the whole normalized message, never as a substring like _AFFIRMATIVE_PHRASES. Real bug
# this guards against: "ye" (a typo for "yes") wasn't a substring of any _AFFIRMATIVE_PHRASES
# entry, so it fell through as "not affirmative" and got treated as revision feedback
# instead — triggering a pointless LLM "regeneration" that just slightly reworded the same
# draft. These can't be added to _AFFIRMATIVE_PHRASES's substring check instead: "ye" is a
# substring of unrelated words like "yet" (e.g. "not yet" — a decline, not a confirmation).
_AFFIRMATIVE_SHORT_EXACT = {"y", "ye", "ya", "yea", "yup", "aye"}
_NEGATIVE_PREFIXES = ("no", "nope", "don't", "do not", "cancel", "wait", "hold on")


def _looks_affirmative(text: str) -> bool:
    """Substring match rather than exact match, so natural phrasing like
    'yes, go ahead' or 'sure, that works' is recognized — with a negation
    guard so 'no, wait' isn't misread as affirmative via a trailing 'wait'."""
    normalized = text.strip().lower().rstrip(".!?")
    if any(normalized == neg or normalized.startswith(neg + " ") or normalized.startswith(neg + ",") for neg in _NEGATIVE_PREFIXES):
        return False
    if normalized in _AFFIRMATIVE_SHORT_EXACT:
        return True
    return any(phrase in normalized for phrase in _AFFIRMATIVE_PHRASES)


_BARE_DECLINE_FILLERS = {"thanks", "thank you", "thanks anyway", "for now", "not now", "not yet"}


def _extract_revision_feedback(text: str) -> str | None:
    """If a decline reply carries actual content beyond a bare "no"/"cancel", return it as
    feedback to regenerate the ticket draft from; otherwise None (nothing to act on, so the
    caller falls back to a generic "let me know what to change" prompt). A trailing filler
    like "no thanks" must not count as feedback — the remainder after the negative prefix
    ("thanks") isn't an instruction to act on."""
    normalized = text.strip().rstrip(".!?")
    lowered = normalized.lower()
    for neg in _NEGATIVE_PREFIXES:
        if lowered == neg:
            return None
        if lowered.startswith(neg + " ") or lowered.startswith(neg + ","):
            remainder = normalized[len(neg) :].lstrip(", ").strip()
            if not remainder or remainder.lower() in _BARE_DECLINE_FILLERS:
                return None
            return remainder
    return normalized or None


def _draft_fields_or_fallback(context: str, category: str) -> tuple[str, str, str]:
    """LLM-generated (summary, description, priority) for a *new* ticket draft, degrading to
    a naive truncation of the raw context if the LLM is unavailable — ticket
    creation must still work even when this drafting enhancement can't run."""
    try:
        fields = ticket_service.generate_ticket_draft_fields(context=context, category=category)
        return fields.summary, fields.description, fields.priority
    except LLMUnavailableError:
        summary = context if len(context) <= 80 else context[:77] + "..."
        return summary, context, "Medium"


_MAX_TICKET_REVISIONS = 3


def ticket_creation_node(state: GraphState) -> GraphState:
    """Gathers an LLM-drafted summary/description/priority (rather
    than reusing the raw message verbatim as both fields), requires explicit confirmation
    (interrupt()) before submitting, and reports the Jira key or a failure message that
    preserves the gathered draft for retry.

    If the employee declines with actual feedback (e.g. "no, it's about my mouse, not my
    keyboard") rather than a bare "no"/"cancel", the draft is regenerated incorporating
    that feedback, re-confirmed, and the turn ends there — bounded by
    _MAX_TICKET_REVISIONS across however many separate turns the negotiation takes.

    Deliberately NOT a while-loop of repeated interrupt() calls within one execution:
    LangGraph replays a node from the top on every interrupt()/resume (confirmed
    elsewhere in this file), re-running every line above the next unresolved interrupt().
    A revise-in-place while loop would re-invoke the (real, paid) draft-generation LLM
    call on every replay, multiplying API calls roughly with the square of how many
    revision rounds have happened — a real cost/latency problem, not just a test
    artifact (this was caught by a test needing far more mocked calls than expected).

    Once a draft exists, this node also never calls interrupt() a second time — the
    message that routed a later turn back here (via router_node's pending-draft hint,
    since ending the turn means the *next* reply is a fresh invocation through
    router_node again, not a resume of anything) is itself treated directly as the
    confirm/decline/edit reply. Re-asking via a second interrupt() here would silently
    ignore that reply and make the employee confirm the same draft twice.
    """
    category = state.get("category") or "IT"
    # `ticket_context` (set once, by whichever node first identified the issue — see
    # GraphState.ticket_context) is the reliable source here, not `_last_user_message`:
    # by the time this node runs, `messages` may have already advanced past the actual
    # issue description to an email address or OTP code from an intervening
    # verification retry. `answer`/`_last_user_message` remain as defensive fallbacks
    # only for the unexpected case ticket_context wasn't set.
    context = state.get("ticket_context") or state.get("answer") or _last_user_message(state)
    requesting_email = state["employee_email"]

    draft = state.get("ticket_draft")
    if not draft:
        summary, description, priority = _draft_fields_or_fallback(context, category)
        draft = ticket_service.build_ticket_draft(
            requester_email=requesting_email,
            category=category,
            summary=summary,
            description=description,
            priority=priority,
        )
        # Same-turn hand-off from kb_agent_node (e.g. an already-verified employee
        # asking an unanswerable question) sets `state["response"]` to the KB
        # agent's explanation before routing here. Without prepending it, that
        # explanation is silently dropped and the employee only ever sees "Here's
        # what I'll submit" with no context for why a ticket is being offered.
        lead_in = f"{state['response']}\n\n" if state.get("response") else ""
        confirmation_text = interrupt({"prompt": f"{lead_in}{ticket_service.render_confirmation_summary(draft)}"})
    else:
        confirmation_text = _last_user_message(state)

    if not _looks_affirmative(confirmation_text):
        feedback = _extract_revision_feedback(confirmation_text)
        revisions = state.get("ticket_revision_count", 0)
        if feedback and revisions < _MAX_TICKET_REVISIONS:
            try:
                fields = ticket_service.generate_ticket_draft_fields(
                    context=context, category=category, previous_draft=draft, feedback=feedback
                )
                draft = ticket_service.build_ticket_draft(
                    requester_email=requesting_email,
                    category=category,
                    summary=fields.summary,
                    description=fields.description,
                    priority=fields.priority,
                )
                response = (
                    f"Got it — here's the updated draft:\n\n{ticket_service.render_confirmation_summary(draft)}"
                )
            except LLMUnavailableError:
                response = (
                    "I'm having trouble updating the draft right now — here's what I have so far:"
                    f"\n\n{ticket_service.render_confirmation_summary(draft)}"
                )
            log_action(requesting_email, AuditAction.ESCALATION, target=draft["summary"], outcome="not_confirmed")
            return {
                **state,
                "ticket_draft": draft,
                "ticket_revision_count": revisions + 1,
                "response": response,
            }

        log_action(requesting_email, AuditAction.ESCALATION, target=draft["summary"], outcome="not_confirmed")
        return {
            **state,
            "ticket_draft": draft,
            "response": "No problem — I've kept your details. Let me know what to change, or say "
            "'go ahead' when you're ready.",
        }

    ok, result, message = ticket_service.submit_ticket(draft)
    log_action(
        requesting_email,
        AuditAction.TICKET_CREATED if ok else AuditAction.ESCALATION,
        target=result["key"] if ok else draft["summary"],
        outcome="success" if ok else "failed",
    )
    if ok:
        _remember(requesting_email, f"Raised ticket {result['key']}: {draft['summary']}")
    return {
        **state,
        "ticket_draft": None if ok else draft,
        "ticket_context": None if ok else state.get("ticket_context"),
        "ticket_revision_count": 0 if ok else state.get("ticket_revision_count", 0),
        "ticket_result": result,
        "response": message,
    }


_TICKET_KEY_RE = re.compile(r"\b([A-Za-z][A-Za-z0-9]+-\d+)\b")


def ticket_status_node(state: GraphState) -> GraphState:
    """Looks up a specific ticket if the message contains a Jira-style
    key (e.g. SMARTDESK-123), otherwise lists all of the verified employee's tickets."""
    query = _last_user_message(state)
    requesting_email = state["employee_email"]
    match = _TICKET_KEY_RE.search(query.upper())

    if match:
        jira_key = match.group(1)
        ticket, message = ticket_service.get_ticket_status(jira_key, requesting_email)
        log_action(
            requesting_email,
            AuditAction.TICKET_STATUS_LOOKUP,
            target=jira_key,
            outcome="found" if ticket else "not_found_or_not_owned",
        )
        return {**state, "ticket_status_result": ticket, "response": message}

    tickets, message = ticket_service.list_my_tickets(requesting_email)
    log_action(
        requesting_email,
        AuditAction.TICKET_STATUS_LOOKUP,
        target="list_my_tickets",
        outcome=f"{len(tickets)}_found",
    )
    return {**state, "ticket_status_result": tickets, "response": message}
