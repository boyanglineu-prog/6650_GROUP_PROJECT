Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 4000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 503929 | 0 (0.00%) | 2800.5 | 37.7 | 34 | 45 | 84 | 2342 | 200: 503929 |
| POST swipe | 215959 | 0 (0.00%) | 1200.2 | 33.1 | 31 | 40 | 54 | 1787 | 201: 215959 |
| **all** | 719888 | 0 (0.00%) | 4000.6 | 36.3 | 33 | 44 | 78 | 2342 | 200: 503929, 201: 215959 |

Whole run (warm-up included), 240 s: 960781 samples, 0 failed; accepted swipes (201): 288234; 429 answers: 0; answers with wrong data: 0.
