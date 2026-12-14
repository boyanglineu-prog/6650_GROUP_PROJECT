#!/bin/bash
# Regression test for the backup check of run_impact.sh --backup --verify-restores (about 45 s; no JMeter, Docker or
# database needed):
#
#   bash test_run_impact.sh
#
# Stand-ins: run_mixed.sh only prints JMeter's start line and waits; each backup writes (or fails to write) its
# manifest into a folder that plays the backup store and prints nothing, like the EC2 systemd job; the restore check
# passes or fails on demand. The run must pass only if every scheduled backup was taken, identified (exactly one new
# manifest in the store) and restored.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d "${TMPDIR:-/tmp}/run_impact_test.XXXXXX")
trap 'rm -rf "$T"' EXIT

mkdir -p "$T/jmeter"
cat > "$T/jmeter/run_mixed.sh" << 'EOF'
# stand-in for run_mixed.sh: JMeter's start line, then FAKE_RUN_S seconds, then exit FAKE_RUN_EXIT
out=""
while [ $# -gt 0 ]; do [ "$1" = --out ] && out=$2; shift; done
mkdir -p "$out"
echo "INFO o.a.j.JMeter: Running test ($(python3 -c 'import time; print(int(time.time() * 1000))'))" > "$out/jmeter.log"
python3 -c 'import sys, time; time.sleep(float(sys.argv[1]))' "${FAKE_RUN_S:-6}"
echo "# Checks: PASS"
exit "${FAKE_RUN_EXIT:-0}"
EOF
printf 'WARMUP=1\nDURATION=4\n' > "$T/bench.env"

cat > "$T/backup.sh" << 'EOF'
# stand-in for one backup: backup.sh <case folder> <mode of call 1> <mode of call 2> ...; prints nothing
dir=$1; shift
n=$(( $(cat "$dir/calls" 2> /dev/null || echo 0) + 1 )); echo $n > "$dir/calls"
mode=$(echo "$@" | awk -v n=$n '{print $n}')
stamp=$(date -u +%Y%m%dT%H%M%SZ)
case "$mode" in
  ok)   echo dump > "$dir/store/ski_$stamp.dump"; echo '{}' > "$dir/store/ski_$stamp.manifest.json" ;;
  none) ;;                                                  # exit 0, but no backup stored
  two)  echo '{}' > "$dir/store/ski_$stamp.manifest.json"   # another backup (say, the timer's) at the same time
        echo '{}' > "$dir/store/ski_${stamp%Z}9Z.manifest.json" ;;
  fail) exit 1 ;;
esac
EOF

cat > "$T/restore.sh" << 'EOF'
# stand-in for pg_restore_verify.sh: restore.sh <case folder> <call that fails, 0 = none> <backup name>
dir=$1; fail=$2; name=$3
n=$(( $(cat "$dir/restores" 2> /dev/null || echo 0) + 1 )); echo $n > "$dir/restores"
[ -f "$dir/store/$name.manifest.json" ] || { echo "no backup $name in the store"; exit 1; }
[ "$n" = "$fail" ] && { echo "restore check of $name: FAIL"; exit 1; }
echo "restore check of $name: PASS"
EOF

PASSED=0; CASES=0
# run_case <name> <backup modes> <failing restore call> <run seconds> <want exit> <want identified> <want restored>
run_case() {
  local name=$1 modes=$2 fail=$3 secs=$4 want_rc=$5 want_id=$6 want_ok=$7 dir="$T/$1" rc got
  CASES=$((CASES + 1))
  mkdir -p "$dir/store"
  echo "BACKUP_DEST=file://$dir/store" > "$dir/backup.env"
  BENCH_ENV="$T/bench.env" JMETER_DIR="$T/jmeter" BACKUP_ENV="$dir/backup.env" IMPACT_RESULTS="$dir/results" \
    BACKUP_AT="1 3" BACKUP_CMD="bash $T/backup.sh $dir $modes" RESTORE_CMD="bash $T/restore.sh $dir $fail" \
    FAKE_RUN_S=$secs bash "$HERE/run_impact.sh" "$name" --backup --verify-restores > "$dir/out.txt" 2>&1
  rc=$?
  got=$(python3 - "$dir" << 'EOF'
import glob, json, os, sys
d = sys.argv[1]
w = glob.glob(os.path.join(d, "results", "*", "windows.json"))
if not w:
    print("- - no windows.json"); sys.exit()
w = json.load(open(w[0]))
ids = [b["name"] for b in w["backups"] if b.get("name")]
ok = [r["backup"] for r in w["restores"] if r["exit"] == 0]
stored = sorted(f[:-len(".manifest.json")] for f in os.listdir(os.path.join(d, "store")) if f.endswith(".manifest.json"))
# every identified name must be a backup in the store, and each restored one must have been identified
sane = all(i in stored for i in ids) and all(o in ids for o in ok) and len(set(ids)) == len(ids)
print(len(ids), len(ok), "names consistent" if sane else "NAMES WRONG: identified %s, restored %s, store %s" % (ids, ok, stored))
EOF
)
  read -r id ok note <<< "$got"
  if [ "$rc" = "$want_rc" ] && [ "$id" = "$want_id" ] && [ "$ok" = "$want_ok" ] && [ "$note" = "names consistent" ]; then
    PASSED=$((PASSED + 1)); echo "PASS  $name"
  else
    echo "FAIL  $name: exit $rc (want $want_rc), identified $id (want $want_id), restored $ok (want $want_ok), $note"
    sed 's/^/        /' "$dir/out.txt" | tail -6
  fi
}

#        case                 backups    failing   run  want  want        want
#                                        restore   s    exit  identified  restored
run_case every_backup_ok      "ok ok"    0         6    0     2           2
run_case no_manifest_stored   "ok none"  0         6    1     1           1
run_case two_new_manifests    "ok two"   0         6    1     1           1
run_case backup_command_fails "ok fail"  0         6    1     1           1
run_case restore_fails        "ok ok"    2         6    1     2           1
run_case run_ends_early       "ok ok"    0         3    1     1           1
echo "$PASSED of $CASES cases passed"
[ "$PASSED" = "$CASES" ]
