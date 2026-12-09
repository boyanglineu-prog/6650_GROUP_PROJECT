#!/bin/bash
# =============================================================================================
# Part 4: find the highest rate the pipeline sustains. Runs the paced client at several rates (120 s each) with the
# same monitoring, then prints one comparison table. A rate is "sustainable" if the queue stays flat (trend near 0)
# and the lag stays small.
#
# usage (on your LAPTOP, in ski-client, with nodes.env filled in):
#     bash run_rate_sweep.sh                      # rates 6000 7500 9000 10500
#     bash run_rate_sweep.sh 5000 8000 11000      # your own rates
# About 3 minutes per rate. Results: results/sweep_<rate>_<time>/ and results/sweep_summary_<time>.md
# =============================================================================================
cd "$(dirname "$0")" || exit 1
RATES=("$@")
[ ${#RATES[@]} -eq 0 ] && RATES=(6000 7500 9000 10500)
STAMP=$(date +%Y%m%d_%H%M%S)

for rate in "${RATES[@]}"; do
  echo "##### rate $rate swipes/s #####"
  LABEL="sweep_${rate}" INTERVAL=2 DRIFT=0 bash ./run_endurance.sh 700 "$rate" 120 > "results_sweep_${rate}.log" 2>&1
  tail -3 "results_sweep_${rate}.log"
  rm -f "results_sweep_${rate}.log"
  sleep 30      # let the broker and the database settle between runs
done

python3 - "$STAMP" "${RATES[@]}" <<'PY'
import glob, json, sys
stamp, rates = sys.argv[1], sys.argv[2:]
rows = []
for r in rates:
    dirs = sorted(glob.glob(f"results/sweep_{r}_*"))
    if not dirs:
        rows.append(f"| {r} | missing |")
        continue
    d = dirs[-1]
    S = json.load(open(f"{d}/summary.json"))["summary"]
    # delivered rate from the client csv (average of the 10-second lines)
    tp = [float(l.split(",")[2]) for l in open(f"{d}/endurance.csv").read().strip().split("\n")[1:]]
    fails = sum(int(l.split(",")[3]) for l in open(f"{d}/endurance.csv").read().strip().split("\n")[1:])
    rows.append("| {r} | {tp} | {fails} | {qmax} | {qavg} | {trend} | {lag} | {drain} | {rcpu} | {rmem} | {dbcpu} | {dbbuf} |".format(
        r=r, tp=round(sum(tp) / len(tp)) if tp else "?", fails=fails, qmax=S.get("queue_max"), qavg=S.get("queue_avg"),
        trend=S.get("queue_trend_per_s"), lag=S.get("lag_p95_max_ms"), drain=S.get("seconds_to_drain_after_client"),
        rcpu=S.get("rabbit_container_cpu_max"), rmem=S.get("rabbit_container_mem_max_mb"),
        dbcpu=S.get("db_cpu_max"), dbbuf=S.get("db_buffered_max")))
head = ("| target swipes/s | achieved swipes/s | failed | queue max | queue avg | queue trend /s | lag p95 max ms | drain after client s "
        "| broker CPU max % | broker mem max MB | DB CPU max % | DB write buffer max |\n" + "|---" * 12 + "|")
text = head + "\n" + "\n".join(rows) + "\n"
open(f"results/sweep_summary_{stamp}.md", "w").write(text)
print(); print(text)
PY
