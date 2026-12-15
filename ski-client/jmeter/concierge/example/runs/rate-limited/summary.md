# Concierge run: example_rate-limited

Model condition: **rate-limited** (EXAMPLE: sample data from example/sample_jobs.py --condition rate-limited (no agent, no model)). Questions: 140 sent in the measured 70 s (2.0/s, target 2/s), 50 users (WebSocket connections).

## Outcomes

| outcome | questions | share |
|---|---|---|
| answer | 131 | 93.6% |
| answer, degraded | 9 | 6.4% |

## Time from sending a question to its final reply (ms)

| questions | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| all final replies | 140 | 1897.8 | 1766 | 3467 | 4081 | 4985 |
| answers | 140 | 1897.8 | 1766 | 3467 | 4081 | 4985 |
| answers, not degraded | 131 | 1882.7 | 1716 | 3503 | 4081 | 4985 |
| answers, degraded | 9 | 2116.9 | 2017 | 2596 | 2596 | 2596 |
| timeouts | 0 | - | - | - | - | - |
| ask (104 answered) | 104 | 1919.5 | 1806 | 3467 | 3759 | 4985 |
| recap (36 answered) | 36 | 1835.0 | 1707 | 3546 | 4081 | 4081 |

## Queue depth (concierge.jobs, sampled every second)

At the start 0; during the measured window max 1, mean 0.0; highest in the run 1; at the end 0. Questions the server held for an answer: at most 8.

## Job rows (PostgreSQL)

140 of 140 expected job rows found: done 140; 9 degraded. Model calls 210 (retries 70), tokens 53314 in / 13835 out, cost $0.04741: **$0.3386 per 1,000 questions** (all 140 expected jobs found and finished).

| server side (ms) | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| queue wait (picked up - created) | 140 | 71.8 | 66 | 118 | 400 | 458 |
| agent work (finished - picked up) | 140 | 1704.6 | 1568 | 3250 | 3985 | 4763 |
