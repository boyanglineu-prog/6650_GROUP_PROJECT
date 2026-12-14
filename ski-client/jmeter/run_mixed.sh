#!/bin/bash
# Compare A3 and A4 with 70% GET stats and 30% POST swipes. --use-profile-mix runs the original CSV instead.
# Results go to results/<label>_<UTC time>/ (or --out DIR).
#
#   bash run_mixed.sh <label> [--reset] [--out DIR] [-Jname=value ...]
#
#   bash run_mixed.sh first --reset -Jthreads=2 -Jrate=5 -Jduration=20 -Jwarmup=5     # empty the database, load the starting data
#   bash run_mixed.sh mixed_local -Jthreads=10 -Jrate=50 -Jduration=60 -Jwarmup=10   # later runs reuse it
#
# --reset is opt-in. It calls the consumer's POST /reset, which EMPTIES the six swipe tables (TRUNCATE), then sends
#   data/<profile>/preload.csv once and waits until PostgreSQL holds all of it. Without --reset the starting data must
#   already be in the database: the script checks the totals and stops if they are missing or different.
# -J: threads (users), rate (requests/s, all users together), duration (measured seconds), warmup (seconds before
#   that, dropped from the response-time numbers), rampup (seconds to start the users). Defaults come from bench.env.
#
# After JMeter ends, the script waits until the consumer is idle and PostgreSQL holds every swipe that was answered 201,
# warm-up included (at most SETTLE_TIMEOUT seconds), then writes checks.md. Exit status: 0 all checks passed, 1 a check
# failed, 2 the run could not be done, 3 the run is incomplete (JMeter did not finish normally, its samples stop before
# the planned end or are cut off, or this script was interrupted): its numbers must not be used.
# Settings: bench.env next to this script (copy bench.env.example), or BENCH_ENV=/path/to/file.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
die() { echo "ERROR: $*" >&2; exit 2; }
say() { echo "[$(date +%H:%M:%S)] $*"; }

LABEL="${1:-}"
[ -n "$LABEL" ] && [ "${LABEL#-}" = "$LABEL" ] || die "usage: bash run_mixed.sh <label> [--reset] [--use-profile-mix] [--out DIR] [-Jname=value ...]"
shift
ENV_FILE="${BENCH_ENV:-$HERE/bench.env}"
[ -f "$ENV_FILE" ] || die "no settings file $ENV_FILE: copy bench.env.example to bench.env and fill it in"
# shellcheck disable=SC1090
source "$ENV_FILE"

RESET=0; OUT=""; EXTRA=(); USE_PROFILE_MIX=false
while [ $# -gt 0 ]; do
  case "$1" in
    --reset) RESET=1 ;;
    --use-profile-mix) USE_PROFILE_MIX=true ;;
    --out) OUT="${2:?--out needs a folder}"; shift ;;
    -Jthreads=*) THREADS="${1#*=}" ;;
    -Jrate=*) RATE="${1#*=}" ;;
    -Jduration=*) DURATION="${1#*=}" ;;
    -Jwarmup=*) WARMUP="${1#*=}" ;;
    -Jrampup=*) RAMPUP="${1#*=}" ;;
    -Jhost=*|-Jport=*|-Jcontext=*|-Jrequests=*|-Jrecycle=*|-Jstoponeof=*|-Jscriptdir=*)
      die "$1: set the target and data in bench.env (TARGET_HOST, TARGET_PORT, TARGET_CONTEXT, PROFILE)" ;;
    -J*) EXTRA+=("$1") ;;
    *) die "unknown argument: $1" ;;
  esac
  shift
