# Deployment: Concierge Service (Python)

This guide covers **only** the Python Concierge (the `ask` job handler): its packages, its configuration, how to start
it, and how to check that it works. The infrastructure it connects to is deployed and managed by other team members
and is not covered here. For the Concierge's design (agent loop, limits, fallback, history, RAG), see
[`src/ski_agent/concierge-service/README.md`](src/ski_agent/concierge-service/README.md).

All commands below run from this folder, `ski-agent/`, unless stated otherwise. Placeholders in angle brackets and
every password come from the owner of that service. Never put a password in a file in the repository or on a
command line; the commands below read it without echo (`read -rs`).

## 1. Overview

The Concierge runs **inside the Python worker process** (`ski_agent.worker`). The worker consumes job messages from
RabbitMQ and hands `kind = "ask"` jobs to the Concierge (`src/ski_agent/worker/concierge_adapter.py`). There is no
separate Concierge web service and no container definition for it: it runs as a Python process from a virtual
environment, and it opens no network port.

```
RabbitMQ concierge.jobs ──► Python worker (ski_agent.worker, kind "ask" → Concierge)
                                ├─► LLM endpoint     POST <LLM_BASE_URL>/v1/chat/completions
                                ├─► ski-server API   GET  <SKI_API_BASE_URL>/skiers/{id}/stats, /resorts/{id}/leaderboard
                                └─► PostgreSQL       concierge_job row; schema concierge (history, RAG)
```

## 2. External services (managed by their owners)

The Concierge needs these services running and reachable. Ask each owner for the values in the last column.

