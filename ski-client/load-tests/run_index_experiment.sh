#!/bin/bash
# =============================================================================================
# Part 3, step 1b: what do the two secondary indexes on skier_day cost on the write path, and what do
# they save on the read path?
#
# usage (run it on your LAPTOP):
#     bash run_index_experiment.sh <consumer-public-ip> <db-public-ip>
#
# It runs the same 500K-swipe load test four times, alternating:
#     with indexes, without, with, without     (alternating, so a slow moment hits both variants)
# "without" = skier_day_leaderboard and skier_day_skier are dropped. The primary keys stay.
# Results go to results/index_<time>/ (run_N.txt, health_N.json, summary.md). The indexes are
# recreated at the end. If you stop the script early (Ctrl-C), recreate them by hand, see the bottom.
# =============================================================================================

CONSUMER_IP="${1:?usage: bash run_index_experiment.sh <consumer-public-ip> <db-public-ip>}"
DB_IP="${2:?usage: bash run_index_experiment.sh <consumer-public-ip> <db-public-ip>}"
KEY=~/CS/NEU_6650/cs6650-lab1-key.pem

# the start of an ssh command for each node (options as in run_batch_experiments.sh)
OPTS="-n -o BatchMode=yes -o StrictHostKeyChecking=accept-new -i $KEY"
SSH_CONSUMER="ssh $OPTS ec2-user@$CONSUMER_IP"
SSH_DB="ssh $OPTS ec2-user@$DB_IP"

# psql inside the postgres container on the db node: "docker exec pg psql ..." as you ran it by hand
PSQL="docker exec pg psql -U ski -d ski -q"

VARIANTS=(with without with without)

cd "$(dirname "$0")" || exit 1
source ../monitoring/alb.sh   # the load balancer address from nodes.env (ALB_DNS); exports SKI_HOST for the client
OUT="results/index_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"

n=0
for variant in "${VARIANTS[@]}"; do
  n=$((n + 1))
  echo "=== run $n of ${#VARIANTS[@]}: indexes $variant ==="

  # put the database in the wanted state. The tables are emptied by /reset below, so (re)creating
  # an index here is instant, and the index is then maintained during the whole run.
  if [ "$variant" = "without" ]; then
    $SSH_DB "$PSQL -c 'DROP INDEX IF EXISTS skier_day_leaderboard, skier_day_skier'"
  else
    $SSH_DB "$PSQL -c 'CREATE INDEX IF NOT EXISTS skier_day_leaderboard ON skier_day (resort_id, day_id, vertical DESC)' -c 'CREATE INDEX IF NOT EXISTS skier_day_skier ON skier_day (skier_id)'"
  fi

  $SSH_CONSUMER "curl -s -X POST localhost:8081/reset > /dev/null"
  sleep 10

  java -jar ../client/target/ski-client-1.0-SNAPSHOT.jar 500 500000 "$OUT/run_$n.csv" > "$OUT/run_$n.txt" 2>&1
  sleep 5
  $SSH_CONSUMER "curl -s localhost:8081/health" > "$OUT/health_$n.json"
  echo "   $(grep -m1 '^Throughput:' "$OUT/run_$n.txt")"
done

# leave the database as it should be
$SSH_DB "$PSQL -c 'CREATE INDEX IF NOT EXISTS skier_day_leaderboard ON skier_day (resort_id, day_id, vertical DESC)' -c 'CREATE INDEX IF NOT EXISTS skier_day_skier ON skier_day (skier_id)'"

python3 - "$OUT" "${VARIANTS[@]}" <<'PY'
import json, re, sys

out = sys.argv[1]
variants = sys.argv[2:]
rows = []

for i, variant in enumerate(variants, 1):
    try:
        h = json.load(open(f"{out}/health_{i}.json"))
        txt = open(f"{out}/run_{i}.txt").read()
    except Exception as e:
        rows.append(f"| {variant} | missing: {e} |")
        continue

    def num(pattern):
        m = re.search(pattern, txt, re.M)
        return m.group(1) if m else "?"

    ft, st = h.get("dbFlushTime", {}), h.get("dbStaleness", {})
    rows.append("| {v} | {tp} | {ft50}/{ft95}/{ftmax} | {st50}/{st95} | {pk} | {fl}/{pr} | {skier} | {board} |".format(
        v=variant,
        tp=num(r"^Throughput: ([\d.]+)"),
        ft50=ft.get("p50Ms"), ft95=ft.get("p95Ms"), ftmax=ft.get("maxMs"),   # time of one flush
        st50=st.get("p50Ms"), st95=st.get("p95Ms"),                           # age of the oldest swipe at commit
        pk=h.get("peakQueueDepth"),
        fl=h.get("dbFlushedEvents"), pr=h.get("swipesProcessed"),
        skier=num(r"skierStats\s+([\d.]+)"),                                  # read cost, from the client's metrics call
        board=num(r"leaderboard\s+([\d.]+)")))

head = ("| secondary indexes | swipes/s | flush time p50/p95/max ms | staleness p50/p95 ms | peak queue | flushed/processed "
        "| skier stats query ms | leaderboard query ms |\n" + "|---" * 8 + "|")
text = head + "\n" + "\n".join(rows) + "\n"
open(f"{out}/summary.md", "w").write(text)
print()
print(text)
PY

# If you stopped early, recreate the indexes with (on the db node):
#   docker exec pg psql -U ski -d ski -c "CREATE INDEX IF NOT EXISTS skier_day_leaderboard ON skier_day (resort_id, day_id, vertical DESC)" -c "CREATE INDEX IF NOT EXISTS skier_day_skier ON skier_day (skier_id)"
