# Assignment 4 Report
Team: Ya Ji, Boyang Li, Xingchen Liu, Hewen Shen\
Repository: https://github.com/boyanglineu-prog/6650_GROUP_PROJECT 

# Architecture overview
<img src="figures/overall_architecture.png" alt="Overall architecture" width="100%">

*Figure 1. Overall architecture.*

# PART A

## 1. Architecture selection
**Comparison of implementations.**

| member | correctness | throughput | p95 | bottleneck |
|---|---|---|---|---|
| Ya Ji | pass | ~8,500 | 118 ms (measured at ~8,501 POST/s) | RabbitMQ host (96.8% CPU); PostgreSQL disk I/O in the 30-min run |
| **Boyang Li** | **pass** | **~10,000** | **274 ms at 10,000 req/s (65 ms at 333 req/s)** | **database (98% CPU)** |
| Xingchen Liu | pass | ~3,100 | 30.8 ms (measured at ~3,107 POST/s) | limit not reached (RabbitMQ 83.5% CPU) |
| Hewen Shen | pass | ~6,200 | ≤9 ms (measured at 3,600 req/s) | consumer DynamoDB writes |

**Design selected: Boyang Li**
- **One clear bottleneck:** the database saturates first (98% CPU at 10,000 req/s) while the servers (45%), RabbitMQ (about 51%) and the consumer have room, so the effect of an optimization is easy to measure.
- **Reads load that node:** Reads are 70% of the traffic, so database load grows rapidly against reads. The response body is small and repeated often, so it caches well.
- **The write path is already decoupled:** swipes are acknowledged once queued and written in batches.

**Optimizations included**
- **Server:** connection pool, circuit breaker on database reads, rate limit, in-memory cache for the leaderboard.
- **RabbitMQ:** higher memory watermark.
- **Consumer:** write-behind, batching to the database, dead-letter queue, circuit breaker.
- **Database:** batches merged by key before the write, secondary index on `skier_day (skier_id)`, materialized views for analytic queries.

## 2. Optimization 1: A shared Redis cache for skier stats
### 2.1 Design and implementation
![Redis](figures/redis_cache.png){width=75%}

*Figure 2. Design of the Redis stats cache.*
- **Redis cache keyed by skier id** holds the whole JSON answer, shared by all four servers. 
- **Stampede protection (`SingleFlight`):** concurrent misses for one key run one query.
- **Resilience:** 200 ms timeouts, a circuit breaker, and any Redis problem falls back to the database.
- **TTL = 30 s**, configurable (`STATS_CACHE_TTL_MS`, 0 = off).

### 2.2 Tradeoffs and limitations
**A shared Redis cache and a cache inside each server.** A cache in each server avoids the network hop, but it loads each key up to four times per TTL and loses its content at every restart. We chose one Redis node so that all four servers share one copy. The cost is one more node to deploy, secure and monitor. ElastiCache would remove the node but may be blocked in the lab.

| decision | benefit | cost and alternative |
|---|---|---|
| 30 s TTL | a hit saves both queries (74% hit rate at 333 req/s) | stats can lag the database by up to 30 s. A shorter TTL cuts the hit rate (5 s: 52%). Deleting the key on every swipe would keep it fresh but adds a Redis write per swipe |
| Miss falls back to the database | answers stay correct, even with Redis down | a miss adds a Redis lookup (0.2 to 1 ms) to the two queries. `SingleFlight` merges concurrent misses |
| One shared node, 512 MB cap (LRU) | one copy of each answer, about 33 MB for 22,876 skiers | a Redis failure costs speed, not correctness: the circuit breaker sends reads to the database |

We evaluated two limits of these results without setting formal targets.
- **Staleness** was not tested. The test's writes never touch the skiers its reads use, so a stale answer cannot show up as a wrong answer.
- **Hit rate** depends on the test. It asks about 22,876 distinct skiers over and over, so the ceiling is about 85%; a larger population would show a lower hit rate.

## 3. Optimization 2: Scheduled PostgreSQL backups to Amazon S3
### 3.1 Design and implementation
![The database node uploads a PostgreSQL dump and its manifest to S3. The restore check fetches both into an isolated environment.](figures/s3_backup.png){width=75%}

*Figure 3. The scheduled backup to S3 and the isolated restore check.*
- **Snapshot.** At 00:00, 06:00, 12:00 and 18:00 UTC, `pg_backup.sh` takes a consistent snapshot of committed data while the consumer continues writing.
- **Upload.** After checking the uploaded file size, the script publishes a manifest listing the checksum, schema and row counts. The restore script ignores dumps without a manifest.

### 3.2 Recovery verification
- **Archive and schema.** `pg_restore_verify.sh` verifies the SHA-256 checksum before restoring to a fresh PostgreSQL instance. It compares tables, indexes, materialized views and extensions with the manifest.
- **Data.** For tables that grow during the test, the restored row count must fall between the counts recorded before and after the dump. We direct new swipes to day 223 so we can check day 222 totals, skier stats and leaderboards exactly against the test data.

### 3.3 Tradeoffs and limitations
**S3 backups and PostgreSQL replication.** A standby with failover could take over quickly if the primary failed. It would also replicate an accidental deletion. We chose S3 to keep earlier copies without running a second EC2 instance continuously. The database remains a single point of failure, and rebuilding it takes time.

