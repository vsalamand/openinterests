#!/usr/bin/env bash
# Installs the daily off-VPS backup of the production state, by hand, as root,
# after the code is up to date (deploy/update.sh):
#
#     bash deploy/install-backup.sh
#
# PREREQUISITE, never written by this script: /etc/openinterests/backup.env
# (600, root) with OI_BACKUP_ENDPOINT (https://s3.fr-par.scw.cloud),
# OI_BACKUP_REGION (fr-par), OI_BACKUP_BUCKET, OI_BACKUP_ACCESS_KEY and
# OI_BACKUP_SECRET_KEY — a Scaleway API key allowed to write and read objects
# of that bucket only. Without it the script refuses.
#
# WHAT IT DOES: copies the two units, enables the daily timer, runs one backup
# now and shows its result. It stops, starts or restarts no other service.
# NOTE: a new unit under deploy/ is part of the Testnet campaign's GO digest.
# Idempotent.
set -euo pipefail
OI_HOME="${OI_HOME:-/root/openinterests}"
ENV_FILE=/etc/openinterests/backup.env

[ -f "$ENV_FILE" ] || { echo "install-backup: refused — $ENV_FILE absent"; exit 1; }
[ "$(stat -c %a "$ENV_FILE")" = "600" ] || { echo "install-backup: refused — $ENV_FILE is not 600"; exit 1; }
for name in OI_BACKUP_ENDPOINT OI_BACKUP_REGION OI_BACKUP_BUCKET OI_BACKUP_ACCESS_KEY OI_BACKUP_SECRET_KEY; do
  grep -q "^$name=" "$ENV_FILE" || { echo "install-backup: refused — $name absent from $ENV_FILE"; exit 1; }
done
for unit in openinterests-state-backup.service openinterests-state-backup.timer; do
  install -m 644 "$OI_HOME/deploy/$unit" "/etc/systemd/system/$unit"
done
systemctl daemon-reload
systemctl enable --now openinterests-state-backup.timer
systemctl start openinterests-state-backup.service
systemctl --no-pager --lines=5 status openinterests-state-backup.service || true
systemctl list-timers openinterests-state-backup.timer --no-pager
