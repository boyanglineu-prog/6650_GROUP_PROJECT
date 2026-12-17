Steady state: first 60 s dropped as warm-up. Times in ms; throughput in requests/s, target 10000/s.

| label | samples | errors | req/s | mean | p50 | p95 | p99 | max | codes |
|---|---|---|---|---|---|---|---|---|---|
| GET stats | 1143403 | 51 (0.00%) | 6353.6 | 72.3 | 48 | 135 | 387 | 20008 | 200: 1143352, Non HTTP response code: java.net.SocketTimeoutException: 51 |
| POST swipe | 489695 | 15 (0.00%) | 2721.1 | 69.6 | 46 | 129 | 386 | 20007 | 201: 489680, Non HTTP response code: java.net.SocketTimeoutException: 15 |
| **all** | 1633098 | 66 (0.00%) | 9074.7 | 71.5 | 47 | 133 | 387 | 20008 | 200: 1143352, 201: 489680, Non HTTP response code: java.net.SocketTimeoutException: 66 |

Whole run (warm-up included), 240 s: 2237332 samples, 66 failed; accepted swipes (201): 670902; 429 answers: 0; answers with wrong data: 0.
Most common other failures: Test failed: code expected to equal /

****** received  : [[[Non HTTP response code: java.net.SocketTimeoutException]]]

****** comparison: [[[201                                                    ]]]

/; HTTP Non HTTP response code: java.net.SocketTimeoutException for skier 27235; HTTP Non HTTP response code: java.net.SocketTimeoutException for skier 6133; HTTP Non HTTP response code: java.net.SocketTimeoutException for skier 48651; HTTP Non HTTP response code: java.net.SocketTimeoutException for skier 27983
