-- Part 3, step 1 (indexing): sizes, selectivity and query plans. Read-only.
-- Run on the DB node after a full 500K test (so the tables are filled):
--   docker exec -i pg psql -U ski -d ski < part3_explain.sql > explain_with_indexes.txt
\timing off
\pset pager off

\echo '=== 1. table and index sizes, row counts'
SELECT c.relname AS name, c.relkind AS kind, c.reltuples::bigint AS approx_rows,
       pg_size_pretty(pg_relation_size(c.oid)) AS size
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind IN ('r', 'i')
ORDER BY c.relkind, c.relname;

\echo '=== 2. selectivity: distinct values per indexed column (n_distinct < 0 means a fraction of the rows)'
ANALYZE;
SELECT tablename, attname, n_distinct, correlation
FROM pg_stats WHERE schemaname = 'public'
  AND tablename IN ('skier_day', 'skier_lift', 'skier_resort', 'swipe_second', 'skier_minute')
ORDER BY tablename, attname;

\echo '=== 3. the 4 core queries'
\echo '--- skier stats: runs and vertical per resort/day (index skier_day_skier)'
EXPLAIN (ANALYZE, BUFFERS) SELECT resort_id, day_id, runs, vertical FROM skier_day WHERE skier_id = 72251 ORDER BY resort_id, day_id;

\echo '--- skier favorite lift (primary key skier_lift)'
EXPLAIN (ANALYZE, BUFFERS) SELECT lift_id, runs FROM skier_lift WHERE skier_id = 72251 ORDER BY runs DESC, lift_id LIMIT 1;

\echo '--- leaderboard top 100 (index skier_day_leaderboard)'
EXPLAIN (ANALYZE, BUFFERS) SELECT skier_id, vertical, runs FROM skier_day WHERE resort_id = 1 AND day_id = 222 ORDER BY vertical DESC, skier_id LIMIT 100;

\echo '--- resorts visited by a skier (primary key skier_resort)'
EXPLAIN (ANALYZE, BUFFERS) SELECT resort_id, last_activity FROM skier_resort WHERE skier_id = 72251 ORDER BY last_activity DESC;

\echo '--- active skiers in a window (primary key skier_minute: epoch_minute first)'
EXPLAIN (ANALYZE, BUFFERS) SELECT COUNT(DISTINCT skier_id) FROM skier_minute
WHERE epoch_minute BETWEEN (SELECT MAX(epoch_minute) - 3 FROM skier_minute) AND (SELECT MAX(epoch_minute) FROM skier_minute);

\echo '=== 4. the analytics queries'
\echo '--- swipes per minute'
EXPLAIN (ANALYZE, BUFFERS) SELECT epoch_sec / 60 AS minute, SUM(swipes) FROM swipe_second GROUP BY minute ORDER BY minute;

\echo '--- top skiers overall'
EXPLAIN (ANALYZE, BUFFERS) SELECT skier_id, SUM(vertical) v, SUM(runs) r FROM skier_day GROUP BY skier_id ORDER BY v DESC, skier_id LIMIT 5;

\echo '--- top resorts'
EXPLAIN (ANALYZE, BUFFERS) SELECT resort_id, SUM(runs) r, SUM(vertical) v, COUNT(DISTINCT skier_id) s FROM skier_day GROUP BY resort_id ORDER BY r DESC, resort_id LIMIT 5;

\echo '--- participation: skiers by number of runs'
EXPLAIN (ANALYZE, BUFFERS) SELECT CASE WHEN r = 1 THEN '1' WHEN r = 2 THEN '2' WHEN r = 3 THEN '3' WHEN r <= 5 THEN '4-5' WHEN r <= 10 THEN '6-10' ELSE '11+' END AS bucket, COUNT(*)
FROM (SELECT skier_id, SUM(runs) r FROM skier_day GROUP BY skier_id) t GROUP BY bucket;

\echo '--- participation: skiers by number of resorts'
EXPLAIN (ANALYZE, BUFFERS) SELECT n, COUNT(*) FROM (SELECT skier_id, COUNT(*) n FROM skier_resort GROUP BY skier_id) t GROUP BY n ORDER BY n;
