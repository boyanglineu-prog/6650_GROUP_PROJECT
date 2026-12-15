Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 4000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 503979 | 0 (0.00%) | 2800.1 | 39.8 | 34 | 52 | 171 | 1748 | 200: 503979 |
| POST swipe | 215976 | 0 (0.00%) | 1199.9 | 33.3 | 32 | 46 | 78 | 352 | 201: 215976 |
| **all** | 719955 | 0 (0.00%) | 3999.8 | 37.9 | 33 | 50 | 128 | 1748 | 200: 503979, 201: 215976 |

Whole run (warm-up included), 240 s: 960930 samples, 0 failed; accepted swipes (201): 288279; 429 answers: 0; answers with wrong data: 0.
