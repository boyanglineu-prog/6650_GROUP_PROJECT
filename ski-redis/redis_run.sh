#!/bin/bash
# Starts Redis (the shared result cache of the ingest servers) in a container. Run once on the cache machine.
#
#   6379 = the Redis port (the ingest servers connect here; open it only to them)
#
# Needs Docker:  sudo dnf install -y docker && sudo systemctl enable --now docker && sudo usermod -aG docker ec2-user
#
# Settings, and why:
#   --requirepass            the servers must send the password (REDIS_PASSWORD in their setenv.sh)
#   --maxmemory 512mb        a hard limit, so the cache can never use the whole machine
#   --maxmemory-policy allkeys-lru   when full, the least recently used keys are removed (every key also has a TTL of 1 to 5 s or more)
#   --save "" --appendonly no        no snapshots and no log: it is only a cache, an empty Redis after a restart just means
#                                    the first requests read the database again
# --restart unless-stopped brings it back after a reboot (unless it was stopped by hand).

set -euo pipefail
PASSWORD="${1:?usage: $0 <password for Redis>}"

docker run -d --name redis --restart unless-stopped \
  -p 6379:6379 \
  redis:7 redis-server \
  --requirepass "$PASSWORD" \
  --maxmemory 512mb --maxmemory-policy allkeys-lru \
  --save "" --appendonly no

echo "started; check:  docker exec redis redis-cli -a '<password>' ping    (answers PONG)"
