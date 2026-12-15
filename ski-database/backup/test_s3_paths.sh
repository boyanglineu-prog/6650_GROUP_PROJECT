#!/bin/bash
# Local-only S3 round trip with the real AWS CLI against a disposable LocalStack container.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
source "$here/backup_lib.sh"
tmp=$(mktemp -d)
container=""
cleanup() {
  if [ -n "$container" ]; then docker rm -fv "$container" >/dev/null; fi
  rm -rf "$tmp"
}
trap cleanup EXIT
container=$(docker run -d -e SERVICES=s3 -p 127.0.0.1::4566 localstack/localstack:4.14.0)
port=$(docker port "$container" 4566/tcp)
export AWS_ENDPOINT_URL="http://$port" AWS_DEFAULT_REGION=us-east-1 AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test
export AWS_CONFIG_FILE=/dev/null AWS_SHARED_CREDENTIALS_FILE=/dev/null AWS_EC2_METADATA_DISABLED=true
unset AWS_PROFILE AWS_SESSION_TOKEN
aws() { command aws --endpoint-url "$AWS_ENDPOINT_URL" "$@"; }
for _ in $(seq 1 60); do
  if curl -fsS "$AWS_ENDPOINT_URL/_localstack/health" >/dev/null 2>&1; then break; fi
  sleep 1
done
aws s3api create-bucket --bucket test-ski-backups >/dev/null
export BACKUP_ENV="$tmp/settings"
mkdir "$tmp/fetched"
name=ski_20260101T000000Z.manifest.json
echo '{}' > "$tmp/$name"
for prefix in '' '/' '/nightly' '/nightly/' '/nightly//'; do
  printf 'BACKUP_DEST=s3://test-ski-backups%s\n' "$prefix" > "$BACKUP_ENV"
  load_env
  [ "$(put_file "$tmp/$name")" = 3 ]
  [ "$(list_manifests)" = "$name" ]
  get_file "$name" "$tmp/fetched"
  cmp "$tmp/$name" "$tmp/fetched/$name"
done
aws s3api list-objects-v2 --bucket test-ski-backups --query 'Contents[].Key' --output json |
  python3 -c 'import json, sys; assert sorted(json.load(sys.stdin)) == ["nightly/" + sys.argv[1], sys.argv[1]]' "$name"
echo 'PASS: upload, size, listing and download at bucket root and under a prefix with or without trailing slashes'
