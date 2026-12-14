# Checks: PASS

| check | result | detail |
|---|---|---|
| JMeter run complete | PASS | exit 0, end of run, samples cover 240 of 240 s |
| starting data in place | PASS | already in the database (no reset); day 222 runs 500000 (expected 500000), vertical 111984406 (expected 111984406) |
| reads return the expected data | PASS | 1323782 reads, 0 with wrong data |
| no rate limiting (429) | PASS | 0 answers were 429 |
| errors under 0.1% | PASS | 0 of 1890808 requests failed (0.000%) |
| every accepted swipe reached PostgreSQL | PASS | accepted (201, warm-up included) 567026; stored on day 223: 3653190 -> 4220216 (+567026) after waiting 1 s |
| nothing dead-lettered | PASS | dlqEvents +0 |
| target rate reached | WARN | 8402.7 of 10000 requests/s in steady state (84%) |
