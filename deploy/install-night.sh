#!/usr/bin/env bash
# THE PRE-ORDER REVIEW'S NIGHT ON TESTNET (epic-pre-order-review, AD-81): installs its unit and timer and enables the
# timer — no other service touched. Places no order, holds no key.
# Mainnet installs it with its release (deploy/mainnet/units.py, deploy/mainnet-env.sh).
#
#     sudo bash deploy/install-night.sh
set -euo pipefail
OI_HOME=/root/openinterests
for u in openinterests-night.service openinterests-night.timer; do
  install -m 644 "$OI_HOME/deploy/$u" "/etc/systemd/system/$u"
done
systemctl daemon-reload
systemctl enable --now openinterests-night.timer
systemctl --no-pager list-timers 'openinterests-night*' || true
