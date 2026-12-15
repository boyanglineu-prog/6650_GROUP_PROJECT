"""Resort RAG backend selection (explicit; no silent fallback).

    RAG_BACKEND        postgres (default, production) | memory (unit tests / local dev only)
    RAG_CORPUS_DIR     corpus for the memory backend; default <service>/data/resort_corpus
    RAG_EMBEDDING_*    see app/retrieval/embeddings.py

``postgres`` needs the Concierge's shared pool (``history.pool``) and fails at
startup with ``RetrievalUnavailableError`` if pgvector, the table or the database
is unavailable. It never switches to ``memory`` on its own.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Mapping

from psycopg_pool import AsyncConnectionPool

from app.retrieval.corpus import load_corpus
from app.retrieval.embeddings import Embedder, EmbeddingConfig, FastEmbedEmbedder
from app.retrieval.pg_resort_rag import PgVectorResortRetriever
from app.retrieval.resort_rag import InMemoryResortRetriever, ResortRetriever

DEFAULT_CORPUS_DIR = Path(__file__).resolve().parents[2] / "data" / "resort_corpus"


class RagConfigError(ValueError):
    """Invalid RAG configuration."""


@dataclass(frozen=True)
class RagConfig:
    backend: Literal["postgres", "memory"] = "postgres"
    corpus_dir: Path = DEFAULT_CORPUS_DIR
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "RagConfig":
        env = os.environ if env is None else env
        backend = (env.get("RAG_BACKEND") or "postgres").strip().lower()
        if backend not in ("postgres", "memory"):
            raise RagConfigError(f"RAG_BACKEND must be 'postgres' or 'memory', got {backend!r}")
        return cls(backend=backend,  # type: ignore[arg-type]
                   corpus_dir=Path(env.get("RAG_CORPUS_DIR") or DEFAULT_CORPUS_DIR),
                   embedding=EmbeddingConfig.from_env(env))


async def create_resort_retriever(
    config: RagConfig, *, pool: AsyncConnectionPool | None = None,
    embedder: Embedder | None = None,
) -> ResortRetriever:
    """Build the configured retriever at service startup (loads the model once).

    ``pool``: the shared Concierge pool (``history.pool``), required for ``postgres``.
    ``embedder``: injectable for tests; default ``FastEmbedEmbedder(config.embedding)``.
    """
    if config.backend == "postgres" and pool is None:
        raise RagConfigError("RAG_BACKEND=postgres needs the shared PostgreSQL pool (history.pool)")
    embedder = embedder or FastEmbedEmbedder(config.embedding)
    if config.backend == "memory":
        return InMemoryResortRetriever(load_corpus(config.corpus_dir), embedder)
    retriever = PgVectorResortRetriever(pool, embedder)
    await retriever.verify()  # raises RetrievalUnavailableError: no fallback
    return retriever
