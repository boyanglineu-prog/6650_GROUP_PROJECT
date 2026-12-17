Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 250/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 315187 | 0 (0.00%) | 175.1 | 33.5 | 32 | 50 | 77 | 1072 | 200: 315187 |
| POST swipe | 134825 | 0 (0.00%) | 74.9 | 32.6 | 31 | 47 | 76 | 315 | 201: 134825 |
| **all** | 450012 | 0 (0.00%) | 250.0 | 33.2 | 32 | 49 | 77 | 1072 | 200: 315187, 201: 134825 |

Whole run (warm-up included), 1860 s: 465049 samples, 0 failed; accepted swipes (201): 139353; 429 answers: 0; answers with wrong data: 0.
