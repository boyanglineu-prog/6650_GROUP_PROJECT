#!/bin/bash
# Restore a backup into a FRESH, empty PostgreSQL and check it; records how long recovery takes.
#
#   bash pg_restore_verify.sh                           # the newest complete backup in BACKUP_DEST
#   bash pg_restore_verify.sh ski_20261213T081500Z      # a given one (its name, as in BACKUP_DEST)
#
# Run it on a machine other than the database node (a laptop or another node): it proves the backup in S3 alone is
# enough to recover. Steps, each timed:
#   fetch    copy the dump and its manifest from BACKUP_DEST; check the dump's SHA-256 against the manifest
#   start    a brand-new PostgreSQL: a container from RESTORE_IMAGE (RESTORE_MODE=docker) or a new cluster from
#            RESTORE_PG_BIN (RESTORE_MODE=local); role and database "ski" are created empty
#   restore  pg_restore -j RESTORE_JOBS --exit-on-error
#   verify   dbcheck.py verify: schema, row counts within the backup's window, skier stats and leaderboards
# Recovery time = fetch + start + restore (until a new database holds the data). The fresh database is removed at the
# end unless KEEP_RESTORED=yes. Results: RESULTS_DIR/<backup>_restore_<time>/restore_report.md and .json.
# Exit status 0 if the backup restored and every check passed, 1 otherwise.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck source=backup_lib.sh
source "$HERE/backup_lib.sh"
load_env
: "${BACKUP_DEST:?set BACKUP_DEST}"
RESTORE_MODE="${RESTORE_MODE:-docker}"; RESTORE_IMAGE="${RESTORE_IMAGE:-auto}"; RESTORE_JOBS="${RESTORE_JOBS:-2}"
RESTORE_PORT="${RESTORE_PORT:-55433}"; COMPARE_SOURCE="${COMPARE_SOURCE:-no}"

# ---- which backup
WANT="${1:-latest}"
if [ "$WANT" = latest ]; then
  M=$(list_manifests) || die "cannot list the backups in $BACKUP_DEST"
  M=$(echo "$M" | tail -1)
  [ -n "$M" ] || die "no complete backup (no *.manifest.json) in $BACKUP_DEST"
  NAME=${M%.manifest.json}
else
  NAME=$(basename "${WANT%.dump}")
fi
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p "${RESULTS_DIR:-./restore-results}"
OUT=$(mktemp -d "${RESULTS_DIR:-./restore-results}/${NAME}_restore_${STAMP}_XXXXXX")
WORK="$OUT/work"
mkdir -p "$WORK"
OUT="$(cd "$OUT" && pwd)"; WORK="$OUT/work"
log "restore check of $NAME ($RESTORE_MODE) -> $OUT"

CONTAINER=""; PGDATA_NEW=""; SOCKDIR=""
cleanup() {
  if [ "${KEEP_RESTORED:-no}" = yes ]; then
    log "keeping the restored database (KEEP_RESTORED=yes): ${CONTAINER:-cluster in $PGDATA_NEW on port $RESTORE_PORT}"
  else
    # -v: the image keeps its data in an unnamed volume, which would otherwise stay behind with the restored copy
    [ -n "$CONTAINER" ] && docker rm -f -v "$CONTAINER" > /dev/null 2>&1
    if [ -n "$PGDATA_NEW" ]; then
      if [ -f "$PGDATA_NEW/postmaster.pid" ]; then
        LC_ALL=C "$RESTORE_PG_BIN/pg_ctl" -D "$PGDATA_NEW" stop -m fast > /dev/null 2>&1
      fi
      rm -rf "$PGDATA_NEW"
    fi
    [ -n "$SOCKDIR" ] && rm -rf "$SOCKDIR"
  fi
  rm -f "$WORK/$NAME.dump"
  return 0
}
trap cleanup EXIT

