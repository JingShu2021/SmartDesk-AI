"""KB ingestion pipeline: chunk, embed, and load source docs into Chroma.

Each chunk is indexed twice — into Chroma (dense/semantic) and into SQLite FTS5
(sparse/keyword, src/rag/keyword_search.py) — so retriever.py's hybrid retrieval has
both to draw on.

Usage:
    python -m src.rag.ingest --source ./kb_source_docs/it --category IT
    python -m src.rag.ingest --source ./kb_source_docs/hr --category HR --subcategory "Payroll & Comp"
    python -m src.rag.ingest --source ./kb_source_docs/it --category IT --clear-existing
"""

from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.rag import keyword_search
from src.rag.cache import clear_cache
from src.rag.vectorstore import get_kb_store

_SPLITTER = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
_SUPPORTED_SUFFIXES = {".md", ".txt"}


def _title_from_file(path: Path, text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
        if stripped:
            return stripped[:80]
    return path.stem.replace("_", " ").replace("-", " ").title()


def _delete_article_chunks(store, category: str, article_id: str) -> None:
    store._collection.delete(where={"$and": [{"category": category}, {"article_id": article_id}]})
    keyword_search.delete_article_chunks(category, article_id)


def ingest_directory(
    source_dir: str, category: str, subcategory: str | None = None, clear_existing: bool = False
) -> int:
    """Chunk + embed every article file under `source_dir`, tagged with `category`
    (required, drives router-scoped retrieval) and `subcategory` (optional metadata
    for finer filtering/reporting only — never used for routing, data-model.md).

    `clear_existing`: before ingesting, wipe any chunks already stored (in both Chroma
    and the keyword_search FTS5 table) for this `category` whose `article_id` either
    (a) matches a file about to be re-ingested (so a file that *shrank* — now producing
    fewer chunks than before — doesn't leave orphaned old chunks past its new chunk
    count) or (b) no longer exists under `source_dir` at all (so a *deleted* source
    file's chunks are removed too). Without this flag, `add_texts` upserts by matching
    chunk index, which handles same-or-more chunk counts and content edits fine, but
    never removes chunks — it only ever adds/overwrites. Also clears the semantic answer cache
    (src/rag/cache.py) for this `category` — it's a separate Chroma collection
    keyed by query-embedding similarity rather than by article, so a KB edit
    otherwise leaves stale cached answers/citations (from before the edit) being
    served indefinitely for any question that embeds close enough to a previously
    cached one, regardless of how thoroughly the KB collection itself was cleared.

    Returns the number of chunks written.
    """
    if category not in {"IT", "HR"}:
        raise ValueError(f"category must be 'IT' or 'HR', got {category!r}")

    source_path = Path(source_dir)
    files = sorted(
        p for p in source_path.rglob("*") if p.is_file() and p.suffix.lower() in _SUPPORTED_SUFFIXES
    )
    if not files:
        raise FileNotFoundError(f"No .md/.txt files found under {source_dir}")

    store = get_kb_store()
    current_article_ids = {f.relative_to(source_path).as_posix() for f in files}

    if clear_existing:
        existing = store._collection.get(where={"category": category})
        existing_article_ids = {m["article_id"] for m in existing["metadatas"]}
        for article_id in existing_article_ids | current_article_ids:
            _delete_article_chunks(store, category, article_id)
        clear_cache(category)

    total_chunks = 0
    for file_path in files:
        text = file_path.read_text(encoding="utf-8")
        title = _title_from_file(file_path, text)
        last_updated = dt.date.fromtimestamp(file_path.stat().st_mtime).isoformat()
        article_id = file_path.relative_to(source_path).as_posix()

        chunks = _SPLITTER.split_text(text)
        ids = [f"{article_id}::chunk-{i}" for i in range(len(chunks))]
        # `chunk_id` (== the Chroma `id` above) is duplicated into the metadata itself —
        # Chroma's similarity_search results don't otherwise expose their own id, and
        # retriever.py's Reciprocal Rank Fusion needs a shared key to match a chunk
        # between this dense (Chroma) result and its sparse (keyword_search) counterpart.
        metadatas = [
            {
                "chunk_id": chunk_id,
                "article_id": article_id,
                "title": title,
                "category": category,
                "subcategory": subcategory or "",
                "last_updated": last_updated,
                "source": str(file_path),
            }
            for chunk_id in ids
        ]
        store.add_texts(texts=chunks, metadatas=metadatas, ids=ids)
        for chunk_id, chunk_text in zip(ids, chunks):
            keyword_search.index_chunk(
                chunk_id=chunk_id,
                article_id=article_id,
                category=category,
                title=title,
                subcategory=subcategory or "",
                last_updated=last_updated,
                source=str(file_path),
                content=chunk_text,
            )
        total_chunks += len(chunks)

    return total_chunks


def _main() -> None:
    parser = argparse.ArgumentParser(description="Ingest KB source documents into Chroma")
    parser.add_argument("--source", required=True, help="Directory of .md/.txt source documents")
    parser.add_argument("--category", required=True, choices=["IT", "HR"])
    parser.add_argument("--subcategory", default=None, help="Optional free-form subcategory tag")
    parser.add_argument(
        "--clear-existing",
        action="store_true",
        help="Wipe chunks for shrunk/removed articles in this category before re-ingesting",
    )
    args = parser.parse_args()

    count = ingest_directory(args.source, args.category, args.subcategory, args.clear_existing)
    print(f"Ingested {count} chunks from {args.source} (category={args.category})")


if __name__ == "__main__":
    _main()
