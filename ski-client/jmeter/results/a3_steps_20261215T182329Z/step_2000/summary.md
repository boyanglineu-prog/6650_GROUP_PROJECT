Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 2000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 251998 | 2 (0.00%) | 1399.6 | 41.5 | 32 | 46 | 320 | 2823 | 200: 251996, 503: 2 |
| POST swipe | 107955 | 0 (0.00%) | 599.6 | 35.3 | 30 | 43 | 160 | 1139 | 201: 107955 |
| **all** | 359953 | 2 (0.00%) | 1999.1 | 39.6 | 31 | 45 | 270 | 2823 | 200: 251996, 201: 107955, 503: 2 |

Whole run (warm-up included), 240 s: 480586 samples, 2 failed; accepted swipes (201): 144038; 429 answers: 0; answers with wrong data: 0.
Most common other failures: HTTP 503 for skier 43711; HTTP 503 for skier 37696
