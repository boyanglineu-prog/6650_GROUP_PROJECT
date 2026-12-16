# Design, optimizations and tradeoffs, by component

One document for the server, the queue, the consumer and the database. For each component it says what we did, why, what it
costs, what we chose not to do and why, and what could be done next. The agent and model belong to teammates; this file only
covers their interface (section 5; the contract is `HANDSHAKE_AGENT.md`). The JMeter framework in `ski-client/jmeter/` is a teammate's; the runs of 2026-12-15 on a rebuilt AWS stack are summarized in 7.1.

How to read the tags:
- **Done**: built and used. **Toggle**: built behind a switch so before and after can be measured.
- **Not chosen**: considered and rejected or deferred, with the reason.
- **Next**: an idea not built yet. "Evidence" means our own measurement or a fact in the code; "idea" means a plausible gain
  that has to be measured first.
- Numbers come from the Assignment 3 report (AWS runs) unless marked "local" (laptop and Docker; not for the report) or "2026-12-15"
  (the JMeter runs of that day on the rebuilt AWS stack, results in `ski-client/jmeter/results/`, summarized in 7.1). Anything
  not measured says so.

Pipeline: user → ALB → 4 x ski-server (Tomcat) → RabbitMQ → ski-consumer → PostgreSQL. The live leaderboard goes out over a
WebSocket. Concierge questions come in over a WebSocket and go through a second queue to the agent.

## Contents

1. Server
2. Queue (RabbitMQ)
3. Consumer
4. Database
5. Concierge, server side (interface to the agent)
6. Cross-cutting: consistency, where data can be lost, infrastructure, method
7. Table of the optimizations done
8. Open items and what to do next

---

## 1. Server (4 x Tomcat behind the ALB)

### 1.1 Publish to the queue and return; never write to the database on the swipe path
- **Done.** The POST answers once the event is on the queue. One channel is borrowed from a pool per request.
- **Why:** the database cannot slow the ingest.
- **Cost:** `201` means "queued", not "stored". The swipe is visible to reads after the consumer's batch (about 0.2 to 0.5 s; tens of seconds in a stall). The publish has no broker confirm and the message is not persistent, so a broker restart or the queue's drop-head can lose swipes silently (see 2.2).
- **Next:** publisher confirms would tell the server when a message is dropped, so it could return 503. It costs broker CPU and latency on the node that is already the bottleneck, so it is a reliability trade, not a speed-up (idea).

### 1.2 Reads come from the database only
- **Done.** `GET /skiers/{id}/stats` reads PostgreSQL.
- **Why:** one source of truth that survives a consumer restart and works with several consumers.
- **Not chosen:** reading the consumer's unflushed buffer (only works if the same consumer holds the swipe); a version token (swipes are unordered across resorts, and a lost event would leave a client waiting for a version that never comes); sticky routing (the broker sits between the request and the consumer).
- **Cost:** a user can miss their latest swipes briefly. This is documented, not hidden.

### 1.3 Read-path protection
- **Done.**
  - *Read pool of 5 per node.* Pool experiment: 2/5/10 gave 1,744/2,365/2,755 reads/s, but at 10 the consumer's staleness p95 rose to 21 s, because reads and writes share one database. Cost: a lower read ceiling.
  - *Circuit breaker* (5 failures, 5 s cooldown). With PostgreSQL stopped each request took 2.0 s; with the breaker open the answer was 503 in 1.3 ms. Cost: a short outage window after the database recovers.
  - *Rate limiter* (stats 50/s burst 100; metrics 2/s burst 5). Of 100 parallel `/metrics` calls 28 were answered and 72 got 429. Cost: some requests are refused on purpose.
  - *Result cache* (leaderboard 1 s, active skiers 5 s, per node, filled on demand). Active skiers took 40 to 130 ms uncached. Cost: answers up to the TTL old, and each node has its own copy. The TTLs are settings now (`LEADERBOARD_CACHE_TTL_MS`, default 1000, and `ACTIVE_CACHE_TTL_MS`, default 5000; 0 = off, see 1.4), and with Redis the copy is shared by all nodes.
