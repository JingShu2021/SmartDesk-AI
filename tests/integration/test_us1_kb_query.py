"""Tests for User Story 1 (Knowledge-Base Query).

Two layers, deliberately kept separate:
- test_kb_query_* below mock `src.graph.nodes.answer_question` directly to validate
  *graph wiring* (citation formatting, confident -> end vs. not-confident -> identity_gate
  handoff) without depending on toy-embedding similarity happening to clear/miss
  retriever.SIMILARITY_THRESHOLD — that dependency made this test fragile (e.g. "forgot"
  vs "forgotten" share no token in a bag-of-words toy embedding) and is the wrong thing
  for this test to be asserting on anyway.
- test_ingestion_populates_kb_scoped_by_category below exercises the real
  ingest -> Chroma -> FTS5 -> category-filtered hybrid-retrieve path with a toy embedding,
  to validate that plumbing structurally (the LLM reranking stage is mocked as a
  pass-through so the test stays fast/offline). Neither test calls OpenAI for real — run
  tests/eval/run_eval.py with a real OPENAI_API_KEY to evaluate live model quality.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


def _build_app():
    from src.graph.checkpointer import get_checkpointer
    from src.graph.graph import build_graph

    return build_graph().compile(checkpointer=get_checkpointer())


def test_kb_query_confident_answer_includes_citation():
    fake_router_decision = MagicMock(intent="kb_query", category="IT", spans_multiple_topics=False)

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.answer_question") as mock_answer_question,
        patch("src.graph.nodes.cache.get_cached_answer", return_value=None),
        patch("src.graph.nodes.cache.store_answer"),
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_answer_question.return_value = {
            "answer": "Go to https://password.example.com/reset and enter your employee email.",
            "sources": ["Resetting your network password"],
            "confident": True,
        }

        app = _build_app()
        result = app.invoke(
            {"messages": [{"role": "user", "content": "I forgot my Windows password"}]},
            config={"configurable": {"thread_id": "test-us1-1"}},
        )

    assert result["intent"] == "kb_query"
    assert result["confident"] is True
    assert "password.example.com" in result["response"]
    assert "Source:" in result["response"]
    assert "Resetting your network password" in result["response"]


def test_kb_query_low_confidence_hands_off_to_identity_gate():
    """Also covers the specific partial-explanation UX fix: a real bug meant the
    KB agent's escalation message (generic or, better, a specific partial
    explanation from the LLM — e.g. 'the VPN Guide mentions the IT Service Desk
    but no phone number') was silently dropped from the UI entirely, since the
    same-turn hand-off into identity_gate's interrupt() only ever displayed
    that interrupt's own prompt. It must now be prepended to that prompt."""
    fake_router_decision = MagicMock(intent="kb_query", category="IT", spans_multiple_topics=False)

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.answer_question") as mock_answer_question,
        patch("src.graph.nodes.cache.get_cached_answer", return_value=None),
        patch("src.graph.nodes.cache.store_answer"),
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_answer_question.return_value = {
            "answer": "The VPN Guide mentions the IT Service Desk but doesn't list a phone number.",
            "sources": [],
            "confident": False,
        }

        app = _build_app()
        config = {"configurable": {"thread_id": "test-us1-2"}}
        result = app.invoke(
            {"messages": [{"role": "user", "content": "what's the phone number for the IT Service Desk?"}]},
            config=config,
        )

        assert result["confident"] is False
        assert result["intent"] == "ticket_creation"  # kb_agent_node overrides intent
        # Low confidence hands off into identity_gate within the same turn (ticket
        # creation requires a verified employee, US2) — graph pauses asking for email,
        # and the specific partial explanation must be prepended, not dropped.
        state = app.get_state(config)
        assert state.tasks and state.tasks[0].interrupts
        prompt = state.tasks[0].interrupts[0].value["prompt"]
        assert "email" in prompt.lower()
        assert "IT Service Desk" in prompt
        assert "phone number" in prompt


