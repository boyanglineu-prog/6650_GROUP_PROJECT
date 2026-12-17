#!/bin/bash
# The concierge test: how long from sending a question (WebSocket /concierge-ws) to its final reply, under one model
# condition. One run = one condition; compare runs with the same settings.
#
#   bash run_concierge.sh healthy_1 --condition healthy
#   bash run_concierge.sh slow_1 --condition slow --model "MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000"
#   bash run_concierge.sh limited_1 --condition rate-limited --model "MOCK_LLM_RATE_LIMIT_RATE=0.3"
#   bash run_concierge.sh check --condition no-agent --no-post -Jrate=1 -Jsend_s=40 -Jwarmup=10
#
# The load is ask questions only, the same ones in the same order in every run (make_questions.py is called before each
# run, so an older questions file is replaced). When the load is over and the queue is empty, one user asks a question and
# a follow-up in the same conversation, then for one recap (post_checks.jmx, check_post_run.py): not part of the load's
# numbers. --check-skier N says who asks (a skier with known rides; default 7); --no-post leaves this part out.
#
# --condition names how the model behaves (healthy, slow, rate-limited, no-agent, ...); --model says how the mock model
# was started (its knobs). The test does not start or configure the model or the agent: start them for the condition,
# then run this. Both go into run.json and the summary.
# Settings: the same file as run_mixed.sh (../bench.env, or BENCH_ENV=/path): TARGET_*, PROFILE, CHECK_VIA, LOCAL_PSQL or
# SSH_KEY/DB_NODE, JMETER, JMETER_JAVA_HOME, APP_COMMIT (for a remote target); and for this test (defaults in brackets):
#   CONCIERGE_RATE [2]                  questions per second, all users together
#   CONCIERGE_SEND_S [150]              seconds of sending, warm-up included
#   CONCIERGE_WARMUP [30]               first seconds of sending not measured (their replies still come)
#   CONCIERGE_RAMPUP [10]               seconds to open the connections, inside the warm-up
#   CONCIERGE_READ_TIMEOUT_MS [20000]   how long a question waits for its final reply (the server replies by 15 s)
#   CONCIERGE_CONNECTIONS [rate x read timeout + 10]   users = WebSocket connections, one open question each: enough to
#                                       hold the rate even if every reply takes the whole wait
#   AGENT_COMMIT                        the agent's git commit (into run.json)
# -Jrate=, -Jsend_s=, -Jwarmup=, -Jrampup=, -Jconnections=, -Jreadtimeout= change them for one run.
# Needs the JMeter plugin "WebSocket Samplers by Peter Doornbosch" (README.md).
# Results: ../results/concierge_<label>_<UTC time>/ (or --out DIR): results.jtl, status.csv (queue depth), jobs.csv (the
# job rows), summary.md, checks.md, run.json; and from the part after the load post/, post_checks.md, sample_recap.txt.
# Exit: 0 all checks passed, 1 a check of the load failed, 2 could not run, 3 the load is incomplete, 4 only the checks
# after the load failed (the load's numbers are valid).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
JDIR="$(cd "$HERE/.." && pwd)"
die() { echo "ERROR: $*" >&2; exit 2; }
say() { echo "[$(date +%H:%M:%S)] $*"; }

