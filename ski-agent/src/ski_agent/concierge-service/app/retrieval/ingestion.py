"""Offline ingestion: corpus documents -> embeddings -> concierge.resort_documents.

Run by ``scripts/ingest_resort_docs.py`` when the corpus changes; never by API
requests or ordinary service startup. One transaction per run, serialized by an
advisory lock:

1. require pgvector (a bootstrap prerequisite; this never runs CREATE EXTENSION);
2. apply resort_documents_schema.sql (CREATE ... IF NOT EXISTS);
3. compare each document's content_hash and embedding_model with the stored row:
   new -> insert, changed -> update (re-embedded), same -> skip (not re-embedded);
4. UPSERT (INSERT ... ON CONFLICT DO UPDATE ... WHERE something changed);
5. rows whose document_id is no longer in the corpus are only reported, unless
   ``full_sync`` is set, which deletes them.
``dry_run`` does all of it and rolls back.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

import psycopg

from app.retrieval.corpus import ResortDocument
from app.retrieval.embeddings import EMBEDDING_DIMENSIONS, Embedder
from app.retrieval.pg_resort_rag import TABLE, vector_literal

SCHEMA_FILE = Path(__file__).with_name("resort_documents_schema.sql")


class IngestError(RuntimeError):
    """The database is not ready for ingestion (e.g. pgvector missing)."""


@dataclass
class IngestReport:
    inserted: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)
    stale: list[str] = field(default_factory=list)  # in the table, not in the corpus, kept
    dry_run: bool = False

    def summary(self) -> str:
        lines = [f"{'DRY RUN (rolled back): ' if self.dry_run else ''}"
                 f"inserted={len(self.inserted)} updated={len(self.updated)} "
                 f"skipped={len(self.skipped)} deleted={len(self.deleted)} "
                 f"stale_kept={len(self.stale)}"]
        for name in ("inserted", "updated", "deleted", "stale"):
            ids = getattr(self, name)
            if ids:
                lines.append(f"  {name}: {', '.join(ids)}")
        if self.stale:
            lines.append("  (stale rows are kept; rerun with --full-sync to delete them)")
        return "\n".join(lines)


UPSERT_SQL = f"""
INSERT INTO {TABLE} AS t (document_id, resort_id, document_type, lift_id, lift_ids, title, content,
                          source, content_hash, embedding_model, embedding, updated_at)
VALUES (%(document_id)s, %(resort_id)s, %(document_type)s, %(lift_id)s, %(lift_ids)s, %(title)s,
        %(content)s, %(source)s, %(content_hash)s, %(embedding_model)s, %(embedding)s::vector, NOW())
ON CONFLICT (document_id) DO UPDATE SET
    resort_id = EXCLUDED.resort_id, document_type = EXCLUDED.document_type,
    lift_id = EXCLUDED.lift_id, lift_ids = EXCLUDED.lift_ids, title = EXCLUDED.title,
    content = EXCLUDED.content,
    source = EXCLUDED.source, content_hash = EXCLUDED.content_hash,
    embedding_model = EXCLUDED.embedding_model, embedding = EXCLUDED.embedding, updated_at = NOW()
WHERE t.content_hash IS DISTINCT FROM EXCLUDED.content_hash
   OR t.embedding_model IS DISTINCT FROM EXCLUDED.embedding_model
"""


def ingest(conn: psycopg.Connection, documents: Sequence[ResortDocument], embedder: Embedder,
           *, full_sync: bool = False, dry_run: bool = False) -> IngestReport:
    if embedder.dimensions != EMBEDDING_DIMENSIONS:
        raise IngestError(f"embedder has {embedder.dimensions} dimensions, "
                          f"the table stores {EMBEDDING_DIMENSIONS}")
    report = IngestReport(dry_run=dry_run)
    try:
        with conn.transaction():
            conn.execute("SET LOCAL statement_timeout = '120s'")  # offline batch, not a request
            conn.execute("SELECT pg_advisory_xact_lock(hashtext('concierge.resort_documents'))")
            if conn.execute("SELECT 1 FROM pg_extension WHERE extname = 'vector'").fetchone() is None:
                raise IngestError(
                    "pgvector is not installed in this database. Bootstrap first (database owner): "
                    "run a pgvector/pgvector:pg16 server, then CREATE EXTENSION vector;")
            conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
            stored = {d: (h.strip(), m) for d, h, m in conn.execute(
                f"SELECT document_id, content_hash, embedding_model FROM {TABLE}").fetchall()}

            changed: list[ResortDocument] = []
            for doc in documents:
                previous = stored.get(doc.document_id)
                if previous == (doc.content_hash(), embedder.model_name):
                    report.skipped.append(doc.document_id)
                else:
                    (report.updated if previous else report.inserted).append(doc.document_id)
                    changed.append(doc)

            vectors = embedder.embed_documents([d.embedding_text() for d in changed])
            with conn.cursor() as cur:
                cur.executemany(UPSERT_SQL, [
                    {**doc.model_dump(), "content_hash": doc.content_hash(),
                     "embedding_model": embedder.model_name, "embedding": vector_literal(vec)}
                    for doc, vec in zip(changed, vectors)])

            removed = sorted(set(stored) - {d.document_id for d in documents})
            if full_sync and removed:
                conn.execute(f"DELETE FROM {TABLE} WHERE document_id = ANY(%s)", (removed,))
                report.deleted = removed
            else:
                report.stale = removed
            if dry_run:
                raise psycopg.Rollback()
    except psycopg.OperationalError as exc:
        raise IngestError(f"database unavailable: {exc}") from exc
    return report
