-- Assignment 3: PostgreSQL schema. The consumer (DbWriter.java) runs the same statements at startup
-- (CREATE ... IF NOT EXISTS), so applying this file by hand is optional; it is here as the reference.
-- All tables hold AGGREGATES (one row per key), not one row per swipe, so 10,000 swipes/s become a few
-- thousand row updates per flush.

-- Query 1 (skier stats) and 2 (leaderboard), plus the analytics views
CREATE TABLE IF NOT EXISTS skier_day (
    resort_id INT NOT NULL,
    day_id    INT NOT NULL,
    skier_id  INT NOT NULL,
    vertical  BIGINT NOT NULL,
    runs      BIGINT NOT NULL,
    PRIMARY KEY (resort_id, day_id, skier_id)          -- upsert target, and lookups by (resort, day)
);
-- leaderboard: top N by vertical for one (resort, day): reads only the first N index entries
CREATE INDEX IF NOT EXISTS skier_day_leaderboard ON skier_day (resort_id, day_id, vertical DESC);
-- skier stats: all rows of one skier (high selectivity: about 4.7 rows per skier)
CREATE INDEX IF NOT EXISTS skier_day_skier ON skier_day (skier_id);

-- favorite lift of a skier (primary key prefix on skier_id serves the lookup)
CREATE TABLE IF NOT EXISTS skier_lift (
    skier_id INT NOT NULL,
    lift_id  INT NOT NULL,
    runs     BIGINT NOT NULL,
    PRIMARY KEY (skier_id, lift_id)
);

-- query 3 (resorts a skier visited) and participation by resorts
CREATE TABLE IF NOT EXISTS skier_resort (
    skier_id      INT NOT NULL,
    resort_id     INT NOT NULL,
    last_activity TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (skier_id, resort_id)
);

-- swipe rates (per second / per minute)
CREATE TABLE IF NOT EXISTS swipe_second (
    epoch_sec BIGINT PRIMARY KEY,
    swipes    BIGINT NOT NULL
);

-- query 4 (distinct active skiers in a time window): epoch_minute first, so a window is one index range
CREATE TABLE IF NOT EXISTS skier_minute (
    epoch_minute BIGINT NOT NULL,
    skier_id     INT NOT NULL,
    PRIMARY KEY (epoch_minute, skier_id)
);

-- idempotent writes: one row per event id; a flush inserts the ids with ON CONFLICT DO NOTHING RETURNING
-- and adds to the totals only the ids that were new, in the same transaction.
-- (It grows by one row per swipe: about 140 bytes of table + index per row; pruning old ids is future work.)
CREATE TABLE IF NOT EXISTS processed_event (
    event_id TEXT PRIMARY KEY
);
