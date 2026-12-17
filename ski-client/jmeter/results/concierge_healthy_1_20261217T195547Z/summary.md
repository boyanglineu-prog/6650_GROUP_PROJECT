# Concierge run: healthy_1

Model condition: **healthy** (mock defaults). Questions: 595 sent in the measured 150 s (3.97/s, target 4/s), 90 users (WebSocket connections).

## Outcomes

| outcome | questions | share |
|---|---|---|
| answer | 595 | 100.0% |

## Time from sending a question to its final reply (ms)

| questions | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| all final replies | 595 | 1215.9 | 1052 | 1548 | 4397 | 7584 |
| answers | 595 | 1215.9 | 1052 | 1548 | 4397 | 7584 |
| answers, not degraded | 595 | 1215.9 | 1052 | 1548 | 4397 | 7584 |
| answers, degraded | 0 | - | - | - | - | - |
| timeouts | 0 | - | - | - | - | - |

## Queue depth (concierge.jobs, sampled every second)

At the start 0; during the measured window max 3, mean 0.1; highest in the run 3; at the end 0. Questions the server held for an answer: at most 5.

## Job rows (PostgreSQL)

595 of 595 expected job rows found: done 595; 0 degraded. Model calls 595 (retries 30), tokens 75430 in / 17255 out, cost $0.485115: **$0.8153 per 1,000 questions** (all 595 expected jobs found and finished).

| server side (ms) | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| queue wait (picked up - created) | 595 | 20.8 | 2 | 146 | 426 | 691 |
| agent work (finished - picked up) | 595 | 1164.1 | 1003 | 1204 | 4361 | 7552 |
