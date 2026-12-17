# SkiTrak Concierge Service

Concierge Q&A Agent for CS6650 Assignment 4. It contains an **LLM-driven agent loop**: the LLM decides whether
to answer directly or call tools. It has no entry point of its own: the agent worker (`ski_agent/worker/`) consumes
`ask` jobs from RabbitMQ and runs the orchestrator for each one.

## Run

```bash
# the worker (from ski-agent/src; settings in ski_agent/worker/__main__.py)
PYTHONPATH=. python -m ski_agent.worker

# the tests (from concierge-service/)
pip install -r requirements.txt
python -m pytest
```

## Architecture

```
ski-server ─► RabbitMQ concierge.jobs ─► worker MqJobConsumer ─► JobProcessor (concierge_job row, SLA, dispatch by kind)
   kind "ask" ─► worker/concierge_adapter.py ConciergeAdapter.handle(job, deadline)
                   └─ ConciergeOrchestrator.run(ConciergeJob)                 ← one job = whole loop
   load history ─► [system, recent history, question] + tool definitions
   loop (≤ max_llm_rounds, ≤ max_tool_calls, within job_deadline_s):
       ContextBuilder.fit(messages)  ─►  AgentLLM.complete(messages, tools)   ← ResilientAgentLlm → gateway/
       final text?  → done
       tool calls?  → validate → execute concurrently → append assistant tool-call msg
                      + tool-result msgs → next round
   any outcome → ConciergeJobResult {status, answer, error, trace}  ─► adapter → JobResult   (the loop writes no history)
JobProcessor ─► JobStore.finish(): concierge_job row (done/failed)
             ─► concierge.results (routing key serverId) ─► ski-server
             ─► only if finish() returned True and status is "done": ConciergeAdapter.after_finish(job, result)
                    └─ save (question, answer) to Conversation History (≤ history_timeout_s = 3 s)
```

| Module | File | Responsibility |
|---|---|---|
| Wiring | `app/agent/factory.py` | `build_orchestrator(llm, history=..., retriever=..., registry=..., tool_context=...)`, called by the worker (`worker/concierge_adapter.py`) |
| LLM port | `app/agent/llm.py` | **Integration point:** messages + tools in, text or tool calls + usage out |
| Orchestrator | `app/agent/orchestrator.py` | The agent loop, `AgentLimits`, execution trace; loads history, never writes it |
| Context Builder | `app/agent/context_builder.py` | Initial messages; re-fits the budget before every round |
| Fallback | `app/agent/fallback.py` | Facts-only answer from the job's tool results when the model is unavailable |
| Tools | shared `ski_agent.tools.tool_registry` (`ski-agent/tools/`) | The teammate's async `ToolRegistry`: built-in stats + leaderboard tools, parsing, per-job cache, errors, metrics |
| RAG tool | `app/tools/resort_info_tool.py` | `search_resort_info`, registered in the shared registry as an async handler |
| Resort RAG | `app/retrieval/` | Hybrid (pgvector + exact-name) retrieval over a **synthetic sample** corpus; see below |
| Conversation History | `app/memory/history.py`, `app/memory/postgres_history.py` | PostgreSQL store (schema `concierge`); in-memory version for tests only |

### Tools exposed to the LLM
All tools run through the shared async `ToolRegistry`, which `await`s every tool:
`get_skier_stats(skierID)` and `get_resort_leaderboard(resortID?, dayID?, top?)` are its built-ins;
`search_resort_info(query, top_k?)` is the Concierge RAG tool, registered with `registry.register()`.

