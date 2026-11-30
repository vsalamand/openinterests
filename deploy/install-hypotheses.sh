#!/usr/bin/env bash
# THE BREAK / BOUNCE ENGINE'S PASS (openinterests-reviews 81, DECISIONS-2026-11-30.md, « Construction »): installs its
# unit and its hourly timer and enables the timer — no other service is touched.
#
#     sudo bash deploy/install-hypotheses.sh
set -euo pipefail
OI_HOME=/root/openinterests
for u in openinterests-hypotheses.service openinterests-hypotheses.timer; do
  install -m 644 "$OI_HOME/deploy/$u" "/etc/systemd/system/$u"
done
systemctl daemon-reload
systemctl enable --now openinterests-hypotheses.timer
systemctl --no-pager list-timers 'openinterests-hypotheses*' || true
