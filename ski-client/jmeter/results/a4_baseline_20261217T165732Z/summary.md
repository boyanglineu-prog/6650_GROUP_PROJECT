Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 333/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 70016 | 0 (0.00%) | 233.3 | 39.4 | 36 | 68 | 90 | 1064 | 200: 70016 |
| POST swipe | 29861 | 0 (0.00%) | 99.5 | 38.5 | 36 | 68 | 89 | 350 | 201: 29861 |
| **all** | 99877 | 0 (0.00%) | 332.8 | 39.1 | 36 | 68 | 90 | 1064 | 200: 70016, 201: 29861 |

Whole run (warm-up included), 360 s: 119947 samples, 0 failed; accepted swipes (201): 35912; 429 answers: 0; answers with wrong data: 0.
