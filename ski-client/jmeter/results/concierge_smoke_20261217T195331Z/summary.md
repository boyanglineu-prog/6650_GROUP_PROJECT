# Concierge run: smoke

Model condition: **healthy** (mock defaults). Questions: 56 sent in the measured 30 s (1.87/s, target 2/s), 50 users (WebSocket connections).

## Outcomes

| outcome | questions | share |
|---|---|---|
| answer | 56 | 100.0% |

## Time from sending a question to its final reply (ms)

| questions | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| all final replies | 56 | 1295.9 | 1067 | 4337 | 4507 | 4507 |
| answers | 56 | 1295.9 | 1067 | 4337 | 4507 | 4507 |
| answers, not degraded | 56 | 1295.9 | 1067 | 4337 | 4507 | 4507 |
| answers, degraded | 0 | - | - | - | - | - |
| timeouts | 0 | - | - | - | - | - |

## Queue depth (concierge.jobs, sampled every second)

At the start 0; during the measured window max 0, mean 0.0; highest in the run 0; at the end 0. Questions the server held for an answer: at most 2.

## Job rows (PostgreSQL)

56 of 56 expected job rows found: done 56; 0 degraded. Model calls 56 (retries 4), tokens 7121 in / 1624 out, cost $0.045723: **$0.8165 per 1,000 questions** (all 56 expected jobs found and finished).

| server side (ms) | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| queue wait (picked up - created) | 56 | 2.5 | 2 | 3 | 4 | 4 |
| agent work (finished - picked up) | 56 | 1257.8 | 1040 | 4309 | 4389 | 4389 |
