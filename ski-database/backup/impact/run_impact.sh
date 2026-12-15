#!/bin/bash
# How much does taking a backup slow the system down? One run of the JMeter mixed workload, with or without backups.
#
#   bash run_impact.sh nobackup_1 --no-backup --reset
#   bash run_impact.sh backup_1 --backup --reset --verify-restores
#
# The workload is ski-client/jmeter/run_mixed.sh with the settings in BENCH_ENV (rate, users, warm-up, length), the same
# for both kinds of run. --reset is passed on to run_mixed.sh (it EMPTIES the swipe tables and loads the starting data
# again, so every run starts from the same database); without it the data must already be there.
# --backup: the backup command starts at fixed seconds into the measured window (BACKUP_AT, default "60 120 180", after
# the warm-up); each start and end time goes into windows.json. A --no-backup run records the same seconds, so
# impact_report.py compares the same part of both kinds of run.
# Each backup is identified by the one new manifest that appears in the backup store (BACKUP_DEST of BACKUP_ENV) while it
# runs; this works for a backup that prints nothing, like the EC2 systemd job. The store is listed just before and just
# after each backup. The backup is not identified if either listing fails (an older backup could then look new), if no
# or two new manifests appear (the timer fired as well: stop it during the test), or if the new manifest's name (its
# start time, UTC) is not within the backup's run, allowing CLOCK_SKEW_S between this machine and the database node.
# The store must be listable before the run starts.
# --verify-restores: after JMeter has finished, restore every backup of the run into a fresh database
# (../pg_restore_verify.sh; its reports go into the run folder).
# The backup check passes only if every scheduled backup was taken and succeeded, was identified, and (with
# --verify-restores) restored and passed its checks; windows.json records the result and every problem.
#
# Settings (environment):
#   BENCH_ENV       the JMeter settings file (default: bench.env of the JMeter tests)
#   JMETER_DIR      folder of run_mixed.sh (default: ski-client/jmeter of this repository)
#   BACKUP_ENV      the backup settings (see ../backup.env.example), for the default BACKUP_CMD and --verify-restores
#   BACKUP_CMD      the command that takes one backup and returns when it is done (default: bash ../pg_backup.sh).
#                   It runs after BENCH_ENV is read, so its variables can be used, e.g. on EC2 (backup on the database
#                   node, the node's systemd service):
#                   BACKUP_CMD='ssh -i "$SSH_KEY" ec2-user@"$DB_NODE" sudo systemctl start ski-backup.service'
#   BACKUP_AT       seconds into the measured window (default "60 120 180")
#   RESTORE_CMD     the restore check, given the backup's name (default: bash ../pg_restore_verify.sh)
#   CLOCK_SKEW_S    the clock difference allowed when matching a backup's start time to its run (default 30 s; keep it
#                   below the gap between backups)
#   IMPACT_RESULTS  where run folders go (default: ./impact-results)
# Results: IMPACT_RESULTS/<label>_<UTC time>/  windows.json, runner.out, backup_<n>.log, store_listing.log (errors of
# the store listings), jmeter/ (run_mixed.sh's folder), restores/ (with --verify-restores).
# Exit status: 2 if it could not start (settings, or the backup store cannot be listed), run_mixed.sh's if that failed,
# else 1 if the backup check failed.
# Regression test of the backup check: bash test_run_impact.sh
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
die() { echo "ERROR: $*" >&2; exit 2; }
say() { echo "[$(date +%H:%M:%S)] $*"; }
now_ms() { python3 -c 'import time; print(int(time.time() * 1000))'; }
sleep_until_ms() { python3 -c 'import sys, time; time.sleep(max(0.0, (int(sys.argv[1]) - time.time() * 1000) / 1000))' "$1"; }

LABEL="${1:-}"; shift || true
[ -n "$LABEL" ] && [ "${LABEL#-}" = "$LABEL" ] || die "usage: bash run_impact.sh <label> --backup|--no-backup [--reset] [--verify-restores]"
MODE=""; RESET=(); VERIFY=no
while [ $# -gt 0 ]; do
  case "$1" in
    --backup) MODE=backup ;;
    --no-backup) MODE=nobackup ;;
    --reset) RESET=(--reset) ;;
    --verify-restores) VERIFY=yes ;;
    *) die "unknown argument: $1" ;;
  esac
  shift
done
[ -n "$MODE" ] || die "say --backup or --no-backup"

