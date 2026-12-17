# JMeter tests

The default workload compares the Assignment 3 baseline with Assignment 4 using the endpoints both deployments support.

| share | request | must answer |
|---|---|---|
| 70% | `GET /skiers/{id}/stats` | 200, and `totalRuns`, `totalVertical`, `favoriteLift`, `favoriteLiftRuns` and the number of resort-days exactly as the starting data implies |
| 30% | `POST /skiers/{r}/seasons/2026/days/223/skiers/{id}` | 201 |

The reads only ask about skiers 1..N on day 222 (the starting data); the swipes only go to skiers 50,001..100,000 on day
223. So the writes never change a read's answer, and the expected answers hold for the whole run, with or without a cache.
After each run the script waits until the consumer is idle and checks that PostgreSQL holds **every** swipe that got a
201, warm-up included.

**Already loaded the 500,000 starting swipes?** Keep your existing `bench.env` and run the following from
`ski-client/jmeter` on your laptop against the baseline, then the optimized deployment:

```bash
bash run_mixed.sh common_smoke -Jthreads=10 -Jrate=20 -Jduration=30 -Jwarmup=10
```

Both `run_mixed.sh` and `run_steps.sh` select the 70/30 mix automatically, including with older generated
files. They reuse the original seed and preload, and check the starting totals in PostgreSQL. Check for
`PASS` in `checks.md` and the same request-file SHA-256 in both versions' `run.json`.

For an A4-only run that includes the Agent's HTTP leaderboard, add `--use-profile-mix` to either command.
It uses the generated profile's `requests.csv` directly (the generator's original mix is 50% stats, 20%
leaderboard and 30% swipes). Use separate run labels for this workload.

| file | what it is |
|---|---|
| `make_test_data.py` | makes `data/<profile>/` (fixed seed): `preload.csv` (the starting data), `requests.csv` (the mixed requests with their expected answers), `manifest.json` |
| `mixed.jmx`, `assert_stats.groovy`, `assert_leaderboard.groovy` | the JMeter test and its two data checks |
| `run_mixed.sh` | one run: optional reset and preload, JMeter, wait for PostgreSQL, checks, all saved in one folder |
| `run_steps.sh` | step-up test: the same run at rising rates, and the capacity table `steps.md` |
| `summarize_jtl.py`, `check_run.py`, `summarize_steps.py` | the summary, the checks, the step table (called by the scripts) |
| `bench.env.example` | the settings: copy to `bench.env` (not committed) |
| `local/local_stack.sh` | the whole system on one laptop, for trying the test (not for report numbers) |
| `concierge/` | the concierge test: time from sending a question over the WebSocket to its final reply, per model condition; then a two-turn check and a sample recap (`concierge/README.md`) |

## Setup (once per laptop)

- Java 17 or 21 for JMeter. JMeter 5.6.3's Groovy (used by the data checks) is not meant for Java 25.
- Apache JMeter 5.6.3: download `apache-jmeter-5.6.3.tgz` from https://jmeter.apache.org/download_jmeter.cgi, check its
  SHA-512, unpack it anywhere, and set `JMETER` in `bench.env` to its `bin/jmeter`. No plugins are needed for this test.
- Python 3 and bash (macOS, Linux, or WSL on Windows); `psql` only for the local stack.

```bash
cd ski-client/jmeter
cp bench.env.example bench.env        # then edit JMETER, JMETER_JAVA_HOME, LAPTOP_LABEL (and the EC2 block for EC2)
python3 make_test_data.py --profile local
python3 make_test_data.py --profile aws
```

The data files are the same on every laptop (fixed seed); `run.json` of every run records their SHA-256, so two runs can be
checked to have used the same data.

## A run

```bash
bash run_mixed.sh first --reset -Jthreads=2 -Jrate=5 -Jduration=20 -Jwarmup=5
bash run_mixed.sh mixed -Jthreads=10 -Jrate=50 -Jduration=60 -Jwarmup=10
```

