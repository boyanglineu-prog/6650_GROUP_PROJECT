#!/bin/bash
# Local integration check. Requires Docker, postgres:16 and pgvector/pgvector:pg16.
# Creates disposable containers with no published ports and a temporary folder store.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
agent_schema="$here/../../ski-agent/src/ski_agent/concierge-service/app"
tmp=$(mktemp -d)
source_id=""
restored_id=""
cleanup() {
  if [ -n "$restored_id" ]; then docker rm -fv "$restored_id" >/dev/null; fi
  if [ -n "$source_id" ]; then docker rm -fv "$source_id" >/dev/null; fi
  rm -rf "$tmp"
}
trap cleanup EXIT
source_id=$(docker run -d -e POSTGRES_USER=ski -e POSTGRES_DB=ski \
  -e POSTGRES_PASSWORD="$(openssl rand -hex 16)" pgvector/pgvector:pg16)
for _ in $(seq 1 90); do
  if docker exec "$source_id" pg_isready -qh 127.0.0.1 -U ski; then break; fi
  sleep 1
done
src_sql() { docker exec -i "$source_id" psql -XqAt -U ski -d ski -v ON_ERROR_STOP=1 "$@"; }
src_sql < "$here/../schema.sql"
src_sql < "$here/../views.sql"
export BACKUP_ENV="$tmp/settings"
cat > "$BACKUP_ENV" <<EOF
PG_CONTAINER=$source_id
LOCAL_DIR="$tmp/dumps"
BACKUP_DEST="file://$tmp/store"
RESULTS_DIR="$tmp/reports"
EOF
bash "$here/pg_backup.sh" >/dev/null
# Give both verifiers the same report timestamp, including on a slow laptop.
mkdir "$tmp/bin"
system_date=$(command -v date)
cat > "$tmp/bin/date" <<EOF
#!/bin/sh
if [ "\$*" = '-u +%Y%m%dT%H%M%SZ' ]; then echo 20260101T000000Z; else exec "$system_date" "\$@"; fi
EOF
chmod +x "$tmp/bin/date"
PATH="$tmp/bin:$PATH" bash "$here/pg_restore_verify.sh" > "$tmp/plain.log" &
one=$!
PATH="$tmp/bin:$PATH" bash "$here/pg_restore_verify.sh" > "$tmp/second.log" &
two=$!
rc=0
wait "$one" || rc=$?
wait "$two" || rc=$?
[ "$rc" = 0 ] || { cat "$tmp/plain.log" "$tmp/second.log"; exit 1; }
[ "$(find "$tmp/reports" -name restore_report.json | wc -l)" -eq 2 ]
grep -Fq 'container postgres:16' "$tmp/plain.log"
echo "PASS: two concurrent plain PostgreSQL restores using default settings"

src_sql -c 'CREATE EXTENSION vector'
src_sql < "$agent_schema/memory/concierge_schema.sql"
src_sql < "$agent_schema/retrieval/resort_documents_schema.sql"
src_sql <<'SQL'
INSERT INTO concierge.conversations (id, skier_id) VALUES ('test-turn', 7);
INSERT INTO concierge.conversation_messages (conversation_id, job_id, role, content)
  VALUES ('test-turn', 'test-job', 'assistant', 'Twenty runs');
INSERT INTO concierge.resort_documents
  (document_id, document_type, title, content, source, content_hash, embedding_model, embedding)
  VALUES ('document-1', 'general', 'test', 'snow', 'local', repeat('a',64), 'test-model', array_fill(0.5,ARRAY[384])::vector);
SQL
bash "$here/pg_backup.sh" >/dev/null
rc=0
KEEP_RESTORED=yes bash "$here/pg_restore_verify.sh" > "$tmp/vector.log" || rc=$?
restored_id=$(sed -n 's/.*(KEEP_RESTORED=yes): \([0-9a-f]\{64\}\)$/\1/p' "$tmp/vector.log")
[ "$rc" = 0 ] && [ -n "$restored_id" ] || { cat "$tmp/vector.log"; exit 1; }
grep -Fq 'container pgvector/pgvector:pg16' "$tmp/vector.log"
restored_sql=(docker exec -i "$restored_id" psql -XqAt -U postgres -d ski -v ON_ERROR_STOP=1)
[ "$("${restored_sql[@]}" -c 'SELECT vector_dims(embedding) FROM concierge.resort_documents')" = 384 ]
[ "$("${restored_sql[@]}" -c 'SELECT content FROM concierge.conversation_messages')" = 'Twenty runs' ]
echo "PASS: Agent tables, message text and stored embedding restored"
"${restored_sql[@]}" -c 'DELETE FROM concierge.conversation_messages'
manifest=$(sed -n 's/.* -> //p' "$tmp/vector.log" | head -1)/manifest.json
rc=0
python3 "$here/dbcheck.py" verify --manifest "$manifest" --restored-psql "${restored_sql[*]}" > "$tmp/check" || rc=$?
if [ "$rc" != 1 ] || ! grep -Fq 'concierge.conversation_messages 0 (backup window 1..1)' "$tmp/check"; then
  cat "$tmp/check"; exit 1
fi
echo "PASS: verifier rejected a restored database with a missing Agent message"
