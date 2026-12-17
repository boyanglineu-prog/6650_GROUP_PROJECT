Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 333/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 70012 | 0 (0.00%) | 233.3 | 38.2 | 36 | 64 | 82 | 257 | 200: 70012 |
| POST swipe | 29861 | 0 (0.00%) | 99.5 | 37.3 | 35 | 65 | 82 | 203 | 201: 29861 |
| **all** | 99873 | 0 (0.00%) | 332.8 | 37.9 | 36 | 65 | 82 | 257 | 200: 70012, 201: 29861 |

Whole run (warm-up included), 360 s: 119944 samples, 0 failed; accepted swipes (201): 35912; 429 answers: 0; answers with wrong data: 0.
