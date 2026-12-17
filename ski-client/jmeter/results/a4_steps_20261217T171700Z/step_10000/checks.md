# Checks: FAIL

| check | result | detail |
|---|---|---|
| JMeter run complete | PASS | exit 0, end of run, samples cover 240 of 240 s |
| starting data in place | PASS | already in the database (no reset); day 222 runs 500000 (expected 500000), vertical 111984406 (expected 111984406) |
| reads return the expected data | PASS | 1566415 reads, 0 with wrong data |
| no rate limiting (429) | PASS | 0 answers were 429 |
| errors under 0.1% | PASS | 66 of 2237332 requests failed (0.003%); most common: Test failed: code expected to equal /

****** received  : [[[Non HTTP response code: java.net.SocketTimeoutException]]]

****** comparison: [[[201                                                    ]]]

/ |
| every accepted swipe reached PostgreSQL | FAIL | accepted (201, warm-up included) 670902; stored on day 223: 1620814 -> 2291731 (+670917) after waiting 11 s; the consumer never became idle with the count matching |
| nothing dead-lettered | PASS | dlqEvents +0 |
| target rate reached | WARN | 9074.7 of 10000 requests/s in steady state (91%) |
