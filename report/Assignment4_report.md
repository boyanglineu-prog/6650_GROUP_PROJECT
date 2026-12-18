# Assignment 4 Report

Team: Ya Ji, Boyang Li, Xingchen Liu, Hewen Shen
Repository: https://github.com/boyanglineu-prog/6650_GROUP_PROJECT 

# PART A

## 1. Key improvements.

| requirement | result (section) |
|---|---|
| Baseline | the Assignment 3 pipeline: ALB, 4 Tomcat nodes, RabbitMQ, consumer with write-behind, PostgreSQL |
| Optimization 1: Redis | a shared Redis result cache for `GET /skiers/{id}/stats`, with stampede protection and a circuit breaker |
| Optimization 2: S3 DB backup/recovery |  |
| Throughput capacity | **10,000 to 11,000 req/s (+10%)** |
| Database load at 333 req/s | **487 to 144 transactions/s (-70.4%), stats cache hit rate 74.3%** |
| Database load at 10,000 req/s | **CPU 98% to 39%, transactions/s 14,143 to 1,368 (-90%), server CPU 45% to 27%** |
| Latency at 333 req/s | unchanged: p95 64.7 to 67.0 ms, p99 86.0 to 86.3 ms |
| Latency at 10,000 req/s | **p95 274 to 132 ms (-52%), p99 424 to 276 ms (-35%)** |
| Endurance (30 min at 250 req/s) | p50 / p95 / p99 32 / 49 / 77 ms against A3's 32 / 48 / 77; database transactions **372 to 125 per second (-66%)**; no drift, queue empty, 0 errors|
| Correctness | **0 errors, every accepted swipe stored in PostgreSQL** |

## 2. Architecture selection

### 2.1 The candidate architecture
Contributor: Boyang Li

```
JMeter (laptop) --> ALB (HTTP, sticky cookie, idle timeout 120 s)
                      --> 4 x Tomcat servers (t3.small) GET stats / POST swipe / WebSocket leaderboard
                            --> RabbitMQ (t3.small, Docker): one durable queue per resort, dead-letter queue
                                  --> consumer (t3.small): 10 workers, DbWriter pool (write-behind)
                                        --> PostgreSQL 16 (t3.medium, Docker): aggregate tables + materialized views
```

* The servers acknowledge a swipe once it is in the queue. 
* The consumer updates the in-memory leaderboard, buffers the swipe, acknowledges the message, and writes to PostgreSQL in batches of 500 swipes or 100 ms (write-behind). 
* Reads (`GET /skiers/{id}/stats`) go to PostgreSQL through a read pool of 5 connections per server with a circuit breaker and a rate limiter.

### 2.2 Selection criteria

We compared the members' Assignment 3 implementations on their key specs: correctness checks (no failed request, every read matches the starting data, every accepted swipe stored in PostgreSQL), capacity from the step test (the highest rate that kept up: at least 95% of the target, at most 1% errors, p99 under 1 s), latency at the assignment's baseline load (333 req/s, 1,000 users), and the node that saturates first.

**Comparison of implementations.**

| member | correctness checks | capacity (req/s) | p95 at 333 req/s | bottleneck | notes |
|---|---|---|---|---|---|
| member 1 (selected) | pass | ~10,000 | 65 ms | database (98% CPU) | cache-friendly read path, queue-based writes |
| member 2 | TBD | TBD | TBD | TBD | |
| member 3 | TBD | TBD | TBD | TBD | |
| member 4 | TBD | TBD | TBD | TBD | |

**Why this architecture suits Optimization.**

- **One identified bottleneck.** The step test shows the database as the first node to saturate (98% CPU and 14,143 transactions/s at 10,000 req/s) while the servers (45%), RabbitMQ (about 51%) and the consumer (queue always empty) have room. A single node to relieve makes the effect of an optimization easy to measure.
- **Reads are the load on that node.** Every `GET /skiers/{id}/stats` runs two queries on PostgreSQL, and reads are 70% of the test traffic, so database load grows in a straight line with the request rate (487 transactions/s at 333 req/s). The answer is small (about 1 KB) and the same skiers ask again and again, so it is a good cache candidate.
- **The write path is already decoupled.** Swipes are acknowledged once queued in RabbitMQ and written to PostgreSQL in batches (write-behind), so they do not load the database in step with the request rate. An optimization of the read path therefore does not touch the write path or the API.
- **Roles are separate and settings are not constants.** Servers, broker, consumer, database and (now) cache are separate nodes with their own settings (pool sizes, TTLs, timeouts), so a change is local and can be switched off (`STATS_CACHE_TTL_MS=0`) to give a clean before/after comparison.
- **Correctness is already checked.** The JMeter checks prove no wrong answer and no lost swipe, so any optimization is verified by the same checks.

