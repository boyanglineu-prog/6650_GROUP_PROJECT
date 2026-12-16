#!/bin/bash
# Conversation History database setup for the agent: creates concierge.conversations and
# concierge.conversation_messages (keys, constraints, index) in the SHARED database `ski`.
# ski-database/ owns the server itself. Independent of setup_rag_db.sh: no pgvector needed, works on postgres:16.
#   export DB_URL=postgresql://<db-private-ip>:5432/ski DB_USER=ski
#   read -rs DB_PASSWORD && export DB_PASSWORD
#   bash setup_history_db.sh --check        # read-only: report what is there, change nothing
#   bash setup_history_db.sh                # apply the schema, then verify
#   bash setup_history_db.sh --docker pg    # the same, with psql inside the container `pg` (on the database node)
#
# Same connection settings as the agent: DB_URL (libpq URL, not JDBC), DB_USER, DB_PASSWORD. The password reaches
# psql through the environment only (never a command line) and is never printed. ~/.pgpass works too.
#
# Applies the service's own schema file app/memory/concierge_schema.sql (the agent also applies it at startup, so
# this script is for deploying ahead of the first start and for checking). One transaction, under the same advisory
# lock as the agent's startup (concierge.schema), so it never races with an agent starting or with setup_rag_db.sh.
# Idempotent and non-destructive: only CREATE ... IF NOT EXISTS; no DROP, TRUNCATE, DELETE or UPDATE; existing
# conversations and messages are kept. It does not alter an existing table: if one lacks a key, constraint or the
# index, verification reports it (exit 4) instead of changing it.
#
# Exit codes: 0 ready, 1 usage/configuration, 2 database unreachable or the SQL failed (rolled back, nothing
# changed), 4 not set up / verification failed.
set -euo pipefail

AGENT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCHEMA_FILE="$AGENT_DIR/src/ski_agent/concierge-service/app/memory/concierge_schema.sql"
CONVERSATIONS="concierge.conversations"
MESSAGES="concierge.conversation_messages"
# name:type of every constraint the code relies on (append_turn's ON CONFLICT needs the two unique ones)
CONSTRAINTS="conversations_pkey:p conversation_messages_pkey:p conversation_messages_conversation_fk:f conversation_messages_role_check:c conversation_messages_turn_unique:u"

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
export PGCONNECT_TIMEOUT="${PGCONNECT_TIMEOUT:-5}" PGAPPNAME="skitrak-history-setup"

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

# 2. apply: one transaction, ON_ERROR_STOP -> the first error rolls everything back
if [ "$CHECK_ONLY" -eq 0 ]; then
    if ! {
        echo "SET LOCAL client_min_messages = warning;"   # no 'already exists, skipping' notices on a re-run
        # the same lock as PostgresConversationHistory.ensure_schema() (and setup_rag_db.sh for CREATE SCHEMA)
        echo "SELECT pg_advisory_xact_lock(hashtext('concierge.schema'));"
        cat "$SCHEMA_FILE"
    } | psql_run --single-transaction -o /dev/null -f -; then
        echo "error: the schema could not be applied; rolled back, nothing changed." >&2
        exit 2
    fi
    echo "applied: ${SCHEMA_FILE#"$AGENT_DIR"/}"
fi

# 3. verify what PostgresConversationHistory (get_recent, append_turn) needs
FAILED=0
ok()   { echo "  ok      $1"; }
fail() { echo "  MISSING $1"; FAILED=1; }
echo "verify:"
TABLES_OK=1
for t in "$CONVERSATIONS" "$MESSAGES"; do
    if [ -n "$(query "SELECT to_regclass('$t')")" ]; then ok "table $t"; else fail "table $t"; TABLES_OK=0; fi
done
if [ "$TABLES_OK" -eq 1 ]; then
    HAVE=" $(query "SELECT string_agg(conname || ':' || contype::text, ' ') FROM pg_constraint WHERE conrelid IN ('$CONVERSATIONS'::regclass, '$MESSAGES'::regclass)") "
    for c in $CONSTRAINTS; do
        case "$HAVE" in *" $c "*) ok "constraint ${c%%:*}" ;; *) fail "constraint ${c%%:*}" ;; esac
    done
    IDX="$(query "SELECT indexdef FROM pg_indexes WHERE schemaname = 'concierge' AND indexname = 'conversation_messages_recent'")"
    case "$IDX" in *"(conversation_id, id DESC)"*) ok "index conversation_messages_recent (conversation_id, id DESC)" ;;
                   *) fail "index conversation_messages_recent (conversation_id, id DESC)" ;; esac
    echo "conversations: $(query "SELECT count(*) FROM $CONVERSATIONS"), messages: $(query "SELECT count(*) FROM $MESSAGES")"
fi

if [ "$FAILED" -ne 0 ]; then
    if [ "$CHECK_ONLY" -eq 1 ]; then echo "not ready: run without --check to set it up" >&2
    else echo "error: verification failed (an existing table differs from app/memory/concierge_schema.sql; it was not changed)" >&2; fi
    exit 4
fi
echo "ready"
