#!/bin/bash
# Resort RAG database setup for the agent: enables pgvector and creates concierge.resort_documents
# (columns, constraints, index) in the SHARED database `ski`. ski-database/ owns the server itself.
#   export DB_URL=postgresql://<db-private-ip>:5432/ski DB_USER=ski
#   read -rs DB_PASSWORD && export DB_PASSWORD
#   bash setup_rag_db.sh --check            # read-only: report what is there, change nothing
#   bash setup_rag_db.sh                    # enable pgvector + apply the schema, then verify
#   bash setup_rag_db.sh --docker pg        # the same, with psql inside the container `pg` (on the database node)
#
# Same connection settings as the agent and src/ski_agent/concierge-service/scripts/ingest_resort_docs.py:
# DB_URL (libpq URL, not JDBC), DB_USER, DB_PASSWORD. The password reaches psql through the environment
# only (never a command line) and is never printed. ~/.pgpass works too (leave DB_PASSWORD unset).
#
# Applies, in ONE transaction: CREATE EXTENSION IF NOT EXISTS vector, then the service's own schema file
# app/retrieval/resort_documents_schema.sql (the file the ingestion script applies too, so there is one
# copy of the schema). Idempotent and non-destructive: only CREATE ... IF NOT EXISTS / ADD COLUMN IF NOT
# EXISTS; no DROP, TRUNCATE, DELETE or UPDATE; existing rows are kept. Running it again changes nothing.
# Schema only: load the documents afterwards with scripts/ingest_resort_docs.py (see README.md).
#
# Exit codes: 0 ready, 1 usage/configuration, 2 database unreachable or the SQL failed (rolled back,
# nothing changed), 3 pgvector not available on this server, 4 not set up / verification failed.
set -euo pipefail

AGENT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCHEMA_FILE="$AGENT_DIR/src/ski_agent/concierge-service/app/retrieval/resort_documents_schema.sql"
TABLE="concierge.resort_documents"
DIMENSIONS=384   # EMBEDDING_DIMENSIONS in app/retrieval/embeddings.py (all-MiniLM-L6-v2)
CONSTRAINTS="resort_documents_global_only_general resort_documents_lift_ids_range resort_documents_lift_needs_lift_id resort_documents_lift_range resort_documents_resort_range resort_documents_type_check"

usage() {
    echo "usage: bash $(basename "$0") [--check] [--docker CONTAINER]   (needs DB_URL; DB_USER, DB_PASSWORD optional)" >&2
    exit 1
}

CHECK_ONLY=0
CONTAINER=""
while [ $# -gt 0 ]; do
    case "$1" in
        --check) CHECK_ONLY=1 ;;
        --docker) [ $# -ge 2 ] || usage; CONTAINER="$2"; shift ;;
        -h|--help) usage ;;
        *) echo "unknown argument: $1" >&2; usage ;;
    esac
    shift
done

DB_URL="${DB_URL:-}"
[ -n "$DB_URL" ] || { echo "error: DB_URL is not set (postgresql://<db-host>:5432/ski)" >&2; exit 1; }
case "$DB_URL" in
    jdbc:*) echo "error: DB_URL is a JDBC URL; use postgresql://<db-host>:5432/ski" >&2; exit 1 ;;
    postgresql://*|postgres://*) ;;
    *) echo "error: DB_URL must start with postgresql://" >&2; exit 1 ;;
esac
[ -f "$SCHEMA_FILE" ] || { echo "error: $SCHEMA_FILE not found" >&2; exit 1; }

# libpq reads these; exported for this script's psql only. Never echoed.
if [ -n "${DB_USER:-}" ]; then export PGUSER="$DB_USER"; fi
if [ -n "${DB_PASSWORD:-}" ]; then export PGPASSWORD="$DB_PASSWORD"; fi
export PGCONNECT_TIMEOUT="${PGCONNECT_TIMEOUT:-5}" PGAPPNAME="skitrak-rag-setup"

if [ -n "$CONTAINER" ]; then
    command -v docker >/dev/null || { echo "error: docker not found" >&2; exit 1; }
    # -e NAME without a value copies NAME from this environment (the value is not on the command line)
    PSQL=(docker exec -i -e PGUSER -e PGPASSWORD -e PGCONNECT_TIMEOUT -e PGAPPNAME "$CONTAINER" psql)
else
    command -v psql >/dev/null || { echo "error: psql not found (install a PostgreSQL client, or use --docker <container>)" >&2; exit 1; }
    PSQL=(psql)
fi

psql_run() { "${PSQL[@]}" -X -q -v ON_ERROR_STOP=1 -d "$DB_URL" "$@"; }
query() { psql_run -At -c "$1"; }

# the target, without any credentials that may be in the URL
TARGET="$(printf '%s' "$DB_URL" | sed -E 's#^(postgres(ql)?://)[^@/]*@#\1#; s#\?.*$##')"
echo "target: $TARGET${CONTAINER:+ (psql in container $CONTAINER)}"

