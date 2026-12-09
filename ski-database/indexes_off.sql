-- Assignment 4: drop the two secondary indexes on skier_day (the primary key stays).
-- Use it to measure the read queries without them, without restarting the consumer:
--   docker exec -i pg psql -U ski -d ski < indexes_off.sql
-- Leaderboard (resort, day, top by vertical) and skier stats (by skier id) then become table scans.
DROP INDEX IF EXISTS skier_day_leaderboard;
DROP INDEX IF EXISTS skier_day_skier;
