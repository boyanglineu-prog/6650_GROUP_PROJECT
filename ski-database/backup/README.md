# Scheduled PostgreSQL backups to S3, with a verified restore

Every 6 hours the database node takes a consistent `pg_dump` of the `ski` database and copies it to S3. A restore check,
run on another machine, restores a backup into a **fresh, empty** PostgreSQL and proves it is complete and correct, and
records how long recovery takes.

| file | what it does |
|---|---|
| `pg_backup.sh` | one backup: row counts and index/view names before, `pg_dump -Fc`, the same after, a manifest (size, SHA-256, times, counts), copy of the dump and then the manifest to `BACKUP_DEST`, size check, keeps the newest `KEEP_LOCAL` dumps |
| `pg_restore_verify.sh` | restore check: fetch a backup (the newest by default), check its SHA-256, start a fresh PostgreSQL, `pg_restore`, check it, time every step |
| `dbcheck.py` | the facts and checks: table counts and schema; skier stats and leaderboards computed with the server's own queries |
| `ski-backup.service`, `ski-backup.timer` | systemd: run `pg_backup.sh` at 00:00, 06:00, 12:00 and 18:00 UTC |
| `install_on_db_node.sh` | installs the above on the database node |
| `backup.env.example` | the settings (no passwords: the dump runs inside the container, S3 access comes from the instance role) |
| `impact/run_impact.sh` | one run of the JMeter mixed workload, with backups at fixed seconds or without; records when each backup ran |
| `impact/impact_report.py` | compares those runs: the seconds during the backups against the same seconds of the runs without |
| `local-measurements/` | results measured on a laptop (labelled as local; not AWS numbers) |

## What a backup is, and when it counts as complete

`pg_dump` takes one snapshot of the whole database when it starts and does not block the consumer's writes, so a backup
taken under load is consistent. The manifest is copied only after the dump is stored and its size checked, so **a
backup exists only if its manifest does**. Any failure exits with status 1, writes `FAILED during <step>` to
`/var/backups/ski/backups.log` and the journal, and leaves no manifest. `backups.log` also records each backup's start
and end, for marking backups on the JMeter timelines.

Data at risk: up to 6 hours (the schedule) plus the dump time; this is a logical dump, not point-in-time recovery.

## The restore check

```bash
bash pg_restore_verify.sh                          # the newest complete backup in BACKUP_DEST
bash pg_restore_verify.sh ski_20261213T081405Z     # a given backup
```

1. **fetch**: the dump and its manifest from `BACKUP_DEST`; the dump's SHA-256 must equal the manifest's.
2. **start**: a fresh PostgreSQL of the source major version. With Docker, `RESTORE_IMAGE=auto` selects
   `postgres:<major>` for plain PostgreSQL or `pgvector/pgvector:pg<major>` when the manifest lists the vector
   extension. Legacy manifests have no extension list and use the pgvector image. For other extensions, set a compatible
   image explicitly. If your existing settings pin `postgres:16`, change that line to `RESTORE_IMAGE=auto` before restoring
   an Agent database. Local mode uses the extensions installed alongside `RESTORE_PG_BIN`.
3. **restore**: `pg_restore -j 2 --exit-on-error`.
4. **verify** (`dbcheck.py`):
   - tables, indexes and materialized views in every application schema (including `concierge`), installed extensions,
     and populated materialized views. Older manifests only certify the `public` objects they recorded;
   - every table's row count between the manifest's counts before and after the dump (exactly equal when nothing was
     written during the dump);
   - the read day's total runs and vertical equal the test data's preload (`manifest.json` next to `requests.csv`):
     this covers every preloaded skier, while the stats check below covers the skiers the test asks about;
   - **skier stats and leaderboards**: computed in the restored database with the server's queries
     (`GET /skiers/{id}/stats`, `GET /resorts/{id}/leaderboard`), and compared with the JMeter test's expected answers
     (`EXPECTED_REQUESTS` = `ski-client/jmeter/data/<profile>/requests.csv`) and, with `COMPARE_SOURCE=yes`, with the
     live database. The test's reads use day 222, which its writes never touch, so this comparison is exact even for a
     backup taken during a JMeter run. Without either reference the report marks business comparisons SKIP.
     A default PASS covers the archive checksum, restore and manifest checks. Counts alone cannot detect a changed
     value that leaves a table the same size.

