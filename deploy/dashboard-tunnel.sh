#!/usr/bin/env bash
# Ouvre le dashboard paper du VPS sur http://localhost:8787 — depuis le Mac.
#
#     bash deploy/dashboard-tunnel.sh <hôte du VPS>     (ou OI_VPS_HOST)
#
# Un tunnel SSH, et rien d'autre : le VPS ne sert le dashboard que sur sa
# propre boucle locale. Ctrl-C ferme le tunnel.
set -euo pipefail
HOTE="${1:-${OI_VPS_HOST:-}}"
[ -n "$HOTE" ] || { echo "usage: dashboard-tunnel.sh <hôte> (ou OI_VPS_HOST)"; exit 2; }
echo "dashboard: http://localhost:8787  (Ctrl-C pour fermer)"
exec ssh -N -L 8787:127.0.0.1:8787 "root@$HOTE"