### 2.3 Optimizations already included

The selected design already has these Assignment 3 optimizations, so the A4 optimizations in sections 3 and 4 are added on top of them.

**Server**
- **Connection pool:** a read pool of 5 PostgreSQL connections per server, and a pool of RabbitMQ channels for publishing.
- **Circuit breaker on database reads:** with the database down, a request fails in about 1 ms (503) instead of waiting 2 s.
- **Rate limits** on the stats and metrics endpoints.
- **In-memory cache** (per server) for the leaderboard (1 s) and the active-skier list (5 s).

**Consumer**
- **Write-behind:** the swipe is acknowledged after the in-memory update and written to PostgreSQL later.
- **Batches to the database:** 500 swipes or 100 ms, whichever comes first.
- **Idempotent writes:** a `processed_event` table, so a redelivered message is written once.
- **Dead-letter queue** for messages that cannot be processed.
- **Circuit breaker** on the database writer, with retries and backoff.

**Database**
- **Batches merged by key before the write:** 20 swipes of one skier on one day become one update.
- **Secondary index** on `skier_day (skier_id)`: skier stats 41 to 1.8 ms.
- **Leaderboard index** `(resort_id, day_id, vertical DESC)`: leaderboard 22 to 1.5 ms.
- **Materialized views** for the analytics queries.

## 3. Optimization 1: A shared Redis cache for skier stats

## 3.1 What and why

`GET /skiers/{id}/stats` runs two queries on PostgreSQL on every request. Reads are 70% of the test traffic and the step test shows the database saturating first, so the stats answer is the best thing to cache: the same skiers ask again and again, and an answer is small (about 1 KB).

## 3.2 How

- **Cache keyed by skier id** holds the whole assembled JSON answer, so a hit saves both queries and the Java aggregation. An unknown skier (404) is not cached.
- **Shared in Redis, not per server.** One Redis node holds one copy for all four servers; a per-server cache would load each key up to four times per TTL and lose its content at every restart.
- **Stampede protection (`SingleFlight`).** Concurrent requests for the same missing key wait for the first one's query (40 concurrent misses ran 1 query).
- **Redis cannot make a request worse.** 200 ms timeouts, a pool of 16 connections per server and a circuit breaker; any Redis problem counts as a miss and the database answers.
- **TTL is a setting** (`STATS_CACHE_TTL_MS`, 0 = off); the measured runs use 30 s.
- **Checked:** `RedisCacheCheck` (25 checks) and `CacheTtlCheck` (9 checks) run without a live Redis; on AWS the runs had 0 wrong answers in about 84,000 reads each.

## 3.3 Tradeoffs

| tradeoff | cost | how it is limited |
|---|---|---|
| Staleness | a skier's stats can lag the database by up to the TTL (30 s), on top of the write lag | the TTL is a setting; the table below shows that the hit rate gains little beyond 30 s |
| One more node and failure point | Redis must be deployed, secured (port 6379 only to the ingest nodes) and monitored | it is only a cache: its failure means slower reads, not errors (breaker + fallback to the database) |
| A network hop on every read | about 0.2 to 1 ms per cache read, against microseconds for a local map | a hit still avoids two queries; in the step test the hit path had no visible cost |
| Memory | about 33 MB for the 22,876 skiers in the test | Redis limited to 512 MB with LRU eviction |
| Not tested | the staleness itself: the test's writes never touch the day and skiers that its reads use, so a stale answer cannot show up as a wrong answer | stated here so the 30 s is not read as "proved harmless"; correctness of fresh data after a swipe is covered by the Assignment 3 read-your-writes test, not repeated |

**The TTL trades freshness for hit rate.** Simulated from the request order of the test (stats reads only):

| total requests/s | 1 s | 5 s | 30 s | 60 s | 300 s |
|---|---|---|---|---|---|
| 333 | 22% | 52% | 73% | 77% | 79% |
| 1,000 | 43% | 68% | 79% | 81% | 83% |
| 4,000 | 66% | 78% | 84% | 85% | 85% |

