# Backups: restore check and impact under load — LOCAL MEASUREMENTS

> **Local measurements, 2026-12-13, on one laptop. Not AWS numbers; do not compare them with EC2 runs.**
> Everything ran on the same machine (Apple Silicon, 12 cores, 24 GB; Docker Desktop VM with 12 CPUs and 8 GB):
> JMeter, **one** Tomcat server (EC2 has four behind a load balancer), the consumer, RabbitMQ and PostgreSQL in Docker.
> A local folder stood in for S3. The database was small (500,000 starting swipes; about 260 MB at the end of a run).

## Setup

- Database: PostgreSQL 16.16 (`postgres:16` image), user and database `ski`, the EC2 settings of
  `ski-database/postgresql_tuning.sql` (shared_buffers 2 GB, max_wal_size 12 GB, synchronous_commit off, ...). Started by
  `LOCAL_PG=docker bash ski-client/jmeter/local/local_stack.sh start`.
- Backups: `pg_backup.sh` with `PG_MODE=docker` (`docker exec ... pg_dump -Fc`), copied to `file://` instead of S3.
  Restores: `pg_restore_verify.sh` with `RESTORE_MODE=docker`, a new `postgres:16` container each time.
- App: ski-server and ski-consumer as on `main` (c5efe66), built locally; JMeter 5.6.3 (Java 21).
- Workload (the JMeter mixed test, `ski-client/jmeter/run_mixed.sh`, data profile `aws`): 50 users, a fixed
  1,000 requests/s (50% skier stats, 20% leaderboards, 30% swipes), 30 s warm-up + 240 s measured. Each run starts with
  `--reset`: the swipe tables emptied and the same 500,000 swipes loaded (day 222); the test's reads ask about day 222, its
  writes go to day 223.
- Runs, in this order: no backup, backups, no backup, backups. Backups started 60, 120 and 180 s into the measured window
  (`impact/run_impact.sh`); after each of those runs, every backup was restored into a fresh database and checked.

## 1. Backup and restore with PostgreSQL 16 in Docker (idle database)

| backup | dump size | pg_dump | fresh PostgreSQL 16 | pg_restore -j 2 | **recovery time** | checks |
|---|---|---|---|---|---|---|
| ski_20261213T232839Z, 1,778,616 rows | 18.0 MB | 1.5 s | 1.8 s | 1.4 s | **3.3 s** | all PASS |

Recovery time = fetch + start a fresh database + restore. Checks (all PASS): same tables, indexes and materialized views;
row counts within the backup's window; day 222 totals equal the test data (500,000 runs, 111,984,406 vertical); stats of
22,876 skiers and 10 leaderboards equal both the test's expected answers and the live database
(`restore-docker-pg16/clean_restore/`).

The checks fail when they should (`restore-docker-pg16/`):

| change made to a restored copy | result |
|---|---|
| +1 run on every row of skier 36, whom the test never asks about | passed at first (the stats check covers only the skiers the test asks about); FAIL after adding the day-totals check (day 222: 500,006 runs instead of 500,000) |
| skier 4's favourite lift +100 runs, and index `concierge_job_created` dropped | stats FAIL (vs. expected answers and vs. the source), schema FAIL |

## 2. Does taking a backup slow the system down?

"During" = requests sent while a backup was running. In the runs without backups, the same seconds of the measured
window. Both kinds of run sent about the same number of requests in these seconds. All runs of each kind put together:

| | seconds | requests | req/s | mean ms | p50 | p95 | p99 | max | errors |
|---|---|---|---|---|---|---|---|---|---|
| no backups, those seconds | 14.3 | 14,443 | 1,013 | 2.1 | 1 | 7 | 13 | 52 | 0 |
| **backups running** | 14.3 | 14,422 | 1,012 | 2.2 | 1 | 8 | 15 | 41 | 0 |

By request type, during the backups and the same seconds without, pair by pair (ms):

| request | pair | no backup: mean / p50 / p95 / p99 | backups: mean / p50 / p95 / p99 |
|---|---|---|---|
| GET leaderboard | 1 | 6.6 / 6 / 10 / 15 | 7.6 / 6 / 14 / 30 |
| GET leaderboard | 2 | 5.0 / 4 / 7 / 26 | 5.4 / 5 / 7 / 10 |
| GET skier stats | 1 | 1.3 / 1 / 3 / 5 | 1.8 / 1 / 5 / 20 |
| GET skier stats | 2 | 1.8 / 1 / 4 / 16 | 1.2 / 1 / 3 / 6 |
| POST swipe | 1 | 0.4 / 0 / 1 / 2 | 0.3 / 0 / 1 / 1 |
| POST swipe | 2 | 0.4 / 0 / 1 / 3 | 0.2 / 0 / 1 / 1 |

