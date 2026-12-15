Step-up test: steady state of each step. Kept up = achieved >= 95% of target, errors <= 1%, p99 <= 1000 ms.

| target/s | achieved/s | errors | p50 | p95 | p99 | p95 GET stats | p95 POST swipe | kept up | checks |
|---|---|---|---|---|---|---|---|---|---|
| 4000 | 4000.6 | 0.00% | 33 | 44 | 78 | 45 | 40 | yes | PASS |
| 6000 | 5996.4 | 0.00% | 34 | 46 | 96 | 48 | 40 | yes | PASS |
| 8000 | 8016.2 | 0.00% | 36 | 163 | 363 | 198 | 48 | yes | PASS |
| 10000 | 8402.7 | 0.00% | 37 | 177 | 372 | 218 | 49 | NO | PASS |

Capacity (highest step that kept up with all checks passed): 8016.2 requests/s
