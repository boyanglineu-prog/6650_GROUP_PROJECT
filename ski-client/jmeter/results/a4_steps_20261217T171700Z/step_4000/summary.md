Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 4000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 504003 | 0 (0.00%) | 2800.0 | 43.2 | 36 | 78 | 176 | 1093 | 200: 504003 |
| POST swipe | 215992 | 0 (0.00%) | 1199.9 | 42.3 | 35 | 78 | 171 | 879 | 201: 215992 |
| **all** | 719995 | 0 (0.00%) | 3999.9 | 42.9 | 35 | 78 | 174 | 1093 | 200: 504003, 201: 215992 |

Whole run (warm-up included), 240 s: 960959 samples, 0 failed; accepted swipes (201): 288290; 429 answers: 0; answers with wrong data: 0.
