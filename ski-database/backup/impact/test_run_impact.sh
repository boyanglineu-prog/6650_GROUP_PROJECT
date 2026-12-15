#!/bin/bash
# Regression test for the backup check of run_impact.sh --backup --verify-restores (about 80 s; no JMeter, Docker,
# database or AWS account needed):
#
#   bash test_run_impact.sh
#
# Stand-ins: run_mixed.sh only prints JMeter's start line and waits; each backup writes (or fails to write) its
# manifest into the backup store and prints nothing, like the EC2 systemd job; the restore check passes or fails on
# demand. The store is an S3 bucket served by a stand-in aws command from a folder (it can fail one listing, as on a
# network error, and exits like the real CLI), or a plain folder (file://). The run must pass only if every scheduled
# backup was taken, identified (exactly one new manifest, with a start time inside the backup's run) and restored.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
T=$(mktemp -d "${TMPDIR:-/tmp}/run_impact_test.XXXXXX")
trap 'chmod -R u+rwx "$T" 2> /dev/null; rm -rf "$T"' EXIT

mkdir -p "$T/jmeter" "$T/bin"
cat > "$T/jmeter/run_mixed.sh" << 'EOF'
# stand-in for run_mixed.sh: JMeter's start line, then FAKE_RUN_S seconds, then exit FAKE_RUN_EXIT.
# When the run starts it can make the next store listing fail (FAKE_ARM: touch this file; FAKE_LOCK: chmod 000 this folder).
out=""
while [ $# -gt 0 ]; do [ "$1" = --out ] && out=$2; shift; done
mkdir -p "$out"
[ -n "${FAKE_ARM:-}" ] && touch "$FAKE_ARM"
[ -n "${FAKE_LOCK:-}" ] && chmod 000 "$FAKE_LOCK"
echo "INFO o.a.j.JMeter: Running test ($(python3 -c 'import time; print(int(time.time() * 1000))'))" > "$out/jmeter.log"
python3 -c 'import sys, time; time.sleep(float(sys.argv[1]))' "${FAKE_RUN_S:-6}"
echo "# Checks: PASS"
exit "${FAKE_RUN_EXIT:-0}"
EOF
printf 'WARMUP=1\nDURATION=4\n' > "$T/bench.env"

cat > "$T/bin/aws" << 'EOF'
#!/bin/bash
# stand-in for the aws CLI over folders FAKE_S3_ROOT/<bucket>/<prefix>, for the two ways of listing a store:
#   aws s3 ls s3://bucket/prefix/     (exits 1 when it lists nothing, as the real CLI does)
#   aws s3api list-objects-v2 --bucket B --prefix P --delimiter / --query 'Contents[].Key' --output text   ("None" if empty)
# While the file FAKE_S3_FAIL_ONCE exists, the next call fails like a network error (exit 255) and removes it.
if [ -n "${FAKE_S3_FAIL_ONCE:-}" ] && [ -f "$FAKE_S3_FAIL_ONCE" ]; then
  rm -f "$FAKE_S3_FAIL_ONCE"; echo 'Could not connect to the endpoint URL: "https://s3.amazonaws.com/"' >&2; exit 255
fi
files_in() { [ -d "$1" ] && (cd "$1" && find . -maxdepth 1 -type f | sed 's#^\./##' | sort); }
case "${1:-} ${2:-}" in
  "s3 ls")
    rest=${3#s3://}; bucket=${rest%%/*}; prefix=${rest#"$bucket"}; prefix=${prefix#/}
    [ -d "$FAKE_S3_ROOT/$bucket" ] || { echo "An error occurred (NoSuchBucket)" >&2; exit 254; }
    out=$(files_in "$FAKE_S3_ROOT/$bucket/$prefix" | awk '{print "2026-12-14 00:00:00          1 " $0}')
    [ -n "$out" ] || exit 1
    echo "$out" ;;
  "s3api list-objects-v2")
    shift 2; bucket=""; prefix=""
    while [ $# -gt 0 ]; do case "$1" in --bucket) bucket=$2; shift ;; --prefix) prefix=$2; shift ;; esac; shift; done
    [ -d "$FAKE_S3_ROOT/$bucket" ] || { echo "An error occurred (NoSuchBucket)" >&2; exit 254; }
    keys=$(files_in "$FAKE_S3_ROOT/$bucket/$prefix" | sed "s#^#$prefix#" | paste -sd '\t' -)
    echo "${keys:-None}" ;;
  *) echo "stand-in aws: not supported: $*" >&2; exit 252 ;;