LABEL="${1:-}"; shift || true
[ -n "$LABEL" ] && [ "${LABEL#-}" = "$LABEL" ] || die "usage: bash run_concierge.sh <label> --condition <name> [--model \"knobs\"] [--check-skier N | --no-post] [--out DIR] [-Jname=value ...]"
ENV_FILE="${BENCH_ENV:-$JDIR/bench.env}"
[ -f "$ENV_FILE" ] || die "no settings file $ENV_FILE: copy ../bench.env.example to ../bench.env and fill it in"
# shellcheck disable=SC1090
source "$ENV_FILE"
CONDITION=""; MODEL=""; OUT=""; POST=yes; CHECK_SKIER=7
RATE="${CONCIERGE_RATE:-2}"; SEND_S="${CONCIERGE_SEND_S:-150}"; WARMUP="${CONCIERGE_WARMUP:-30}"; RAMPUP="${CONCIERGE_RAMPUP:-10}"
READ_MS="${CONCIERGE_READ_TIMEOUT_MS:-20000}"; CONNECTIONS="${CONCIERGE_CONNECTIONS:-}"
while [ $# -gt 0 ]; do
  case "$1" in
    --condition) CONDITION="${2:?--condition needs a name}"; shift ;;
    --model) MODEL="${2:?--model needs the knobs}"; shift ;;
    --out) OUT="${2:?--out needs a folder}"; shift ;;
    --check-skier) CHECK_SKIER="${2:?--check-skier needs a skier id}"; shift ;;
    --no-post) POST=no ;;
    -Jrate=*) RATE="${1#*=}" ;;
    -Jsend_s=*) SEND_S="${1#*=}" ;;
    -Jwarmup=*) WARMUP="${1#*=}" ;;
    -Jrampup=*) RAMPUP="${1#*=}" ;;
    -Jconnections=*) CONNECTIONS="${1#*=}" ;;
    -Jreadtimeout=*) READ_MS="${1#*=}" ;;
    *) die "unknown argument: $1" ;;
  esac
  shift
done
[ -n "$CONDITION" ] || die "say which model condition this run is: --condition healthy|slow|rate-limited|no-agent|..."
: "${TARGET_HOST:?set TARGET_HOST in bench.env}" "${TARGET_PORT:?set TARGET_PORT}" "${TARGET_CONTEXT:?set TARGET_CONTEXT}"
: "${PROFILE:?set PROFILE}" "${CHECK_VIA:?set CHECK_VIA (local or ssh)}"
python3 -c 'import sys; r = float(sys.argv[1]); assert r > 0' "$RATE" 2> /dev/null || die "the rate must be a number above 0"
for v in SEND_S WARMUP RAMPUP READ_MS; do
  [ "${!v}" -ge 0 ] 2> /dev/null || die "$v must be a whole number"
done
[ "$CHECK_SKIER" -ge 1 ] 2> /dev/null && [ "$CHECK_SKIER" -le 100000 ] || die "--check-skier must be 1 to 100000"
[ "$WARMUP" -ge "$RAMPUP" ] || die "the warm-up (${WARMUP}s) must be at least the ramp-up (${RAMPUP}s)"
[ "$SEND_S" -gt "$WARMUP" ] || die "the sending time (${SEND_S}s) must be longer than the warm-up (${WARMUP}s)"
[ -n "$CONNECTIONS" ] || CONNECTIONS=$(python3 -c 'import math, sys; print(math.ceil(float(sys.argv[1]) * int(sys.argv[2]) / 1000) + 10)' "$RATE" "$READ_MS")
[ "$CONNECTIONS" -ge 1 ] 2> /dev/null || die "CONCIERGE_CONNECTIONS must be a whole number"
python3 -c 'import sys; sys.exit(0 if float(sys.argv[1]) <= 40 else 1)' "$RATE" ||
  say "WARNING: above 40 questions/s from one machine the server's per-client limit (CONCIERGE_RATE_PER_SEC, default 50) answers 429"
if [ "$(ulimit -n)" != unlimited ] && [ "$(ulimit -n)" -lt 10240 ]; then ulimit -n 10240 2> /dev/null; fi
BASE="http://$TARGET_HOST:$TARGET_PORT$TARGET_CONTEXT"
case "$TARGET_HOST" in
  localhost|127.0.0.1) ;;
  *) [ -n "${APP_COMMIT:-}" ] || die "set APP_COMMIT in bench.env to the git commit deployed on the target (it goes into run.json)" ;;
esac
JM="${JMETER:-jmeter}"
command -v "$JM" > /dev/null || die "JMeter not found ('$JM'): install it and set JMETER in bench.env"
ls "$(dirname "$(command -v "$JM")")/../lib/ext/" 2> /dev/null | grep -q jmeter-websocket-samplers ||
  die "the JMeter plugin 'WebSocket Samplers by Peter Doornbosch' is not in JMeter's lib/ext (see README.md)"

# ---- the questions: made again before every run (a fixed seed: the same file), so a file left by an older version is never used
QUESTIONS="$JDIR/data/$PROFILE/concierge_questions.csv"
QUESTIONS_SAID=$(python3 "$HERE/make_questions.py" --profile "$PROFILE") && [ -s "$QUESTIONS" ] || die "could not write $QUESTIONS"
say "questions: $QUESTIONS_SAID"

