Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 333/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 70007 | 0 (0.00%) | 233.3 | 37.3 | 35 | 60 | 80 | 235 | 200: 70007 |
| POST swipe | 29863 | 0 (0.00%) | 99.5 | 36.3 | 34 | 60 | 80 | 206 | 201: 29863 |
| **all** | 99870 | 0 (0.00%) | 332.8 | 37.0 | 35 | 60 | 80 | 235 | 200: 70007, 201: 29863 |

Whole run (warm-up included), 360 s: 119956 samples, 0 failed; accepted swipes (201): 35916; 429 answers: 0; answers with wrong data: 0.
