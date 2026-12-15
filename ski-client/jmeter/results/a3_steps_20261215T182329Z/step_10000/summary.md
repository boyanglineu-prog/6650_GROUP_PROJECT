Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 10000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 1274090 | 1 (0.00%) | 7080.4 | 90.5 | 49 | 307 | 457 | 20008 | 200: 1274089, Non HTTP response code: java.net.SocketTimeoutException: 1 |
| POST swipe | 545784 | 0 (0.00%) | 3033.4 | 56.1 | 37 | 171 | 216 | 1197 | 201: 545784 |
| **all** | 1819874 | 1 (0.00%) | 10113.5 | 80.2 | 45 | 274 | 424 | 20008 | 200: 1274089, 201: 545784, Non HTTP response code: java.net.SocketTimeoutException: 1 |

Whole run (warm-up included), 240 s: 2401846 samples, 1 failed; accepted swipes (201): 720325; 429 answers: 0; answers with wrong data: 0.
Most common other failures: HTTP Non HTTP response code: java.net.SocketTimeoutException for skier 49430
