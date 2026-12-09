#!/bin/bash
# Backup and restore test, run on the database node (docker container "pg"). Result on 13.3M swipes (2026-11-18):
#   pg_dump 53.8 s (312 MB, custom format), pg_restore -j 2 into a scratch database 2 min 2 s, counts identical.
# Backup policy proposed in the design document: nightly pg_dump copied to S3 (plus WAL archiving for point-in-time recovery, not built).
set -euo pipefail
COUNTS="SELECT 'swipe_second', SUM(swipes) FROM swipe_second; SELECT 'processed_event', COUNT(*) FROM processed_event; SELECT 'skier_day', COUNT(*) FROM skier_day;"

echo "--- source counts"
docker exec pg psql -U ski -d ski -At -c "$COUNTS"
time docker exec pg pg_dump -U ski -d ski -Fc -f /tmp/ski.dump
docker exec pg ls -lh /tmp/ski.dump

docker exec pg psql -U ski -d postgres -c "CREATE DATABASE ski_restore"
time docker exec pg pg_restore -U ski -d ski_restore -j 2 /tmp/ski.dump
echo "--- restored counts (must match the source)"
docker exec pg psql -U ski -d ski_restore -At -c "$COUNTS"

docker exec pg psql -U ski -d postgres -c "DROP DATABASE ski_restore"
docker exec pg rm /tmp/ski.dump