| decision | benefit | cost and alternative |
|---|---|---|
| Full dumps | each backup can be restored independently | full scans compete with live traffic for CPU and disk I/O. A base backup plus continuous log archiving allows point-in-time recovery but requires an unbroken log sequence |
| Six-hour schedule | four predictable runs per day | we back up even when little changes. An event-driven trigger based on swipe count could leave long gaps on quiet days and add load at peak times. An extra backup before a schema migration could protect against a failed change |

We evaluated two recovery risks without setting formal targets.
- **Recovery point objective (RPO)** defines how much recent data loss is acceptable. If every run succeeds on schedule, the latest usable snapshot can be six hours plus one backup duration old. Expired lab credentials can widen that gap.
- **Recovery time objective (RTO)** defines the maximum acceptable downtime. The local restore times in section 4.4 exclude validation and reconnecting the application. We did not measure total downtime on AWS.

## 4. Test Results
### 4.1 Baseline test: 333 req/s, 1,000 users
Steady state after the 60 s warm-up, 5 minutes. All runs passed every check (0 failed requests, 0 wrong answers, 0 rate-limited, nothing dead-lettered, every accepted swipe stored).

| | A3 baseline | A4 baseline | change |
|---|---|---|---|
| stats cache hit rate | no cache | **74.3%** | - |
| database transactions/s | 487 | **144** | **-70.4%** |
| database CPU, average | 19.5% | **16.3%** | **-3.2 points (-16%)** |
| database memory (MB) | 931 | 1,168 | +237 (15 more connections for agent looop) |
| servers memory, average of 4 (MB) | 515 | 496 | -19 |
| RabbitMQ / consumer memory (MB) | 686 / 533 | 692 / 541 | - |
| p50 / p95 / p99 (ms) | 35 / 65 / 86 | 36 / 67 / 86 | - |

![Database transactions per second at 333 req/s, run 1 of each version](figures/fig3_baseline_db_timeseries.png)

*Figure 4. Database transactions per second at 333 req/s, run 1 of each version.*

