#!/usr/bin/env bash
# Installs or updates the Momentum Breakout Swing capture on the VPS, by
# hand, as root, after the code is up to date (deploy/update.sh):
#
#     bash deploy/install-momentum.sh
#
# WHAT IT DOES: creates the data directory outside any git tree, copies the
# versioned units, enables the capture timer, the three opening scan
# timers, the reference follow service, the notifier timer and the rules-v3
# detection timer (after each 4h close; the opening scans issue no plan), restarts
# the approval service on the current code, renders the Screener and rules pages once (no read, no key), and
# runs one capture to check it. Rules v2: no key is needed or read; the
# former CoinGecko key file, if present, is left untouched (Vincent may
# delete it). Idempotent.
set -euo pipefail
OI_HOME="${OI_HOME:-/root/openinterests}"
DIR=/var/lib/openinterests/momentum-breakout

install -d -m 700 "$DIR"
SCAN_TIMERS="openinterests-momentum-scan-asia.timer openinterests-momentum-scan-london.timer openinterests-momentum-scan-us.timer"
for unit in openinterests-momentum-capture.service openinterests-momentum-capture.timer \
            openinterests-momentum-scan@.service $SCAN_TIMERS \
            openinterests-momentum-follow.service \
            openinterests-momentum-notify.service openinterests-momentum-notify.timer \
            openinterests-momentum-detect.service openinterests-momentum-detect.timer \
            openinterests-approval.service openinterests-momentum-trader.service; do
  install -m 644 "$OI_HOME/deploy/$unit" "/etc/systemd/system/$unit"
done
systemctl daemon-reload
#: THE TESTNET TRADER IS INSTALLED, NEVER ENABLED NOR STARTED HERE: starting
#: it is the activation, by hand after Vincent's GO at the checkpoint. Its own
#: venv holds the pinned SDK closure only (the one authorized source,
#: deploy/probe-requirements.txt, --no-deps), apart from the production venv.
if [ ! -x "$OI_HOME/.venv-trader/bin/python" ]; then
  python3 -m venv "$OI_HOME/.venv-trader"
fi
"$OI_HOME/.venv-trader/bin/pip" install --quiet --no-deps -r "$OI_HOME/deploy/probe-requirements.txt"
systemctl enable --now openinterests-momentum-capture.timer $SCAN_TIMERS
systemctl enable openinterests-momentum-follow.service
systemctl restart openinterests-momentum-follow.service
#: THE APPROVAL SERVICE renders Momentum Breakout cards and answers /scan from
#: its current code: restarted so that it runs the code just updated.
systemctl restart openinterests-approval.service
systemctl enable --now openinterests-momentum-notify.timer
#: RULES v3: the detection after each 4h close, which issues the plans.
systemctl enable --now openinterests-momentum-detect.timer
OI_MOMENTUM_DIR="$DIR" OI_PAPER_SITE=/var/lib/openinterests/paper/site \
  "$OI_HOME/.venv/bin/python" "$OI_HOME/scripts/machine/momentum_scan.py" --render
systemctl start openinterests-momentum-capture.service
systemctl --no-pager --lines=3 status openinterests-momentum-capture.service || true
ls -l "$DIR"
systemctl list-timers 'openinterests-momentum-*' --no-pager
systemctl --no-pager --lines=3 status openinterests-momentum-follow.service || true
sleep 5; cat "$DIR/follow/heartbeat.json" 2>/dev/null || echo "install-momentum: no heartbeat yet"
