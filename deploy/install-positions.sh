#!/usr/bin/env bash
# THE OI LEVELS' COLLECTOR ON THE TESTNET MACHINE (study 102-oi-levels, slice 1): installs its unit, its store's folder
# (the addresses 0600 inside, the public aggregates readable by Caddy) and starts it — no other service touched. Places
# no order, holds no key. Never on Mainnet's machine (deploy/mainnet/units.py leaves it out). A seed, once: the file of
# scripts/oi_levels_seed.py copied to /var/lib/openinterests/positions/seed.json, taken at the collector's next save.
#
#     sudo bash deploy/install-positions.sh
set -euo pipefail
OI_HOME=/root/openinterests
STORE=/var/lib/openinterests/positions
install -d -m 711 "$STORE"
install -d -m 755 "$STORE/public" "$STORE/public/oi-levels"
install -m 644 "$OI_HOME/deploy/openinterests-positions.service" /etc/systemd/system/openinterests-positions.service
systemctl daemon-reload
systemctl enable --now openinterests-positions.service
systemctl --no-pager status openinterests-positions.service | head -5 || true
