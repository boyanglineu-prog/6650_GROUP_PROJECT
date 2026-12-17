# Concierge test: time from a question to its final reply

JMeter users ask the concierge questions over the WebSocket `/ski-servlet/concierge-ws` at a fixed rate. Each sample is
one question, timed from sending it to its **final** reply: the `queued` reply in between is skipped. Run it once per
model condition (healthy, slow, rate-limited) with the same settings, and compare the runs.

    question --WebSocket--> server --concierge.jobs--> agent worker --> mock model
    final reply <--------- server <-- concierge.results, job row -- agent worker     (HANDSHAKE_AGENT.md)

**The load** is `ask` questions only, the same ones in the same order in every run, each in a conversation of its own.
**After the load**, when the queue is empty, one user checks two things that are not load and not in its numbers: a
follow-up question in the same conversation, and one recap, compared with the skier's stats.

| final reply | meaning |
|---|---|
| `answer` (200) | an answer; `degraded: true` when it is the fallback (no model text) |
| `timeout` (504) | no answer within the server's 15 s wait (`CONCIERGE_WAIT_MS`); the job goes on |
| `failed` (502) | the agent closed the job as failed, for example `sla_expired_in_queue` (older than its 12 s limit when picked up) |
| `error` (400, 429, 503) | refused: a bad question, the server's per-client limit, or load shedding (queue full) |
| no final reply | nothing within the read timeout (20 s), or the connection broke: a test problem |

