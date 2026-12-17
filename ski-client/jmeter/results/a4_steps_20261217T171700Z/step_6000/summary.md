Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 6000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 755792 | 0 (0.00%) | 4200.3 | 40.7 | 36 | 69 | 132 | 817 | 200: 755792 |
| POST swipe | 323641 | 0 (0.00%) | 1798.6 | 40.2 | 36 | 68 | 131 | 468 | 201: 323641 |
| **all** | 1079433 | 0 (0.00%) | 5998.9 | 40.6 | 36 | 69 | 132 | 817 | 200: 755792, 201: 323641 |

Whole run (warm-up included), 240 s: 1441520 samples, 0 failed; accepted swipes (201): 432346; 429 answers: 0; answers with wrong data: 0.
