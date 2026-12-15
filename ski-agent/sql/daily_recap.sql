-- One recap per skier per day. Owned by ski-agent (recap). Database "ski", same PostgreSQL as concierge_job.
-- The save statement (an idempotent upsert that only upgrades degraded -> full) is in recap_store.py.

CREATE TABLE IF NOT EXISTS daily_recap (
    skier_id        INT     NOT NULL,
    day_id          INT     NOT NULL,
    answer          TEXT    NOT NULL,
    degraded        BOOLEAN NOT NULL,
    fallback_reason TEXT,
    llm_calls       INT     NOT NULL DEFAULT 0,
    tokens_in       INT     NOT NULL DEFAULT 0,
    tokens_out      INT     NOT NULL DEFAULT 0,
    cost_usd        DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_ms      BIGINT  NOT NULL,
    PRIMARY KEY (skier_id, day_id)
);
