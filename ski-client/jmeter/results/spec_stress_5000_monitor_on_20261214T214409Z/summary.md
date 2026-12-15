Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 5000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 6298087 | 0 (0.00%) | 3500.7 | 39.0 | 36 | 52 | 109 | 2850 | 200: 6298087 |
| POST swipe | 2697930 | 0 (0.00%) | 1499.6 | 32.4 | 31 | 40 | 52 | 1278 | 201: 2697930 |
| **all** | 8996017 | 0 (0.00%) | 5000.3 | 37.0 | 34 | 49 | 91 | 2850 | 200: 6298087, 201: 2697930 |

Whole run (warm-up included), 1859 s: 9300000 samples, 0 failed; accepted swipes (201): 2789101; 429 answers: 0; answers with wrong data: 0.
