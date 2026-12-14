Steady state: first 30 s dropped as warm-up. Times in ms; throughput in requests/s, target 1000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET leaderboard | 47980 | 0 (0.00%) | 200.0 | 10.0 | 6 | 26 | 97 | 454 | 200: 47980 |
| GET stats | 120224 | 0 (0.00%) | 501.1 | 4.3 | 1 | 19 | 78 | 411 | 200: 120224 |
| POST swipe | 71769 | 0 (0.00%) | 299.1 | 0.4 | 0 | 1 | 3 | 207 | 201: 71769 |
| **all** | 239973 | 0 (0.00%) | 1000.2 | 4.3 | 1 | 10 | 55 | 454 | 200: 168204, 201: 71769 |

Whole run (warm-up included), 270 s: 270119 samples, 0 failed; accepted swipes (201): 80813; 429 answers: 0; answers with wrong data: 0.
