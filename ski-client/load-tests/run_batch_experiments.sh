#!/bin/bash
# =============================================================================================
# Part 2: runs the same load test with 5 database batch configurations and prints a comparison table.
#
# usage (run it on your LAPTOP, not on a server):
#     bash run_batch_experiments.sh <consumer-public-ip>
#
# For each configuration it: resets the consumer and the tables, sets the batch size and flush
# interval (POST /dbconfig, no restart), runs the client (500 threads, 500,000 swipes), and saves
# the client output and the consumer's /health. About 4 minutes per configuration.
# Results go to: results/batch_<time>/  (run_N.txt, health_N.json, metrics_N.json, summary.md)
#
# TWO LANGUAGES IN THIS FILE:
#   - Lines 1 to the line "PY-start" are BASH (the shell language): they run commands in order.
#   - The block between  python3 ... <<'PY'  and the closing  PY  is PYTHON. Bash does not read it:
#     it hands that text to the python3 program, which builds the summary table at the end.
# =============================================================================================


# ---------------------------------------------------------------- settings (bash)

# $1 is the first argument you typed after the script name (the consumer's IP).
# ${1:?message} means: use $1, and if it is missing, stop and print the message.
CONSUMER_IP="${1:?usage: bash run_batch_experiments.sh <consumer-public-ip>}"

# the key file used to log in to the consumer node (~ is your home folder)
KEY=~/CS/NEU_6650/cs6650-lab1-key.pem

# SSH is a text variable that holds the START of an ssh command; later "$SSH "some command"" runs that
# command on the consumer node. The options:
#   -n                                  ssh does not read the script's input (otherwise it can swallow lines)
#   -o BatchMode=yes                    never stop to ask for a password: fail instead
#   -o StrictHostKeyChecking=accept-new accept a new server's identity the first time without asking
#   -i $KEY                             log in with this key file
#   ec2-user@$CONSUMER_IP               user name and address of the consumer node
SSH="ssh -n -o BatchMode=yes -o StrictHostKeyChecking=accept-new -i $KEY ec2-user@$CONSUMER_IP"

# the 5 configurations to test. A bash array: each item is "batchSize flushIntervalMs".
# batch size = how many waiting swipes make the writer flush at once; flush interval = longest wait in ms
CONFIGS=("100 100" "500 100" "1000 500" "5000 500" "5000 1000")

# $0 is this script's own path. dirname = its folder. "cd" goes there, so "target/..." and "results/..."
# below are found next to the script. "|| exit 1" means: if cd fails, stop the script.
cd "$(dirname "$0")" || exit 1
source ../monitoring/alb.sh   # the load balancer address from nodes.env (ALB_DNS); exports SKI_HOST for the client

# the folder for this experiment's files, named with the current date and time, e.g. results/batch_20261116_143000
OUT="results/batch_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"     # create it (and "results/" if needed)


# ---------------------------------------------------------------- the 5 runs (bash)

n=0                                  # a counter: which run we are on
for cfg in "${CONFIGS[@]}"; do       # repeat the block below once per item of CONFIGS; cfg = "100 100", then "500 100", ...
  n=$((n + 1))                       # n = n + 1   (the $(( )) syntax does arithmetic)

  set -- $cfg                        # split cfg at the space into $1 and $2 (for "100 100": $1=100, $2=100)
  batch=$1
  flush=$2

  # ${#CONFIGS[@]} is the number of items in the array (5). The line only prints a header for the run.
  echo "=== run $n of ${#CONFIGS[@]}: batch=$batch flushMs=$flush ==="

  # Log in to the consumer node and run two curl commands there (the text inside the quotes is what runs
  # on the node; $batch and $flush are filled in by this script before the text is sent):
  #   1. POST /reset      empties the database tables and the consumer's counters
  #   2. POST /dbconfig   sets the batch size and flush interval for this run.
  #      "| head -c 0" throws the reply away (0 characters kept), so the console stays quiet.
  # "echo" between them only prints a blank line, so the replies would not run together.
  $SSH "curl -s -X POST localhost:8081/reset; echo; curl -s -X POST 'localhost:8081/dbconfig?batch=$batch&flushMs=$flush' | head -c 0"

  sleep 10   # wait 10 seconds: queues and database settle after the reset

  # Run the load test on your laptop: 500 threads, 500000 swipes, and the per-swipe CSV goes to this run's file.
  #   > file   writes the program's printed output to the file instead of the screen
  #   2>&1     also sends error messages into that same file
  java -jar ../client/target/ski-client-1.0-SNAPSHOT.jar 500 500000 "$OUT/run_$n.csv" > "$OUT/run_$n.txt" 2>&1

  # the client saves the full metrics answer to metrics.json; keep a copy for this run.
  # 2>/dev/null hides the error message if the file does not exist.
  cp metrics.json "$OUT/metrics_$n.json" 2>/dev/null

  sleep 5    # wait 5 seconds so the last batches reach the database

  # ask the consumer for its counters (flush times, staleness, ...) and save the JSON answer for this run
  $SSH "curl -s localhost:8081/health" > "$OUT/health_$n.json"

  # print the one "Throughput:" line from the client's output. grep -m1 = first match only;
  # ^ means "at the start of the line". $( ) puts the command's output into the echo.
  echo "   $(grep -m1 '^Throughput:' "$OUT/run_$n.txt")"
