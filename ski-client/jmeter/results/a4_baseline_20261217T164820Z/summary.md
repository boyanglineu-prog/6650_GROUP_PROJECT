Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 333/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 70014 | 0 (0.00%) | 233.3 | 39.1 | 37 | 69 | 87 | 336 | 200: 70014 |
| POST swipe | 29858 | 0 (0.00%) | 99.5 | 38.4 | 36 | 68 | 86 | 281 | 201: 29858 |
| **all** | 99872 | 0 (0.00%) | 332.8 | 38.9 | 36 | 68 | 87 | 336 | 200: 70014, 201: 29858 |

Whole run (warm-up included), 360 s: 119938 samples, 0 failed; accepted swipes (201): 35908; 429 answers: 0; answers with wrong data: 0.
