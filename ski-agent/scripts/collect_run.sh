#!/usr/bin/env bash
# Copy the agent workers' metrics next to a JMeter result, then analyze the run.
#
#   scripts/collect_run.sh <run-dir> <agent-host> [<agent-host> ...]
#
# <run-dir> holds results.jtl (e.g. runs/healthy). Every jobs-*.jsonl and samples-*.jsonl of each host is copied in;
# analyze.py keeps only the jobs created during the JMeter load, so the workers need no restart between runs.
#
# Environment:
#   AGENT_SSH_USER      default ec2-user
#   AGENT_SSH_KEY       private key file (ssh -i); default: ssh's own
#   AGENT_METRICS_DIR   the workers' METRICS_DIR on the hosts; default ski-agent/logs (relative to the home folder)
#   PYTHON              default python3
set -euo pipefail

if [ $# -lt 2 ]; then
    echo "usage: $0 <run-dir> <agent-host> [<agent-host> ...]" >&2
    exit 2
fi
RUN_DIR=$1; shift
USER_NAME=${AGENT_SSH_USER:-ec2-user}
REMOTE_DIR=${AGENT_METRICS_DIR:-ski-agent/logs}
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=10)
if [ -n "${AGENT_SSH_KEY:-}" ]; then SSH_OPTS+=(-i "$AGENT_SSH_KEY"); fi

mkdir -p "$RUN_DIR"
for host in "$@"; do
    echo "copying metrics from $host:$REMOTE_DIR"
    scp -q "${SSH_OPTS[@]}" "$USER_NAME@$host:$REMOTE_DIR/jobs-*.jsonl" "$USER_NAME@$host:$REMOTE_DIR/samples-*.jsonl" \
        "$RUN_DIR/"
done

"${PYTHON:-python3}" "$(dirname "$0")/analyze.py" "$RUN_DIR"
