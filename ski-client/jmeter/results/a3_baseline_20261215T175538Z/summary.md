Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 333/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 70017 | 0 (0.00%) | 233.3 | 38.1 | 36 | 65 | 84 | 473 | 200: 70017 |
| POST swipe | 29859 | 0 (0.00%) | 99.5 | 36.6 | 34 | 63 | 80 | 1078 | 201: 29859 |
| **all** | 99876 | 0 (0.00%) | 332.9 | 37.7 | 35 | 64 | 83 | 1078 | 200: 70017, 201: 29859 |

Whole run (warm-up included), 360 s: 119942 samples, 0 failed; accepted swipes (201): 35909; 429 answers: 0; answers with wrong data: 0.
