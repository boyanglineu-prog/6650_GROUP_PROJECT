Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 1000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 126014 | 0 (0.00%) | 699.9 | 33.7 | 32 | 50 | 86 | 1071 | 200: 126014 |
| POST swipe | 53853 | 0 (0.00%) | 299.2 | 32.7 | 31 | 49 | 85 | 279 | 201: 53853 |
| **all** | 179867 | 0 (0.00%) | 999.0 | 33.4 | 32 | 50 | 86 | 1071 | 200: 126014, 201: 53853 |

Whole run (warm-up included), 240 s: 240271 samples, 0 failed; accepted swipes (201): 72064; 429 answers: 0; answers with wrong data: 0.
