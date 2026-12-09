#!/bin/bash
# Sends a GET to the ALB every 10 seconds and prints the HTTP status.
# usage: ./keepalive.sh      (Ctrl+C to stop)
# The address is ALB_DNS in load-tests/nodes.env (or ALB_DNS=<dns> ./keepalive.sh).

cd "$(dirname "$0")" || exit 1
_alb_from_env="${ALB_DNS:-}"
[ -f load-tests/nodes.env ] && source load-tests/nodes.env
ALB_DNS="${_alb_from_env:-${ALB_DNS:-}}"
[ -n "$ALB_DNS" ] || { echo "no load balancer address: put ALB_DNS=<dns name> in load-tests/nodes.env"; exit 1; }

URL="http://$ALB_DNS/ski-servlet/health"
echo "GET $URL every 10 s (Ctrl+C to stop)"

while true; do
  code=$(curl -s -o /dev/null -m 5 -w '%{http_code}' "$URL")
  echo "$(date '+%H:%M:%S') $code"
  sleep 10
done
