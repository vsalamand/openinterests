#!/usr/bin/env bash
# SPOTTING ON TESTNET (epic-spotting-notifications, S1; its day counters, S3; the scan behind the Home's « Trending »,
# framing 109-spotting): installs its units and timers and enables the timers, and the stop watch (framing
# 111-raise-stop), a long service — no other service touched. Testnet detects, reads and logs; it sends nothing (the
# operator's watchlist and chat are Mainnet's).
# Mainnet installs it with its release (deploy/mainnet/units.py, deploy/mainnet-env.sh).
#
#     sudo bash deploy/install-spotting.sh
set -euo pipefail
OI_HOME=/root/openinterests
for u in openinterests-spotting.service openinterests-spotting.timer openinterests-spotting-counters.service \
         openinterests-spotting-counters.timer openinterests-spotting-scan.service openinterests-spotting-scan.timer \
         openinterests-stop-watch.service; do
  install -m 644 "$OI_HOME/deploy/$u" "/etc/systemd/system/$u"
done
systemctl daemon-reload
systemctl enable --now openinterests-spotting.timer openinterests-spotting-counters.timer \
  openinterests-spotting-scan.timer openinterests-stop-watch.service
systemctl --no-pager list-timers 'openinterests-spotting*' || true
