Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 6000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 755744 | 0 (0.00%) | 4198.5 | 39.1 | 35 | 48 | 125 | 1515 | 200: 755744 |
| POST swipe | 323625 | 0 (0.00%) | 1798.8 | 32.4 | 31 | 40 | 50 | 844 | 201: 323625 |
| **all** | 1079369 | 0 (0.00%) | 5996.4 | 37.1 | 34 | 46 | 96 | 1515 | 200: 755744, 201: 323625 |

Whole run (warm-up included), 240 s: 1440561 samples, 0 failed; accepted swipes (201): 432051; 429 answers: 0; answers with wrong data: 0.
