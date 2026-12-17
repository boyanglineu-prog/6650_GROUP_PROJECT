Step-up test: steady state of each step. Kept up = achieved >= 95% of target, errors <= 1%, p99 <= 1000 ms.

| target/s | achieved/s | errors | p50 | p95 | p99 | p95 GET stats | p95 POST swipe | kept up | checks |
|---|---|---|---|---|---|---|---|---|---|
| 1000 | 999.0 | 0.00% | 32 | 50 | 86 | 50 | 49 | yes | PASS |
| 2000 | 1999.0 | 0.00% | 33 | 59 | 123 | 59 | 59 | yes | PASS |
| 4000 | 3999.9 | 0.00% | 35 | 78 | 174 | 78 | 78 | yes | PASS |
| 6000 | 5998.9 | 0.00% | 36 | 69 | 132 | 69 | 68 | yes | PASS |
| 8000 | 7994.7 | 0.00% | 39 | 94 | 151 | 94 | 92 | yes | PASS |
| 10000 | 9074.7 | 0.00% | 47 | 133 | 387 | 135 | 129 | NO | FAIL |

Capacity (highest step that kept up with all checks passed): 7994.7 requests/s
