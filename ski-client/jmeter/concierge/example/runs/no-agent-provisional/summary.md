# Concierge run: no_agent_check

Model condition: **no-agent**. Questions: 54 sent in the measured 30 s (1.8/s, target 2/s), 50 users (WebSocket connections).

## Outcomes

| outcome | questions | share |
|---|---|---|
| timeout | 54 | 100.0% |

## Time from sending a question to its final reply (ms)

| questions | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| all final replies | 54 | 15092.2 | 15086 | 15160 | 15168 | 15168 |
| answers | 0 | - | - | - | - | - |
| answers, not degraded | 0 | - | - | - | - | - |
| answers, degraded | 0 | - | - | - | - | - |
| timeouts | 54 | 15092.2 | 15086 | 15160 | 15168 | 15168 |
| ask (0 answered) | 43 | 15091.3 | 15076 | 15160 | 15168 | 15168 |
| recap (0 answered) | 11 | 15095.8 | 15095 | 15160 | 15160 | 15160 |

## Queue depth (concierge.jobs, sampled every second)

At the start 0; during the measured window max 79, mean 55.1; highest in the run 80; at the end 80. Questions the server held for an answer: at most 40.

## Job rows (PostgreSQL)

54 of 54 expected job rows found: queued 54; 0 degraded. Model calls 0 (retries 0), tokens 0 in / 0 out, cost so far $0: **$0.0 per 1,000 questions, PROVISIONAL**: 54 of 54 found jobs not finished when the rows were read (queued 54, running 0). Their cost is not in it yet, so the final cost is at least this (the cost per 1,000 is over all 54 expected jobs).

| server side (ms) | n | mean | p50 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| queue wait (picked up - created) | 0 | - | - | - | - | - |
| agent work (finished - picked up) | 0 | - | - | - | - | - |

No job was picked up (all still `queued`): no agent was taking jobs from concierge.jobs.
