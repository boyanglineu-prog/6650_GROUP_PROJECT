#!/usr/bin/env python3
"""Ingest the resort corpus into PostgreSQL + pgvector (concierge.resort_documents).

Run from concierge-service/ whenever the corpus changes (not at service startup):

    DB_URL=postgresql://<host>:5432/ski DB_USER=ski DB_PASSWORD=... \\
        python scripts/ingest_resort_docs.py [--corpus-dir data/resort_corpus] [--full-sync] [--dry-run]

Uses the same DB_URL / DB_USER / DB_PASSWORD as the service and the same
RAG_EMBEDDING_MODEL / RAG_EMBEDDING_CACHE_DIR, so documents and queries share one model.
Unchanged documents are skipped; changed ones are re-embedded and updated; documents
removed from the corpus are deleted only with --full-sync.

Exit codes: 0 success, 1 invalid corpus or configuration, 2 database/bootstrap problem.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SERVICE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_DIR))

import psycopg  # noqa: E402

from app.memory.postgres_history import HistoryConfigError, PostgresHistoryConfig  # noqa: E402
from app.retrieval.config import DEFAULT_CORPUS_DIR  # noqa: E402
from app.retrieval.corpus import CorpusError, load_corpus  # noqa: E402
from app.retrieval.embeddings import EmbeddingConfig, EmbeddingError, FastEmbedEmbedder  # noqa: E402
from app.retrieval.ingestion import IngestError, ingest  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--corpus-dir", type=Path, default=DEFAULT_CORPUS_DIR)
    parser.add_argument("--full-sync", action="store_true",
                        help="delete documents that are no longer in the corpus")
    parser.add_argument("--dry-run", action="store_true", help="report changes, then roll back")
    args = parser.parse_args(argv)

    try:
        documents = load_corpus(args.corpus_dir)
        db = PostgresHistoryConfig.from_env()   # the service's DB_URL / DB_USER / DB_PASSWORD
    except (CorpusError, HistoryConfigError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"corpus: {len(documents)} documents from {args.corpus_dir}")

    try:
        embedder = FastEmbedEmbedder(EmbeddingConfig.from_env())
    except EmbeddingError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"embedding model: {embedder.model_name} ({embedder.dimensions} dimensions)")

    try:
        with psycopg.connect(db.conninfo()) as conn:
            report = ingest(conn, documents, embedder, full_sync=args.full_sync, dry_run=args.dry_run)
    except (IngestError, psycopg.Error) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(report.summary())
    return 0


if __name__ == "__main__":
    sys.exit(main())
