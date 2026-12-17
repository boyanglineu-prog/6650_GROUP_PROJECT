Steady state: first 5 s dropped as warm-up. Times in ms; throughput in requests/s, target 5/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 60 | 0 (0.00%) | 3.1 | 26.4 | 25 | 34 | 55 | 55 | 200: 60 |
| POST swipe | 38 | 0 (0.00%) | 2.1 | 23.0 | 22 | 39 | 39 | 39 | 201: 38 |
| **all** | 98 | 0 (0.00%) | 5.0 | 25.1 | 24 | 35 | 55 | 55 | 200: 60, 201: 38 |

Whole run (warm-up included), 25 s: 126 samples, 0 failed; accepted swipes (201): 45; 429 answers: 0; answers with wrong data: 0.
