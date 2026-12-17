Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 12000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 1354403 | 0 (0.00%) | 7514.1 | 133.0 | 107 | 413 | 545 | 5281 | 200: 1354403 |
| POST swipe | 580116 | 0 (0.00%) | 3220.7 | 128.6 | 106 | 389 | 507 | 5207 | 201: 580116 |
| **all** | 1934519 | 0 (0.00%) | 10732.5 | 131.7 | 107 | 409 | 532 | 5281 | 200: 1354403, 201: 580116 |

Whole run (warm-up included), 240 s: 2660137 samples, 0 failed; accepted swipes (201): 797661; 429 answers: 0; answers with wrong data: 0.
