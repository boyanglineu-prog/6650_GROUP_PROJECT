-- Assignment 4: create the two secondary indexes on skier_day again.
--   docker exec -i pg psql -U ski -d ski < indexes_on.sql
-- On a table with millions of rows this takes seconds to minutes and blocks writes while it builds:
-- run it when no load test is running, then `ANALYZE skier_day;` so the planner knows the new indexes.
CREATE INDEX IF NOT EXISTS skier_day_leaderboard ON skier_day (resort_id, day_id, vertical DESC);
CREATE INDEX IF NOT EXISTS skier_day_skier ON skier_day (skier_id);
ANALYZE skier_day;
