# Checks: PASS

| check | result | detail |
|---|---|---|
| JMeter run complete | PASS | exit 0, end of run, samples cover 240 of 240 s |
| starting data in place | PASS | already in the database (no reset); day 222 runs 500000 (expected 500000), vertical 111984406 (expected 111984406) |
| reads return the expected data | PASS | 1008510 reads, 0 with wrong data |
| no rate limiting (429) | PASS | 0 answers were 429 |
| errors under 0.1% | PASS | 0 of 1440561 requests failed (0.000%) |
| every accepted swipe reached PostgreSQL | PASS | accepted (201, warm-up included) 432051; stored on day 223: 2652392 -> 3084443 (+432051) after waiting 1 s |
| nothing dead-lettered | PASS | dlqEvents +0 |
| target rate reached | PASS | 5996.4 of 6000 requests/s in steady state (100%) |
