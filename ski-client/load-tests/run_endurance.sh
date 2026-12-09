#!/bin/bash
# =============================================================================================
# Part 4: endurance test: a fixed rate for a long time, with monitoring and a drift report.
#
# usage (on your LAPTOP, in ski-client, with nodes.env filled in):
#     caffeinate -i bash run_endurance.sh [threads] [swipes-per-second] [seconds]
#   defaults: 400 threads, 9000 swipes/s (about 80% of the best sustained throughput), 1800 s (30 minutes)
#   "caffeinate -i" keeps the Mac awake while the script runs.
#
# Environment (optional): LABEL (default "endurance") names the result folder; INTERVAL (default 10) is the sampling
# interval in seconds; DRIFT=0 skips the first-vs-last-5-minutes table (for short runs, e.g. the rate sweep).
#
# Results: results/<LABEL>_<time>/ : endurance.csv (every 10 s), db/consumer/rabbit.csv (samplers, every 10 s),
# summary.md with a "first 5 minutes vs last 5 minutes" table to spot drift.
# =============================================================================================
THREADS="${1:-400}"
RATE="${2:-9000}"
SECONDS_TOTAL="${3:-1800}"
cd "$(dirname "$0")" || exit 1
source ../monitoring/loadlib.sh

LABEL="${LABEL:-endurance}"
INTERVAL="${INTERVAL:-10}"
OUT="results/${LABEL}_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"
echo "=== $LABEL: $THREADS threads, $RATE swipes/s, $SECONDS_TOTAL s -> $OUT ==="

reset_consumer
sleep 10
start_monitors $INTERVAL
check_monitors
sleep $((INTERVAL + 2))

START=$(python3 -c 'import time; print(time.time())')
java -Xmx2g -cp ../client/target/ski-client-1.0-SNAPSHOT.jar client.EnduranceClient "$THREADS" "$RATE" "$SECONDS_TOTAL" "$OUT/endurance.csv" | tee "$OUT/client.txt"
END=$(python3 -c 'import time; print(time.time())')

for i in $(seq 1 60); do      # up to 5 minutes for the consumer to catch up
  H=$(node_ssh $CONSUMER_IP "curl -s localhost:8081/health")
  if echo "$H" | python3 -c 'import json,sys; h=json.load(sys.stdin); sys.exit(0 if h["queuedMessages"]==0 and h["dbBufferedEvents"]==0 and h["aggregatorQueued"]==0 else 1)'; then break; fi
  sleep 5
done
sleep $((INTERVAL + 2))
echo "$H" > "$OUT/health_end.json"
stop_monitors "$OUT"
python3 -c "import json; print(json.dumps({'start': $START, 'end': $END}))" > "$OUT/times.json"

# the exact count in the database, for the "nothing lost" check
node_ssh $DB_IP "docker exec pg psql -U ski -d ski -Atc \"select sum(swipes) from swipe_second\"" > "$OUT/db_total.txt"
echo "swipes in the database: $(cat "$OUT/db_total.txt")"
if [ "${DRIFT:-1}" = "1" ]; then python3 ../monitoring/summarize_load.py "$OUT" --drift; else python3 ../monitoring/summarize_load.py "$OUT"; fi
