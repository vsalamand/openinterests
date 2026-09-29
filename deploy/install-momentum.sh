#!/usr/bin/env bash
# Installs or updates the Momentum Breakout Swing capture on the VPS, by
# hand, as root, after the code is up to date (deploy/update.sh):
#
#     bash deploy/install-momentum.sh
#
# WHAT IT DOES: creates the capture directory outside any git tree, copies
# the two versioned units, enables the timer and runs one capture to check
# it. Public reads only; no key, no environment file. Idempotent.
set -euo pipefail
OI_HOME="${OI_HOME:-/root/openinterests}"
DIR=/var/lib/openinterests/momentum-breakout

install -d -m 700 "$DIR"
for unit in openinterests-momentum-capture.service openinterests-momentum-capture.timer; do
  install -m 644 "$OI_HOME/deploy/$unit" "/etc/systemd/system/$unit"
done
systemctl daemon-reload
systemctl enable --now openinterests-momentum-capture.timer
systemctl start openinterests-momentum-capture.service
systemctl --no-pager --lines=3 status openinterests-momentum-capture.service || true
ls -l "$DIR"
systemctl list-timers openinterests-momentum-capture.timer --no-pager
