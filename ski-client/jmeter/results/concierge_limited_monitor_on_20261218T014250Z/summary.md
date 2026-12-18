# Concierge run: limited_monitor_on

Model condition: **rate-limited** (MOCK_LLM_RATE_LIMIT_RATE=0.3). Questions: 595 sent in the measured 150 s (3.97/s, target 4/s), 90 users (WebSocket connections).

## Outcomes

| outcome | questions | share |
|---|---|---|
| answer | 573 | 96.3% |
| answer, degraded | 22 | 3.7% |

## Time from sending a question to its final reply (ms)

| questions | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| all final replies | 595 | 1742.7 | 1283 | 4072 | 5213 | 7509 |
| answers | 595 | 1742.7 | 1283 | 4072 | 5213 | 7509 |
| answers, not degraded | 573 | 1720.5 | 1234 | 4072 | 5213 | 7509 |
| answers, degraded | 22 | 2320.2 | 2062 | 3016 | 4499 | 4499 |
| timeouts | 0 | - | - | - | - | - |

## Queue depth (concierge.jobs, sampled every second)

At the start 0; during the measured window max 7, mean 0.5; highest in the run 7; at the end 0. Questions the server held for an answer: at most 6.

## Job rows (PostgreSQL)

595 of 595 expected job rows found: done 595; 22 degraded. Model calls 573 (retries 275), tokens 72628 in / 16617 out, cost $0.467139: **$0.7851 per 1,000 questions** (all 595 expected jobs found and finished).

Why: degraded: rate_limited 22.

| server side (ms) | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| queue wait (picked up - created) | 595 | 150.3 | 2 | 814 | 1214 | 1640 |
| agent work (finished - picked up) | 595 | 1555.9 | 1109 | 4013 | 5175 | 7481 |
