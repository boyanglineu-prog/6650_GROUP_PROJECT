Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 10000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 1096793 | 0 (0.00%) | 6098.7 | 65.8 | 48 | 149 | 278 | 1271 | 200: 1096793 |
| POST swipe | 469967 | 0 (0.00%) | 2613.7 | 35.0 | 33 | 47 | 66 | 842 | 201: 469967 |
| **all** | 1566760 | 0 (0.00%) | 8712.0 | 56.5 | 41 | 134 | 240 | 1271 | 200: 1096793, 201: 469967 |

Whole run (warm-up included), 240 s: 2021028 samples, 0 failed; accepted swipes (201): 606121; 429 answers: 0; answers with wrong data: 0.