done
: "${TARGET_HOST:?set TARGET_HOST in bench.env}" "${TARGET_PORT:?set TARGET_PORT}" "${TARGET_CONTEXT:?set TARGET_CONTEXT}"
: "${PROFILE:?set PROFILE}" "${CHECK_VIA:?set CHECK_VIA (local or ssh)}"
THREADS="${THREADS:-10}"; RATE="${RATE:-50}"; DURATION="${DURATION:-60}"; WARMUP="${WARMUP:-10}"; RAMPUP="${RAMPUP:-5}"
PRELOAD_THREADS="${PRELOAD_THREADS:-20}"; PRELOAD_RATE="${PRELOAD_RATE:-500}"; SETTLE_TIMEOUT="${SETTLE_TIMEOUT:-300}"
# every JMeter user holds a connection: raise a low open-file limit (macOS Terminal often starts at 256)
if [ "$(ulimit -n)" != unlimited ] && [ "$(ulimit -n)" -lt 10240 ]; then ulimit -n 10240 2> /dev/null; fi
NOFILE=$(ulimit -n)
USERS_MAX=$(( THREADS > PRELOAD_THREADS ? THREADS : PRELOAD_THREADS ))
[ "$NOFILE" = unlimited ] || [ "$NOFILE" -ge $((USERS_MAX + 200)) ] ||
  die "the open-file limit ($NOFILE) is too low for $USERS_MAX users: run  ulimit -n 10240  in this terminal first"
# users still starting cannot hold the rate yet: keep the ramp-up inside the warm-up, which is not measured
[ "$WARMUP" -ge "$RAMPUP" ] || die "warm-up (${WARMUP}s) must be at least the ramp-up (${RAMPUP}s), so the start-up burst is not measured"
BASE_URL="http://$TARGET_HOST:$TARGET_PORT$TARGET_CONTEXT"
DATA="$HERE/data/$PROFILE"
if [ "$USE_PROFILE_MIX" = false ]; then
  # A private folder keeps earlier datasets and concurrent runs independent.
  COMMON_TMP=$(mktemp -d) || die "cannot prepare the comparison data"
  trap 'rm -rf -- "$COMMON_TMP"' EXIT
  DATA=$(python3 "$HERE/prepare_common_data.py" "$DATA" "$COMMON_TMP") || die "could not prepare the comparison data"
  say "comparison workload: 70% GET skier stats, 30% POST swipe"
fi
for f in manifest.json preload.csv requests.csv; do
  [ -f "$DATA/$f" ] || die "missing $DATA/$f: run  python3 make_test_data.py --profile $PROFILE"
done
case "$TARGET_HOST" in
  localhost|127.0.0.1) ;;
  *) [ -n "${APP_COMMIT:-}" ] || die "set APP_COMMIT in bench.env to the git commit deployed on the target (it goes into run.json)" ;;
esac
JM="${JMETER:-jmeter}"
command -v "$JM" > /dev/null || die "JMeter not found ('$JM'): install it and set JMETER in bench.env (see README.md)"

# ---- how the checks reach the consumer and PostgreSQL: directly (local stack) or over SSH (EC2)
if [ "$CHECK_VIA" = ssh ]; then
  : "${SSH_KEY:?set SSH_KEY}" "${DB_NODE:?set DB_NODE}" "${CONSUMER_NODE:?set CONSUMER_NODE}"
  SSH_OPTS="-o BatchMode=yes -o StrictHostKeyChecking=accept-new -o LogLevel=ERROR -o ConnectTimeout=10 -i $SSH_KEY"
elif [ "$CHECK_VIA" != local ]; then
  die "CHECK_VIA must be local or ssh"
fi
sql() {   # sql "<query>" -> the single value it returns
  if [ "$CHECK_VIA" = ssh ]; then
    # shellcheck disable=SC2086
    ssh -n $SSH_OPTS "${SSH_USER:-ec2-user}@$DB_NODE" "docker exec ${PG_CONTAINER:-pg} psql -U ski -d ski -At -c \"$1\""
  else
    # shellcheck disable=SC2086
    $LOCAL_PSQL -At -c "$1"
  fi
}
consumer() {   # consumer GET|POST /path -> the consumer's JSON answer (its health port is not public)
  if [ "$CHECK_VIA" = ssh ]; then
    # shellcheck disable=SC2086
    ssh -n $SSH_OPTS "${SSH_USER:-ec2-user}@$CONSUMER_NODE" "curl -s -m 60 -X $1 localhost:${CONSUMER_PORT:-8081}$2"
  else
    curl -s -m 60 -X "$1" "${LOCAL_CONSUMER:-http://localhost:8081}$2"
  fi
}
consumer_state() {   # prints "<idle 1|0|?> <dlqEvents|?>"; idle = queue, aggregators and write buffer all empty
  consumer GET /health 2> /dev/null | python3 -c '
import json, sys
try:
    h = json.load(sys.stdin)
except Exception:
    print("? ?"); sys.exit(0)
busy = sum(int(h.get(k) or 0) for k in ("queuedMessages", "dbBufferedEvents", "aggregatorQueued"))
print("1" if busy == 0 else "0", h.get("dlqEvents", "?"))'
}
totals() {   # totals <day> -> "<runs> <vertical>" stored for that day
  sql "SELECT COALESCE(SUM(runs),0)||' '||COALESCE(SUM(vertical),0) FROM skier_day WHERE day_id=$1"
}
stored() { sql "SELECT COALESCE(SUM(runs),0) FROM skier_day WHERE day_id=$1"; }

