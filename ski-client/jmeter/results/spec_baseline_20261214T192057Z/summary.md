Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 333/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 70012 | 0 (0.00%) | 233.3 | 40.1 | 37 | 64 | 82 | 1055 | 200: 70012 |
| POST swipe | 29859 | 0 (0.00%) | 99.5 | 37.5 | 34 | 62 | 81 | 855 | 201: 29859 |
| **all** | 99871 | 0 (0.00%) | 332.8 | 39.3 | 36 | 63 | 82 | 1055 | 200: 70012, 201: 29859 |

Whole run (warm-up included), 360 s: 119938 samples, 0 failed; accepted swipes (201): 35909; 429 answers: 0; answers with wrong data: 0.