# 1. connection
if ! INFO="$(query "SELECT current_database() || ' as ' || current_user || ', PostgreSQL ' || current_setting('server_version')")"; then
    echo "error: cannot connect (check DB_URL, DB_USER, DB_PASSWORD and that port 5432 is open to this node)" >&2
    exit 2
fi
echo "connected: $INFO"

# 2. pgvector on this server
INSTALLED="$(query "SELECT extversion FROM pg_extension WHERE extname = 'vector'")"
AVAILABLE="$(query "SELECT default_version FROM pg_available_extensions WHERE name = 'vector'")"
if [ -n "$INSTALLED" ]; then
    echo "pgvector: enabled (version $INSTALLED)"
elif [ -n "$AVAILABLE" ]; then
    echo "pgvector: available (version $AVAILABLE), not enabled in this database yet"
else
    cat >&2 <<'EOF'
error: pgvector is not available on this PostgreSQL server.
  Its image has no pgvector files (the plain postgres:16 image does not include them), so
  CREATE EXTENSION vector cannot work. The server has to run an image with pgvector, for example
  pgvector/pgvector:pg16 (PostgreSQL 16 plus pgvector). That is a change to the shared server
  (ski-database/), for its owner; this script does not change the server. Nothing was changed.
EOF
    exit 3
fi

# 3. apply: one transaction, ON_ERROR_STOP -> the first error rolls everything back
if [ "$CHECK_ONLY" -eq 0 ]; then
    if ! {
        echo "SET LOCAL client_min_messages = warning;"   # no 'already exists, skipping' notices on a re-run
        # the agent's schema lock first (CREATE SCHEMA concierge races with setup_history_db.sh and the agent's
        # startup otherwise), then the same lock as ingestion.py: never runs DDL while an ingestion is writing
        echo "SELECT pg_advisory_xact_lock(hashtext('concierge.schema'));"
        echo "SELECT pg_advisory_xact_lock(hashtext('$TABLE'));"
        echo "CREATE EXTENSION IF NOT EXISTS vector;"
        cat "$SCHEMA_FILE"
    } | psql_run --single-transaction -o /dev/null -f -; then
        echo "error: the schema could not be applied; rolled back, nothing changed." >&2
        echo "  (the first CREATE EXTENSION needs a superuser or the database owner)" >&2
        exit 2
    fi
    echo "applied: CREATE EXTENSION vector + ${SCHEMA_FILE#"$AGENT_DIR"/}"
fi

# 4. verify what pg_resort_rag.py (verify, SEARCH_SQL) and ingestion.py (UPSERT_SQL) need
FAILED=0
ok()   { echo "  ok      $1"; }
fail() { echo "  MISSING $1"; FAILED=1; }
echo "verify:"
if [ -n "$(query "SELECT 1 FROM pg_extension WHERE extname = 'vector'")" ]; then ok "extension vector"; else fail "extension vector"; fi
if [ -z "$(query "SELECT to_regclass('$TABLE')")" ]; then
    fail "table $TABLE"
else
    ok "table $TABLE"
    col_type() { query "SELECT format_type(atttypid, atttypmod) FROM pg_attribute WHERE attrelid = '$TABLE'::regclass AND attname = '$1' AND NOT attisdropped"; }
    EMB="$(col_type embedding)"
    if [ "$EMB" = "vector($DIMENSIONS)" ]; then ok "column embedding vector($DIMENSIONS)"; else fail "column embedding vector($DIMENSIONS) (found: ${EMB:-none})"; fi
    LIDS="$(col_type lift_ids)"
    if [ "$LIDS" = "integer[]" ]; then ok "column lift_ids integer[]"; else fail "column lift_ids integer[] (found: ${LIDS:-none})"; fi
    if [ -n "$(query "SELECT to_regclass('concierge.resort_documents_scope')")" ]; then ok "index resort_documents_scope"; else fail "index resort_documents_scope"; fi
    HAVE=" $(query "SELECT string_agg(conname, ' ') FROM pg_constraint WHERE conrelid = '$TABLE'::regclass AND contype = 'c'") "
    for c in $CONSTRAINTS; do
        case "$HAVE" in *" $c "*) ok "constraint $c" ;; *) fail "constraint $c" ;; esac
    done
    DOCS="$(query "SELECT count(*) FROM $TABLE")"
    echo "documents: $DOCS"
    if [ "$DOCS" = "0" ]; then echo "next: load the corpus with scripts/ingest_resort_docs.py (README.md)"; fi
fi

if [ "$FAILED" -ne 0 ]; then
    if [ "$CHECK_ONLY" -eq 1 ]; then echo "not ready: run without --check to set it up" >&2
    else echo "error: verification failed after applying the schema" >&2; fi
    exit 4
fi
echo "ready"
