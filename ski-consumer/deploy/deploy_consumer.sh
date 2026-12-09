#!/bin/bash
# Uploads a new consumer jar, restarts the service and waits until it reports healthy.
#
# usage: ./deploy_consumer.sh <key.pem> <path/to/ski-consumer.jar> <consumer-ip>
# needs: the "ski-consumer" systemd service on the machine (see ski-consumer.service)

set -euo pipefail
KEY="${1:?usage: $0 <key.pem> <jar> <consumer-ip>}"
JAR="${2:?usage: $0 <key.pem> <jar> <consumer-ip>}"
IP="${3:?usage: $0 <key.pem> <jar> <consumer-ip>}"

scp -i "$KEY" -o StrictHostKeyChecking=accept-new "$JAR" "ec2-user@$IP:/tmp/ski-consumer.jar"
ssh -i "$KEY" -o StrictHostKeyChecking=accept-new "ec2-user@$IP" 'bash -s' <<'REMOTE'
set -e
sudo mkdir -p /opt/ski-consumer
sudo cp /tmp/ski-consumer.jar /opt/ski-consumer/ski-consumer.jar
sudo systemctl restart ski-consumer
for i in $(seq 1 60); do
  code=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8081/health || true)
  if [ "$code" = "200" ]; then echo "healthy after ${i}s"; exit 0; fi
  sleep 1
done
echo "NOT healthy after 60 s (the broker may be down, or the resort queues do not exist yet)"; exit 1
REMOTE
