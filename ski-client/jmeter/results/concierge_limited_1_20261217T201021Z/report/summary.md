# Run concierge_limited_1_20261217T201021Z

Window: 150 s (--since/--until); 1 worker(s).

## Client (JMeter)

| label | requests | error rate | p50 ms | p95 ms | p99 ms | req/s | codes |
|---|---|---|---|---|---|---|---|
| ask | 595 | 0.00% | 1,247.0 | 4,241.0 | 5,278.0 | 4.0 | 200: 595 |

## Agent

| kind | jobs | done | failed | degraded | p50 ms | p95 ms | p99 ms | queue wait p95 ms | done/s | model calls | retries | cost per 1K |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ask | 595 | 595 | 0 | 22 (3.7%) | 1,216.5 | 4,155.9 | 5,250.5 | 1,061 | 4.0 | 573 | 267 | $0.7851 |

- ask degraded/failed reasons: rate_limited 19, llm_timeout 3

## Queue and breaker

- Queue depth: avg 0.7, p95 6.0, max 11.0
- Breaker time share: closed 100.0%

## Sample recap (post_recap)

- post_recap: code 200, 969 ms

```
On day 222 you skied 937 vertical feet across 6 runs at resorts 1, 4, 9, 10; your favorite lift is Lift 34 (2 runs). Season so far: 937 vertical feet and 6 runs over 1 day; your best day was day 222 with 937 feet.

This is a mock SkiTrak concierge response. Replace the mock server with a real LLM endpoint for production behavior.
```