**Observation:**
- **Database load down 70%:** 487 to 144 transactions/s, at a 74% cache hit rate.
- **Latency unchanged:** the response time is dominated by the round trip through the ALB (p50 about 36 ms), and a hit saves only a query of about 1 ms.
- **Memory:** application nodes are unchanged (servers about 500 MB each; the cache lives in Redis). The database is 237 MB higher in A4 because it had 15 more connections (39 against 24, most likely the agent's), not because of the cache.


### 4.2 Step tests: 1,000 - 11,000 req/s, 1,000/1,500 users
Each step ran 180 s after a 60 s warm-up with 1,000 users (A4: 1,500 from 10,000 req/s); a step "kept up" if it reached 95% of its target with at most 1% errors and p99 under 1 s, and every step passed all checks.

**Resource usage**

| target req/s| A3 DB CPU / tx/s | A3 servers CPU | A4 DB CPU / tx/s | A4 servers CPU |
|---|---|---|---|---|
| 10,000 | **98%** / 14,143 | 45% | **39%** / 1,368 | 27% |
| 11,000 | - | - | **38%** / 1,188 | 31% |

![Database CPU, database transactions per second and ingest-server CPU against the request rate](figures/fig1_resources_vs_rate.png)

*Figure 5. Database CPU, database transactions per second and ingest-server CPU against the request rate.*

**Latency and capacity**

A3 throughput capacity is **10,000 req/s** while A4 throughput capacity is **11,000 req/s**.

| target req/s | A3 p50 / p95 / p99 (ms) | A4 p50 / p95 / p99 (ms) | 
|---|---|---|
| 10,000 | 45 / **274** / **424** | 47 / **132** / **276** |
| 11,000 | - | 77 / 137 / 449 |

![Latency p95 and p99 against the request rate](figures/fig2_latency_vs_rate.png)

*Figure 6. Latency p95 and p99 against the request rate.*

**Observation:**
- **Database no longer the limit:** at 10,000 req/s its CPU fell from 98% to 39% and its transactions by 90% (14,143 to 1,368); the servers fell from 45% to 27% CPU.
- **Capacity +10%:** from 10,000 to 11,000 req/s, and at 10,000 req/s p95 fell from 274 to 132 ms (-52%) and p99 from 424 to 276 ms (-35%). The 11,000 step also used 400 Tomcat threads instead of 200, so that gain is not credited to the cache alone.
- **Load generator is the next limit:** at 11,000 req/s no node was busy (database 38%, servers 29 to 37%, consumer 18%, RabbitMQ 52%), and the ALB's response time stayed under 20 ms while JMeter measured about 133 ms.
- **Server memory lower:** 556 against 643 MB at 10,000 req/s (-14%), probably because fewer database results are assembled (not isolated).

### 4.3 Endurance: 30 minutes at 250 req/s, 500 users

500 users at a fixed 250 req/s for 30 minutes (1,800 s measured after a 60 s warm-up); both runs passed every check.

| | A3 | A4 |
|---|---|---|
| total requests | 450,013 | 465,049 (warm-up included), 0 failed |
| p50 / p95 / p99 / max (ms) | 32 / 48 / 77 / 376 | 32 / 49 / 77 / 1,072 |
| database transactions/s (mean over the run) | 372.5 | **124.8 (-66.5%)** |
| database CPU | 19 to 21% | 20 to 21% |
| memory: database / servers (average of 4) / RabbitMQ / consumer (MB) | 1,064 / 465 / 680 / 412 | 1,344 / 474 / 690 / 401 |

**Observation:**
- **Database load down two thirds:** 372.5 to 124.8 transactions/s (-66.5%), with latency unchanged, as at 333 req/s.
- **No drift:** in every 5-minute block of the A4 run p95 stayed between 46 and 53 ms and p99 between 74 and 80 ms.
- **Database memory higher:** 1,225 to 1,494 MB against A3's 997 to 1,161 MB, most likely from the extra connections described in section 4.1, not the cache.

### 4.4 Backup and recovery
One manual backup ran on AWS; impact and recovery were tested locally (one laptop, PostgreSQL in Docker, a local folder in place of S3) in [four runs](../ski-database/backup/local-measurements/2026-12-13_laptop/impact/impact.md) of 50 users at 1,000 req/s for 240 s.

**Backup on AWS**

| | one manual backup |
|---|---|
| database | aggregates for about 3.8 million swipes |
| whole job | **21 s** |
| `pg_dump` / upload | 14.2 s / 2.9 s (**90.4 MiB**) |
| result | dump and manifest both in S3 |

**Impact under load (local)**

In runs 2 and 4, backups started at 60, 120 and 180 s. We compared these six intervals (14.3 s per condition) with the same intervals in runs 1 and 3.

| during the matched intervals | without backups | with backups |
|---|---:|---:|
| requests | 14,443 | 14,422 |
| throughput (req/s) | 1,013.3 | 1,011.7 |
| p50 / p95 / p99 (ms) | 1 / 7 / 13 | 1 / 8 / 15 |
| failed requests | 0 | 0 |

**Recovery and correctness (local)**

| | all six backups taken under load |
|---|---|
| restore checks | all passed |
| backup time | **2.2 to 2.8 s** each |
| fetch, start PostgreSQL, restore | **2.6 to 5.2 s** (without validation and reconnecting the application) |
| answers | stats for 22,876 skiers and all 10 leaderboards matched |

**Observation:**
- **Backup is cheap:** 21 s on the AWS node, 2.2 to 2.8 s locally.
- **No slowdown under load:** throughput differed by less than 0.2%, and p99 rose in one pair of runs (10 to 20 ms) and fell in the other (16 to 7 ms).
- **Day totals catch what samples miss:** after we changed the run count of a skier outside the sample, row counts and sampled answers still matched, but the day total showed 500,006 runs instead of 500,000.

## 5. Summary: key improvements

| | result |
|---|---|
| Optimization 1: Redis | a shared Redis result cache for `GET /skiers/{id}/stats` |
| Optimization 2: DB backup/recovery | A scheduled PostgreSQL backups to S3 every six hours |
| Throughput capacity | **10,000 to 11,000 req/s (+10%)** |
| Database load at 333 req/s | **487 to 144 transactions/s (-70.4%)** |
| Database load at 10,000 req/s | **CPU 98% to 39%, transactions/s 14,143 to 1,368 (-90%)** |
| Cache hit rate | **74.3%** |
| Latency at 10,000 req/s | **p95 274 to 132 ms (-52%), p99 424 to 276 ms (-35%)** |

# PART B

## 6. Architecture and Agent Behavior

### 6.1 Architecture overview
<img src="figures/partB_agent_architecture.png" alt="Part B agent architecture" width="75%">

*Figure 7. Part B agent architecture.*

### 6.2 Sync vs. async decision

**Decision.** Only accepting a request is synchronous. ski-server validates the WebSocket message, inserts a `concierge_job` row, publishes the job to the durable `concierge.jobs` queue and replies at once with a `queued` event carrying the job ID. Tools, retrieval and every model call then run asynchronously in the Python worker (Figure 7). The result returns to the server holding the connection on `concierge.results` (a slower poll of the job table is the fallback) and is pushed over the same WebSocket. A waiting question holds a connection and a wait-list entry, not a thread.

**Reasons:**
- **The model is slow and unpredictable.** A mock call takes about a second, a degraded one up to 15. Threads waiting for answers would starve the swipe and stats reads on the same Tomcat; the combined run (Section 8.5) shows the swipe path unaffected.
- **The queue absorbs bursts.** Each worker takes at most 8 jobs at a time, so a burst waits in the queue instead of hitting a model that limits and bills concurrent calls (the mock's 429s simulate this). The queue is bounded: 503 once 2,000 jobs are queued or 200 wait on one server, and a job past its 12-second deadline fails as soon as a worker takes it.
- **Answers survive disconnects.** The queue is durable and the answer is stored in the job row, so `GET /concierge/{jobId}` still returns it after a disconnect or after the server stops waiting at 15 seconds.

**Cost.** More parts to run (queue, worker, job table), one fallback poll of the job table per second per server, and queue wait in the reply time (p95 4.1 s in the tail-latency run). A slow answer can arrive after the server stops waiting, so the client gets a 504 with the job ID and must fetch it itself. We accept this to keep the model's problems away from the rest of the system.

### 6.3 Concierge request workflow

The question arrives at /ski-servlet/concierge-ws; ski-server creates a concierge_job row and publishes a durable concierge.jobs message (job, skier and conversation IDs, optional resort and day IDs, question). The Python aio-pika worker runs up to 8 jobs at once under a 12-second SLA counted from job creation. ConciergeAdapter validates the question and the server-owned conversation ID; the orchestrator validates the skier ID and optional resort ID (1–10), creates a per-job tool context and cache, and loads up to 6 recent history messages (skipped if history is unavailable or slower than 3 seconds). Section 6.4 describes the context budget.

In each round the agent calls the shared ResilientLlmClient. A text reply without tool calls is the answer; otherwise the Tool Registry validates each call, the round's calls run concurrently, and every result, including errors, goes back to the model under its tool-call ID, for at most 4 rounds and 6 tool calls per job (for example, "How did I rank at the resort today?" may need stats and the leaderboard). Scripted-model tests cover this flow; the AWS runs used the graded mock settings, which never request tool calls (Section 8.1). If the Gateway gives up, the model returns nothing usable or a limit is reached, the agent answers from the tool results so far (fetching the skier's stats once first if none succeeded and at least 0.5 seconds remain). Such answers are stored as done with degraded=true and a fallback_reason; with no facts the job fails with a machine-readable error.

The worker writes the finished job to its concierge_job row, the source of truth, and the server holding the WebSocket pushes it to the client. After 15 seconds without a result the server returns a 504 with the job ID; the answer can be read later with GET /concierge/{jobId}.

### 6.4 Context assembly and bounding

**Design.** The model has no memory between calls, so before every round the agent rebuilds the context from: the system message (fixed Concierge instructions plus the trusted skier ID and, when given, resort and day IDs, so the model never relies on identifiers in the question text), the loaded history (oldest first), the current question and tool traffic, and the three tool definitions (JSON schemas), which count toward the budget. For completed jobs only the question and final answer are saved.

| Context part | Limit and purpose | Guardrail |
|---|---|---|
| System message | Fixed Concierge instructions and trusted job context. | Never trimmed. |
| Tool definitions | 3 JSON schemas, included in every model request. | Count toward the context budget. |
| Conversation history | Up to 6 messages, 1,000 characters each; complete Q&A turns only. | Oldest complete turns are removed first if needed. |
| Current question | Up to 2,000 characters. | Never trimmed. |
| Model tool calls | Maximum 4 rounds and 6 calls per job. | Text limited to 1,000 characters per round. Arguments over 1,000 characters are replaced with a placeholder, and the call is rejected with an error result. |
| Tool results | Up to 2,000 characters each. | Older results are replaced with a placeholder if needed; latest-round results are protected. |
| Full request | Maximum 32,000 characters, including messages, tool calls, arguments, and tool definitions. | If trimming cannot bring it within budget, the agent returns a facts-only answer or fails with context_over_budget if no facts are available. |

**History and trimming.** Tool calls and results are not saved between jobs, so follow-ups call tools again for fresh data; within a job each round includes the earlier tool requests and results. Requests are measured in characters (the 32,000-character budget is roughly 8,000 English tokens). Before every model call fit() checks the size and, if over, removes the oldest history turns, then replaces older tool results with a placeholder; the system message, current question and latest tool results are never trimmed. If it still doesn't fit, the agent returns a facts-only answer, or fails with context_over_budget if there are no facts. A test that fills every limit peaks at 31,043 characters, so trimming is never needed within those limits.

### 6.5 Tools and retrieval

#### 6.5.1 Tool Registry and SkiTrak service tools

All tools go through a shared asynchronous ToolRegistry, which rejects unknown tools and malformed arguments and reports failures as typed errors (timeout, bad_args, rate_limited, server_error) with latency. Successful results are cached per job; errors are not. Separately, the agent rejects calls with arguments over 1,000 characters without executing them and returns an error result to the model. The stats and leaderboard tools use read-only GETs against the SkiTrak API, waiting up to 2 seconds per attempt (less if the job has less time left) and retrying under the policy in Section 7.1.

| Tool | Source and purpose | Trusted scope |
|---|---|---|
| get_skier_stats(skierID) | Stats API GET /skiers/{id}/stats: total runs/vertical, per-resort/day activity and favorite lift. | Always uses the asking skier; a model-supplied different skier id is replaced. |
| get_resort_leaderboard(resortID, dayID, top) | Leaderboard API GET /resorts/{id}/leaderboard: rank, vertical and runs for the top skiers. | Resort/day default to job values; validated ranges: resort 1–10, day 1–366, top 1–100. |
| search_resort_info(query, top_k) | RAG documents describing lifts, trails, opening hours and resort information. | Resort comes from the job; the model supplies only search text. |

#### 6.5.2 Resort Information Retrieval (RAG)

**Retrieval.** Vector search returns up to 20 similar documents, and name matching adds documents whose lift or trail names appear in the question (ignoring capitalization and punctuation). Results are deduplicated and name matches score higher. The model decides when to call the tool; the job's resort ID sets the scope.

**Results and startup checks.** At most 3 documents are returned (cut to 2,000 characters like every tool result), or a not-found result; database or embedding failures are reported as server errors. With PostgreSQL the worker checks at startup that pgvector is installed, the document table exists, the embedding column has 384 dimensions and lift_ids exists, and refuses to start otherwise (an empty table only warns).

### 6.6 End-of-day recap agent

The recap is a second agent in the same worker. The client sends `{"kind":"recap","skierID":…}` (optionally with a `dayID`) over the same WebSocket, it is queued like a question, and the worker routes it to the recap handler. A recap covers one skier and one day, so the flow is fixed and the model chooses no tools:

1. Fetch the skier's stats with `get_skier_stats`. A skier with no rides gets a "nothing to recap" reply; if the call fails, the job fails (no facts to report).
2. Pick the day: the requested one, or else the latest day with rides. If a full recap of that (skier, day) is already in `daily_recap`, return it without calling the model.
3. Build the facts from the stats. Season totals and the favorite lift come straight from the API; the day's runs, vertical and resorts, the days ridden and the best day are summed from the per-resort, per-day rows. The model never produces these numbers, so it cannot get them wrong.
4. Make one model call, without tools, for a short narrative and append it to the facts. If the model is unavailable, the facts alone are the answer, marked degraded (Section 7.1).
5. Save the recap once per (skier, day). A degraded recap can later be replaced by a full one, never the reverse.

The recap is outside the Part B load test; each run sends one recap after the load phase to check it end to end. Figure 8 shows one: `llmCalls` and `costUsd` are 0 because the recap was already stored and returned without a model call, and the text after the facts is the mock's canned narrative.

<img src="figures/recap_response.png" alt="Recap request and reply over the concierge WebSocket" width="75%">

*Figure 8. A recap request for skier 12345 and its reply.*

## 7. Resilience

The mock LLM is the least reliable dependency: under the degraded settings a call can hang for 15 seconds or return a 429. Every model call goes through one gateway, ResilientLlmClient, shared by the concierge and the recap agent; tool calls to ski-server use a separate client with the same retry policy.

### 7.1 Mechanisms

**Timeouts.** Model calls time out after 3 seconds, tool calls after 2, and each job has a 12-second deadline from creation that caps every per-call timeout. A healthy call takes about a second, so 3 seconds leaves room and cuts the 15-second tail; the cost is that the mock's normal 6-second tail (about 5% of calls) is also cut and retried.

**Retry with backoff.** Model and tool calls share one policy: timeouts, 5xx and 429 are transient, with at most three tries. After a timeout or 5xx the wait doubles from 0.2 to 2 seconds with ±50% jitter, so the eight jobs on a worker don't retry together; when a response carries Retry-After (the mock's 429s, ski-server's 429s and 503s) the client waits exactly that long. A retry that cannot finish before the job deadline is not started. A 400 from ski-server means wrong arguments, so the tool reports bad_args without retrying.

**Circuit breaker.** Each worker has one breaker in front of the model, shared by concierge and recap jobs. It opens when at least half of the last 20 calls failed (after at least 10), goes half-open after 5 seconds and lets one probe through: success closes it, failure reopens it. We use a failure rate because a 40% tail gives five failures in a row only about 1% of the time, so a consecutive-failure breaker would hardly ever trip. A 429 does not count: it only asks us to slow down and Retry-After handles it, whereas counting it would open the breaker during rate limiting and give users fallback answers from a model that works after a one-second wait.

**Fallback.** When the gateway gives up on the model (breaker open, retries used up or deadline close), the agent answers "stats only, no narrative" from the tool results it has: runs, vertical, favorite lift, the leaderboard and a few resort snippets, fetching the stats once more if it has none and time remains. The answer is marked degraded with a reason such as circuit_open, so the client can show it differently and we can count it. The recap agent falls back the same way and returns only the facts paragraph.

**Idempotency.** Retries and redelivered messages never write twice. Both tools are read-only GETs; a job's row moves from queued to running by a conditional update and the result is written only while it is queued or running, so a redelivered finished job is just acked; conversation turns are saved with ON CONFLICT on a unique (conversation, turn) key; daily recaps are upserted per (skier, day) and a repeat request returns the stored recap. In our tests four simultaneous deliveries of one job produce exactly one write, a redelivered finished job is acked without running, and duplicate or concurrent saves of a turn store it once.

### 7.2 Evidence under healthy and degraded models

We ran the same concierge load three times and changed only the mock's settings (healthy, tail latency, rate limit). Section 8.1 gives the setup and Section 8 the latency, queue depth and cost. Table 7.1 shows what the resilience mechanisms did in each run.

| Metric | Healthy | Tail latency | Rate limit |
|---|---|---|---|
| Questions answered | 100% | 99.7% | 100% |
| Degraded answers | 0% | 61.3% | 3.7% |
| Failed / client timeouts | 0 / 0 | 2 / 0 | 0 / 0 |
| Breaker open / half-open (time) | 0% / 0% | 29.3% / 10.7% | 0% / 0% |
| Model calls per question (retries) | 1.00 (0.05) | 0.38 (0.24) | 0.96 (0.45) |

*Table 7.1. Resilience outcomes under the three model conditions.*

**Healthy run.** The timeouts were already at work: the mock's default tail sends 5% of calls to 6 seconds, past the 3-second timeout, so about 32 attempts timed out in the window and 27 jobs needed a retry. Those jobs took a median of 4,190 ms (one timeout, one backoff, a second call), which sets the healthy p99. Every retry succeeded and about 5% of attempts failing kept the breaker closed.

**Tail-latency run.** This is the case the breaker was built for. With 40% of calls hanging for 15 seconds, each stuck call holds a worker slot for the full 3-second timeout and the queue builds. About 150 timed-out attempts pushed the failure rate over 50% and the breaker opened seven times, staying open for 29.3% of the run and half-open for another 10.7% (Figure 9). While open, jobs skipped the model and finished in a median of 15 ms, so each backlog cleared within seconds. No question reached the 20-second client timeout and the queue returned to zero after each burst. Table 7.2 breaks the outcomes down by reason.

| Fallback reason | Degraded | Failed | Total |
|---|---|---|---|
| Circuit open | 357 | 1 | 358 |
| Model timeout | 8 | 1 | 9 |
| Total | 365 | 2 | 367 |

*Table 7.2. Tail-latency run outcomes by reason. Failed jobs report llm_unavailable:\<reason\>, merged here with the degraded reasons.*

The two failed jobs had used 11.6 and 11.8 of their 12 seconds (after queue waits of 4.8 and 2.1 seconds) when the model gave up. Their first model call never succeeded, so no stats had been fetched, and less than the 0.5 seconds the fallback needs remained; with no facts, the worker marked them failed and the client got a 502 instead of an empty reply.

The breaker also took load off the model (0.38 calls per question instead of 1.0). Without it, timeouts and retries would cost each job about 2.8 seconds, so one worker would finish only about 2.8 jobs per second while 4 arrive and the queue would keep growing. The degraded share varies between runs with the same settings, from 61.3% here to 72.6% in a monitored rerun (61.7% in the combined run), because the slow calls are random and the breaker opens at different times.

**Rate-limit run.** 30% of model calls were rejected with a 429 and a one-second Retry-After. A 429 is not a breaker failure, so the breaker stayed closed (Figure A7) and the gateway waited and retried, about 0.45 times per question. A question degrades only if all three attempts fail, which happened to 22 questions (19 on rate limiting, 3 on timeouts); all 22 still got a facts-only answer and none failed. The worker does not log its waits, but two numbers show it followed Retry-After: about 255 attempts were rate-limited against about 567 successful ones (205 jobs needed 267 retries), and the shortest retried job took 1,816 ms against a median of 1,017 ms without a retry, i.e. one 1-second wait plus one normal call, whereas ignoring the header would use the 0.2-second base backoff and finish well under 1.8 seconds.

Across the three runs the queue always drained and no question timed out on the client; what the model's health changed was how fast answers came and how many had a narrative.

![Tail-latency run: breaker state and job outcomes over time](figures/fig6_breaker_jobs.png)

*Figure 9. Tail-latency run: breaker state (left) and done / degraded / failed jobs per 5 s (right).*

## 8. Measurement

### 8.1 Test setup

| setting | value |
|---|---|
| load generator | JMeter 5.6.3 on a laptop → AWS ALB → ski-server; latency includes the internet round trip |
| concierge load | 4 questions/s over 90 WebSocket connections, 180 s of sending (10 s ramp-up), 720 questions per run |
| measurement window | 150 s after a 30 s warm-up, 595 measured questions per run; worker logs cut to the same window with `analyze.py --since/--until` |
| agent | 1 worker process, 8 jobs at once (prefetch 8); 3 s per model attempt (tools: 2 s), at most 3 attempts |
| job SLA | 12 s from job creation, queue time included |
| healthy | mock defaults: 800 ms base latency + 0–400 ms jitter; 5% of calls take 6,000 ms |
| tail latency | `MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000` |
| rate limit | `MOCK_LLM_RATE_LIMIT_RATE=0.3` (HTTP 429 with `Retry-After: 1`) |
| combined | tail-latency settings + concurrent swipe load: 333 req/s, 1,000 threads, 70% GET stats / 30% POST swipe, 300 s steady state after a 60 s warm-up |

Each condition was run twice: Sections 8.2–8.4 use the first runs unless a table says otherwise, and the appendix screenshots come from the repeats with the CPU / memory monitor on. The graded mock never requests tool calls, so each question needed at most one successful model call (the multi-round tool path is covered by scripted-model tests). Queue depth is the worker's 2 s sample of `concierge.jobs` (in the combined run, the server's status poll). Attempt counts are approximate (cumulative counters at the window edges); job counts and reasons are exact.

