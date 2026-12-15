| check | result | detail |
|---|---|---|
| schema restored | FAIL | indexes differ: missing ['concierge_job_created'], extra [] |
| row counts within the backup's window | PASS | 7 tables, 1778616 rows; 7 exactly equal (nothing written to them during the dump) |
| skier stats equal the test data's expected answers | PASS | 22876 skiers, 0 different |
| leaderboards equal the test data's expected answers | PASS | 10 leaderboards, 0 different |
| skier stats equal the source database | PASS | 22876 skiers, 0 different |
| leaderboards equal the source database | PASS | 10 leaderboards, 0 different |
