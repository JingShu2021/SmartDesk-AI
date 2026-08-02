"""Offline evaluation of the KB-query pipeline against curated test sets.

Run manually / in CI, never on the live request path — each
sample makes real retrieval + generation calls, so this requires a real
OPENAI_API_KEY and an already-ingested KB (see quickstart.md).

Two datasets are evaluated, each with the metrics that actually fit its purpose:
- qa_testset.json (answerable): RAGAS faithfulness/relevancy/precision/recall
  against the ground-truth answer.
- qa_testset_unanswerable.json: questions the KB deliberately does not cover.
  There is no "correct answer" to score faithfulness against here — the correct
  behavior is for the pipeline to abstain (confident=False) rather than
  hallucinate a policy answer, so this dataset is scored on abstention rate
  instead.

Usage:
    python -m tests.eval.run_eval
    python -m tests.eval.run_eval --dataset tests/eval/qa_testset.json --unanswerable-dataset tests/eval/qa_testset_unanswerable.json
    python -m tests.eval.run_eval --skip-unanswerable
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from langchain_openai import ChatOpenAI
from ragas import EvaluationDataset, SingleTurnSample, evaluate
from ragas.metrics import (Faithfulness, LLMContextPrecisionWithoutReference,
                           LLMContextRecall, ResponseRelevancy)

from src.config import get_settings
from src.rag.retriever import answer_question, retrieve_chunks
from src.rag.vectorstore import get_embeddings


def _run_pipeline_on_testset(dataset_path: str) -> tuple[list[SingleTurnSample], list[float], list[bool]]:
    cases = json.loads(Path(dataset_path).read_text(encoding="utf-8"))
    samples: list[SingleTurnSample] = []
    latencies: list[float] = []
    confidences: list[bool] = []

    for case in cases:
        question, category, reference = case["question"], case["category"], case["ground_truth"]

        start = time.perf_counter()
        chunks = retrieve_chunks(question, category)
        result = answer_question(question, category)
        latencies.append(time.perf_counter() - start)
        confidences.append(bool(result["confident"]))

        samples.append(
            SingleTurnSample(
                user_input=question,
                retrieved_contexts=[doc.page_content for doc, _score in chunks],
                response=result["answer"] or "",
                reference=reference,
            )
        )

    return samples, latencies, confidences


def run_eval(dataset_path: str) -> dict:
    samples, latencies, confidences = _run_pipeline_on_testset(dataset_path)
    eval_dataset = EvaluationDataset(samples=samples)

    metrics = [Faithfulness(), ResponseRelevancy(), LLMContextPrecisionWithoutReference(), LLMContextRecall()]

    # ragas 0.4.3's default llm/embeddings auto-detection (when neither is passed
    # explicitly) resolves embeddings through its "modern" OpenAIEmbeddings
    # provider, which only implements embed_text/aembed_text — not the
    # embed_query the legacy metric classes above call, raising an
    # AttributeError mid-eval. Passing plain langchain objects sidesteps this:
    # evaluate() auto-wraps them (LangchainLLMWrapper/LangchainEmbeddingsWrapper),
    # which do implement embed_query.
    settings = get_settings()
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0, api_key=settings.openai_api_key)
    result = evaluate(eval_dataset, metrics=metrics, llm=llm, embeddings=get_embeddings())
    scores = result.to_pandas()

    faithfulness_mean = scores["faithfulness"].mean()
    report = {
        "n_samples": len(samples),
        "confident_rate": round(sum(confidences) / len(confidences), 4) if confidences else 0.0,
        "answer_correctness_proxy_response_relevancy": round(scores["answer_relevancy"].mean(), 4),
        "retrieval_context_precision": round(scores["llm_context_precision_without_reference"].mean(), 4),
        "retrieval_context_recall": round(scores["context_recall"].mean(), 4),
        "faithfulness": round(faithfulness_mean, 4),
        "hallucination_rate": round(1 - faithfulness_mean, 4),
        "avg_latency_seconds": round(sum(latencies) / len(latencies), 3),
        "p95_latency_seconds": round(sorted(latencies)[int(len(latencies) * 0.95)], 3)
        if len(latencies) > 1
        else round(latencies[0], 3),
    }
    return report


def run_unanswerable_eval(dataset_path: str) -> dict:
    """Score the unanswerable-question set by abstention rate rather than RAGAS metrics.

    These questions have no grounded answer in the KB by design, so the correct
    pipeline behavior is `confident=False` (escalate to ticket creation) — not a
    faithfulness/relevancy match against a "reference answer." A confident=True
    result here is a potential hallucination and is surfaced with the actual
    generated answer (plus the dataset's expected "why this is unanswerable" note)
    for debugging — without the generated text, a false-confident hit is ambiguous:
    it could be a genuine fabrication, or it could mean the dataset entry itself is
    wrong (the KB turned out to support a reasonable inference after all — this
    has happened before, e.g. a question about escalation counting that a model
    could answer via the guide's general wording even though the specific detail
    asked for wasn't spelled out).
    """
    samples, latencies, confidences = _run_pipeline_on_testset(dataset_path)
    n = len(samples)
    false_confident = [
        {"question": s.user_input, "generated_answer": s.response, "expected_gap": s.reference}
        for s, conf in zip(samples, confidences)
        if conf
    ]

    return {
        "n_samples": n,
        "correct_abstention_rate": round((n - len(false_confident)) / n, 4) if n else 0.0,
        "false_confident_count": len(false_confident),
        "false_confident_cases": false_confident,
        "avg_latency_seconds": round(sum(latencies) / len(latencies), 3) if latencies else 0.0,
        "p95_latency_seconds": round(sorted(latencies)[int(n * 0.95)], 3)
        if n > 1
        else (round(latencies[0], 3) if latencies else 0.0),
    }


def _main() -> None:
    parser = argparse.ArgumentParser(description="Offline evaluation of the KB-query pipeline")
    parser.add_argument(
        "--dataset", default="tests/eval/qa_testset_sample.json", help="Answerable question set (RAGAS metrics)"
    )
    parser.add_argument(
        "--unanswerable-dataset",
        default="tests/eval/qa_testset_unanswerable_sample.json",
        help="Unanswerable question set (abstention-rate metrics)",
    )
    parser.add_argument(
        "--skip-unanswerable", action="store_true", help="Only evaluate the answerable dataset"
    )
    args = parser.parse_args()

    report = {"answerable": run_eval(args.dataset)}
    if not args.skip_unanswerable:
        report["unanswerable"] = run_unanswerable_eval(args.unanswerable_dataset)

    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    _main()
