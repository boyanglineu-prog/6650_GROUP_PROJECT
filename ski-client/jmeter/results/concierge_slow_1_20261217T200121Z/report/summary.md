# Run concierge_slow_1_20261217T200121Z

Window: 150 s (--since/--until); 1 worker(s).

## Client (JMeter)

| label | requests | error rate | p50 ms | p95 ms | p99 ms | req/s | codes |
|---|---|---|---|---|---|---|---|
| ask | 595 | 0.34% | 1,431.0 | 7,583.0 | 10,752.0 | 4.0 | 200: 593, 502: 2 |

## Agent

| kind | jobs | done | failed | degraded | p50 ms | p95 ms | p99 ms | queue wait p95 ms | done/s | model calls | retries | cost per 1K |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ask | 595 | 593 | 2 | 365 (61.6%) | 1,405.3 | 7,541.2 | 10,731.5 | 4,127 | 4.0 | 228 | 141 | $0.3124 |

- ask degraded/failed reasons: circuit_open 357, llm_timeout 8, llm_unavailable:llm_timeout 1, llm_unavailable:circuit_open 1

## Queue and breaker

- Queue depth: avg 4.2, p95 19.0, max 34.0
- Breaker time share: closed 60.0%, half_open 10.7%, open 29.3%

## Sample recap (post_recap)

- post_recap: code 200, 1233 ms

```
On day 222 you skied 1,310 vertical feet across 5 runs at resorts 3, 4, 6, 10; your favorite lift is Lift 12 (1 run). Season so far: 1,310 vertical feet and 5 runs over 1 day; your best day was day 222 with 1,310 feet.

This is a mock SkiTrak concierge response. Replace the mock server with a real LLM endpoint for production behavior.
```
