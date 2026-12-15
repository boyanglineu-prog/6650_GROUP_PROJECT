# Checks: PASS

| check | result | detail |
|---|---|---|
| JMeter run complete | PASS | exit 0, end of run, 80 questions sent in all |
| every question got its final reply | PASS | 0 of 54 measured questions without one (none) |
| nothing refused by the server's own limits | PASS | no 400 or 429 replies |
| target rate reached | PASS | 80 of 80 planned questions sent; 54 in the measured 30 s (expected about 60 at 2/s, at least 37 with random arrival times) |
| queue empty at the start | PASS | queue depth 0 when the run started |
| every expected job row found | PASS | 54 of 54 (one per measured question the server accepted) |
| jobs finished when their rows were read | WARN | 54 of 54 found jobs not finished when the rows were read (queued 54, running 0): the cost is provisional |
