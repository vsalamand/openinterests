#!/usr/bin/env bash
# PREPARES THE MOMENTUM TESTNET TRADER on the VPS — by hand, as root, after the
# code is up to date (deploy/update.sh):
#
#     bash deploy/install-momentum-trader.sh
#
# WHAT IT DOES, AND NOTHING ELSE (Vincent, 2026-10-02: the preparation is apart
# from the activation of the v3 recommendations, deploy/install-momentum.sh):
#   1. copies the trader unit and the watch's two units to systemd;
#   2. builds the trader's own venv (.venv-trader) from the pinned SDK closure
#      (deploy/probe-requirements.txt, --no-deps — the one authorized source),
#      apart from the venv the other services run on;
#   3. enables the watch timer — silent as long as the trader never ran.
# It restarts no service, enables no detection, changes no recommendation nor
# card, writes no key, and NEVER enables nor starts the trader: starting it is
# the activation, by hand after Vincent's GO. Idempotent.
set -euo pipefail
OI_HOME="${OI_HOME:-/root/openinterests}"
for unit in openinterests-momentum-trader.service openinterests-momentum-watch.service \
            openinterests-momentum-watch.timer; do
  install -m 644 "$OI_HOME/deploy/$unit" "/etc/systemd/system/$unit"
done
if [ ! -x "$OI_HOME/.venv-trader/bin/python" ]; then
  python3 -m venv "$OI_HOME/.venv-trader"
fi
"$OI_HOME/.venv-trader/bin/pip" install --quiet --no-deps -r "$OI_HOME/deploy/probe-requirements.txt"
"$OI_HOME/.venv-trader/bin/python" -c "import hyperliquid.exchange, eth_account"
systemctl daemon-reload
systemctl enable --now openinterests-momentum-watch.timer
systemctl is-enabled openinterests-momentum-trader.service || true
systemctl is-active openinterests-momentum-trader.service || true
