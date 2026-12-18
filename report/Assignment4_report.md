# Assignment 4 Report

Team: Boyang Li, Xingchen Liu, Hewen Shen, Ya Ji\
Repository: https://github.com/boyanglineu-prog/6650_GROUP_PROJECT 

# PART A

## 1. Key improvements

| requirement | result (section) |
|---|---|
| Baseline | the Assignment 3 pipeline: ALB, 4 Tomcat nodes, RabbitMQ, consumer with write-behind, PostgreSQL |
| Optimization 1: Redis | a shared Redis result cache for `GET /skiers/{id}/stats`, with stampede protection and a circuit breaker |
| Optimization 2: S3 DB backup/recovery | A timer schedules PostgreSQL backups to S3 every six hours, and a separate restore check verifies the archive and the data (sections 4 and 5.4). |
| Throughput capacity | **10,000 to 11,000 req/s (+10%)** |
| Database load at 333 req/s | **487 to 144 transactions/s (-70.4%), stats cache hit rate 74.3%** |
| Database load at 10,000 req/s | **CPU 98% to 39%, transactions/s 14,143 to 1,368 (-90%), server CPU 45% to 27%** |
| Latency at 333 req/s | unchanged: p95 64.7 to 67.0 ms, p99 86.0 to 86.3 ms |
| Latency at 10,000 req/s | **p95 274 to 132 ms (-52%), p99 424 to 276 ms (-35%)** |
| Endurance (30 min at 250 req/s) | p50 / p95 / p99 32 / 49 / 77 ms against A3's 32 / 48 / 77; database transactions **372 to 125 per second (-66%)**; no drift, queue empty, 0 errors|
| Memory | no extra memory on the application nodes: servers 515 to 496 MB at 333 req/s and **643 to 556 MB at 10,000 req/s (-14%)**; the database's memory follows the stored data (section 5.2) |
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

We compared the members' Assignment 3 implementations on their key specs: correctness checks (no failed request, every accepted swipe stored in the database and, where reads were tested, every read matching the starting data), capacity (the highest throughput each member measured with their own Assignment 3 test setup), p95 latency (at the assignment's baseline load of 333 req/s where measured, otherwise at the rate noted in the table), and the node that saturates first.

**Comparison of implementations.**

| member | correctness checks | capacity (req/s) | p95 at 333 req/s | bottleneck | notes                                                                                  |
|---|---|--|--|---|----------------------------------------------------------------------------------------|
| member 1 (selected) | pass | ~10,000 | 65 ms | database (98% CPU) | cache-friendly read path, queue-based writes                                           |
| member 2 | pass | ~6,200 | ≤9 ms (measured at 3,600 req/s) | consumer DynamoDB writes | pre-aggregated key-lookup reads, queue-based batched write-behind, on-demand DynamoDB  |
| member 3 | pass (1M swipes) | ~3,107 (POST only, observed) | 30.8 ms (measured at ~3,107 POST/s) | limit not reached (RabbitMQ 83.5% CPU) | batched writes to RDS PostgreSQL, consumer ACK after commit |
| member 4 | pass (1M swipes) | ~8,501 | 118 ms (measured at ~8,501 POST/s) | RabbitMQ host (96.8% CPU); PostgreSQL disk I/O in the 30-min run | consumer batch-writes to PostgreSQL, ACKs after commit; shared Redis stats cache |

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

### 3.1 Design: caching skier stats in Redis

Every `GET /skiers/{id}/stats` ran two queries on PostgreSQL. Reads are 70% of the test traffic and the database saturates first, so the small (about 1 KB), often repeated stats answer is the best thing to cache.

- **Redis cache keyed by skier id** holds the whole JSON answer, shared by all four servers (one copy, survives Tomcat restarts). Unknown skiers (404) are not cached.
- **Stampede protection (`SingleFlight`):** concurrent misses for one key run one query.
- **Redis cannot make a request worse:** 200 ms timeouts, a circuit breaker, and any Redis problem falls back to the database.
- **TTL 30 s**, a setting (`STATS_CACHE_TTL_MS`, 0 = off).

### 3.2 Tradeoffs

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

## 4. Optimization 2: Scheduled PostgreSQL backups to Amazon S3

### 4.1 Design and implementation

The [Assignment 3 recovery test](../ski-database/backup_restore_test.sh) restored a dump on the same node, compared three counts and deleted the dump. We now keep a copy in S3 so we can recover the data even if we lose the database node.

![The database node uploads a PostgreSQL dump and its manifest to S3. The restore check fetches both into an isolated environment.](figures/s3_backup.png)

*Figure 1. Scheduled backup and on-demand recovery. The restore check leaves the live database untouched.*

- **Snapshot.** At 00:00, 06:00, 12:00 and 18:00 UTC, `pg_backup.sh` takes a consistent snapshot of committed data while the consumer continues writing.
- **Upload.** After checking the uploaded file size, the script publishes a manifest listing the checksum, schema and row counts. The restore script ignores dumps without a manifest.

### 4.2 Recovery verification

- **Archive and schema.** `pg_restore_verify.sh` verifies the SHA-256 checksum before restoring to a fresh PostgreSQL instance. It compares tables, indexes, materialized views and extensions with the manifest.
- **Data.** For tables that grow during the test, the restored row count must fall between the counts recorded before and after the dump. We direct new swipes to day 223 so we can check day 222 totals, skier stats and leaderboards exactly against the test data.

### 4.3 Tradeoffs and limitations

**S3 backups and PostgreSQL replication.** A standby with failover could take over quickly if the primary failed. It would also replicate an accidental deletion. We chose S3 to keep earlier copies without running a second EC2 instance continuously. The database remains a single point of failure, and rebuilding it takes time.

| decision | benefit | cost and alternative |
|---|---|---|
| Full dumps | each backup can be restored independently | full scans compete with live traffic for CPU and disk I/O. A base backup plus continuous log archiving allows point-in-time recovery but requires an unbroken log sequence |
| Six-hour schedule | four predictable runs per day | we back up even when little changes. An event-driven trigger based on swipe count could leave long gaps on quiet days and add load at peak times. An extra backup before a schema migration could protect against a failed change |