The measured hit rate with a 30 s TTL was 74.3% at 333 req/s (31,303 hits and 10,838 misses on one server over two runs), matching the simulation (73%), and about 72% at 250 req/s in the 30-minute run (58,858 hits and 22,765 misses on one server). Counted over all A4 runs up to the second step test it was about 86% (about 1.15 million hits and 190,000 misses per server). The ceiling of about 85% is a property of the test: it asks about 22,876 distinct skiers over and over, so a larger population would show a lower hit rate.

## 4. S3 backup and recovery
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)

## 5. Test Results

### 5.1 Baseline test: 333 req/s, 1,000 users
Steady state after the 60 s warm-up, 5 minutes. All runs passed every check (0 failed requests, 0 wrong answers, 0 rate-limited, nothing dead-lettered, every accepted swipe stored).

| | A3 baseline | A4 baseline | change |
|---|---|---|---|
| stats cache hit rate | no cache | **74.3%** | - |
| database transactions/s | 487 | **144** | **-70.4%** |
| database CPU, average | 19.5% | **16.3%** | **-3.2 points (-16%)** |
| p50 (ms) | 35 | 36 | - |
| p95 (ms) | 65 | 67 | - |
| p99 (ms) | 86 | 86 | - |

![Database transactions per second and CPU at 333 req/s, run 1 of each version](figures/fig3_baseline_db_timeseries.png)

*Figure 1. Database transactions per second and CPU at 333 req/s, run 1 of each version.*


**Observation:** 
- At this rate the optimization removes 70% of the database transactions but does not change latency: the response time is dominated by the round trip from the laptop through the ALB (p50 about 36 ms), and a cache hit saves a database query of about 1 ms. 


### 5.2 Step tests: 1,000 - 11,000 req/s, 1,000/1,500 users
Six steps for A3 (1,000 to 10,000 req/s) and seven for A4 (1,000 to 11,000 req/s), each with a 30 s ramp-up, a 60 s warm-up and 180 s measured. A3 used 1,000 users at every step; A4 used 1,000 users up to 8,000 req/s and 1,500 from 10,000 req/s, with 200 Tomcat threads per node (400 at the 11,000 step). A step "kept up" if it achieved at least 95% of its target with at most 1% errors and p99 under 1 s. All steps passed every check (0 failed requests, 0 wrong answers, 0 rate-limited, nothing dead-lettered, every accepted swipe stored).

#### 5.2.1 Resource usage:

| target req/s| A3 DB CPU / tx/s | A3 servers CPU | A4 DB CPU / tx/s | A4 servers CPU |
|---|---|---|---|---|
| 1,000 |27% / 1,419 | 9% | 20% / 315 | 6% |
| 2,000 | 39% / 2,826 | 16% | 25% / 528 | 8% |
| 4,000 | 56% / 5,620 | 25% | 30% / 878 | 14% |
| 6,000 | 69% / 8,420 | 31% | 35% / 1,172 | 19% |
| 8,000 | 86% / 11,226 | 37% | 38% / 1,560 | 25% |
| 10,000 | **98%** / 14,143 | 45% | **39%** / 1,368 | 27% |
| 11,000 | - | - | **38%** / 1,188 | 31% |

*Steps 1,000 to 8,000 of A4 ran with 1,000 users and 200 threads per node; 10,000 with 1,500 users and 200 threads; 11,000 with 1,500 users and 400 threads. A3 ran every step with 1,000 users.*

![Database CPU, database transactions per second and ingest-server CPU against the request rate](figures/fig1_resources_vs_rate.png)

*Figure 2. Resource use against the target rate. In A3 the database CPU rises in a straight line and saturates at 10,000 req/s; in A4 it flattens near 40% (the star is the maxThreads 400 run).*

**Observation:**
- **A3's limit was the database:** CPU 27% to 98% from 1,000 to 10,000 req/s, while the second busiest node (RabbitMQ) was at 62%.
- **The cache removes the database as the bottleneck:** at 10,000 req/s the database handles **90% fewer** transactions (14,143 to 1,368) and runs at 39% CPU instead of 98% (-60%); the ingest servers fall from 45% to 27% because they no longer assemble as many answers.
- **At the highest step no node was busy:** at 11,000 req/s the database was at 38%, the servers at 29 to 37%, the consumer at 18% and RabbitMQ at 52%, with an empty queue. The limit is most likely the load generator (one laptop): the ALB's own response time stayed under 20 ms while JMeter measured about 133 ms.

