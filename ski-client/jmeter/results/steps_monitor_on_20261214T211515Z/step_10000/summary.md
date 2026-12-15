Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 10000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 1058054 | 0 (0.00%) | 5882.9 | 69.9 | 40 | 218 | 405 | 1449 | 200: 1058054 |
| POST swipe | 453194 | 0 (0.00%) | 2520.4 | 33.6 | 32 | 49 | 80 | 378 | 201: 453194 |
| **all** | 1511248 | 0 (0.00%) | 8402.7 | 59.0 | 37 | 177 | 372 | 1449 | 200: 1058054, 201: 453194 |

Whole run (warm-up included), 240 s: 1890808 samples, 0 failed; accepted swipes (201): 567026; 429 answers: 0; answers with wrong data: 0.
