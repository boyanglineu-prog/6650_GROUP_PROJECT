Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 11000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 1381951 | 0 (0.00%) | 7588.6 | 91.6 | 77 | 140 | 451 | 10395 | 200: 1381951 |
| POST swipe | 591797 | 0 (0.00%) | 3268.0 | 87.8 | 76 | 132 | 444 | 10003 | 201: 591797 |
| **all** | 1973748 | 0 (0.00%) | 10838.3 | 90.4 | 77 | 137 | 449 | 10395 | 200: 1381951, 201: 591797 |

Whole run (warm-up included), 242 s: 2639117 samples, 0 failed; accepted swipes (201): 791471; 429 answers: 0; answers with wrong data: 0.
