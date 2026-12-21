#!/usr/bin/env bash
# Installs the failure alerts and the external heartbeat on the VPS, by hand,
# as root, after the code is up to date (deploy/update.sh):
#
#     bash deploy/install-alerts.sh
#
# WHAT IT DOES (Vincent, 2026-10-15, minimal operations):
# - installs the one alert template, openinterests-alert@.service, which every
#   production service names in OnFailure=, and removes the former
#   openinterests-momentum-alert@.service it replaces;
# - refreshes the units ALREADY installed in /etc/systemd/system from deploy/,
#   so that they carry OnFailure= — never a unit that is not installed yet;
# - installs the heartbeat units and enables the heartbeat timer, which stays
#   silent until Vincent writes /etc/openinterests/heartbeat.env;
# - installs the watch of Mainnet from outside and enables its timer (its two
#   sites and its backups, said in Telegram through this machine's bot:
#   scripts/machine/outside_watch.py; framing 91-reprise-en-main, lot 5);
# - reloads systemd. It stops, starts or re-runs no service: a running process
#   (the Testnet trader's included) keeps running; the new OnFailure= applies
#   from the reload.
#
# NOTE: the refreshed unit files are part of the Testnet campaign's GO digest
# (deploy/*.service): installing this changes the digest of an open campaign.
# Idempotent.
set -euo pipefail
OI_HOME="${OI_HOME:-/root/openinterests}"

install -d -m 700 /var/lib/openinterests/alerts
install -m 644 "$OI_HOME/deploy/openinterests-alert@.service" /etc/systemd/system/openinterests-alert@.service
rm -f /etc/systemd/system/openinterests-momentum-alert@.service
for unit in "$OI_HOME"/deploy/openinterests-*.service; do
  name=$(basename "$unit")
  if [ -f "/etc/systemd/system/$name" ]; then
    install -m 644 "$unit" "/etc/systemd/system/$name"
    echo "refreshed $name"
  fi
done
for unit in openinterests-heartbeat.service openinterests-heartbeat.timer \
            openinterests-outside-watch.service openinterests-outside-watch.timer \
            openinterests-disk-watch.service openinterests-disk-watch.timer; do
  install -m 644 "$OI_HOME/deploy/$unit" "/etc/systemd/system/$unit"
done
systemctl daemon-reload
systemctl enable --now openinterests-heartbeat.timer
systemctl enable --now openinterests-outside-watch.timer
systemctl enable --now openinterests-disk-watch.timer
systemctl show -p OnFailure openinterests-approval.service openinterests-momentum-trader.service --no-pager
[ -f /etc/openinterests/heartbeat.env ] || echo "install-alerts: heartbeat disabled until /etc/openinterests/heartbeat.env exists"