def test_multiple_topics_in_one_message_asks_employee_to_split_instead_of_answering():
    """Real bug this guards against: a message bundling two unrelated questions
    (e.g. an unanswerable IT question + an unanswerable HR question) got
    classified into a single category, and on escalation both questions were
    crammed into one ticket under whichever category happened to be picked.
    When the router flags spans_multiple_topics, the turn must end immediately
    — asking the employee to split their message — without ever running
    kb_query/identity_gate/ticket_creation for the combined mess."""
    fake_router_decision = MagicMock(
        intent="kb_query", category="HR", spans_multiple_topics=True
    )

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.answer_question") as mock_answer_question,
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )

        app = _build_app()
        config = {"configurable": {"thread_id": "test-us1-multi"}}
        result = app.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": "Can I connect two devices to the VPN, and what's the "
                        "parental leave policy?",
                    }
                ]
            },
            config=config,
        )

        state = app.get_state(config)

    assert result["intent"] == "multiple_topics"
    assert "one at a time" in result["response"].lower()
    # Turn ended cleanly — no pending interrupt, and kb_query (so also no
    # retrieval/ticket-creation) never ran for the combined message.
    assert not (state.tasks and state.tasks[0].interrupts)
    mock_answer_question.assert_not_called()


def test_off_topic_greeting_gets_a_fixed_reply_without_running_kb_query():
    """Real bug this guards against: a casual message like "how are you doing" was
    classified as kb_query and run through retrieval, where the low SIMILARITY_THRESHOLD
    (0.25) let some loosely-related KB chunk clear the confidence gate — producing a
    generic, ungrounded reply that still carried a "_Source: ..._" citation implying it
    came from that document. Off-topic messages must be recognized by the router and
    handled with a fixed reply, without kb_query (so also no retrieval/citation) ever
    running."""
    fake_router_decision = MagicMock(
        intent="off_topic",
        category="IT",
        spans_multiple_topics=False,
        off_topic_reply="I'm doing well, thanks for asking! What can I help you with?",
    )

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.answer_question") as mock_answer_question,
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )

        app = _build_app()
        config = {"configurable": {"thread_id": "test-us1-off-topic"}}
        result = app.invoke(
            {"messages": [{"role": "user", "content": "how are you doing"}]},
            config=config,
        )
        state = app.get_state(config)

    assert result["intent"] == "off_topic"
    assert result["response"] == "I'm doing well, thanks for asking! What can I help you with?"
    assert "Source:" not in result["response"]
    assert not (state.tasks and state.tasks[0].interrupts)
    mock_answer_question.assert_not_called()


def test_off_topic_reply_falls_back_to_a_fixed_message_if_the_model_leaves_it_empty():
    """If the model leaves off_topic_reply empty (schema default), a fixed reply is
    still shown rather than an empty response bubble."""
    fake_router_decision = MagicMock(
        intent="off_topic", category="IT", spans_multiple_topics=False, off_topic_reply=""
    )

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.answer_question") as mock_answer_question,
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )

        app = _build_app()
        result = app.invoke(
            {"messages": [{"role": "user", "content": "lol"}]},
            config={"configurable": {"thread_id": "test-us1-off-topic-fallback"}},
        )

    assert result["intent"] == "off_topic"
    assert result["response"]  # non-empty fallback, not a blank reply
    mock_answer_question.assert_not_called()


def test_single_request_touching_both_it_and_hr_is_not_treated_as_multiple_topics():
    """The router's spans_multiple_topics flag must not fire for one coherent
    request that happens to touch both domains (spec.md Edge Cases: 'my HR
    portal login isn't working') — only for genuinely separate, unrelated asks."""
    fake_router_decision = MagicMock(
        intent="kb_query", category="IT", spans_multiple_topics=False
    )

    with (
        patch("src.graph.nodes._get_llm") as mock_router_llm,
        patch("src.graph.nodes.answer_question") as mock_answer_question,
        patch("src.graph.nodes.cache.get_cached_answer", return_value=None),
        patch("src.graph.nodes.cache.store_answer"),
    ):
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )
        mock_answer_question.return_value = {
            "answer": "Try resetting your SSO password.",
            "sources": ["HR Portal Login"],
            "confident": True,
        }

        app = _build_app()
        result = app.invoke(
            {"messages": [{"role": "user", "content": "my HR portal login isn't working"}]},
            config={"configurable": {"thread_id": "test-us1-single-dual-domain"}},
        )

    assert result["intent"] == "kb_query"
    mock_answer_question.assert_called_once()


