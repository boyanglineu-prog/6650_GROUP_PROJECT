# Shared by pg_backup.sh and pg_restore_verify.sh (source it; do not run it).
# Settings come from BACKUP_ENV, else backup.env next to the scripts, else /etc/ski-backup.env (see backup.env.example).

die() { echo "ERROR: $*" >&2; exit 1; }
log() { echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] $*"; }
now() { python3 -c 'import time; print("%.3f" % time.time())'; }          # seconds, with milliseconds (macOS date has no %N)
since() { python3 -c 'import sys, time; print("%.1f" % (time.time() - float(sys.argv[1])))' "$1"; }

load_env() {
  local f="${BACKUP_ENV:-}" c
  if [ -z "$f" ]; then
    for c in "$HERE/backup.env" /etc/ski-backup.env; do
      if [ -f "$c" ]; then f=$c; break; fi
    done
  fi
  [ -n "$f" ] && [ -f "$f" ] || die "no settings: copy backup.env.example to backup.env (or /etc/ski-backup.env), or set BACKUP_ENV"
  # shellcheck disable=SC1090
  source "$f"
  if [[ ${BACKUP_DEST:-} == s3://* ]]; then
    local path=${BACKUP_DEST#s3://}
    while [[ $path == */ ]]; do path=${path%/}; done
    [[ -n $path && $path != /* ]] || die "BACKUP_DEST needs an S3 bucket name"
    BACKUP_DEST="s3://$path"
  fi
  PG_MODE="${PG_MODE:-docker}"; PG_CONTAINER="${PG_CONTAINER:-pg}"; PG_DB="${PG_DB:-ski}"; PG_USER="${PG_USER:-ski}"
  PG_HOST="${PG_HOST:-localhost}"; PG_PORT="${PG_PORT:-5432}"
  case "$PG_MODE" in
    docker) ;;
    local) [ -x "${PG_BIN:-}/pg_dump" ] || die "PG_MODE=local needs PG_BIN = the folder with pg_dump and psql of the server's major version" ;;
    *) die "PG_MODE must be docker or local" ;;
  esac
}

# the command (as one string, for dbcheck.py) of a psql connected to the SOURCE database, reading SQL from stdin
source_psql() {
  if [ "$PG_MODE" = docker ]; then
    echo "docker exec -i $PG_CONTAINER psql -U $PG_USER -d $PG_DB"
  else
    echo "$PG_BIN/psql -h $PG_HOST -p $PG_PORT -U $PG_USER -d $PG_DB"
  fi
}

# put_file <local file>: copy it to BACKUP_DEST (s3://bucket/prefix or file:///folder); prints the size stored there
put_file() {
  local f=$1 name
  name=$(basename "$f")
  case "$BACKUP_DEST" in
    s3://*)
      local rest=${BACKUP_DEST#s3://} bucket key
      bucket=${rest%%/*}; key="${rest#"$bucket"}"; key="${key#/}"; key="${key:+$key/}$name"
      aws s3 cp "$f" "s3://$bucket/$key" --only-show-errors --metadata "sha256=$(file_sha256 "$f")" || return 1
      aws s3api head-object --bucket "$bucket" --key "$key" --query ContentLength --output text ;;
    file://*)
      local dir=${BACKUP_DEST#file://}
      mkdir -p "$dir" && cp "$f" "$dir/$name.partial" && mv "$dir/$name.partial" "$dir/$name" || return 1
      wc -c < "$dir/$name" | tr -d ' ' ;;
    *) die "BACKUP_DEST must start with s3:// or file://" ;;
  esac
}

# get_file <name> <local folder>: copy BACKUP_DEST/<name> into the folder
get_file() {
  case "$BACKUP_DEST" in
    s3://*) aws s3 cp "${BACKUP_DEST%/}/$1" "$2/$1" --only-show-errors ;;
    file://*) cp "${BACKUP_DEST#file://}/$1" "$2/$1" ;;
    *) die "BACKUP_DEST must start with s3:// or file://" ;;
  esac
}

# list_manifests: the manifest names in BACKUP_DEST, oldest first (a manifest is written only after its dump was stored).
# An empty store lists nothing and succeeds; exit status 1 if the store could not be listed, so that an error never
# looks like an empty store.
list_manifests() {
  local out
  case "$BACKUP_DEST" in
    s3://*)
      local rest=${BACKUP_DEST#s3://} bucket prefix
      bucket=${rest%%/*}; prefix="${rest#"$bucket"}"; prefix="${prefix#/}"; prefix="${prefix%/}"; prefix="${prefix:+$prefix/}"
      # list-objects-v2, not "aws s3 ls": "s3 ls" also exits 1 when it finds nothing, list-objects-v2 prints "None" and
      # exits 0, so a non-zero status always means the listing failed
      out=$(aws s3api list-objects-v2 --bucket "$bucket" ${prefix:+--prefix "$prefix"} --delimiter / \
              --query 'Contents[].Key' --output text) || return 1 ;;
    file://*)
      local dir=${BACKUP_DEST#file://}
      [ -e "$dir" ] || return 0                     # not created yet (the first backup creates it): empty
      out=$(ls -1 "$dir") || return 1 ;;
    *) return 1 ;;
  esac
  printf '%s\n' "$out" | tr '\t' '\n' | sed 's#.*/##' | grep -E '^ski_[0-9TZ]+\.manifest\.json$' | sort || true
}

file_sha256() {
  if command -v sha256sum > /dev/null; then sha256sum "$1" | cut -d' ' -f1; else shasum -a 256 "$1" | cut -d' ' -f1; fi
}
