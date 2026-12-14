# Concierge run: example_healthy

Model condition: **healthy** (EXAMPLE: sample data from example/sample_jobs.py --condition healthy (no agent, no model)). Questions: 140 sent in the measured 70 s (2.0/s, target 2/s), 50 users (WebSocket connections).

## Outcomes

| outcome | questions | share |
|---|---|---|
| answer | 140 | 100.0% |

## Time from sending a question to its final reply (ms)

| questions | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| all final replies | 140 | 1554.9 | 1509 | 2453 | 3145 | 3577 |
| answers | 140 | 1554.9 | 1509 | 2453 | 3145 | 3577 |
| answers, not degraded | 140 | 1554.9 | 1509 | 2453 | 3145 | 3577 |
| answers, degraded | 0 | - | - | - | - | - |
| timeouts | 0 | - | - | - | - | - |
| ask (104 answered) | 104 | 1552.7 | 1517 | 2453 | 3145 | 3577 |
| recap (36 answered) | 36 | 1561.1 | 1441 | 2456 | 2595 | 2595 |

## Queue depth (concierge.jobs, sampled every second)

At the start 0; during the measured window max 1, mean 0.0; highest in the run 1; at the end 0. Questions the server held for an answer: at most 9.

## Job rows (PostgreSQL)

140 of 140 expected job rows found: done 140; 0 degraded. Model calls 140 (retries 0), tokens 56579 in / 14590 out, cost $0.050174: **$0.3584 per 1,000 questions** (all 140 expected jobs found and finished).

| server side (ms) | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| queue wait (picked up - created) | 140 | 60.6 | 59 | 112 | 119 | 423 |
| agent work (finished - picked up) | 140 | 1375.5 | 1309 | 2235 | 3036 | 3334 |
