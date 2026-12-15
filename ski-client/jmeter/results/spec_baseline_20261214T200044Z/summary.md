Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 333/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 70014 | 0 (0.00%) | 233.4 | 39.3 | 38 | 61 | 81 | 177 | 200: 70014 |
| POST swipe | 29858 | 0 (0.00%) | 99.5 | 36.4 | 35 | 60 | 79 | 185 | 201: 29858 |
| **all** | 99872 | 0 (0.00%) | 332.9 | 38.4 | 37 | 61 | 81 | 185 | 200: 70014, 201: 29858 |

Whole run (warm-up included), 360 s: 119939 samples, 0 failed; accepted swipes (201): 35908; 429 answers: 0; answers with wrong data: 0.