# ---- how the job rows are read: directly (local stack) or over SSH (EC2), as in run_mixed.sh
if [ "$CHECK_VIA" = ssh ]; then
  : "${SSH_KEY:?set SSH_KEY}" "${DB_NODE:?set DB_NODE}"
  SSH_OPTS="-o BatchMode=yes -o StrictHostKeyChecking=accept-new -o LogLevel=ERROR -o ConnectTimeout=10 -i $SSH_KEY"
elif [ "$CHECK_VIA" != local ]; then
  die "CHECK_VIA must be local or ssh"
fi
psql_run() {   # psql_run "<sql>" -> psql's output (unaligned)
  if [ "$CHECK_VIA" = ssh ]; then
    # shellcheck disable=SC2086
    ssh -n $SSH_OPTS "${SSH_USER:-ec2-user}@$DB_NODE" "docker exec ${PG_CONTAINER:-pg} psql -U ski -d ski -At -c \"$1\""
  else
    # shellcheck disable=SC2086
    $LOCAL_PSQL -At -c "$1"
  fi
}

# ---- preflight: the server answers and its concierge is ready (database and queue configured)
code=$(curl -s -o /dev/null -m 10 -w '%{http_code}' "$BASE/health") || code=000
[ "$code" = 200 ] || die "$BASE/health answered $code: is the target up and TARGET_* in bench.env right?"
curl -s -m 10 "$BASE/concierge/status" | grep -q '"queueDepth"' ||
  die "$BASE/concierge/status shows no queue: the server's concierge is not configured (DB_URL, RabbitMQ)"
DB_OK=yes
psql_run "SELECT count(*) FROM concierge_job" > /dev/null 2>&1 || { DB_OK=no; say "WARNING: cannot read concierge_job (CHECK_VIA=$CHECK_VIA): no job rows, server-side times or cost in the summary"; }

OUT="${OUT:-$JDIR/results/concierge_${LABEL}_$(date -u +%Y%m%dT%H%M%SZ)}"
mkdir -p "$OUT" && OUT="$(cd "$OUT" && pwd)" || die "cannot create $OUT"
STARTED=$(date -u +%Y-%m-%dT%H:%M:%SZ)
say "run $LABEL -> $OUT"
say "condition: $CONDITION${MODEL:+ ($MODEL)}; $RATE questions/s for ${SEND_S}s (first ${WARMUP}s not measured), $CONNECTIONS connections"

JM_PID=""; SAMPLER_PID=""; STAGE="starting"
stop_sampler() {
  [ -n "$SAMPLER_PID" ] && kill -TERM "$SAMPLER_PID" 2> /dev/null && wait "$SAMPLER_PID" 2> /dev/null
  SAMPLER_PID=""
}
interrupted() {
  trap - INT TERM
  if [ -n "$JM_PID" ]; then
    pkill -TERM -P "$JM_PID" 2> /dev/null
    kill -TERM "$JM_PID" 2> /dev/null
  fi
  stop_sampler
  if [ "$STAGE" = "checks after the load" ]; then      # the load is finished and summarized: its checks stay
    printf '# Checks after the measured run: FAIL (INCOMPLETE)\n\nInterrupted. The load test before them was complete: see summary.md and checks.md.\n' > "$OUT/post_checks.md"
    echo "INTERRUPTED during $STAGE: the load's results in $OUT are complete, post_checks.md is not" >&2
    exit 4
  fi
  printf '# Checks: FAIL (INCOMPLETE)\n\nThe run was interrupted during: %s. Its numbers are not valid.\n' "$STAGE" > "$OUT/checks.md"
  printf '{"verdict": "FAIL", "incomplete": true, "checks": [{"name": "JMeter run complete", "result": "FAIL", "detail": "run interrupted during %s"}]}\n' \
    "$STAGE" > "$OUT/checks.json"
  echo "INTERRUPTED during $STAGE: $OUT is marked incomplete" >&2
  exit 3
}
trap interrupted INT TERM

