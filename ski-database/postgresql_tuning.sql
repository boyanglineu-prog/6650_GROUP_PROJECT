-- PostgreSQL settings used for the final tests (applied with ALTER SYSTEM, stored in postgresql.auto.conf in the data volume;
-- shared_buffers needs a restart: docker restart pg). Final database node: t3.large (2 vCPU, 8 GB).
--   docker exec -i pg psql -U ski -d ski < postgresql_tuning.sql && docker restart pg
ALTER SYSTEM SET shared_buffers = '2GB';          -- was 128 MB default, then 512 MB on the 2 GB node. THE decisive change: the random-write
                                                  -- working set (6 indexes) must fit in memory, or every insert waits for a page write
ALTER SYSTEM SET effective_cache_size = '5GB';    -- planner hint: memory available for caching (shared buffers + OS cache)
ALTER SYSTEM SET max_wal_size = '12GB';           -- fewer forced checkpoints (4 GB forced one about every 3 minutes at 20 MB/s of WAL;
                                                  -- 12 GB cut the stalls in the 30-minute run from about 9 to 3; applies on reload)
ALTER SYSTEM SET checkpoint_timeout = '15min';
ALTER SYSTEM SET wal_compression = 'on';
ALTER SYSTEM SET synchronous_commit = 'off';      -- write-behind design: a crash may lose the last fraction of a second of commits
ALTER SYSTEM SET work_mem = '16MB';               -- the COUNT(DISTINCT) queries no longer spill to disk
