Step-up test: steady state of each step. Kept up = achieved >= 95% of target, errors <= 1%, p99 <= 1000 ms.

| target/s | achieved/s | errors | p50 | p95 | p99 | p95 GET stats | p95 POST swipe | kept up | checks |
|---|---|---|---|---|---|---|---|---|---|
| 10000 | 9979.6 | 0.00% | 47 | 132 | 276 | 133 | 131 | yes | PASS |
| 12000 | 10732.5 | 0.00% | 107 | 409 | 532 | 413 | 389 | NO | PASS |

Capacity (highest step that kept up with all checks passed): 9979.6 requests/s