# ---- queue depth during the run, then JMeter (in the background, so an interrupt can stop it)
STAGE="JMeter run"
python3 "$HERE/sample_status.py" --server "$BASE" --out "$OUT/status.csv" &
SAMPLER_PID=$!
READ_S=$(( (READ_MS + 999) / 1000 ))
SAMPLE_VARS=c_event,c_code,c_degraded,c_jobid,c_convid   # the same for both JMeter runs: they write to one results.jtl
(
  [ -n "${JMETER_JAVA_HOME:-}" ] && export JAVA_HOME="$JMETER_JAVA_HOME"
  export HEAP="${JMETER_HEAP:--Xms1g -Xmx1g}"
  exec "$JM" -n -t "$HERE/concierge.jmx" \
    -Jhost="$TARGET_HOST" -Jport="$TARGET_PORT" -Jcontext="$TARGET_CONTEXT" -Jscriptdir="$HERE" -Jquestions="$QUESTIONS" \
    -Jconnections="$CONNECTIONS" -Jrampup="$RAMPUP" -Jrate="$RATE" -Jsend_s="$SEND_S" -Jreadtimeout="$READ_MS" \
    -Jstop_s=$((SEND_S + READ_S + 15)) -Jsample_variables="$SAMPLE_VARS" \
    -Jjmeter.save.saveservice.subresults=false -Jsummariser.interval=10 -Jwebsocket.thread.stop.policy=wsClose \
    -l "$OUT/results.jtl" -j "$OUT/jmeter.log"
) > "$OUT/jmeter.out" 2>&1 &
JM_PID=$!
shown=0
show_progress() {
  local n
  n=$(grep -c -E "summary =|ERROR|Exception" "$OUT/jmeter.out" 2> /dev/null)
  if [ "${n:-0}" -gt "$shown" ]; then
    grep -E "summary =|ERROR|Exception" "$OUT/jmeter.out" | sed -n "$((shown + 1)),${n}p"
    shown=$n
  fi
}
while kill -0 "$JM_PID" 2> /dev/null; do sleep 2; show_progress; done
wait "$JM_PID"; rc=$?
JM_PID=""
show_progress
END=false; grep -q '^\.\.\. end of run' "$OUT/jmeter.out" && END=true
echo "{\"exit\": $rc, \"end_of_run\": $END, \"planned_s\": $((SEND_S + READ_S))}" > "$OUT/jmeter_status.json"
[ "$rc" = 0 ] && [ "$END" = true ] || say "WARNING: JMeter did not finish normally (exit $rc, end of run: $END): the run is incomplete"
[ -s "$OUT/results.jtl" ] || die "JMeter wrote no results (exit $rc): see $OUT/jmeter.out and $OUT/jmeter.log"
sleep 2
stop_sampler

# ---- the job rows of this run (created between JMeter's start and now)
STAGE="job rows"
JM_START=$(grep -o 'Running test ([0-9]*' "$OUT/jmeter.log" | grep -o '[0-9]*$' | head -1)
NOW_MS=$(python3 -c 'import time; print(int(time.time() * 1000))')
if [ "$DB_OK" = yes ] && [ -n "$JM_START" ]; then
  psql_run "COPY (SELECT job_id, kind, status, degraded, fallback_reason, error, llm_calls, retries, tokens_in, tokens_out, cost_usd, created_ms, started_ms, finished_ms FROM concierge_job WHERE created_ms BETWEEN $((JM_START - 5000)) AND $((NOW_MS + 5000))) TO STDOUT WITH CSV HEADER" \
    > "$OUT/jobs.csv" 2> "$OUT/jobs.err" || { say "WARNING: could not read the job rows (jobs.err)"; rm -f "$OUT/jobs.csv"; }
  JOBS_READ_MS=$NOW_MS   # jobs still queued or running at this moment make the cost provisional
  [ -s "$OUT/jobs.err" ] || rm -f "$OUT/jobs.err"
fi

