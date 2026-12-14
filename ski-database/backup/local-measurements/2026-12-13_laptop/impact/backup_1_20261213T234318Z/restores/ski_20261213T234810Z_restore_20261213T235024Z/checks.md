| check | result | detail |
|---|---|---|
| schema restored | PASS | 7 tables, 15 indexes, 4 materialized views (all populated) |
| row counts within the backup's window | PASS | 7 tables, 1934145 rows; 1 exactly equal (nothing written to them during the dump) |
| day 222 totals equal the test data's preload | PASS | runs 500000, vertical 111984406 (expected 500000, 111984406) |
| skier stats equal the test data's expected answers | PASS | 22876 skiers, 0 different |
| leaderboards equal the test data's expected answers | PASS | 10 leaderboards, 0 different |
| skier stats equal the source database | PASS | 22876 skiers, 0 different |
| leaderboards equal the source database | PASS | 10 leaderboards, 0 different |
