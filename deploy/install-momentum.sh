#!/usr/bin/env bash
# Installs or updates the Momentum Breakout Swing capture on the VPS, by
# hand, as root, after the code is up to date (deploy/update.sh):
#
#     bash deploy/install-momentum.sh
#
# WHAT IT DOES: creates the data directory outside any git tree, copies the
# versioned units, enables the capture timer and the reference follow service,
# restarts the approval service on the current code, and runs one capture to
# check it. Momentum's detection, notifier and opening scans are retired
# (timeframe mandate §5, lot 6: `install-strategies-engine.sh` removes them). Rules v2: no key is needed or read; the
# former CoinGecko key file, if present, is left untouched (Vincent may
# delete it). Idempotent.
set -euo pipefail
OI_HOME="${OI_HOME:-/root/openinterests}"
DIR=/var/lib/openinterests/momentum-breakout

install -d -m 700 "$DIR"
for unit in openinterests-momentum-capture.service openinterests-momentum-capture.timer \
            openinterests-momentum-follow.service openinterests-markets-ws.service openinterests-hl-flow.service \
            openinterests-alert@.service openinterests-momentum-charts.service \
            openinterests-approval.service; do
  install -m 644 "$OI_HOME/deploy/$unit" "/etc/systemd/system/$unit"
done
systemctl daemon-reload
systemctl enable --now openinterests-momentum-capture.timer
systemctl enable openinterests-momentum-follow.service
systemctl restart openinterests-momentum-follow.service
#: MARKETS' CANDLE COLLECTOR, SHADOW ONLY (Vincent 2026-11-24): it compares, it replaces no read
systemctl enable openinterests-markets-ws.service
systemctl restart openinterests-markets-ws.service
#: HYPERLIQUID'S OWN FLOW (epic-pre-order-review, design 2.8.0, AD-117): started when it is not, never restarted here
systemctl enable --now openinterests-hl-flow.service
#: THE APPROVAL SERVICE renders Momentum Breakout cards and answers /scan from
#: its current code: restarted so that it runs the code just updated.
systemctl restart openinterests-approval.service
systemctl start openinterests-momentum-capture.service
systemctl --no-pager --lines=3 status openinterests-momentum-capture.service || true
ls -l "$DIR"
systemctl list-timers 'openinterests-momentum-*' --no-pager
systemctl --no-pager --lines=3 status openinterests-momentum-follow.service || true
sleep 5; cat "$DIR/follow/heartbeat.json" 2>/dev/null || echo "install-momentum: no heartbeat yet"
