# Restore check of ski_20261214T001617Z: PASS

Backup taken 2026-12-14T00:16:17Z (laptop-docker-pg16), 20102086 bytes, SHA-256 matches its manifest. Restored into a container postgres:16 (PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1); the source was 16.16 (Debian 16.16-1.pgdg13+1)).

| step | seconds |
|---|---|
| fetch from the backup store | 0.0 |
| start a fresh, empty PostgreSQL | 1.1 |
| pg_restore -j 2 | 1.5 |
| **recovery time** (the three above) | **2.6** |
| verification | 1.7 |

The backup itself took 1.6 s (pg_dump) + 0.0 s (upload).

| check | result | detail |
|---|---|---|
| schema restored | PASS | 7 tables, 15 indexes, 4 materialized views (all populated) |
| row counts within the backup's window | PASS | 7 tables, 2017760 rows; 1 exactly equal (nothing written to them during the dump) |
| day 222 totals equal the test data's preload | PASS | runs 500000, vertical 111984406 (expected 500000, 111984406) |
| skier stats equal the test data's expected answers | PASS | 22876 skiers, 0 different |
| leaderboards equal the test data's expected answers | PASS | 10 leaderboards, 0 different |
| skier stats equal the source database | PASS | 22876 skiers, 0 different |
| leaderboards equal the source database | PASS | 10 leaderboards, 0 different |

