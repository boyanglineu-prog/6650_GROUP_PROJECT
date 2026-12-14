Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 4000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 503876 | 0 (0.00%) | 2800.1 | 37.7 | 36 | 51 | 80 | 654 | 200: 503876 |
| POST swipe | 215946 | 0 (0.00%) | 1200.1 | 31.9 | 31 | 40 | 51 | 515 | 201: 215946 |
| **all** | 719822 | 0 (0.00%) | 4000.2 | 36.0 | 34 | 49 | 74 | 654 | 200: 503876, 201: 215946 |

Whole run (warm-up included), 240 s: 960853 samples, 0 failed; accepted swipes (201): 288260; 429 answers: 0; answers with wrong data: 0.