esac
EOF
chmod +x "$T/bin/aws"

cat > "$T/backup.sh" << 'EOF'
# stand-in for one backup: backup.sh <case folder> <store folder> <mode of call 1> <mode of call 2> ...; prints nothing
dir=$1; store=$2; shift 2
chmod 755 "$store" 2> /dev/null    # undo FAKE_LOCK: the store is readable again from the first backup on
n=$(( $(cat "$dir/calls" 2> /dev/null || echo 0) + 1 )); echo $n > "$dir/calls"
mode=$(echo "$@" | awk -v n=$n '{print $n}')
stamp=$(date -u +%Y%m%dT%H%M%SZ)
case "$mode" in
  ok)    echo dump > "$store/ski_$stamp.dump"; echo '{}' > "$store/ski_$stamp.manifest.json" ;;
  none)  ;;                                                  # exit 0, but no backup stored
  two)   echo '{}' > "$store/ski_$stamp.manifest.json"       # another backup (say, the timer's) at the same time
         echo '{}' > "$store/ski_${stamp%Z}9Z.manifest.json" ;;
  stale) echo '{}' > "$store/ski_20260101T000000Z.manifest.json" ;;   # a new object, but with an old start time
  fail)  exit 1 ;;
esac
EOF

cat > "$T/restore.sh" << 'EOF'
# stand-in for pg_restore_verify.sh: restore.sh <case folder> <store folder> <call that fails, 0 = none> <backup name>
dir=$1; store=$2; fail=$3; name=$4
n=$(( $(cat "$dir/restores" 2> /dev/null || echo 0) + 1 )); echo $n > "$dir/restores"
[ -f "$store/$name.manifest.json" ] || { echo "no backup $name in the store"; exit 1; }
[ "$n" = "$fail" ] && { echo "restore check of $name: FAIL"; exit 1; }
echo "restore check of $name: PASS"
EOF

