#!/bin/bash
# =============================================================================================
# Part 4: one load test with monitoring. Used for the baseline (500K) and the stress (1M) tests.
#
# usage (on your LAPTOP, in ski-client, with nodes.env filled in):
#     bash run_load_test.sh <label> <threads> <swipes>
#   e.g.  bash run_load_test.sh baseline 500 500000
#         bash run_load_test.sh stress   500 1000000
#
# It resets the consumer, starts the samplers on the DB, consumer and RabbitMQ nodes (every 2 s), runs the
# client, waits for the consumer to catch up, stops the samplers, and writes results/<label>_<time>/summary.md
# =============================================================================================
LABEL="${1:?usage: bash run_load_test.sh <label> <threads> <swipes>}"
THREADS="${2:?threads}"
SWIPES="${3:?swipes}"
cd "$(dirname "$0")" || exit 1
source ../monitoring/loadlib.sh

OUT="results/${LABEL}_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"
echo "=== $LABEL: $THREADS threads, $SWIPES swipes -> $OUT ==="

reset_consumer
sleep 10
start_monitors 2
check_monitors
sleep 8                                   # a few idle samples before the load

START=$(python3 -c 'import time; print(time.time())')
java -Xmx3g -jar ../client/target/ski-client-1.0-SNAPSHOT.jar "$THREADS" "$SWIPES" "$OUT/swipes.csv" > "$OUT/client.txt" 2>&1
END=$(python3 -c 'import time; print(time.time())')
echo "   $(grep -m1 '^Throughput:' "$OUT/client.txt")"

# wait (up to 3 minutes) until the consumer has caught up: queue empty and write buffer empty
for i in $(seq 1 36); do
  H=$(node_ssh $CONSUMER_IP "curl -s localhost:8081/health")
  if echo "$H" | python3 -c 'import json,sys; h=json.load(sys.stdin); sys.exit(0 if h["queuedMessages"]==0 and h["dbBufferedEvents"]==0 and h["aggregatorQueued"]==0 else 1)'; then break; fi
  sleep 5
done
sleep 5
echo "$H" > "$OUT/health_end.json"
stop_monitors "$OUT"

python3 -c "import json; print(json.dumps({'start': $START, 'end': $END}))" > "$OUT/times.json"
rm -f "$OUT/swipes.csv"                   # one line per swipe: not needed for the summary
python3 ../monitoring/summarize_load.py "$OUT"
echo; echo "files in $OUT"
