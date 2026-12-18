# Concierge run: slow_monitor_on_with_a4_baseline

Model condition: **slow** (MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000). Questions: 595 sent in the measured 150 s (3.97/s, target 4/s), 90 users (WebSocket connections).

## Outcomes

| outcome | questions | share |
|---|---|---|
| answer, degraded | 367 | 61.7% |
| answer | 227 | 38.2% |
| failed | 1 | 0.2% |

## Time from sending a question to its final reply (ms)

| questions | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| all final replies | 595 | 2055.4 | 1128 | 7237 | 9729 | 11732 |
| answers | 594 | 2039.1 | 1128 | 7072 | 9586 | 10336 |
| answers, not degraded | 227 | 2789.5 | 2237 | 7237 | 7699 | 9586 |
| answers, degraded | 367 | 1575.0 | 54 | 6884 | 9995 | 10336 |
| timeouts | 0 | - | - | - | - | - |

## Queue depth (concierge.jobs, sampled every second)

At the start 0; during the measured window max 25, mean 3.1; highest in the run 25; at the end 0. Questions the server held for an answer: at most 8.

## Job rows (PostgreSQL)

595 of 595 expected job rows found: done 594, failed 1; 367 degraded. Model calls 227 (retries 139), tokens 28812 in / 6583 out, cost $0.185181: **$0.3112 per 1,000 questions** (all 595 expected jobs found and finished).

Why: degraded: circuit_open 362, degraded: llm_timeout 5, failed: llm_unavailable:llm_timeout 1.

| server side (ms) | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| queue wait (picked up - created) | 595 | 838.2 | 3 | 3574 | 4837 | 5319 |
| agent work (finished - picked up) | 595 | 1180.7 | 12 | 6463 | 9556 | 9690 |