### 8.2 Healthy model baseline

Table 8.2. Concierge under the three model conditions. Latency is queue wait + agent run time per job; rate-limit throughput is from the monitored rerun. Degraded is the share of all 595 measured questions (summary.json reports 61.6% for tail latency because it divides by answered jobs).

| metric | healthy | tail latency | rate limit |
|---|---|---|---|
| latency p50 / p95 / p99 (ms) | 1,023 / 1,529 / 4,370 | 1,405 / **7,541** / **10,732** | 1,217 / **4,156** / 5,251 |
| throughput (questions/s) | 3.97 | 3.97 | 3.97 |
| failed jobs | 0 | 2 | 0 |
| error rate (%) | 0.0 | 0.3 | 0.0 |
| degraded (% of questions) | 0.0 | **61.3** | **3.7** |
| breaker open time (%) | 0 | **29.3** | 0 |
| queue depth max | 3 | **34** | 11 |
| cost per 1K (\$) | 0.815 | **0.312** | 0.785 |

**Observation:**
- All 595 questions were answered by the model; none were degraded or failed. The p50 of 1,023 ms is essentially the mock's generation time (800–1,200 ms), and the queue stayed nearly empty (max 3) (Figures 10 and 11), so 8 concurrent jobs are enough for 4 questions/s.
- The p99 of 4,370 ms comes from the mock's default tail: 5% of calls take 6 s, time out at 3 s and succeed on a retry (Section 7.2).

