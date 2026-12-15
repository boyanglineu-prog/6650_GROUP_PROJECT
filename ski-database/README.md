# Database node (1 x EC2, PostgreSQL 16 in Docker)

PostgreSQL 16, self-hosted in a Docker container (`pg`, database and user `ski`) on one EC2 node, because RDS was blocked by the lab policy. Run the scripts **on the database node** (copy them there with `scp`).

| file | what it does |
|---|---|
| `schema.sql` | The six tables (`skier_day`, `skier_lift`, `skier_resort`, `swipe_second`, `skier_minute`, `processed_event`) with their primary keys and the two secondary indexes on `skier_day` (leaderboard and skier lookup). A reference copy: the consumer runs the same `CREATE ... IF NOT EXISTS` statements at startup, so applying it by hand is optional. |
| `views.sql` | The four materialized views for the analytics endpoints (`mv_skier_totals`, `mv_resort_totals`, `mv_participation_runs`, `mv_participation_resorts`) and their unique indexes. Also created by the consumer at startup and refreshed by it every 10 s (`REFRESH MATERIALIZED VIEW CONCURRENTLY`). |
| `postgresql_tuning.sql` | The server settings used for the final tests, applied with `ALTER SYSTEM`: `shared_buffers` 2 GB, `effective_cache_size` 5 GB, `max_wal_size` 12 GB, `checkpoint_timeout` 15 min, `wal_compression`, `synchronous_commit` off, `work_mem` 16 MB. `shared_buffers` needs a restart (`docker restart pg`). Each setting has a comment with the reason. |
| `postgresql_tuning_4gb.sql` | The same settings scaled down for a 4 GB node (`t3.medium`): `shared_buffers` 1 GB, `effective_cache_size` 2.5 GB, `work_mem` 8 MB. Use it when the lab does not allow a `t3.large`: `bash setup_postgres.sh '<password>' postgresql_tuning_4gb.sql`. Fine for the preload and the JMeter runs, not for the 13-million-swipe endurance run. |
| `setup_postgres.sh` | Starts the `postgres:16` container and applies `postgresql_tuning.sql`: `bash setup_postgres.sh '<password>'`. It collects the commands that were run by hand on the node; it is a reference for reproducing the setup. Needs `postgresql_tuning.sql` in the same folder. |
| `explain_queries.sql` | Read-only diagnostics, run after a full test while the tables are filled: table and index sizes, column selectivity, and `EXPLAIN (ANALYZE, BUFFERS)` for the four core and the analytics queries. The evidence behind the index choices in the design document. Run it before `/reset`: `docker exec -i pg psql -U ski -d ski < explain_queries.sql > explain_with_indexes.txt`. |
| `backup_restore_test.sh` | The recovery test: records the row counts, runs `pg_dump -Fc`, restores into a scratch database with `pg_restore`, compares the counts, and cleans up. Result on 13.3 million swipes: dump 53.8 s (312 MB), restore 2 min 2 s, counts identical. |
| `backup/` | Scheduled backups to S3 (systemd timer, every 6 hours) and a restore check into a fresh database that compares skier stats and leaderboards and records the recovery time. See `backup/README.md`. |

The tables hold aggregates (one row per key), not one row per swipe. The database design document in the Assignment 3 report explains the schema, the indexes and the backup policy. The `concierge_job` table (jobs and answers of the concierge) is created by the servlet at startup (`util/JobStore.java`).

## Deploy

**Needs:** Docker (`sudo dnf install -y docker && sudo systemctl enable --now docker && sudo usermod -aG docker ec2-user`, then log in again) and enough memory: the final tests ran on a `t3.large` (8 GB) with `shared_buffers` 2 GB; a 2 GB node ran out of memory under load. Start this node first, together with RabbitMQ.
**Port:** 5432, open to the consumer, the ingest nodes and the agent node.

**Steps:**
1. Copy the folder: `scp -r -i <key.pem> ski-database ec2-user@<node-ip>:~`
2. On the node: `cd ski-database && bash setup_postgres.sh '<password for the ski user>'`. It starts the `postgres:16` container `pg` (data in the volume `pgdata`, restart after a reboot), applies `postgresql_tuning.sql` and restarts the container.
3. Nothing else to create: the consumer creates the tables and views at startup, and the servlet creates the `concierge_job` table. `schema.sql` and `views.sql` are reference copies.

**Check:** `docker exec pg psql -U ski -d ski -Atc "SHOW shared_buffers"` prints `2GB`. After the consumer has started: `docker exec pg psql -U ski -d ski -c "\dt"` lists the tables.

**Afterwards:** `explain_queries.sql` after a full test (run it before `/reset`), `indexes_off.sql` / `indexes_on.sql` to switch the two secondary indexes, `backup_restore_test.sh` for the recovery test.
