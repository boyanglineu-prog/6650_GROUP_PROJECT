Step-up test: steady state of each step. Kept up = achieved >= 95% of target, errors <= 1%, p99 <= 1000 ms.

| target/s | achieved/s | errors | p50 | p95 | p99 | p95 GET stats | p95 POST swipe | kept up | checks |
|---|---|---|---|---|---|---|---|---|---|
| 250 | 250.0 | 0.00% | 33 | 48 | 77 | 49 | 46 | yes | PASS |
| 500 | 498.8 | 0.00% | 30 | 45 | 75 | 45 | 42 | yes | PASS |
| 1000 | 999.0 | 0.00% | 30 | 41 | 72 | 41 | 39 | yes | PASS |
| 2000 | 1999.3 | 0.00% | 32 | 41 | 52 | 42 | 38 | yes | PASS |
| 4000 | 4000.2 | 0.00% | 34 | 49 | 74 | 51 | 40 | yes | PASS |

Capacity (highest step that kept up with all checks passed): 4000.2 requests/s
