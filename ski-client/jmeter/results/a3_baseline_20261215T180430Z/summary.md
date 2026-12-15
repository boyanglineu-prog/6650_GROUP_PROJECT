Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 333/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 70015 | 0 (0.00%) | 233.4 | 38.4 | 36 | 65 | 84 | 635 | 200: 70015 |
| POST swipe | 29860 | 0 (0.00%) | 99.5 | 36.7 | 34 | 63 | 81 | 521 | 201: 29860 |
| **all** | 99875 | 0 (0.00%) | 332.9 | 37.9 | 35 | 64 | 83 | 635 | 200: 70015, 201: 29860 |

Whole run (warm-up included), 360 s: 119942 samples, 0 failed; accepted swipes (201): 35910; 429 answers: 0; answers with wrong data: 0.
