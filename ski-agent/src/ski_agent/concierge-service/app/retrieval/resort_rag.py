"""Concierge Resort Information Retrieval (RAG).

Separate from Conversation History: this returns facts about the resort.

Implementations of ``ResortRetriever``:
* ``PgVectorResortRetriever`` (``pg_resort_rag.py``): production, PostgreSQL + pgvector.
* ``InMemoryResortRetriever`` (below): unit tests (over the real corpus files) and
  explicitly configured local dev.

Scope: ``resort_id`` is the TRUSTED integer resort of the job (never an LLM argument).
Results are documents of that resort plus explicitly global documents; with
``resort_id=None`` only global documents. Another resort's documents are never returned.
"""

from __future__ import annotations

import math
import re
from typing import Protocol, Sequence

from app.models.schemas import RetrievedDoc
from app.retrieval.corpus import MAX_RESORT_ID, ResortDocument
from app.retrieval.embeddings import Embedder, embed_query_async
from app.retrieval.hybrid import Candidate, name_matches, rank


class RetrievalError(Exception):
    """Resort retrieval failed."""


class RetrievalUnavailableError(RetrievalError):
    """The configured backend (database, pgvector, table, model) is unavailable."""


class InvalidResortIdError(RetrievalError, ValueError):
    """A trusted resort id that is not an integer 1..10 (the Java backend's resortID)."""


def parse_resort_id(value: object) -> int | None:
    """Trusted job resort id -> int 1..10, or None when the job has no resort.

    Accepts an int or a string of digits; rejects ids such as "resort-1".
    """
    if value is None:
        return None
    if isinstance(value, bool):
        raise InvalidResortIdError("resort_id must be an integer, not a bool")
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        number = int(value)
    else:
        raise InvalidResortIdError(f"resort_id must be an integer 1..{MAX_RESORT_ID}, got {value!r}")
    if not 1 <= number <= MAX_RESORT_ID:
        raise InvalidResortIdError(f"resort_id out of range 1..{MAX_RESORT_ID}: {number}")
    return number


class ResortRetriever(Protocol):
    async def search(self, query: str, top_k: int, *, resort_id: int | None = None
                     ) -> list[RetrievedDoc]:
        """Up to ``top_k`` documents of ``resort_id`` (plus global ones), best first."""
        ...


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def to_retrieved(doc: ResortDocument) -> RetrievedDoc:
    return RetrievedDoc(doc_id=doc.document_id, title=doc.title, content=doc.content,
                        source=doc.source, resort_id=doc.resort_id,
                        document_type=doc.document_type, lift_id=doc.lift_id,
                        lift_ids=list(doc.lift_ids))


class InMemoryResortRetriever:
    """Hybrid retrieval over documents held in memory (unit tests, explicit local dev).

    Same scope and ranking rules as the PostgreSQL retriever (``hybrid.rank``).
    Embeds every document once, at construction.
    """

    def __init__(self, documents: Sequence[ResortDocument], embedder: Embedder) -> None:
        self.embedder = embedder
        self._docs = list(documents)
        self._vectors = embedder.embed_documents([d.embedding_text() for d in self._docs])

    async def search(self, query: str, top_k: int, *, resort_id: int | None = None
                     ) -> list[RetrievedDoc]:
        if top_k <= 0:
            return []
        scope = [(d, v) for d, v in zip(self._docs, self._vectors)
                 if d.resort_id is None or (resort_id is not None and d.resort_id == resort_id)]
        if not scope:
            return []
        query_vector = await embed_query_async(self.embedder, query)
        return rank([Candidate(to_retrieved(d), _cosine(query_vector, v), name_matches(d.title, query))
                     for d, v in scope], top_k)
