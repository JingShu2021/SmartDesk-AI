"""LLM-based reranking stage for hybrid retrieval.

The initial retrieval (dense semantic + sparse keyword, fused by Reciprocal Rank Fusion
in retriever.py) ranks candidates by embedding similarity / term frequency alone — fast,
but coarse, since neither signal actually looks at the query and a candidate together.
Reranking asks an LLM to score each candidate against the query jointly, which is more
precise at the cost of one extra call per KB question. Reuses the existing OpenAI client
(no new dependency/vendor, no additional third-party data exposure beyond what's already
sent for chat/embeddings — a deliberate choice over a local cross-encoder model or a
third-party rerank API, matching this project's existing stance against sending
conversation data to another third party, e.g. the LangSmith rejection).
"""

from __future__ import annotations

from langchain_core.documents import Document
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from src.config import get_settings
from src.llm_utils import invoke_with_retry


class _RankedCandidate(BaseModel):
    index: int = Field(description="The candidate's 0-based index in the numbered list given")
    relevance_score: int = Field(
        description="0-10: how directly and fully this candidate answers the question. "
        "10 = fully and directly answers it, 0 = irrelevant."
    )


class _RerankResult(BaseModel):
    ranked: list[_RankedCandidate] = Field(
        description="Every candidate from the numbered list below, each scored exactly once."
    )


_RERANK_SYSTEM_PROMPT = """You are scoring knowledge-base passages for relevance to an
employee's question. For EACH numbered candidate below, assign a relevance_score from 0
(irrelevant) to 10 (fully and directly answers the question). Score every candidate
exactly once, using its own index number."""


def rerank_chunks(query: str, candidates: list[Document]) -> list[tuple[Document, float]]:
    """Returns `candidates` reordered by LLM-assessed relevance (best first), each paired
    with its score normalized to [0, 1] so callers can gate on it the same way as the
    prior raw-cosine-similarity score.

    May raise (network/LLM failure, propagated via invoke_with_retry's
    LLMUnavailableError) — reranking is an enhancement over the fused retrieval order,
    not a hard requirement, so callers should catch this and degrade to that order rather
    than losing retrieval entirely over a reranker failure (NFR-006/007).
    """
    if not candidates:
        return []

    numbered = "\n\n".join(f"[{i}] {doc.page_content}" for i, doc in enumerate(candidates))
    settings = get_settings()
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0, api_key=settings.openai_api_key)
    structured_llm = llm.with_structured_output(_RerankResult)
    result: _RerankResult = invoke_with_retry(
        structured_llm, f"{_RERANK_SYSTEM_PROMPT}\n\nQuestion: {query}\n\nCandidates:\n{numbered}"
    )

    scored = [
        (candidates[item.index], item.relevance_score / 10)
        for item in result.ranked
        if 0 <= item.index < len(candidates)
    ]
    scored.sort(key=lambda pair: pair[1], reverse=True)
    return scored
