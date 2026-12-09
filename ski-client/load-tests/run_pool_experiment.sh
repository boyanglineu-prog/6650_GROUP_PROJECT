#!/bin/bash
# =============================================================================================
# Part 3, step 3: how big should the servlet's database connection pool be?
#
# usage (run it on your LAPTOP):
#     bash run_pool_experiment.sh <consumer-ip> <db-ip> <test-node-ip>
#   <test-node-ip> = the public IP of ONE of the four ingest nodes (it is the node whose pool size changes).
#
# For each pool size (2, 5, 10) it: sets DB_POOL_SIZE in that node's setenv.sh and restarts Tomcat there,
# resets the consumer, starts the normal write load (500K swipes through the load balancer) and, while the
# main part of it runs, hits the test node's GET /skiers/{id}/stats with 40 parallel readers (readload.py,
# run ON the node, against localhost). It also counts the connections Postgres sees.
# The other three nodes keep their pool size 10. Results: results/pool_<time>/summary.md
# At the end the test node is set back to pool size 10.
# =============================================================================================

CONSUMER_IP="${1:?usage: bash run_pool_experiment.sh <consumer-ip> <db-ip> <test-node-ip>}"
DB_IP="${2:?usage: bash run_pool_experiment.sh <consumer-ip> <db-ip> <test-node-ip>}"
NODE_IP="${3:?usage: bash run_pool_experiment.sh <consumer-ip> <db-ip> <test-node-ip>}"
KEY=~/CS/NEU_6650/cs6650-lab1-key.pem
OPTS="-o BatchMode=yes -o StrictHostKeyChecking=accept-new -i $KEY"
SSH_CONSUMER="ssh -n $OPTS ec2-user@$CONSUMER_IP"
SSH_DB="ssh -n $OPTS ec2-user@$DB_IP"
SSH_NODE="ssh -n $OPTS ec2-user@$NODE_IP"

SIZES=(2 5 10)
READ_THREADS=40     # parallel readers on the test node
READ_SECONDS=25

cd "$(dirname "$0")" || exit 1
source ../monitoring/alb.sh   # the load balancer address from nodes.env (ALB_DNS); exports SKI_HOST for the client
OUT="results/pool_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"

# put the read-load program on the test node
scp $OPTS ../monitoring/readload.py ec2-user@$NODE_IP:/tmp/readload.py > /dev/null || exit 1

# set DB_POOL_SIZE on the test node, restart Tomcat, wait until it answers
set_pool() {
  $SSH_NODE "sudo sed -i '/DB_POOL_SIZE/d' /opt/tomcat9/bin/setenv.sh && echo 'export DB_POOL_SIZE=$1' | sudo tee -a /opt/tomcat9/bin/setenv.sh > /dev/null && sudo systemctl restart tomcat"
  for i in $(seq 1 40); do
    if $SSH_NODE "curl -sf http://localhost:8080/ski-servlet/health > /dev/null"; then return 0; fi
    sleep 3
  done
  echo "Tomcat did not come up on the test node"; exit 1
}

n=0
for size in "${SIZES[@]}"; do
  n=$((n + 1))
  echo "=== run $n of ${#SIZES[@]}: servlet pool size $size on the test node ==="
  set_pool "$size"
  sleep 40     # the load balancer needs a moment to see the node as healthy again
  $SSH_CONSUMER "curl -s -X POST localhost:8081/reset > /dev/null"
  sleep 10

  # the write load runs in the background (about 75 s: 31 s warmup, then the main run)
  java -jar ../client/target/ski-client-1.0-SNAPSHOT.jar 500 500000 "$OUT/run_$n.csv" > "$OUT/run_$n.txt" 2>&1 &
  CLIENT_PID=$!

  sleep 40     # into the main run
  # the readers run on the test node; 10 s in, count the connections Postgres sees
  ( sleep 10; $SSH_DB "docker exec pg psql -U ski -d ski -Atc \"select count(*) from pg_stat_activity where datname='ski'\"" > "$OUT/conns_$n.txt" ) &
  $SSH_NODE "python3 /tmp/readload.py http://localhost:8080 $READ_THREADS $READ_SECONDS" > "$OUT/reads_$n.json"
  wait $CLIENT_PID
  sleep 5
  $SSH_CONSUMER "curl -s localhost:8081/health" > "$OUT/health_$n.json"
  echo "   reads: $(cat "$OUT/reads_$n.json")"
  echo "   $(grep -m1 '^Throughput:' "$OUT/run_$n.txt")"
done

set_pool 10      # leave the node as it was

python3 - "$OUT" "${SIZES[@]}" <<'PY'
import json, re, sys
out, sizes = sys.argv[1], sys.argv[2:]
rows = []
for i, size in enumerate(sizes, 1):
    try:
        r = json.load(open(f"{out}/reads_{i}.json"))
        h = json.load(open(f"{out}/health_{i}.json"))
        txt = open(f"{out}/run_{i}.txt").read()
        conns = open(f"{out}/conns_{i}.txt").read().strip()
    except Exception as e:
        rows.append(f"| {size} | missing: {e} |")
        continue
    m = re.search(r"^Throughput: ([\d.]+)", txt, re.M)
    st = h.get("dbStaleness", {})
    rows.append("| {s} | {ps} | {p50}/{p95}/{p99} | {err} | {c} | {tp} | {st50}/{st95} | {pq} | {fl}/{pr} |".format(
        s=size, ps=r["perSec"], p50=r["p50"], p95=r["p95"], p99=r["p99"], err=r["errors"], c=conns,
        tp=m.group(1) if m else "?", st50=st.get("p50Ms"), st95=st.get("p95Ms"),
        pq=h.get("peakQueueDepth"), fl=h.get("dbFlushedEvents"), pr=h.get("swipesProcessed")))
head = ("| servlet pool size | reads/s | read p50/p95/p99 ms | read errors | postgres connections | write swipes/s | staleness p50/p95 ms | peak queue | flushed/processed |\n"
        + "|---" * 9 + "|")
text = head + "\n" + "\n".join(rows) + "\n"
open(f"{out}/summary.md", "w").write(text)
print()
print(text)
PY