We evaluated two recovery risks without setting formal targets.

- **Recovery point objective (RPO)** defines how much recent data loss is acceptable. If every run succeeds on schedule, the latest usable snapshot can be six hours plus one backup duration old. Expired lab credentials can widen that gap.
- **Recovery time objective (RTO)** defines the maximum acceptable downtime. The local restore times in section 5.4 exclude validation and reconnecting the application. We did not measure total downtime on AWS.

## 5. Test Results

**Test methodology.** We compared the selected Assignment 3 system with the optimized Assignment 4 system on AWS. For the baseline, step and endurance tests, JMeter ran on a laptop and sent 70% skier stats queries and 30% swipes through the load balancer. We excluded the first 60 s from throughput and latency measurements. We tracked errors, CPU and memory, checked query results against the preloaded data and compared accepted and stored swipe counts over each full run, including warm-up. Section 5.4 separates the AWS upload from local tests of backup overhead and recovery.

### 5.1 Baseline test: 333 req/s, 1,000 users
Steady state after the 60 s warm-up, 5 minutes. All runs passed every check (0 failed requests, 0 wrong answers, 0 rate-limited, nothing dead-lettered, every accepted swipe stored).

| | A3 baseline | A4 baseline | change |
|---|---|---|---|
| stats cache hit rate | no cache | **74.3%** | - |
| database transactions/s | 487 | **144** | **-70.4%** |
| database CPU, average | 19.5% | **16.3%** | **-3.2 points (-16%)** |
| database memory (MB) | 931 | 1,168 | +237 (stored data, see below) |
| servers memory, average of 4 (MB) | 515 | 496 | -19 |
| RabbitMQ / consumer memory (MB) | 686 / 533 | 692 / 541 | - |
| p50 (ms) | 35 | 36 | - |
| p95 (ms) | 65 | 67 | - |
| p99 (ms) | 86 | 86 | - |

![Database transactions per second and CPU at 333 req/s, run 1 of each version](figures/fig3_baseline_db_timeseries.png)

*Figure 2. Database transactions per second and CPU at 333 req/s, run 1 of each version.*


**Observation:** 
- At this rate the optimization removes 70% of the database transactions but does not change latency: the response time is dominated by the round trip from the laptop through the ALB (p50 about 36 ms), and a cache hit saves a database query of about 1 ms. 
- Memory on the application nodes does not change: the servers use about 500 MB each with or without the cache (the cached answers live in Redis, not in Tomcat), and RabbitMQ and the consumer are the same. The database is 237 MB higher in A4 because the A4 database had already stored the swipes of all earlier runs (its memory grows with the stored data), not because of the cache.


### 5.2 Step tests: 1,000 - 11,000 req/s, 1,000/1,500 users
Six steps for A3 (1,000 to 10,000 req/s) and seven for A4 (1,000 to 11,000 req/s), each with a 30 s ramp-up, a 60 s warm-up and 180 s measured. A3 used 1,000 users at every step; A4 used 1,000 users up to 8,000 req/s and 1,500 from 10,000 req/s, with 200 Tomcat threads per node (400 at the 11,000 step). A step "kept up" if it achieved at least 95% of its target with at most 1% errors and p99 under 1 s. All steps passed every check (0 failed requests, 0 wrong answers, 0 rate-limited, nothing dead-lettered, every accepted swipe stored).

#### 5.2.1 Resource usage: CPU and memory

**CPU**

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

**Memory** (MB, steady state of each step; servers are the average of the four)

| target req/s | A3 DB / servers / consumer | A4 DB / servers / consumer |
|---|---|---|
| 1,000 | 971 / 519 / 536 | 1,164 / 495 / 556 |
| 2,000 | 1,031 / 567 / 544 | 1,171 / 501 / 553 |
| 4,000 | 1,091 / 582 / 603 | 1,167 / 508 / 576 |
| 6,000 | 1,167 / 610 / 709 | 1,203 / 522 / 641 |
| 8,000 | 1,234 / 636 / 785 | 1,274 / 546 / 804 |
| 10,000 | 1,334 / 643 / 866 | 1,488 / 556 / 811 |
| 11,000 | - | 2,028 / 590 / 818 |

![Database CPU, database transactions per second and ingest-server CPU against the request rate](figures/fig1_resources_vs_rate.png)

*Figure 3. Resource use against the target rate. In A3 the database CPU rises in a straight line and saturates at 10,000 req/s; in A4 it flattens near 40% (the star is the maxThreads 400 run).*

**Observation:**
- **A3's limit was the database:** CPU 27% to 98% from 1,000 to 10,000 req/s, while the second busiest node (RabbitMQ) was at 62%.
- **The cache removes the database as the bottleneck:** at 10,000 req/s the database handles **90% fewer** transactions (14,143 to 1,368) and runs at 39% CPU instead of 98% (-60%); the ingest servers fall from 45% to 27% because they no longer assemble as many answers.
- **Memory on the servers is lower with the cache:** the four servers average 556 MB against 643 MB at 10,000 req/s (-87 MB, -14%), and the gap widens with the rate (A3 grows 519 to 643 MB, A4 495 to 556 MB), probably because fewer database results are fetched and assembled per second (not isolated).
- **The database's memory grows with the stored data, not with the version:** every step adds swipes, so memory rises through the test in both versions (A3 971 to 1,334 MB, A4 1,164 to 2,028 MB). The A4 database started each step with more data than A3's, so its values are higher; no conclusion about the cache can be drawn from them. RabbitMQ stays at 690 to 740 MB in both versions. No node ran short of memory (the database node has 4 GB).
- **The consumer's memory grows with the rate in both versions** (about 540 MB to 810 to 870 MB at 8,000 to 10,000 req/s, since it buffers more swipes); the cache does not change it.
- **Redis memory was not monitored:** the monitor does not cover the Redis node. Its data is about 33 MB for the 22,876 skiers (section 3.2).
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

*Figure 4. Latency against the target rate. The star is the maxThreads 400 run at 11,000 req/s.*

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
| memory: database / servers (average of 4) / RabbitMQ / consumer (MB) | 1,064 / 465 / 680 / 412 | 1,344 / 474 / 690 / 401 |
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

