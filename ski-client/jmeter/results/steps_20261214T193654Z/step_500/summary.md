Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 500/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 62968 | 0 (0.00%) | 349.8 | 31.6 | 30 | 45 | 76 | 142 | 200: 62968 |
| POST swipe | 26826 | 0 (0.00%) | 149.0 | 29.2 | 28 | 42 | 73 | 267 | 201: 26826 |
| **all** | 89794 | 0 (0.00%) | 498.8 | 30.9 | 30 | 45 | 75 | 267 | 200: 62968, 201: 26826 |

Whole run (warm-up included), 240 s: 120090 samples, 0 failed; accepted swipes (201): 35953; 429 answers: 0; answers with wrong data: 0.
