"""Hybrid retrieval + two-signal confidence gate.

Retrieval is hybrid: dense/semantic search (Chroma) and sparse/keyword search (SQLite
FTS5, src/rag/keyword_search.py) are merged by Reciprocal Rank Fusion, then the fused
candidate pool is reranked by an LLM that scores the actual query against each candidate
jointly (src/rag/rerank.py) — a bi-encoder retrieves fast but coarsely; a reranker is
slower but more precise. Reranking is an enhancement, not a hard dependency: a failure
there degrades to the RRF-fused order rather than losing retrieval entirely.

Confidence gate — Signal 1: top result's (now reranked) relevance score must clear
SIMILARITY_THRESHOLD. Signal 2: the generation model is asked to self-report whether the
provided context actually answers the question. Both must agree before the agent answers
directly; otherwise the caller should fall back to ticket creation (User Story 2).
"""

from __future__ import annotations

from langchain_core.documents import Document
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from src.config import get_settings
from src.llm_utils import invoke_with_retry
from src.rag import keyword_search, rerank
from src.rag.vectorstore import get_kb_store

# Reranked relevance score (0-1, from rerank.py) must clear this to be treated as
# confident — no longer a raw cosine similarity score, so this isn't directly comparable
# to the old 0.25 cosine threshold; tune with real data.
SIMILARITY_THRESHOLD = 0.5
TOP_K = 4  # final number of chunks retained after reranking, fed to the answer LLM

# How many candidates each retrieval method contributes to the fused pool before
# reranking narrows it back down to TOP_K — wider than TOP_K so a chunk that ranks
# modestly on embedding similarity or term overlap alone, but is actually the best
# answer, still has a chance to surface once the reranker looks at it directly.
SEMANTIC_CANDIDATE_K = 10
KEYWORD_CANDIDATE_K = 10
RERANK_CANDIDATE_LIMIT = 8
RRF_K = 60  # standard Reciprocal Rank Fusion smoothing constant


class GroundedAnswer(BaseModel):
    answer: str = Field(
        description="If the context clearly and fully answers the question, a direct answer using "
        "ONLY the given context. If it does NOT fully answer the question, instead briefly state "
        "what relevant information (if any) is available and what specifically is missing — e.g. "
        "'The VPN Guide says to contact the IT Service Desk but doesn't list a phone number' — so "
        "the employee understands why a ticket is needed rather than getting a generic 'I don't "
        "know.' Never guess or invent information not present in the context. Phrase this "
        "naturally, as if speaking directly to the employee: refer to 'our knowledge base' or the "
        "specific guide by name (e.g. 'the Benefits Guide'). Never say 'the provided context', "
        "'the given context/text', or other meta-references to how the information was supplied "
        "to you — the employee has no idea what 'context' means here."
    )
    confident: bool = Field(
        description="True only if `answer` fully and directly answers the question with no gaps"
    )


_ANSWER_SYSTEM_PROMPT = """You are an IT/HR help desk assistant. Answer the employee's question
using ONLY the provided knowledge-base context. If the context does not clearly and fully answer
the question, set confident=false and do not guess or invent information not present in the
context — this is a hard requirement (no hallucinated policy answers). Never expose the internal
mechanics of how this information was retrieved (e.g. never say "the provided context" or "the
given text") — talk about "our knowledge base" or the specific guide by name instead, as you
would when speaking naturally to a colleague."""


def _reciprocal_rank_fusion(
    semantic_results: list[tuple[Document, float]], keyword_rows: list[dict]
) -> list[Document]:
    """Merges dense (semantic) and sparse (keyword/BM25) result rankings by *rank
    position* rather than raw score — cosine similarity and BM25 scores aren't on a
    comparable scale, so combining them directly would need ad-hoc normalization; RRF
    sidesteps that entirely. Returns Documents ordered by fused score, deduplicated by
    `chunk_id` (a candidate appearing in both lists gets both contributions, which is
    the intended effect — it's a stronger signal than appearing in only one).
    """
    scores: dict[str, float] = {}
    docs: dict[str, Document] = {}

    for rank, (doc, _score) in enumerate(semantic_results):
        chunk_id = doc.metadata.get("chunk_id")
        if not chunk_id:
            continue
        scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank + 1)
        docs.setdefault(chunk_id, doc)

    for rank, row in enumerate(keyword_rows):
        chunk_id = row["chunk_id"]
        scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank + 1)
        docs.setdefault(
            chunk_id,
            Document(
                page_content=row["content"],
                metadata={
                    "chunk_id": chunk_id,
                    "article_id": row["article_id"],
                    "category": row["category"],
                    "title": row["title"],
                    "subcategory": row["subcategory"],
                    "last_updated": row["last_updated"],
                    "source": row["source"],
                },
            ),
        )

    ranked_ids = sorted(scores, key=lambda cid: scores[cid], reverse=True)
    return [docs[chunk_id] for chunk_id in ranked_ids]