# wait_stored <day> <expected runs>: wait until PostgreSQL holds the expected runs for the day. Gives up early only when
# the consumer has been idle with an unchanged count for 3 checks in a row (nothing more is coming), or after
# SETTLE_TIMEOUT seconds. Sets STORED, WAITED and SETTLED.
wait_stored() {
  local day=$1 want=$2 t0 last="" quiet=0 idle
  t0=$(date +%s)
  while :; do
    STORED=$(stored "$day") || STORED=""
    WAITED=$(( $(date +%s) - t0 ))
    if [ "$STORED" = "$want" ]; then SETTLED=true; return 0; fi
    idle=$(consumer_state); idle=${idle%% *}
    if [ "$idle" = 1 ] && [ "$STORED" = "$last" ]; then quiet=$((quiet + 1)); else quiet=0; fi
    last=$STORED
    if [ $quiet -ge 3 ] || [ "$WAITED" -ge "$SETTLE_TIMEOUT" ]; then SETTLED=false; return 1; fi
    sleep 2
  done
}

# wait_idle <day>: before a run, wait (up to 2 minutes) until nothing is being processed, so the "before" count is final
wait_idle() {
  local day=$1 t0 last="" quiet=0 idle now
  t0=$(date +%s)
  while :; do
    now=$(stored "$day") || now=""
    idle=$(consumer_state); idle=${idle%% *}
    if [ "$now" = "$last" ] && [ "$idle" != 0 ]; then quiet=$((quiet + 1)); else quiet=0; fi
    last=$now
    [ $quiet -ge 2 ] && return 0
    [ $(( $(date +%s) - t0 )) -ge 120 ] && return 1
    sleep 2
  done
}

# jmeter_run <folder> <request file> <recycle> <stop at end of file> <threads> <rate> <seconds> <rampup> <html report yes|no> <pacing seconds>
# JMeter runs in the background (so an interrupt can stop it, see interrupted()); its 10-second progress lines are shown.
# Writes jmeter_status.json: JMeter's exit status, whether it printed "... end of run" (it does only when it finished
# normally), and the planned seconds. check_run.py uses it to flag an incomplete run.
JM_PID=""
jmeter_run() {
  local dir=$1 report=() rc shown=0
  mkdir -p "$dir"
  [ "$9" = yes ] && report=(-e -o "$dir/report")
  (
    [ -n "${JMETER_JAVA_HOME:-}" ] && export JAVA_HOME="$JMETER_JAVA_HOME"
    export HEAP="${JMETER_HEAP:--Xms1g -Xmx1g}"
    exec "$JM" -n -t "$HERE/mixed.jmx" \
      -Jhost="$TARGET_HOST" -Jport="$TARGET_PORT" -Jcontext="$TARGET_CONTEXT" -Jscriptdir="$HERE" \
      -Jrequests="$2" -Jrecycle="$3" -Jstoponeof="$4" -Jthreads="$5" -Jrate="$6" -Jduration="$7" -Jrampup="$8" -Jpacing="${10}" \
      -Jsummariser.interval=10 ${EXTRA[@]+"${EXTRA[@]}"} \
      -l "$dir/results.jtl" -j "$dir/jmeter.log" ${report[@]+"${report[@]}"}
  ) > "$dir/jmeter.out" 2>&1 &
  JM_PID=$!
  show_progress() {   # print the progress lines not shown yet
    local n
    n=$(grep -c -E "summary =|ERROR|Exception" "$dir/jmeter.out" 2> /dev/null)
    if [ "${n:-0}" -gt "$shown" ]; then
      grep -E "summary =|ERROR|Exception" "$dir/jmeter.out" | sed -n "$((shown + 1)),${n}p"
      shown=$n
    fi
  }
  while kill -0 "$JM_PID" 2> /dev/null; do sleep 2; show_progress; done
  wait "$JM_PID"; rc=$?
  JM_PID=""
  show_progress
  local end=false
  grep -q '^\.\.\. end of run' "$dir/jmeter.out" && end=true
  echo "{\"exit\": $rc, \"end_of_run\": $end, \"planned_s\": $7}" > "$dir/jmeter_status.json"
  [ "$rc" = 0 ] && [ "$end" = true ] || say "WARNING: JMeter did not finish normally (exit $rc, end of run: $end): the run is incomplete"
  [ -s "$dir/results.jtl" ] || die "JMeter wrote no results (exit $rc): see $dir/jmeter.out and $dir/jmeter.log"
  return 0
}

