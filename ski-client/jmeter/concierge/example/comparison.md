# EXAMPLE: Concierge model conditions side by side (local sample data)

> **EXAMPLE, made from local SAMPLE DATA.** The test ran for real (JMeter, the WebSocket, the server, the queue and
> the job rows), but the job results came from `example/sample_jobs.py`, which finishes jobs after made-up delays
> that imitate the three conditions. No agent and no model ran: the numbers show the layout of the comparison, not
> the concierge's performance.

Same settings in every run (rate, length, connections, read timeout, questions, versions, target); only the model condition differs: 2 questions/s for 90 s, the first 20 s not measured.

| | healthy | slow | rate-limited |
|---|---|---|---|
| model condition | **healthy** | **slow** | **rate-limited** |
| model settings | EXAMPLE: sample data from example/sample_jobs.py --condition healthy (no agent, no model) | EXAMPLE: sample data from example/sample_jobs.py --condition slow (no agent, no model) | EXAMPLE: sample data from example/sample_jobs.py --condition rate-limited (no agent, no model) |
| questions measured (sent/s, target) | 140 (2.0/s, 2) | 140 (2.0/s, 2) | 140 (2.0/s, 2) |
| answered | 100.0% | 50.0% | 100.0% |
| of all: degraded answers | 0.0% | 0.0% | 6.4% |
| of all: timeouts (504) | 0.0% | 30.7% | 0.0% |
| of all: failed (502) | 0.0% | 19.3% | 0.0% |
| of all: refused (400/429/503) | 0.0% | 0.0% | 0.0% |
| of all: no final reply | 0.0% | 0.0% | 0.0% |
| time to final reply, all (ms) p50 / p95 / p99 | 1,509 / 2,453 / 3,145 | 13,000 / 15,129 / 15,156 | 1,766 / 3,467 / 4,081 |
| time to final reply, answers (ms) p50 / p95 / p99 | 1,509 / 2,453 / 3,145 | 12,444 / 14,225 / 14,419 | 1,766 / 3,467 / 4,081 |
| time to final reply, max (ms) | 3,577 | 15,160 | 4,985 |
| queue depth, measured window: max / mean | 1 / 0.0 | 32 / 21.6 | 1 / 0.0 |
| queue depth at the end | 0 | 0 | 0 |
| queue wait (ms) p50 / p95 | 59 / 112 | 11,165 / 12,729 | 66 / 118 |
| agent work (ms) p50 / p95 | 1,309 / 2,235 | 1,481 / 10,145 | 1,568 / 3,250 |
| job rows: degraded (incl. answers that came after the user's timeout) | 0.0% | 30.7% | 6.4% |
| model calls per question (retries) | 1.00 (0.00) | 0.81 (0.00) | 1.50 (0.50) |
| cost per 1,000 questions | $0.3584 | $0.1799 | $0.3386 |
| job rows expected / found | 140 / 140 | 140 / 140 | 140 / 140 |
| job rows missing | 0 | 0 | 0 |
| jobs unfinished when read (queued / running) | 0 / 0 | 0 / 0 | 0 / 0 |
| checks (warnings) | PASS (0) | PASS (0) | PASS (0) |

Shares are of the questions sent in the measured window; times run from sending a question to its final reply (nearest-rank percentiles). Queue wait = picked up - created, agent work = finished - picked up (job rows). A PROVISIONAL cost leaves out jobs whose rows were missing (no job id in the reply, or not among the rows read) or still queued or running when the run read its rows: the final cost is at least that.
