"""PostgreSQL + pgvector Resort Retriever (production backend).

Uses the Concierge's EXISTING connection pool (the one ``PostgresConversationHistory``
opens: ``history.pool``); it never creates a pool of its own, and it contains no
history logic. The pool's sessions already carry statement_timeout / lock_timeout.

Query (one round trip): the query vector's top-N documents in scope by cosine
distance, UNION every in-scope document whose name occurs in the question, then
``hybrid.rank`` (dedupe, similarity + name boost, top_k). Scope is always
``resort_id = <trusted id> OR resort_id IS NULL`` and only rows embedded with the
same model as the query.

Errors: database unreachable/slow, pgvector or table missing -> RetrievalUnavailableError
(logged as RAG degraded); other database errors -> RetrievalError. The search tool
reports either to the LLM as a tool error; there is no silent fallback.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Sequence

import psycopg
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from app.models.schemas import RetrievedDoc
from app.retrieval.embeddings import EMBEDDING_DIMENSIONS, Embedder, EmbeddingError, embed_query_async
from app.retrieval.hybrid import NAME_MATCH_SQL, Candidate, name_matches, padded_query, rank
from app.retrieval.resort_rag import RetrievalError, RetrievalUnavailableError

log = logging.getLogger(__name__)

MAX_TOP_K = 10  # the search tool's own limit (SearchArgs.top_k <= 10)
TABLE = "concierge.resort_documents"

_UNINITIALISED = (psycopg.errors.UndefinedTable, psycopg.errors.UndefinedObject,
                  psycopg.errors.UndefinedFunction,
                  psycopg.errors.UndefinedColumn)   # e.g. lift_ids before the schema upgrade

SEARCH_SQL = f"""
WITH scoped AS (
    SELECT document_id, resort_id, document_type, lift_id, lift_ids, title, content, source,
           1 - (embedding <=> %(query_vector)s::vector) AS similarity
    FROM {TABLE}
    WHERE (resort_id = %(resort_id)s OR resort_id IS NULL)
      AND embedding_model = %(model)s
)
(SELECT * FROM scoped ORDER BY similarity DESC, document_id LIMIT %(candidates)s)
UNION
(SELECT * FROM scoped WHERE {NAME_MATCH_SQL})
"""


def vector_literal(vector: Sequence[float]) -> str:
    return "[" + ",".join(f"{float(x):.8g}" for x in vector) + "]"


class PgVectorResortRetriever:
    def __init__(self, pool: AsyncConnectionPool, embedder: Embedder, *,
                 vector_candidates: int = 20) -> None:
        if embedder.dimensions != EMBEDDING_DIMENSIONS:
            raise ValueError(f"embedder has {embedder.dimensions} dimensions, "
                             f"the table stores {EMBEDDING_DIMENSIONS}")
        self._pool = pool
        self.embedder = embedder
        self.vector_candidates = max(vector_candidates, MAX_TOP_K)

    @asynccontextmanager
    async def _connection(self) -> AsyncIterator[psycopg.AsyncConnection]:
        try:
            async with self._pool.connection() as conn:
                yield conn
        except (PoolTimeout, psycopg.OperationalError) as exc:
            log.warning("RAG degraded: resort knowledge base unavailable: %s", exc)
            raise RetrievalUnavailableError(f"resort knowledge base unavailable: {exc}") from exc
        except _UNINITIALISED as exc:
            log.warning("RAG degraded: pgvector or %s missing: %s", TABLE, exc)
            raise RetrievalUnavailableError(
                f"resort knowledge base not initialised (pgvector / {TABLE}): {exc}") from exc
        except psycopg.Error as exc:
            raise RetrievalError(f"resort retrieval database error: {exc}") from exc

    async def verify(self) -> dict[str, Any]:
        """Startup check: pgvector installed, table present with VECTOR(384), documents loaded.

        Raises ``RetrievalUnavailableError`` if the backend cannot serve queries.
        An empty table is allowed (logged): ingest the corpus with scripts/ingest_resort_docs.py.
        """
        async with self._connection() as conn:
            cur = await conn.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            ext = await cur.fetchone()
            if ext is None:
                raise RetrievalUnavailableError(
                    "pgvector extension is not installed in this database "
                    "(bootstrap: CREATE EXTENSION vector on a pgvector/pgvector:pg16 server)")
            cur = await conn.execute(
                "SELECT a.atttypmod FROM pg_attribute a "
                "WHERE a.attrelid = to_regclass(%s) AND a.attname = 'embedding'", (TABLE,))
            col = await cur.fetchone()
            if col is None:
                raise RetrievalUnavailableError(
                    f"{TABLE} does not exist: run scripts/ingest_resort_docs.py")
            if col[0] != EMBEDDING_DIMENSIONS:
                raise RetrievalUnavailableError(
                    f"{TABLE}.embedding has {col[0]} dimensions, expected {EMBEDDING_DIMENSIONS}")
            cur = await conn.execute(
                "SELECT 1 FROM pg_attribute a "
                "WHERE a.attrelid = to_regclass(%s) AND a.attname = 'lift_ids'", (TABLE,))
            if await cur.fetchone() is None:
                raise RetrievalUnavailableError(
                    f"{TABLE} has no lift_ids column: run scripts/ingest_resort_docs.py "
                    "(it adds the column without touching existing rows)")
            cur = await conn.execute(f"SELECT count(*) FROM {TABLE} WHERE embedding_model = %s",
                                     (self.embedder.model_name,))
            (documents,) = await cur.fetchone()
        if documents == 0:
            log.warning("RAG: no documents for model %s; run scripts/ingest_resort_docs.py",
                        self.embedder.model_name)
        return {"pgvector": ext[0], "documents": documents, "model": self.embedder.model_name}

    async def search(self, query: str, top_k: int, *, resort_id: int | None = None
                     ) -> list[RetrievedDoc]:
        top_k = min(top_k, MAX_TOP_K)
        if top_k <= 0:
            return []
        try:
            query_vector = await embed_query_async(self.embedder, query)
        except EmbeddingError as exc:
            log.warning("RAG degraded: query embedding failed: %s", exc)
            raise RetrievalUnavailableError(str(exc)) from exc
        params = {"query_vector": vector_literal(query_vector), "resort_id": resort_id,
                  "model": self.embedder.model_name, "candidates": self.vector_candidates,
                  "padded_query": padded_query(query)}
        async with self._connection() as conn:
            cur = await conn.execute(SEARCH_SQL, params)
            rows = await cur.fetchall()
        candidates = [
            Candidate(RetrievedDoc(doc_id=d, resort_id=r, document_type=t, lift_id=lift,
                                   lift_ids=list(lifts or ()), title=title, content=content,
                                   source=source),
                      float(similarity), name_matches(title, query))
            for d, r, t, lift, lifts, title, content, source, similarity in rows
        ]
        return rank(candidates, top_k)