![Client latency over time: healthy, tail latency, rate limit](figures/fig4_latency_3panel.png)

*Figure 10. Concierge client latency (JMeter, p50 and p95 per 5 s) over the measured window, runs used in Table 8.2; left to right: healthy, tail latency, rate limit.*

![Queue depth over time: healthy, tail latency, rate limit](figures/fig5_queue_depth_3panel.png)

*Figure 11. Messages waiting in `concierge.jobs` over the measured window, runs used in Table 8.2, in the same order as Figure 10.*

The charts plot one sample per 5 s bucket, so their peaks (6 for rate limit, 29 for tail latency) are lower than the queue depth maximum in Table 8.2 (11 and 34), which is taken over every raw 2 s sample.

### 8.3 Degraded model: tail latency

**Observation:**
- **Timeouts cap latency.** 40% of model calls take 15 s, but each attempt is cut at 3 s and each job at the 12 s SLA. p95 rises from 1,529 to 7,541 ms, but p99 (10,732 ms) and the maximum (11,826 ms) stay under 12 s, well below the 15 s tail (Figure 10).
- **Most answers come from the fallback.** The breaker was open 29.3% of the time, 61.3% of questions got a facts-only answer, and only 2 of 595 failed (Figure 9; reasons in Section 7.2).
- **The queue stays bounded.** Depth peaked at 34 (median 0) versus 3 when healthy (Figure 11): fast fallback answers free the 8 job slots, so the backlog doesn't keep growing.

