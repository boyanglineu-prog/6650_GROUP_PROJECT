# Agent (Python: Concierge + Recap)

| path | what it is |
|---|---|
| `setup_history_db.sh` | Conversation History database setup: creates `concierge.conversations` and `concierge.conversation_messages` in the shared database. Idempotent, non-destructive, no pgvector needed. |
| `setup_rag_db.sh` | Resort RAG database setup: enables pgvector and creates the agent's table `concierge.resort_documents` in the shared database. Idempotent, non-destructive. |
| `requirements.txt` | Python dependencies of the shared agent code (`src/ski_agent/`). |
| `src/ski_agent/concierge-service/` | The Concierge (agent loop, Conversation History, Resort RAG). Its own `requirements.txt` and `README.md` (design, configuration, tests). |
| `src/ski_agent/recap_service/`, `resilience/`, `tools/` | Recap agent, LLM resilience, tool layer (shared). |

The agent uses the **shared** PostgreSQL of `../ski-database/` (database `ski`, user `ski`); it does not run its own
database. Everything it creates is in the schema `concierge`, with no foreign keys to the Java tables:

| object | created by | when |
|---|---|---|
| extension `vector` (pgvector) | `setup_rag_db.sh` | once per database |
| `concierge.resort_documents` (+ constraints, index `resort_documents_scope`) | `setup_rag_db.sh`; also re-applied (`IF NOT EXISTS`) by the ingestion script | once; then a no-op |
| documents in `concierge.resort_documents` | `scripts/ingest_resort_docs.py` | when the corpus or the embedding model changes |
| `concierge.conversations`, `concierge.conversation_messages` (+ keys, constraints, index `conversation_messages_recent`) | `setup_history_db.sh`; also the agent at startup (`IF NOT EXISTS`) | once; then a no-op |
| conversations and messages | the worker, one turn per `done` job, saved after the job result is stored (`ConciergeAdapter.after_finish`) | at run time |

Each schema lives in one file, which the setup script applies as it is, so there is no second copy to keep in sync:
`src/ski_agent/concierge-service/app/memory/concierge_schema.sql` (history; `setup_history_db.sh` and the agent's
startup) and `src/ski_agent/concierge-service/app/retrieval/resort_documents_schema.sql` (RAG; `setup_rag_db.sh`,
after `CREATE EXTENSION`, and the ingestion script).
Embeddings are `VECTOR(384)` (`sentence-transformers/all-MiniLM-L6-v2`). No vector index on purpose: about 500 rows,
so an exact cosine scan is fast and always returns the true top-k within a resort.

## First-time setup: order

| # | step | who / where | how often |
|---|---|---|---|
| 0 | Shared PostgreSQL runs `pgvector/pgvector:pg16` (needed by step 2, not by step 1) | `ski-database/` owner, database node | once |
| 1 | **History schema:** `bash setup_history_db.sh` | agent node (or database node with `--docker pg`) | once; safe to repeat |
| 2 | **RAG schema:** `bash setup_rag_db.sh` | agent node (or database node with `--docker pg`) | once; safe to repeat |
| 3 | **Corpus:** `scripts/ingest_resort_docs.py` | agent node | once, then only when the corpus files or the embedding model change |
| 4 | **Start the agent** | agent node | every deploy / restart |

Steps 1 and 2 are independent: either order, or at the same time. Neither creates or changes the other's tables,
and both take the agent's schema lock (`pg_advisory_xact_lock(hashtext('concierge.schema'))`, the same one the
agent's startup takes) around `CREATE SCHEMA concierge`, so they never collide on a fresh database. Step 1 can run
before step 0 (plain `postgres:16` is enough for history); step 1 is also optional, since the agent creates the same
tables at startup, but running it first checks the connection and the permissions before the agent is deployed.

Steps 2 to 4 each need the previous one, and each is its own command: setup never loads documents, ingestion never runs
on its own, and startup changes nothing in the database for RAG. At startup the agent only opens its connection pool
(`PostgresConversationHistory`, which also creates the Conversation History tables), loads the embedding model, and
runs `create_resort_retriever(...)` -> `verify()`: a read-only check that pgvector, the table, `embedding vector(384)`
and `lift_ids` exist. If they do not, startup fails with `RetrievalUnavailableError` ("run setup / ingestion"), never
with a silent fallback; an empty table only logs a warning (step 2 not done yet). Steps 1 to 3 can be run again at
any time while the agent is running: steps 1 and 2 change nothing, and step 3 updates only changed documents in one
transaction.

## Conversation History database: deploy

**Needs:** the shared PostgreSQL 16 (pgvector not required), a `psql` client or `--docker pg` on the database node,
port 5432 open from that node, and the `DB_*` variables below (the same as for the RAG setup).

**Steps** (from this folder, `ski-agent/`):
```bash
export DB_URL=postgresql://<db-private-ip>:5432/ski DB_USER=ski
read -rs DB_PASSWORD && export DB_PASSWORD

bash setup_history_db.sh --check   # read-only: connection, what exists (exit 4 = not set up yet)
bash setup_history_db.sh           # schema in one transaction, then verify; prints "ready"
```
Or on the database node: `DB_URL=postgresql://localhost:5432/ski DB_USER=ski bash setup_history_db.sh --docker pg`.

It applies `app/memory/concierge_schema.sql` and checks what `PostgresConversationHistory` relies on: both tables,
the primary keys, the foreign key `conversation_messages_conversation_fk`, the check `conversation_messages_role_check`,
the unique `conversation_messages_turn_unique` (`append_turn`'s `ON CONFLICT` needs it: a retried job never stores a
turn twice) and the index `conversation_messages_recent (conversation_id, id DESC)`. Only `CREATE ... IF NOT EXISTS`:
no `DROP`, `TRUNCATE`, `DELETE` or `UPDATE`, existing conversations are kept, and running it again changes nothing.
It never alters an existing table: if one differs (for example a table created by hand without the unique
constraint), it reports `MISSING ...` and exits 4, and the table and its rows stay as they are. Exit codes: 0 ready,
1 configuration, 2 cannot connect or the SQL failed (rolled back, nothing changed), 4 not set up / verification failed.

