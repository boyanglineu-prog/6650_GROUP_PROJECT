# Concierge run: slow_monitor_on

Model condition: **slow** (MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000). Questions: 595 sent in the measured 150 s (3.97/s, target 4/s), 90 users (WebSocket connections).

## Outcomes

| outcome | questions | share |
|---|---|---|
| answer, degraded | 432 | 72.6% |
| answer | 163 | 27.4% |

## Time from sending a question to its final reply (ms)

| questions | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| all final replies | 595 | 1305.7 | 73 | 5438 | 9411 | 10158 |
| answers | 595 | 1305.7 | 73 | 5438 | 9411 | 10158 |
| answers, not degraded | 163 | 2346.0 | 1565 | 5236 | 9074 | 9411 |
| answers, degraded | 432 | 913.2 | 50 | 5496 | 9521 | 10158 |
| timeouts | 0 | - | - | - | - | - |

## Queue depth (concierge.jobs, sampled every second)

At the start 0; during the measured window max 14, mean 1.5; highest in the run 19; at the end 0. Questions the server held for an answer: at most 8.

## Job rows (PostgreSQL)

595 of 595 expected job rows found: done 595; 432 degraded. Model calls 163 (retries 103), tokens 20665 in / 4727 out, cost $0.1329: **$0.2234 per 1,000 questions** (all 595 expected jobs found and finished).

Why: degraded: circuit_open 427, degraded: llm_timeout 5.

| server side (ms) | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| queue wait (picked up - created) | 595 | 400.0 | 2 | 2161 | 3555 | 3823 |
| agent work (finished - picked up) | 595 | 872.5 | 15 | 4330 | 7761 | 9792 |
