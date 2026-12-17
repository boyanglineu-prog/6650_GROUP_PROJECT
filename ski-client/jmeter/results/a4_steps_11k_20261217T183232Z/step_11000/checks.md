# Checks: PASS

| check | result | detail |
|---|---|---|
| JMeter run complete | PASS | exit 0, end of run, samples cover 242 of 240 s |
| starting data in place | PASS | already in the database (no reset); day 222 runs 500000 (expected 500000), vertical 111984406 (expected 111984406) |
| reads return the expected data | PASS | 1847646 reads, 0 with wrong data |
| no rate limiting (429) | PASS | 0 answers were 429 |
| errors under 0.1% | PASS | 0 of 2639117 requests failed (0.000%) |
| every accepted swipe reached PostgreSQL | PASS | accepted (201, warm-up included) 791471; stored on day 223: 5350636 -> 6142107 (+791471) after waiting 0 s |
| nothing dead-lettered | PASS | dlqEvents +0 |
| target rate reached | PASS | 10838.3 of 11000 requests/s in steady state (99%) |