### 8.4 Degraded model: rate limiting

**Observation:**
- **Retries add latency.** 30% of calls get a 429, each adding a 1 s `Retry-After` wait, so p95 rises from 1,529 to 4,156 ms and p99 to 5,251 ms (Figure 10). Retries absorb most 429s and the breaker never opens, so only 3.7% of questions degrade, versus 61.3% under tail latency (Section 7.2).
- **The queue drains.** Depth peaked at 11 (versus 3 when healthy) and stayed near zero most of the time (Figure 11).

### 8.5 Combined run: swipe pipeline isolation

The concierge ran on the tail-latency model while the Part A swipe load ran at 333 req/s. The concierge's measured window (01:53:19–01:55:49 UTC) lies inside the swipe steady state (01:52:21–01:57:21 UTC), and both JMeter outputs ran interleaved (Figure A8).

| metric | swipe-only baseline (3 runs) | combined |
|---|---|---|
| POST swipe p50 / p95 / p99 (ms) | 35–36 / 65–68 / 82–89 | 34 / **60** / 80 |
| all requests p95 (ms) | 65–68 | 60 |
| errors (%) | 0 | **0** |
| throughput (req/s) | 332.8 | 332.8 |
| swipe queue depth max | 0 | 0 |
| consumer lag p95 (ms) | 5 | 5 |

