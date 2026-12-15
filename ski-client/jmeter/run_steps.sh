#!/bin/bash
# Step-up test: the mixed workload at rising fixed rates, one step after the other. Each step is a full run_mixed.sh run
# (same data checks; the consumer drains between steps), saved in results/<label>_<UTC time>/step_<rate>/, plus a table
# steps.md with the throughput reached and the response times at every step.
#
#   bash run_steps.sh <label> --rates "100 200 400 800" [--reset] [-Jduration=120 -Jwarmup=30 -Jthreads=400 ...]
#
# Compare two versions by running the SAME command (same rates, durations, threads, data, laptop) against each one.
# It stops after the first step that is over capacity: achieved rate under 95% of the target, more than 1% errors, or
# p99 above STEP_MAX_P99_MS (bench.env, default 1000) -- the steps after it would only be more overloaded.
# --reset (opt-in) empties the database and loads the starting data before the first step only.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
die() { echo "ERROR: $*" >&2; exit 2; }

LABEL="${1:-}"
[ -n "$LABEL" ] && [ "${LABEL#-}" = "$LABEL" ] || die "usage: bash run_steps.sh <label> --rates \"100 200 400\" [--reset] [-J...]"
shift
RATES=""; RESET=""; PASS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --rates) RATES="${2:?--rates needs a list}"; shift ;;
    --reset) RESET="--reset" ;;
    -Jrate=*) die "use --rates for the step rates" ;;
    --out) die "the steps go into results/<label>_<time>/" ;;
    *) PASS+=("$1") ;;
  esac
  shift
done
[ -n "$RATES" ] || die "give the step rates: --rates \"100 200 400\""
settings="${BENCH_ENV:-$HERE/bench.env}"
if [ -f "$settings" ]; then source "$settings"; fi
PARENT="$HERE/results/${LABEL}_$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$PARENT" || die "cannot create $PARENT"
echo "step-up test $LABEL: rates $RATES -> $PARENT"

status=0
for rate in $RATES; do
  echo; echo "================ step $rate requests/s ================"
  bash "$HERE/run_mixed.sh" "${LABEL}_${rate}" --out "$PARENT/step_$rate" -Jrate="$rate" $RESET ${PASS[@]+"${PASS[@]}"}
  rc=$?
  RESET=""   # the starting data is loaded once, before the first step
  if [ "$rc" -ne 0 ]; then
    status=$rc
    echo "step $rate failed or was incomplete (exit $rc); stopping"
    break
  fi
  if [ ! -s "$PARENT/step_$rate/summary.json" ] || [ ! -s "$PARENT/step_$rate/checks.json" ]; then
    status=3
    echo "step $rate is missing its summary or checks; stopping"
    break
  fi
  python3 "$HERE/summarize_steps.py" "$PARENT" --max-p99 "${STEP_MAX_P99_MS:-1000}" --quiet --over-capacity "$PARENT/step_$rate" \
    && { echo "step $rate is over capacity; stopping"; break; }
done
echo
python3 "$HERE/summarize_steps.py" "$PARENT" --max-p99 "${STEP_MAX_P99_MS:-1000}" || exit "$?"
exit "$status"
