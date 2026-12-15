Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 2000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 251899 | 0 (0.00%) | 1399.7 | 33.6 | 33 | 42 | 53 | 1107 | 200: 251899 |
| POST swipe | 107914 | 0 (0.00%) | 599.6 | 30.3 | 29 | 38 | 48 | 280 | 201: 107914 |
| **all** | 359813 | 0 (0.00%) | 1999.3 | 32.6 | 32 | 41 | 52 | 1107 | 200: 251899, 201: 107914 |

Whole run (warm-up included), 240 s: 480373 samples, 0 failed; accepted swipes (201): 143983; 429 answers: 0; answers with wrong data: 0.
