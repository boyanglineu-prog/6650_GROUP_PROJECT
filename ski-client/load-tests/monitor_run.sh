#!/bin/bash
# =============================================================================================
# Resource monitoring around ANY test (JMeter, the swipe client, a hand-made curl loop).
# It starts the samplers on the nodes, waits for your command, stops the samplers and copies the CSV files.
#
# usage (on your LAPTOP, in ski-client/load-tests, with nodes.env filled in):
#
#   1. wrap a command (the usual way): start, run it, stop and collect, even after Ctrl-C
#        bash monitor_run.sh <label> -- <command ...>
#      e.g. bash monitor_run.sh a3_baseline -- bash ../jmeter/run_mixed.sh a3_baseline -Jthreads=1000 -Jrate=333 -Jduration=300 -Jwarmup=60 -Jrampup=60
#           bash monitor_run.sh a3_steps    -- bash ../jmeter/run_steps.sh steps --rates "250 500 1000 2000 4000" -Jthreads=500 -Jduration=180 -Jwarmup=60 -Jrampup=30
#
#   2. start and stop by hand (when the test is started elsewhere)
#        bash monitor_run.sh <label> start
#        ... run the test ...
#        bash monitor_run.sh <label> stop
#
# Nodes sampled (every 2 s): database (CPU, steal, I/O, memory, disk + Postgres numbers), consumer (+ queue depth,
# swipes/s), RabbitMQ (+ container CPU and memory), and the ingest servers if SERVER_IPS is set in nodes.env.
# Output: results/mon_<label>_<time>/{db,consumer,rabbit,server_<ip>}.csv and times.json (start and end, epoch seconds,
# the same clock as the "t" column of the CSV files, so a JMeter run can be matched to its rows).
# =============================================================================================
LABEL="${1:?usage: bash monitor_run.sh <label> -- <command ...>   or   bash monitor_run.sh <label> start|stop}"
shift
cd "$(dirname "$0")" || exit 1
source ../monitoring/loadlib.sh        # nodes.env, node_ssh, start_monitors, check_monitors, stop_monitors
INTERVAL=2
STATE="results/.monitor_${LABEL}"       # remembers the output folder between "start" and "stop"
OPTS="$OPTS -o ConnectTimeout=8"        # fail fast instead of waiting minutes when a node is unreachable

# every node must answer SSH before anything is started (a changed laptop address is the usual cause of a timeout)
preflight() {
  local bad=0
  for ip in $CONSUMER_IP $DB_IP $RABBIT_IP $SERVER_IPS; do
    if ! ssh -n $OPTS ec2-user@$ip true 2>/dev/null; then echo "cannot SSH to $ip (port 22): is your current public IP allowed in the node's security group?"; bad=1; fi
  done
  [ $bad = 0 ] || exit 1
}

start_servers() {                       # the ingest servers: CPU, memory and disk only
  for ip in $SERVER_IPS; do
    scp $OPTS ../monitoring/sampler.py ec2-user@$ip:/tmp/sampler.py > /dev/null || { echo "cannot reach server $ip"; return 1; }
    node_ssh $ip "pkill -f '[s]ampler.py'; true"
    node_ssh $ip "nohup python3 /tmp/sampler.py --out /tmp/server.csv --interval $INTERVAL > /tmp/sampler.log 2>&1 < /dev/null &"
  done
}

stop_servers() {
  for ip in $SERVER_IPS; do
    node_ssh $ip "pkill -f '[s]ampler.py'; true"
    scp $OPTS ec2-user@$ip:/tmp/server.csv "$1/server_$ip.csv" > /dev/null 2>&1 || echo "no server.csv from $ip"
  done
}

begin() {
  preflight
  OUT="results/mon_${LABEL}_$(date +%Y%m%d_%H%M%S)"
  mkdir -p "$OUT"
  echo "$OUT" > "$STATE"
  start_monitors $INTERVAL
  start_servers
  check_monitors
  sleep 4                                # a few idle samples before the load
  python3 -c 'import time; print(time.time())' > "$OUT/.start"
  echo "monitors running -> $OUT"
}

finish() {
  OUT="$(cat "$STATE" 2>/dev/null)"
  [ -n "$OUT" ] && [ -d "$OUT" ] || { echo "no monitor session for label '$LABEL' (run start first)"; exit 1; }
  sleep 4                                # a few idle samples after the load
  END=$(python3 -c 'import time; print(time.time())')
  stop_monitors "$OUT"
  stop_servers "$OUT"
  python3 -c "import json; print(json.dumps({'start': $(cat "$OUT/.start"), 'end': $END}))" > "$OUT/times.json"
  rm -f "$OUT/.start" "$STATE"
  summarize "$OUT"
}

# peak and average per file: a quick read of whether a node was the bottleneck
summarize() {
  python3 - "$1" <<'PY'
import csv, glob, os, sys
out = sys.argv[1]
print("\nresource summary (%s)" % out)
print("%-24s %8s %8s %9s %9s %9s %9s" % ("file", "cpu avg", "cpu max", "steal max", "iowait mx", "mem max", "rows"))
for f in sorted(glob.glob(os.path.join(out, "*.csv"))):
    rows = list(csv.DictReader(open(f)))
    if not rows:
        print("%-24s (empty)" % os.path.basename(f)); continue
    col = lambda k: [float(r[k]) for r in rows if r.get(k) not in (None, "")]
    cpu = col("cpu_pct")
    print("%-24s %8.1f %8.1f %9.1f %9.1f %9.0f %9d" % (os.path.basename(f), sum(cpu) / len(cpu), max(cpu),
          max(col("steal_pct")), max(col("iowait_pct")), max(col("mem_used_mb")), len(rows)))
for f, keys in (("db.csv", ("pg_connections", "pg_active", "pg_lock_waiters", "pg_tps")), ("consumer.csv", ("queue_depth", "processed_ps", "db_buffered", "lag_p95_ms"))):
    p = os.path.join(out, f)
    if os.path.exists(p):
        rows = list(csv.DictReader(open(p)))
        if rows:
            print("%s max: %s" % (f, ", ".join("%s=%s" % (k, max(float(r[k]) for r in rows)) for k in keys)))
print("files in %s" % out)
PY
}

case "${1:-}" in
  start)
    begin ;;
  stop)
    finish ;;
  --)
    shift
    [ "$#" -ge 1 ] || { echo "give a command after --"; exit 1; }
    begin
    trap 'echo; echo "interrupted: stopping the monitors"; finish; exit 130' INT TERM
    "$@"
    CODE=$?
    trap - INT TERM
    finish
    exit $CODE ;;
  *)
    echo "usage: bash monitor_run.sh <label> -- <command ...>   or   bash monitor_run.sh <label> start|stop"; exit 1 ;;
esac
