# Concierge run: concierge_healthy_monitor_on

Model condition: **healthy** (mock defaults). Questions: 595 sent in the measured 150 s (3.97/s, target 4/s), 90 users (WebSocket connections).

## Outcomes

| outcome | questions | share |
|---|---|---|
| answer | 594 | 99.8% |
| answer, degraded | 1 | 0.2% |

## Time from sending a question to its final reply (ms)

| questions | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| all final replies | 595 | 1214.5 | 1070 | 1534 | 4410 | 9615 |
| answers | 595 | 1214.5 | 1070 | 1534 | 4410 | 9615 |
| answers, not degraded | 594 | 1200.4 | 1070 | 1528 | 4402 | 7788 |
| answers, degraded | 1 | 9615.0 | 9615 | 9615 | 9615 | 9615 |
| timeouts | 0 | - | - | - | - | - |

## Queue depth (concierge.jobs, sampled every second)

At the start 0; during the measured window max 2, mean 0.1; highest in the run 2; at the end 0. Questions the server held for an answer: at most 4.

## Job rows (PostgreSQL)

595 of 595 expected job rows found: done 595; 1 degraded. Model calls 594 (retries 27), tokens 75309 in / 17226 out, cost $0.484317: **$0.814 per 1,000 questions** (all 595 expected jobs found and finished).

Why: degraded: llm_timeout 1.

| server side (ms) | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| queue wait (picked up - created) | 595 | 21.4 | 2 | 170 | 395 | 679 |
| agent work (finished - picked up) | 595 | 1159.1 | 1024 | 1203 | 4377 | 9544 |
