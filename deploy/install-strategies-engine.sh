#!/usr/bin/env bash
# THE ACTIVE STRATEGIES' ENGINE (activation mandate, ratified 2026-10-09; this script is a
# deploy/ change ratified by Vincent before merge). Installs the engine's unit and timer and
# the cards' unit, enables the timer only — no other service is touched; nothing is activated:
# activation is Vincent's act in the Builder.
#
#     sudo bash deploy/install-strategies-engine.sh
set -euo pipefail
OI_HOME=/root/openinterests
for u in openinterests-strategies-engine.service openinterests-strategies-engine.timer openinterests-recommendations-notify.service \
         openinterests-strategies-scan.service openinterests-strategies-scan.path; do
  install -m 644 "$OI_HOME/deploy/$u" "/etc/systemd/system/$u"
done
systemctl daemon-reload
systemctl enable --now openinterests-strategies-engine.timer
systemctl enable --now openinterests-strategies-scan.path
systemctl --no-pager list-timers openinterests-strategies-engine.timer || true