- `--reset` is **opt-in** and **empties the swipe tables** (the consumer's `POST /reset` runs `TRUNCATE`), then sends
  `preload.csv` once and waits until PostgreSQL holds all of it. Use it once per deployment (or when the totals are wrong).
  Without it, the run checks that the starting data is there and stops if it is missing or different.
- `-J` settings: `threads` (users), `rate` (requests/s for all users together, a fixed rate), `duration` (measured seconds),
  `warmup` (seconds before that, left out of the response times but not of the swipe check; at least `rampup`), `rampup`.
- Exit status: 0 all checks passed, 1 a check failed, 2 the run could not be done (the message says why), 3 the run is
  **incomplete** and its numbers must not be used: JMeter did not exit normally or never printed "end of run", its
  samples stop before the planned end, the results file is cut off, or the script was interrupted (Ctrl-C or kill: it
  stops JMeter and writes an INCOMPLETE `checks.md`). `run_steps.sh` stops at an incomplete step.

Each run is one folder `results/<label>_<UTC time>/`:

| file | contents |
|---|---|
| `checks.md` | PASS/FAIL: JMeter run complete, starting data in place, reads return the expected data, no 429, errors under 0.1%, every accepted swipe reached PostgreSQL, nothing dead-lettered, target rate reached |
| `summary.md` / `summary.json` | per request type and in total, after the warm-up: samples, errors, requests/s, mean, p50, p95, p99, max, response codes; whole-run counts |
| `run.json` | the app commit (`APP_COMMIT`, or the local checkout), the tools commit, workload settings, data checksums, JMeter and Java versions, the laptop label, network time to `/health` |
| `results.jtl`, `report/` | every request (raw), and JMeter's HTML dashboard (`report/index.html`) |
| `preload.json`, `writes.json`, `jmeter_status.json` | the starting-data totals; the swipe count in PostgreSQL before and after with the time waited; JMeter's exit status and whether it finished |
| `mixed.jmx`, `*.groovy`, `manifest.json`, `jmeter.log` | exactly what ran |

## Step-up test (throughput)

```bash
bash run_steps.sh steps --rates "100 200 400 800" -Jthreads=400 -Jduration=120 -Jwarmup=30
```

Each step is a full checked run (the consumer drains between steps); `steps.md` lists target and achieved rate, errors,
p50/p95/p99 (and p95 per request type) for every step, and the capacity: the highest step that kept up (achieved at least
95% of the target, errors at most 1%, p99 at most `STEP_MAX_P99_MS`) with all checks passed. It stops after the first
step that did not keep up. A completed step can find the capacity limit and exit normally. If a step fails its
checks, cannot start, or is interrupted, the runner writes the available summary and returns a nonzero exit status.

## Formal runs on EC2: baseline version against final version

Before the runs:
1. Raise the stats read rate limit on **every** server, the same for both versions (all JMeter traffic comes from one laptop
   address, and the default is 50 requests/s per address per server): in `setenv.sh` add
   `export STATS_RATE_PER_SEC=100000 STATS_RATE_BURST=100000`,
   then restart Tomcat. A run with any 429 fails its checks.
2. In `bench.env`: the EC2 block (load balancer name, `PROFILE=aws`, `CHECK_VIA=ssh`, the SSH key and the database and
   consumer nodes), `APP_COMMIT` = the git commit deployed (the script refuses to run without it), and for 1,000 users
   `JMETER_HEAP="-Xms2g -Xmx2g"`.
3. For a test database that still needs its initial data, `bash run_mixed.sh load --reset -Jthreads=20 -Jrate=50 -Jduration=30 -Jwarmup=10`
   empties the swipe tables and loads the 500,000 starting swipes. For an already-loaded database use the smoke command above.

The same commands for both versions, from the same laptop and network:

```bash
bash run_mixed.sh spec_baseline -Jthreads=1000 -Jrate=333 -Jduration=300 -Jwarmup=60 -Jrampup=60
bash run_steps.sh steps --rates "250 500 1000 2000 4000" -Jthreads=500 -Jduration=180 -Jwarmup=60 -Jrampup=30
bash run_mixed.sh spec_stress -Jthreads=500 -Jrate=250 -Jduration=1800 -Jwarmup=60 -Jrampup=60
```

- `spec_baseline`: the assignment's 1,000 users, about 100,000 calls in 5 minutes. `steps`: the throughput comparison.
  `spec_stress`: 500 users for 30 minutes (about 450,000 calls).
- Order: three runs of the baseline version, three of the final, then one more of the baseline. If the last baseline run
  differs from the first three by more than the difference between the versions, the comparison does not count.
- Same everything except the version: the same `PROFILE` data, rates, durations, users, server settings, laptop, network
  (wired if possible), and no other load on the system.
- Send the whole result folders (zip `results/`); `run.json` says which version each one ran.

## What a failed check means

- **429**: the read limits are still the default on some server (see step 1 above).
- **starting data missing or different**: run once with `--reset` (it empties the database).
- **reads with wrong data**: a read returned 200 with an answer that does not match the starting data (the message
  names the skier or resort and the expected and actual values).
- **accepted swipe not in PostgreSQL**: the server answered 201 (queued) but the swipe was not stored when the consumer
  became idle. One known cause: the resort queues delete a message after 60 s (`x-message-ttl`, no dead-letter
  exchange), so if the consumer is down or far behind for more than 60 s, the oldest queued swipes are dropped silently
  (reproduced locally: 264 of 637 accepted swipes expired with the consumer down 75 s; none with it down 30 s).
- **JMeter run complete: INCOMPLETE**: see exit status 3 above; rerun it. Its other checks are not meaningful (a killed
  JMeter also loses its last unwritten results, so even the swipe count is off).
