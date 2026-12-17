Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 8000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 1007288 | 0 (0.00%) | 5597.0 | 47.0 | 39 | 94 | 152 | 1092 | 200: 1007288 |
| POST swipe | 431513 | 0 (0.00%) | 2397.7 | 46.1 | 39 | 92 | 149 | 1098 | 201: 431513 |
| **all** | 1438801 | 0 (0.00%) | 7994.7 | 46.7 | 39 | 94 | 151 | 1098 | 200: 1007288, 201: 431513 |

Whole run (warm-up included), 240 s: 1921969 samples, 0 failed; accepted swipes (201): 576314; 429 answers: 0; answers with wrong data: 0.
