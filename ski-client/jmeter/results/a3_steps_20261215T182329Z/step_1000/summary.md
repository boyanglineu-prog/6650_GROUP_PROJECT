Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 1000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 126004 | 0 (0.00%) | 699.9 | 32.9 | 31 | 48 | 80 | 386 | 200: 126004 |
| POST swipe | 53850 | 0 (0.00%) | 299.1 | 31.2 | 30 | 45 | 78 | 313 | 201: 53850 |
| **all** | 179854 | 0 (0.00%) | 999.0 | 32.4 | 31 | 47 | 79 | 386 | 200: 126004, 201: 53850 |

Whole run (warm-up included), 240 s: 240220 samples, 0 failed; accepted swipes (201): 72049; 429 answers: 0; answers with wrong data: 0.
