Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 333/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 70010 | 0 (0.00%) | 233.3 | 41.1 | 38 | 66 | 85 | 989 | 200: 70010 |
| POST swipe | 29859 | 0 (0.00%) | 99.5 | 38.8 | 35 | 64 | 82 | 903 | 201: 29859 |
| **all** | 99869 | 0 (0.00%) | 332.8 | 40.4 | 37 | 65 | 84 | 989 | 200: 70010, 201: 29859 |

Whole run (warm-up included), 360 s: 119948 samples, 0 failed; accepted swipes (201): 35911; 429 answers: 0; answers with wrong data: 0.
