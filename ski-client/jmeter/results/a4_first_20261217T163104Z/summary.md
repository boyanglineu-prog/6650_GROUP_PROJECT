Steady state: first 5 s dropped as warm-up. Times in ms; throughput in requests/s, target 5/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 60 | 0 (0.00%) | 3.1 | 29.3 | 26 | 36 | 174 | 174 | 200: 60 |
| POST swipe | 38 | 0 (0.00%) | 2.1 | 23.9 | 23 | 32 | 35 | 35 | 201: 38 |
| **all** | 98 | 0 (0.00%) | 5.0 | 27.2 | 24 | 35 | 174 | 174 | 200: 60, 201: 38 |

Whole run (warm-up included), 25 s: 126 samples, 0 failed; accepted swipes (201): 45; 429 answers: 0; answers with wrong data: 0.