## Resort RAG database: deploy

**Needs:**
- The shared PostgreSQL server must run an image **with pgvector**: `pgvector/pgvector:pg16` (PostgreSQL 16 plus
  pgvector). `../ski-database/setup_postgres.sh` currently starts `postgres:16`, which has **no** pgvector files;
  `setup_rag_db.sh` then stops with exit code 3 and changes nothing. Switching the image is a change to the shared
  server, for the `ski-database/` owner (same PostgreSQL 16 data format, so the `pgdata` volume can be kept; the
  container has to be recreated, a short outage). Agree on it before deploying RAG.
- The first `CREATE EXTENSION` needs a superuser or the database owner. `ski` is both on the `ski-database/` setup.
- A PostgreSQL client: `psql` on the node that runs the script (`sudo dnf install -y postgresql16`), **or** run the
  script on the database node with `--docker pg` (uses the `psql` inside the `pg` container).
- Port 5432 open from that node to the database node (`../ski-database/README.md`: open to the agent node).

**Environment** (the same variables as `setup_history_db.sh` and the ingestion script; the worker itself does not
read them, it connects with `AGENT_DB_DSN`, see `DEPLOYMENT.md`):

| variable | example | meaning |
|---|---|---|
| `DB_URL` | `postgresql://<db-private-ip>:5432/ski` | libpq URL (not the Java `jdbc:` URL); private address of the database node |
| `DB_USER` | `ski` | database user |
| `DB_PASSWORD` | (from the `ski-database/` owner) | read it without echo: `read -rs DB_PASSWORD && export DB_PASSWORD`; never put it in a file in the repo or on a command line |

**Steps** (from this folder, `ski-agent/`, on the agent node):
```bash
export DB_URL=postgresql://<db-private-ip>:5432/ski DB_USER=ski
read -rs DB_PASSWORD && export DB_PASSWORD

bash setup_rag_db.sh --check     # read-only: connection, pgvector, what exists (exit 4 = not set up yet)
bash setup_rag_db.sh             # CREATE EXTENSION + schema in one transaction, then verify; prints "ready"
```
Or on the database node, with the client inside the container (the URL is then as seen from inside it):
```bash
DB_URL=postgresql://localhost:5432/ski DB_USER=ski bash setup_rag_db.sh --docker pg
```

Running it again is safe and changes nothing: only `CREATE ... IF NOT EXISTS` / `ADD COLUMN IF NOT EXISTS`, no
`DROP`, `TRUNCATE`, `DELETE` or `UPDATE`, and existing rows are kept. It takes the agent's schema lock (see the order
above) and the same advisory lock as the ingestion script, so it never changes the schema while an ingestion is writing. On any error the transaction rolls
back. Exit codes: 0 ready, 1 configuration, 2 cannot connect or the SQL failed (nothing changed), 3 pgvector not
available on the server, 4 not set up / verification failed.

## Resort RAG corpus: ingest

Separate from the schema setup. Run it after `setup_rag_db.sh`, and again whenever the corpus files
(`src/ski_agent/concierge-service/data/resort_corpus/`) or the embedding model change. Uses the same `DB_*` variables.
```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt -r src/ski_agent/concierge-service/requirements.txt

cd src/ski_agent/concierge-service
../../../.venv/bin/python scripts/ingest_resort_docs.py --dry-run     # what would change; rolls back
../../../.venv/bin/python scripts/ingest_resort_docs.py               # insert new, update changed, skip unchanged
../../../.venv/bin/python scripts/ingest_resort_docs.py --full-sync   # also delete documents removed from the corpus
```
The first run downloads the embedding model (about 90 MB) to `~/.cache/fastembed` (`RAG_EMBEDDING_CACHE_DIR`) and
embeds the 508 sample documents; later runs re-embed only documents whose content changed. Without `--full-sync`
nothing is ever deleted. Exit codes: 0 ok, 1 corpus/configuration, 2 database (for example pgvector missing).

## Verify

1. `bash setup_history_db.sh --check` prints `ok` for both tables, the five constraints and the index, the number of
   conversations and messages, and `ready`.
2. `bash setup_rag_db.sh --check` prints `ok` for the extension, the table, `embedding vector(384)`, `lift_ids integer[]`,
   the index and the six constraints, then `documents: 508` and `ready`.
3. Run the ingestion again: `inserted=0 updated=0 skipped=508`.
4. On the database node (read-only):
   ```bash
   docker exec pg psql -U ski -d ski -c "SELECT document_type, count(*) FROM concierge.resort_documents GROUP BY 1 ORDER BY 1"
   ```
   general 21, hours 20, lift 400, trail 67.
5. The Concierge's startup check passes: `create_resort_retriever(...)` calls `verify()`, which reports
   `{'pgvector': ..., 'documents': 508, 'model': 'sentence-transformers/all-MiniLM-L6-v2'}`; it raises
   `RetrievalUnavailableError` instead if pgvector, the table or the `lift_ids` column is missing.

Tests never use the shared database: the setup scripts are tested by `tests/test_history_db_setup.py` and
`tests/test_rag_db_setup.py` against local containers only (`CONCIERGE_TEST_DB_URL`, `CONCIERGE_TEST_PGVECTOR_URL`;
see `src/ski_agent/concierge-service/README.md`).
