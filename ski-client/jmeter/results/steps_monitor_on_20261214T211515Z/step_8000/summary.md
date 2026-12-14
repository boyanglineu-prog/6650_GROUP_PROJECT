Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 8000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 1009985 | 0 (0.00%) | 5612.2 | 62.1 | 38 | 198 | 394 | 1339 | 200: 1009985 |
| POST swipe | 432642 | 0 (0.00%) | 2405.8 | 33.3 | 32 | 48 | 74 | 178 | 201: 432642 |
| **all** | 1442627 | 0 (0.00%) | 8016.2 | 53.5 | 36 | 163 | 363 | 1339 | 200: 1009985, 201: 432642 |

Whole run (warm-up included), 240 s: 1896718 samples, 0 failed; accepted swipes (201): 568747; 429 answers: 0; answers with wrong data: 0.
