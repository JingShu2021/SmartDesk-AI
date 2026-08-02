"""LangGraph definition: router -> {kb_query, identity_gate -> {ticket_creation, ticket_status}}. 

Node/edge summary:
- router: classifies intent + category
- kb_query: IT/HR knowledge-base agent; on low confidence, hands off into identity_gate
  with intent overridden to ticket_creation
- identity_gate: OTP email verification, shared by ticket_creation and ticket_status;
  re-entered on retry since unverified turns end here
- ticket_creation: gathers + confirms + submits a Jira ticket
- ticket_status: looks up/lists the employee's own tickets

router also short-circuits straight to END for three non-happy-path cases: `llm_unavailable`,
`multiple_topics` — a message bundling two or more distinct, unrelated
questions is rejected with a request to split them, rather than silently classifying the whole
thing into one category and (on escalation) creating a single mixed-topic ticket — and
`off_topic` — greetings/small talk get a fixed reply with no citation, rather than being run
through kb_query where a loosely-related KB chunk could clear the confidence gate and produce
an ungrounded, falsely-cited answer.
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from src.graph.nodes import (identity_verification_node, kb_agent_node,
                             route_after_identity, route_after_kb_query,
                             route_by_intent, router_node,
                             ticket_creation_node, ticket_status_node)
from src.graph.state import GraphState


def build_graph():
    """Construct the (uncompiled) StateGraph. Call `.compile(checkpointer=...)` to run it."""
    graph = StateGraph(GraphState)

    graph.add_node("router", router_node)
    graph.add_node("kb_query", kb_agent_node)
    graph.add_node("identity_gate", identity_verification_node)
    graph.add_node("ticket_creation", ticket_creation_node)
    graph.add_node("ticket_status", ticket_status_node)

    graph.add_edge(START, "router")
    graph.add_conditional_edges(
        "router",
        route_by_intent,
        {
            "kb_query": "kb_query",
            "ticket_creation": "identity_gate",
            "ticket_status": "identity_gate",
            "llm_unavailable": END,  # graceful fallback (router_node)
            "multiple_topics": END,  # ask the employee to split a multi-question message (router_node)
            "off_topic": END,  # greeting/small talk gets a reasonable reply, no KB citation (router_node)
        },
    )
    graph.add_conditional_edges(
        "kb_query",
        route_after_kb_query,
        {"identity_gate": "identity_gate", "end": END},
    )
    graph.add_conditional_edges(
        "identity_gate",
        route_after_identity,
        {"ticket_creation": "ticket_creation", "ticket_status": "ticket_status", "end": END},
    )
    graph.add_edge("ticket_creation", END)
    graph.add_edge("ticket_status", END)

    return graph