# ---- fetch
T=$(now)
get_file "$NAME.manifest.json" "$WORK" || die "cannot fetch $NAME.manifest.json from $BACKUP_DEST"
get_file "$NAME.dump" "$WORK" || die "cannot fetch $NAME.dump from $BACKUP_DEST"
FETCH_S=$(since "$T")
WANT_SHA=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha256"])' "$WORK/$NAME.manifest.json")
GOT_SHA=$(file_sha256 "$WORK/$NAME.dump")
SIZE=$(wc -c < "$WORK/$NAME.dump" | tr -d ' ')
cp "$WORK/$NAME.manifest.json" "$OUT/manifest.json"
if [ "$GOT_SHA" != "$WANT_SHA" ]; then
  log "CHECKSUM MISMATCH: the fetched dump does not match its manifest"
  printf '# Restore check of %s: FAIL\n\nThe dump'"'"'s SHA-256 (%s) does not match the manifest (%s): the copy is damaged or incomplete.\n' \
    "$NAME" "$GOT_SHA" "$WANT_SHA" > "$OUT/restore_report.md"
  exit 1
fi
log "fetched $SIZE bytes in ${FETCH_S}s; SHA-256 matches the manifest"

# ---- start a fresh, empty PostgreSQL
T=$(now)
if [ "$RESTORE_MODE" = docker ]; then
  if [ "$RESTORE_IMAGE" = auto ]; then
    RESTORE_IMAGE=$(python3 "$HERE/dbcheck.py" restore-image --manifest "$OUT/manifest.json")
  fi
  # a random superuser password that is never shown: the checks use the container's local socket (docker exec)
  cid=$(docker run -d -e POSTGRES_PASSWORD="$(openssl rand -hex 16)" "$RESTORE_IMAGE") || die "could not start the restore container"
  CONTAINER=$cid
  # the image's first start runs a temporary server on the socket only; TCP answers once the real server is up
  for _ in $(seq 1 120); do docker exec "$CONTAINER" pg_isready -q -h 127.0.0.1 -U postgres && break; sleep 0.5; done
  docker exec "$CONTAINER" pg_isready -q -h 127.0.0.1 -U postgres || die "the fresh PostgreSQL container did not start"
  ADMIN="docker exec -i $CONTAINER psql -U postgres -d postgres"
  RESTORED="docker exec -i $CONTAINER psql -U postgres -d ski"
  SERVER_INFO="container $RESTORE_IMAGE"
else
  [ -x "${RESTORE_PG_BIN:-}/pg_restore" ] || die "RESTORE_MODE=local needs RESTORE_PG_BIN (pg_ctl, pg_restore of the same or a newer major version)"
  PGDATA_NEW="$WORK/pgdata"
  SOCKDIR=$(mktemp -d /tmp/skr.XXXXXX)   # the socket path must stay under 104 bytes, so not inside $WORK
  LC_ALL=C "$RESTORE_PG_BIN/initdb" -D "$PGDATA_NEW" -U postgres --auth=trust --locale=C --encoding=UTF8 > "$WORK/initdb.log"
  LC_ALL=C "$RESTORE_PG_BIN/pg_ctl" -D "$PGDATA_NEW" -l "$WORK/postgres.log" -w \
    -o "-p $RESTORE_PORT -k $SOCKDIR -c listen_addresses=localhost" start > /dev/null || die "the fresh cluster did not start (port $RESTORE_PORT in use?)"
  ADMIN="$RESTORE_PG_BIN/psql -h localhost -p $RESTORE_PORT -U postgres -d postgres"
  RESTORED="$RESTORE_PG_BIN/psql -h localhost -p $RESTORE_PORT -U postgres -d ski"
  SERVER_INFO="new cluster from $RESTORE_PG_BIN on port $RESTORE_PORT"
fi
# the owner role of the objects, then an empty database owned by it
echo "CREATE ROLE ski LOGIN; CREATE DATABASE ski OWNER ski;" | $ADMIN -X -q -v ON_ERROR_STOP=1 -f - > /dev/null
SERVER_VERSION=$(echo "SHOW server_version;" | $ADMIN -X -At -f -)
START_S=$(since "$T")
log "fresh PostgreSQL $SERVER_VERSION ($SERVER_INFO) ready in ${START_S}s"

# ---- restore (pg_restore -j needs a regular file, so the dump is copied into the container first)
T=$(now)
if [ "$RESTORE_MODE" = docker ]; then
  docker cp "$WORK/$NAME.dump" "$CONTAINER:/tmp/restore.dump" > /dev/null
  docker exec "$CONTAINER" pg_restore -U postgres -d ski -j "$RESTORE_JOBS" --exit-on-error /tmp/restore.dump 2> "$WORK/pg_restore.log" ||
    { RC=$?; RESTORE_S=$(since "$T"); log "pg_restore FAILED (exit $RC): $(head -3 "$WORK/pg_restore.log")"; exit 1; }
  docker exec "$CONTAINER" rm -f /tmp/restore.dump
