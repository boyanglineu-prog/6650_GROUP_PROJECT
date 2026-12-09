-- Materialized views for the analytics endpoints (created and refreshed by the consumer, DbWriters.java,
-- every MV_REFRESH_SEC seconds with REFRESH MATERIALIZED VIEW CONCURRENTLY, which needs a unique index on each view).
-- Refresh order matters: mv_participation_runs is built from mv_skier_totals.
-- Effect (measured): top skiers 328-499 ms -> 3.7 ms, top resorts 297-498 -> 1.3 ms, participation 535-923 -> 5.6 ms.
-- Cost: about 2.5 s of database work per refresh with 413k rows; analytics are up to MV_REFRESH_SEC seconds old.

CREATE MATERIALIZED VIEW IF NOT EXISTS mv_skier_totals AS
    SELECT skier_id, SUM(vertical)::bigint AS vertical, SUM(runs)::bigint AS runs
    FROM skier_day GROUP BY skier_id;
CREATE UNIQUE INDEX IF NOT EXISTS mv_skier_totals_pk  ON mv_skier_totals (skier_id);
CREATE INDEX        IF NOT EXISTS mv_skier_totals_top ON mv_skier_totals (vertical DESC, skier_id);

CREATE MATERIALIZED VIEW IF NOT EXISTS mv_resort_totals AS
    SELECT resort_id, SUM(runs)::bigint AS runs, SUM(vertical)::bigint AS vertical,
           COUNT(DISTINCT skier_id)::bigint AS distinct_skiers
    FROM skier_day GROUP BY resort_id;
CREATE UNIQUE INDEX IF NOT EXISTS mv_resort_totals_pk ON mv_resort_totals (resort_id);

CREATE MATERIALIZED VIEW IF NOT EXISTS mv_participation_runs AS
    SELECT CASE WHEN runs = 1 THEN '1' WHEN runs = 2 THEN '2' WHEN runs = 3 THEN '3'
                WHEN runs <= 5 THEN '4-5' WHEN runs <= 10 THEN '6-10' ELSE '11+' END AS bucket,
           COUNT(*)::bigint AS skiers
    FROM mv_skier_totals GROUP BY 1;
CREATE UNIQUE INDEX IF NOT EXISTS mv_participation_runs_pk ON mv_participation_runs (bucket);

CREATE MATERIALIZED VIEW IF NOT EXISTS mv_participation_resorts AS
    SELECT n, COUNT(*)::bigint AS skiers
    FROM (SELECT skier_id, COUNT(*) AS n FROM skier_resort GROUP BY skier_id) t GROUP BY n;
CREATE UNIQUE INDEX IF NOT EXISTS mv_participation_resorts_pk ON mv_participation_resorts (n);
