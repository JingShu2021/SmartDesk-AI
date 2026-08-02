"""Streamlit entrypoint for the SmartDesk AI IT & HR Help Desk Agent.

Interrupt/resume: each chat message maps to one graph invocation. If the
previous turn left the graph paused mid-node (OTP prompt, ticket-creation
confirmation — src/graph/nodes.py), the next user message resumes it via
`Command(resume=...)` instead of starting a fresh turn.
"""

from __future__ import annotations

import uuid

import streamlit as st
from langgraph.types import Command

from src.graph.checkpointer import get_checkpointer
from src.graph.graph import build_graph

st.set_page_config(page_title="SmartDesk AI Help Desk", page_icon="🛠️")


def _init_session_state() -> None:
    """Initialize the session state with default values."""
    defaults = {
        "employee_email": None,
        "verified": False,
        "messages": [],
        "pending_ticket_draft": None,
        "pending_verification": None,
        "thread_id": str(uuid.uuid4()),
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


@st.cache_resource
def _get_compiled_graph():
    return build_graph().compile(checkpointer=get_checkpointer())


def _pending_interrupt(app, config):
    """Find an unresolved interrupt, if any.

    Deliberately checks `state.tasks[*].interrupts` rather than `state.next`:
    when a single node makes multiple sequential interrupt() calls (e.g.
    identity_verification_node asking for email, then for the OTP code),
    `state.next` can report empty even though a task still has a genuinely
    unresolved interrupt — confirmed by direct testing against this
    langgraph version. Task-level interrupts are the reliable signal.
    """
    state = app.get_state(config)
    for task in state.tasks:
        if task.interrupts:
            return task.interrupts[0]
    return None


def _is_paused(app, config) -> bool:
    return _pending_interrupt(app, config) is not None


def _current_interrupt_prompt(app, config) -> str | None:
    interrupt_ = _pending_interrupt(app, config)
    return interrupt_.value.get("prompt") if interrupt_ else None


def main() -> None:
    _init_session_state()
    st.title("SmartDesk AI — IT & HR Help Desk")

    for turn in st.session_state.messages:
        with st.chat_message(turn["role"]):
            st.markdown(turn["content"])

    user_input = st.chat_input("Ask an IT or HR question…")
    if not user_input:
        return

    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    app = _get_compiled_graph()
    config = {"configurable": {"thread_id": st.session_state.thread_id}}

    if _is_paused(app, config):
        result = app.invoke(Command(resume=user_input), config=config)
    else:
        result = app.invoke(
            {
                "messages": st.session_state.messages,
                "employee_email": st.session_state.employee_email,
                "verified": st.session_state.verified,
            },
            config=config,
        )

    st.session_state.employee_email = result.get("employee_email", st.session_state.employee_email)
    st.session_state.verified = result.get("verified", st.session_state.verified)

    if _is_paused(app, config):
        # Mid-flow prompt (OTP request, ticket-creation confirmation, etc.) —
        # the graph hasn't set `response` yet for this pause point.
        response_text = _current_interrupt_prompt(app, config) or "…"
    else:
        response_text = result.get("response") or "Sorry, something went wrong. Please try again."

    st.session_state.messages.append({"role": "assistant", "content": response_text})
    with st.chat_message("assistant"):
        st.markdown(response_text)


if __name__ == "__main__":
    main()