done


# ---------------------------------------------------------------- the summary table (python)

# "python3 - "$OUT" <<'PY'" means: start python3, give it the folder name as an argument, and use the text
# below (up to the line that says only PY) as the program. The quotes around 'PY' stop bash from touching
# the text, so $ and { } inside belong to python.
python3 - "$OUT" <<'PY'
import json, re, sys

out = sys.argv[1]      # the folder name that bash passed in ("$OUT")

# the same 5 configurations as above (python is a separate program, so it needs its own copy)
cfgs = ["100 100", "500 100", "1000 500", "5000 500", "5000 1000"]
rows = []              # one table row (a text line) per run

for i, cfg in enumerate(cfgs, 1):       # i = 1, 2, 3, ...; cfg = "100 100", ...
    try:
        # read this run's saved files: health_N.json (parsed from JSON into a python dictionary h)
        # and run_N.txt (the client's printed output, as one long text)
        h = json.load(open(f"{out}/health_{i}.json"))
        txt = open(f"{out}/run_{i}.txt").read()
    except Exception as e:
        # a file is missing or broken: add a row that says so, and go on to the next run
        rows.append(f"| {cfg} | missing: {e} |")
        continue

    # find numbers in the client's text with regular expressions (patterns):
    #   "^Throughput: 11354.1"  -> the swipes per second;   re.M lets ^ match at the start of any line
    #   "p99=77.2"              -> the 99th percentile ingest latency
    m = re.search(r"^Throughput: ([\d.]+)", txt, re.M)
    lat = re.search(r"p99=([\d.]+)", txt)

    # three sub-dictionaries of the consumer's /health: flush time and staleness (each with p50/p95/max).
    # .get(name, {}) returns an empty dictionary if the name is missing, so nothing crashes.
    ft, st = h.get("dbFlushTime", {}), h.get("dbStaleness", {})

    b, f = cfg.split()                  # "100 100" -> b = "100", f = "100"

    # build one table row. The {name} places are filled by the .format(name=value) arguments below.
    # "x if condition else y" is python's one-line if. If the regex found nothing, show "?".
    rows.append("| {b} | {f} | {tp} | {p99} | {pk} | {avg} | {flushes} | {ft50}/{ft95}/{ftmax} | {st50}/{st95}/{stmax} | {pb} | {fail} | {fl}/{pr} |".format(
        b=b, f=f, tp=m.group(1) if m else "?", p99=lat.group(1) if lat else "?",
        pk=h.get("peakQueueDepth"),              # highest number of swipes waiting in RabbitMQ
        avg=h.get("dbAvgEventsPerFlush"),        # average swipes written per flush
        flushes=h.get("dbFlushes"),              # how many flushes in total
        ft50=ft.get("p50Ms"), ft95=ft.get("p95Ms"), ftmax=ft.get("maxMs"),   # how long a flush took
        st50=st.get("p50Ms"), st95=st.get("p95Ms"), stmax=st.get("maxMs"),   # how old the oldest swipe was at commit
        pb=h.get("dbPeakBuffered"),              # most swipes waiting in the write buffer
        fail=h.get("dbFlushFailures"),           # failed flushes (should be 0)
        fl=h.get("dbFlushedEvents"), pr=h.get("swipesProcessed")))   # written to the DB / processed (should be equal)

# the table header: column names, then a line of "|---|---|..." (12 columns) that markdown needs
head = ("| batch | flush ms | swipes/s | ingest p99 ms | peak queue | events/flush | flushes | flush time p50/p95/max ms | "
        "staleness p50/p95/max ms | peak buffered | flush failures | flushed/processed |\n" + "|---" * 12 + "|")

# glue the header and rows together, one per line, save as summary.md, and also print it on screen
text = head + "\n" + "\n".join(rows) + "\n"
open(f"{out}/summary.md", "w").write(text)
print()
print(text)
PY