JMETER_DIR="${JMETER_DIR:-$REPO/ski-client/jmeter}"
[ -f "$JMETER_DIR/run_mixed.sh" ] || die "no $JMETER_DIR/run_mixed.sh: set JMETER_DIR to the folder of the JMeter tests"
export BENCH_ENV="${BENCH_ENV:-$JMETER_DIR/bench.env}"
[ -f "$BENCH_ENV" ] || die "no JMeter settings file $BENCH_ENV: set BENCH_ENV"
# shellcheck disable=SC1090
source "$BENCH_ENV"
WARMUP="${WARMUP:-10}"; DURATION="${DURATION:-60}"
BACKUP_AT="${BACKUP_AT:-60 120 180}"
for s in $BACKUP_AT; do
  [ "$s" -ge 0 ] 2> /dev/null && [ "$s" -lt "$DURATION" ] || die "BACKUP_AT: $s is not a second inside the ${DURATION}s measured window"
done
BACKUP_CMD="${BACKUP_CMD:-bash \"$HERE/../pg_backup.sh\"}"
RESTORE_CMD="${RESTORE_CMD:-bash \"$HERE/../pg_restore_verify.sh\"}"
BACKUP_DIR="$(cd "$HERE/.." && pwd)"

CLOCK_SKEW_S="${CLOCK_SKEW_S:-30}"
[ "$CLOCK_SKEW_S" -ge 0 ] 2> /dev/null || die "CLOCK_SKEW_S must be a whole number of seconds"

# the complete backups in the backup store, one manifest name per line, sorted; exit status non-zero if the store could
# not be listed (an empty store lists nothing and succeeds). Error messages go to stderr.
manifests() {
  ( HERE="$BACKUP_DIR"; source "$BACKUP_DIR/backup_lib.sh"; load_env > /dev/null; list_manifests )
}
STORE=no
( HERE="$BACKUP_DIR"; source "$BACKUP_DIR/backup_lib.sh"; load_env; : "${BACKUP_DEST:?}" ) > /dev/null 2>&1 && STORE=yes
if [ "$MODE" = backup ] && [ "$VERIFY" = yes ] && [ "$STORE" = no ]; then
  die "--verify-restores needs the backup settings (BACKUP_ENV) with BACKUP_DEST, the store each backup is identified in"
fi
if [ "$MODE" = backup ] && [ "$STORE" = yes ]; then
  ERR=$(manifests 2>&1 > /dev/null) ||
    die "cannot list the backup store (BACKUP_DEST in ${BACKUP_ENV:-the backup settings}): ${ERR:-no message}"
fi

OUT="${IMPACT_RESULTS:-./impact-results}/${LABEL}_$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$OUT" && OUT="$(cd "$OUT" && pwd)" || die "cannot create $OUT"
say "run $LABEL ($MODE) -> $OUT"

RUNNER=""
interrupted() {
  trap - INT TERM
  say "interrupted: stopping the JMeter run"
  [ -n "$RUNNER" ] && kill -TERM "$RUNNER" 2> /dev/null && wait "$RUNNER"
  exit 3
}
trap interrupted INT TERM

# ---- the workload (in the background, so the backups can start at fixed times)
bash "$JMETER_DIR/run_mixed.sh" "$LABEL" ${RESET[@]+"${RESET[@]}"} --out "$OUT/jmeter" > "$OUT/runner.out" 2>&1 &
RUNNER=$!

# the measured window starts WARMUP seconds after JMeter starts the mixed run ("Running test (<epoch ms>)" in its log)
JM_START=""
while kill -0 "$RUNNER" 2> /dev/null; do
  JM_START=$(grep -o 'Running test ([0-9]*' "$OUT/jmeter/jmeter.log" 2> /dev/null | grep -o '[0-9]*$' | head -1)
  [ -n "$JM_START" ] && break
  sleep 0.2
done
[ -n "$JM_START" ] || { wait "$RUNNER"; rc=$?; tail -5 "$OUT/runner.out"; die "run_mixed.sh ended (exit $rc) before the mixed run started"; }
MEASURE_START=$((JM_START + WARMUP * 1000))
say "JMeter started; measured window from +${WARMUP}s for ${DURATION}s; backups at +$(echo $BACKUP_AT | tr ' ' ',')s of it ($MODE)"

