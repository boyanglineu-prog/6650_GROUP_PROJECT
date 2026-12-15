Steady state: first 30 s dropped as warm-up. Times in ms; throughput in requests/s, target 1000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET leaderboard | 47982 | 0 (0.00%) | 200.0 | 13.2 | 6 | 48 | 148 | 579 | 200: 47982 |
| GET stats | 120218 | 0 (0.00%) | 501.1 | 6.6 | 1 | 37 | 106 | 529 | 200: 120218 |
| POST swipe | 71771 | 0 (0.00%) | 299.2 | 0.4 | 0 | 1 | 3 | 50 | 201: 71771 |
| **all** | 239971 | 0 (0.00%) | 1000.3 | 6.1 | 1 | 31 | 89 | 579 | 200: 168200, 201: 71771 |

Whole run (warm-up included), 270 s: 270158 samples, 0 failed; accepted swipes (201): 80829; 429 answers: 0; answers with wrong data: 0.
