# Deployment: Agent Worker (Python: Concierge + Recap)

This guide covers the Python agent worker: the Concierge (`ask` jobs), the Recap (`recap` jobs) and the metrics files
the worker writes. It lists the packages, the configuration, how to start the worker, and how to check that it works.
The infrastructure it connects to is deployed and managed by other team members and is not covered here. For the
Concierge's design (agent loop, limits, fallback, history, RAG), see
[`src/ski_agent/concierge-service/README.md`](src/ski_agent/concierge-service/README.md); for the other agent code and
the metrics analysis, see [`README.md`](README.md).

All commands below run from this folder, `ski-agent/`, unless stated otherwise. Placeholders in angle brackets and
every password come from the owner of that service. Never put a password in a file in the repository or on a
command line; the commands below read it without echo (`read -rs`).

## 1. Overview

The Concierge and the Recap run **inside one Python worker process** (`ski_agent.worker`). The worker consumes job
messages from RabbitMQ and runs up to `WORKER_PREFETCH` of them at once, of either kind: `kind = "ask"` jobs go to the
Concierge (`src/ski_agent/worker/concierge_adapter.py`), `kind = "recap"` jobs to the Recap
(`src/ski_agent/recap/recap_handler.py`). Both use the same model client, so they share one circuit breaker.
The Recap code runs only when a recap job arrives. There is no separate web service and no container definition: the
worker runs as a Python process from a virtual environment, and it opens no network port.

```
RabbitMQ concierge.jobs ──► Python worker (ski_agent.worker: "ask" → Concierge, "recap" → Recap)
                                ├─► LLM endpoint     POST <LLM_BASE_URL>/v1/chat/completions
                                ├─► ski-server API   GET  <SKI_API_BASE_URL>/skiers/{id}/stats, /resorts/{id}/leaderboard
                                ├─► PostgreSQL       concierge_job row; daily_recap; schema concierge (history, RAG)
                                ├─► RabbitMQ         answers to concierge.results
                                └─► local files      METRICS_DIR/jobs-*.jsonl, samples-*.jsonl
```

## 2. External services (managed by their owners)

The worker needs these services running and reachable. Ask each owner for the values in the last column.