# Ctrl-C or kill of this script: stop JMeter (the jmeter launcher runs java as its child) and mark the folder as an
# incomplete run, so it cannot be mistaken for a finished one. Exit status 3.
STAGE="starting"
interrupted() {
  trap - INT TERM
  if [ -n "$JM_PID" ]; then
    pkill -TERM -P "$JM_PID" 2> /dev/null
    kill -TERM "$JM_PID" 2> /dev/null
  fi
  if [ -n "${OUT:-}" ] && [ -d "$OUT" ]; then
    printf '# Checks: FAIL (INCOMPLETE)\n\nThe run was interrupted during: %s. Its numbers are not valid.\n' "$STAGE" > "$OUT/checks.md"
    printf '{"verdict": "FAIL", "incomplete": true, "checks": [{"name": "JMeter run complete", "result": "FAIL", "detail": "run interrupted during %s"}]}\n' \
      "$STAGE" > "$OUT/checks.json"
  fi
  echo "INTERRUPTED during $STAGE: ${OUT:-the run} is marked incomplete" >&2
  exit 3
}
trap interrupted INT TERM

# ---------------------------------------------------------------------------------------------------------------------
[ -n "$OUT" ] || OUT="$HERE/results/${LABEL}_$(date -u +%Y%m%dT%H%M%SZ)"
[ -e "$OUT" ] && die "$OUT already exists"
mkdir -p "$OUT" || die "cannot create $OUT"
STARTED=$(date -u +%Y-%m-%dT%H:%M:%SZ)
say "run $LABEL -> $OUT"
cp "$HERE/mixed.jmx" "$HERE/assert_stats.groovy" "$HERE/assert_leaderboard.groovy" "$DATA/manifest.json" "$OUT/"

read -r EXP_RUNS EXP_VERT PRELOAD_ROWS READ_DAY WRITE_DAY <<< "$(python3 -c '
import json, sys
m = json.load(open(sys.argv[1])); p = m["preload"]; d = m["read_day"]
print(p["runs_day_%d" % d], p["vertical_day_%d" % d], m["files"]["preload.csv"]["rows"], d, m["write_day"])' "$DATA/manifest.json")"

# ---- preflight: the servers answer, and the checks can read the database and the consumer
code=$(curl -s -o /dev/null -m 10 -w '%{http_code}' "$BASE_URL/health") || code=000
[ "$code" = 200 ] || die "$BASE_URL/health answered $code: is the target up and TARGET_* in bench.env right?"
stored "$READ_DAY" > /dev/null || die "cannot query PostgreSQL (CHECK_VIA=$CHECK_VIA): check LOCAL_PSQL or SSH_KEY/DB_NODE"
[ "$(consumer_state)" = "? ?" ] && say "WARNING: consumer /health not readable; the idle and dead-letter checks are skipped"

