Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 1000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 125992 | 0 (0.00%) | 699.9 | 32.1 | 31 | 41 | 72 | 393 | 200: 125992 |
| POST swipe | 53845 | 0 (0.00%) | 299.2 | 29.6 | 28 | 39 | 71 | 445 | 201: 53845 |
| **all** | 179837 | 0 (0.00%) | 999.0 | 31.4 | 30 | 41 | 72 | 445 | 200: 125992, 201: 53845 |

Whole run (warm-up included), 240 s: 240216 samples, 0 failed; accepted swipes (201): 72047; 429 answers: 0; answers with wrong data: 0.