On the concierge side: 61.7% of questions degraded, 1 failed, job latency (created to finished) had a p95 of 7,199 ms against 7,541 ms alone, the queue peaked at 25, and cost was \$0.311 per 1K questions.

**Conclusion:** the swipe pipeline was unaffected: throughput held with 0 errors, every accepted swipe reached PostgreSQL (Figure A9) and latency matched or slightly beat the baseline. A question only creates a job row and a queue message, and only the separate worker calls the slow model, so the async boundary isolates the swipe path. Caveats: the swipe figures cover the full 300 s steady state, of which 150 s overlap the concierge window, and the baselines ran on different instances before a cluster restart, so small differences are within noise.

### 8.6 Cost model

Cost follows the billed model calls: 595 in the healthy run (\$0.815 per 1K), 573 under rate limiting (\$0.785) and 228 under tail latency (\$0.312; \$0.311 combined). Failed attempts (429s, timeouts) return no usage and aren't billed here, though a real provider may bill timeouts. The fallback lowers cost because no model is called while the breaker is open, so lower cost means less narrative, not more efficiency (61.3% of tail-latency questions got a facts-only answer). **Caching estimate (not measured):** at \$0.000815 per call, a response cache answering 30% of questions would cut cost to about \$0.571 per 1K, and 50% to about \$0.408 (free hits, same mix).

## 9. Tradeoff analysis and scaling discussion

### 9.1 Tradeoff analysis

- Caching. The agent caches tool results only within a job, and the APIs behind the tools have their own short caches (stats 30 s in Redis, leaderboard 1 s), so answers can lag the latest swipes by about 30 s. Without a response cache, repeated questions pay the full model cost. A cross-request cache would cut cost to about $0.571 per 1K at a 30% hit rate (Section 8.6), but answers could go stale, so it needs a short TTL and a key covering skier, resort, day, normalized question and conversation.

- Retrieval. Hybrid retrieval finds lift and trail names in the question even when the embedding misses them, and still matches paraphrases; narrowing 20 candidates to at most 3 documents keeps it a small, predictable part of the context. The cost is more to maintain than a keyword index (an embedding model, pgvector, startup checks) and lower recall for questions spanning many lifts or trails.

- Context size. Fixed per-part limits keep the worst case (31,043 characters) under the 32,000-character budget, and rebuilding the context every round keeps each round self-contained and safe to retry. In exchange, long history or tool results are cut even when the rest is small, and earlier tool traffic is resent every round, so tokens and cost grow with the rounds. Our load tests made at most one model call per question (Section 8.1), so these limits and the per-job tool cache would matter more with tool calls enabled.

- Timeouts and the time budget. A 3 s model timeout cuts the 15 s tail and lets the breaker see failures quickly, but it also cuts the mock's ordinary 6 s tail: even the healthy run retried about 5% of its calls, raising p99 to 4.4 s. A longer timeout would avoid those retries but hold worker slots longer and detect a slow model later. Because the 12 s deadline counts from job creation, queue time comes out of the model's budget: the tail-latency run's two failed jobs had waited 2–5 s in the queue and had no time left for the fallback stats fetch. Reserving that time up front would turn such failures into facts-only answers, at the cost of a slightly shorter model budget.

- Recap storing and reuse. The recap is a fixed flow with one model call, stored once per skier and day, so its cost and latency are predictable and a repeat is free. But a stored full recap is never recomputed: if the skier rides again that day it keeps the earlier numbers. Recomputing when the stats change, or generating recaps after the day closes, would fix this at the cost of more model calls or a later recap.

### 9.2 Scaling discussion

The target is 50,000 concurrent concierge users. We did not run at that scale, so this section estimates from the measured runs, assuming each skier asks about 15 questions over a 7-hour day, with peaks at lunch and at the end of the day, and uses Little's law, L = λ × W:

