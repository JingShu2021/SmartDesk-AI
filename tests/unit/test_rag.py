"""Unit tests for src/rag. Chroma/embedding isolation is handled 
by the autouse fixture in tests/conftest.py."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture
def fake_embeddings():
    """Deterministic toy embedding, sufficient for structural (not quality) checks."""
    with patch("src.rag.vectorstore.OpenAIEmbeddings") as mock_emb_cls:
        inst = mock_emb_cls.return_value
        inst.embed_documents.side_effect = lambda texts: [[1.0, 0.0] for _ in texts]
        inst.embed_query.side_effect = lambda text: [1.0, 0.0]

        import src.rag.vectorstore as vs

        vs.get_embeddings.cache_clear()
        vs.get_kb_store.cache_clear()
        vs.get_cache_store.cache_clear()
        yield


class TestIngestion:
    def test_ingest_directory_rejects_invalid_category(self, fake_embeddings, tmp_path):
        from src.rag.ingest import ingest_directory

        (tmp_path / "a.md").write_text("hello")
        with pytest.raises(ValueError):
            ingest_directory(str(tmp_path), "FINANCE")

    def test_ingest_directory_raises_on_no_matching_files(self, fake_embeddings, tmp_path):
        from src.rag.ingest import ingest_directory

        with pytest.raises(FileNotFoundError):
            ingest_directory(str(tmp_path), "IT")

    def test_ingest_directory_tags_category_and_subcategory(self, fake_embeddings, tmp_path):
        from src.rag.ingest import ingest_directory
        from src.rag.vectorstore import get_kb_store

        (tmp_path / "article.md").write_text("# Title\n\nSome body text.")
        ingest_directory(str(tmp_path), "HR", subcategory="Payroll & Comp")

        got = get_kb_store()._collection.get(where={"category": "HR"})
        assert len(got["ids"]) == 1
        assert got["metadatas"][0]["subcategory"] == "Payroll & Comp"
        assert got["metadatas"][0]["title"] == "Title"

    def test_ingest_directory_subcategory_optional(self, fake_embeddings, tmp_path):
        from src.rag.ingest import ingest_directory
        from src.rag.vectorstore import get_kb_store

        (tmp_path / "article.md").write_text("No heading here, just text.")
        ingest_directory(str(tmp_path), "IT")

        got = get_kb_store()._collection.get(where={"category": "IT"})
        assert got["metadatas"][0]["subcategory"] == ""

    def test_reingest_without_clear_existing_leaves_orphaned_chunks_on_shrink(
        self, fake_embeddings, tmp_path
    ):
        """Documents the upsert-only default behavior: add_texts matches by chunk
        index, so a file producing *fewer* chunks than before leaves the old
        excess chunks stale in the collection — exactly what clear_existing fixes."""
        from src.rag.ingest import ingest_directory
        from src.rag.vectorstore import get_kb_store

        article = tmp_path / "article.md"
        article.write_text("# Title\n\n" + ("word " * 500))
        ingest_directory(str(tmp_path), "IT")

        store = get_kb_store()
        before = store._collection.get(where={"category": "IT"})
        assert len(before["ids"]) > 1  # confirm it actually produced multiple chunks

        article.write_text("# Title\n\nmuch shorter now")
        ingest_directory(str(tmp_path), "IT")  # clear_existing defaults to False

        after = store._collection.get(where={"category": "IT"})
        assert len(after["ids"]) == len(before["ids"])  # orphaned chunks remain

    def test_clear_existing_removes_orphaned_chunks_on_shrink(self, fake_embeddings, tmp_path):
        from src.rag.ingest import ingest_directory
        from src.rag.vectorstore import get_kb_store

        article = tmp_path / "article.md"
        article.write_text("# Title\n\n" + ("word " * 500))
        ingest_directory(str(tmp_path), "IT")

        article.write_text("# Title\n\nmuch shorter now")
        n = ingest_directory(str(tmp_path), "IT", clear_existing=True)

        store = get_kb_store()
        after = store._collection.get(where={"category": "IT"})
        assert len(after["ids"]) == n == 1

    def test_clear_existing_removes_chunks_for_deleted_files(self, fake_embeddings, tmp_path):
        from src.rag.ingest import ingest_directory
        from src.rag.vectorstore import get_kb_store

        keep = tmp_path / "keep.md"
        doomed = tmp_path / "doomed.md"
        keep.write_text("# Keep\n\nstays around")
        doomed.write_text("# Doomed\n\nwill be deleted")
        ingest_directory(str(tmp_path), "IT")

        doomed.unlink()
        ingest_directory(str(tmp_path), "IT", clear_existing=True)

        store = get_kb_store()
        after = store._collection.get(where={"category": "IT"})
        article_ids = {m["article_id"] for m in after["metadatas"]}
        assert article_ids == {"keep.md"}

    def test_clear_existing_scoped_to_category_does_not_touch_other_category(
        self, fake_embeddings, tmp_path
    ):
        from src.rag.ingest import ingest_directory
        from src.rag.vectorstore import get_kb_store

        it_dir = tmp_path / "it"
        hr_dir = tmp_path / "hr"
        it_dir.mkdir()
        hr_dir.mkdir()
        (it_dir / "a.md").write_text("# IT Article\n\ncontent")
        (hr_dir / "a.md").write_text("# HR Article\n\ncontent")

        ingest_directory(str(it_dir), "IT")
        ingest_directory(str(hr_dir), "HR")

        # Re-ingest IT with clear_existing after deleting the IT file entirely —
        # the identically-named HR article must survive untouched.
        (it_dir / "a.md").unlink()
        (it_dir / "b.md").write_text("# IT Article B\n\nnew content")
        ingest_directory(str(it_dir), "IT", clear_existing=True)

        store = get_kb_store()
        hr_after = store._collection.get(where={"category": "HR"})
        assert len(hr_after["ids"]) == 1
        assert hr_after["metadatas"][0]["title"] == "HR Article"


class TestSemanticCache:
    def test_cache_miss_when_empty(self, fake_embeddings):
        from src.rag.cache import get_cached_answer

        assert get_cached_answer("any question", "IT") is None

    def test_cache_round_trip(self, fake_embeddings):
        from src.rag.cache import get_cached_answer, store_answer

        store_answer("how do I reset my vpn password", "IT", "Go to vpn.example.com/reset", ["VPN article"])
        hit = get_cached_answer("how do I reset my vpn password", "IT")

        assert hit is not None
        assert hit["answer"] == "Go to vpn.example.com/reset"
        assert hit["sources"] == ["VPN article"]
        assert hit["confident"] is True

    def test_cache_scoped_by_category(self, fake_embeddings):
        """Store the same question under both categories in one store (this toy
        embedding is a constant vector regardless of text, so the *only* thing
        that can distinguish them is the category filter itself) and confirm
        each category's query returns its own answer, not the other's."""
        from src.rag.cache import get_cached_answer, store_answer

        store_answer("what's the policy", "HR", "HR answer", ["HR doc"])
        store_answer("what's the policy", "IT", "IT answer", ["IT doc"])

        assert get_cached_answer("what's the policy", "HR")["answer"] == "HR answer"
        assert get_cached_answer("what's the policy", "IT")["answer"] == "IT answer"


class TestRetrievalConfidenceGate:
    def test_answer_question_low_similarity_short_circuits_without_llm_call(self, fake_embeddings):
        """Below SIMILARITY_THRESHOLD, answer_question must return confident=False
        without ever calling the LLM (retriever.py's early-return path). Mocks
        retrieve_chunks directly to isolate this gate's own logic from whatever
        is or isn't already in the KB collection."""
        from src.rag.retriever import answer_question

        with (
            patch("src.rag.retriever.retrieve_chunks", return_value=[]),
            patch("src.rag.retriever.ChatOpenAI") as mock_llm_cls,
        ):
            result = answer_question("nothing is ingested yet", "IT")

        assert result == {"answer": None, "sources": [], "confident": False}
        mock_llm_cls.assert_not_called()

    def test_low_scoring_chunks_excluded_from_context_and_sources(self, fake_embeddings):
        """Real bug: only the top retrieved chunk was gated by SIMILARITY_THRESHOLD,
        but all k=4 retrieved chunks were used for both the LLM context and the
        citation list — with a small KB, 'top k' can be nearly the whole category
        regardless of relevance, producing citations for articles the answer
        never drew on. Chunks below threshold must now be excluded from both."""
        from langchain_core.documents import Document

        from src.rag.retriever import SIMILARITY_THRESHOLD, answer_question

        relevant_doc = Document(page_content="Relevant content", metadata={"title": "Relevant Article"})
        irrelevant_doc = Document(
            page_content="Irrelevant content", metadata={"title": "Irrelevant Article"}
        )
        fake_results = [
            (relevant_doc, SIMILARITY_THRESHOLD + 0.5),
            (irrelevant_doc, SIMILARITY_THRESHOLD - 0.1),
        ]
        fake_answer = MagicMock(answer="The relevant answer", confident=True)

        with (
            patch("src.rag.retriever.retrieve_chunks", return_value=fake_results),
            patch("src.rag.retriever.ChatOpenAI") as mock_llm_cls,
        ):
            mock_llm_cls.return_value.with_structured_output.return_value.invoke.return_value = (
                fake_answer
            )
            result = answer_question("some question", "IT")
            prompt_sent_to_llm = (
                mock_llm_cls.return_value.with_structured_output.return_value.invoke.call_args.args[0]
            )

        assert result["sources"] == ["Relevant Article"]
        assert "Relevant content" in prompt_sent_to_llm
        assert "Irrelevant content" not in prompt_sent_to_llm
        assert "Irrelevant Article" not in prompt_sent_to_llm

    def test_answer_question_degrades_gracefully_on_llm_failure(self, fake_embeddings, tmp_path):
        """An LLM failure during answer generation must degrade to
        confident=False, not raise. The reranking stage is mocked as an order-preserving
        pass-through — this test is about the *answer generation* LLM failing, not
        reranking, and without mocking it here retrieve_chunks would otherwise attempt a
        real (slow, retried, doomed-to-fail) network call to the fake test API key."""
        from src.rag.ingest import ingest_directory
        from src.rag.retriever import answer_question

        (tmp_path / "a.md").write_text("Some IT article content that will be retrieved.")
        ingest_directory(str(tmp_path), "IT")

        with (
            patch("src.rag.retriever.ChatOpenAI") as mock_llm_cls,
            patch(
                "src.rag.retriever.rerank.rerank_chunks",
                side_effect=lambda query, candidates: [(doc, 1.0) for doc in candidates],
            ),
        ):
            mock_llm_cls.return_value.with_structured_output.return_value.invoke.side_effect = (
                ConnectionError("openai is down")
            )
            result = answer_question("anything", "IT")

        assert result["confident"] is False


class TestKeywordSearch:
    """src/rag/keyword_search.py — the sparse (BM25/FTS5) half of hybrid retrieval. 
    Uses the real SQLite connection (isolated per-test by conftest.py's
    autouse fixture), no embeddings/Chroma involved."""

    def test_index_and_search_finds_matching_chunk(self):
        from src.rag import keyword_search

        keyword_search.index_chunk(
            chunk_id="a.md::chunk-0",
            article_id="a.md",
            category="IT",
            title="VPN Guide",
            subcategory="",
            last_updated="2026-01-01",
            source="a.md",
            content="Reset your VPN password at vpn.example.com",
        )

        results = keyword_search.search("VPN password", "IT", k=5)

        assert len(results) == 1
        assert results[0]["chunk_id"] == "a.md::chunk-0"
        assert results[0]["title"] == "VPN Guide"

    def test_search_scoped_by_category(self):
        from src.rag import keyword_search

        keyword_search.index_chunk(
            chunk_id="it.md::chunk-0", article_id="it.md", category="IT", title="IT Doc",
            subcategory="", last_updated="2026-01-01", source="it.md", content="password reset steps",
        )
        keyword_search.index_chunk(
            chunk_id="hr.md::chunk-0", article_id="hr.md", category="HR", title="HR Doc",
            subcategory="", last_updated="2026-01-01", source="hr.md", content="password reset steps",
        )

        it_results = keyword_search.search("password reset", "IT", k=5)
        hr_results = keyword_search.search("password reset", "HR", k=5)

        assert [r["chunk_id"] for r in it_results] == ["it.md::chunk-0"]
        assert [r["chunk_id"] for r in hr_results] == ["hr.md::chunk-0"]

    def test_search_with_no_matches_returns_empty(self):
        from src.rag import keyword_search

        keyword_search.index_chunk(
            chunk_id="a.md::chunk-0", article_id="a.md", category="IT", title="Doc",
            subcategory="", last_updated="2026-01-01", source="a.md", content="something unrelated",
        )

        assert keyword_search.search("completely different topic", "IT", k=5) == []

    def test_search_sanitizes_special_characters_without_raising(self):
        """FTS5's MATCH syntax treats quotes/operators (AND, OR, NOT, NEAR, -, etc.)
        specially — a natural-language query containing them as plain punctuation must
        not raise a syntax error."""
        from src.rag import keyword_search

        keyword_search.index_chunk(
            chunk_id="a.md::chunk-0", article_id="a.md", category="IT", title="Doc",
            subcategory="", last_updated="2026-01-01", source="a.md", content="VPN setup guide",
        )

        # Must not raise, regardless of match outcome.
        keyword_search.search('what\'s "the" -deal AND/OR NOT NEAR my VPN?', "IT", k=5)

    def test_search_empty_query_returns_empty_without_querying(self):
        from src.rag import keyword_search

        assert keyword_search.search("   ", "IT", k=5) == []
        assert keyword_search.search("!!!", "IT", k=5) == []

    def test_reindexing_same_chunk_id_replaces_not_duplicates(self):
        from src.rag import keyword_search

        keyword_search.index_chunk(
            chunk_id="a.md::chunk-0", article_id="a.md", category="IT", title="Doc",
            subcategory="", last_updated="2026-01-01", source="a.md", content="old wording here",
        )
        keyword_search.index_chunk(
            chunk_id="a.md::chunk-0", article_id="a.md", category="IT", title="Doc",
            subcategory="", last_updated="2026-01-02", source="a.md", content="new wording here",
        )

        assert keyword_search.search("old wording", "IT", k=5) == []
        results = keyword_search.search("new wording", "IT", k=5)
        assert len(results) == 1
        assert results[0]["last_updated"] == "2026-01-02"

    def test_delete_article_chunks_removes_entries(self):
        from src.rag import keyword_search

        keyword_search.index_chunk(
            chunk_id="a.md::chunk-0", article_id="a.md", category="IT", title="Doc",
            subcategory="", last_updated="2026-01-01", source="a.md", content="findable content",
        )
        keyword_search.delete_article_chunks("IT", "a.md")

        assert keyword_search.search("findable content", "IT", k=5) == []


class TestReciprocalRankFusion:
    def test_chunk_ranked_by_both_methods_outranks_single_method_matches(self):
        from langchain_core.documents import Document

        from src.rag.retriever import _reciprocal_rank_fusion

        both = Document(page_content="both", metadata={"chunk_id": "both"})
        semantic_only = Document(page_content="semantic", metadata={"chunk_id": "semantic-only"})

        semantic_results = [(both, 0.9), (semantic_only, 0.8)]
        keyword_rows = [
            {
                "chunk_id": "both",
                "article_id": "a.md",
                "category": "IT",
                "title": "Doc",
                "subcategory": "",
                "last_updated": "2026-01-01",
                "source": "a.md",
                "content": "both",
            }
        ]

        fused = _reciprocal_rank_fusion(semantic_results, keyword_rows)

        assert fused[0].metadata["chunk_id"] == "both"

    def test_keyword_only_result_is_included_via_reconstructed_document(self):
        """A chunk found only by keyword search (not in the semantic results at all)
        must still appear in the fused output, reconstructed into a Document from the
        FTS5 row's stored fields."""
        from src.rag.retriever import _reciprocal_rank_fusion

        keyword_rows = [
            {
                "chunk_id": "kw-only",
                "article_id": "a.md",
                "category": "IT",
                "title": "Keyword-only Doc",
                "subcategory": "",
                "last_updated": "2026-01-01",
                "source": "a.md",
                "content": "only found via keyword search",
            }
        ]

        fused = _reciprocal_rank_fusion([], keyword_rows)

        assert len(fused) == 1
        assert fused[0].metadata["chunk_id"] == "kw-only"
        assert fused[0].metadata["title"] == "Keyword-only Doc"
        assert fused[0].page_content == "only found via keyword search"

    def test_empty_inputs_produce_empty_fusion(self):
        from src.rag.retriever import _reciprocal_rank_fusion

        assert _reciprocal_rank_fusion([], []) == []


class TestReranking:
    def test_rerank_chunks_reorders_by_llm_score(self):
        from langchain_core.documents import Document

        from src.rag.rerank import rerank_chunks

        low = Document(page_content="tangentially related")
        high = Document(page_content="directly answers the question")

        fake_result = MagicMock()
        fake_result.ranked = [
            MagicMock(index=0, relevance_score=2),
            MagicMock(index=1, relevance_score=9),
        ]

        with patch("src.rag.rerank.ChatOpenAI") as mock_llm_cls:
            mock_llm_cls.return_value.with_structured_output.return_value.invoke.return_value = (
                fake_result
            )
            reranked = rerank_chunks("some question", [low, high])

        assert [doc.page_content for doc, _score in reranked] == [
            "directly answers the question",
            "tangentially related",
        ]
        assert reranked[0][1] == 0.9
        assert reranked[1][1] == 0.2

    def test_rerank_chunks_empty_candidates_short_circuits_without_llm_call(self):
        from src.rag.rerank import rerank_chunks

        with patch("src.rag.rerank.ChatOpenAI") as mock_llm_cls:
            result = rerank_chunks("some question", [])

        assert result == []
        mock_llm_cls.assert_not_called()

    def test_rerank_chunks_propagates_failure_for_caller_to_handle(self):
        """retrieve_chunks (retriever.py) is responsible for catching this and degrading
        to the fused order — rerank_chunks itself must not swallow the failure."""
        from langchain_core.documents import Document

        from src.llm_utils import LLMUnavailableError
        from src.rag.rerank import rerank_chunks

        with patch("src.rag.rerank.ChatOpenAI") as mock_llm_cls:
            mock_llm_cls.return_value.with_structured_output.return_value.invoke.side_effect = (
                ConnectionError("openai is down")
            )
            with pytest.raises(LLMUnavailableError):
                rerank_chunks("some question", [Document(page_content="x")])


class TestHybridRetrieveChunks:
    def test_retrieve_chunks_finds_a_keyword_only_match(self, fake_embeddings, tmp_path):
        """The toy embedding fixture returns a constant vector regardless of text, so
        semantic search alone can't distinguish this article from any other — only the
        keyword/FTS5 half of hybrid retrieval can actually find it by its distinctive
        term. Confirms the hybrid wiring (not just semantic search alone) is live."""
        from src.rag.ingest import ingest_directory
        from src.rag.retriever import retrieve_chunks

        (tmp_path / "a.md").write_text("# Doc\n\nContains the distinctive term zzyzxplorpin.")
        ingest_directory(str(tmp_path), "IT")

        with patch(
            "src.rag.retriever.rerank.rerank_chunks",
            side_effect=lambda query, candidates: [(doc, 1.0) for doc in candidates],
        ):
            results = retrieve_chunks("zzyzxplorpin", "IT")

        assert any("zzyzxplorpin" in doc.page_content for doc, _score in results)

    def test_retrieve_chunks_degrades_to_fused_order_when_rerank_fails(self, fake_embeddings, tmp_path):
        """Reranking is an enhancement, not a hard dependency — a failure
        there must still return the RRF-fused candidates, not propagate the exception
        and take down retrieval (and therefore the whole KB-query turn) with it."""
        from src.rag.ingest import ingest_directory
        from src.rag.retriever import retrieve_chunks

        (tmp_path / "a.md").write_text("Some IT article content that will be retrieved.")
        ingest_directory(str(tmp_path), "IT")

        with patch("src.rag.retriever.rerank.rerank_chunks", side_effect=ConnectionError("down")):
            results = retrieve_chunks("anything", "IT")

        assert results  # non-empty: fell back to fused order instead of raising/empty