def test_stale_response_from_a_past_turn_does_not_leak_into_a_later_identity_prompt():
    """Regression test for a real risk identified while fixing the above: `response`
    persists across separate graph invocations under LangGraph's checkpointing (a
    node that doesn't overwrite it just keeps whatever was there from an earlier
    turn — confirmed by direct testing). router_node clears `response` at the start
    of every new turn specifically so identity_verification_node can't accidentally
    surface a stale, unrelated message from a past turn as if it were this turn's
    lead-in."""
    fake_router_decision = MagicMock(intent="ticket_status", category="IT", spans_multiple_topics=False)
    config = {"configurable": {"thread_id": "test-us1-3"}}

    with patch("src.graph.nodes._get_llm") as mock_router_llm:
        mock_router_llm.return_value.with_structured_output.return_value.invoke.return_value = (
            fake_router_decision
        )

        app = _build_app()
        # Seed state as if a much earlier, unrelated turn left a message behind
        # (e.g. a KB escalation note, or any other prior response) without going
        # through the normal flow — directly simulating stale checkpoint state.
        app.update_state(
            config, {"response": "STALE MESSAGE FROM AN UNRELATED PAST TURN", "verified": False}
        )

        app.invoke(
            {"messages": [{"role": "user", "content": "what's the status of my ticket?"}]},
            config=config,
        )

        state = app.get_state(config)
        assert state.tasks and state.tasks[0].interrupts
        prompt = state.tasks[0].interrupts[0].value["prompt"]

    assert "STALE MESSAGE" not in prompt
    assert "email" in prompt.lower()


def test_ingestion_populates_kb_scoped_by_category():
    """Structural check of the real ingest -> Chroma + FTS5 -> category-filtered hybrid
    retrieve path, independent of the confidence-gate/graph
    tests above. The LLM reranking stage is mocked as an order-preserving pass-through —
    this test is about the retrieval *plumbing* (category scoping, hybrid fusion wiring),
    not reranking quality, which tests/eval/run_eval.py covers against a real model."""
    with patch("src.rag.vectorstore.OpenAIEmbeddings") as mock_emb_cls:
        inst = mock_emb_cls.return_value
        inst.embed_documents.side_effect = lambda texts: [[1.0, 0.0] for _ in texts]
        inst.embed_query.side_effect = lambda text: [1.0, 0.0]

        import src.rag.vectorstore as vs

        vs.get_embeddings.cache_clear()
        vs.get_kb_store.cache_clear()

        from src.rag.ingest import ingest_directory
        from src.rag.retriever import RERANK_CANDIDATE_LIMIT, retrieve_chunks

        n_it = ingest_directory("kb_source_docs/it", "IT")
        n_hr = ingest_directory("kb_source_docs/hr", "HR")
        assert n_it > 0
        assert n_hr > 0

        with patch(
            "src.rag.retriever.rerank.rerank_chunks",
            side_effect=lambda query, candidates: [(doc, 1.0) for doc in candidates],
        ):
            # k=50 deliberately exceeds RERANK_CANDIDATE_LIMIT — requesting more than
            # the fused candidate pool holds must not error, just cap at the pool size
            # (hybrid retrieval no longer returns "the whole category" for a large k).
            it_results = retrieve_chunks("anything", "IT", k=50)
            hr_results = retrieve_chunks("anything", "HR", k=50)

        assert all(doc.metadata["category"] == "IT" for doc, _score in it_results)
        assert all(doc.metadata["category"] == "HR" for doc, _score in hr_results)
        assert 0 < len(it_results) <= RERANK_CANDIDATE_LIMIT
        assert 0 < len(hr_results) <= RERANK_CANDIDATE_LIMIT