# ---- what was run, on what version
STAGE="summary"
TOOLS_COMMIT=$(git -C "$HERE" rev-parse HEAD 2> /dev/null || echo unknown)
TOOLS_DIRTY=$([ -n "$(git -C "$HERE" status --porcelain -- . 2> /dev/null)" ] && echo True || echo False)
LOCAL_APP=$(git -C "$HERE" rev-parse --short=12 HEAD 2> /dev/null || echo unknown)
[ -n "$(git -C "$JDIR/../.." status --porcelain -- ski-server 2> /dev/null)" ] && LOCAL_APP="$LOCAL_APP with uncommitted changes in ski-server"
LABEL="$LABEL" CONDITION="$CONDITION" MODEL="$MODEL" RATE="$RATE" SEND_S="$SEND_S" WARMUP="$WARMUP" RAMPUP="$RAMPUP" \
CONNECTIONS="$CONNECTIONS" READ_MS="$READ_MS" JM_START="${JM_START:-0}" JOBS_READ_MS="${JOBS_READ_MS:-0}" STARTED="$STARTED" TOOLS_COMMIT="$TOOLS_COMMIT" \
TOOLS_DIRTY="$TOOLS_DIRTY" LOCAL_APP="$LOCAL_APP" QUESTIONS="$QUESTIONS" TARGET_HOST="$TARGET_HOST" TARGET_PORT="$TARGET_PORT" \
TARGET_CONTEXT="$TARGET_CONTEXT" TARGET_LABEL="${TARGET_LABEL:-unnamed}" APP_COMMIT="${APP_COMMIT:-}" AGENT_COMMIT="${AGENT_COMMIT:-}" \
LAPTOP_LABEL="${LAPTOP_LABEL:-unnamed}" CHECK_VIA="$CHECK_VIA" python3 - "$OUT" << 'EOF'
import hashlib, json, os, platform, re, sys
out, e = sys.argv[1], os.environ
params = {"label": e["LABEL"], "condition": e["CONDITION"], "model_settings": e["MODEL"] or None, "rate": float(e["RATE"]),
          "send_s": int(e["SEND_S"]), "warmup_s": int(e["WARMUP"]), "rampup_s": int(e["RAMPUP"]),
          "connections": int(e["CONNECTIONS"]), "read_timeout_ms": int(e["READ_MS"]), "jmeter_start_ms": int(e["JM_START"]) or None,
          "jobs_read_ms": int(e["JOBS_READ_MS"]) or None}
json.dump(params, open(os.path.join(out, "params.json"), "w"), indent=2)
log = open(os.path.join(out, "jmeter.log"), errors="replace").read()
jm = re.search(r"Version (\d[\w.\-]*)", log); jv = re.search(r"java\.version=(\S+)", log)
local = e["TARGET_HOST"] in ("localhost", "127.0.0.1")
run = {"label": e["LABEL"], "started_utc": e["STARTED"],
       "condition": e["CONDITION"], "model_settings": e["MODEL"] or "not stated (use --model)",
       "target": {"label": e.get("TARGET_LABEL", "unnamed"), "host": e["TARGET_HOST"] if local else "(not recorded)",
                  "port": int(e["TARGET_PORT"]), "context": e["TARGET_CONTEXT"]},
       "app_commit": e.get("APP_COMMIT") or ("local checkout " + e["LOCAL_APP"] if local else "NOT RECORDED: set APP_COMMIT"),
       "agent_commit": e.get("AGENT_COMMIT") or "NOT RECORDED: set AGENT_COMMIT",
       "tools_commit": e["TOOLS_COMMIT"], "tools_uncommitted_changes": e["TOOLS_DIRTY"] == "True",
       "workload": {k: params[k] for k in ("rate", "send_s", "warmup_s", "rampup_s", "connections", "read_timeout_ms")},
       "questions": {"file": os.path.basename(e["QUESTIONS"]), "sha256": hashlib.sha256(open(e["QUESTIONS"], "rb").read()).hexdigest()},
       "jmeter": {"version": jm.group(1) if jm else None, "java": jv.group(1) if jv else None},
       "load_generator": {"label": e.get("LAPTOP_LABEL", "unnamed"), "os": platform.system() + " " + platform.release(), "cpus": os.cpu_count()},
       "checks_via": e["CHECK_VIA"]}
json.dump(run, open(os.path.join(out, "run.json"), "w"), indent=2)
EOF
echo
python3 "$HERE/summarize_concierge.py" "$OUT"
LOAD_RC=$?

