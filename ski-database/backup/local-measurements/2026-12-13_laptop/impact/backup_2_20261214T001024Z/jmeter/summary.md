Steady state: first 30 s dropped as warm-up. Times in ms; throughput in requests/s, target 1000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET leaderboard | 47981 | 0 (0.00%) | 200.0 | 6.3 | 5 | 7 | 37 | 221 | 200: 47981 |
| GET stats | 120223 | 0 (0.00%) | 501.1 | 2.1 | 1 | 3 | 27 | 215 | 200: 120223 |
| POST swipe | 71769 | 0 (0.00%) | 299.2 | 0.3 | 0 | 1 | 2 | 50 | 201: 71769 |
| **all** | 239973 | 0 (0.00%) | 1000.3 | 2.4 | 1 | 6 | 21 | 221 | 200: 168204, 201: 71769 |

Whole run (warm-up included), 270 s: 270133 samples, 0 failed; accepted swipes (201): 80819; 429 answers: 0; answers with wrong data: 0.
