# Concierge run: example_slow

Model condition: **slow** (EXAMPLE: sample data from example/sample_jobs.py --condition slow (no agent, no model)). Questions: 140 sent in the measured 70 s (2.0/s, target 2/s), 50 users (WebSocket connections).

## Outcomes

| outcome | questions | share |
|---|---|---|
| answer | 70 | 50.0% |
| timeout | 43 | 30.7% |
| failed | 27 | 19.3% |

## Time from sending a question to its final reply (ms)

| questions | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| all final replies | 140 | 13255.9 | 13000 | 15129 | 15156 | 15160 |
| answers | 70 | 12342.5 | 12444 | 14225 | 14419 | 14419 |
| answers, not degraded | 70 | 12342.5 | 12444 | 14225 | 14419 | 14419 |
| answers, degraded | 0 | - | - | - | - | - |
| timeouts | 43 | 15081.6 | 15085 | 15155 | 15160 | 15160 |
| ask (49 answered) | 104 | 13364.8 | 13000 | 15135 | 15155 | 15160 |
| recap (21 answered) | 36 | 12941.3 | 12946 | 15124 | 15156 | 15156 |

## Queue depth (concierge.jobs, sampled every second)

At the start 0; during the measured window max 32, mean 21.6; highest in the run 32; at the end 0. Questions the server held for an answer: at most 37.

## Job rows (PostgreSQL)

140 of 140 expected job rows found: done 113, failed 27; 43 degraded. Model calls 113 (retries 0), tokens 27573 in / 7597 out, cost $0.025182: **$0.1799 per 1,000 questions** (all 140 expected jobs found and finished).

| server side (ms) | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| queue wait (picked up - created) | 140 | 10975.6 | 11165 | 12729 | 14266 | 14390 |
| agent work (finished - picked up) | 140 | 3827.6 | 1481 | 10145 | 10158 | 10160 |
