Step-up test: steady state of each step. Kept up = achieved >= 95% of target, errors <= 1%, p99 <= 1000 ms.

| target/s | achieved/s | errors | p50 | p95 | p99 | p95 GET stats | p95 POST swipe | kept up | checks |
|---|---|---|---|---|---|---|---|---|---|
| 1000 | 999.0 | 0.00% | 31 | 47 | 79 | 48 | 45 | yes | PASS |
| 2000 | 1999.1 | 0.00% | 31 | 45 | 270 | 46 | 43 | yes | PASS |
| 4000 | 3999.8 | 0.00% | 33 | 50 | 128 | 52 | 46 | yes | PASS |
| 6000 | 5999.3 | 0.00% | 35 | 57 | 222 | 61 | 50 | yes | PASS |
| 8000 | 7996.8 | 0.00% | 37 | 71 | 293 | 78 | 59 | yes | PASS |
| 10000 | 10113.5 | 0.00% | 45 | 274 | 424 | 307 | 171 | yes | PASS |

Capacity (highest step that kept up with all checks passed): 10113.5 requests/s
