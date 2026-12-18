# AI Usage Reflection

The course expects us to use AI coding assistants and asks each of us to reflect on how we used them. Each team member
wrote their own section below, using the same headings. Chat transcripts are in [`transcripts/`](transcripts/), one
folder per member.

| Member | Main areas | Report sections |
|---|---|---|
| [Xingchen Liu](#xingchen-liu) | JMeter testing framework, Concierge performance testing, PostgreSQL backups to Amazon S3 | *(to be filled in)* |
| [Boyang Li](#boyang-li) | Ingest servers, RabbitMQ, consumer, PostgreSQL and Redis; AWS deployment; Assignment 3 vs 4 load comparison; Part A report | *(to be filled in)* |
| [Hewen Shen](#hewen-shen) | *(to be filled in by Hewen)* | *(to be filled in)* |
| [Ya Ji](#ya-ji) | Agent model gateway (resilience), stats and leaderboard tools, job worker and store, recap agent; Part B report | 6.1, 6.2, 6.6, 7, 9 |

---

## Xingchen Liu

**My parts:** the JMeter testing framework, the Concierge performance test, and scheduled PostgreSQL backups to Amazon
S3 with a verified restore. **AI tool:** Claude Code with Claude Opus 5.5.

### 1. Where and how I used AI

I used Claude Code heavily. It wrote almost all of the code for my parts: the JMeter test plans and their data checks,
the run and summary scripts, the backup and restore scripts, and their regression tests, and it ran them on a local copy
of our stack. I didn't hand-write this code. My role was to set the scope, review each plan
before anything was built, check the results, and push back when a check could pass when it shouldn't. At the start I
also used it to understand the team's code; it read the repository and drew an architecture diagram for me.

### 2. Suggestions I accepted, and why

- **Precise Throughput Timer.** Claude found that our JMeter timer works in whole milliseconds per request, so a target of
  4,000 requests/s actually ran at about 17,800/s. I accepted the switch to the Precise Throughput Timer because our
  capacity comparison depends on fixed request rates, but I still asked for a rerun of the failing 4,000/s case before
  it went into the PR.
- **Test data that writes can't change.** Reads ask only about skiers on one day, with exact expected answers computed
  from fixed starting data, while new swipes go to other skiers on another day. Every read can then be checked exactly,
  even with Redis caching in front of the database.
- **The cause of missing swipes.** After I stopped the consumer in a local test, 93 accepted swipes never reached
  PostgreSQL. I asked Claude to reproduce it with the logs kept. RabbitMQ expires queued messages after 60 s and has no
  dead-letter queue, and the loss matched the broker's expired-message counter exactly. That exact match is why I
  accepted it. Claude left the server code alone, since it belongs to a teammate.

### 3. Suggestions I rejected or had to correct, and why

- **An oversized test plan.** Claude's first plans ran JMeter from an EC2 instance, repeated every test three times, and
  listed many details to agree with teammates before building anything. The instructor requires JMeter to run on a local
  computer, so I rejected the EC2 load generator. I also asked Claude to build around the existing APIs instead of
  waiting for team input, because my teammates' optimizations were still changing.
- **A stand-in agent.** Before the agent existed, Claude offered to write a test-only stand-in. I declined, because times
  measured on a stand-in describe the stand-in, not our agent.
- **A backup check that could pass without a new backup.** I asked what happens if the first S3 listing fails and a
  later one finds an older backup. The run still passed, because a failed `aws s3 ls` looked the same as an empty
  bucket. Claude confirmed it with a failing test, switched to `list-objects-v2`, made a failed listing fail the run, and
  added a check on the backup's start time.
- **A cost that looked final but wasn't.** Claude marked the cost per 1,000 questions as provisional only when jobs were
  still running. I pointed out that missing job records also make it a lower bound. Now any missing record marks the cost
  PROVISIONAL, with the count.
- **A post-run check that trusted the wrong reply.** The two-turn and recap check accepted a reply that belonged to
  another request, or one JMeter had marked as failed, and could save it as the sample recap. I asked for both cases to
  fail, and for a warning when the recap's numbers conflict with the skier's stats.

### 4. Decisions and mistakes that needed my own judgment

- **Opt-in resets.** Claude's plan reset the database before every run. I made resets opt-in, because a reset empties
  every swipe table and teammates would run these scripts against our shared database.
- **Local results labeled as local.** Without access to the team's AWS account, I continued on a local PostgreSQL 16 set
  up like the EC2 one and labeled every result as a local measurement. Backups made no consistent difference to latency
  there, and I kept that wording instead of claiming they have no impact.
- **Watching the AI's own setup.** Claude's local runs once filled my disk with leftover Docker volumes and logs, and one
  of its own tamper tests silently never ran. Mistakes like these are why I asked for a small local test with each fix.

### 5. Transcripts

My complete Assignment 4 conversation with Claude Code, split by day:
[part 1](transcripts/xingchen-liu/part-1-dec10.md), [part 2](transcripts/xingchen-liu/part-2-dec12.md),
[part 3](transcripts/xingchen-liu/part-3-dec13.md), [part 4](transcripts/xingchen-liu/part-4-dec14-dec16.md),
[part 5](transcripts/xingchen-liu/part-5-dec18.md). Every prompt, reply and tool call is included, up to the export
itself. I removed IP addresses, the load balancer's name, email addresses, passwords and home-folder paths, and the
output of tool calls that read Claude's private notes about me.

---

## Boyang Li

**My parts:** the ingest servers, RabbitMQ, the consumer, PostgreSQL and the Redis cache, deploying the whole stack to
AWS, the Assignment 3 against Assignment 4 load comparison, and the Part A report. The agent, the model and the JMeter and
Concierge test frameworks are my teammates'. **AI tool:** Claude Code (Claude Sonnet 5.5 in the latest sessions).

### 1. Where and how I used AI

I used Claude Code for most of the implementation and analysis. It wrote the Redis stats cache and its container-free
checks, the conversation-id change in the server, the monitoring wrapper for the load tests, and the scripts that turn
result folders into tables and figures, and it drafted the Part A report from the results. It also deployed to AWS over
SSH, but only one step at a time, after I confirmed each step and was told what it would do on each node. I set the
scope, ran every JMeter test myself on my laptop, read the numbers, and committed and pushed myself.

### 2. Suggestions I accepted, and why

- **A server-made conversation id, checked per skier.** Claude recommended that the server create the id and refuse an id
  the skier does not own (400). I accepted because a client-chosen id would let one user read another's conversation.
- **A shared Redis cache with stampede protection and a breaker.** One Redis node holds one copy for all four servers, and
  any Redis problem counts as a cache miss, so Redis can slow a request but not break it. A cache inside each server would
  load every key up to four times per TTL.
- **The mock model on the agent node.** The lab allows 9 instances, so Claude suggested running the mock on the agent
  node, bound to 127.0.0.1. I accepted it and labeled every concierge result as using the mock.
- **Three runs per version and steady-state windows.** Claude proposed three baseline runs for each of A3 and A4 and
  measuring only after the warm-up, because single runs differ. I accepted it, and it is why we could say what the cache
  changes and what it does not.

### 3. Suggestions I rejected or had to correct, and why

- **A speed-up that was not real.** An early draft said the cache cut stats p95 from 65 to 57 ms. The three-against-three
  runs did not reproduce it: latency at 333 req/s is unchanged and the gain is in database load. We retracted the claim in
  the report and the design document.
- **A wrong Tomcat setting.** Claude said Tomcat's thread limit was 150. The server had no setting, so the default (200)
  applied; it was corrected before the change to 400. That test's JMeter folder was later lost, so the report does not
  quote any thread-pool result.
- **Explanations that did not hold.** Claude first blamed the 9,075 req/s shortfall at the 10,000 step on the 1,000 users
  (Little's law). The cause was not found, and the report now says so. When I asked why the A4 database used more memory,
  the first answer (more stored data) was wrong: the monitor showed the database only 26 MB larger but with 39
  connections instead of 24. The report now says "most likely the agent's connections", and that we did not check.
- **Touching a teammate's file.** While checking a script, Claude overwrote my local questions file. I had it regenerate
  the file and restored the script with `git checkout`, because it is a teammate's file.

### 4. Decisions and mistakes that needed my own judgment

- **Boundaries.** I told Claude not to touch the agent code, and I kept the commits and pushes for myself.
- **Secrets.** Once I pasted a private key into the chat instead of the AWS credentials. Claude refused to use or save it.
  The credentials went only to the database node over SSH, never into the repository or a printed log.
- **What the report claims.** I ended the step-test table at 11,000 req/s and wrote that the limit is most likely my
  laptop as load generator, since every node was idle and the ALB's own response time stayed under 20 ms. I did not credit
  the cache for the capacity gain alone, because the 11,000 step also used a larger thread pool. The A3 and A4 runs were
  on different days, so small latency differences are not attributed to the cache.
- **Lab limits.** I restarted the cluster before the 30-minute run so the lab's auto-shutdown would not cut it.

### 5. Transcripts

My Assignment 4 conversation with Claude Code, split by day:
[part 1](transcripts/boyang-li/part-1-dec8-dec11.md), [part 2](transcripts/boyang-li/part-2-dec12.md),
[part 3](transcripts/boyang-li/part-3-dec14.md), [part 4](transcripts/boyang-li/part-4-dec15.md),
[part 5](transcripts/boyang-li/part-5-dec16-dec17.md), [part 6](transcripts/boyang-li/part-6-dec18.md). Every prompt, every
visible reply and every tool call is included, in order. Long tool outputs are cut at 3,500 characters, and the contents of
files Claude wrote are not repeated. I removed IP addresses, the load balancer's name, email addresses, passwords, the
private key and AWS credentials I pasted, home-folder paths, and the output of tool calls that read Claude's private notes
about me. I also left out the summaries Claude Code generates when it compacts a long conversation.

---

## Hewen Shen

### 1. Where and how I used AI

I used Claude Code extensively throughout CS6650 Assignment 4 as a coding, testing, analysis, and writing assistant.

- **Implementation:** Inspected the existing architecture and implemented Python Concierge functionality, including the agent workflow, conversation history, context management, and RAG.
- **Code review and testing:** Audited implementation against assignment requirements, ran tests, investigated failures, and reviewed edge cases.
- **Performance analysis:** Analyzed JMeter results, worker logs, and CSV files to calculate latency and error metrics and verify test outcomes.
- **Report preparation:** Drafted, revised, condensed, and fact-checked Part B, including technical explanations, measurement tables, and figures.

I established clear boundaries: no access to the shared EC2 database, no exposed credentials, no changes to teammate-owned code or shared interfaces, and no commits or pushes. I reviewed Claude's work and made the final decisions.

### 2. Suggestions I accepted, and why

- **PostgreSQL conversation history and persistence timing:** I accepted the design of storing conversation messages in PostgreSQL so the agent could support follow-up questions across jobs. We also moved history saving out of the orchestrator and placed it after `JobStore.finish()` successfully marks the job as done. This prevents a failed or retried job from leaving conversation history inconsistent with the final job result. I also accepted bounded history reads and saves so slow database operations would not block job completion indefinitely.
- **Context management and trimming:** I accepted the 32,000-character context budget and the trimming strategy: remove older complete conversation turns first, then replace older tool results, while protecting the current question and latest results. This keeps requests bounded without unnecessarily losing the most relevant information.

### 3. Suggestions I rejected or had to correct, and why

- **The combined workload definition:** Claude initially interpreted the combined scenario as running a slow model and rate limiting together. I corrected it using the instructor's clarification: a degraded model while the Part A swipe pipeline was under load. The distinction mattered because the test was intended to demonstrate that swipe operations remained stable.
- **The `friend_id` field:** I reconsidered keeping `friend_id` after reviewing the actual project architecture. Although the assignment example mentioned comparing with a friend, the project had no corresponding friend/user data model. I questioned whether the field provided real functionality and whether it was worth adding to the job interface.

### 4. Decisions and mistakes that needed my own judgment

- **Designing conversation identity:** I identified that using `skier-{skierID}` as the fallback conversation ID could not distinguish separate conversations belonging to the same skier. I proposed having the Java Server generate a UUID for each new conversation, while keeping `jobId` as a separate ID for each individual job. I also considered conversation ownership validation and backward compatibility.

- **Choosing the database integration approach:** I proposed switching from `postgres:16` to `pgvector/pgvector:pg16` to support RAG without introducing a separate database. The proposal kept existing SkiTrak data and Concierge data in separate schemas within the same PostgreSQL database. I also identified that this infrastructure change needed coordination with the database owner.

- **Verifying implementation and test evidence:** I did not treat passing tests or AI-generated explanations as sufficient proof. For example, after six tests failed following the publish-before-history-save change, I checked whether the new execution order was intentional before updating the tests. I also required load-test analysis to account for both rate-limit failures and Mock LLM timeouts rather than accepting an incomplete explanation.

### 5. Transcripts

My complete Assignment 4 conversations with Claude Code, split by part: [Part 1](transcripts/hewen-shen/part-1-dec13.txt), [Part 2](transcripts/hewen-shen/part-2-dec14-dec18.txt).

---

## Ya Ji

**My parts:** the shared layers of the agent in `ski-agent`: the model gateway and its resilience (timeouts, retries
with backoff and `Retry-After`, circuit breaker, cost metering), the tools that fetch skier stats and the leaderboard,
the agent worker and the job store, and the end-of-day recap agent. In the Part B report I wrote the sections on the
architecture, the sync-vs-async decision, the recap agent, resilience, and the tradeoff and scaling discussion. The overall
architecture and ski-agent architecture diagrams are drawn by me without AI. **AI tool:** Claude Code with Claude Opus 5.5.

### 1. Where and how I used AI

I set the scope from the assignment and our team split, had it list a plan, and asked it to stop after every step and explain its edits before going on. Before accepting a design I
usually asked what it meant and which parts it would affect, and only then chose which parts and how the AI should implement the code. For the report, I used it to check numbers against the run logs
and the code, and to draft and shorten sections.

### 2. Suggestions I accepted, and why

- **One async worker with aio-pika.** Claude proposed one asyncio process that runs up to N jobs at once (the RabbitMQ
  prefetch), using aio-pika instead of the blocking pika library, which would stall the event loop. I first asked
  whether the two choices conflict; they don't, since prefetch stays the concurrency setting.
- **A failure-rate circuit breaker that ignores 429s.** Under a 40% slow tail, five failures in a row happen only about
  1% of the time, so a breaker counting consecutive failures would hardly ever open. A 429 only asks the client to slow
  down, and `Retry-After` already does that. The runs matched: the breaker was open 29% of the tail-latency run and
  never in the rate-limit run, where only 3.7% of answers degraded.
- **Idempotency in the SQL.** Conditional updates on the job row, `ON CONFLICT` for conversation turns and an upsert per
  (skier, day) for recaps, tested against a real PostgreSQL, including four deliveries of one job finishing at once.

### 3. Suggestions I rejected or had to correct, and why

- **Editing teammates' code.** Claude's first fix plan also changed a teammate's files. I limited it to code I had
  committed and described the changes needed elsewhere to the teammate instead.
- **Unclear names, comments and docs.** I renamed `jobs/`, `resilience/` and `contracts/` to `worker/`, `gateway/` and
  `shared/`, and `consumer.py` to `mq_job_consumer.py`. Its comments and documentation explained design history and
  other files, so I asked for short comments that say what the code does and kept the README in step with the code.
- **A batch recap run.** Claude planned an end-of-day batch of recaps after each load test. I asked how "end of day"
  would be defined during a load test; since the assignment does not ask for recap metrics, we replaced it with one
  recap request after each load phase as an end-to-end check.

### 4. Decisions and mistakes that needed my own judgment

- **Eight jobs per worker.** Claude had picked 8 jobs at once per worker without any test behind it. When I asked why 8,
  it had no measurement. At 4 questions/s one worker used about half of that, so the report says this limit should be
  set by a sweep rather than presenting 8 as tuned.
- **Checking an inference.** Claude explained the two failed jobs in the tail-latency run from reading the code. I asked
  it to check the worker logs first; they confirmed it (11.6 and 11.8 s of the 12 s budget used, too little left for
  the fallback to fetch stats).
- **The deployed setting, not the default.** The report first described result delivery by polling, the code default.
  I checked that our tests ran with result notifications on and had the report corrected.

### 5. Transcripts

My Assignment 4 conversations with Claude Code: [part 1](transcripts/ya-ji/part-1-dec12-dec15.txt),
[part 2](transcripts/ya-ji/part-2-dec15-dec16.txt), [part 3](transcripts/ya-ji/part-3-dec18.txt),
[part 4](transcripts/ya-ji/part-4-dec18.txt).
