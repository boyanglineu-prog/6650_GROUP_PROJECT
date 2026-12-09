#!/bin/bash
# Rolling deploy of the ingest server WAR: one node at a time, and the next node only starts after the
# previous one answers /health, so the load balancer always has a healthy node.
#
# usage: ./deploy_tomcat.sh <key.pem> <path/to/ski-servlet.war> <node-ip> [<node-ip> ...]
# needs: Tomcat installed as the "tomcat" systemd service on each node (see tomcat.service)

set -euo pipefail
KEY="${1:?usage: $0 <key.pem> <war> <node-ip>...}"
WAR="${2:?usage: $0 <key.pem> <war> <node-ip>...}"
shift 2
[ "$#" -ge 1 ] || { echo "give at least one node ip"; exit 1; }

for IP in "$@"; do
  echo "== $IP"
  scp -i "$KEY" -o StrictHostKeyChecking=accept-new "$WAR" "ec2-user@$IP:/tmp/ski-servlet.war"
  ssh -i "$KEY" -o StrictHostKeyChecking=accept-new "ec2-user@$IP" 'bash -s' <<'REMOTE'
set -e
sudo systemctl stop tomcat
# the old deployment and Tomcat's compiled cache of it
sudo rm -rf /opt/tomcat9/webapps/ski-servlet* /opt/tomcat9/work/Catalina/localhost/ski-servlet*
sudo cp /tmp/ski-servlet.war /opt/tomcat9/webapps/ski-servlet.war
sudo systemctl start tomcat
for i in $(seq 1 90); do
  code=$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8080/ski-servlet/health || true)
  if [ "$code" = "200" ]; then echo "healthy after ${i}s"; exit 0; fi
  sleep 1
done
echo "NOT healthy after 90 s"; exit 1
REMOTE
done
echo "done"