# ---- starting data: reset and load it (opt-in), or check it is already there
if [ "$RESET" = 1 ]; then
  say "reset: emptying the swipe tables (consumer POST /reset)"
  r=$(consumer POST /reset)
  case "$r" in *'"reset":true'*) ;; *) die "consumer reset failed: $r" ;; esac
  read -r runs vert <<< "$(totals "$READ_DAY")"
  [ "$runs" = 0 ] || die "day $READ_DAY still holds $runs runs after the reset"
  say "preload: sending $PRELOAD_ROWS swipes at $PRELOAD_RATE/s with $PRELOAD_THREADS users"
  STAGE="preload (JMeter)"
  jmeter_run "$OUT/preload" "$DATA/preload.csv" false true "$PRELOAD_THREADS" "$PRELOAD_RATE" 86400 1 no $((PRELOAD_ROWS / PRELOAD_RATE + 1))
  grep -q '"exit": 0, "end_of_run": true' "$OUT/preload/jmeter_status.json" ||
    die "preload: JMeter did not finish normally ($(cat "$OUT/preload/jmeter_status.json")); see $OUT/preload/jmeter.out"
  python3 "$HERE/summarize_jtl.py" "$OUT/preload/results.jtl" --out-md "$OUT/preload/summary.md" --out-json "$OUT/preload/summary.json" > /dev/null
  accepted=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["accepted_swipes"])' "$OUT/preload/summary.json")
  [ "$accepted" = "$PRELOAD_ROWS" ] || die "preload: $accepted of $PRELOAD_ROWS swipes were accepted (see $OUT/preload/summary.md)"
  STAGE="preload (waiting for PostgreSQL)"
  say "preload accepted; waiting for PostgreSQL to hold all $EXP_RUNS"
  wait_stored "$READ_DAY" "$EXP_RUNS" || die "preload: PostgreSQL holds $STORED of $EXP_RUNS runs after $WAITED s"
  say "preload stored after $WAITED s"
  sleep "${CACHE_WAIT:-6}"   # let any result cache (stats, leaderboard) expire before the reads start
  HOW="reset, then loaded $PRELOAD_ROWS swipes"
else
  HOW="already in the database (no reset)"
fi
read -r runs vert <<< "$(totals "$READ_DAY")"
OK=false; [ "$runs" = "$EXP_RUNS" ] && [ "$vert" = "$EXP_VERT" ] && OK=true
cat > "$OUT/preload.json" << EOF
{"how": "$HOW", "day": $READ_DAY, "runs": ${runs:-0}, "vertical": ${vert:-0}, "expected_runs": $EXP_RUNS, "expected_vertical": $EXP_VERT, "ok": $OK}
EOF
[ "$OK" = true ] || die "starting data missing or different: day $READ_DAY holds $runs runs / $vert vertical, expected $EXP_RUNS / $EXP_VERT. Run once with --reset (it empties the database)."

# ---- the measured run
STAGE="waiting for the system to be idle"
wait_idle "$WRITE_DAY" || die "the system is still processing writes after 2 minutes (is another test running?)"
BEFORE=$(stored "$WRITE_DAY"); DLQ_BEFORE=$(consumer_state); DLQ_BEFORE=${DLQ_BEFORE##* }
NET_MS=$(for i in 1 2 3 4 5 6 7 8 9 10 11; do curl -s -o /dev/null -m 10 -w '%{time_total}\n' "$BASE_URL/health"; done |
  sort -n | sed -n 6p | awk '{printf "%.1f", $1 * 1000}')
say "mixed: $THREADS users, $RATE requests/s, ${WARMUP}s warm-up + ${DURATION}s (network: GET /health median $NET_MS ms)"
STAGE="mixed run (JMeter)"
jmeter_run "$OUT" "$DATA/requests.csv" true false "$THREADS" "$RATE" $((WARMUP + DURATION)) "$RAMPUP" yes $((WARMUP + DURATION))
STAGE="summary and swipe check"
python3 "$HERE/summarize_jtl.py" "$OUT/results.jtl" --warmup "$WARMUP" --target-rate "$RATE" \
  --out-md "$OUT/summary.md" --out-json "$OUT/summary.json" > /dev/null || die "could not summarize $OUT/results.jtl"
ACCEPTED=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["accepted_swipes"])' "$OUT/summary.json")
say "JMeter done: $ACCEPTED swipes accepted; waiting for PostgreSQL to store them (up to ${SETTLE_TIMEOUT}s)"
wait_stored "$WRITE_DAY" $((BEFORE + ACCEPTED))
DLQ_AFTER=$(consumer_state); DLQ_AFTER=${DLQ_AFTER##* }
num_or_null() { case "$1" in ''|*[!0-9]*) echo null ;; *) echo "$1" ;; esac; }
cat > "$OUT/writes.json" << EOF
{"day": $WRITE_DAY, "stored_before": $BEFORE, "stored_after": ${STORED:-0}, "stored_delta": $(( ${STORED:-0} - BEFORE )), "waited_s": $WAITED, "settled": $SETTLED, "dlq_before": $(num_or_null "$DLQ_BEFORE"), "dlq_after": $(num_or_null "$DLQ_AFTER")}
EOF