BACKUPS="[]"; n=0; PROBLEMS=(); SCHEDULED=0; TAKEN=0; IDENTIFIED=0; RESTORED=0
problem() { PROBLEMS+=("$*"); say "PROBLEM: $*"; }
if [ "$MODE" = backup ]; then
  SCHEDULED=$(echo $BACKUP_AT | wc -w | tr -d ' ')
  for s in $BACKUP_AT; do
    n=$((n + 1))
    SEEN=""; SEEN_OK=no
    if [ "$STORE" = yes ]; then
      SEEN=$(manifests 2>> "$OUT/store_listing.log") && SEEN_OK=yes
      [ "$SEEN_OK" = yes ] || echo "[$(date -u +%H:%M:%S)] the listing before backup $n failed" >> "$OUT/store_listing.log"
    fi
    sleep_until_ms $((MEASURE_START + s * 1000))
    kill -0 "$RUNNER" 2> /dev/null || { say "the JMeter run ended early: backup $n (at +${s}s) and any later ones not taken"; break; }
    T0=$(now_ms)
    ( eval "$BACKUP_CMD" ) > "$OUT/backup_$n.log" 2>&1
    rc=$?
    T1=$(now_ms)
    TAKEN=$((TAKEN + 1))
    # which backup is it: the one new manifest in the store (the name in its own output, if any, must agree)
    OWN=$(grep -o 'backup ski_[0-9TZ]* done' "$OUT/backup_$n.log" | awk '{print $2}' | tail -1)
    NAME=""; WHY=""
    if [ "$STORE" = yes ]; then
      if [ "$SEEN_OK" != yes ]; then
        # without the list from before, every older backup would look new
        WHY="the store could not be listed just before it (store_listing.log), so a new backup cannot be told from an older one"
      elif ! AFTER=$(manifests 2>> "$OUT/store_listing.log"); then
        echo "[$(date -u +%H:%M:%S)] the listing after backup $n failed" >> "$OUT/store_listing.log"
        WHY="the store could not be listed just after it (store_listing.log)"
      else
        NEW=$(comm -13 <(echo "$SEEN") <(echo "$AFTER") | sed 's/\.manifest\.json$//' | grep . )
        case $(echo "$NEW" | grep -c .) in
          1) NAME=$NEW ;;
          0) WHY="no new backup appeared in the store" ;;
          *) WHY="$(echo "$NEW" | grep -c .) new backups appeared in the store at once ($(echo $NEW)); is the timer running?" ;;
        esac
      fi
      if [ -n "$NAME" ] && [ -n "$OWN" ] && [ "$OWN" != "$NAME" ]; then
        WHY="its output names $OWN but the store got $NAME"; NAME=""
      fi
    else
      NAME=$OWN; [ -n "$NAME" ] || WHY="no backup name in its output and no backup store to look in (BACKUP_ENV)"
    fi
    # and it must have started while this backup command ran (pg_backup.sh names a backup by its start time, UTC)
    if [ -n "$NAME" ]; then
      STALE=$(python3 -c '
import calendar, sys, time
name, t0, t1, tol = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
try:
    start = calendar.timegm(time.strptime(name, "ski_%Y%m%dT%H%M%SZ")) * 1000
except ValueError:
    print("its name %s carries no start time" % name); sys.exit()
if not t0 - (tol + 1) * 1000 <= start <= t1 + tol * 1000:   # + 1 s: the name is rounded down to the second
    hms = lambda ms: time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(ms / 1000))
    print("%s is not from this backup: it started at %s UTC, this backup ran from %s to %s UTC (allowing %d s of clock difference)"
          % (name, hms(start), hms(t0), hms(t1), tol))' "$NAME" "$T0" "$T1" "$CLOCK_SKEW_S")
      [ -z "$STALE" ] || { WHY=$STALE; NAME=""; }
    fi
    if [ $rc != 0 ]; then
      problem "backup $n (at +${s}s) failed with exit $rc (backup_$n.log)"
    elif [ -z "$NAME" ]; then
      problem "backup $n (at +${s}s) not identified: $WHY"
    else
      IDENTIFIED=$((IDENTIFIED + 1))
    fi
    say "backup $n at +${s}s: exit $rc, $(python3 -c 'import sys; print("%.1f" % ((int(sys.argv[2]) - int(sys.argv[1])) / 1000))' "$T0" "$T1") s ${NAME:+($NAME)}"
    BACKUPS=$(python3 -c 'import json, sys
b = json.loads(sys.argv[1]); b.append({"n": int(sys.argv[2]), "at_s": int(sys.argv[3]), "start_ms": int(sys.argv[4]),
    "end_ms": int(sys.argv[5]), "exit": int(sys.argv[6]), "name": sys.argv[7] or None, "not_identified_because": sys.argv[8] or None})
print(json.dumps(b))' "$BACKUPS" "$n" "$s" "$T0" "$T1" "$rc" "$NAME" "$WHY")
  done
  [ "$TAKEN" = "$SCHEDULED" ] || problem "only $TAKEN of the $SCHEDULED scheduled backups were taken"
fi

wait "$RUNNER"; RC=$?
RUNNER=""
sed -n '/^# Checks/,$p' "$OUT/runner.out" | grep -E '^# Checks|^\| [A-Za-z]' | grep -v '^| check'
say "run_mixed.sh exit $RC"

# ---- restore every identified backup of the run into a fresh database (after the measured run, so it does not disturb it)
RESTORES="[]"
if [ "$VERIFY" = yes ] && [ "$MODE" = backup ]; then
  mkdir -p "$OUT/restores"
  for name in $(python3 -c 'import json, sys; print(" ".join(b["name"] for b in json.loads(sys.argv[1]) if b["name"] and b["exit"] == 0))' "$BACKUPS"); do
    ( eval "$RESTORE_CMD \"\$name\"" ) > "$OUT/restores/$name.log" 2>&1
    rc=$?
    if [ $rc = 0 ]; then RESTORED=$((RESTORED + 1)); else problem "restore check of $name failed with exit $rc (restores/$name.log)"; fi
    # the report folder is under the RESULTS_DIR of the backup settings: keep a copy with the run
    dir=$(grep -o -- '-> /.*' "$OUT/restores/$name.log" | head -1 | cut -c4-)
    [ -n "$dir" ] && [ -d "$dir" ] && cp -R "$dir" "$OUT/restores/"
    rec=$(grep -o 'recovery time (fetch + start + restore) [0-9.]*s' "$OUT/restores/$name.log" | grep -o '[0-9.]*s$')
    say "restore check of $name: $([ $rc = 0 ] && echo PASS || echo FAIL), recovery ${rec:-?}"
    RESTORES=$(python3 -c 'import json, sys; r = json.loads(sys.argv[1]); r.append({"backup": sys.argv[2], "exit": int(sys.argv[3])}); print(json.dumps(r))' \
      "$RESTORES" "$name" "$rc")
  done
  [ "$RESTORED" = "$SCHEDULED" ] || problem "only $RESTORED of the $SCHEDULED scheduled backups were restored and passed their checks"
fi

# ---- the backup check: every scheduled backup taken, succeeded, identified, and (with --verify-restores) restored
CHECK=null
if [ "$MODE" = backup ]; then
  VERDICT=$([ ${#PROBLEMS[@]} = 0 ] && echo PASS || echo FAIL)
  CHECK=$(python3 -c 'import json, sys
a = sys.argv
print(json.dumps({"verdict": a[1], "scheduled": int(a[2]), "taken": int(a[3]), "identified": int(a[4]),
                  "restored_and_passed": int(a[5]) if a[6] == "yes" else None, "problems": a[7:]}))' \
    "$VERDICT" "$SCHEDULED" "$TAKEN" "$IDENTIFIED" "$RESTORED" "$VERIFY" ${PROBLEMS[@]+"${PROBLEMS[@]}"})
  if [ "$VERDICT" = PASS ]; then
    say "backup check: PASS ($SCHEDULED of $SCHEDULED scheduled backups taken and identified$([ "$VERIFY" = yes ] && echo ", restored and checked"))"
  else
    say "backup check: FAIL (${#PROBLEMS[@]} problems, listed above and in windows.json)"
  fi
fi

LABEL="$LABEL" MODE="$MODE" JM_START="$JM_START" MEASURE_START="$MEASURE_START" WARMUP="$WARMUP" DURATION="$DURATION" \
BACKUP_AT="$BACKUP_AT" BACKUP_CMD="$BACKUP_CMD" BACKUPS="$BACKUPS" RESTORES="$RESTORES" CHECK="$CHECK" RC="$RC" python3 -c '
import json, os, sys
e = os.environ
json.dump({"label": e["LABEL"], "with_backup": e["MODE"] == "backup", "jmeter_start_ms": int(e["JM_START"]),
           "measure_start_ms": int(e["MEASURE_START"]), "warmup_s": int(e["WARMUP"]), "duration_s": int(e["DURATION"]),
           "backup_at_s": [int(s) for s in e["BACKUP_AT"].split()], "backup_cmd": e["BACKUP_CMD"],
           "backups": json.loads(e["BACKUPS"]), "restores": json.loads(e["RESTORES"]), "backup_check": json.loads(e["CHECK"]),
           "run_mixed_exit": int(e["RC"]), "bench_env": e["BENCH_ENV"]}, open(sys.argv[1], "w"), indent=2)' "$OUT/windows.json"
say "saved $OUT"
[ $RC = 0 ] || exit $RC
[ ${#PROBLEMS[@]} = 0 ]