### 5.4 Backup and recovery results

#### 5.4.1 Backup on AWS

After installing the timer on December 15, we [ran one manual backup](https://github.com/boyanglineu-prog/6650_GROUP_PROJECT/blob/a201f811ab06c68d47da608232f8ff4a2512b26b/DESIGN_AND_OPTIMIZATIONS.md#L265-L270) on the idle EC2 database node. The database held aggregates for about 3.8 million swipes. The job took **21 s** overall, including 14.2 s for `pg_dump` and 2.9 s to upload the **90.4 MiB** dump. Both the dump and manifest reached S3.

The manual upload did not test whether the timer ran reliably every six hours. To assess what recovery point objective (RPO) we could meet, we would need to track the age of the latest usable backup across multiple scheduled runs.

#### 5.4.2 Impact under load (local)

We ran JMeter and the application on one laptop with one Tomcat server, PostgreSQL 16 in Docker and a local folder in place of S3. Each of [four runs](../ski-database/backup/local-measurements/2026-12-13_laptop/impact/impact.md) started with 500,000 swipes. Fifty users targeted 1,000 req/s (50% stats, 20% leaderboards, 30% swipes) for 240 s after a 30 s warm-up.

In runs 2 and 4, backups started at 60, 120 and 180 s. We compared these six intervals with the corresponding intervals in runs 1 and 3, totaling 14.3 s per condition.

| during the matched intervals | without backups | with backups |
|---|---:|---:|
| requests | 14,443 | 14,422 |
| throughput (req/s) | 1,013.3 | 1,011.7 |
| p50 / p95 / p99 (ms) | 1 / 7 / 13 | 1 / 8 / 15 |
| failed requests | 0 | 0 |

**Throughput differed by less than 0.2%.** The p99 rose from 10 to 20 ms in the first pair and fell from 16 to 7 ms in the second. We saw no consistent slowdown across the two pairs.

#### 5.4.3 Recovery and correctness (local)

[All six backups](../ski-database/backup/local-measurements/2026-12-13_laptop/RESULTS.md) taken under load passed the restore checks. Backups took **2.2 to 2.8 s** each. Fetching the file, starting PostgreSQL and restoring the data took **2.6 to 5.2 s**, excluding validation and reconnecting the application. Stats for 22,876 skiers and all 10 leaderboards matched the expected answers.

**Why we check day totals.** In a separate test, we changed the run count for a skier outside the sample. Row counts and sampled answers still matched, but the day total revealed 500,006 runs instead of 500,000.

**Remaining validation.** We have yet to restore a backup from S3 on AWS or repeat the JMeter comparison on EC2 with S3 uploads enabled.

# PART B

## 1. Architecture and Agent Behavior

### 1.1 Architecture overview

Part B adds the concierge to the Part A system without touching the swipe pipeline: ski-server accepts the request over a WebSocket and publishes it to `concierge.jobs`, and a separate Python worker runs the agent and calls the mock LLM (Figure 5). Figure 6 shows the agent side in detail, with the synchronous request path on the left and the asynchronous agent run on the right.

![Overall architecture](figures/overall_architecture.png)

*Figure 5. Overall architecture. Gray components were built in Assignments 1–3; colored ones are new in Assignment 4.*

![Part B agent architecture](figures/partB_agent_architecture.png)

*Figure 6. Part B agent architecture; the numbered arrows show the request flow.*

### 1.2 Sync vs. async decision

**Decision.** Only accepting a request is synchronous. When a question or recap arrives on the WebSocket, ski-server validates it, inserts a `concierge_job` row, publishes the job to the durable `concierge.jobs` queue and replies at once with a `queued` event that carries the job ID. Everything after that, including the tool calls, retrieval and every model call, runs asynchronously in the Python worker (Figure 6). When the job finishes, the server that holds the connection picks up the result, either by polling the job table or from a notification on `concierge.results`, and pushes the answer over the same WebSocket. While a question waits, it holds an open connection and an entry in the server's wait list, not a thread.

**Reasons:**
- **The model is slow and unpredictable.** A healthy mock call takes about a second, and a degraded one can take 15 seconds. If a Tomcat thread waited for each answer, a slow model would use up the threads that also serve swipes and stats reads, and the Part A pipeline would slow down with it. The combined run in Section 3.5 shows the swipe path was unaffected while the concierge ran on the slow model.
- **The queue absorbs bursts and sets the pace.** ski-server accepts requests as fast as they arrive, while each worker takes at most 8 jobs at a time, so a burst waits in the queue instead of reaching the model all at once. A real provider limits concurrent calls and bills each one, and the mock's 429s simulate that limit. The queue cannot grow without bound: ski-server refuses new requests with a 503 once 2,000 jobs are queued or 200 are waiting on one server, and a job older than its 12-second deadline fails as soon as a worker takes it.
- **Answers survive disconnects and restarts.** The queue is durable and the answer is stored in the job row. If the client disconnects, or the server stops waiting after 15 seconds, the answer can still be read later with `GET /concierge/{jobId}`.

**Cost.** The async path has more parts to run and monitor: a queue, a separate worker and a job table. Each server also has to find finished jobs, and when it polls, that is one extra database query every polling interval, shared by all the questions it is waiting on. The reply time now includes time spent waiting in the queue, which reached a p95 of 4.1 seconds in the tail-latency run. A slow answer can also arrive after the server has stopped waiting, so the client gets a 504 with the job ID and has to fetch the answer itself. We accept these costs in exchange for keeping the model's problems away from the rest of the system.

### 1.3 Concierge request workflow

The skier's question arrives through /ski-servlet/concierge-ws. ski-server creates a concierge_job row and publishes a durable concierge.jobs message containing the job, skier, and conversation IDs, optional resort and day IDs, the question, and the server ID. The Python aio-pika worker runs up to 8 jobs at once, marks each as running, and enforces a 12-second SLA measured from job creation, so queue time counts. ConciergeAdapter validates the question and the server-owned conversation ID, then calls ConciergeOrchestrator.run().

The orchestrator validates the skier ID and optional resort ID (1–10), creates a per-job tool context and cache, and loads up to 6 recent history messages. If history is unavailable or takes longer than the 3-second history_timeout_s, the job continues without it. Section 1.4 describes how the request is kept within its context budget.

In each round, the agent calls the shared ResilientLlmClient. A text reply without tool calls is treated as the answer. Otherwise, the Tool Registry validates each call, and the agent runs a round's calls concurrently with asyncio.gather. Each result, including errors, is returned to the model under its tool-call ID. The loop allows at most 4 model rounds and 6 tool calls per job. For example, "How did I rank at the resort today?" may require skier stats and the resort leaderboard before the model can compare them. Scripted-model tests cover this flow, but the AWS runs used the graded mock settings, which never request tool calls, so the multi-round path was not exercised under load (Section 3.1).

If the Gateway gives up, the model returns no usable content, or a limit is reached, the agent builds a facts-only answer from the tool results collected so far. If the model fails in the first round before any tool has succeeded, the agent fetches the skier's stats once, but only if at least 0.5 seconds remain. Such answers are stored as done with degraded=true and a fallback_reason; if no facts are available, the job fails with a machine-readable error.

The answer reaches the client through the job table. The worker writes the finished job to its concierge_job row, and the server that holds the WebSocket finds it there: one background thread on each server queries the table every 150 ms, with a single query for all the jobs that server is waiting for, and pushes each finished answer to its connection. The answer does not go through RabbitMQ and is not broadcast to the other servers. If a job has not finished after 15 seconds, the client receives a 504 with the job ID and can read the answer later with GET /concierge/{jobId}. The servers can also be configured to receive a result message on concierge.results, with polling kept as a slower fallback; the default is polling.

### 1.4 Context assembly and bounding

**Design.** The model has no memory between calls, so the agent rebuilds the context before every model round. Each job maintains three parts: the system message, loaded conversation history, and the current turn (the question and tool traffic). For completed jobs, only the question and final answer are saved.

**Construction.** The system message combines fixed Concierge instructions with the trusted skier ID and, when provided, the resort and day IDs from the job. This tells the model whose data and which resort the question concerns without relying on identifiers in the question text. History is included oldest first, followed by the current question. The three tool definitions (JSON schemas) are also included in every model request and count toward the context budget.

| Context part | Limit and purpose | Guardrail |
|---|---|---|
| System message | Fixed Concierge instructions and trusted job context. | Never trimmed. |
| Tool definitions | 3 JSON schemas, included in every model request. | Count toward the context budget. |
| Conversation history | Up to 6 messages, 1,000 characters each; complete Q&A turns only. | Oldest complete turns are removed first if needed. |
| Current question | Up to 2,000 characters. | Never trimmed. |
| Model tool calls | Maximum 4 rounds and 6 calls per job. | Text limited to 1,000 characters per round. Arguments over 1,000 characters are replaced with a placeholder, and the call is rejected with an error result. |
| Tool results | Up to 2,000 characters each. | Older results are replaced with a placeholder if needed; latest-round results are protected. |
| Full request | Maximum 32,000 characters, including messages, tool calls, arguments, and tool definitions. | If trimming cannot bring it within budget, the agent returns a facts-only answer or fails with context_over_budget if no facts are available. |

**History and tool traffic.** The agent loads up to 6 recent messages. If the window starts with an answer whose question is outside it, that answer is dropped to keep complete Q&A turns. Loaded messages are limited to 1,000 characters, but stored text remains complete. Previous tool calls and results are not saved, so follow-up jobs call tools again when they need fresh data.

Within a job, each model tool-call message is followed by exactly one result linked by its call ID. The next model round includes the earlier tool requests and results, allowing the model to continue from the previous round.

**Context budget and trimming.** The agent measures each request in characters rather than tokens. A 32,000-character budget roughly corresponds to 8,000 tokens for English text, although the actual token count varies. Provider-specific JSON wrapping is not included in the measurement.

Before every model call, fit() checks the request size. If it exceeds the budget, the agent first removes the oldest complete history turns, then replaces results from earlier tool rounds, oldest first, with a fixed JSON placeholder. The system message, current question, and latest tool results are never trimmed. These changes remain in effect for later rounds. If the request still exceeds the limit, the agent does not send it: it returns a facts-only answer using information already collected, or fails with context_over_budget if no facts are available.

**Worst-case validation.** A test fills the configured limits for history, question, tool calls, arguments, and results, and checks two ways of distributing 6 calls across 3 rounds (the fourth round must answer). The largest request is 31,043 of 32,000 characters (957 to spare), so fit() never trims when every limit is at its maximum. This confirms that the configured limits fit within the budget.

### 1.5 Tools and retrieval

#### 1.5.1 Tool Registry and SkiTrak service tools

All tools are managed by a shared asynchronous ToolRegistry. The registry rejects unknown tools and malformed arguments, while each tool validates its own fields. Successful results are cached per job, so repeated calls can reuse cached results; errors are not cached. The registry records latency and reports failures as typed errors such as timeout, bad_args, rate_limited, and server_error. Separately, the agent rejects tool calls whose arguments exceed 1,000 characters without executing them, replaces the arguments with a placeholder, and returns an error result to the model.

The stats and leaderboard tools call the SkiTrak API using read-only GET requests. Each attempt waits up to 2 seconds, or less if the job has less time remaining. Failed calls are retried under the shared policy described in Section 2.1.

| Tool | Source and purpose | Trusted scope |
|---|---|---|
| get_skier_stats(skierID) | Stats API GET /skiers/{id}/stats: total runs/vertical, per-resort/day activity and favorite lift. | Always uses the asking skier; a model-supplied different skier id is replaced. |
| get_resort_leaderboard(resortID, dayID, top) | Leaderboard API GET /resorts/{id}/leaderboard: rank, vertical and runs for the top skiers. | Resort/day default to job values; validated ranges: resort 1–10, day 1–366, top 1–100. |
| search_resort_info(query, top_k) | RAG documents describing lifts, trails, opening hours and resort information. | Resort comes from the job; the model supplies only search text. |

#### 1.5.2 Resort Information Retrieval (RAG)

**Retrieval.** Retrieval combines semantic vector search with name matching. Vector search returns up to 20 semantically similar documents, while name matching adds documents whose titles (lift or trail names) appear in the user's question, ignoring differences in capitalization and punctuation. The results are deduplicated, and matching documents receive a higher relevance score. The model decides when to call this tool, while the agent uses the resort ID from the job context to determine the search scope.

**Results and startup checks.** The tool returns at most 3 documents. Like every tool result, its response is limited to 2,000 characters when added to the model's context. If nothing relevant is found, it returns a not-found result. Database or embedding failures are reported as server errors. When configured to use PostgreSQL, the worker checks at startup that pgvector is installed, the document table exists, the embedding column has the expected 384 dimensions, and the lift_ids column exists. The worker refuses to start if any of these checks fail; an empty table only produces a warning.

### 1.6 End-of-day recap agent

The recap is a second agent in the same worker. The client sends `{"kind":"recap","skierID":…}` over the same WebSocket, optionally with a `dayID`. ski-server queues it on `concierge.jobs` like a question, and the worker routes it to the recap handler. A recap always covers one skier and one day, so the model does not choose tools and the flow is fixed:

1. Fetch the skier's stats with `get_skier_stats`. A skier with no rides gets a "nothing to recap" reply; if the stats call fails, the job fails, since there are no facts to report.
2. Pick the day: the requested day, or else the latest day with rides. If a full recap of that (skier, day) is already stored in `daily_recap`, return it without calling the model.
3. Build the facts from the stats response. The season totals and the favorite lift come straight from the API. The day's runs, vertical and resorts, the number of days ridden and the best day are summed from its per-resort, per-day rows, since a skier can ride two resorts on one day. The model never produces these numbers, so it cannot get them wrong.
4. Make one model call, without tools, for a short narrative and append it to the facts sentence. If the model is unavailable, the facts sentence alone is the answer, marked as degraded (Section 2.1).
5. Save the recap once per (skier, day). A degraded recap can later be replaced by a full one, but never the other way round.

The recap is outside the scope of the Part B concierge load test, so we did not put it under load. Instead, each test run sends one recap request after the load phase ends, to check that the recap still works end to end. Figure 7 shows a recap request and its reply. The reply reports `llmCalls` 0 and `costUsd` 0 because this recap was already stored, so it was returned without a model call; the narrative after the facts sentence is the mock's canned text.

![Recap request and reply over the concierge WebSocket](figures/recap_response.png)

*Figure 7. A recap request for skier 12345 and its reply.*

## 2. Resilience

The mock LLM is the least reliable dependency in the system. Under the degraded settings a call can hang for 15 seconds or come back as a 429. Every model call goes through one gateway, ResilientLlmClient, shared by the concierge and the recap agent. Tool calls to ski-server use a separate client with the same retry policy.

### 2.1 Mechanisms

**Timeouts.** Model calls time out after 3 seconds and tool calls after 2. Each job also has a 12-second deadline counted from its creation, and every per-call timeout is capped by the time left on it. A healthy mock call takes about a second, so 3 seconds leaves enough room and still cuts the 15-second tail off early. The cost is that the mock's normal 6-second tail, about 5% of calls, also gets cut and retried.

**Retry with backoff.** Model calls and tool calls share one retry policy. Timeouts, 5xx errors and 429s are treated as transient, and a call is tried at most three times. After a timeout or a 5xx, the wait doubles from 0.2 to 2 seconds, with ±50% jitter so that the eight jobs on a worker do not retry together. When a response carries Retry-After (the mock's 429s, and ski-server's 429s and 503s), the client waits exactly that long, without jitter. A retry that could not finish before the job deadline is not started, since it would only keep a worker slot busy. A 400 from ski-server means the arguments are wrong, so the tool reports bad_args and does not retry.

**Circuit breaker.** Each worker has one breaker in front of the model, shared by concierge and recap jobs. It opens when at least half of the last 20 calls failed, once it has seen at least 10. After 5 seconds it goes half-open and lets a single probe through: a successful probe closes it, a failed one opens it again. We used a failure rate because a 40% tail produces five failures in a row only about 1% of the time, so a breaker that waits for consecutive failures would hardly ever trip. A 429 does not count as a failure. It only asks us to slow down, and Retry-After already handles that. If it counted, the breaker would open during rate limiting and users would get fallback answers from a model that works fine after a one-second wait.

**Fallback.** When the gateway gives up on the model (the breaker is open, the retries are used up, or the deadline is close), the agent answers with “stats only, no narrative,” built from the tool results it already has: runs, vertical, favorite lift, the leaderboard and a couple of resort snippets. If the job has no stats yet and enough time is left, it fetches them once more. The answer is marked as degraded with a reason such as circuit_open, so the client can show it differently and we can count it. The recap agent falls back the same way and returns only the facts paragraph.

**Idempotency.** Retries and redelivered messages never write anything twice:

- Both tools are read-only GET requests.
- A job's row in concierge_job moves from queued to running through a conditional update, and the result is written only while the row is still queued or running. If RabbitMQ redelivers a job that already finished, the worker sees the finished row and simply acks the message.
- Conversation turns are saved with ON CONFLICT on a unique (conversation, turn) key. Daily recaps are upserted per (skier, day), and a repeated request returns the stored recap without calling the model.

In our tests, when four deliveries of one job finish at the same moment, exactly one write succeeds; a redelivered job that already finished is acked without running; and duplicate or concurrent saves of a turn store it once.

### 2.2 Evidence under healthy and degraded models

We ran the same concierge load three times and changed only the mock's settings: healthy, tail latency and rate limit. Section 3.1 gives the setup, and Section 3 reports latency, queue depth and cost. Table 2.1 shows what the resilience mechanisms did in each run.

| Metric | Healthy | Tail latency | Rate limit |
|---|---|---|---|
| Questions answered | 100% | 99.7% | 100% |
| Degraded answers | 0% | 61.3% | 3.7% |
| Failed / client timeouts | 0 / 0 | 2 / 0 | 0 / 0 |
| Breaker open / half-open (time) | 0% / 0% | 29.3% / 10.7% | 0% / 0% |
| Model calls per question (retries) | 1.00 (0.05) | 0.38 (0.24) | 0.96 (0.45) |

*Table 2.1. Resilience outcomes under the three model conditions.*

**Healthy run.** The timeouts were already at work here. The mock's default tail sends 5% of calls to 6 seconds, past the 3-second timeout, so about 32 attempts timed out in the measurement window and 27 jobs needed a retry. These jobs took a median of 4,190 ms (one timeout, one backoff and a second call), which sets the healthy p99. Every retry succeeded, so none of them was degraded, and with only about 5% of attempts failing, the breaker stayed closed.

**Tail-latency run.** This is the case the breaker was built for. In this run 40% of model calls hang for 15 seconds, and each stuck call holds a worker slot for the full 3-second timeout, so the queue starts to build. About 150 timed-out attempts pushed the failure rate over 50%, and the breaker opened seven times. It was open for 29.3% of the run and half-open for another 10.7% (Figure 8). While it was open, jobs skipped the model entirely and finished in a median of 15 ms, so each backlog cleared within seconds.

Even so, no question reached the 20-second client timeout, and the queue went back to zero after each burst. Table 2.2 breaks the outcomes down by reason.

| Fallback reason | Degraded | Failed | Total |
|---|---|---|---|
| Circuit open | 357 | 1 | 358 |
| Model timeout | 8 | 1 | 9 |
| Total | 365 | 2 | 367 |

*Table 2.2. Tail-latency run outcomes by reason. Failed jobs report llm_unavailable:\<reason\>, merged here with the degraded reasons.*

The two failed jobs had already used 11.6 and 11.8 seconds of their 12-second deadline (with queue waits of 4.8 and 2.1 seconds) when the model gave up. Their first model call never succeeded, so no stats had been fetched yet, and less than the 0.5 seconds the fallback needs to fetch them was left. With no facts to answer from, the worker marked the job as failed, and the client received a 502 instead of an empty reply.

The breaker also took load off the struggling model, which received 0.38 calls per question instead of 1.0. Without the breaker, timeouts and retries would cost each job about 2.8 seconds on average. One worker could then finish only about 2.8 jobs per second while 4 arrive, so the queue would keep growing for as long as the model stayed slow. The degraded share also varies between runs with the same settings, from 61.3% here to 72.6% in a monitored rerun (61.7% in the combined run), because the slow calls are random and the breaker's open periods start at different times.

**Rate-limit run.** In this run, 30% of model calls were rejected with a 429 and a Retry-After header of one second. Because a 429 does not count as a breaker failure, the breaker stayed closed for the whole run (Figure A7), and the gateway waited and retried instead, about 0.45 times per question on average. A question is degraded only if all three of its attempts fail, which happened to 22 questions: 19 gave up on rate limiting and 3 on timeouts. All 22 still received a facts-only answer, and none failed.

The worker does not log how long it waits before a retry, but two numbers from its logs show that it followed Retry-After:

- About 255 attempts were rate-limited against about 567 successful ones. 205 jobs needed 267 retries in total.
- The shortest retried job took 1,816 ms, against a median of 1,017 ms for jobs without a retry, which is one 1-second wait plus one normal call. A retry that ignored the header would use the 0.2-second base backoff and could finish well under 1.8 seconds.

Across the three runs, the queue always drained and no question timed out on the client. What the model's health changed was how fast the answers came and how many of them had a narrative.

![Tail-latency run: breaker state and job outcomes over time](figures/fig6_breaker_jobs.png)

*Figure 8. Tail-latency run: breaker state (left) and done / degraded / failed jobs per 5 s (right).*

## 3. Measurement

### 3.1 Test setup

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

Each condition was run twice: the numbers in Sections 3.2 to 3.4 come from the first runs (`concierge_*_1_*`), except where a table notes otherwise; the runs were then repeated with the CPU / memory monitor on (`concierge_*_monitor_on_*`), and the appendix screenshots come from these.

The graded mock settings never request tool calls (`MOCK_LLM_TOOL_CALL_RATE` stays at its default 0), so each question needed at most one successful model call; the multi-round tool path is covered by scripted-model tests, not by these runs. Queue depth is the worker's 2 s sample of messages waiting in the `concierge.jobs` RabbitMQ queue (`samples-*.jsonl`). The combined run is the only exception: its worker samples were not collected, so its queue depth comes from the server's `status.csv`. Attempt counts come from the worker's cumulative counters, taken as the difference between the first and last sample in the window, so they are approximate at the edges; job counts and reasons come from the per-job log and are exact.

### 3.2 Healthy model baseline

*Table 3.2. Concierge under the three model conditions (`concierge_{healthy,slow,limited}_1_*`, `report/summary.json`). Latency is queue wait + agent run time per job. The rate-limit throughput is JMeter-side, from `concierge_limited_monitor_on_*`. Degraded is the share of all 595 measured questions; `report/summary.json`'s `degraded_share` divides by answered jobs instead (61.6% for tail latency).*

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
- All 595 questions were answered by the model; none were degraded or failed. The p50 of 1,023 ms is essentially the mock's generation time (800–1,200 ms), and the queue stayed nearly empty (max 3) (Figures 9 and 10), so 8 concurrent jobs are enough for 4 questions/s.
- The p99 of 4,370 ms comes from the mock's default tail: 5% of calls take 6 s, time out at 3 s and succeed on a retry (Section 2.2).

![Client latency over time: healthy, tail latency, rate limit](figures/fig4_latency_3panel.png)

*Figure 9. Concierge client latency (JMeter, p50 and p95 per 5 s) over the measured window, runs used in Table 3.2; left to right: healthy, tail latency, rate limit.*

![Queue depth over time: healthy, tail latency, rate limit](figures/fig5_queue_depth_3panel.png)

*Figure 10. Messages waiting in `concierge.jobs` over the measured window, runs used in Table 3.2, in the same order as Figure 9.*

The charts plot one sample per 5 s bucket, so their peaks (6 for rate limit, 29 for tail latency) are lower than the queue depth maximum in Table 3.2 (11 and 34), which is taken over every raw 2 s sample.

### 3.3 Degraded model: tail latency

**Observation:**
- **Timeouts cap latency.** 40% of model calls now take 15 s, but each attempt is cut at 3 s and the whole job at the 12 s SLA. Against the healthy column, p95 rises from 1,529 to 7,541 ms, yet p99 (10,732 ms) and the maximum (11,826 ms) stay under 12 s and far below the 15 s tail (Figure 9).
- **Most answers come from the fallback.** The breaker was open 29.3% of the time and 61.3% of questions got a facts-only answer; only 2 of 595 failed. Section 2.2 breaks these down by reason and shows the breaker over time (Figure 8).
- **The queue stays bounded.** Depth peaked at 34 (p95 19, median 0) against 3 in the healthy run (Figure 10). Fast fallback answers free the 8 job slots, so the backlog does not grow without limit.

### 3.4 Degraded model: rate limiting

**Observation:**
- **Retries add latency.** With 30% of calls rejected, each 429 adds a 1 s `Retry-After` wait, so p95 rises from 1,529 to 4,156 ms and p99 to 5,251 ms (Figure 9). Only 3.7% of questions degrade, against 61.3% under tail latency, because retries absorb most 429s and the breaker never opens (Section 2.2).
- **The queue drains.** Depth peaked at 11 against 3 in the healthy run and stayed near zero most of the time (Figure 10).

### 3.5 Combined run: swipe pipeline isolation

The concierge ran on the tail-latency model (`concierge_slow_monitor_on_with_a4_baseline_20261218T015248Z`) while the Part A swipe load ran at 333 req/s (`a4_baseline_concierge_slow_monitor_on_20261218T015121Z`). The concierge's measured window (01:53:19–01:55:49 UTC) lies entirely inside the swipe steady state (01:52:21–01:57:21 UTC); both JMeter outputs ran interleaved (Figure A8).

| metric | swipe-only baseline (3 runs) | combined |
|---|---|---|
| POST swipe p50 / p95 / p99 (ms) | 35–36 / 65–68 / 82–89 | 34 / **60** / 80 |
| all requests p95 (ms) | 65–68 | 60 |
| errors (%) | 0 | **0** |
| throughput (req/s) | 332.8 | 332.8 |
| swipe queue depth max | 0 | 0 |
| consumer lag p95 (ms) | 5 | 5 |

On the concierge side, the run behaved like the tail-latency run: 61.7% of questions degraded, 1 failed, the job latency (created → finished, from `jobs.csv`) had a p95 of 7,199 ms against 7,541 ms in the tail-latency run, the concierge queue peaked at 25, and cost was \$0.311 per 1K questions.

**Conclusion:** the swipe pipeline was unaffected. It kept its throughput with 0 errors, every accepted swipe reached PostgreSQL (Figure A9), and its latency matched or slightly improved on the baseline. The concierge never touches the swipe path synchronously: a question only creates a job row and a queue message, and the slow model is called only by the separate agent worker. The async boundary therefore isolates the swipe pipeline. Caveats: the swipe figures cover the full 300 s steady state, of which only the 150 s concierge window overlaps; the baselines ran before a cluster restart, on different instances, so small differences are within run-to-run noise.

### 3.6 Cost model

Cost follows the number of billed model calls: 595 in the healthy run (\$0.815 per 1K), 573 under rate limiting (\$0.785) and 228 under tail latency (\$0.312; \$0.311 in the combined run). Failed attempts (429s and timeouts) return no usage and are not billed in this accounting, although a real provider may bill a timed-out request. The fallback lowers cost because no model is called while the breaker is open: the facts-only answer is built from tool data alone. Lower cost here therefore means less narrative, not more efficiency. In the tail-latency run 61.3% of users received a facts-only answer instead of a written reply.

**Caching estimate (not measured):** the healthy run cost \$0.000815 per model call. If a response cache answered 30% of questions without a model call, cost would fall to about \$0.571 per 1K; at a 50% hit rate, to about \$0.408 per 1K. This assumes cache hits are free and the question mix is unchanged. No response cache exists, so no hit rate was measured.

## 4. Tradeoff analysis and scaling discussion

### 4.1 Tradeoff analysis

- **Caching.** The agent caches tool results only within a job; the stats and leaderboard APIs behind the tools keep their own short caches (stats 30 s in Redis, leaderboard 1 s), so answers can lag the latest swipes by up to about 30 s. There is no response cache, so repeated questions pay the full model cost. A cross-request response cache would cut cost to an estimated \$0.571 per 1K at a 30% hit rate (Section 3.6), but cached answers could go stale as the leaderboard changes, so it would need a short TTL and a key that includes the skier, resort, day and the normalized question (and conversation).

- **Retrieval.** Hybrid retrieval (vector search plus lift and trail name matching) finds lift and trail names that appear in the question even when the embedding misses them, and still matches paraphrases. Narrowing 20 candidates to at most 3 documents keeps retrieval a small, predictable part of the context. The cost is more to maintain than a keyword index (an embedding model, pgvector and startup checks) and lower recall for questions that span many lifts or trails.

- **Context size.** Fixed per-part limits within a 32,000-character budget mean the worst case (31,043 characters) fits without trimming, and rebuilding the context every round keeps each round self-contained and safe to retry. In exchange, long history or tool results are cut even when the rest of the request is small, and earlier tool traffic is resent every round, so input tokens and cost grow with the number of rounds, and with a real model so would latency. Our load tests made at most one successful model call per question, with no tool rounds (Section 3.1); with tool calls enabled, these limits and the per-job tool cache would matter more than Section 3's numbers show.

- **Timeouts and the time budget.** A 3 s timeout per model call cuts the 15 s tail early and lets the breaker see failures quickly, but it also cuts the mock's ordinary 6 s tail, so even the healthy run retried about 5% of its calls and its p99 rose to 4.4 s. A longer timeout would avoid those retries, at the cost of holding worker slots longer and noticing a slow model later. The 12 s deadline counts from job creation, so time spent in the queue comes out of the model's budget: the two failed jobs in the tail-latency run had waited 2 to 5 s in the queue and had no time left for the fallback to fetch stats. Reserving that time up front would turn such failures into facts-only answers, at the cost of a slightly shorter budget for the model.

- **Recap storing and reuse.** The recap follows a fixed flow with one model call and is stored once per skier and day, so its cost and latency are predictable and a repeated request costs nothing. In exchange, a stored full recap is never recomputed: if the skier rides again after the recap was generated, a later request for that day still returns the earlier numbers. Recomputing when the stats change, or generating recaps only after the day has closed, would fix this at the cost of more model calls or a later recap.

### 4.2 Scaling discussion

The given target is 50,000 concurrent concierge users. We did not run at that scale, so this section estimates it from the measured runs. We assume each connected skier asks about 15 questions over a 7-hour ski day, with peaks at lunch and at the end of the day. The estimate uses Little's law, L = λ × W:

- **λ, question rate:** questions arriving per second. On average 50,000 users × 15 questions / 25,200 s ≈ 30 questions/s; each peak multiplies this.
- **W, job time:** the time from job creation to the final reply, about 1.05 s in the healthy run (Section 3.2).
- **L, jobs in flight:** questions being handled at the same moment, L = λ × 1.05 s.
- **Workers** (not part of Little's law): L / 4. In our runs one worker, which can run up to 8 jobs at once, handled 4 questions/s with about half of that capacity in use, so we plan for about 4 jobs in flight per worker.

| scenario | λ: questions/s | W: job time (s) | L = λ × W: jobs in flight | workers = L / 4 |
|---|---|---|---|---|
| average | 30 | 1.05 | ~32 | ~8 |
| lunch peak (3×) | 90 | 1.05 | ~95 | ~24 |
| end-of-day peak (5×) | 150 | 1.05 | ~158 | ~40 |
| short burst, about a minute (10×) | 300 | 1.05 | ~315 | ~79, or absorbed in part by the queue |

These numbers assume one model call per question, as in our runs; with tool rounds a job takes longer and makes up to 4 model calls, so they are a lower bound. What we would change:

- **More server nodes behind the ALB.** 50,000 users means 50,000 open WebSockets, and we tested 90. Each server finds the results for its own connections in the job table, so more servers can be added to the ALB's target group without code changes, for example in an Auto Scaling group that follows the ALB's active connection count. Four servers would each hold 12,500 connections, above Tomcat's default limit of 8,192, so the per-server limit must be raised and tested, or more servers added.
- **Autoscaled workers with a tested job limit.** Workers are stateless consumers of one queue, so they can be added without code changes and scaled on queue depth or queue wait. The jobs each worker runs at once should be set by a sweep (for example 1, 4, 8 and 16) rather than kept at the default 8.
- **A model rate limit shared by all workers.** At the end-of-day peak the model receives about 150 calls/s, and a provider's quota applies to the whole account. Each worker's breaker only sees that worker's calls and only reacts after calls fail, so with about 40 workers nothing keeps the total under the quota, and once it is exceeded all workers retry at the same time. We would add a rate limiter shared by all workers (for example a token bucket in Redis) that caps the total calls per second. The circuit breaker and fallback matter more here: if the model slowed down without them, each job would take about 2.8 s and the jobs in flight at the end-of-day peak would reach about 420.
- **Offline recap generation after closing.** Recaps are requested on demand through the same queue and workers. If all 50,000 were requested in the last hour, they would add about 14 jobs/s on top of the end-of-day peak. Generating them in a batch after the resort closes moves that load out of the peak; the recap code already accepts a given day and stores each recap only once.
- **Pushed results and job-table expiry.** With many servers, each polling the job table every 150 ms, we would switch to the result notifications on `concierge.results` and keep polling as a slow fallback. Job rows and conversation history grow by about two million rows a day (one job row and two messages per question) and need expiry or partitioning.
- **A response cache for shared questions.** At 750,000 questions a day (50,000 users × 15) and \$0.815 per 1K, questions cost about \$610 a day, plus about \$33 for 50,000 recaps (\$0.000666 each). A cache in the existing Redis, checked by the worker before the model call, could answer single-turn questions that do not depend on the skier, such as lift hours, with a TTL of a few minutes. The saving depends on how many questions are of this kind, which we did not measure, so we only give: each 10% of questions answered from the cache saves about \$61 a day.

## Appendix: Part B figures

Folder names for each run are listed in ski-client/jmeter/results/.

![Healthy monitored rerun: JMeter output and summary](figures/concierge_healthy_test_screenshot_1.png)

*Figure A1. Healthy monitored rerun: JMeter output and summary, outcomes and time from sending a question to its final reply.*

![Healthy monitored rerun: post-load checks and resource summary](figures/concierge_healthy_test_screenshot_2.png)

*Figure A2. Healthy monitored rerun: post-load two-turn and recap checks, and CPU / memory summary.*

![Tail-latency monitored rerun: JMeter output and summary](figures/concierge_slow_test_screenshot_1.png)

*Figure A3. Tail-latency monitored rerun: JMeter output and summary, outcomes and time from sending a question to its final reply (72.6% degraded here against 61.3% in Table 3.2).*

![Tail-latency monitored rerun: facts-only fallback answer and resource summary](figures/concierge_slow_test_screenshot_2.png)

*Figure A4. Tail-latency monitored rerun: a facts-only fallback answer from the post-load checks ("no model text"), and CPU / memory summary.*

![Rate-limit monitored rerun: JMeter output and summary](figures/concierge_limited_test_screenshot_1.png)

*Figure A5. Rate-limit monitored rerun: JMeter output and summary, outcomes and time from sending a question to its final reply.*

![Rate-limit monitored rerun: post-load checks and resource summary](figures/concierge_limited_test_screenshot_2.png)

*Figure A6. Rate-limit monitored rerun: post-load two-turn and recap checks, and CPU / memory summary.*

![Rate-limit run: breaker state over time](figures/concierge_limited_circuit_breaker.png)

*Figure A7. Rate-limit run used in Table 3.2: breaker state over time, closed throughout.*

![Combined run: swipe and concierge JMeter output running at the same time](figures/a4_baseline_concierge_slow_test_screenshot_1.png)

*Figure A8. Combined run: the swipe load (333 req/s) and the concierge tail-latency run started 90 s later, with both JMeter outputs interleaved.*

![Swipe pipeline during the combined run: JMeter summary and checks](figures/a4_baseline_concierge_slow_test_screenshot_2.png)

*Figure A9. Combined run: swipe load steady-state JMeter statistics (GET stats and POST swipe), checks and resource summary.*
