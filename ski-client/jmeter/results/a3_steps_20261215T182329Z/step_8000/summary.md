Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 8000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 1007302 | 0 (0.00%) | 5598.5 | 49.0 | 38 | 78 | 351 | 2070 | 200: 1007302 |
| POST swipe | 431530 | 0 (0.00%) | 2398.5 | 39.9 | 34 | 59 | 210 | 1420 | 201: 431530 |
| **all** | 1438832 | 0 (0.00%) | 7996.8 | 46.3 | 37 | 71 | 293 | 2070 | 200: 1007302, 201: 431530 |

Whole run (warm-up included), 240 s: 1922402 samples, 0 failed; accepted swipes (201): 576449; 429 answers: 0; answers with wrong data: 0.
