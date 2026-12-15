# Concierge test: time from a question to its final reply

JMeter users ask the concierge questions over the WebSocket `/ski-servlet/concierge-ws` at a fixed rate. Each sample is
one question, timed from sending it to its **final** reply: the `queued` reply in between is skipped. Run it once per
model condition (healthy, slow, rate-limited) with the same settings, and compare the runs.

    question --WebSocket--> server --concierge.jobs--> agent --> mock model
    final reply <--------- server <-- job row / result -- agent          (HANDSHAKE_AGENT.md)

| final reply | meaning |
|---|---|
| `answer` (200) | an answer; `degraded: true` when it is the fallback (no model text) |
| `timeout` (504) | no answer within the server's 15 s wait (`CONCIERGE_WAIT_MS`); the job goes on |
| `failed` (502) | the agent closed the job as failed |
| `error` (400, 429, 503) | refused: a bad question, the server's per-client limit, or load shedding (queue full) |
| no final reply | nothing within the read timeout (20 s), or the connection broke: a test problem |

| file | what it is |
|---|---|
| `make_questions.py` | the questions (fixed seed): about 80% `ask` (half of them about a friend), 20% `recap`, for the skiers of the test data on day 222 |
| `concierge.jmx` | the JMeter test: one WebSocket connection per user, one open question each, a fixed question rate |
| `concierge_reply.groovy` | records each final reply: outcome, code, degraded, job id. A normal or degraded answer requires code 200 and nonblank text in `answer`. |
| `sample_status.py` | the queue depth of `concierge.jobs` every second (the server's `GET /concierge/status`), and the agent's health if given |
| `run_concierge.sh` | one run: JMeter, queue depth, the job rows from PostgreSQL, summary and checks, all in one folder |
| `summarize_concierge.py` | the summary and the checks (called by the script) |
| `compare_concierge.py` | several runs side by side, one column each (the three model conditions) |
| `test_summarize_concierge.py` | regression test of the job-row accounting: missing and unfinished rows make the cost provisional (`python3 test_summarize_concierge.py`) |
| `example/` | an EXAMPLE comparison made from local sample data, and `sample_jobs.py`, which made the sample job results (not an agent) |

## Setup (once per laptop)

The JMeter setup of `../README.md`, plus the WebSocket plugin the assignment names ("WebSocket Samplers by Peter
Doornbosch"): one jar from Maven Central into JMeter's `lib/ext`, checked against its published SHA-1:

```bash
cd ~/skitrak-local/apache-jmeter-5.6.3/lib/ext
curl -fO https://repo1.maven.org/maven2/net/luminis/jmeter/jmeter-websocket-samplers/1.2.10/jmeter-websocket-samplers-1.2.10.jar
curl -fs https://repo1.maven.org/maven2/net/luminis/jmeter/jmeter-websocket-samplers/1.2.10/jmeter-websocket-samplers-1.2.10.jar.sha1; echo
shasum -a 1 jmeter-websocket-samplers-1.2.10.jar
```

The two checksums printed must be equal. The settings are the `../bench.env` of the mixed test, with the `CONCIERGE_*`
lines of `../bench.env.example` (defaults: 2 questions/s for 150 s, the first 30 s not measured). The questions file
(`../data/<profile>/concierge_questions.csv`) is written on the first run.

## A run

Start the mock model with the knobs of the condition, start the agent against it, then, from this folder
(`ski-client/jmeter/concierge`):

```bash
bash run_concierge.sh healthy_1 --condition healthy --model "mock defaults"
bash run_concierge.sh slow_1 --condition slow --model "MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000"
bash run_concierge.sh limited_1 --condition rate-limited --model "MOCK_LLM_RATE_LIMIT_RATE=0.3"
```

The test does not start or configure the model or the agent: `--condition` and `--model` only record what you started
(in `run.json` and the summary). Set `AGENT_COMMIT` in `bench.env` so the agent's version is recorded too, and
`AGENT_HEALTH_URL` to sample the agent's own counters with the queue depth. Use the same rate and length for all three
conditions. Between runs, the queue should be empty (the summary warns if it was not).

Results: `../results/concierge_<label>_<UTC time>/`

- `summary.md`: the outcomes; the time from sending to the final reply (p50/p95/p99, mean, max) for all replies,
  answers, degraded answers and timeouts, and per kind; the queue depth; from the job rows, the queue wait (picked up -
  created) and agent work (finished - picked up), the model calls, tokens and **cost per 1,000 questions**. Every
  measured question the server accepted should have one job row. The cost is marked **PROVISIONAL** (a lower bound:
  what is missing can only add to it), with the counts and a warning in the checks, when expected rows are **missing**
  (the reply carried no job id, or the id is not among the rows read), even if every row found is complete, or when
  found jobs were still `queued` or `running` when the runner read the rows (right after the last reply). With no rows
  at all the cost is unknown. The cost per 1,000 is over all expected jobs.
- `checks.md`: is the run valid? JMeter finished; every question got its final reply; nothing was refused by the
  server's own limits (400, 429); the planned questions were all sent; the queue was empty at the start; job rows were found.
- `results.jtl` (one row per question, with `c_event`, `c_code`, `c_degraded`, `c_jobid`), `status.csv` (queue depth per
  second, for the queue-depth graph), `jobs.csv` (the job rows), `run.json` (condition, settings, versions).

Compare the three conditions, one column per run (it warns when the runs differ in anything but the model condition):

```bash
python3 compare_concierge.py ../results/concierge_healthy_1_* ../results/concierge_slow_1_* ../results/concierge_limited_1_* \
    --out-md ../results/concierge_comparison.md
```

Exit status: 0 the checks passed, 1 a check failed, 2 the run could not start, 3 incomplete (interrupted, or JMeter did not
finish). A run's checks say whether its numbers are valid, not whether the concierge did well: timeouts and degraded
answers are results.

Server limits that shape a run: 50 questions/s per client (`CONCIERGE_RATE_PER_SEC`; all of a laptop's connections are
one client), 5 open questions per connection (the test keeps one), and at most 200 questions waiting per server
(`CONCIERGE_MAX_WAITING`; beyond that, 503). The number of connections defaults to rate x read timeout + 10, enough to
hold the rate even if every reply takes the whole wait.

## Checked locally (2026-12-13)

On the laptop stack (`LOCAL_PG=docker bash ../local/local_stack.sh start`), with no agent running:

| run | result |
|---|---|
| 2 questions/s for 40 s | every question queued, then `timeout` (504) after 15.0-15.2 s (p50 15,086 ms); the queue grew to 80 messages; all 54 job rows still `queued`; checks PASS |
| read timeout 5 s (shorter than the server's wait) | 15 of 15 questions without a final reply: check FAIL, exit 1; each user reconnected, so no late reply was taken for the next question |
| runner interrupted after 12 s | exit 3, checks marked INCOMPLETE, no JMeter or sampler left running |
| job rows finished by SQL 2 s after creation (a check of the test, not an agent) | answers in 2.26 s (p50), degraded and failed replies recorded as such, $0.40 per 1,000 questions from the rows' cost |
| the end of a run, with the sample jobs of `example/` | the test ends as soon as sending is over and every question has its reply (an end-of-test user stops JMeter; before, idle users waited in the rate timer for up to 35 s more), so the job rows are read 5-6 s after the last reply |
| no agent: the job rows read while all jobs were still `queued` | the summary counts them (54 of 54 unfinished) and marks the cost PROVISIONAL, with a warning in the checks |
| a copy of the healthy example run with 5 of its 140 job rows removed (the 135 left all `done`) | cost PROVISIONAL, "5 of 140 expected job rows missing", a warning in the checks; the comparison shows "PROVISIONAL (at least; 5 missing)" next to the original's final $0.3584 |
| `test_summarize_concierge.py` | 7 cases (complete; one row missing; no rows read; one job running; a question with no final reply; a refused question, which has no job) and the comparison: all pass |

Not run yet: the agent and the mock model (the three conditions).
