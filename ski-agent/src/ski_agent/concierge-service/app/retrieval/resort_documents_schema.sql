-- Concierge Resort RAG: PostgreSQL schema (database `ski`, schema `concierge`).
-- Separate from Conversation History (concierge_schema.sql); no foreign keys to Java-owned tables.
--
-- PREREQUISITE (database bootstrap, once, by the database owner; NOT run by the service):
--   the server must run an image with pgvector (pgvector/pgvector:pg16), then
--   CREATE EXTENSION IF NOT EXISTS vector;
--
-- Applied by scripts/ingest_resort_docs.py (CREATE ... IF NOT EXISTS), never by API requests.
-- No vector (HNSW/IVFFlat) index on purpose: the corpus is small, so an exact cosine scan
-- is fast and, unlike an approximate index combined with the resort filter, always returns top-k.

CREATE SCHEMA IF NOT EXISTS concierge;

CREATE TABLE IF NOT EXISTS concierge.resort_documents (
    document_id     TEXT        PRIMARY KEY,           -- stable id from the corpus file
    resort_id       INT,                               -- 1..10 like the Java backend; NULL = global
    document_type   VARCHAR(20) NOT NULL,
    lift_id         INT,                               -- 1..40 like the Java backend; lift rows only (NULL for trails, which use lift_ids)
    title           TEXT        NOT NULL,
    content         TEXT        NOT NULL,
    source          TEXT        NOT NULL,              -- provenance, e.g. synthetic-sample:resort_1.json
    content_hash    CHAR(64)    NOT NULL,              -- SHA-256 of the document fields
    embedding_model TEXT        NOT NULL,              -- queries only compare rows of their own model
    embedding       VECTOR(384) NOT NULL,              -- sentence-transformers/all-MiniLM-L6-v2
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT resort_documents_type_check
        CHECK (document_type IN ('lift', 'trail', 'hours', 'general')),
    CONSTRAINT resort_documents_resort_range CHECK (resort_id BETWEEN 1 AND 10),
    CONSTRAINT resort_documents_lift_range CHECK (lift_id BETWEEN 1 AND 40),
    CONSTRAINT resort_documents_global_only_general
        CHECK (resort_id IS NOT NULL OR document_type = 'general'),
    CONSTRAINT resort_documents_lift_needs_lift_id
        CHECK (document_type <> 'lift' OR lift_id IS NOT NULL)
);

-- Trails can be served by several lifts. Added by ALTER (not in CREATE TABLE) so that an existing
-- table is upgraded in place: a new column with a default; no existing row or column is changed.
ALTER TABLE concierge.resort_documents
    ADD COLUMN IF NOT EXISTS lift_ids INT[] NOT NULL DEFAULT '{}'
        CONSTRAINT resort_documents_lift_ids_range
        CHECK (array_position(lift_ids, NULL) IS NULL AND 1 <= ALL (lift_ids) AND 40 >= ALL (lift_ids));

-- Scope filter of every query: (resort_id = $1 OR resort_id IS NULL), optionally by type.
CREATE INDEX IF NOT EXISTS resort_documents_scope
    ON concierge.resort_documents (resort_id, document_type);
