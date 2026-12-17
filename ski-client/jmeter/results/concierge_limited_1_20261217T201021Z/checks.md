# Checks: PASS

| check | result | detail |
|---|---|---|
| JMeter run complete | PASS | exit 0, end of run, 720 questions sent in all |
| every question got its final reply | PASS | 0 of 595 measured questions without one (none) |
| nothing refused by the server's own limits | PASS | no 400 or 429 replies |
| target rate reached | PASS | 720 of 720 planned questions sent; 595 in the measured 150 s (expected about 600 at 4/s, at least 527 with random arrival times) |
| queue empty at the start | PASS | queue depth 0 when the run started |
| every expected job row found | PASS | 595 of 595 (one per measured question the server accepted) |
| jobs finished when their rows were read | PASS | all 595 found jobs done or failed |