- **Next, read replica (the best-evidenced performance idea).** The pool experiment shows reads cannot be raised without hurting the writers. A PostgreSQL streaming replica on a second node, with the servlet reading stats from it (`DB_READ_URL`) and the consumer and job table staying on the primary, would separate them. Cost: one more node, replication lag added to the staleness, a small code change. Measure: the same pool experiment (reads/s at pool 10 and the consumer's staleness p95). Deferred so far because the two assignment optimizations and the concierge came first.

### 1.4 Cache of `GET /skiers/{id}/stats` (assignment optimization 1)
- **Done, toggle** (`STATS_CACHE_TTL_MS`: 0 = off, 5000 = 5 s; `STATS_CACHE_MAX` 20,000 entries). The other two caches have their own settings in the same style: `LEADERBOARD_CACHE_TTL_MS` (default 1000) and `ACTIVE_CACHE_TTL_MS` (default 5000), 0 = that cache is off (a missing or non-numeric value gives the default, a negative one counts as 0). `GET /metrics -> cache` shows the three TTLs. Checked with `tools/CacheTtlCheck.java` (9 checks). Deployed on 2026-12-15 with the stats and the leaderboard TTL both at 30 s.
- **Design:** a per-node TTL map keyed by skier id that holds the whole assembled answer, so a hit saves both database queries and the Java aggregation. An unknown skier (404) is not cached, so a skier who just swiped does not get 404s until the TTL ends. `/metrics` uses an uncached call so its timing stays the real query time. It fills lazily; no timer refreshes it.
- **Why a toggle by environment variable plus a Tomcat restart, not a runtime endpoint:** there are four nodes behind a load balancer (a request reaches one of them) and the servlet is public.
- **Cost:** staleness up to the TTL, on top of the write lag; each node has its own copy, so the hit rate falls as nodes are added.
- **Measured on AWS (2026-12-15, one run so far).** The JMeter comparison workload (70% `GET /skiers/{id}/stats`, 30% `POST` swipes; 1,000 users; 333 requests/s for 5 minutes after a 60 s warm-up; the same laptop, data and servers' settings as the Assignment 3 baseline), the new version with Redis and a **30 s** stats TTL against three baseline runs of the Assignment 3 version on the same stack:

  | | A3 baseline, 3 runs (average, range) | new version, 1 run |
  |---|---|---|
  | stats cache hit rate | no cache | **74.2%** (62,335 hits, 21,697 misses, the run's 84,032 reads) |
  | database transactions/s | 479, 478, 481 | **142** (about 70% fewer) |
  | database CPU, average | 19.3% (19.0, 19.8, 19.2) | 17.4% |
  | stats p50 / p95 / p99 (ms) | 36 / 65 / 87 (p99 84 to 94) | **34 / 57 / 76** |
  | swipes p50 / p95 / p99 (ms) | 34 / 64 / 83 (p99 80 to 88) | 33 / 54 / 75 |
  | all requests p50 / p95 / p99 (ms) | 35 / 65 / 86 | 34 / 56 / 76 |

  The checks all passed (0 errors, 0 wrong answers in 84,032 reads, every accepted swipe stored). Redis showed 0 errors and a closed breaker. The hit rate matches a simulation of the request order (73% predicted for a 30 s TTL at this rate), so the model is usable for planning. The A3 runs vary by 0 to 2 ms at p50 and p95 and 8 to 10 ms at p99, so the p95 gain (about 8 ms) is outside the noise and the p99 gain (about 10 ms) is at its edge.
  - **Read it with care.** One run; the swipe latency improved as well (p95 64 to 54 ms) although swipes use neither Redis nor the read path, which one run cannot explain (less database contention on the servers' threads, or the conditions of that run). The database was at only 19% CPU at this rate, so the visible gain in latency is small; the cache is meant for the high rates, where the A3 database reached 100% CPU. That comparison (the step test on the new version) is still to be run.
- **The TTL is a trade of freshness for hit rate** (simulated from the order of `requests.csv`, stats reads only):

  | total requests/s | 1 s | 5 s | 30 s | 60 s | 300 s |
  |---|---|---|---|---|---|
  | 333 | 22% | 52% | 73% | 77% | 79% |
  | 1,000 | 43% | 68% | 79% | 81% | 83% |
  | 4,000 | 66% | 78% | 84% | 85% | 85% |

  Beyond about 30 s the gain is small. The ceiling (about 85% here) is an artifact of the finite read set: the test asks about 22,876 distinct skiers over and over, so a long TTL drives the hit rate toward 100% in a long run, which a larger real population would not show. Memory is no limit (about 33 MB for those skiers, 512 MB available). A 30 s TTL means a skier's stats can lag 30 s behind the database on top of the write lag; the test's expected answers hold at any TTL because its writes never touch the day and skiers that its reads use. The headline comparison should state the TTL used (the first run used 5 s in the smoke test, the measured run 30 s).
- **Shared in Redis (done, switch `REDIS_HOST`).** All the server's result caches (this one, the leaderboard at 1 s and active skiers at 5 s) can live in one Redis node (`ski-redis/`) instead of in each server's memory. Decision: the user wanted one shared cache. What it gives: one copy for the four servers (a key is loaded from the database once per TTL for the whole cluster, where four servers loaded it up to four times), and a Tomcat restart no longer empties it. How it is built: a `ResultCache` interface with two implementations (`TtlCache` in memory, `RedisTtlCache` in Redis, JSON values, expiry done by Redis with PX); the server uses Redis only when `REDIS_HOST` is set, so a server without it behaves as before.
  - **Redis must never make a request worse:** timeouts of 200 ms, a pool of 16 connections per server, and a circuit breaker (3 failures in a row, skip Redis for 5 s). Any Redis problem counts as a miss and the database answers, so a dead Redis costs about the same as no cache. `GET /metrics -> cache` shows `backend`, `redisBreaker`, `redisErrors`, `redisSkipped`.
  - **Cost:** one more node and failure point (only a cache, so the failure is slower reads, not errors), a network hop of about 0.2 to 1 ms on every cache read where a local hit took microseconds, JSON encoding of the values, and a node to deploy and secure (port 6379 only to the ingest nodes). The answer to "is it faster?" is not measured: it removes database reads, but each read now pays the hop.
  - **Not chosen:** a local cache in front of Redis (two layers, more staleness and more code, only worth it if the Redis hop shows up in the measurements); Redis persistence (it is a cache: after a restart the first requests read the database); ElastiCache (the lab may block it, and a container on a node is the same as the broker and the database).
  - **Behavior to know:** the TTL is set by whichever server loaded the key, so all servers see the same expiry (the old per-node copies could differ by up to the TTL). `maxmemory` 512 MB with least-recently-used removal replaces `STATS_CACHE_MAX`, which is used only in the in-memory mode.
- **Stampede protection (done, per server).** When a key is missing and many requests ask for it at once, the first runs the query and the others on that server wait for its result (`SingleFlight`, used by both `TtlCache` and `RedisTtlCache`). Checked: 40 concurrent misses ran 1 query and 39 were counted as coalesced; a failed query gives every waiter the same error and is not remembered; a "not found" is shared too; a slow key does not block another key. A waiter gives up after 5 s and runs the query itself. `GET /metrics -> cache.coalesced` counts the requests that shared another's query. Limit: it is per server, so four servers can still run up to four queries for one expired key. Not measured on AWS.
- **Next:**
  - *Stampede protection across servers.* Done per server (above). What is left: a cache-wide lock in Redis (`SET lock:<key> NX PX`) so the whole cluster runs one query, not one per server. Cost: lock expiry, owner-only release, waiters that poll, a fallback when Redis is down. Probably not worth it for four servers. Alternatives: serve the old value while one request refreshes it (no waiting, a little more staleness), or refresh the known hot keys (the leaderboards) from a timer.
  - *A shared hit rate.* Done with Redis (above). Measure: hit rate with the in-memory and the Redis mode, and the latency of a hit in each.
  - *A backend per cache.* `REDIS_HOST` moves all three caches together. A setting per cache would keep the leaderboard (1 s, few keys) and active skiers in memory and only the per-skier stats (many keys, where a shared copy raises the hit rate) in Redis. Reason to do it: a Redis hit is slower than a local one (0.2 to 1 ms against microseconds). Evidence: only the measurement below. Idea.
  - *Cache `busiestDay(resortId)`.* A bug was found and fixed on 2026-12-15 (1.8): the query ran on **every** leaderboard request, even with `?day=` given, because it was the default argument of the parameter reader. It now runs only when `day` is missing. It is still uncached: the agent's tool calls often have no day, and the busiest day changes slowly, so 5 to 30 s would be safe. Small. Idea.
  - *The latest boards in Redis.* The server keeps them in memory (1.5). The consumer could also write each changed board to Redis (one hash per resort, field = day, flushed from a background thread every 100 to 250 ms so the swipe path is not slowed), so a restarted server has them at once and could send them to new subscribers. Costs: the consumer needs the Jedis dependency, the Redis address and a security-group rule. Not done; it only adds survival of a server restart.
  - *Let the client cache.* `Cache-Control: max-age` and an `ETag` on the answer. Idea. Cost: staleness the server cannot control after sending; useless for clients that do not cache (JMeter does not by default).
  - *Invalidate on write* (the consumer tells the servers which skiers changed, so a longer TTL stays fresh). Probably not worth it: it adds a broadcast on the broker, which is the bottleneck.

### 1.5 WebSocket leaderboard
- **Done.** The consumer publishes the leaderboard JSON only when the top-N changed, to a fanout exchange. Each server has its own private queue bound to it and pushes to its own subscribers with the asynchronous send. A client still receiving the previous message is skipped, since the next update is fresher.
- **Latest board kept on each server (done).** Each server remembers the latest board it received for every (resort, day) as the finished JSON text (`LeaderboardEndpoint.remember`, filled by `LeaderboardBackplane`); it does no calculation. A new subscriber is sent the stored boards of its resort when it connects (oldest update first, at most 30 boards, the most recently updated), instead of waiting for the next change. The snapshot is sent before the session is registered, so an older stored board can never overtake a newer push; a board that arrives in that short window is replaced by the next update. Checked with stub sessions (10 checks: nothing stored, two days, replacement of an older board, other resort not mixed in, the cap, a client that fails mid-snapshot, the broker path, a malformed message).
  - **Limits:** a server that has just restarted holds nothing until boards arrive; the boards are only what the consumer built since it started (not restored from the database); a resort's subscribers get the boards of every day (the client filters by `dayID`).
  - **Cost:** at most (resorts x days) small JSON strings in memory per server.
- **Why a copy per server:** subscribers are spread over the four servers and a server can push only to its own connections. A shared queue would give each update to one server only. Cost: one small JSON per queue.
- **Decision:** the leaderboard stays a WebSocket, with no GET endpoint added just to have something to cache. (`GET /resorts/{id}/leaderboard` exists only as a tool for the agent, 5.3.)
- **The path value is validated (done, 2026-12-15).** `/leaderboard/{resortID}` accepts only `1` to `10`, written plainly (`07` is rejected, since the consumer's board keys are plain numbers); anything else is closed with code 1008. Before, every distinct value added a permanent entry to the subscriber map. Checked with 11 cases in `LeaderboardSnapshotCheck` (21 checks in all).
- **Known gap: no keepalive on this socket.** The concierge socket pings every 55 s, but `/leaderboard/{resortID}` sends nothing while a resort is quiet, so the ALB (idle timeout 120 s) can close the connection. `SubscribeClient` reconnects with backoff; a client that does not would silently stop receiving. Fix: a timer in `LeaderboardEndpoint`, the same pattern as the concierge's pinger (a ping every 55 s). Not built.
- **Next:**
  - throttle the broadcast to at most one update per resort every 100 to 250 ms. Cost: up to that delay on the live board. Needs a WebSocket load generator to measure.
  - a `?day=` filter on the WebSocket path (or filtering by `dayID` on the server), so a subscriber of a resort does not receive every day's boards. Idea.
  - restore the consumer's boards from the database when it starts. Today they are rebuilt only from swipes since the start, so after a consumer restart a board can be smaller than the true standings. Needs the skiers' day totals (a query per (resort, day), or loading a skier's total on that skier's first swipe). Idea.

### 1.6 Four identical ingest nodes behind a sticky ALB
- **Done** (from Assignment 2): port 80, context `/ski-servlet`, idle timeout 120 s, health `/ski-servlet/health`, rolling deploy script, one node at a time.
- **Not chosen:** more servers. Measured: the broker is the bottleneck, so more servers would not raise the end-to-end rate.

### 1.7 Cheaper event ids
- **Next (idea).** The server creates a random UUID per swipe (`UUID.randomUUID()`), which uses a secure random generator that can contend at thousands of calls a second per node. A time-ordered or thread-local id would be cheaper, and an ordered id also makes `processed_event` inserts more sequential in the index. Cost: ids must stay unique across servers (keep a server id in them). Measure: servlet CPU at the same rate.

### 1.8 Fixes from a code review (2026-12-15)
A read-through of the server, consumer, database, broker and Redis code found these; each was fixed and has a check or a reason.
- **The busiest-day query ran on every leaderboard request** (1.4). Fixed in `ResortServlet.resolveDay`: the query runs only without `?day=`; a day that is not a number or outside 1 to 366 is a 400. `tools/ResolveDayCheck.java`, 9 checks.
- **`JobWaiter`'s poller thread could die silently.** It caught only `SQLException`; any unchecked exception ended the only thread that answers or expires waiting concierge questions, so every held question hung and, after 200, the server refused new ones. Now the poll step and the loop catch runtime exceptions, and the expiry step still runs when every poll fails. Three new checks in `JobWaiterCheck` (21 in all), one of which failed on my first version of the fix (an exception before the expiry loop starved it).
- **`skierID` and `dayID` are normalized** like `resortID` (`007` and `7` are one skier; the consumer keys its totals and the live board on these strings while PostgreSQL stores numbers), and the day must be 1 to 366 (it was only checked to be an integer). `tools/UrlNormalizeCheck.java`, 13 checks. The season is still not carried in the event: two seasons would be summed. Adding it is a schema change; the project uses one season.
- **The rate limiter trusted the caller's `X-Forwarded-For`.** It used the first entry, which the client controls (the load balancer appends the real address last), so a client sending a random header was never limited and could fill the bucket map. Now the last entry is used (`util/ClientAddress`), and the idle sweep of the map runs at most every 10 s instead of on every request once the map passed 10,000 entries. `tools/ClientAddressCheck.java`, 12 checks.
- **The leaderboard WebSocket path was unchecked** (1.5) and **the backplane could leak a broker connection** if Tomcat stopped while it was connecting: the connection is now stored and checked against `stopped` under one lock. Not run against a broker; the window is small.
- **Checked and not a bug:** the concierge WebSocket stores the client address in the endpoint config's user properties, which looked shared between handshakes. Tomcat gives each handshake its own copy (`WsPerSessionServerEndpointConfig`, confirmed in the Tomcat 10.1 jar; Tomcat 9 is believed to work the same, not inspected).
- **Left as design choices, not changed:** swipes can be lost after a `201` (2.2, 2.6), the consumer's control endpoints (`/reset`, `/dbconfig`, `/dlq/replay`) have no authentication and rely on the security group (port 8081 open only to the admin's address), and the season is not in the event.

---

## 2. Queue (RabbitMQ)

### 2.1 One durable queue per resort, topic exchange
- **Done.** `resort.1` to `resort.10`. Settings: message TTL 60 s, maximum length 100,000, overflow drop-head, consumer prefetch 100, memory watermark raised on the small node: 0.5 on the first node (set by hand inside the container and lost when the container was re-created), **0.7** (about 1.4 GB of 1.9 GB) on the rebuilt node of 2026-12-15, with `vm_memory_high_watermark_paging_ratio` 0.8, from a config file on the host that the container mounts (`ski-rabbitMQ/rabbitmq_run.sh`) and a 2 GB swap file on the node. Above about 0.75 the kernel may kill the broker.
- **Why:** it partitions the load and keeps the order inside a resort, which the aggregators rely on.
- **Cost:** under an overload longer than about 60 s the oldest messages are dropped without an error (this caused the first failed 30-minute attempt, before backpressure was added, 3.4).

### 2.2 Swipes are not persistent and have no publisher confirms
- **Done.**
- **Why:** persistence and confirms cost broker CPU, and the broker CPU is the limit.
- **Cost:** a broker restart loses the queued swipes, and the sender is not told when a message is dropped. The concierge queue is the opposite (durable, persistent), because it is low rate and each job matters. The whole availability and durability choice for this queue is argued in 2.6.

### 2.3 The broker is the measured bottleneck
- **Finding:** at 11 to 12k swipes/s the node's 2 vCPUs were at 98 to 100%, ahead of the database. We accepted it; the lab's instance size was not changed.
- **Memory came close to the old watermark** in the 1M-swipe stress run of Assignment 3: the broker's container reached 1,002 MB, right at 0.5 of 2 GB, so publishers may have been blocked for a moment (not visible in the samples). This is why the rebuilt node uses 0.7.
- **In the mixed JMeter workload the broker is not the limit** (2026-12-15): at 10,000 requests/s the broker node averaged about 51% CPU with a container memory of at most 408 MB, while the database reached 83%. The broker's CPU limit applies to the swipe-only test.
- **Next, in order of effort.** Broker CPU is spent per message, so fewer or cheaper messages help most.
  - *Direct exchange instead of topic.* The swipe exchange is a topic exchange (`SkierServlet.java:128`) but the routing key is always exactly `resort.N`, which a direct exchange does as well with a cheaper match. Evidence: a fact in the code; the gain is small. Cost: the exchange must be deleted and recreated at deploy. Measure: broker CPU at the same swipe rate.
  - *Smaller messages.* Each swipe is JSON with a UUID string, a timestamp string and a server id. A shorter encoding lowers parse, copy and network cost. Idea. Cost: a format change that the servers and the consumer must agree on, and it is less readable in the broker's UI. Measure: broker CPU and the consumer's parse time.
  - *Batch swipes into one message.* A server packs the swipes for one resort that arrive within a few milliseconds into one message; the consumer unpacks it. Fewer messages, acks and syscalls on the broker. Idea. Cost: the POST waits for its batch, adding up to the window to every request; the gain is limited because swipes split over 10 queues; a server dying with an open batch loses it. Measure: broker CPU and POST p99 for windows of 2, 5 and 10 ms.
  - *A bigger broker node,* if the lab's cap allows (for example 4 vCPUs). The most direct fix; costs money and the cap.
  - *Kafka* (2.5), kept for last.

### 2.4 The concierge shares the broker
- **Done.** Concierge jobs run at tens per second against 12k swipes per second, so sharing the node is fine as long as the two load tests do not run together.

### 2.5 Kafka instead of RabbitMQ
- **Not chosen for now.** For the swipe stream it is plausible: 10 partitions keyed by resort match the aggregators and a log handles more messages per CPU; untested here. For concierge jobs it fits worse: durations vary from 1 s to 15 s and a partition reads in order, so one slow job blocks the ones behind it, while RabbitMQ acknowledges each message on its own with prefetch 1. It would touch the servlet, consumer, DLQ, leaderboard backplane and deployment, and change the Assignment 3 comparison.

### 2.6 The broker is a single point of failure: a deliberate "telemetry-style" tradeoff
- **Done (the choice).** One broker node, non-persistent swipe messages, no publisher confirms, fast automatic recovery, and honest 503s while the broker is down.
- **Why this is a legitimate choice.** A lift swipe is a high-rate, low-value event: thousands a second, each worth little on its own, and the totals tolerate a small loss. Industry treats this kind of data (telemetry, clicks, sensor readings) differently from payments or orders, which must not be lost. For telemetry, many systems choose cheap at-most-once delivery over replication, because replication and persistence cost throughput. Here the broker CPU is already the measured limit (2.3), so paying that cost for every swipe would lower the rate. The choice is acceptable only when it is written down as a choice, with its costs, which is what this section does.
- **What is already in place for recovery:**
  - the broker restarts by itself (`docker run --restart unless-stopped` in `ski-rabbitMQ/rabbitmq_run.sh`), unless it was stopped by hand;
  - each server reconnects to the broker without a Tomcat restart (`ChannelPool`: up to 3 attempts, 1 s cooldown between failures), and answers **503 "message broker unavailable"** while the publish fails, so a client can retry;
  - the consumer uses the client library's automatic recovery with topology recovery (re-check every 2 s) and re-registers its consumers; a message redelivered after a reconnect is skipped by `processed_event`.
- **What is lost, and what is not.** The swipes queued in the broker at the moment of a crash are lost (up to 100,000 per resort queue at the limit), and the sender is not told. Ingest stops while the broker is down. Nothing already in the database is affected.
- **Gaps to state in the report.**
  - The 503 only helps if the client retries; whether the load client resends a swipe is the client's side, and those requests count as failures in a test.
  - **Never tested:** a real broker crash against this code. A direct check: `docker stop rabbit` during a load run, then `docker start rabbit`. Expected: some 503s, then recovery with no restart of the servers or the consumer.
- **What industry does instead, and why we did not.**
  - *Replicate the broker across machines and availability zones:* Kafka with replication factor 3 and `acks=all`, RabbitMQ quorum queues on a 3-node cluster, or a managed service (SQS, Kinesis, Pub/Sub, Amazon MQ multi-AZ). Not done: it needs more nodes, the lab limits nodes and blocks managed services (as it blocked RDS), and replication costs CPU on a broker that is already the limit.
  - *Make the producer safe while the queue is down:* an idempotent producer with confirms and retries, an **outbox** (write the event to the producer's own database, publish it later), local buffering, or fast failure with `Retry-After`. We have the last one and the idempotent receiver; the others are in the options below.
  - *A degraded path,* such as writing straight to the database while the queue is down. Not built.
- **Options for later, in order of cost:**
  1. **Publisher confirms** (`PUBLISH_CONFIRMS=off|on`, a server switch; optionally `PUBLISH_PERSISTENT` as a second one): the server answers `201` only after the broker confirms, and returns 503 if no confirm comes. This makes the loss visible to the sender, so the client can retry. It does **not** survive a broker crash by itself (a confirm of a non-persistent message means "received in memory") and does not cover the queue's drop-head. It costs a round trip per POST and broker CPU. **Decided not to build for now.**
  2. **Quorum queue for the concierge job queue only:** low rate, so replication is cheap there, and it gives a real high-availability example.
  3. **Two brokers with failover per resort:** each resort has a primary broker; if it is down the servers publish that resort to the other broker, and the consumer reads the queues on both. Ingest continues through a broker failure, and only the queued messages of the dead broker are lost. Cost: the extra code of a two-broker split (two connections and pools per server, a resort-to-broker map that must be identical on servers and consumer, the leaderboard and concierge exchanges needing a home on one or both) and failure detection; ordering within a resort can interleave during a failover (totals are not order-sensitive).
  4. **A replicated cluster (Kafka, or a 3-node RabbitMQ):** the production answer; a large change (see 2.5).
- **Rejected as a fix:** holding the request until the **consumer** acks. It makes the POST synchronous with the consumer and removes the benefit of the queue, and the consumer acks before the database write, so the ack would not mean "stored" anyway.

---

## 3. Consumer

### 3.1 Write-behind: acknowledge after the in-memory update, write later
- **Done.** A worker parses the swipe and hands it to the resort's aggregator. After the in-memory leaderboard is updated and the swipe is buffered in a DbWriter, the message is acknowledged (cumulative ack, `multiple=true`, so one ack covers many messages).
- **Why:** ingest never waits for the database; the leaderboard stays live when the database is slow; throughput comes from batching.
- **Cost:** swipes acknowledged but not yet flushed are lost if the consumer crashes. With `synchronous_commit = off` the database adds a small crash-loss window.

### 3.2 Three kinds of thread pool
- **Done.** 10 push-consumer workers (one queue per resort; the broker pushes, the consumer does not poll) parse and call 10 single-thread aggregators (a resort always maps to the same aggregator). Two DbWriters, chosen by `resortID.hashCode() % 2`, each have their own flusher thread, buffer, backoff and breaker.
- **Why:** one owner per resort keeps the order and needs no locks; receiving, aggregating and writing cannot block one another.
- **Not measured on its own:** the effect of two writers against one.
- **Next:** a second consumer node, with the resorts split between consumers. Useful only if the consumer, not the broker or the database, becomes the limit; the current evidence says otherwise.

### 3.3 Batch size and flush interval: 500 swipes or 100 ms
- **Done**, tunable at runtime (`POST /dbconfig?batch=N&flushMs=M`). Measured with five full 500K runs:

| batch / flush ms | swipes/s | events per flush | staleness p50/p95 ms | peak queue |
|---|---|---|---|---|
| 100 / 100 | 10,431 | 139 | 50/200 | 642 |
| **500 / 100** | 9,726 | 397 | 100/200 | **11** |
| 1000 / 500 | 9,933 | 903 | 200/999 | 340 |
| 5000 / 500 | 11,157 | 3,006 | 1,000/1,990 | 6,075 |
| 5000 / 1000 | 11,674 | 3,578 | 2,000/19,261 | 25,701 |

- **Why 500/100:** the larger batches gain a little throughput but have 5 to 100 times more staleness and much deeper queues. Cost: fewer rows per transaction than the biggest batch.

### 3.4 Backpressure and a 1 GB heap
- **Done.** When a writer's buffer reaches 50,000 swipes, `add()` waits. Memory stayed flat in the 30-minute run (739 to 741 MB).
- **Cost:** when the database is slow, the consumer slows down and the queue grows; the queue's TTL and maximum length become the safety net.

### 3.5 Idempotent writes with `processed_event`
- **Done.** Each flush inserts the event ids with `ON CONFLICT DO NOTHING RETURNING` and applies the aggregates only for new ids, in the same transaction, so "stored" and "counted" are one fact. A duplicate skips every table. This is needed because delivery is at-least-once.
- **Cost:** one extra row per swipe (about 140 bytes with the index). **Gap:** no direct duplicate-event test was run.
- **Next, prune `processed_event` (a real, growing problem).** Nothing deletes it (`schema.sql` says "pruning old ids is future work"). The 30-minute run left about 13.5 million rows, roughly 1.9 GB, in the database whose memory working set was the earlier bottleneck, and every flush probes a bigger index. Duplicates only arise from redelivery within seconds (the queue TTL is 60 s), so only recent ids are needed. Options: partition by time (for example hourly) and drop old partitions (the key must then include the time column; the event carries a timestamp and a duplicate has the same one), or a periodic `DELETE` (simpler, but creates dead rows). Cost: a duplicate later than the window is counted twice (choose an hour or more); the DLQ replay of an old batch must be inside the window, which has to be documented. Measure: table and index size and buffer hit rate after a 30-minute run, and flush time p50 in the second half.

### 3.6 Failure handling: retries, breaker, dead-letter queue
- **Done.** A failed batch is retried with exponential backoff (100 ms doubling to 5 s). Each DbWriter has its own circuit breaker (3 failures in a row, 5 s cooldown). A batch that keeps failing is published to `skitrak.dlq` as a new message through the channel pool and the original is acknowledged. Replay is by hand: `POST /dlq/replay?max=N`.
- **Why a new publish, not a nack:** a nack would put the message back into the same queue to fail again, and the resort queues have fixed arguments.
- **Cost:** a person decides when to replay; a dead-lettered batch is not visible to reads until then.
- **Not chosen for now:** automatic replay (decision: "leave it as is for now").

### 3.7 In-memory leaderboard per resort
- **Done.** The aggregator keeps the top-N per resort and returns the JSON only when the top-N changed, so most swipes cause no broadcast.

### 3.8 Fixes from the code review (2026-12-15)
- **A worker that failed to start was never retried** (the error was swallowed in `startWorkers`, for example after a broker blip during a rebalance), so its queues kept no consumer while the process stayed up. Each worker now records `consuming`; the monitor tick starts any worker that is not consuming, and `/health` is unhealthy until it is.
- **`/health` could hang during a rebalance.** `monitorTick` holds the pool lock while it waits up to 10 s for in-flight handlers, and `/health` took the same lock; the server's HTTP executor had one thread, so a single stuck call also blocked `/reset` and `/dbconfig`. Now `/health` reads a volatile snapshot of the workers and the queue-depth statistics have their own lock, and the control server has 4 threads. During a rebalance `/health` answers 503 at once instead of hanging. Compiled and deployed; not tested against a broker during a rebalance.

---

## 4. Database (PostgreSQL 16 in Docker; a t3.large, a t3.medium on the rebuilt stack)

### 4.1 Self-hosted, sized for memory
- **Done.** RDS was denied by the lab policy. The 2 GB node was too small: random writes into six indexes need the working set in memory. On 2 GB the sustained rate fell from 7,400 to 4,500 swipes/s within 12 minutes and the first 30-minute attempt lost data; on 8 GB with `shared_buffers` 2 GB it held 7,400 swipes/s. A t3.large has the same 2 vCPUs as a t3.small; only the memory differs.
- **Final result:** 30 minutes at 7,500 swipes/s, 13,469,892 sent = 13,469,892 stored, no failures.
- **On the rebuilt stack (2026-12-15) the lab no longer allowed a t3.large:** a **t3.medium** (2 vCPU, 4 GB) was used with `ski-database/postgresql_tuning_4gb.sql`: `shared_buffers` 1,536 MB (40%), `effective_cache_size` 3 GB, `maintenance_work_mem` 256 MB, `wal_buffers` 64 MB, `work_mem` 8 MB, the WAL settings unchanged, a container with `--shm-size=512m` and a 2 GB swap file. It fits the JMeter workloads (a starting database of 500,000 swipes plus a few million aggregated rows): the memory used was at most 1.4 GB, I/O wait at most 0.8%, and the cache hit ratio at least 0.9995 once warm. It is **not** meant for the 13-million-swipe endurance run, which is what needed 8 GB. Measured capacity of the Assignment 3 version on it: at least 10,000 requests/s (7.1), with the database the busiest node (83% CPU average at that rate).

### 4.2 Tuning
- **Done.** `max_wal_size` 4 → 12 GB (forced checkpoints every 3 min with 4 GB, every 11 min with 12 GB; stalls in 30 minutes fell from about 9 to 3); `synchronous_commit` off, `wal_compression` on, `work_mem` 16 MB, `checkpoint_timeout` 15 min.
- **Cost:** 12 GB disk and a longer crash recovery; a crash can lose the last fraction of a second of commits; the CPU cost of `wal_compression` after a checkpoint was not tested.
- **Next, autovacuum for the hot tables.** Heavily updated tables leave dead rows, and the default thresholds scale with table size and can lag. Lower `autovacuum_vacuum_scale_factor` on `skier_day`, `swipe_second` and `skier_minute`. Evidence: none yet; check `n_dead_tup` and `last_autovacuum` after a long run. Cost: more background I/O on a node that is already the write limit.

### 4.3 Aggregate tables (six)
- **Done.** `skier_day`, `skier_lift`, `skier_resort`, `swipe_second`, `skier_minute`, `processed_event`. One row per key, not per swipe; a batch is merged by key before it is written (20 swipes of one skier on one day become one update).
- **Why:** the queries are fixed (four core, four analytics), and each needs one view of the data. The tables stay small and fit in memory. About 20 transactions a second carry about 30,000 row changes a second.
- **Cost:** per-swipe history is not kept.
- **Primary key of `skier_day`:** `(resort_id, day_id, skier_id)`. All three identify a row (the upsert relies on it); resort and day come first because the leaderboard filters on them.
- **Next, check the writes.**
  - *Do the upserts become multi-row statements?* The consumer sets `reWriteBatchedInserts=true` and sends each table's rows with `addBatch`/`executeBatch` as `INSERT ... ON CONFLICT DO UPDATE`. The driver rewrites simple inserts into one multi-row statement; I did not confirm that it does so for `ON CONFLICT`. Check with `pg_stat_statements` (calls per flush). If not, send each table's rows as `INSERT ... SELECT * FROM unnest(...) ON CONFLICT ...` (as `processed_event` already does). Cost: a rewrite of the five upserts and a test of the totals. Measure: flush time p50 and the database CPU.
  - *Heap-only tuples.* `skier_day` is updated constantly. PostgreSQL updates a row cheaply in place (HOT) only if no indexed column changes. `vertical` is in the leaderboard index `(resort_id, day_id, vertical DESC)`, so these updates are probably not HOT and each writes into three indexes. Check `n_tup_hot_upd` against `n_tup_upd` in `pg_stat_user_tables`. A lower `fillfactor` will not fix it; a different leaderboard index design (only `(resort_id, day_id)`, sorting a day's rows) would allow HOT at the cost of a slower leaderboard query. A tradeoff: measure before touching.
  - *`COPY` for `processed_event`,* only if the insert turns out to be the slow part. Cost: `COPY` has no `ON CONFLICT`, so it needs a temp table first.

### 4.4 Secondary index on `skier_day (skier_id)` (assignment optimization 2)
- **Done, toggle** (`SKIER_DAY_INDEXES=on|off` in the consumer, which creates or drops at startup; `indexes_off.sql` and `indexes_on.sql` switch a live database without restart, so the loaded data stays).
- **Why:** `skierStats` filters only on `skier_id`, and the primary key cannot serve that filter (a B-tree serves queries on its leading columns). Without the index PostgreSQL scans the whole table (about 413,000 rows after the 500K run); with it, it finds the skier's roughly 5 rows. The index is not unique: a skier has several rows (about 4.7, one per resort and day).
- **Measured** (dropping and re-adding): skier stats **41 → 1.8 ms**. With the leaderboard index `(resort_id, day_id, vertical DESC)`: leaderboard 22 → 1.5 ms. Ingest was 11.3k vs 11.4k swipes/s with and without, so the write cost was not visible.
- **Measure it with the cache off,** because the cache hides the effect. Not measured on AWS yet.

### 4.5 Materialized views for analytics
- **Done.** `mv_skier_totals`, `mv_resort_totals`, `mv_participation_runs`, `mv_participation_resorts`, refreshed every 10 s with `REFRESH ... CONCURRENTLY`.
- **Measured:** top skiers 328 to 499 → 3.7 ms; top resorts 297 to 498 → 1.3 ms; participation 535 to 923 → 5.6 ms.
- **Cost:** analytics up to 10 s old; each refresh costs about 2.5 s of database time.

### 4.6 Backup and restore
- **Done (Assignment 3).** A restore test script exists (`backup_restore_test.sh`); the policy is in the Assignment 3 report.
- **Scheduled backups to S3 (a teammate's feature, `ski-database/backup/`, deployed on 2026-12-15).** Every 6 hours (00:00, 06:00, 12:00, 18:00 UTC, a systemd timer; a run missed while the node was off happens at the next boot) `pg_backup.sh` takes a consistent `pg_dump -Fc` inside the container, writes a manifest (size, SHA-256, row counts, index and view names) and copies the dump and then the manifest to S3; a backup exists only if its manifest does, and any failure exits non-zero and leaves no manifest. `pg_restore_verify.sh` restores a backup into a fresh PostgreSQL on another machine and checks the SHA-256, the schema, every table's row count, the preloaded day's totals, and the skier stats and leaderboards against the JMeter test's expected answers; recovery time = fetch + start + restore. A backup-impact test (`impact/`) compares JMeter runs with and without backups (measured only on a laptop so far: 2.2 to 2.8 s per backup at 1,000 requests/s, no visible difference in throughput or errors).
- **On AWS (2026-12-15):** installed on the database node, one backup taken by hand while idle: **90.4 MiB** (about 3.8 million aggregated swipes), `pg_dump` 14.2 s, upload 2.9 s, 21 s from start to finish, 4.9 s of CPU; dump and manifest in the bucket. **The restore check has not been run on AWS yet.**
- **Constraint of this account:** the lab user may not attach an IAM role (`iam:PassRole` is denied, and only unsuitable roles are listed), so S3 access uses the lab's **temporary credentials** in `~/.aws/credentials` of `ec2-user` on the node. They expire with each lab session, so after a restart they must be pasted again or the timer's backups fail; a real deployment would use an instance role with only put, get and list on the one bucket. The bucket name contains the account number and stays out of the repository.
- **Operating rule:** stop the timer during load tests (`sudo systemctl stop ski-backup.timer`) and start it afterwards; a dump takes the database's CPU for 15 s.

---

## 5. Concierge, server side (interface to the agent)

The agent and model are the teammates' part. These are the decisions on our side. The contract is `HANDSHAKE_AGENT.md`.

### 5.1 A downstream job behind a queue
- **Done.** No request thread blocks on the model: a job row is inserted, a message goes to the durable queue `concierge.jobs`, and the answer comes back asynchronously.
- **Not chosen:** a second queue between agent and model (the queue in front of the agent already decouples; a queue in the middle only adds a second wait and hides a slow model).

### 5.2 Front door: WebSocket only
- **Done.** The user talks to the server over `/concierge-ws`; the server talks to the agent through the queue. Events: `connected`, `queued`, `answer`, `timeout` (504 with job id), `error` (400, 429, 503). Up to 5 open questions per connection; a message over 8 KB closes the connection; a bounded outbox of 200 per connection (a slow client is closed, not waited for); a ping every 55 s against the ALB idle timeout; the rate limiter uses `X-Forwarded-For`.
- **The HTTP `POST /concierge` was removed.** Two read-only GETs stay: `GET /concierge/{jobId}` (a late answer) and `GET /concierge/status` (counters).
- **Not chosen:** a WebSocket from the server to the agent (couples the servers to the agent's address, no buffer for bursts, loses the request if the agent crashes, breaks every connection on an agent restart); a WebSocket from the user to the agent (no queue, a public agent node, authentication and abuse protection needed there).
- **Not chosen: Server-Sent Events (SSE) instead of the WebSocket.** SSE is the usual transport for streamed LLM output: one plain HTTP response that stays open while the server writes events, with reconnect built in. It was considered and rejected for these reasons:
  - Its main benefit is not present. The model is a mock with fixed output and the agent returns the whole answer in one message, so there are no tokens to stream. The stream would carry `queued` and one `answer`, which the WebSocket already does.
  - The question needs a request body, and `EventSource` can only send a `GET`. SSE would need either a `POST /concierge` answered with a stream (the route we removed, read with `fetch` and a hand-written parser) or two requests (`POST`, then `GET .../events`).
  - Two requests break routing. The waiting list and the answer notification (routing key = `serverId`) assume the answer returns to the server that holds the question; a stream that lands on another server has no waiting entry and would fall back to reading the database, which `CONCIERGE_NOTIFY=only` removes.
  - One WebSocket carries up to 5 open questions tagged by `requestId`. With SSE every question is its own connection: more open sockets, and the per-connection limit changes meaning.
  - The leaderboard uses a WebSocket anyway, so the system would have two push mechanisms, and the WebSocket handler, the load tool, the load plan and the handshake text would all be reworked.
  - **Revisit if:** a real model streams tokens, or a client cannot use a WebSocket. Then the cleanest form is one `POST /concierge` whose response is the event stream; the agent would send chunk messages (`delta`, then `done`) to `concierge.results` and the final text would still be written to the job row.

### 5.3 Tools: two plain GET endpoints, no key
- **Done.** The agent reads `GET /skiers/{id}/stats` and `GET /resorts/{id}/leaderboard`. GETs are idempotent, so a retried call cannot double-count.
- **The `X-Agent-Key` was removed:** it only exempted the agent from the rate limiter and never protected data. The agent's calls are now rate limited like any client's, so raise the limits for a load test.

### 5.4 Time limits as one chain
- **Done.** Model call 3 s < agent limit 12 s < server wait 15 s < ALB idle timeout 120 s. The server's 15 s wait is the backstop if the agent is down: the user gets 504 with the job id.
- **Not chosen:** a client-chosen wait (abuse risk, more cases to test).

### 5.5 Return path: the agent writes the row, then sends the answer
- **Done, toggle** `CONCIERGE_NOTIFY=off|on|only`.
  - `off`: the server polls the job table every 150 ms (one query for all its waiting questions): about 27 light queries a second across four servers, and up to 150 ms of delay.
  - `on`: the answer is carried in a message to the server that holds the question (direct exchange `concierge.results`, routing key = server id); the poll is a slow 1 s fallback. Local test: median 470 ms (poll) vs 348 ms (notify).
  - `only`: like `on`, but the server never reads the job table to find answers: no polling. If the message is lost, one read of that job's row at the 15 s deadline answers from the database if the agent finished; else 504 with the job id.
- **Order rule:** write the row first, then send the message, then ack. Writing the row and pushing at the same time was rejected: two writes cannot be made atomic, so one can succeed while the other fails.
- **Cost of `only`:** a lost message costs up to the full 15 s of waiting, not 1 s. Local figures only; not measured on AWS.
- **Not chosen:** fanout of every result to all servers (each result delivered N times); Redis for results (a new node and failure point).
- **Next:** `LISTEN/NOTIFY` is the usual alternative to a result message; not needed now that `only` removes the polling.

### 5.6 Admission control and the job table
- **Done.** Rate limit (429 with `Retry-After`), a cap on waiting questions per server (200) and on the queue length (2,000), both answered with 503. The job row is inserted before the message is published, so the agent always finds it. The agent's finish update is `WHERE status IN ('queued','running')`, so a redelivered job is written once.
- **Estimated load** at 25 jobs/s: about 75 small writes and 130 small reads a second against about 35,000 row writes a second from swipes, so about 0.2% of the rows (an estimate, not measured).
- **Next, delete old `concierge_job` rows (a real, growing problem).** No code deletes them, and each row is updated twice, so dead rows accumulate. A scheduled delete of rows older than a day (or an hourly partition), optionally `UNLOGGED`. Cost: a late `GET /concierge/{jobId}` for a deleted job gives 404; `UNLOGGED` loses the rows on a database crash and they are absent from a replica. Measure: table size after a concierge load run and `n_dead_tup`. Also possible: drop the agent's `running` update, one write per job less.

### 5.7 The contract checked against the code, and the state of the agent (2026-12-15)
- **The server provides what `HANDSHAKE_AGENT.md` promises**, checked against the code: the durable queue `concierge.jobs` (durable, not exclusive, no arguments, persistent messages), the job message fields, `serverId` only with `CONCIERGE_NOTIFY` on or only, the row inserted as `queued` before the publish (a failed publish marks it failed and answers 503), the table's 20 columns, the direct exchange `concierge.results` with a private queue per server (30 s message TTL), 200 for `done` and 502 for `failed`, the 15 s wait, the shapes of both tool endpoints with their 404, 400, 429 and 503 answers. One bug was found (the busiest-day query, 1.8). Two small gaps: the user sees a WebSocket event `failed` (code 502) that section 6 of the handshake does not list, and a recap is forwarded with whatever question and ids the client sent although the handshake says they are ignored.
- **Deployed:** `CONCIERGE_NOTIFY=on` on all four servers; the queue and one result queue per server exist in RabbitMQ.
- **The agent in the repository is not functional.** `ski-agent` (a teammate's) imports a package `ski_agent.contracts` that does not exist (11 imports), so nothing imports; it has no consumer for `concierge.jobs`, no reads or writes of `concierge_job`, no answer message to `concierge.results`, no client for the model, no entry point and no deploy files. What exists is good work on the pieces around them: the tool client and registry (paths match the server), retries, a circuit breaker and deadlines, an LLM tool-calling loop with a context builder, conversation history, resort-information retrieval and a recap handler, with unit tests against fakes. It also describes its own `POST /concierge/jobs` with an event stream, which duplicates the server's front door. Until a worker is written, a question over `/concierge-ws` times out after 15 s. The agent and model nodes do not exist yet; the mock model could run on the agent node (localhost) or one lightly loaded server, not on all four.

---

## 6. Cross-cutting

### 6.1 Consistency model
Write-behind, so reads are eventually consistent: a lag of 0.2 to 0.5 s normally and tens of seconds in a stall (1.2). Decided and documented.

### 6.2 Where a swipe can be lost
Broker restart or drop-head (2.2), consumer crash between ack and flush (3.1), database crash with `synchronous_commit = off` (4.2). Each has a reason and a stated cost; the broker case is argued in 2.6.

### 6.3 Where protection lives
The server protects itself (rate limit, pool, breaker). The consumer protects the database (backoff, breaker, DLQ, backpressure). The queue is bounded (TTL, maximum length).

### 6.4 Infrastructure and method
- The ALB is deleted when idle: it costs about $0.54 a day even with its instances stopped, while stopped instances cost only their disks. A recreated ALB gets a new DNS name, set in one place (`ALB_DNS` in `ski-client/load-tests/nodes.env`).
- The codebase is organized by machine role: `ski-server`, `ski-rabbitMQ`, `ski-redis` (the shared cache), `ski-consumer`, `ski-database`, `ski-client` (the laptop side; tests belong to a teammate). Each has a README with the deploy steps.
- Every optimization that is measured before and after has a switch, so one build gives an honest comparison.
- Python virtualenvs, not system packages (PEP 668).
- Honesty rule: say what was not measured (the number of DB writers, the sustainable rate of the final setup).
- **Rebuilding on a new account (2026-12-15).** The whole stack was rebuilt from scratch on fresh nodes (each one a clean Amazon Linux 2023: Java 11 Corretto and Tomcat 9.0.121 with a verified checksum on the servers and the consumer, Docker on the database, broker and Redis nodes). Every service starts at boot (systemd units for Tomcat and the consumer; Docker enabled with `--restart unless-stopped` for the containers), shown by reboot tests of one node of each kind and by a real lab restart. The order that worked: database and broker, a connectivity test over the private addresses, the consumer (it waits for the queues the servers declare), the servers, then the ALB checks.
- **The lab stops instances at the session limit.** A 30-minute run was cut off after 25 minutes (0 errors up to then; then timeouts as the nodes went down) and had to be deleted and repeated. Public addresses change on every start; private ones do not; a recycled public address can trigger SSH's "host key changed" warning, which here was a stale entry (the machine's key matched the one saved for its old address). Check the timer before a long run.
- **Test tooling.** `ski-client/load-tests/monitor_run.sh <label> -- <command>` starts a sampler on every node and on the four servers (CPU, steal, memory, disk; plus the database's, consumer's and broker container's counters), runs the test, and collects the CSV files; each test's monitor folder is copied into its JMeter result folder. The JMeter framework (`ski-client/jmeter/`) checks every run: starting data present, every read equal to the expected answer, no 429s, errors under 0.1%, every accepted swipe stored, nothing dead-lettered, and the target rate reached; a run that fails a check or is incomplete is not used.
- **The preload is limited by threads, not by its rate setting:** 500,000 swipes with 20 threads at about 29 ms each ran at 675/s (12 minutes), whatever `PRELOAD_RATE` said. Threads needed = rate x response time.
- **The `t3` nodes lose CPU to the hypervisor in bursts** (steal up to 40 to 70% at times in the heavy runs). Fresh nodes have full CPU credits, so a result from a rested node may not repeat on a used one.

---

## 7. The optimizations done

| # | optimization | component | measured effect | tradeoff |
|---|---|---|---|---|
| 1 | Publish and return (no DB on the swipe path) | server | ingest independent of the database | `201` means queued, not stored |
| 2 | Write-behind (ack after in-memory update) | consumer | ingest does not wait for the database | unflushed swipes lost on a crash |
| 3 | Batch 500 swipes or 100 ms | consumer | 397 events per flush, staleness p95 200 ms, peak queue 11 | fewer rows per transaction than the biggest batch |
| 4 | Separate thread pools | consumer | ordered, lock-free leaderboard | not measured alone |
| 5 | Backpressure, 1 GB heap | consumer | stable at 50,000 buffered | producers wait |
| 6 | Idempotent writes, DLQ with backoff and breaker | consumer | duplicates and database failures handled | extra row per swipe; manual replay |
| 7 | Aggregate tables | database | small tables that fit in memory | no per-swipe history |
| 8 | Index `skier_day (skier_id)` (toggle) | database | skier stats 41 → 1.8 ms | disk and a small write cost |
| 9 | Materialized views | database | 297 to 923 ms → 1.3 to 5.6 ms | up to 10 s old; 2.5 s per refresh |
| 10 | PostgreSQL memory and WAL tuning | database | 7,480 swipes/s for 30 min; stalls 9 → 3 | RAM, disk, longer recovery |
| 11 | Result cache of leaderboard and active skiers | server | active skiers 40 to 130 ms → under 500 ms | up to the TTL stale |
| 12 | Cache of `skiers/{id}/stats` (toggle) | server | 2026-12-15: hit rate 74% at 333 req/s, DB transactions 480 → 142/s, stats p95 65 → 57 ms (one run, TTL 30 s) | up to the TTL stale |
| 13 | Read pool of 5 | server | 2,365 reads/s without hurting writers | lower read ceiling |
| 14 | Breaker and rate limiter on the read path | server | 503 in 1.3 ms instead of 2.0 s | some 429 or 503 |
| 15 | Per-resort queues, TTL, maximum length, prefetch | queue | per-resort order; bounded memory | silent drop in a long overload |
| 16 | Broadcast only when top-N changes, async send | leaderboard | most swipes cause no broadcast | slow clients skip an update |
| 17 | Answer carried in the message (`CONCIERGE_NOTIFY`) | concierge | local: 470 → 348 ms; no polling in `only` | lost message waits up to 15 s |
| 18 | Shared result cache in Redis (`REDIS_HOST`) | server | 2026-12-15: 0 Redis errors, answers correct (84,032 reads); one load per TTL for all nodes, survives a restart | extra node and hop; falls back to the database |
| 19 | Latest leaderboard kept on each server, sent to a new subscriber | leaderboard | not measured: a new subscriber has a board at once | up to 30 boards in memory per server; empty after a restart |
| 20 | Stampede protection per server (`SingleFlight`) | server | not measured: 40 concurrent misses run 1 query (checked) | up to 4 queries per expiry across 4 servers |
| 21 | Cache TTLs as settings (`STATS_`, `LEADERBOARD_`, `ACTIVE_CACHE_TTL_MS`) | server | hit rate by TTL simulated (1.4); 30 s used in the measured run | longer TTL = staler answers |
| 22 | Busiest-day query only when `?day=` is missing | server | removes one uncached grouped query from every leaderboard request (not timed alone) | none |
| 23 | Scheduled backups to S3 with a verified restore | database | 2026-12-15: 90 MiB dump in 14 s, 21 s in all; restore check not run on AWS | a dump costs the database 15 s of CPU; temporary credentials |
| 24 | Review fixes (poller, rate-limit key, id normalization, worker retry, `/health`) | server, consumer | each has a check (1.8, 3.8) | none |

### 7.1 Measured on the rebuilt AWS stack (2026-12-15)
Stack: 4 ingest servers (`t3.small`), RabbitMQ (`t3.small`, watermark 0.7), consumer, PostgreSQL on a `t3.medium`, Redis (new version only). Load from one laptop through the ALB (about 50 ms round trip); JMeter comparison workload (70% stats reads, 30% swipes) on a database of 500,000 starting swipes; every run below passed all its checks (0 errors, 0 wrong answers, every accepted swipe stored). Results: `ski-client/jmeter/results/<run>/`, with the node samples inside.

**Assignment 3 version (the baseline).**

| run | result |
|---|---|
| preload, 500,000 swipes, 20 threads | 675 req/s, 0 failed, p50 29 / p95 37 / p99 46 ms; consumer queue 0, p95 lag at most 20 ms; database at most 63% CPU, no extra checkpoints |
| baseline x3, 333 req/s, 5 min, 1,000 users | stats p50 36 / p95 65 / p99 84 to 94, swipes p50 34 / p95 63 to 65 / p99 80 to 88, all 332.9 req/s; servers 4 to 6% CPU, database 19%; spread between runs 0 to 2 ms at p50 and p95, 8 to 10 ms at p99 |
| 30 minutes at 250 req/s (465,049 requests) | no drift: p50 32 to 33, p95 47 to 48, p99 74 to 78 in every 5-minute block; database memory 993 → 1,166 MB, queue 0; the first minute had a cold database cache after the lab restart (hit ratio 0.85 → 0.98 within 40 s) |

| step test (target req/s) | achieved | p50 | p95 | p99 | database CPU avg (max) | servers CPU avg |
|---|---|---|---|---|---|---|
| 1,000 | 999.0 | 31 | 47 | 79 | 27% (75) | 6 to 13% |
| 2,000 | 1,999.1 | 31 | 45 | 270 | 38% (99) | 12 to 17% |
| 4,000 | 3,999.8 | 33 | 50 | 128 | 52% (98) | 19 to 27% |
| 6,000 | 5,999.3 | 35 | 57 | 222 | 63% (98) | 25 to 31% |
| 8,000 | 7,996.8 | 37 | 71 | 293 | 76% (100) | 26 to 37% |
| 10,000 | 10,113.5 | 45 | **274** | 424 | **83% (100)** | 28 to 45% |

All six steps kept up (achieved at least 95% of target, errors at most 1%, p99 under 1 s). The capacity is **at least 10,000 requests/s** (not found: the next step, 12,000, was run once with 1,500 users but that run was discarded, so there is no saved figure for it). The signs of the limit are at 10,000: the p95 jumps from 71 to 274 ms and the database is the busiest node (83% average, 100% peak), while the servers, RabbitMQ (about 51%) and the consumer (queue always 0) have room. The step at 10,000 on the earlier stack (2026-12-14, a `t3.large` database) reached only 84% of its target; the cause is not known (rested CPU credits on the new nodes are one candidate), so figures from the two stacks are not compared.

**New version (Redis, stats and leaderboard TTL 30 s, `CONCIERGE_NOTIFY=on`): see the table in 1.4** for the first baseline-style run. Not yet run: the other two baseline-style runs, the step test, the 30-minute run, and the 50/20/30 run with the leaderboard route (the comparison workload never calls it, so the leaderboard cache is not exercised by the numbers above).

---

## 8. Open items and what to do next

### 8.1 Open items

| item | what is needed |
|---|---|
| **Agent feature** | the worker is missing (5.7): the `contracts` package, a consumer for `concierge.jobs`, the job-row reads and writes, the answer message, a model client, an entry point and deploy files; then the agent and model nodes. Then the end-to-end test through `/concierge-ws` (the concierge JMeter plan is in `ski-client/jmeter/concierge/`). |
| Rest of the new-version measurements | two more baseline-style runs (spread), the step test beyond 10,000 (where A3's database saturated), the 30-minute run, the 50/20/30 run with the leaderboard route (1.4, 7.1); decide the TTL for the headline (5 s or 30 s) and state it |
| Restore check of the S3 backup on AWS | `pg_restore_verify.sh` from a machine with Docker and the AWS CLI (4.6); start the timer again after the tests |
| Backup credentials | temporary, re-paste after each lab restart; an instance role would remove this (4.6) |
| Narrow Redis's security group | port 6379 is reachable from the laptop and from the database, broker and consumer nodes; only the four servers need it |
| Baseline choice (Part A, Task 1) | the group's decision; the A3 stack numbers are in 7.1 |
| Measure `CONCIERGE_NOTIFY` off / on / only | needs the agent working |
| Duplicate-event test of `processed_event` | send the same event twice, check the totals |
| Broker crash test (`docker stop rabbit` during a load run, then start) | confirm the servers answer 503 and recover, and the consumer reconnects, with no restart (2.6) |
| One vs two DbWriters | not measured |
| Keepalive on the leaderboard WebSocket | a ping timer in `LeaderboardEndpoint` (1.5), so the ALB's 120 s idle timeout does not close a quiet subscription |
| Unit tests | none exist in the server or the consumer; the standalone checks in `ski-server/tools/` (`JobWaiterCheck` 21, `LeaderboardSnapshotCheck` 21, `UrlNormalizeCheck` 13, `ClientAddressCheck` 12, `ResolveDayCheck` 9, `CacheTtlCheck` 9, `RedisCacheCheck` 25) cover the waiter, the boards, the URL rules, the limiter key, the day parameter, the TTL settings and the Redis cache; `ConciergeSocket` and the consumer have none |
| Git | pushed up to the A3 runs of 2026-12-15; the TTL settings (`StatsDao`, `setenv.sh.example`, `README.md`, `CacheTtlCheck`), `IP_ADDRESS.md` and the new-version runs are not committed; `ski-client/load-tests/nodes.env` is still tracked although it is in `.gitignore` |

### 8.2 The next optimizations, in the order I would do them
0. **Finish the agent worker and run the end-to-end test (5.7)**: it is the one feature that does not work.
1. **Prune `processed_event` (3.5) and delete old `concierge_job` rows (5.6).** They fix growth that will show in any long run, and cost little.
2. **Check whether the upserts are multi-row (4.3).** It only needs a look at the statements, and a "no" gives a clear gain.
3. **Read replica (1.3) or cheaper broker work (2.3),** depending on whether the report's story is "reads hurt writes" (replica) or "the broker is the limit" (direct exchange, smaller messages, batching).
4. **Keepalive on the leaderboard WebSocket (1.5).** Small, and it is the one real failure case left in the live path.
5. **Measure the caches (1.4):** done for the new version against A3 at 333 requests/s (one run). Still to do: the step test of the new version (the point where the cache should matter), the in-memory against the Redis cache, and a 5 s against a 30 s TTL. Stampede protection per server is done. Only then decide on a backend per cache and the `busiestDay` cache.
6. Everything else in the "Next" lines above, as time allows.
