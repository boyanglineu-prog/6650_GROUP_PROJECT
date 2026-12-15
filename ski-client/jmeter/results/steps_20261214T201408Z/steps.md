Step-up test: steady state of each step. Kept up = achieved >= 95% of target, errors <= 1%, p99 <= 1000 ms.

| target/s | achieved/s | errors | p50 | p95 | p99 | p95 GET stats | p95 POST swipe | kept up | checks |
|---|---|---|---|---|---|---|---|---|---|
| 6000 | 5999.8 | 0.00% | 35 | 48 | 108 | 51 | 41 | yes | PASS |
| 8000 | 8130.4 | 0.00% | 36 | 125 | 281 | 147 | 43 | yes | PASS |
| 10000 | 8712.0 | 0.00% | 41 | 134 | 240 | 149 | 47 | NO | PASS |

Capacity (highest step that kept up with all checks passed): 8130.4 requests/s