**Recovery time** = fetch + start + restore: from "the database is gone" to "a new database holds the data".
For a local regression check, run `bash test_restore_docker.sh` in this folder. It exercises simultaneous restores
and checks an Agent conversation and vector against the repository schemas. `bash test_s3_paths.sh` exercises the
AWS CLI against a temporary local S3 emulator.
The fresh database is removed afterwards (`KEEP_RESTORED=yes` keeps it). Results:
`RESULTS_DIR/<backup>_restore_<time>/restore_report.md` and `.json`. Exit status 0 only if everything passed.

## Local test (laptop stack, a folder instead of S3), 2026-12-13

PostgreSQL 17 on the laptop (`ski-client/jmeter/local/local_stack.sh`), `PG_MODE=local`, `RESTORE_MODE=local`,
`BACKUP_DEST=file://...`:

| database | dump | dump size | fresh DB start | restore | **recovery** | stats / leaderboards checked |
|---|---|---|---|---|---|---|
| 10,000 starting swipes, 85,166 rows | 0.2 s | 0.96 MB | 0.7 s | 0.2 s | **0.9 s** | 860 skiers, 10 boards: all equal |
| 500,000 starting swipes, 204 MB, 1,628,986 rows | 1.2 s | 16.5 MB | 0.8 s | 4.2 s | **5.0 s** | 22,876 skiers, 10 boards: all equal |
| the same, backup taken during a 200 requests/s JMeter run | 1.3 s | 16.6 MB | 0.8 s | 3.2 s | **4.0 s** | all equal; 69 rows were written during the dump and the counts fell inside the window |

The JMeter run during that backup passed all its checks (every accepted swipe stored, every read correct).
Shown to fail when they should: a copy with 4 changed bytes fails the SHA-256 check (exit 1); a restored copy with one
skier's runs changed and one index dropped fails the stats and schema checks.

**The container mode, as on EC2** (PostgreSQL 16.16 in Docker with the EC2 tuning, `PG_MODE=docker`,
`RESTORE_MODE=docker`; results in `local-measurements/2026-12-13_laptop/`, which are local measurements, not AWS ones):

| database | dump | dump size | fresh DB start | restore | **recovery** | checked |
|---|---|---|---|---|---|---|
| 500,000 starting swipes, 1,778,616 rows, idle | 1.5 s | 18.0 MB | 1.8 s | 1.4 s | **3.3 s** | 22,876 skiers, 10 boards, day totals: all equal |
| six backups taken during 1,000 requests/s JMeter runs | 1.5–1.7 s | 18.6–20.1 MB | 1.1–1.8 s | 1.4–3.4 s | **2.6–5.2 s** | all six PASS |

Not yet tested: S3 and the systemd timer (they need the AWS account).

Try it on a laptop with the local stack running:

```bash
cat > ~/skitrak-local/backup-local.env << EOF
PG_MODE=local
PG_BIN=/opt/homebrew/opt/postgresql@17/bin
PG_PORT=55432
BACKUP_DEST=file://$HOME/skitrak-local/fake-s3/ski-backups
LOCAL_DIR=$HOME/skitrak-local/backups
RESTORE_MODE=local
RESTORE_PG_BIN=/opt/homebrew/opt/postgresql@17/bin
RESTORE_PORT=55433
EXPECTED_REQUESTS=$HOME/Desktop/NEU_CSA/cs6650/Assignment_4/ski-client/jmeter/data/local/requests.csv
COMPARE_SOURCE=yes
RESULTS_DIR=$HOME/skitrak-local/restore-results
EOF
BACKUP_ENV=~/skitrak-local/backup-local.env bash pg_backup.sh
BACKUP_ENV=~/skitrak-local/backup-local.env bash pg_restore_verify.sh
```