PASSED=0; CASES=0
# run_case <name> <backup modes> <failing restore call> <run seconds> <want exit> <want identified> <want restored> [options]
# options: folder (file:// store instead of S3), seed_old (an older backup is already in the store), fail_first_listing
# (the store's first listing after the run starts fails), fail_listing_at_start (its first listing of all fails).
# want identified/restored "-": the run must stop before it starts (no windows.json).
run_case() {
  local name=$1 modes=$2 fail=$3 secs=$4 want_rc=$5 want_id=$6 want_ok=$7 opts=" ${8:-} " dir="$T/$1" rc got
  local store dest arm="" lock=""
  CASES=$((CASES + 1))
  mkdir -p "$dir"
  if [[ $opts == *" folder "* ]]; then
    store="$dir/store"; dest="file://$store"
  else
    store="$dir/s3/test-bucket/ski"; dest="s3://test-bucket/ski"
  fi
  mkdir -p "$store"
  if [[ $opts == *" seed_old "* ]]; then
    echo dump > "$store/ski_20261201T060000Z.dump"; echo '{}' > "$store/ski_20261201T060000Z.manifest.json"
  fi
  [[ $opts == *" fail_listing_at_start "* ]] && touch "$dir/fail_once"
  if [[ $opts == *" fail_first_listing "* ]]; then
    if [[ $opts == *" folder "* ]]; then lock=$store; else arm="$dir/fail_once"; fi
  fi
  echo "BACKUP_DEST=$dest" > "$dir/backup.env"
  PATH="$T/bin:$PATH" FAKE_S3_ROOT="$dir/s3" FAKE_S3_FAIL_ONCE="$dir/fail_once" FAKE_ARM="$arm" FAKE_LOCK="$lock" \
    BENCH_ENV="$T/bench.env" JMETER_DIR="$T/jmeter" BACKUP_ENV="$dir/backup.env" IMPACT_RESULTS="$dir/results" \
    BACKUP_AT="1 3" BACKUP_CMD="bash $T/backup.sh $dir $store $modes" RESTORE_CMD="bash $T/restore.sh $dir $store $fail" \
    FAKE_RUN_S=$secs bash "$HERE/run_impact.sh" "$name" --backup --verify-restores > "$dir/out.txt" 2>&1
  rc=$?
  chmod 755 "$store" 2> /dev/null
  got=$(python3 - "$dir" "$store" << 'EOF'
import glob, json, os, sys
d, store = sys.argv[1], sys.argv[2]
w = glob.glob(os.path.join(d, "results", "*", "windows.json"))
if not w:
    print("- - no-run"); sys.exit()
w = json.load(open(w[0]))
ids = [b["name"] for b in w["backups"] if b.get("name")]
ok = [r["backup"] for r in w["restores"] if r["exit"] == 0]
stored = sorted(f[:-len(".manifest.json")] for f in os.listdir(store) if f.endswith(".manifest.json"))
# every identified name must be a backup in the store, and each restored one must have been identified
sane = all(i in stored for i in ids) and all(o in ids for o in ok) and len(set(ids)) == len(ids)
print(len(ids), len(ok), "names-consistent" if sane else "NAMES-WRONG:identified=%s,restored=%s" % (ids, ok))
EOF
)
  read -r id ok note <<< "$got"
  local want_note="names-consistent"; [ "$want_id" = - ] && want_note="no-run"
  if [ "$rc" = "$want_rc" ] && [ "$id" = "$want_id" ] && [ "$ok" = "$want_ok" ] && [ "$note" = "$want_note" ]; then
    PASSED=$((PASSED + 1)); echo "PASS  $name"
  else
    echo "FAIL  $name: exit $rc (want $want_rc), identified $id (want $want_id), restored $ok (want $want_ok), $note"
    sed 's/^/        /' "$dir/out.txt" | grep -E "PROBLEM|ERROR|backup [0-9] at|backup check" | head -8
  fi
}

#        case                           backups     failing   run  want  want        want      options
#                                                   restore   s    exit  identified  restored
run_case every_backup_ok                "ok ok"     0         6    0     2           2
run_case every_backup_ok_folder_store   "ok ok"     0         6    0     2           2         "folder"
run_case no_manifest_stored             "ok none"   0         6    1     1           1
run_case two_new_manifests              "ok two"    0         6    1     1           1
run_case backup_command_fails           "ok fail"   0         6    1     1           1
run_case restore_fails                  "ok ok"     2         6    1     2           1
run_case run_ends_early                 "ok ok"     0         3    1     1           1
# an older backup is in the store, the listing before backup 1 fails, and backup 1 stores nothing: the older backup
# must not be taken for backup 1
run_case old_backup_s3_listing_fails    "none ok"   0         6    1     1           1         "seed_old fail_first_listing"
run_case old_backup_folder_unreadable   "none ok"   0         6    1     1           1         "seed_old fail_first_listing folder"
run_case manifest_with_old_start_time   "ok stale"  0         6    1     1           1         "seed_old"
run_case store_unlistable_at_start      "ok ok"     0         6    2     -           -         "fail_listing_at_start"
echo "$PASSED of $CASES cases passed"
[ "$PASSED" = "$CASES" ]
