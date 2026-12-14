-- Concierge Conversation History: PostgreSQL schema (database `ski`, schema `concierge`).
-- Owned by the Python Concierge service. It does not touch the Java-owned tables (skier_day, ...,
-- concierge_job) and has no foreign key to them: job_id is only a logical link to concierge_job.
-- PostgresConversationHistory runs this file at startup (CREATE ... IF NOT EXISTS, the same convention as
-- the Java consumer and servlet), so applying it by hand is optional:
--   docker exec -i pg psql -U ski -d ski < concierge_schema.sql

CREATE SCHEMA IF NOT EXISTS concierge;

-- One row per conversation. skier_id is INT like the Java tables; the owner never changes.
CREATE TABLE IF NOT EXISTS concierge.conversations (
    id         TEXT        PRIMARY KEY,
    skier_id   INT         NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- User-facing turns only: the question and the final answer of each completed job.
-- (conversation_id, job_id, role) is the idempotency key: a retried job cannot add a second copy.
CREATE TABLE IF NOT EXISTS concierge.conversation_messages (
    id              BIGSERIAL   PRIMARY KEY,
    conversation_id TEXT        NOT NULL,
    job_id          TEXT        NOT NULL,
    role            VARCHAR(20) NOT NULL,
    content         TEXT        NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT conversation_messages_conversation_fk
        FOREIGN KEY (conversation_id) REFERENCES concierge.conversations (id),
    CONSTRAINT conversation_messages_role_check CHECK (role IN ('user', 'assistant')),
    CONSTRAINT conversation_messages_turn_unique UNIQUE (conversation_id, job_id, role)
);

-- Most recent N messages of one conversation: reads only the first N index entries.
CREATE INDEX IF NOT EXISTS conversation_messages_recent
    ON concierge.conversation_messages (conversation_id, id DESC);