The same with PostgreSQL 16 in Docker, as on EC2 (`local_stack.sh` is part of the JMeter tests, `ski-client/jmeter`):

```bash
bash ~/Desktop/NEU_CSA/cs6650/Assignment_4/ski-client/jmeter/local/local_stack.sh stop
LOCAL_PG=docker bash ~/Desktop/NEU_CSA/cs6650/Assignment_4/ski-client/jmeter/local/local_stack.sh start
cat > ~/skitrak-local/backup-pg16.env << EOF
PG_MODE=docker
PG_CONTAINER=skitrak-pg16
BACKUP_DEST=file://$HOME/skitrak-local/fake-s3/ski-backups-pg16
LOCAL_DIR=$HOME/skitrak-local/backups-pg16
RESTORE_MODE=docker
RESTORE_IMAGE=auto
EXPECTED_REQUESTS=$HOME/Desktop/NEU_CSA/cs6650/Assignment_4/ski-client/jmeter/data/aws/requests.csv
COMPARE_SOURCE=yes
RESULTS_DIR=$HOME/skitrak-local/restore-results-pg16
EOF
BACKUP_ENV=~/skitrak-local/backup-pg16.env bash pg_backup.sh
BACKUP_ENV=~/skitrak-local/backup-pg16.env bash pg_restore_verify.sh
```

Disk space: each restore check needs room for one more copy of the database (removed at the end), and PostgreSQL with
the EC2 tuning keeps up to 12 GB of write-ahead log. On 2026-12-13 a laptop with little free disk space filled up and Docker's
virtual machine stopped (`local-measurements/2026-12-13_laptop/impact/failed/NOTE.md`).

## How much does a backup slow the system down? (`impact/`)

The same JMeter workload, run alternately without and with backups; the requests sent while a backup ran are compared
with the same seconds of the runs without. With the local stack on PostgreSQL 16 in Docker and the backup settings
above, first a JMeter settings file for it: the `aws` test data (`python3 make_test_data.py --profile aws` in the JMeter
folder, once), the Docker database's port, 1,000 requests/s, and a 240 s measured window (it must last past the last
backup, at 180 s):

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4/ski-client/jmeter
sed -E -e 's/^LOCAL_PSQL=.*/LOCAL_PSQL="psql -h localhost -p 55434 -U ski -d ski"/' -e 's/^PROFILE=[a-z]+/PROFILE=aws/' \
  -e 's/^THREADS=[0-9]+/THREADS=50/' -e 's/^RATE=[0-9]+/RATE=1000/' -e 's/^WARMUP=[0-9]+/WARMUP=30/' \
  -e 's/^RAMPUP=[0-9]+/RAMPUP=10/' -e 's/^DURATION=[0-9]+/DURATION=240/' \
  -e 's/^PRELOAD_THREADS=[0-9]+/PRELOAD_THREADS=50/' -e 's/^PRELOAD_RATE=[0-9]+/PRELOAD_RATE=4000/' bench.env > ~/skitrak-local/bench-impact.env
