Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 333/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 70015 | 0 (0.00%) | 233.4 | 39.3 | 37 | 63 | 82 | 274 | 200: 70015 |
| POST swipe | 29863 | 0 (0.00%) | 99.5 | 36.6 | 35 | 61 | 79 | 287 | 201: 29863 |
| **all** | 99878 | 0 (0.00%) | 332.8 | 38.5 | 37 | 62 | 81 | 287 | 200: 70015, 201: 29863 |

Whole run (warm-up included), 360 s: 119945 samples, 0 failed; accepted swipes (201): 35913; 429 answers: 0; answers with wrong data: 0.
