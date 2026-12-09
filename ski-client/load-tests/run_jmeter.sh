#!/bin/bash
# One measured JMeter run, saved in results/<label>_<time>/: the raw samples, the HTML report, a summary of the steady state
# and a record of exactly what was run.
#
#   bash run_jmeter.sh <stats|concierge|concierge-ws> <label> [-Jname=value ...]
#
# the address comes from ALB_DNS in nodes.env (next to this script); -Jhost=<dns> overrides it. Examples:
#   bash run_jmeter.sh stats smoke -Jthreads=2 -Jrampup=1 -Jduration=10        # a short check first
#   bash run_jmeter.sh stats A_baseline -Jthreads=50 -Jrampup=30 -Jduration=180
#   bash run_jmeter.sh concierge run1_healthy -Jthreads=40 -Jduration=180
#
# Use a new label for every run. The properties are in README.md. Run it on the laptop; never use the JMeter GUI for a measured run.

PLAN_NAME="${1:?usage: bash run_jmeter.sh <stats|concierge|concierge-ws> <label> [-Jname=value ...]}"
LABEL="${2:?usage: bash run_jmeter.sh <stats|concierge|concierge-ws> <label> [-Jname=value ...]}"
shift 2
case "$PLAN_NAME" in
  stats) PLAN=skier_stats.jmx ;;
  concierge) PLAN=concierge.jmx ;;
  concierge-ws) PLAN=concierge_ws.jmx ;;   # needs the JMeter plugin "WebSocket Samplers" (see README.md)
  *) echo "plan must be stats, concierge or concierge-ws"; exit 1 ;;
esac

cd "$(dirname "$0")" || exit 1
command -v jmeter > /dev/null || { echo "jmeter not found (brew install jmeter)"; exit 1; }

# the load balancer address changes whenever the ALB is recreated, so there is no default
# -Jhost=<dns> on the command line wins; otherwise ALB_DNS from nodes.env (or from the environment) is used
if [[ " $* " != *" -Jhost="* ]]; then
  _alb_from_env="${ALB_DNS:-}"
  [ -f nodes.env ] && source nodes.env
  ALB_DNS="${_alb_from_env:-${ALB_DNS:-}}"
  [ -n "$ALB_DNS" ] || { echo "no load balancer address: pass -Jhost=<ALB-DNS>, or put ALB_DNS=<dns name> in nodes.env"; exit 1; }
  set -- "$@" "-Jhost=$ALB_DNS"
fi

# the ramp-up is not steady state: the summary skips it
RAMPUP=30
for arg in "$@"; do case "$arg" in -Jrampup=*) RAMPUP="${arg#-Jrampup=}" ;; esac; done

OUT="results/${LABEL}_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT" || exit 1
cp "$PLAN" skier_ids.csv "$OUT/" 2> /dev/null
{
  echo "plan:    $PLAN"
  echo "started: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "command: jmeter -n -t $PLAN $*"
} > "$OUT/run.txt"

echo "=== $PLAN -> $OUT"
jmeter -n -t "$PLAN" "$@" -l "$OUT/results.jtl" -j "$OUT/jmeter.log" -e -o "$OUT/report" 2>&1 | grep -E "summary =|Err:|Exception|ERROR" | tail -5
[ -s "$OUT/results.jtl" ] || {
  echo "no results: see $OUT/jmeter.log"
  grep -q "eu.luminis.jmeter.wssampler" "$OUT/jmeter.log" 2> /dev/null && echo "the plan needs the JMeter plugin 'WebSocket Samplers by Peter Doornbosch': see README.md"
  exit 1
}
python3 summarize_jtl.py "$OUT/results.jtl" --skip "$RAMPUP" --out "$OUT/summary.md"
echo
echo "saved: $OUT  (open $OUT/report/index.html for the charts)"
