Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 333/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 70016 | 0 (0.00%) | 233.4 | 38.8 | 37 | 61 | 81 | 288 | 200: 70016 |
| POST swipe | 29858 | 0 (0.00%) | 99.5 | 36.0 | 34 | 57 | 78 | 257 | 201: 29858 |
| **all** | 99874 | 0 (0.00%) | 332.8 | 37.9 | 36 | 60 | 80 | 288 | 200: 70016, 201: 29858 |

Whole run (warm-up included), 360 s: 119941 samples, 0 failed; accepted swipes (201): 35908; 429 answers: 0; answers with wrong data: 0.