| file | what it is |
|---|---|
| `make_questions.py` | the questions (fixed seed): `ask` questions about the skier's stats, the leaderboard and the resort, for the skiers of the test data on day 222 |
| `concierge.jmx` | the load test: one WebSocket connection per user, one open question each, a fixed question rate |
| `post_checks.jmx`, `save_exchange.groovy` | after the load: a question, its follow-up and one recap, each saved with its reply |
| `check_post_run.py` | checks them: the conversation, its saved history, and the recap's numbers against the skier's stats |
| `concierge_reply.groovy` | records each final reply: outcome, code, degraded, job id, conversation id. A normal or degraded answer requires code 200 and nonblank text in `answer`. |
| `sample_status.py` | the queue depth of `concierge.jobs` every second (the server's `GET /concierge/status`) |
| `run_concierge.sh` | one run: the load, queue depth, the job rows from PostgreSQL, summary and checks, then the part after the load, all in one folder |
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
lines of `../bench.env.example` (defaults: 2 questions/s for 150 s, the first 30 s not measured).

Nothing to do for the questions: the runner makes `../data/<profile>/concierge_questions.csv` again before every run, so
a file left from an older version (with `friendID` and recaps) is replaced, and the run says so.

## A run

Start the mock model with the knobs of the condition, start the agent against it, then, from this folder
(`ski-client/jmeter/concierge`):

```bash
bash run_concierge.sh healthy_1 --condition healthy --model "mock defaults" --check-skier 101
bash run_concierge.sh slow_1 --condition slow --model "MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000" --check-skier 102
bash run_concierge.sh limited_1 --condition rate-limited --model "MOCK_LLM_RATE_LIMIT_RATE=0.3" --check-skier 103
```

The test does not start or configure the model or the agent: `--condition` and `--model` only record what you started
(in `run.json` and the summary). Set `AGENT_COMMIT` in `bench.env` so the agent's version is recorded too. Use the same
rate and length for all three conditions. Between runs, the queue should be empty (the summary warns if it was not).

`--check-skier` is who asks in the part after the load: any skier with rides in the test data. Use another one in each
run: the agent stores one recap per skier and day, and a second request gets the stored text without a model call (the
checks then say so). The worker must handle both kinds of job (`WORKER_KINDS=recap,ask`, its default).

Results: `../results/concierge_<label>_<UTC time>/`

- `summary.md`: the outcomes; the time from sending to the final reply (p50/p95/p99, mean, max) for all replies,
  answers, degraded answers and timeouts, and per kind; the queue depth; from the job rows, the queue wait (picked up -
  created) and agent work (finished - picked up), why answers were degraded and jobs failed, the model calls, tokens and
  **cost per 1,000 questions**. Every
  measured question the server accepted should have one job row. The cost is marked **PROVISIONAL** (a lower bound:
  what is missing can only add to it), with the counts and a warning in the checks, when expected rows are **missing**
  (the reply carried no job id, or the id is not among the rows read), even if every row found is complete, or when
  found jobs were still `queued` or `running` when the runner read the rows (right after the last reply). With no rows
  at all the cost is unknown. The cost per 1,000 is over all expected jobs. The agent counts tokens only for model calls
  that returned: calls it gave up on (3 s timeout) are not in the cost.
- `checks.md`: is the run valid? JMeter finished; every question got its final reply; nothing was refused by the
  server's own limits (400, 429); the planned questions were all sent; the queue was empty at the start; job rows were found.
- `results.jtl` (one row per question, with `c_event`, `c_code`, `c_degraded`, `c_jobid`, `c_convid`), `status.csv` (queue
  depth per second, for the queue-depth graph), `jobs.csv` (the job rows), `run.json` (condition, settings, versions).
- from the part after the load: `post_checks.md` (its checks, the two turns and the recap with a table of every fact),
  `sample_recap.txt` (the recap as the user got it), `post/` (each message with its reply, the stats, the saved history).

## After the load: two turns and one recap

Sent when the load is over, its job rows are read and summarized, and the queue is empty. In `results.jtl` these rows
are labelled `post_*`; the summary, the comparison and the agent team's `analyze.py` leave them out of every number.

A reply counts as an answer only if it carries the `requestId` of its own message and JMeter marked its row in
`results.jtl` as successful. Otherwise its checks FAIL (exit 4), and a recap like that is not saved as `sample_recap.txt`.

| check | passes when |
|---|---|
| first question answered, with a conversationId | code 200, text, and the id the server gave the new conversation |
| follow-up stays in the conversation | the same skier's next question, sent with that id, is answered with the same id and a job of its own |
| both turns saved, the first before the follow-up was picked up | the agent's table `concierge.conversation_messages` holds both questions and answers, word for word, and the first turn was there when the follow-up's job started. WARN if the table cannot be read |
| recap answered | code 200 and text (full, degraded or stored earlier: the detail says which) |
| recap matches the skier's stats | the 11 facts of its first paragraph (day, runs, vertical, resorts, favorite lift, season, best day) equal `GET /skiers/{id}/stats` |
| model's paragraph agrees with the stats | no number in the model's own paragraph conflicts with the stats; otherwise **WARN**, with each number and what the stats say. Never a FAIL |

The follow-up waits 4 s, because the agent sends an answer first and saves the turn after it (at most 3 s later).
Whether the model *used* the first turn cannot be seen from outside: that is in the agent's logs.

In the model's paragraph, feet, runs, days, "day 222", "resort 3" and "lift 12" are each compared with the stats of that
kind, and any other number with all of them; a rounded number ("about 2,400 feet") is a WARN too. Not caught: a right
number used for the wrong thing (the season's feet as today's) and numbers written as words. A model that answers with
fixed text, as a mock does, will give this WARN whenever its text has numbers: expected, but do not show that paragraph
in a report as if it were about the skier.

`--no-post` leaves this part out.

## The agent's own metrics

The worker writes `jobs-*.jsonl` and `samples-*.jsonl` (breaker state, calls per outcome); the agent team's
`ski-agent/scripts/collect_run.sh` copies them into a run folder and `analyze.py` reads them with this test's
`results.jtl`, `post_recap` row and `sample_recap.txt`. By default it counts the whole load, warm-up included. For the same
questions as `summary.md`, give it the window that `run_concierge.sh` prints at the end (`--since ... --until ...`).

Compare the three conditions, one column per run (it warns when the runs differ in anything but the model condition):

```bash
python3 compare_concierge.py ../results/concierge_healthy_1_* ../results/concierge_slow_1_* ../results/concierge_limited_1_* \
    --out-md ../results/concierge_comparison.md
```

Exit status: 0 all checks passed, 1 a check of the load failed, 2 the run could not start, 3 the load is incomplete
(interrupted, or JMeter did not finish), 4 only the checks after the load failed (the load's numbers are valid). The
load's checks say whether its numbers are valid, not whether the concierge did well: timeouts and degraded answers are
results.

Server limits that shape a run: 50 questions/s per client (`CONCIERGE_RATE_PER_SEC`; all of a laptop's connections are
one client), 5 open questions per connection (the test keeps one), and at most 200 questions waiting per server
(`CONCIERGE_MAX_WAITING`; beyond that, 503). The number of connections defaults to rate x read timeout + 10, enough to
hold the rate even if every reply takes the whole wait.

## Checked locally

**2026-12-16, with the real agent worker** (`ski-agent` of `dcfc4ee`, one process, `WORKER_PREFETCH=8`) on the laptop stack
(`LOCAL_PG=docker bash ../local/local_stack.sh start`). The course's mock model is not in this repository, so a small local
stand-in with the same response format answered the model calls, and the resort search used the agent team's test embedder.
This checks that the test and the system fit together; the times and costs are **not** results.

| run | result |
|---|---|
| healthy, slow and rate-limited settings of the stand-in, 2 questions/s for 90 s | all checks PASS; every question answered (degraded 0%, 66% and 9%; the reasons were `circuit_open`, `llm_timeout` and `rate_limited`); the job rows show the same 180 questions in all three runs, each in its own conversation |
| an old questions file with `friendID` was in `../data` | replaced before the first run |
| two turns and a recap after each run | all checks PASS; the stand-in's log shows that the first question and its answer were in the follow-up's model request |
| a stored recap changed by hand (season runs 99 instead of 16) | `recap matches the skier's stats` FAIL, exit 4; the load's checks stay PASS |
| the recap's reply given another `requestId` (changed on its way from the server to JMeter) | `recap answered` FAIL, exit 4, no `sample_recap.txt`. In copies of the runs, the wrong id alone and JMeter's failed mark alone each FAIL too |
| the stand-in's fixed text says "14,250 feet", the skier's stats 4,462 | WARN with both numbers, exit 0 |
| a skier without rides; interrupted after the load; no worker running | exit 4 each time, the load's summary unchanged |
| `CONCIERGE_NOTIFY=off` (the server polls the job table) instead of `on` (as deployed) | the same checks PASS |
| `ski-agent/scripts/analyze.py` on a short run (15 measured questions), same window | the same count, percentiles and model calls as `summary.md` |

**2026-12-13, before the agent existed** (with the older question mix). On the laptop stack (`LOCAL_PG=docker bash ../local/local_stack.sh start`), with no agent running:

| run | result |
|---|---|
| 2 questions/s for 40 s | every question queued, then `timeout` (504) after 15.0-15.2 s (p50 15,086 ms); the queue grew to 80 messages; all 54 job rows still `queued`; checks PASS |
| read timeout 5 s (shorter than the server's wait) | 15 of 15 questions without a final reply: check FAIL, exit 1; each user reconnected, so no late reply was taken for the next question |
| runner interrupted after 12 s | exit 3, checks marked INCOMPLETE, no JMeter or sampler left running |
| job rows finished by SQL 2 s after creation (a check of the test, not an agent) | answers in 2.26 s (p50), degraded and failed replies recorded as such, $0.40 per 1,000 questions from the rows' cost |
| the end of a run, with the sample jobs of `example/` | the test ends as soon as sending is over and every question has its reply (an end-of-test user stops JMeter; before, idle users waited in the rate timer for up to 35 s more), so the job rows are read 5-6 s after the last reply |
| no agent: the job rows read while all jobs were still `queued` | the summary counts them (54 of 54 unfinished) and marks the cost PROVISIONAL, with a warning in the checks |
| a copy of the healthy example run with 5 of its 140 job rows removed (the 135 left all `done`) | cost PROVISIONAL, "5 of 140 expected job rows missing", a warning in the checks; the comparison shows "PROVISIONAL (at least; 5 missing)" next to the original's final $0.3584 |

Tests without a server (a few seconds): `python3 test_make_questions.py`, `python3 test_post_checks.py` (its recap texts
come from the agent's own code), `python3 test_summarize_concierge.py`, and `test_reply.groovy` (command in the file).

Not run yet: the three conditions with the deployed agent and the course's mock model.
