# Checks: PASS

| check | result | detail |
|---|---|---|
| JMeter run complete | PASS | exit 0, end of run, samples cover 25 of 25 s |
| starting data in place | PASS | reset, then loaded 500000 swipes; day 222 runs 500000 (expected 500000), vertical 111984406 (expected 111984406) |
| reads return the expected data | PASS | 81 reads, 0 with wrong data |
| no rate limiting (429) | PASS | 0 answers were 429 |
| errors under 0.1% | PASS | 0 of 126 requests failed (0.000%) |
| every accepted swipe reached PostgreSQL | PASS | accepted (201, warm-up included) 45; stored on day 223: 0 -> 45 (+45) after waiting 0 s |
| nothing dead-lettered | PASS | dlqEvents +0 |
| target rate reached | PASS | 5.0 of 5 requests/s in steady state (100%) |
