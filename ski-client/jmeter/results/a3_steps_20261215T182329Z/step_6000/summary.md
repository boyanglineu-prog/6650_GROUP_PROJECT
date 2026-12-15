Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 6000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 755855 | 0 (0.00%) | 4200.5 | 44.4 | 36 | 61 | 288 | 2103 | 200: 755855 |
| POST swipe | 323675 | 0 (0.00%) | 1798.9 | 36.7 | 33 | 50 | 124 | 698 | 201: 323675 |
| **all** | 1079530 | 0 (0.00%) | 5999.3 | 42.1 | 35 | 57 | 222 | 2103 | 200: 755855, 201: 323675 |

Whole run (warm-up included), 240 s: 1441557 samples, 0 failed; accepted swipes (201): 432357; 429 answers: 0; answers with wrong data: 0.
