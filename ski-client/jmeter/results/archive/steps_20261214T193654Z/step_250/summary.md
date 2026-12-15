Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 250/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 31424 | 0 (0.00%) | 174.6 | 34.5 | 34 | 49 | 78 | 187 | 200: 31424 |
| POST swipe | 13583 | 0 (0.00%) | 75.5 | 32.3 | 31 | 46 | 75 | 118 | 201: 13583 |
| **all** | 45007 | 0 (0.00%) | 250.0 | 33.8 | 33 | 48 | 77 | 187 | 200: 31424, 201: 13583 |

Whole run (warm-up included), 240 s: 60056 samples, 0 failed; accepted swipes (201): 18115; 429 answers: 0; answers with wrong data: 0.
