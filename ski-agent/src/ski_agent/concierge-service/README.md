# SkiTrak Concierge Service

Concierge Q&A Agent for CS6650 Assignment 4. It contains an **LLM-driven agent loop**: the LLM decides whether
to answer directly or call tools. The Concierge-owned parts are implemented and tested. The shared
infrastructure (LLM Gateway, Tool Layer, Queue/Worker and its event log) is **not integrated yet**. Until it is, the running
app returns `503` and the loop runs only under test doubles.

## Run

```bash
cd concierge-service
pip install -r requirements.txt
python -m pytest                 # full test suite
uvicorn app.main:app --reload    # job endpoints return 503 until shared queue/event log are wired (expected)
```

## Architecture

```
Client ─► POST /concierge/jobs ─► publish "queued" ─► JobQueue.enqueue(job) ─► 202 {job_id, conversation_id}
Client ─► GET  /concierge/jobs/{id}/events  (SSE, any API instance)
              └─ JobEventBus.subscribe(job_id, after=Last-Event-ID) ─► replay + live events
                                        ▲
             shared per-job event log ──┘ (integration point; e.g. Redis Streams)
                                        ▲
  shared worker ─► run_concierge_job(job, orchestrator, events)       ← one job = whole loop
                     publishes "running" → "progress"* → "result" | "error"
                     └─ ConciergeOrchestrator.run(job, progress=...)
   load history ─► [system, recent history, question] + tool definitions
   loop (≤ max_llm_rounds, ≤ max_tool_calls, within job_deadline_s):
       ContextBuilder.fit(messages)  ─►  AgentLLM.complete(messages, tools)   ← shared Gateway
       final text?  → done
       tool calls?  → validate → execute concurrently → append assistant tool-call msg
                      + tool-result msgs → progress event → next round
   completed → save (question, answer) to Conversation History
   any outcome → ConciergeJobResult {status, answer, error, trace}
Optional: GET /concierge/jobs/{id} ─► {state, result}   (not needed for normal delivery)
```

### SSE stream
`GET /concierge/jobs/{id}/events` (`text/event-stream`):

| Event | Data | Published by |
|---|---|---|
| `queued` | `{job_id, conversation_id}` | the API, before enqueue |
| `running` | `{job_id}` | the job runner |
| `progress` | `{round, tool_calls: [{name, status}]}`, once per tool round | the job runner |
| `result` / `error` | the full `ConciergeJobResult`, trace included | the job runner |

- Each event carries an SSE `id`.
- The stream closes after `result` or `error`.
- Idle streams get `: ping` heartbeat comments. These come from FastAPI's `EventSourceResponse`, which uses
  a fixed 15 s interval that is a private FastAPI constant.
- Unknown job ids return `404` before any stream opens.

**Reconnects and the submit-to-subscribe race.** Both are handled by replay. `subscribe` replays every
retained event after `Last-Event-ID`, or all events on a first connect, then continues live.
- A client that connects after the job started, or even after it finished, still receives
  `queued … result`, and the stream then closes.
- A client that drops and reconnects receives only what it missed.

**Disconnects.** A client disconnect ends only that subscription. The job runs on a worker and is never tied
to an SSE connection.

**Multiple API instances.** Any instance can serve the stream, because events come from the shared event
log, not from the process that accepted the POST. No sticky sessions are needed.

