# Concierge run: slow_1

Model condition: **slow** (MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000). Questions: 595 sent in the measured 150 s (3.97/s, target 4/s), 90 users (WebSocket connections).

## Outcomes

| outcome | questions | share |
|---|---|---|
| answer, degraded | 365 | 61.3% |
| answer | 228 | 38.3% |
| failed | 2 | 0.3% |

## Time from sending a question to its final reply (ms)

| questions | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| all final replies | 595 | 2316.0 | 1431 | 7583 | 10752 | 11853 |
| answers | 593 | 2284.3 | 1424 | 7348 | 10412 | 11528 |
| answers, not degraded | 228 | 3184.0 | 2773 | 7507 | 8234 | 9285 |
| answers, degraded | 365 | 1722.2 | 52 | 7102 | 10752 | 11528 |
| timeouts | 0 | - | - | - | - | - |

## Queue depth (concierge.jobs, sampled every second)

At the start 0; during the measured window max 32, mean 4.2; highest in the run 32; at the end 0. Questions the server held for an answer: at most 11.

## Job rows (PostgreSQL)

595 of 595 expected job rows found: done 593, failed 2; 365 degraded. Model calls 228 (retries 141), tokens 28909 in / 6612 out, cost $0.185907: **$0.3124 per 1,000 questions** (all 595 expected jobs found and finished).

Why: degraded: circuit_open 357, degraded: llm_timeout 8, failed: llm_unavailable:llm_timeout 1, failed: llm_unavailable:circuit_open 1.

| server side (ms) | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| queue wait (picked up - created) | 595 | 1077.2 | 115 | 4127 | 5982 | 6658 |
| agent work (finished - picked up) | 595 | 1208.7 | 16 | 6535 | 9605 | 9761 |