# ---- after the load: a two-turn conversation and one sample recap, checked against the skier's stats
POST_RC=0; POST_SAID="not run"
if [ "$POST" = yes ] && [ "$LOAD_RC" != 3 ]; then
  STAGE="checks after the load"
  mkdir -p "$OUT/post"
  depth() { curl -s -m 5 "$BASE/concierge/status" | grep -o '"queueDepth":[0-9]*' | cut -d: -f2; }
  for _ in $(seq 1 60); do [ "$(depth)" = 0 ] && break; sleep 1; done
  echo
  say "after the load: two turns and one recap of skier $CHECK_SKIER (queue depth $(depth))"
  curl -s -m 10 -o "$OUT/post/stats.json" -w '%{http_code}' "$BASE/skiers/$CHECK_SKIER/stats" > "$OUT/post/stats_code"
  (
    [ -n "${JMETER_JAVA_HOME:-}" ] && export JAVA_HOME="$JMETER_JAVA_HOME"
    exec "$JM" -n -t "$HERE/post_checks.jmx" \
      -Jhost="$TARGET_HOST" -Jport="$TARGET_PORT" -Jcontext="$TARGET_CONTEXT" -Jscriptdir="$HERE" -Joutdir="$OUT" \
      -Jskier="$CHECK_SKIER" -Jreadtimeout="$READ_MS" -Jsample_variables="$SAMPLE_VARS" \
      -Jjmeter.save.saveservice.subresults=false -Jwebsocket.thread.stop.policy=wsClose \
      -l "$OUT/results.jtl" -j "$OUT/post/jmeter.log"
  ) > "$OUT/post/jmeter.out" 2>&1 &
  JM_PID=$!
  wait "$JM_PID" || say "WARNING: JMeter did not finish normally: see $OUT/post/jmeter.out and jmeter.log"
  JM_PID=""
  # the conversation as the agent saved it, with the time each job was picked up (one database clock for both). The id
  # comes from a reply: only a UUID goes into the SQL. The agent saves the last turn after its answer, within 3 s.
  CONV=$(python3 -c 'import json, re, sys; c = (json.load(open(sys.argv[1]))["reply"] or {}).get("conversationId") or ""; print(c if re.fullmatch(r"[0-9a-f-]{36}", c) else "")' \
    "$OUT/post/post_first_question.json" 2> /dev/null)
  if [ -n "$CONV" ] && [ "$DB_OK" = yes ]; then
    for _ in 1 2 3 4; do
      [ "$(psql_run "SELECT count(*) FROM concierge.conversation_messages WHERE conversation_id = '$CONV'" 2> /dev/null)" = 4 ] && break
      sleep 1
    done
    psql_run "COPY (SELECT m.id, m.job_id, m.role, m.content, (extract(epoch FROM m.created_at) * 1000)::bigint AS saved_ms, j.started_ms FROM concierge.conversation_messages m LEFT JOIN concierge_job j ON j.job_id = m.job_id WHERE m.conversation_id = '$CONV' ORDER BY m.id) TO STDOUT WITH CSV HEADER" \
      > "$OUT/post/history.csv" 2> "$OUT/post/history.err" || rm -f "$OUT/post/history.csv"
    [ -s "$OUT/post/history.err" ] || rm -f "$OUT/post/history.err"
  fi
  python3 "$HERE/check_post_run.py" "$OUT"
  POST_RC=$?
  [ "$POST_RC" = 0 ] && POST_SAID=PASS || POST_SAID=FAIL
  WARNED=$(grep -c '| WARN |' "$OUT/post_checks.md")
  [ "$WARNED" = 0 ] || POST_SAID="$POST_SAID, $WARNED WARN (see post_checks.md)"
fi

echo
echo "checks of the load: $([ "$LOAD_RC" = 0 ] && echo PASS || echo FAIL); after the load: $POST_SAID"
# the agent team's analysis of the same run counts the warm-up too, unless it is given this run's measured window
python3 -c 'import json, sys
p = json.load(open(sys.argv[1]))
s = (p["jmeter_start_ms"] or 0) / 1000
print("the measured window, for ski-agent/scripts/analyze.py: --since %.3f --until %.3f" % (s + p["warmup_s"], s + p["send_s"]))' "$OUT/params.json"
echo "saved: $OUT"
[ "$LOAD_RC" = 0 ] || exit "$LOAD_RC"
[ "$POST_RC" = 0 ] || exit 4
exit 0
