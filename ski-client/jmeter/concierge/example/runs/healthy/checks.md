# Checks: PASS

| check | result | detail |
|---|---|---|
| JMeter run complete | PASS | exit 0, end of run, 180 questions sent in all |
| every question got its final reply | PASS | 0 of 140 measured questions without one (none) |
| nothing refused by the server's own limits | PASS | no 400 or 429 replies |
| target rate reached | PASS | 180 of 180 planned questions sent; 140 in the measured 70 s (expected about 140 at 2/s, at least 105 with random arrival times) |
| queue empty at the start | PASS | queue depth 0 when the run started |
| every expected job row found | PASS | 140 of 140 (one per measured question the server accepted) |
| jobs finished when their rows were read | PASS | all 140 found jobs done or failed |
