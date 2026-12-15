Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 6000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 755830 | 0 (0.00%) | 4200.8 | 39.9 | 36 | 51 | 142 | 1200 | 200: 755830 |
| POST swipe | 323686 | 0 (0.00%) | 1799.0 | 33.2 | 32 | 41 | 54 | 870 | 201: 323686 |
| **all** | 1079516 | 0 (0.00%) | 5999.8 | 37.9 | 35 | 48 | 108 | 1200 | 200: 755830, 201: 323686 |

Whole run (warm-up included), 240 s: 1441133 samples, 0 failed; accepted swipes (201): 432231; 429 answers: 0; answers with wrong data: 0.