def retrieve_chunks(query: str, category: str, k: int = TOP_K) -> list[tuple[Document, float]]:
    """Hybrid retrieval: dense semantic search + sparse keyword search, merged
    by Reciprocal Rank Fusion, then reranked by an LLM over the fused candidate pool.
    Returns up to `k` (Document, relevance_score) pairs — `relevance_score` is the
    reranker's normalized [0, 1] score (or, if reranking fails, a rank-derived
    placeholder — see below), not a raw cosine similarity score.
    """
    store = get_kb_store()
    semantic_results = store.similarity_search_with_relevance_scores(
        query, k=SEMANTIC_CANDIDATE_K, filter={"category": category}
    )
    keyword_rows = keyword_search.search(query, category, k=KEYWORD_CANDIDATE_K)
    fused = _reciprocal_rank_fusion(semantic_results, keyword_rows)
    candidates = fused[:RERANK_CANDIDATE_LIMIT]
    if not candidates:
        return []

    try:
        return rerank.rerank_chunks(query, candidates)[:k]
    except Exception:  # noqa: BLE001 — reranking is an enhancement; degrade to fused order
        # Placeholder scores derived from fused rank position (not a real relevance
        # measure) so a reranker outage still yields a usable, consistently-ordered
        # result instead of losing retrieval entirely over it.
        return [(doc, max(0.0, 1.0 - i * 0.1)) for i, doc in enumerate(candidates)][:k]


def answer_question(query: str, category: str) -> dict:
    """Return {"answer", "sources", "confident"}. `confident=False` means the caller
    should escalate to ticket creation rather than surface `answer` to the employee.

    Retries transient embedding/LLM failures; if the KB service is
    still unreachable after retrying, degrades to the same `confident=False` shape a
    genuine "don't know" answer would produce — the caller's existing ticket-creation
    fallback (kb_agent_node) doubles as the recovery path, so no separate dead-end is
    needed here.
    """
    try:
        results = retrieve_chunks(query, category)

        if not results or results[0][1] < SIMILARITY_THRESHOLD:
            return {"answer": None, "sources": [], "confident": False}

        # Only the top chunk is guaranteed to clear SIMILARITY_THRESHOLD by the
        # check above — chunks 2..k from a `k`-sized retrieval aren't
        # individually gated. Filtering here (rather than using all `k`
        # unconditionally) matters most for a small KB, where "top k" can
        # amount to nearly the whole category regardless of relevance,
        # producing citations for articles the answer never actually drew on.
        relevant_results = [(doc, score) for doc, score in results if score >= SIMILARITY_THRESHOLD]

        context = "\n\n---\n\n".join(doc.page_content for doc, _score in relevant_results)
        sources = sorted({doc.metadata.get("title", "Untitled") for doc, _score in relevant_results})

        settings = get_settings()
        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0, api_key=settings.openai_api_key)
        structured_llm = llm.with_structured_output(GroundedAnswer)
        result: GroundedAnswer = invoke_with_retry(
            structured_llm, f"{_ANSWER_SYSTEM_PROMPT}\n\nContext:\n{context}\n\nQuestion: {query}"
        )
    except Exception:  # noqa: BLE001 — retrieval/embedding/LLM outage all degrade the same way
        return {"answer": None, "sources": [], "confident": False}

    return {
        # Keep `answer` even when not confident — it may contain a specific,
        # helpful partial explanation (e.g. "the VPN Guide mentions the IT
        # Service Desk but doesn't list a phone number") that the caller can
        # surface instead of a generic "I don't know" (kb_agent_node). Only
        # `sources`/citations are withheld for an unconfident answer, since we
        # don't want to claim full grounding for something that isn't.
        "answer": result.answer,
        "sources": sources if result.confident else [],
        "confident": result.confident,
    }