What this shows, for this small database on this laptop:

- **Throughput and correctness did not change.** Every run held 1,000 requests/s with 0 errors in about 270,000
  requests; every accepted swipe (about 80,800 per run) reached PostgreSQL and every read returned the expected data,
  in the runs with backups as in the runs without.
- **No consistent latency difference while a backup ran.** The tail moved in different directions in the two pairs
  (leaderboard p99 15 → 30 ms in pair 1, 26 → 10 ms in pair 2). Only the leaderboard mean was a little higher with
  backups in both pairs (+1.0 and +0.4 ms). Leaderboards are the slowest of the three requests here.
- **The differences between runs were larger than any backup effect.** The whole-window p99 was 55 and 89 ms in the
  first pair and 25 and 21 ms in the second (`impact/impact.md`). In every run, the backup seconds had a lower p99
  than the rest of the same run. So comparing "during" with "the rest of the same run" would mislead; this
  comparison uses the same seconds of runs without backups.
- **The backups were short:** each job (row counts, `pg_dump`, row counts, copy) took 2.2–2.8 s, `pg_dump` 1.5–1.7 s
  under load (1.5 s idle). On EC2 the database will be larger and the dump longer (A3: 53.8 s for 13.3 million swipes),
  with PostgreSQL on its own node. The same test, run there, is what shows the impact at that size.

## 3. The six backups taken under load

| run | backup | rows before → after the dump | dump size | job | pg_dump | restore check | recovery time |
|---|---|---|---|---|---|---|---|
| pair 1 | ski_20261213T234710Z | 1,849,054 → 1,851,867 | 18.6 MB | 2.8 s | 1.7 s | PASS | 4.9 s |
| pair 1 | ski_20261213T234810Z | 1,933,711 → 1,936,284 | 19.4 MB | 2.3 s | 1.6 s | PASS | 5.1 s |
| pair 1 | ski_20261213T234910Z | 2,016,175 → 2,018,893 | 20.1 MB | 2.5 s | 1.7 s | PASS | 5.2 s |
| pair 2 | ski_20261214T001417Z | 1,850,084 → 1,852,723 | 18.6 MB | 2.2 s | 1.5 s | PASS | 2.6 s |
| pair 2 | ski_20261214T001517Z | 1,934,873 → 1,937,308 | 19.4 MB | 2.2 s | 1.5 s | PASS | 2.6 s |
| pair 2 | ski_20261214T001617Z | 2,017,467 → 2,019,994 | 20.1 MB | 2.2 s | 1.6 s | PASS | 2.6 s |

All 6 scheduled backups were taken, identified (by `pg_backup.sh`'s own output: these runs were made before
`run_impact.sh` got its backup check) and restored. 2,400–2,800 rows were written during each dump. Each restored copy held a count between the "before" and "after"
counts, as a consistent snapshot should, and its skier stats, leaderboards and day 222 totals matched exactly.

## A run that is not used

A third run stopped during its preload because the laptop's disk filled up (`impact/failed/NOTE.md`). That is why
pairs 1 and 2 were taken about 15 minutes apart, with a Docker restart in between.

## Files

- `impact/impact.md`, `impact/impact.json`: the full comparison (also "the 10 s after" each backup, and each run);
  `impact/per_second.csv`: requests, errors, p50 and p99 per second of every run, marked where a backup ran.
- `impact/<run>/`: `windows.json` (when each backup ran), `runner.out`, `backup_<n>.log`, `jmeter/` (the JMeter test's
  summary, checks and run record; the raw `results.jtl` and the HTML report stay on the laptop, they are not in Git),
  `restores/` (the restore reports).
- `restore-docker-pg16/`: the idle restore check and the tampered copies.

Re-create the comparison:
`python3 ../../impact/impact_report.py impact/nobackup_1_* impact/backup_1_* impact/nobackup_2_* impact/backup_2_*`
(from this folder; it needs the raw `results.jtl` files).
