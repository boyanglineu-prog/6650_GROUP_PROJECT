Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 8000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 1024226 | 0 (0.00%) | 5692.1 | 56.0 | 39 | 147 | 330 | 1504 | 200: 1024226 |
| POST swipe | 438753 | 0 (0.00%) | 2439.8 | 33.2 | 32 | 43 | 68 | 282 | 201: 438753 |
| **all** | 1462979 | 0 (0.00%) | 8130.4 | 49.1 | 36 | 125 | 281 | 1504 | 200: 1024226, 201: 438753 |

Whole run (warm-up included), 240 s: 1916052 samples, 0 failed; accepted swipes (201): 574562; 429 answers: 0; answers with wrong data: 0.
