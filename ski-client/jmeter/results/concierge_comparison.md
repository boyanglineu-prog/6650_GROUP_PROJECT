# Concierge: model conditions side by side

Same settings in every run (rate, length, connections, read timeout, questions, versions, target); only the model condition differs: 4 questions/s for 180 s, the first 30 s not measured.

| | concierge_healthy_1_20261217T195547Z | concierge_slow_1_20261217T200121Z | concierge_limited_1_20261217T201021Z |
|---|---|---|---|
| model condition | **healthy** | **slow** | **rate-limited** |
| model settings | mock defaults | MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000 | MOCK_LLM_RATE_LIMIT_RATE=0.3 |
| questions measured (sent/s, target) | 595 (3.97/s, 4) | 595 (3.97/s, 4) | 595 (3.97/s, 4) |
| answered | 100.0% | 99.7% | 100.0% |
| of all: degraded answers | 0.0% | 61.3% | 3.7% |
| of all: timeouts (504) | 0.0% | 0.0% | 0.0% |
| of all: failed (502) | 0.0% | 0.3% | 0.0% |
| of all: refused (400/429/503) | 0.0% | 0.0% | 0.0% |
| of all: no final reply | 0.0% | 0.0% | 0.0% |
| time to final reply, all (ms) p50 / p95 / p99 | 1,052 / 1,548 / 4,397 | 1,431 / 7,583 / 10,752 | 1,247 / 4,241 / 5,278 |
| time to final reply, answers (ms) p50 / p95 / p99 | 1,052 / 1,548 / 4,397 | 1,424 / 7,348 / 10,412 | 1,247 / 4,241 / 5,278 |
| time to final reply, max (ms) | 7,584 | 11,853 | 5,647 |
| queue depth, measured window: max / mean | 3 / 0.1 | 32 / 4.2 | 11 / 0.7 |
| queue depth at the end | 0 | 0 | 0 |
| queue wait (ms) p50 / p95 | 2 / 146 | 115 / 4,127 | 2 / 1,061 |
| agent work (ms) p50 / p95 | 1,003 / 1,204 | 16 / 6,535 | 1,108 / 4,098 |
| job rows: degraded (incl. answers that came after the user's timeout) | 0.0% | 61.3% | 3.7% |
| job rows: reasons of degraded and failed | - | degraded: circuit_open 357, degraded: llm_timeout 8, failed: llm_unavailable:llm_timeout 1, failed: llm_unavailable:circuit_open 1 | degraded: rate_limited 19, degraded: llm_timeout 3 |
| model calls per question (retries) | 1.00 (0.05) | 0.38 (0.24) | 0.96 (0.45) |
| cost per 1,000 questions | $0.8153 | $0.3124 | $0.7851 |
| job rows expected / found | 595 / 595 | 595 / 595 | 595 / 595 |
| job rows missing | 0 | 0 | 0 |
| jobs unfinished when read (queued / running) | 0 / 0 | 0 / 0 | 0 / 0 |
| checks (warnings) | PASS (0) | PASS (0) | PASS (0) |

Shares are of the questions sent in the measured window; times run from sending a question to its final reply (nearest-rank percentiles). Queue wait = picked up - created, agent work = finished - picked up (job rows). A PROVISIONAL cost leaves out jobs whose rows were missing (no job id in the reply, or not among the rows read) or still queued or running when the run read its rows: the final cost is at least that.