- **Shared rules for the built-ins** (the teammate's): a skier other than the asking skier is replaced by the
  asking skier, with a `note` (ski-server no longer sends `friendID`); the leaderboard defaults to the job's resort.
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
  - `history_timeout_s`: per history read, and the bound for the worker's history save after `finish()`. A slow
    read means the job runs without history (`history_degraded`); a slow save is logged; the stored result has
    already been published (see *Conversation History*).
  - The job deadline stays the upper bound: when it expires first, the job is `deadline_exceeded`.
  - Per-call LLM timeouts belong to the shared Gateway, and must be shorter than `job_deadline_s`.
- `ContextLimits(max_history_messages=6, max_documents=3, max_tool_result_chars=2000,
  max_history_message_chars=1000, max_question_chars=2000, max_assistant_message_chars=1000,
  max_tool_call_args_chars=1000, max_total_size=32000)`

All `*_chars` limits and `max_total_size` are **characters, not tokens** (`size_fn` is `len` by default; a
tokenizer can be plugged in later). The current question is cut to `max_question_chars`, and the model's text in a
tool-call round to `max_assistant_message_chars` (marker ` ...[truncated]` included). A tool call whose arguments
are longer than `max_tool_call_args_chars` is **rejected and never run**: it keeps its id and name, its arguments
in the context become `{"omitted": "arguments too long"}`, it gets exactly one tool result
(`{"ok": false, "error": "bad_args", ...}`) and the trace records it as `rejected`. Calls within the limit are
kept exactly as the model sent them.

Before every model call the whole request (messages plus tool definitions) is fitted to `max_total_size`
(32,000 by default). The oldest history *turns* (question + answer) are dropped first, then tool results from
*earlier* rounds are replaced by a marker. The system prompt, the question, assistant tool-call messages and the
latest round's results are never trimmed, so each tool call still has its result. If the request is still over
budget, it is **never sent**: `trace.context_over_budget` is set and the job ends, with a facts-only `degraded`
answer (`fallback_reason = "context_over_budget"`, no further tool or model calls) if this job already collected
facts, otherwise with status `context_over_budget`.

Tool results (and tool errors) are capped at `max_tool_result_chars` by shortening strings and lists
*before* serialization, so the LLM always receives valid JSON (`{"truncated": true, "result": ...}`).

Each loaded history message (a past question or answer) is cut to `max_history_message_chars` (1,000,
marker ` ...[truncated]` included) before it enters the context. The stored history keeps the full text.

### Context bound
How the context sent with each model call is assembled, and its largest size with the defaults. Sizes are
characters as `ContextBuilder.size` counts them (`role: content` per message, plus the tool definitions;
about 4 characters per token for English text):

| Part | Bound | Largest size |
|---|---|---|
| System prompt (instructions + request IDs: skier, resort, day) | fixed text | 313 + 152 = about 465 |
| History | `max_history_messages` × `max_history_message_chars` | 6 × 1,000 = 6,000 |
| Current question | `max_question_chars`; ski-server already accepts at most 500 characters (`ConciergeService.validate`) | 500 (2,000 if sent directly) |
| Tool results (stats, leaderboard, `search_resort_info` with at most `max_documents` = 3) | `max_tool_calls` × `max_tool_result_chars` | 6 × 2,000 = 12,000 |
| Tool definitions (sent with every call) | fixed | about 1,250 |
| **Total, without the model's own messages** | | **about 20,350 characters (about 5,100 tokens)** |

Plus the model's own messages from this job, in at most `max_llm_rounds − 1` = 3 tool rounds (6 calls): text up
to `max_assistant_message_chars` (1,000) per round and arguments up to `max_tool_call_args_chars` (1,000) per call,
so at most 3 × 1,000 + 6 × 1,000 = 9,000 more. Everything together stays below the 32,000 `max_total_size`. The
round and tool-call limits stop the loop from growing: when either is reached the job ends (facts-only answer, or
the failure if there are no facts). `tests/test_context_builder.py` and `tests/test_context_limits.py` check these
bounds. The count leaves out the JSON wrapping the provider adds per message, so the request on the wire is
slightly larger.

`status` is one of:

| Status | Meaning |
|---|---|
| `completed` | The LLM returned a final answer |
| `max_rounds_exceeded` | No final answer within the round limit, and no facts for a fallback |
| `max_tool_calls_exceeded` | The next round would exceed the per-job tool-call limit (it is not executed), and no facts for a fallback |
| `context_over_budget` | The request was still over `max_total_size` after trimming (it is not sent), and no facts for a fallback |
| `deadline_exceeded` | The overall job deadline was hit |
| `degraded` | No model answer (model unavailable, empty reply, an agent limit reached, or the context over budget); `answer` is a facts-only fallback (see below), `error` is null |
| `llm_error` | The LLM call raised, or returned neither usable text nor tool calls, and no fallback could be written |
| `internal_error` | An unexpected Concierge failure |

### Fallback when the model is unavailable
The fallback belongs to the **Concierge** (`app/agent/fallback.py`, called by the orchestrator), not to the shared
Gateway. The Gateway still owns the per-call timeout, retries (backoff on 5xx, `Retry-After` on 429) and the circuit
breaker; when it gives up it raises `LlmUnavailable(reason)` (`circuit_open`, `llm_timeout`, `rate_limited`,
`llm_error`, `deadline`). The loop then:

1. writes a facts-only answer from the tool results this job already has (stats, leaderboard, resort documents);
   successful calls are **not** repeated;
2. if the model failed in round 1 (no tool results yet), fetches `get_skier_stats` once for the asking skier
   through the registry, but only when the worker's deadline leaves at least 0.5 s;
   the fetch ends 0.2 s before that deadline;
3. returns `status = "degraded"`, `answer` = the facts, `error = null`, and `trace.fallback_used = true`,
   `trace.fallback_reason = <reason>`.

A reply with neither usable text (empty or whitespace only) nor tool calls is handled the same way, with
`fallback_reason = "empty_llm_reply"`, as the recap does. Reaching an agent limit (`max_rounds_exceeded`,
`max_tool_calls_exceeded`, `context_over_budget`) also returns the facts already collected, with that limit as the reason, but never
makes another tool call (the calls of the round over the tool-call limit are not run).

The answer uses only fields present in the tool data (a missing or non-numeric field is left out). With no facts at
all, the job stays `llm_error` as before. Other exceptions from the LLM adapter (bugs) are not a fallback. The
worker adapter sends `degraded` as `JobResult(status="done", degraded=True, fallback_reason=<reason>)`, which is
what `concierge_job` and the result message carry (`HANDSHAKE_AGENT.md` sections 4 and 5).

### History vs. trace
Conversation History stores only the user question and final answer. It is written by the worker, after the job
result is stored, for every `done` result: a normal answer and a `degraded` facts-only answer alike (see
*Conversation History* below). The `ExecutionTrace` holds:
- LLM rounds and per-round latency;
- each tool call (round, status, latency, error, ignored args);
- token usage;
- total latency;
- `history_degraded` (history could not be loaded; the job ran without it) and `context_over_budget`;
- `fallback_used` and `fallback_reason` (status `degraded`).

It is returned for **every** outcome, failures included, so cost and latency figures can be computed
from it.

## Conversation History (PostgreSQL)

Stored in the group's PostgreSQL 16 `ski` database, in its own schema `concierge`. The Java tables
(including `concierge_job`) are not touched, and `job_id` has no foreign key to them.
Schema: `app/memory/concierge_schema.sql`. `PostgresConversationHistory.open()` runs it at startup
(`CREATE ... IF NOT EXISTS`, the group's convention), under an advisory lock so replicas don't race.
To create (or check) it before the first start: `bash setup_history_db.sh` from `ski-agent/`, which applies the same
file under the same lock (deployment steps: `ski-agent/README.md`).

- `concierge.conversations(id TEXT PK, skier_id INT, created_at, updated_at)`: one owner per conversation.
- `concierge.conversation_messages(id BIGSERIAL PK, conversation_id FK, job_id, role CHECK user|assistant,
  content, created_at)`: `UNIQUE (conversation_id, job_id, role)`, index `(conversation_id, id DESC)`.

**Configuration** (environment; nothing hardcoded):

| Variable | Default | Meaning |
|---|---|---|
| `DB_URL` | required | `postgresql://<DB_PRIVATE_IP>:5432/ski`, or the keyword form `host=<DB_PRIVATE_IP> dbname=ski`. A `jdbc:` URL or another scheme is rejected. |
| `DB_USER`, `DB_PASSWORD` | unset | Credentials, if they are not in `DB_URL` |
| `HISTORY_DB_POOL_SIZE` | 3 | Max connections (psycopg 3 `AsyncConnectionPool`, min 1) |
| `HISTORY_DB_TIMEOUT_S` | 2.0 | Wait for a pooled connection, and connect timeout |
| `HISTORY_DB_STATEMENT_TIMEOUT_MS` | 2000 | Server-side `statement_timeout` per statement (0 = off) |
| `HISTORY_DB_LOCK_TIMEOUT_MS` | 1000 | Server-side `lock_timeout` (0 = off) |
| `HISTORY_MAX_MESSAGES` | 100 | Hard cap on messages returned by one read (`ContextLimits.max_history_messages`, 6, is lower) |

**Wiring (worker side):** `history = PostgresConversationHistory.from_env(); await history.open()`, then
`build_concierge_adapter(llm, tools, history, retriever)` (`worker/concierge_adapter.py`), which passes `history`
to `build_orchestrator` (for reads) and to `ConciergeAdapter` (for the save). `history` is required: there is no
silent in-memory fallback.

**Save order.** The agent loop (`ConciergeOrchestrator.run`) only *reads* history; it returns the result and
writes nothing. The worker (`worker/job_processor.py`, `JobProcessor.process`) then:
1. persists the result with `JobStore.finish()` (the `concierge_job` row);
2. publishes the result to `concierge.results` (only when `finish()` returned `True`), so a slow history save
   never delays the answer;
3. only when `finish()` returned `True` **and** the result status is `done`, calls the handler's optional
   `after_finish(job, result)` hook (the Conversation History save);
4. acks the message.

`ConciergeAdapter.after_finish` saves the question and the stored answer with `append_turn` under the job's
`conversationId`. ski-server owns that id (a UUID it creates or validates for the skier) and sends it with every
`ask` job; the Concierge uses it as is and never substitutes one: an `ask` job without it fails with
`error = "no_conversation_id"` before any model or tool call. Consequences:
- `done` results are saved, including degraded facts-only answers (`degraded=true`);
- `failed` results are never saved, and neither is anything when `finish()` returns `False` (an earlier
  delivery already finished the row) or raises (the message is requeued);
- the save is bounded by `history_timeout_s` (3 s). A failed or timed-out save is logged (job id and error
  type only) and does not change the stored result, which has already been published;
- handlers without `after_finish` (Recap) are unaffected.

**Known limitation.** If the worker crashes after `finish()` and before the history save, the job result is stored
but its history turn is missing. A redelivered message finds the row already finished and is acked without running
again, so that turn is not written later. There is no checkpoint or automatic recovery for it.

**Behaviour**
- `skier_id` comes from the job (trusted context), and is converted to a positive 32-bit INT. A non-numeric
  id fails the job (`internal_error`) before any LLM call.
- Read: an unknown conversation gives no history. A conversation owned by another skier fails the job
  (`internal_error`, `ConversationOwnershipError`). If the database is unreachable, the job continues
  without history and `trace.history_degraded` is set (with a warning log).
- Write (by the worker, only for a `done` result whose `finish()` returned `True`; see *Save order*): question
  and answer in one transaction, with the conversation created (or its
  owner checked) and `updated_at` set in the same transaction. `job_id` is the idempotency key: a retry is a
  no-op (first write wins), including concurrent retries (UNIQUE constraint, plus the conversation row lock
  that keeps each turn's two rows adjacent). A partial turn (only one of the two rows exists) raises
  `HistoryConflictError` and writes nothing; fixing it needs a manual delete of the orphan row. Any save
  failure is logged by `ConciergeAdapter.after_finish`; the stored job result is unchanged.
- Ordering of jobs within one conversation is the shared Queue/Worker's job; it is not handled here.

**Retention (future, not implemented).** Nothing deletes rows during normal writes. Proposed: a scheduled
job deletes conversations whose `updated_at` is older than N days (messages first, then the conversation, in
one transaction, in batches). An index on `conversations(updated_at)` would be needed then. Agree N and the
schedule with the team, since rows grow by two per `done` job.

**Tests.** `tests/test_history.py` and `tests/test_history_after_finish.py` (the save order, through the real
`JobProcessor` and `ConciergeAdapter`) run without a database. `tests/test_postgres_history_integration.py` and
`tests/test_history_db_setup.py` (`ski-agent/setup_history_db.sh`; also needs the `psql` client) are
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
2. From `ski-agent/`: `bash setup_rag_db.sh` (enables pgvector and creates `concierge.resort_documents` from
   `app/retrieval/resort_documents_schema.sql`; idempotent). Steps and verification: `ski-agent/README.md`.
3. Run the ingestion script (it re-applies the same schema file with `CREATE ... IF NOT EXISTS`, then loads the corpus).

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
it is available, else skip). `tests/test_pg_resort_rag_integration.py` (ingestion and retrieval) and
`tests/test_rag_db_setup.py` (`ski-agent/setup_rag_db.sh` and the startup check; the script tests also need the
`psql` client) run against a **local** pgvector container only (other hosts are refused):
```bash
export PGV_PASSWORD=$(openssl rand -hex 16)
docker run -d --name concierge-pgvector-test -e POSTGRES_USER=ski -e POSTGRES_PASSWORD="$PGV_PASSWORD" \
  -e POSTGRES_DB=ski -p 127.0.0.1:55433:5432 pgvector/pgvector:pg16
export CONCIERGE_TEST_PGVECTOR_URL="postgresql://ski:$PGV_PASSWORD@127.0.0.1:55433/ski"
pytest -m pgvector          # the fixture runs the bootstrap CREATE EXTENSION itself
```
With `CONCIERGE_TEST_DB_URL` (the plain postgres:16 container above) also set, the "pgvector missing" path is
tested too.

## Integration points (owned by teammates)

| Component | How the Concierge uses it |
|---|---|
| Agent **worker** (`ski_agent/worker/`) | Consumes `concierge.jobs`, writes `concierge_job`, publishes to `concierge.results`. For `ask` it calls `ConciergeAdapter.handle`, which builds the `ConciergeJob`, sets the job's deadline and usage meter, and runs the orchestrator. |
| **LLM Gateway** (`ski_agent/gateway/`) | `ResilientAgentLlm` (in `worker/concierge_adapter.py`) implements `AgentLLM` over `ResilientLlmClient.chat` (timeout, retry, circuit breaker, metering). `LlmUnavailable` reaches the loop as an exception → facts-only fallback (`degraded`), or `llm_error` when there are no facts. |
| Shared **Tool Layer** (`ski_agent/tools/`) | The async `ToolRegistry`; `build_orchestrator` registers `search_resort_info` in it. The worker's `_tool_context` builds the `ToolContext` from the job's `Job` and `Deadline`. The tests run the real registry; only its HTTP client is faked (`tests/shared_tool_layer.py`). |
| Java **Stats / Leaderboard** APIs | Called by the shared Tool Layer (`SkiApiClient`). |
| Token counting / context window | Gateway-provided; `ContextBuilder(size_fn=...)` is ready for it. |

`tests/fakes.py` contains **test-only** doubles: `ScriptedLLM` (plays back scripted replies, including tool
calls) and `HashingEmbedder` (deterministic embeddings). They are not production components.
