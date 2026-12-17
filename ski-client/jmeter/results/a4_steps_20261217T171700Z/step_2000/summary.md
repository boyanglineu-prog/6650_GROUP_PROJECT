Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 2000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 251969 | 0 (0.00%) | 1399.5 | 37.2 | 34 | 59 | 122 | 1075 | 200: 251969 |
| POST swipe | 107944 | 1 (0.00%) | 599.6 | 36.3 | 33 | 59 | 124 | 1084 | 201: 107943, 502: 1 |
| **all** | 359913 | 1 (0.00%) | 1999.0 | 36.9 | 33 | 59 | 123 | 1084 | 200: 251969, 201: 107943, 502: 1 |

Whole run (warm-up included), 240 s: 480528 samples, 1 failed; accepted swipes (201): 144023; 429 answers: 0; answers with wrong data: 0.
Most common other failures: Test failed: code expected to equal /

****** received  : [[[502]]]

****** comparison: [[[201]]]

/
