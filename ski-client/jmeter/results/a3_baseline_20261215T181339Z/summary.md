Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 333/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 70015 | 0 (0.00%) | 233.4 | 39.5 | 36 | 66 | 94 | 906 | 200: 70015 |
| POST swipe | 29858 | 0 (0.00%) | 99.5 | 38.1 | 35 | 65 | 88 | 812 | 201: 29858 |
| **all** | 99873 | 0 (0.00%) | 332.9 | 39.1 | 35 | 66 | 92 | 906 | 200: 70015, 201: 29858 |

Whole run (warm-up included), 360 s: 119940 samples, 0 failed; accepted swipes (201): 35908; 429 answers: 0; answers with wrong data: 0.
