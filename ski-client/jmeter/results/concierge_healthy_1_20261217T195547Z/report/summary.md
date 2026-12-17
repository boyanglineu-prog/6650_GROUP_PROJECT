# Run concierge_healthy_1_20261217T195547Z

Window: 150 s (--since/--until); 1 worker(s).

## Client (JMeter)

| label | requests | error rate | p50 ms | p95 ms | p99 ms | req/s | codes |
|---|---|---|---|---|---|---|---|
| ask | 595 | 0.00% | 1,052.0 | 1,548.0 | 4,397.0 | 4.0 | 200: 595 |

## Agent

| kind | jobs | done | failed | degraded | p50 ms | p95 ms | p99 ms | queue wait p95 ms | done/s | model calls | retries | cost per 1K |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ask | 595 | 595 | 0 | 0 (0.0%) | 1,022.8 | 1,528.8 | 4,369.6 | 146 | 4.0 | 595 | 30 | $0.8153 |


## Queue and breaker

- Queue depth: avg 0.1, p95 0, max 3.0
- Breaker time share: closed 100.0%

## Sample recap (post_recap)

- post_recap: code 200, 894 ms

```
On day 222 you skied 1,594 vertical feet across 7 runs at resorts 3, 5, 6, 10; your favorite lift is Lift 9 (2 runs). Season so far: 1,594 vertical feet and 7 runs over 1 day; your best day was day 222 with 1,594 feet.

This is a mock SkiTrak concierge response. Replace the mock server with a real LLM endpoint for production behavior.
```