# ---- what was run, on what version
TOOLS_COMMIT=$(git -C "$HERE" rev-parse HEAD 2> /dev/null || echo unknown)
TOOLS_DIRTY=$([ -n "$(git -C "$HERE" status --porcelain -- . 2> /dev/null)" ] && echo True || echo False)   # Python literals
# the local app version: the commit, plus "with uncommitted changes" only if ski-server or ski-consumer changed
LOCAL_APP=$(git -C "$HERE" rev-parse --short=12 HEAD 2> /dev/null || echo unknown)
[ -n "$(git -C "$HERE/../.." status --porcelain -- ski-server ski-consumer 2> /dev/null)" ] && LOCAL_APP="$LOCAL_APP with uncommitted changes in ski-server/ski-consumer"
python3 - "$OUT" << EOF
import hashlib, json, os, platform, re, sys
out = sys.argv[1]
def sha(p):
    if not os.path.exists(p): return None
    h = hashlib.sha256(); f = open(p, "rb")
    for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()
log = open(os.path.join(out, "jmeter.log"), errors="replace").read()
jm = re.search(r"Version (\d[\w.\-]*)", log); jv = re.search(r"java\.version=(\S+)", log)
target_local = "$TARGET_HOST" in ("localhost", "127.0.0.1")
run = {
    "label": "$LABEL", "started_utc": "$STARTED", "ended_utc": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
    "target": {"label": "${TARGET_LABEL:-unnamed}", "host": "$TARGET_HOST" if target_local else "(not recorded)",
               "port": $TARGET_PORT, "context": "$TARGET_CONTEXT"},
    "app_commit": "${APP_COMMIT:-}" or ("local checkout " + "$LOCAL_APP" if target_local else "NOT RECORDED: set APP_COMMIT in bench.env"),
    "tools_commit": "$TOOLS_COMMIT", "tools_uncommitted_changes": $TOOLS_DIRTY,
    "local_builds_sha256": {"ski-servlet war": sha(os.path.join("$HERE", "..", "..", "ski-server", "target", "ski-servlet-1.0-SNAPSHOT.war")),
                            "ski-consumer jar": sha(os.path.join("$HERE", "..", "..", "ski-consumer", "target", "ski-consumer.jar"))} if target_local else None,
    "workload": {"threads": $THREADS, "rate_rps": $RATE, "warmup_s": $WARMUP, "duration_s": $DURATION, "rampup_s": $RAMPUP,
                 "reset": $([ "$RESET" = 1 ] && echo True || echo False), "extra_jmeter_properties": "${EXTRA[*]:-}"},
    "data": {"profile": "$PROFILE", "mix_percent": json.load(open(os.path.join(out, "manifest.json")))["mix_percent"],
             "requests_sha256": sha(os.path.join("$DATA", "requests.csv")),
             "preload_sha256": sha(os.path.join("$DATA", "preload.csv")), "starting_data": "$HOW"},
    "jmeter": {"version": jm.group(1) if jm else None, "java": jv.group(1) if jv else None},
    "load_generator": {"label": "${LAPTOP_LABEL:-unnamed}", "os": platform.system() + " " + platform.release(),
                       "cpus": os.cpu_count(), "network_health_median_ms": float("${NET_MS:-0}" or 0)},
    "checks_via": "$CHECK_VIA",
}
json.dump(run, open(os.path.join(out, "run.json"), "w"), indent=2)
EOF

echo
cat "$OUT/summary.md"
echo
STAGE="checks"
python3 "$HERE/check_run.py" "$OUT"
rc=$?   # 0 passed, 1 a check failed, 3 incomplete run
echo "saved: $OUT  (open report/index.html for JMeter's charts)"
exit $rc
