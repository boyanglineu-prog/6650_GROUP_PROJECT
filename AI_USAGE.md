# AI Usage Reflection

The course expects us to use AI coding assistants and asks each of us to reflect on how we used them. Each team member
wrote their own section below, using the same headings. Chat transcripts are in [`transcripts/`](transcripts/), one
folder per member.

| Member | Main areas | Section |
|---|---|---|
| Xingchen Liu | JMeter testing framework, Concierge performance testing, PostgreSQL backups to Amazon S3 | [Xingchen Liu](#xingchen-liu) |
| Boyang Li | *(to be filled in by Boyang)* | [Boyang Li](#boyang-li) |
| Hewen Shen | *(to be filled in by Hewen)* | [Hewen Shen](#hewen-shen) |
| Ya Ji | *(to be filled in by Ya)* | [Ya Ji](#ya-ji) |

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

*To be completed by Boyang.*

### 1. Where and how I used AI

### 2. Suggestions I accepted, and why

### 3. Suggestions I rejected or had to correct, and why

### 4. Decisions and mistakes that needed my own judgment

### 5. Transcripts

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

### 4. Decisions and mistakes that needed my own judgment

### 4. Decisions and mistakes that needed my own judgment

- **Designing conversation identity:** I identified that using `skier-{skierID}` as the fallback conversation ID could not distinguish separate conversations belonging to the same skier. I proposed having the Java Server generate a UUID for each new conversation, while keeping `jobId` as a separate ID for each individual job. I also considered conversation ownership validation and backward compatibility.

- **Choosing the database integration approach:** I proposed switching from `postgres:16` to `pgvector/pgvector:pg16` to support RAG without introducing a separate database. The proposal kept existing SkiTrak data and Concierge data in separate schemas within the same PostgreSQL database. I also identified that this infrastructure change needed coordination with the database owner.

- **Verifying implementation and test evidence:** I did not treat passing tests or AI-generated explanations as sufficient proof. For example, after six tests failed following the publish-before-history-save change, I checked whether the new execution order was intentional before updating the tests. I also required load-test analysis to account for both rate-limit failures and Mock LLM timeouts rather than accepting an incomplete explanation.

### 5. Transcripts

My complete Assignment 4 conversations with Claude Code, split by part: [Part 1](transcripts/hewen-shen/part-1-dec13.txt), [Part 2](transcripts/hewen-shen/part-2-dec14-dec18.txt).

---

## Ya Ji

*To be completed by Ya.*

### 1. Where and how I used AI

### 2. Suggestions I accepted, and why

### 3. Suggestions I rejected or had to correct, and why

### 4. Decisions and mistakes that needed my own judgment

### 5. Transcripts