- **λ, question rate:** questions arriving per second. On average 50,000 users × 15 questions / 25,200 s ≈ 30 questions/s; each peak multiplies this.
- **W, job time:** from job creation to the final reply, about 1.05 s in the healthy run (Section 8.2).
- **L, jobs in flight:** questions being handled at the same moment, L = λ × 1.05 s.
- **Workers** (not part of Little's law): L / 4. One worker (up to 8 jobs at once) handled 4 questions/s with about half its capacity in use, so we plan for about 4 jobs in flight per worker.

| scenario | λ: questions/s | W: job time (s) | L = λ × W: jobs in flight | workers = L / 4 |
|---|---|---|---|---|
| average | 30 | 1.05 | ~32 | ~8 |
| lunch peak (3×) | 90 | 1.05 | ~95 | ~24 |
| end-of-day peak (5×) | 150 | 1.05 | ~158 | ~40 |
| short burst, about a minute (10×) | 300 | 1.05 | ~315 | ~79, or absorbed in part by the queue |

These numbers assume one model call per question, as in our runs; with tool rounds a job takes longer and makes up to 4 calls, so they are a lower bound. What we would change:

- **More server nodes behind the ALB.** 50,000 users means 50,000 open WebSockets (we tested 90). Each server finds results for its own connections in the job table, so servers can be added to the target group without code changes, for example in an Auto Scaling group following active connections. Four servers would hold 12,500 connections each, above Tomcat's default limit of 8,192, so the limit must be raised and tested or more servers added.
- **Autoscaled workers with a tested job limit.** Workers are stateless consumers of one queue, so they can be added without code changes and scaled on queue depth or wait. The jobs per worker should come from a sweep (for example 1, 4, 8, 16), not the default 8.
- **A model rate limit shared by all workers.** At the end-of-day peak the model receives about 150 calls/s, and a provider's quota covers the whole account. Each worker's breaker sees only its own calls and reacts after failures, so with about 40 workers nothing keeps the total under the quota and all workers retry together once it is exceeded. We would add a shared limiter (for example a token bucket in Redis) capping total calls per second. The breaker and fallback matter more here: without them each job would take about 2.8 s and the jobs in flight at the end-of-day peak would reach about 420.
- **Offline recap generation after closing.** If all 50,000 recaps were requested on demand in the last hour they would add about 14 jobs/s to the end-of-day peak; generating them in a batch after closing moves that load out of the peak, and the recap code already accepts a given day and stores each recap once.
- **Job-table and history expiry.** Job rows and conversation history grow by about two million rows a day (one job row and two messages per question) and need expiry or partitioning.
- **A response cache for shared questions.** At 750,000 questions a day and \$0.815 per 1K, questions cost about \$610 a day, plus about \$33 for 50,000 recaps (\$0.000666 each). A cache in the existing Redis, checked before the model call, could answer single-turn questions that do not depend on the skier (such as lift hours) with a TTL of a few minutes. The saving depends on how many questions are of this kind, which we did not measure; each 10% answered from the cache saves about \$61 a day.

<div style="page-break-before: always;"></div>

# Appendix

Folder names for each run are listed in ski-client/jmeter/results/.

<img src="figures/concierge_healthy_test_screenshot_1.png" alt="Healthy monitored rerun: JMeter output and summary" width="50%">

*Figure A1. Healthy monitored rerun: JMeter output and summary, outcomes and time from sending a question to its final reply.*

<img src="figures/concierge_healthy_test_screenshot_2.png" alt="Healthy monitored rerun: post-load checks and resource summary" width="50%">

*Figure A2. Healthy monitored rerun: post-load two-turn and recap checks, and CPU / memory summary.*

<img src="figures/concierge_slow_test_screenshot_1.png" alt="Tail-latency monitored rerun: JMeter output and summary" width="50%">

*Figure A3. Tail-latency monitored rerun: JMeter output and summary, outcomes and time from sending a question to its final reply (72.6% degraded here against 61.3% in Table 8.2).*

<img src="figures/concierge_slow_test_screenshot_2.png" alt="Tail-latency monitored rerun: facts-only fallback answer and resource summary" width="50%">

*Figure A4. Tail-latency monitored rerun: a facts-only fallback answer from the post-load checks ("no model text"), and CPU / memory summary.*

<img src="figures/concierge_limited_test_screenshot_1.png" alt="Rate-limit monitored rerun: JMeter output and summary" width="50%">

*Figure A5. Rate-limit monitored rerun: JMeter output and summary, outcomes and time from sending a question to its final reply.*

<img src="figures/concierge_limited_test_screenshot_2.png" alt="Rate-limit monitored rerun: post-load checks and resource summary" width="50%">

*Figure A6. Rate-limit monitored rerun: post-load two-turn and recap checks, and CPU / memory summary.*

<img src="figures/concierge_limited_circuit_breaker.png" alt="Rate-limit run: breaker state over time" width="50%">

*Figure A7. Rate-limit run used in Table 8.2: breaker state over time, closed throughout.*

<img src="figures/a4_baseline_concierge_slow_test_screenshot_1.png" alt="Combined run: swipe and concierge JMeter output running at the same time" width="50%">

*Figure A8. Combined run: the swipe load (333 req/s) and the concierge tail-latency run started 90 s later, with both JMeter outputs interleaved.*

<img src="figures/a4_baseline_concierge_slow_test_screenshot_2.png" alt="Swipe pipeline during the combined run: JMeter summary and checks" width="50%">

*Figure A9. Combined run: swipe load steady-state JMeter statistics (GET stats and POST swipe), checks and resource summary.*
