Steady state: first 30 s dropped as warm-up. Times in ms; throughput in requests/s, target 1000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET leaderboard | 47978 | 0 (0.00%) | 200.0 | 5.7 | 5 | 7 | 43 | 206 | 200: 47978 |
| GET stats | 120215 | 0 (0.00%) | 501.1 | 2.3 | 1 | 3 | 34 | 177 | 200: 120215 |
| POST swipe | 71769 | 0 (0.00%) | 299.1 | 0.4 | 0 | 1 | 2 | 74 | 201: 71769 |
| **all** | 239962 | 0 (0.00%) | 1000.2 | 2.4 | 1 | 6 | 25 | 206 | 200: 168193, 201: 71769 |

Whole run (warm-up included), 270 s: 270109 samples, 0 failed; accepted swipes (201): 80812; 429 answers: 0; answers with wrong data: 0.
