# Concierge run: limited_1

Model condition: **rate-limited** (MOCK_LLM_RATE_LIMIT_RATE=0.3). Questions: 595 sent in the measured 150 s (3.97/s, target 4/s), 90 users (WebSocket connections).

## Outcomes

| outcome | questions | share |
|---|---|---|
| answer | 573 | 96.3% |
| answer, degraded | 22 | 3.7% |

## Time from sending a question to its final reply (ms)

| questions | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| all final replies | 595 | 1756.0 | 1247 | 4241 | 5278 | 5647 |
| answers | 595 | 1756.0 | 1247 | 4241 | 5278 | 5647 |
| answers, not degraded | 573 | 1694.1 | 1218 | 3169 | 5266 | 5647 |
| answers, degraded | 22 | 3366.6 | 2746 | 5061 | 5579 | 5579 |
| timeouts | 0 | - | - | - | - | - |

## Queue depth (concierge.jobs, sampled every second)

At the start 0; during the measured window max 11, mean 0.7; highest in the run 11; at the end 0. Questions the server held for an answer: at most 6.

## Job rows (PostgreSQL)

595 of 595 expected job rows found: done 595; 22 degraded. Model calls 573 (retries 267), tokens 72626 in / 16617 out, cost $0.467133: **$0.7851 per 1,000 questions** (all 595 expected jobs found and finished).

Why: degraded: rate_limited 19, degraded: llm_timeout 3.

| server side (ms) | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| queue wait (picked up - created) | 595 | 186.8 | 2 | 1061 | 1732 | 1919 |
| agent work (finished - picked up) | 595 | 1540.1 | 1108 | 4098 | 5125 | 5364 |