| Module | File | Responsibility |
|---|---|---|
| API | `app/api/routes.py` | Submit job (202); SSE event stream; optional status lookup |
| Queue port | `app/api/job_queue.py` | **Integration point:** what the API needs from the shared queue |
| Event port | `app/api/job_events.py` | **Integration point:** shared per-job event log (publish / replay+subscribe) |
| Job runner | `app/agent/job_runner.py` | What the shared worker calls per job: runs the orchestrator, publishes events |
| Wiring | `app/main.py` | `create_app(job_queue)`; `build_orchestrator(llm, history=..., retriever=..., registry=..., tool_context=...)` for the shared worker |
| LLM port | `app/agent/llm.py` | **Integration point:** messages + tools in, text or tool calls + usage out |
| Orchestrator | `app/agent/orchestrator.py` | The agent loop, `AgentLimits`, execution trace, history save |
| Context Builder | `app/agent/context_builder.py` | Initial messages; re-fits the budget before every round |
| Tools | shared `ski_agent.tools.tool_registry` (`ski-agent/tools/`) | The teammate's async `ToolRegistry`: built-in stats + leaderboard tools, parsing, per-job cache, errors, metrics |
| RAG tool | `app/tools/resort_info_tool.py` | `search_resort_info`, registered in the shared registry as an async handler |
| Resort RAG | `app/retrieval/` | Hybrid (pgvector + exact-name) retrieval over a **synthetic sample** corpus; see below |
| Conversation History | `app/memory/history.py`, `app/memory/postgres_history.py` | PostgreSQL store (schema `concierge`); in-memory version for tests only |

### Tools exposed to the LLM
All tools run through the shared async `ToolRegistry`, which `await`s every tool:
`get_skier_stats(skierID)` and `get_resort_leaderboard(resortID?, dayID?, top?)` are its built-ins;
`search_resort_info(query, top_k?)` is the Concierge RAG tool, registered with `registry.register()`.

- **Shared rules for the built-ins** (the teammate's): a skier other than the asking skier (or the job's
  friend) is replaced by the asking skier, with a `note`; the leaderboard defaults to the job's resort.
  Their blocking `SkiApiClient` calls run in a worker thread (`asyncio.to_thread`).
- **RAG resort only from the job.** `search_resort_info` has no resort parameter; `resort_id`/`resortID`/
  `skier_id`/`skierID` from the LLM are dropped, logged by name only, and mentioned in the result's `note`.
  It awaits the async retriever directly on the event loop.
- **Results** use the registry's format: `{"ok": true, "data": ...}`, `{"ok": true, "not_found": true}` or
  `{"ok": false, "error": "<code>"}` (+ optional `note`). Trace status: `rejected` for `bad_args`/`unknown_tool`,
  `error` for other codes, `cached` for the registry's per-job cache hits (one `ToolContext` per job).
- `ToolCallRecord.ignored_args` is no longer filled (the registry does not report it); see the log event
  `tool_untrusted_args_ignored`.

### Limits and outcomes
- `AgentLimits(max_llm_rounds=4, max_tool_calls=6, job_deadline_s=30, tool_timeout_s=5, history_timeout_s=3)`
  - `tool_timeout_s`: per tool execution. A timeout goes back to the LLM as that call's result
    (`{"ok": false, "error": "timeout", "note": "no response within 5.0s"}`, trace status `error`) and is not
    cached. A cancelled built-in tool's blocking request still finishes in its worker thread (result unused).
    A backstop: once the shared Tool Layer has its own timeout, set this slightly above it, or `None`.
  - `history_timeout_s`: per history read and save. A slow read means the job runs without history
    (`history_degraded`); a slow save keeps the answer (`history_saved = false`, `error` set).
  - The job deadline stays the upper bound: when it expires first, the job is `deadline_exceeded`.
  - Per-call LLM timeouts belong to the shared Gateway, and must be shorter than `job_deadline_s`.
- `ContextLimits(max_history_messages=6, max_documents=3, max_tool_result_chars=2000, max_total_size=None)`

When the context is over budget, the oldest history *turns* (question + answer) are dropped first, then
tool results from *earlier* rounds are replaced by a marker. The system prompt, the question, assistant
tool-call messages and the latest round's results are never trimmed, so each tool call still has its
result. The measured size includes the tool definitions. If it is still over budget, the messages are sent
anyway and `trace.context_over_budget` is set. Size uses an injectable `size_fn` (characters by default; a
tokenizer can be plugged in later). The overall budget `max_total_size` is **off by default**.

Tool results (and tool errors) are capped at `max_tool_result_chars` by shortening strings and lists
*before* serialization, so the LLM always receives valid JSON (`{"truncated": true, "result": ...}`).

`status` is one of:

