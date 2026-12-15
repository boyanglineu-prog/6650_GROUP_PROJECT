-- PostgreSQL settings for a 4 GB database node (t3.medium: 2 vCPU, 4 GB), applied with ALTER SYSTEM
-- (stored in postgresql.auto.conf in the data volume; shared_buffers needs a restart: docker restart pg).
--   docker exec -i pg psql -U ski -d ski < postgresql_tuning_4gb.sql && docker restart pg
-- Same as postgresql_tuning.sql (the 8 GB node of the final tests) except the three memory settings, scaled down.
-- The 500,000-swipe preload and the JMeter runs keep the database small (a few hundred MB, at most 1.9 GB of memory used on the
-- 8 GB node in the 30-minute run), so this fits. It is NOT meant for the 13-million-swipe endurance run: a 2 GB node fell from
-- 7,400 to 4,500 swipes/s there because the six indexes no longer fit in memory.
ALTER SYSTEM SET shared_buffers = '1536MB';       -- 2 GB on the 8 GB node; 40% of the 3.8 GB: as high as is safe, the rest is for the OS cache, the container and 30 connections
ALTER SYSTEM SET effective_cache_size = '3GB';    -- planner hint: shared buffers + OS cache (5 GB on the 8 GB node)
ALTER SYSTEM SET maintenance_work_mem = '256MB';  -- index builds, VACUUM and the materialized view refresh
ALTER SYSTEM SET wal_buffers = '64MB';            -- 16 MB by default (3% of shared_buffers); the consumer writes in large batches
ALTER SYSTEM SET max_wal_size = '12GB';           -- unchanged. Needs free disk: use a root volume of at least 30 GB (the WAL can grow to this before a checkpoint)
ALTER SYSTEM SET checkpoint_timeout = '15min';
ALTER SYSTEM SET wal_compression = 'on';
ALTER SYSTEM SET synchronous_commit = 'off';      -- write-behind design: a crash may lose the last fraction of a second of commits
ALTER SYSTEM SET work_mem = '8MB';                -- 16 MB on the 8 GB node; a few concurrent COUNT(DISTINCT) queries stay in memory
