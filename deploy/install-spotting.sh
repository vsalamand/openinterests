#!/usr/bin/env bash
# SPOTTING ON TESTNET (epic-spotting-notifications, S1): installs its unit and timer and enables the timer — no other
# service touched. Testnet detects and logs; it sends nothing (the operator's watchlist and chat are Mainnet's).
# Mainnet installs it with its release (deploy/mainnet/units.py, deploy/mainnet-env.sh).
#
#     sudo bash deploy/install-spotting.sh
set -euo pipefail
OI_HOME=/root/openinterests
for u in openinterests-spotting.service openinterests-spotting.timer; do
  install -m 644 "$OI_HOME/deploy/$u" "/etc/systemd/system/$u"
done
systemctl daemon-reload
systemctl enable --now openinterests-spotting.timer
systemctl --no-pager list-timers 'openinterests-spotting*' || true
