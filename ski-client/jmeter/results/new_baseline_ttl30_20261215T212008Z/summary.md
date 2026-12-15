Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 333/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 70010 | 0 (0.00%) | 233.3 | 35.7 | 34 | 57 | 76 | 154 | 200: 70010 |
| POST swipe | 29861 | 0 (0.00%) | 99.5 | 34.8 | 33 | 54 | 75 | 150 | 201: 29861 |
| **all** | 99871 | 0 (0.00%) | 332.8 | 35.4 | 34 | 56 | 76 | 154 | 200: 70010, 201: 29861 |

Whole run (warm-up included), 360 s: 119944 samples, 0 failed; accepted swipes (201): 35912; 429 answers: 0; answers with wrong data: 0.
