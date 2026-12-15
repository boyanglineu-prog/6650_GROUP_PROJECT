# Restore check of ski_20261213T232839Z: PASS

Backup taken 2026-12-13T23:28:39Z (laptop-docker-pg16), 17999226 bytes, SHA-256 matches its manifest. Restored into a container postgres:16 (PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1); the source was 16.16 (Debian 16.16-1.pgdg13+1)).

| step | seconds |
|---|---|
| fetch from the backup store | 0.0 |
| start a fresh, empty PostgreSQL | 1.2 |
| pg_restore -j 2 | 1.9 |
| **recovery time** (the three above) | **3.1** |
| verification | 1.7 |

The backup itself took 1.5 s (pg_dump) + 0.1 s (upload).

| check | result | detail |
|---|---|---|
| schema restored | PASS | 7 tables, 15 indexes, 4 materialized views (all populated) |
| row counts within the backup's window | PASS | 7 tables, 1778616 rows; 7 exactly equal (nothing written to them during the dump) |
| day 222 totals equal the test data's preload | PASS | runs 500000, vertical 111984406 (expected 500000, 111984406) |
| skier stats equal the test data's expected answers | PASS | 22876 skiers, 0 different |
| leaderboards equal the test data's expected answers | PASS | 10 leaderboards, 0 different |
| skier stats equal the source database | PASS | 22876 skiers, 0 different |
| leaderboards equal the source database | PASS | 10 leaderboards, 0 different |