#### 5.2.2 Latency and capacity
A3 throughput capacity is **10,000 req/s** while A4 throughput capacity is **11,000 req/s**.

| target req/s | A3 p50 / p95 / p99 (ms) | A4 p50 / p95 / p99 (ms) | 
|---|---|---|
| 1,000 | 31 / 47 / 79 | 32 / 50 / 86 |
| 2,000 | 31 / 45 / 270 | 33 / 59 / 123 |
| 4,000 | 33 / 50 / 128 | 35 / 78 / 174 |
| 6,000 | 35 / 57 / 222 | 36 / 69 / 132 |
| 8,000 | 37 / 71 / 293 | 39 / 94 / 151 |
| 10,000 | 45 / **274** / **424** | 47 / **132** / **276** |
| 11,000 | - | 77 / 137 / 449 |

![Latency p95 and p99 against the request rate](figures/fig2_latency_vs_rate.png)

*Figure 3. Latency against the target rate. The star is the maxThreads 400 run at 11,000 req/s.*

**Observation:**
- **Capacity rose from 10,000 to 11,000 req/s (+10%):** the highest step that kept up with all checks passed. The 11,000 step ran with the larger thread pool (footnote above), so the gain is not attributed to the cache alone.
- **Latency fell at the step both versions ran:** at 10,000 req/s the p95 went from 274 to 132 ms (-52%) and p99 from 424 to 276 ms (-35%) at the same throughput.

### 5.3 Endurance: 30 minutes at 250 req/s, 500 users

500 users at a fixed 250 req/s for 30 minutes (1,800 s measured after a 60 s ramp-up and a 60 s warm-up, about 450,000 requests). Both runs passed every check (0 failed requests, 0 wrong answers, 0 rate-limited, nothing dead-lettered, every accepted swipe stored; A4: 139,353 swipes accepted and stored).

| | A3 | A4 |
|---|---|---|
| requests | 450,013 | 465,049 (warm-up included), 0 failed |
| all requests p50 / p95 / p99 / max (ms) | 32 / 48 / 77 / 376 | 32 / 49 / 77 / 1,072 |
| stats p50 / p95 / p99 (ms) | 33 / 48 / 77 | 32 / 50 / 77 |
| swipes p50 / p95 / p99 (ms) | 32 / 46 / 75 | 31 / 47 / 76 |
| database transactions/s (mean of the six blocks) | 372.5 | **124.8 (-66.5%)** |
| database CPU | 19 to 21% | 20 to 21% |
| consumer CPU / lag p95 / queue depth | 3 to 4% / 5 ms / 0 | 3 to 6% / 5 ms / 0 |
| stats cache hit rate | no cache | about 72%, Redis errors 0, breaker closed |

Per 5-minute block (A4, measured period only):

| minutes | p50 | p95 | p99 | database tx/s | database memory (MB) |
|---|---|---|---|---|---|
| 1 to 5 | 33 | 49 | 76 | 123 | 1,225 |
| 6 to 10 | 32 | 51 | 78 | 125 | 1,321 |
| 11 to 15 | 32 | 49 | 77 | 124 | 1,397 |
| 16 to 20 | 32 | 49 | 76 | 126 | 1,492 |
| 21 to 25 | 33 | 53 | 80 | 127 | 1,494 |
| 26 to 30 | 32 | 46 | 74 | 124 | 1,451 |

**Observation:**
- **No drift:** p95 stays between 46 and 53 ms and p99 between 74 and 80 ms in every block (A3: 47 to 49 and 75 to 79), the queue stays empty and the consumer lag stays at 5 ms.
- **The cache lowers the database transactions by two thirds** (372.5 to 124.8 per second, -66.5%) without changing latency, as at 333 req/s.
- **One slow request is not a trend:** one request took 1,072 ms (A3's slowest was 376 ms) in the 21 to 25 minute block; it did not move that block's p99 (80 ms), and one request in 465,000 is not a trend, so the report does not claim a better maximum.
- **Database memory:** 1,225 to 1,494 MB, then 1,451 MB, starts higher than A3's (997 to 1,161 MB) because the A4 database holds the data of all the earlier runs; it stayed within 1.5 GB on a 4 GB node.

### 5.4 S3 backup and recovery
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)
(by LXC)

# PART B
