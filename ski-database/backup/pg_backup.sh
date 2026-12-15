#!/bin/bash
# One backup of the ski database, copied to BACKUP_DEST (S3, or a folder for a laptop test).
#
#   bash pg_backup.sh            # settings: BACKUP_ENV, else backup.env next to this script, else /etc/ski-backup.env
#
# Run by the systemd timer ski-backup.timer on the database node (install_on_db_node.sh), or by hand.
# 1. records every table's row count and the index/view names (dbcheck.py snapshot)
# 2. pg_dump -Fc: one consistent snapshot of the database; it does not block the consumer's writes
# 3. records the counts again (a restore must fall between the two), the dump's SHA-256 and size, into a manifest
# 4. copies the dump, then the manifest, to BACKUP_DEST and checks the stored size (a manifest = a complete backup)
# 5. keeps the newest KEEP_LOCAL dumps in LOCAL_DIR and appends one line to LOCAL_DIR/backups.log
# Any failure: a message in the journal (or on the screen), exit status 1, and no manifest is written.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=backup_lib.sh
source "$HERE/backup_lib.sh"
load_env
: "${BACKUP_DEST:?set BACKUP_DEST (s3://bucket/prefix or file:///folder)}"
LOCAL_DIR="${LOCAL_DIR:-/var/backups/ski}"; KEEP_LOCAL="${KEEP_LOCAL:-2}"
mkdir -p "$LOCAL_DIR"

STAMP=$(date -u +%Y%m%dT%H%M%SZ)
NAME="ski_$STAMP"
DUMP="$LOCAL_DIR/$NAME.dump"
MANIFEST="$LOCAL_DIR/$NAME.manifest.json"
STEP="start"
trap 'rc=$?; rm -f "$DUMP.partial"; log "BACKUP FAILED during: $STEP (exit $rc)"; echo "$STAMP FAILED during $STEP" >> "$LOCAL_DIR/backups.log"; exit 1' ERR

log "backup $NAME: $PG_MODE database $PG_DB -> $BACKUP_DEST"
STEP="row counts before the dump"
SRC_PSQL=$(source_psql)
BEFORE=$(python3 "$HERE/dbcheck.py" snapshot --psql "$SRC_PSQL")

STEP="pg_dump"
STARTED=$(date -u +%Y-%m-%dT%H:%M:%SZ); T0=$(now)
if [ "$PG_MODE" = docker ]; then
  PG_DUMP_VERSION=$(docker exec "$PG_CONTAINER" pg_dump --version)
  docker exec "$PG_CONTAINER" pg_dump -U "$PG_USER" -d "$PG_DB" -Fc > "$DUMP.partial"
else
  PG_DUMP_VERSION=$("$PG_BIN/pg_dump" --version)
  "$PG_BIN/pg_dump" -h "$PG_HOST" -p "$PG_PORT" -U "$PG_USER" -d "$PG_DB" -Fc -f "$DUMP.partial"
fi
DUMP_S=$(since "$T0"); ENDED=$(date -u +%Y-%m-%dT%H:%M:%SZ)
mv "$DUMP.partial" "$DUMP"

STEP="row counts after the dump"
AFTER=$(python3 "$HERE/dbcheck.py" snapshot --psql "$SRC_PSQL")
SIZE=$(wc -c < "$DUMP" | tr -d ' ')
SHA=$(file_sha256 "$DUMP")

STEP="upload of the dump"
T1=$(now)
STORED=$(put_file "$DUMP")
[ "$STORED" = "$SIZE" ] || { STEP="upload check (stored $STORED bytes of $SIZE)"; false; }
UPLOAD_S=$(since "$T1")

STEP="manifest"
BEFORE="$BEFORE" AFTER="$AFTER" python3 - "$MANIFEST" << EOF
import json, os, sys
m = {
    "name": "$NAME", "dump": "$NAME.dump", "size_bytes": $SIZE, "sha256": "$SHA",
    "started_utc": "$STARTED", "dump_ended_utc": "$ENDED", "dump_s": $DUMP_S, "upload_s": $UPLOAD_S,
    "destination": "$BACKUP_DEST", "label": "${BACKUP_LABEL:-}", "pg_mode": "$PG_MODE", "database": "$PG_DB",
    "pg_dump_version": "$PG_DUMP_VERSION", "format": "custom (pg_dump -Fc)",
    "before": json.loads(os.environ["BEFORE"]), "after": json.loads(os.environ["AFTER"]),
}
json.dump(m, open(sys.argv[1], "w"), indent=2)
EOF
STORED=$(put_file "$MANIFEST")
[ "$STORED" = "$(wc -c < "$MANIFEST" | tr -d ' ')" ] || { STEP="manifest upload check"; false; }

STEP="local clean-up"
# keep the newest KEEP_LOCAL dumps (and their manifests) on the node
ls -1t "$LOCAL_DIR"/ski_*.dump 2> /dev/null | tail -n +$((KEEP_LOCAL + 1)) | while read -r old; do
  rm -f "$old" "${old%.dump}.manifest.json"
done

log "backup $NAME done: $SIZE bytes, pg_dump ${DUMP_S}s, upload ${UPLOAD_S}s, sha256 $SHA"
echo "$STAMP OK started=$STARTED dump_ended=$ENDED dump_s=$DUMP_S upload_s=$UPLOAD_S bytes=$SIZE" >> "$LOCAL_DIR/backups.log"
