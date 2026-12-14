| check | result | detail |
|---|---|---|
| schema restored | FAIL | indexes differ: missing ['concierge_job_created'], extra [] |
| row counts within the backup's window | PASS | 7 tables, 1778616 rows; 7 exactly equal (nothing written to them during the dump) |
| day 222 totals equal the test data's preload | PASS | runs 500000, vertical 111984406 (expected 500000, 111984406) |
| skier stats equal the test data's expected answers | FAIL | 22876 skiers, 1 different; e.g. 4: restored ('10', '2297', '4', '101', '6'), expected ('10', '2297', '4', '1', '6') |
| leaderboards equal the test data's expected answers | PASS | 10 leaderboards, 0 different |
| skier stats equal the source database | FAIL | 22876 skiers, 1 different; e.g. 4: restored ('10', '2297', '4', '101', '6'), expected ('10', '2297', '4', '1', '6') |
| leaderboards equal the source database | PASS | 10 leaderboards, 0 different |
