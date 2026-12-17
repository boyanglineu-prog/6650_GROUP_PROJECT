Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 10000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 1258990 | 0 (0.00%) | 6986.7 | 63.8 | 47 | 133 | 283 | 2389 | 200: 1258990 |
| POST swipe | 539327 | 0 (0.00%) | 2993.0 | 62.9 | 46 | 131 | 260 | 3309 | 201: 539327 |
| **all** | 1798317 | 0 (0.00%) | 9979.6 | 63.5 | 47 | 132 | 276 | 3309 | 200: 1258990, 201: 539327 |

Whole run (warm-up included), 240 s: 2402646 samples, 0 failed; accepted swipes (201): 720581; 429 answers: 0; answers with wrong data: 0.
