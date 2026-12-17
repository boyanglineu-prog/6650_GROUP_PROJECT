#!/bin/bash
# Sets up PostgreSQL 16 in a container on the database node (RDS was blocked by the lab policy, so it is self-hosted).
#   sudo dnf install -y docker && sudo systemctl enable --now docker && sudo usermod -aG docker ec2-user   (log in again)
#   bash setup_postgres.sh '<password for the ski user>' [tuning file]
# The tuning file is postgresql_tuning.sql (8 GB node, t3.large) by default; for a 4 GB node (t3.medium) give postgresql_tuning_4gb.sql.
# Port 5432 must be open in the security group to the consumer and the ingest nodes (same security group is enough).
# The consumer creates the tables and views itself at startup; schema.sql / views.sql are the reference copies.
set -euo pipefail
PASSWORD="${1:?usage: $0 <password for the ski user> [tuning file]}"
TUNING="${2:-$(dirname "$0")/postgresql_tuning.sql}"

docker run -d --name pg --restart unless-stopped \
  -e POSTGRES_USER=ski -e POSTGRES_PASSWORD="$PASSWORD" -e POSTGRES_DB=ski \
  -p 5432:5432 -v pgdata:/var/lib/postgresql/data --shm-size=512m \
  pgvector/pgvector:pg16
sleep 8
docker exec -i pg psql -U ski -d ski < "$TUNING"
docker restart pg
# image: pgvector/pgvector:pg16 is the official postgres:16 plus the pgvector extension (the agent needs it); the data volume is compatible
# --shm-size: Docker's default /dev/shm is 64 MB, too small for parallel queries on a node with a large shared_buffers
echo "ready. check: docker exec pg psql -U ski -d ski -Atc \"SHOW shared_buffers\""