| Service | What the Concierge needs from it | Values to get from the owner |
|---|---|---|
| PostgreSQL (database `ski`) | the table `concierge_job` (created by ski-server); the schema `concierge` with the Conversation History and RAG tables; the pgvector extension; the resort corpus loaded (only for `RAG_BACKEND=postgres`, the default) | host, port, database, user, password → `AGENT_DB_DSN` |
| RabbitMQ | the queue `concierge.jobs` and the exchange `concierge.results` | host, port, user, password → `RABBITMQ_URL` |
| ski-server | has started once against the same database (it creates `concierge_job`); the read endpoints `/skiers/{id}/stats` and `/resorts/{id}/leaderboard` | base URL → `SKI_API_BASE_URL` |
| LLM (the course's mock LLM, not in this repository) | an OpenAI-style `POST /v1/chat/completions` | base URL (and key, if any) → `LLM_BASE_URL`, `LLM_API_KEY` |

The database objects in the `concierge` schema and the corpus are set up with the scripts described in
[`README.md`](README.md) (this folder), not as part of deploying the worker. The job message and result formats are in
[`../HANDSHAKE_AGENT.md`](../HANDSHAKE_AGENT.md).

## 3. Prerequisites and Python packages

- **Python 3.11 or newer** (the code uses `asyncio.timeout`; developed and tested with Python 3.12).
- Network access from the worker node to the four services of §2.
- Outbound internet on the first start, or a pre-filled model cache: the embedding model
  `sentence-transformers/all-MiniLM-L6-v2` (about 90 MB) is downloaded to `~/.cache/fastembed`
  (`RAG_EMBEDDING_CACHE_DIR`).

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt -r src/ski_agent/concierge-service/requirements.txt
```

`requirements.txt` holds the worker's dependencies (aio-pika, psycopg 3 and its pool, httpx, pydantic, pytest);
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
| `WORKER_KINDS` | no | `recap,ask` | job kinds handled; `ask` = Concierge only (§5) |
| `WORKER_PREFETCH` | no | `8` | jobs run at once by this process |
| `JOBS_QUEUE` | no | `concierge.jobs` | queue consumed; keep the default unless ski-server uses another |
| `BREAKER_COUNT_RATE_LIMIT` | no | `0` | `1` = a 429 counts as a circuit-breaker failure |
| `RAG_BACKEND` | no | `postgres` | `postgres` (production; needs the RAG tables, pgvector and the corpus) or `memory` (local development only: the corpus in `src/ski_agent/concierge-service/data/resort_corpus/` is loaded into memory) |
| `RAG_CORPUS_DIR` | no | `src/ski_agent/concierge-service/data/resort_corpus` | corpus for the `memory` backend |
| `RAG_EMBEDDING_MODEL` | no | `sentence-transformers/all-MiniLM-L6-v2` | must match the model the corpus was ingested with |
| `RAG_EMBEDDING_CACHE_DIR` | no | `$FASTEMBED_CACHE_PATH` or `~/.cache/fastembed` | model cache |
| `RAG_EMBEDDING_THREADS` | no | library default | ONNX Runtime threads |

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
export WORKER_KINDS=ask                             # only if no recap jobs are sent (§5)
unset DB_PW RABBIT_PW
```

## 5. Start the Concierge worker

With the variables of §4 exported:

```bash
PYTHONPATH=src .venv/bin/python -m ski_agent.worker
```

The process runs in the foreground and logs to stderr at INFO. The repository has no service unit or container
definition for it; to keep it running after logout, use your own process supervisor.

What happens at startup (`src/ski_agent/worker/__main__.py`), in order; any failure stops the process:
1. connects to PostgreSQL with `AGENT_DB_DSN` and checks that `concierge_job` exists;
2. builds the LLM client (`LLM_*`) and the tool client (`SKI_API_BASE_URL`);
3. for `ask`: opens the Conversation History pool (it also creates the `concierge` history tables if they are
   missing), loads the embedding model, and builds the retriever (`RAG_BACKEND=postgres`: a read-only check of
   pgvector, the table and its columns; it raises `RetrievalUnavailableError` if any is missing; no silent fallback);
4. logs `handling ask` (or `handling ask, recap`), then connects to RabbitMQ and logs
   `consuming concierge.jobs with prefetch <n>`.

**Job kinds.** `WORKER_KINDS` defaults to `recap,ask`, which also starts the Recap handler (not covered here). To run
only the Concierge, set `WORKER_KINDS=ask`. Recap and ask jobs share the queue, so an ask-only worker closes any
recap job it receives as failed (`unsupported_kind:recap`): run it ask-only only where no recap jobs are sent, or
agree with the team who handles recap.

**Queue behavior.** The worker declares `concierge.jobs` as ski-server does (durable, no arguments) and acks a message
only after the job row is written and the result published; a message unacked when the worker stops or dies goes
back to the queue. `WORKER_PREFETCH` is how many jobs one process runs at once.

## 6. Verify

The worker has no health endpoint. Check it in this order:

1. **Started:** the log shows `handling ask` and `consuming concierge.jobs with prefetch <n>`, and no traceback.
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
           for _ in range(2):                                          # "queued", then "answer" (or "timeout")
               print(await asyncio.wait_for(ws.recv(), 20))
   asyncio.run(main())
   EOF
   ```

   Expected: `queued` with a `jobId`, then `answer` with code 200 (`degraded: true` when the answer is the facts-only
   fallback). The worker logs one line per job:
   `job <jobId> kind=ask outcome=done degraded=... reason=... wait_ms=... run_s=...`. The job row can be read
   afterwards with `curl -s http://<ski-server-host>/ski-servlet/concierge/<jobId>`.

## 7. Tests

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
| recap jobs end `failed` with `unsupported_kind:recap` | `WORKER_KINDS=ask` while recap jobs are being sent | see §5 |
| answers are all `degraded`, or jobs fail with `llm_unavailable:...` | the LLM is unreachable, slow or rate limiting | check `LLM_BASE_URL` (§6 step 3); ask the LLM's owner how it is configured |

## 9. Shutdown

- **Worker:** Ctrl-C or `kill -TERM <pid>`. It stops taking new jobs, waits up to 20 s for running jobs, then closes
  the connection; any job still unacked returns to the queue (`src/ski_agent/worker/mq_job_consumer.py`).
- **Model cache:** `~/.cache/fastembed` (or `RAG_EMBEDDING_CACHE_DIR`) can be deleted; it is downloaded again on the
  next start.