```

Then, from this folder (`ski-database/backup`), two runs of each kind in turn (about 7 minutes each) and the comparison:

```bash
export BENCH_ENV=~/skitrak-local/bench-impact.env
export JMETER_DIR=~/Desktop/NEU_CSA/cs6650/Assignment_4/ski-client/jmeter
export BACKUP_ENV=~/skitrak-local/backup-pg16.env
export IMPACT_RESULTS=./impact-results
bash impact/run_impact.sh nobackup_1 --no-backup --reset
bash impact/run_impact.sh backup_1 --backup --reset --verify-restores
bash impact/run_impact.sh nobackup_2 --no-backup --reset
bash impact/run_impact.sh backup_2 --backup --reset --verify-restores
python3 impact/impact_report.py impact-results/*/ --out-md impact-results/impact.md --per-second-csv impact-results/per_second.csv
```

`--reset` empties the swipe tables and loads the same starting data before every run (leave it out on a database that
must keep its data). Backups start 60, 120 and 180 s into the measured window (`BACKUP_AT`).

On EC2 the backup runs on the database node: the JMeter settings file has `CHECK_VIA=ssh`, `SSH_KEY` and `DB_NODE`, and

```bash
export BACKUP_CMD='ssh -i "$SSH_KEY" ec2-user@"$DB_NODE" sudo systemctl start ski-backup.service'
```

makes each backup the node's own systemd job (it returns when the backup is done). The restore checks
(`--verify-restores`) then run on the laptop, from S3, with a `BACKUP_ENV` that has `RESTORE_MODE=docker`.

The systemd job prints nothing on the laptop, so `run_impact.sh` identifies each backup by the one new manifest that
appears in `BACKUP_DEST` while it runs (the laptop needs to list and read the bucket). It lists the store just before and
just after each backup, and the backup is not identified if:
- either listing fails: without the list from before, an older backup would look new (a failed listing is never taken
  for an empty store: `aws s3api list-objects-v2` exits 0 for an empty prefix and non-zero only on errors);
- no new manifest appears, or two do (stop the timer during the test);
- the new manifest's name, its start time in UTC, is outside the backup's run, allowing `CLOCK_SKEW_S` (30 s) of clock
  difference between the laptop and the database node.

The store must be listable before the run starts (exit 2 otherwise). A run with `--verify-restores` passes only if every
scheduled backup was taken and succeeded, was identified, restored and passed its checks; otherwise it exits 1 and
`windows.json` (`backup_check`) lists each problem; listing errors go to `store_listing.log`.
The impact report stops before pooling measurements if a supplied run failed its JMeter, backup or requested restore checks.
`bash impact/test_run_impact.sh` (about 80 s; no database or AWS account needed) checks this with stand-ins, including an
S3 bucket served from a folder by a stand-in `aws` command: a backup that stores nothing, two backups at once, a failed
backup, a failed restore, a run that ends before the last backup, a failed listing while an older backup is in the store
(S3 and folder), a new backup with an old start time, and a store that cannot be listed at the start.

**Local result** (`local-measurements/2026-12-13_laptop/RESULTS.md`): with 500,000 starting swipes, each backup took
2.2–2.8 s at 1,000 requests/s. Throughput, errors (none) and the swipe and read checks were the same with and without
backups, and latency during the backups showed no consistent difference: the leaderboard p99 was higher with backups in
one pair of runs and lower in the other.

## On EC2

1. An S3 bucket (block public access on, which is the default), and the database node's IAM role allowed to put, get
   and list objects in it. No access keys on the node.
2. On the database node, from this folder:
   `sudo bash install_on_db_node.sh`, then in `/etc/ski-backup.env` set `BACKUP_DEST=s3://` followed by the bucket and a
   prefix (for example `s3://skitrak-db-backups/ski`, with your bucket's name), and run `sudo bash install_on_db_node.sh` again
   to enable the timer.
3. One backup now, and its log:
   `sudo systemctl start ski-backup.service && journalctl -u ski-backup -n 20 --no-pager`
4. The restore check from another machine with the aws CLI and Docker: the same `backup.env` with `RESTORE_MODE=docker`
   and `RESTORE_IMAGE=auto`, then `bash pg_restore_verify.sh`.

**During JMeter runs** the timer must not fire (except in the backup-impact test):
`sudo systemctl stop ski-backup.timer` before, `sudo systemctl start ski-backup.timer` after;
`systemctl list-timers ski-backup.timer` shows the next run.
