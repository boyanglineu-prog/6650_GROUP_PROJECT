#!/bin/bash
# Installs the scheduled backup on the database node (Amazon Linux 2023, PostgreSQL in the container "pg").
#
#   sudo bash install_on_db_node.sh
#
# Copies the scripts to /opt/ski-backup, the settings to /etc/ski-backup.env (only if it does not exist yet), creates
# /var/backups/ski for ec2-user, and installs ski-backup.service and ski-backup.timer. The timer is enabled only when
# BACKUP_DEST is set in /etc/ski-backup.env, so a half-configured node never runs it.
# Needs: the instance's IAM role allowed to put, get and list in the bucket (no keys on the node), the aws CLI
# (preinstalled on Amazon Linux 2023), python3, and ec2-user in the docker group.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
[ "$(id -u)" = 0 ] || { echo "run it with sudo" >&2; exit 1; }
for c in aws python3 docker; do command -v $c > /dev/null || { echo "missing: $c" >&2; exit 1; }; done

install -d -m 755 /opt/ski-backup
install -m 755 "$HERE/pg_backup.sh" "$HERE/pg_restore_verify.sh" /opt/ski-backup/
install -m 644 "$HERE/backup_lib.sh" "$HERE/dbcheck.py" /opt/ski-backup/
if [ ! -f /etc/ski-backup.env ]; then
  install -m 640 -o root -g ec2-user "$HERE/backup.env.example" /etc/ski-backup.env
  echo "created /etc/ski-backup.env from backup.env.example"
fi
install -d -m 750 -o ec2-user -g ec2-user /var/backups/ski
install -m 644 "$HERE/ski-backup.service" "$HERE/ski-backup.timer" /etc/systemd/system/
systemctl daemon-reload

if grep -q '^BACKUP_DEST=s3://.' /etc/ski-backup.env; then
  systemctl enable --now ski-backup.timer
  systemctl list-timers ski-backup.timer --no-pager
  echo "installed and enabled. One backup now:  sudo systemctl start ski-backup.service && journalctl -u ski-backup -n 20 --no-pager"
else
  echo "installed, timer NOT enabled: set BACKUP_DEST=s3://<bucket>/<prefix> in /etc/ski-backup.env, then run this script again"
fi
