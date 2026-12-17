#!/bin/bash
# Deploys the mock LLM to the model node as a systemd service (starts at boot, restarts on failure).
#
# usage (from this folder, on your laptop): bash deploy/deploy_model.sh <key.pem> <node-public-ip> [env-file] [bind-address]
#   env-file      optional: a copy of deploy/mock-llm.env.example with the MOCK_LLM_* knobs you want (installed as /etc/mock-llm.env); "" = none
#   bind-address  optional, default 0.0.0.0 (a node of its own, port 9000 open to the agent). Use 127.0.0.1 when the model runs on the
#                 agent node itself (the agent then calls http://127.0.0.1:9000 and nothing else can reach the model)
# needs: Amazon Linux 2023 (python3 3.9 or newer), SSH access as ec2-user, port 9000 open to the agent node only.
# Safe to run again: it replaces the code and restarts the service.

set -euo pipefail
KEY="${1:?usage: $0 <key.pem> <model-node-public-ip> [env-file]}"
IP="${2:?usage: $0 <key.pem> <model-node-public-ip> [env-file]}"
ENVFILE="${3:-}"
BIND="${4:-0.0.0.0}"
case "$BIND" in *[!0-9.]*|"") echo "bind-address must be an IPv4 address"; exit 1;; esac
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SSH="ssh -i $KEY -o StrictHostKeyChecking=accept-new -o ConnectTimeout=10 ec2-user@$IP"

echo "== copy the code to $IP:/opt/mock-llm"
$SSH 'sudo mkdir -p /opt/mock-llm && sudo chown ec2-user:ec2-user /opt/mock-llm'
scp -i "$KEY" -o StrictHostKeyChecking=accept-new "$HERE/mock_llm.py" "$HERE/requirements.txt" "ec2-user@$IP:/opt/mock-llm/"
scp -i "$KEY" -o StrictHostKeyChecking=accept-new "$HERE/deploy/mock-llm.service" "ec2-user@$IP:/tmp/mock-llm.service"
if [ -n "$ENVFILE" ]; then scp -i "$KEY" -o StrictHostKeyChecking=accept-new "$ENVFILE" "ec2-user@$IP:/tmp/mock-llm.env"; fi

echo "== install the packages and the service"
$SSH "BIND=$BIND bash -s" <<'REMOTE'
set -e
cd /opt/mock-llm
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
sudo cp /tmp/mock-llm.service /etc/systemd/system/mock-llm.service
sudo sed -i "s/-b 0.0.0.0:9000/-b $BIND:9000/" /etc/systemd/system/mock-llm.service
if [ -f /tmp/mock-llm.env ]; then sudo cp /tmp/mock-llm.env /etc/mock-llm.env; fi
sudo systemctl daemon-reload
sudo systemctl enable mock-llm > /dev/null 2>&1
sudo systemctl restart mock-llm
for i in $(seq 1 30); do
  if [ "$(curl -s -o /dev/null -w '%{http_code}' localhost:9000/health || true)" = "200" ]; then echo "healthy after ${i}s"; break; fi
  sleep 1
done
echo "service: $(systemctl is-active mock-llm), enabled: $(systemctl is-enabled mock-llm), listening: $(ss -ltn | awk '$4 ~ /:9000$/ {print $4}')"
curl -s localhost:9000/health; echo
REMOTE
echo "done. One call (about 1 s): curl -s localhost:9000/v1/chat/completions -H 'Content-Type: application/json' -d '{\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}]}'"