else
  "$RESTORE_PG_BIN/pg_restore" -h localhost -p "$RESTORE_PORT" -U postgres -d ski -j "$RESTORE_JOBS" --exit-on-error \
    "$WORK/$NAME.dump" 2> "$WORK/pg_restore.log" ||
    { RC=$?; log "pg_restore FAILED (exit $RC): $(head -3 "$WORK/pg_restore.log")"; exit 1; }
fi
RESTORE_S=$(since "$T")
RECOVERY_S=$(python3 -c 'import sys; print("%.1f" % sum(map(float, sys.argv[1:])))' "$FETCH_S" "$START_S" "$RESTORE_S")
log "restored in ${RESTORE_S}s; recovery time (fetch + start + restore) ${RECOVERY_S}s"

# ---- verify
T=$(now)
VERIFY_ARGS=(verify --manifest "$OUT/manifest.json" --restored-psql "$RESTORED" --out-json "$OUT/checks.json" --out-md "$OUT/checks.md")
[ -n "${EXPECTED_REQUESTS:-}" ] && VERIFY_ARGS+=(--expected "$EXPECTED_REQUESTS")
[ "$COMPARE_SOURCE" = yes ] && VERIFY_ARGS+=(--source-psql "$(source_psql)")
set +e
python3 "$HERE/dbcheck.py" "${VERIFY_ARGS[@]}" > /dev/null
VERIFY_RC=$?
set -e
VERIFY_S=$(since "$T")
VERDICT=$([ $VERIFY_RC = 0 ] && echo PASS || echo FAIL)

python3 - "$OUT" << EOF
import json, os, sys
out = sys.argv[1]
m = json.load(open(os.path.join(out, "manifest.json")))
checks = json.load(open(os.path.join(out, "checks.json"))) if os.path.exists(os.path.join(out, "checks.json")) else {}
r = {"backup": "$NAME", "verdict": "$VERDICT", "backup_taken_utc": m["started_utc"], "backup_label": m.get("label"),
     "dump_bytes": $SIZE, "sha256_ok": True, "restore_mode": "$RESTORE_MODE", "restored_on": "$SERVER_INFO",
     "restored_server_version": "$SERVER_VERSION", "source_server_version": m["after"]["server_version"], "jobs": $RESTORE_JOBS,
     "times_s": {"fetch": $FETCH_S, "start_fresh_db": $START_S, "restore": $RESTORE_S, "recovery_total": $RECOVERY_S, "verify": $VERIFY_S},
     "backup_times_s": {"dump": m["dump_s"], "upload": m["upload_s"]},
     "expected_answers": "${EXPECTED_REQUESTS:-}" or None, "compared_with_source": "$COMPARE_SOURCE" == "yes",
     "checks": checks.get("checks", [])}
json.dump(r, open(os.path.join(out, "restore_report.json"), "w"), indent=2)
t = r["times_s"]
lines = ["# Restore check of %s: %s" % (r["backup"], r["verdict"]), "",
         "Backup taken %s (%s), %d bytes, SHA-256 matches its manifest. Restored into a %s (PostgreSQL %s; the source was %s)." % (
             r["backup_taken_utc"], r["backup_label"] or "no label", r["dump_bytes"], r["restored_on"], r["restored_server_version"],
             r["source_server_version"]),
         "", "| step | seconds |", "|---|---|",
         "| fetch from the backup store | %s |" % t["fetch"], "| start a fresh, empty PostgreSQL | %s |" % t["start_fresh_db"],
         "| pg_restore -j %d | %s |" % (r["jobs"], t["restore"]), "| **recovery time** (the three above) | **%s** |" % t["recovery_total"],
         "| verification | %s |" % t["verify"], "",
         "The backup itself took %s s (pg_dump) + %s s (upload)." % (r["backup_times_s"]["dump"], r["backup_times_s"]["upload"]), ""]
if os.path.exists(os.path.join(out, "checks.md")):
    lines.append(open(os.path.join(out, "checks.md")).read())
open(os.path.join(out, "restore_report.md"), "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
EOF
rmdir "$WORK" 2> /dev/null || true
[ "$VERDICT" = PASS ]
