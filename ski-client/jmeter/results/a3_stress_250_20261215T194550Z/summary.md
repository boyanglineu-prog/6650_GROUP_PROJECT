Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 250/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 315187 | 0 (0.00%) | 175.1 | 33.8 | 33 | 48 | 77 | 376 | 200: 315187 |
| POST swipe | 134826 | 0 (0.00%) | 74.9 | 32.8 | 32 | 46 | 75 | 346 | 201: 134826 |
| **all** | 450013 | 0 (0.00%) | 250.0 | 33.5 | 32 | 48 | 77 | 376 | 200: 315187, 201: 134826 |

Whole run (warm-up included), 1860 s: 465049 samples, 0 failed; accepted swipes (201): 139354; 429 answers: 0; answers with wrong data: 0.