| Status | Meaning |
|---|---|
| `completed` | The LLM returned a final answer |
| `max_rounds_exceeded` | No final answer within the round limit |
| `max_tool_calls_exceeded` | The next round would exceed the per-job tool-call limit; it is not executed |
| `deadline_exceeded` | The overall job deadline was hit |
| `llm_error` | The LLM call raised, or returned neither text nor tool calls |
| `internal_error` | An unexpected Concierge failure |

The Concierge writes **no fallback answer of its own**; fallback belongs to the shared Gateway.

### History vs. trace
Conversation History stores only the user question and final answer, and only on `completed`. The
`ExecutionTrace` holds:
- LLM rounds and per-round latency;
- each tool call (round, status, latency, error, ignored args);
- token usage;
- total latency;
- `history_saved`, `history_degraded` (history could not be loaded; the job ran without it) and
  `context_over_budget`.

It is returned for **every** outcome, failures included, so cost and latency figures can be computed
from it.

## Conversation History (PostgreSQL)

Stored in the group's PostgreSQL 16 `ski` database, in its own schema `concierge`. The Java tables
(including `concierge_job`) are not touched, and `job_id` has no foreign key to them.
Schema: `app/memory/concierge_schema.sql`. `PostgresConversationHistory.open()` runs it at startup
(`CREATE ... IF NOT EXISTS`, the group's convention), under an advisory lock so replicas don't race.

- `concierge.conversations(id TEXT PK, skier_id INT, created_at, updated_at)`: one owner per conversation.
- `concierge.conversation_messages(id BIGSERIAL PK, conversation_id FK, job_id, role CHECK user|assistant,
  content, created_at)`: `UNIQUE (conversation_id, job_id, role)`, index `(conversation_id, id DESC)`.

**Configuration** (environment; nothing hardcoded):

| Variable | Default | Meaning |
|---|---|---|
| `DB_URL` | required | `postgresql://<DB_PRIVATE_IP>:5432/ski`. A `jdbc:` URL is rejected. |
| `DB_USER`, `DB_PASSWORD` | unset | Credentials, if they are not in `DB_URL` |
| `HISTORY_DB_POOL_SIZE` | 3 | Max connections (psycopg 3 `AsyncConnectionPool`, min 1) |
| `HISTORY_DB_TIMEOUT_S` | 2.0 | Wait for a pooled connection, and connect timeout |
| `HISTORY_DB_STATEMENT_TIMEOUT_MS` | 2000 | Server-side `statement_timeout` per statement (0 = off) |
| `HISTORY_DB_LOCK_TIMEOUT_MS` | 1000 | Server-side `lock_timeout` (0 = off) |
| `HISTORY_MAX_MESSAGES` | 100 | Hard cap on messages returned by one read (`ContextLimits.max_history_messages`, 6, is lower) |

**Wiring (worker side):** `history = PostgresConversationHistory.from_env(); await history.open()`, then
`build_orchestrator(llm, history=history, ...)`. `history` is required: there is no silent in-memory fallback.

**Behaviour**
- `skier_id` comes from the job (trusted context), and is converted to a positive 32-bit INT. A non-numeric
  id fails the job (`internal_error`) before any LLM call.
- Read: an unknown conversation gives no history. A conversation owned by another skier fails the job
  (`internal_error`, `ConversationOwnershipError`). If the database is unreachable, the job continues
  without history and `trace.history_degraded` is set (with a warning log).
- Write (only on `completed`): question and answer in one transaction, with the conversation created (or its
  owner checked) and `updated_at` set in the same transaction. `job_id` is the idempotency key: a retry is a
  no-op (first write wins), including concurrent retries (UNIQUE constraint, plus the conversation row lock
  that keeps each turn's two rows adjacent). A partial turn (only one of the two rows exists) raises
  `HistoryConflictError` and writes nothing; fixing it needs a manual delete of the orphan row. Any save
  failure keeps the answer, sets `error = "history save failed: ..."` and leaves `history_saved = false`.
- Ordering of jobs within one conversation is the shared Queue/Worker's job; it is not handled here.

**Retention (future, not implemented).** Nothing deletes rows during normal writes. Proposed: a scheduled
job deletes conversations whose `updated_at` is older than N days (messages first, then the conversation, in
one transaction, in batches). An index on `conversations(updated_at)` would be needed then. Agree N and the
schedule with the team, since rows grow by two per completed job.

**Tests.** `tests/test_history.py` runs without a database. `tests/test_postgres_history_integration.py` is
skipped unless `CONCIERGE_TEST_DB_URL` points at a **local** database (any other host is refused):

```bash
export PGTEST_PASSWORD=$(openssl rand -hex 16)
docker run -d --name concierge-pg-test -e POSTGRES_USER=ski -e POSTGRES_PASSWORD="$PGTEST_PASSWORD" \
  -e POSTGRES_DB=ski -p 127.0.0.1:55432:5432 postgres:16
export CONCIERGE_TEST_DB_URL="postgresql://ski:$PGTEST_PASSWORD@127.0.0.1:55432/ski"
pytest -m postgres            # integration only; plain `pytest` runs everything
docker rm -f concierge-pg-test
```

## Resort RAG (embeddings + PostgreSQL pgvector)

> **Synthetic data disclaimer.** No verified resort corpus exists in this project or the Java project.
> `data/resort_corpus/` is a **synthetic sample** for all ten resorts (IDs 1-10, one `resort_<id>.json` each,
> 49-52 documents per resort, 508 with the global notice): resort names, lift names, lift types, trails,
> lift-to-trail links, difficulty levels and hours are **invented** for testing. Like the SkiTrak client, which
> picks resortID 1-10 and liftID 1-40 independently, every resort has all 40 lifts (lift IDs 1-40, document
> `r<resort>-lift-<NN>`). Each resort has 5-8 named trails; a trail is served by 1-3 lifts of its resort, listed
> in `lift_ids` (sorted), their only lift field: trail documents have no `lift_id` key, and the tool output gives
> trails `lift_ids` and every other document `lift_id`. Most lifts serve no named
> trail; their documents describe the terrain they serve. Only the per-lift vertical values are copied from the group's `lift_vertical.json`, which is
> keyed by lift ID alone, so lift N has the same vertical at every resort. Every corpus file has `"synthetic": true`, and every
> retrieved document carries `source: "synthetic-sample:<file>"`, so the LLM and the reader can see it.
> A global document (`global-sample-corpus-notice`) states this too. Replace the files with a verified
> corpus before presenting answers as real.

RAG is a module of this service, not a separate service. The embedding model and the retriever run in
the Concierge process; PostgreSQL + pgvector stores the vectors.

```
offline:  data/resort_corpus/*.json -> validate + normalize -> FastEmbed (MiniLM, 384-d)
          -> scripts/ingest_resort_docs.py -> concierge.resort_documents (UPSERT)
online:   search_resort_info(query, top_k) -> trusted job resort_id (int)
          -> query embedding (worker thread) -> hybrid SQL (vector top-N UNION exact-name matches)
          -> rank: cosine similarity + 1.0 if the document's name is in the question -> top_k (<= 3)
```

| File | Purpose |
|---|---|
| `app/retrieval/embeddings.py` | `Embedder` Protocol; `FastEmbedEmbedder` (model loaded once); `embed_query_async` (`asyncio.to_thread`) |
| `app/retrieval/corpus.py` | Document schema, validation, normalization, SHA-256 content hash |
| `app/retrieval/hybrid.py` | Name matching and ranking shared by both retrievers (and its SQL twin) |
| `app/retrieval/pg_resort_rag.py` | `PgVectorResortRetriever` (production): uses the shared pool |
| `app/retrieval/resort_rag.py` | `ResortRetriever` Protocol, errors, `parse_resort_id`, `InMemoryResortRetriever` |
| `app/retrieval/resort_documents_schema.sql` | `concierge.resort_documents` (VECTOR(384), constraints, scope index) |
| `app/retrieval/ingestion.py`, `scripts/ingest_resort_docs.py` | Offline incremental ingestion |
| `app/retrieval/config.py` | `RAG_BACKEND` selection, `create_resort_retriever` |

**Model.** `sentence-transformers/all-MiniLM-L6-v2` through FastEmbed (ONNX Runtime, CPU), 384 dimensions,
unit-length vectors, cosine distance. The service loads it **once** at startup (`create_resort_retriever`);
the ingestion script loads the same model. Every row stores `embedding_model`, and queries only compare rows
of their own model, so a model change never mixes vector spaces (re-run ingestion after changing it).

**Retrieval rules.**
- Scope: documents of the job's trusted `resort_id` (integer 1..10, from the job, never a tool argument and
  never parsed from the question) plus global documents. No resort in the job -> global documents only.
  Another resort's documents are never returned. A non-numeric resort id is a tool error.
- Hybrid: the vector top-N (20) and every document whose name (title, or title without a trailing
  "Trail") appears in the question as whole words are fetched in one query; exact-name documents get +1.0
  and therefore always rank first. Results are deduplicated, scored, and limited to `top_k` (tool max 10,
  further capped to `ContextLimits.max_documents`, 3).
- No vector index: exact cosine scan (small corpus; an approximate index plus the resort filter could
  return fewer than top_k).

**Configuration**

| Variable | Default | Meaning |
|---|---|---|
| `RAG_BACKEND` | `postgres` | `postgres` (production) or `memory` (tests / explicit local dev). No silent fallback. |
| `RAG_EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Must have 384 dimensions |
| `RAG_EMBEDDING_CACHE_DIR` | `$FASTEMBED_CACHE_PATH` or `~/.cache/fastembed` | Model cache (persistent; FastEmbed's own default is the temp dir) |
| `RAG_EMBEDDING_THREADS` | library default | ONNX Runtime threads |
| `RAG_CORPUS_DIR` | `data/resort_corpus` | Corpus for the `memory` backend |
| `DB_URL`, `DB_USER`, `DB_PASSWORD`, `HISTORY_DB_*` | see Conversation History | Same database and the **same pool** as history |

**Shared pool.** RAG does not open its own pool: `PgVectorResortRetriever(history.pool, embedder)` borrows
connections from the Conversation History pool (`HISTORY_DB_POOL_SIZE`, default 3), which also gives RAG
queries the same statement/lock timeouts. Raise `HISTORY_DB_POOL_SIZE` if both are busy.

**Production wiring (worker startup).**
```python
history = PostgresConversationHistory.from_env(); await history.open()
retriever = await create_resort_retriever(RagConfig.from_env(), pool=history.pool)  # loads the model, verifies pgvector
registry = ToolRegistry(ski_api_client)                    # shared Tool Layer
orchestrator = build_orchestrator(llm, history=history, retriever=retriever,
                                  registry=registry, tool_context=make_tool_context)
```
`build_orchestrator` registers `search_resort_info` in `registry`. `make_tool_context(job, job_deadline_s)` builds
the shared `ToolContext` (its `Job` and `Deadline`) per job; it belongs to the wiring that owns those types.
If pgvector, the table or the database is missing, startup raises `RetrievalUnavailableError`. If they fail
later, the search tool returns `{"ok": false, "error": "server_error"}` to the LLM, a warning is logged, and the job continues; there is no fallback to the in-memory corpus.

**Database bootstrap (once, database owner; the service never does this).**
1. Run PostgreSQL with pgvector: image `pgvector/pgvector:pg16` instead of `postgres:16` (same PostgreSQL 16;
   it can reuse the existing data volume, but needs a container restart).
2. `docker exec -it pg psql -U ski -d ski -c "CREATE EXTENSION IF NOT EXISTS vector;"`
3. Run the ingestion script (it creates `concierge.resort_documents` with `CREATE ... IF NOT EXISTS`).

**Ingestion** (run when the corpus or the model changes; not on startup or requests):
```bash
export DB_URL=postgresql://<DB_PRIVATE_IP>:5432/ski DB_USER=ski DB_PASSWORD=...
python scripts/ingest_resort_docs.py                 # insert new, update changed, skip unchanged
python scripts/ingest_resort_docs.py --dry-run       # show what would change, roll back
python scripts/ingest_resort_docs.py --full-sync     # also delete documents removed from the corpus
```
A document is re-embedded only when its content hash (all fields) or the embedding model changed. Removed
documents are reported as "stale" and kept unless `--full-sync`. Exit codes: 0 ok, 1 corpus/config error,
2 database/bootstrap error (e.g. pgvector missing).

**Upgrading a table created before `lift_ids`:** the schema file adds the column with
`ALTER TABLE ... ADD COLUMN IF NOT EXISTS lift_ids INT[] NOT NULL DEFAULT '{}'`; no existing row or column is
changed or deleted. Until the ingestion script has run once, `verify()` and searches report the knowledge base
as unavailable ("no lift_ids column") instead of failing with a query error. The first run re-embeds every
document once, because the content hash covers the new field.

**EC2 deployment (agent node).** `pip install -r requirements.txt` (FastEmbed + ONNX Runtime, CPU only; no
PyTorch). The first model load downloads ~90 MB from Hugging Face into `RAG_EMBEDDING_CACHE_DIR`; point it at
a persistent directory, or pre-download it during deployment (instance without internet access: copy the
cache directory). Loading from the cache takes well under a second; one query embedding takes ~1 ms here.
Port 5432 to the database node is already open to the agent node.

**Tests.** `tests/test_resort_rag.py` needs no database (the `embedding`-marked tests load the real model if
it is available, else skip). `tests/test_pg_resort_rag_integration.py` runs against a **local**
pgvector container only (other hosts are refused):
```bash
export PGV_PASSWORD=$(openssl rand -hex 16)
docker run -d --name concierge-pgvector-test -e POSTGRES_USER=ski -e POSTGRES_PASSWORD="$PGV_PASSWORD" \
  -e POSTGRES_DB=ski -p 127.0.0.1:55433:5432 pgvector/pgvector:pg16
export CONCIERGE_TEST_PGVECTOR_URL="postgresql://ski:$PGV_PASSWORD@127.0.0.1:55433/ski"
pytest -m pgvector          # the fixture runs the bootstrap CREATE EXTENSION itself
```
With `CONCIERGE_TEST_DB_URL` (the plain postgres:16 container above) also set, the "pgvector missing" path is
tested too.

## Integration points (not implemented here: owned by teammates)

| Needed | Status / assumption |
|---|---|
| Shared **LLM Gateway** → `AgentLLM` adapter | Not available. Shapes assume OpenAI chat-completions fields (the Mock LLM's format). Any Gateway exception → `llm_error`; no retries, circuit breaker or fallback here. Gateway error types and degraded signals still to be agreed. |
| Shared **Tool Layer** | Only `tool_registry.py` and `tool_specs.py` are in the workspace (now async). The rest of the `ski_agent` package (`Job`, `Deadline`, `ToolError`, `SkiApiClient`, recap) is not; tests load the two real files with minimal stand-ins (`tests/shared_tool_layer.py`). The production `make_tool_context` is still to be written by whoever owns `Job`/`Deadline`. |
| Shared **Queue/Worker** → `JobQueue` adapter | Not available. Per job, the worker should call `run_concierge_job(job, orchestrator, events)` and store the returned result for `GET /concierge/jobs/{id}`. |
| Shared **per-job event log** → `JobEventBus` adapter | Not available. It must be cross-instance, ordered per job, replay after an event id, and retain events for a while after the terminal event (see `job_events.py`). If the shared broker cannot replay, the race and reconnect handling must be redesigned. |
| Java **Stats / Leaderboard** APIs | Contracts not provided; adapters remain stubs. |
| Token counting / context window | Gateway-provided; `ContextBuilder(size_fn=...)` is ready for it. |

`tests/fakes.py` contains **test-only** doubles: `ScriptedLLM` (plays back scripted replies, including tool
calls), `InMemoryJobQueue` (plays the worker in API tests) and `InMemoryEventBus` (plays the shared event log,
process-local). They are not production components.