| Service | What the worker needs from it | Values to get from the owner |
|---|---|---|
| PostgreSQL (database `ski`) | the table `concierge_job` (created by ski-server); permission to create `daily_recap` (the worker creates it at startup); the schema `concierge` with the Conversation History and RAG tables; the pgvector extension; the resort corpus loaded (only for `RAG_BACKEND=postgres`, the default) | host, port, database, user, password → `AGENT_DB_DSN` |
| RabbitMQ | the queue `concierge.jobs` and the exchange `concierge.results` | host, port, user, password → `RABBITMQ_URL` |
| ski-server | has started once against the same database (it creates `concierge_job`); the read endpoints `/skiers/{id}/stats` and `/resorts/{id}/leaderboard` | base URL → `SKI_API_BASE_URL` |
| LLM (the course's mock LLM, not in this repository) | an OpenAI-style `POST /v1/chat/completions` | base URL (and key, if any) → `LLM_BASE_URL`, `LLM_API_KEY` |

The database objects in the `concierge` schema and the corpus are set up with the scripts described in
[`README.md`](README.md) (this folder), not as part of deploying the worker. The job message and result formats are in
[`../HANDSHAKE_AGENT.md`](../HANDSHAKE_AGENT.md).

## 3. Prerequisites and Python packages

- **Python 3.11 or newer** (the code uses `asyncio.timeout`; the tests run on Python 3.11).
- Network access from the worker node to the four services of §2.
- Outbound internet on the first start, or a pre-filled model cache: the embedding model
  `sentence-transformers/all-MiniLM-L6-v2` (about 90 MB) is downloaded to `~/.cache/fastembed`
  (`RAG_EMBEDDING_CACHE_DIR`).

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt -r src/ski_agent/concierge-service/requirements.txt
```

`requirements.txt` holds the worker's dependencies (aio-pika, psycopg 3 and its pool, psycopg2 for the recap store,
httpx, pydantic, pytest);
`src/ski_agent/concierge-service/requirements.txt` adds `fastembed` (embeddings) and the psycopg pool extra. There is
no `.env` file for the worker: settings are environment variables (§4).

## 4. Configuration

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `RABBITMQ_URL` | **yes** | – | `amqp://<user>:<password>@<rabbit-host>:5672/` |
| `AGENT_DB_DSN` | **yes** | – | PostgreSQL for job rows **and** Concierge history/RAG (one database). URL `postgresql://<user>:<password>@<db-host>:5432/ski` or keyword form `host=<db-host> port=5432 dbname=ski user=<user> password=<password>`; not a `jdbc:` URL |
| `SKI_API_BASE_URL` | **yes** | – | the ski-server base URL, e.g. `http://<ALB_DNS>/ski-servlet` |
| `LLM_BASE_URL` | no | `http://localhost:9000` | LLM base URL; the worker posts to `<LLM_BASE_URL>/v1/chat/completions` |
| `LLM_MODEL` | no | `mock-llm-1` | model name sent in each request |
| `LLM_API_KEY` | no | unset | sent as a Bearer token, only if set |
| `LLM_MAX_CONNECTIONS` | no | `64` | HTTP connection pool to the LLM |
| `WORKER_KINDS` | no | `recap,ask` | job kinds handled: `recap,ask` both, `ask` Concierge only, `recap` Recap only (§5) |
| `WORKER_PREFETCH` | no | `8` | jobs run at once by this process |
| `JOBS_QUEUE` | no | `concierge.jobs` | queue consumed; keep the default unless ski-server uses another |
| `BREAKER_COUNT_RATE_LIMIT` | no | `0` | `1` = a 429 counts as a circuit-breaker failure |
| `RAG_BACKEND` | no | `postgres` | `postgres` (production; needs the RAG tables, pgvector and the corpus) or `memory` (local development only: the corpus in `src/ski_agent/concierge-service/data/resort_corpus/` is loaded into memory) |
| `RAG_CORPUS_DIR` | no | `src/ski_agent/concierge-service/data/resort_corpus` | corpus for the `memory` backend |
| `RAG_EMBEDDING_MODEL` | no | `sentence-transformers/all-MiniLM-L6-v2` | must match the model the corpus was ingested with |
| `RAG_EMBEDDING_CACHE_DIR` | no | `$FASTEMBED_CACHE_PATH` or `~/.cache/fastembed` | model cache |
| `RAG_EMBEDDING_THREADS` | no | library default | ONNX Runtime threads |
| `METRICS_DIR` | no | `logs` | folder for the metrics files `jobs-<host>-<pid>.jsonl` and `samples-<host>-<pid>.jsonl`; relative to the folder the worker starts in; empty = no metrics files |
| `METRICS_SAMPLE_S` | no | `2` | seconds between two lines of `samples-*.jsonl` |

Sources: `src/ski_agent/worker/__main__.py`, `src/ski_agent/gateway/llm_api.py`,
`src/ski_agent/concierge-service/app/retrieval/config.py` and `.../embeddings.py`.

The worker builds the Conversation History pool from `AGENT_DB_DSN` with its built-in defaults: `DB_URL`, `DB_USER`,
`DB_PASSWORD` and `HISTORY_DB_*` are **not** read by the worker (only by the database scripts of [`README.md`](README.md)).

Example (the passwords are read without echo, then placed into the variables):

```bash
read -rs DB_PW && read -rs RABBIT_PW
export AGENT_DB_DSN="host=<db-host> port=5432 dbname=ski user=<user> password=$DB_PW"
export RABBITMQ_URL="amqp://<user>:$RABBIT_PW@<rabbit-host>:5672/"
export SKI_API_BASE_URL="http://<ALB_DNS>/ski-servlet"
export LLM_BASE_URL="http://<llm-host>:<port>"     # confirm with the LLM's owner
export METRICS_DIR="$PWD/logs"                      # an absolute path, so the files are easy to find and collect
unset DB_PW RABBIT_PW
```

## 5. Start the worker

With the variables of §4 exported:

```bash
PYTHONPATH=src .venv/bin/python -m ski_agent.worker
```

The process runs in the foreground and logs to stderr at INFO. The repository has no service unit or container
definition for it; to keep it running after logout, use your own process supervisor.

What happens at startup (`src/ski_agent/worker/__main__.py`), in order; any failure stops the process:
1. connects to PostgreSQL with `AGENT_DB_DSN` and checks that `concierge_job` exists;
2. builds the LLM client (`LLM_*`) and the tool client (`SKI_API_BASE_URL`);
3. for `recap`: creates the table `daily_recap` if it is missing
   (`src/ski_agent/recap/daily_recap_schema.sql`, `CREATE TABLE IF NOT EXISTS`);
4. for `ask`: opens the Conversation History pool (it also creates the `concierge` history tables if they are
   missing), loads the embedding model, and builds the retriever (`RAG_BACKEND=postgres`: a read-only check of
   pgvector, the table and its columns; it raises `RetrievalUnavailableError` if any is missing; no silent fallback);
5. logs `handling ask, recap` (or only the kinds of `WORKER_KINDS`), and `metrics: <jobs file>, <samples file>`
   unless `METRICS_DIR` is empty;
6. connects to RabbitMQ and logs `consuming concierge.jobs with prefetch <n>`.

**Job kinds.** `WORKER_KINDS` defaults to `recap,ask`. Keep the default unless another worker handles the other kind:
recap and ask jobs share the queue, so a worker without a kind closes every job of that kind it receives as failed
(`unsupported_kind:<kind>`). A load test that sends only questions still sends a recap at the end (the sample
`post_recap` request), so its workers need `recap` too. Recap jobs answer from the skier's stats with one model call;
when the model is unavailable they are still `done`, with the facts only (`degraded: true`). Each (skier, day) recap
is stored once in `daily_recap` and served from there afterwards, without a model call.

**Queue behavior.** The worker declares `concierge.jobs` as ski-server does (durable, no arguments) and acks a message
only after the job row is written, the result published and, for `ask`, the conversation turn saved; a message unacked
when the worker stops or dies goes back to the queue. `WORKER_PREFETCH` is how many jobs one process runs at once; to
use more than one process on a node, start the command again (each process writes its own metrics files).

**Metrics.** Each process writes one line per job to `METRICS_DIR/jobs-<host>-<pid>.jsonl` and one line every
`METRICS_SAMPLE_S` seconds to `METRICS_DIR/samples-<host>-<pid>.jsonl` (queue depth, jobs in flight, breaker state).
The files only grow; the worker never deletes them. After a load test, copy them next to JMeter's `results.jtl` and
analyze the run with `scripts/collect_run.sh` or `scripts/analyze.py` ([`README.md`](README.md), *Metrics and
load-test analysis*). `collect_run.sh` looks for the files in `ski-agent/logs` under the SSH user's home folder;
set `AGENT_METRICS_DIR` when collecting if `METRICS_DIR` points elsewhere.

## 6. Verify

The worker has no health endpoint. Check it in this order:

1. **Started:** the log shows `handling ask, recap`, `metrics: ...` and `consuming concierge.jobs with prefetch <n>`,
   and no traceback. The samples file gets a line every `METRICS_SAMPLE_S` seconds:
   `tail -n 1 "$METRICS_DIR"/samples-*.jsonl` shows `"breaker":"closed"` and a `queue_depth`.
2. **Tools reachable from the worker node:** `curl -s "$SKI_API_BASE_URL/skiers/<skierID>/stats"` returns the
   skier's stats (use a skier that has data in the database).
3. **LLM reachable from the worker node** (expected: a JSON body with `choices[0].message` and `usage`):

   ```bash
   curl -s -X POST "$LLM_BASE_URL/v1/chat/completions" -H 'Content-Type: application/json' \
     -d '{"model":"mock-llm-1","messages":[{"role":"user","content":"hello"}]}'
   ```

4. **End to end (manual; not yet run against a live deployment):** questions reach the Concierge only through the
   ski-server WebSocket `/ski-servlet/concierge-ws` (there is no `POST /concierge`). With the `websockets` package that
   `requirements.txt` installs (via `uvicorn[standard]`):

   ```bash
   .venv/bin/python - <<'EOF'
   import asyncio, json, websockets
   async def main():
       async with websockets.connect("ws://<ski-server-host>/ski-servlet/concierge-ws") as ws:
           print(await ws.recv())                                      # {"event":"connected",...}
           await ws.send(json.dumps({"requestId": "q1", "skierID": 7, "question": "How did I do today?"}))
           await ws.send(json.dumps({"requestId": "r1", "kind": "recap", "skierID": 7}))
           for _ in range(4):                                          # per request: "queued", then "answer" (or "timeout")
               print(await asyncio.wait_for(ws.recv(), 20))
   asyncio.run(main())
   EOF
   ```

   Expected: for each request, `queued` with a `jobId`, then `answer` with code 200 (`degraded: true` when the answer
   is the facts-only fallback). The worker logs one line per job:
   `job <jobId> kind=ask outcome=done degraded=... reason=... wait_ms=... run_s=...`, and `jobs-*.jsonl` in
   `METRICS_DIR` gets one line per job. The job row can be read afterwards with
   `curl -s http://<ski-server-host>/ski-servlet/concierge/<jobId>`.

## 7. Tests

The tests of the worker, Recap, gateway, tools and metrics (`tests/`, one subfolder per package) need no running
services; the database and broker tests are skipped unless `AGENT_TEST_DB_DSN` and `AGENT_TEST_AMQP_URL` point at
local throwaway instances ([`README.md`](README.md), *Tests*):

```bash
.venv/bin/python -m pytest tests -q
```

The Concierge tests need no running services and **never use the shared database**:

```bash
cd src/ski_agent/concierge-service
../../../.venv/bin/python -m pytest -q
```

Without database URLs, the PostgreSQL and pgvector integration tests are skipped. To run them against local
throwaway containers, set `CONCIERGE_TEST_DB_URL` and `CONCIERGE_TEST_PGVECTOR_URL` as shown in the Concierge README
(sections *Conversation History* → **Tests** and *Resort RAG* → **Tests**); the tests refuse any non-local host.

## 8. Troubleshooting

| Symptom | Cause | What to do |
|---|---|---|
| `KeyError: 'AGENT_DB_DSN'` (or `'SKI_API_BASE_URL'`, `'RABBITMQ_URL'`) at startup | required variable not exported | export it (§4) |
| `RuntimeError: table concierge_job not found: start ski-server first, it creates the table` | ski-server has not started against this database, or `AGENT_DB_DSN` points at another database | check `AGENT_DB_DSN`; ask the ski-server owner |
| `database connection string is a JDBC URL ...` | the Java form `jdbc:postgresql://...` was used | use `postgresql://...` or the keyword form (§4) |
| `RetrievalUnavailableError` at startup | pgvector, `concierge.resort_documents` or its columns are missing | ask the database owner (pgvector) and see [`README.md`](README.md) for the RAG setup; for local development only, `RAG_BACKEND=memory` |
| warning `RAG: no documents for model ...; run scripts/ingest_resort_docs.py` | the RAG table is empty, or the corpus was ingested with another `RAG_EMBEDDING_MODEL` | load the corpus ([`README.md`](README.md)) with the same model |
| first start is slow or fails offline | embedding model download (about 90 MB) | allow outbound access once, or copy the cache into `RAG_EMBEDDING_CACHE_DIR` |
| jobs end `failed` with `sla_expired_in_queue` | the job waited more than 12 s in the queue (the SLA counts from job creation) | run more workers or raise `WORKER_PREFETCH`; check the worker is consuming (§6) |
| `ask` jobs end `failed` with `no_conversation_id` | the job message has no `conversationId` (ski-server sends it with every `ask` job since commit `88c8412`; the Concierge never substitutes one) | check the ski-server version with its owner |
| jobs end `failed` with `unsupported_kind:recap` (or `:ask`) | that kind is missing from `WORKER_KINDS` while such jobs are being sent | see §5 |
| answers are all `degraded`, or jobs fail with `llm_unavailable:...` | the LLM is unreachable, slow or rate limiting | check `LLM_BASE_URL` (§6 step 3); ask the LLM's owner how it is configured |
| permission error creating `daily_recap` at startup | the database user may not create tables in the default schema | ask the database owner, or run `daily_recap_schema.sql` once as a user that may |
| every recap logs a traceback "saving the recap ... failed" and recaps are never reused | `daily_recap` is missing or unreachable; recap answers still go out, but are not stored | check the startup log for step 3 of §5 and the database connection |
| no `jobs-*.jsonl` / `samples-*.jsonl` files | `METRICS_DIR` is empty, or the worker started in another folder (a relative `METRICS_DIR` is relative to it) | check the `metrics: ...` line in the startup log; use an absolute `METRICS_DIR` |

## 9. Shutdown

- **Worker:** Ctrl-C or `kill -TERM <pid>`. It stops taking new jobs, waits up to 20 s for running jobs, then closes
  the connection; any job still unacked returns to the queue (`src/ski_agent/worker/mq_job_consumer.py`). The metrics
  files get their last lines before the process exits.
- **Metrics files:** they stay in `METRICS_DIR` after the worker stops. Delete them only after the runs that need them
  were collected; the analysis keeps only the jobs of a run's own time window, so old lines do no harm.
- **Model cache:** `~/.cache/fastembed` (or `RAG_EMBEDDING_CACHE_DIR`) can be deleted; it is downloaded again on the
  next start.
