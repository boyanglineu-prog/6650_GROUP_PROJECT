"""Hybrid ranking shared by the PostgreSQL and in-memory retrievers.

score = cosine similarity (vector part, -1..1)  +  NAME_MATCH_BOOST if the document's
name occurs in the question (lexical part).

"Name occurs" means: the normalized title (lowercase, every run of non-alphanumerics
-> one space) appears in the normalized question as whole words, or the title minus
a trailing " trail" does ("Green Valley" matches "Green Valley Trail"). The boost (1.0)
is larger than any similarity gap, so an exact-name document always ranks above
documents that are only semantically similar; among name matches, and among the
rest, similarity decides. Candidates are deduplicated by document_id.

The PostgreSQL retriever applies the same rule in SQL (``NAME_MATCH_SQL``) to make
sure name matches are fetched even when they are outside the vector top-N.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.models.schemas import RetrievedDoc

NAME_MATCH_BOOST = 1.0
_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_TRAIL_SUFFIX = re.compile(r" trail$")

# SQL twin of name_variants/name_matches. %(padded_query)s is padded_query(question).
NAME_MATCH_SQL = """(
    strpos(%(padded_query)s, ' ' || btrim(regexp_replace(lower(title), '[^a-z0-9]+', ' ', 'g')) || ' ') > 0
 OR strpos(%(padded_query)s, ' ' || regexp_replace(
        btrim(regexp_replace(lower(title), '[^a-z0-9]+', ' ', 'g')), ' trail$', '') || ' ') > 0
)"""


def normalize_words(text: str) -> str:
    return _NON_ALNUM.sub(" ", text.lower()).strip()


def padded_query(question: str) -> str:
    return f" {normalize_words(question)} "


def name_variants(title: str) -> set[str]:
    name = normalize_words(title)
    return {v for v in (name, _TRAIL_SUFFIX.sub("", name)) if v}


def name_matches(title: str, question: str) -> bool:
    padded = padded_query(question)
    return any(f" {v} " in padded for v in name_variants(title))


@dataclass(frozen=True)
class Candidate:
    doc: RetrievedDoc        # score is filled in by rank()
    similarity: float
    name_match: bool


def rank(candidates: list[Candidate], top_k: int) -> list[RetrievedDoc]:
    best: dict[str, Candidate] = {}
    for c in candidates:  # dedupe: keep the strongest entry per document
        kept = best.get(c.doc.doc_id)
        if kept is None or (c.name_match, c.similarity) > (kept.name_match, kept.similarity):
            best[c.doc.doc_id] = c
    scored = [
        c.doc.model_copy(update={"score": round(c.similarity + (NAME_MATCH_BOOST if c.name_match else 0.0), 6)})
        for c in best.values()
    ]
    scored.sort(key=lambda d: (-d.score, d.doc_id))
    return scored[:max(top_k, 0)]
