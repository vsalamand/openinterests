#!/usr/bin/env bash
# Ouvre le dashboard du VPS sur http://localhost:8787, l'outil admin des
# spécialistes sur http://localhost:8788 et, après la bascule du Testnet en
# mode session (deploy/switch-to-session.sh), la page du signataire sur
# http://localhost:8791 — l'origine distincte où naît la clé d'agent, encadrée
# par les pages de 8787 — et le registre des hypothèses de l'Admin sur
# http://localhost:8792/hypotheses/ (A1), depuis le Mac.
#
#     bash deploy/dashboard-tunnel.sh <hôte du VPS>     (ou OI_VPS_HOST)
#
# Un tunnel SSH, et rien d'autre : le VPS ne sert ces pages que sur sa
# propre boucle locale. Ctrl-C ferme le tunnel. Avant la bascule, rien
# n'écoute sur 8791 : le port porté reste sans effet.
#
# APRÈS LA PORTE PUBLIQUE (deploy/public-gate.sh) : l'app se connecte sur son
# nom public seulement (https://testnet.openinterests.trade, l'origine que le
# wallet signe) ; par ce tunnel, 8787 se lit sans connexion et 8788, l'admin,
# reste le seul chemin — jamais public.
set -euo pipefail
HOTE="${1:-${OI_VPS_HOST:-}}"
[ -n "$HOTE" ] || { echo "usage: dashboard-tunnel.sh <hôte> (ou OI_VPS_HOST)"; exit 2; }
echo "dashboard: http://localhost:8787 · admin: http://localhost:8788 · signer: http://localhost:8791 · hypotheses: http://localhost:8792/hypotheses/  (Ctrl-C pour fermer)"
exec ssh -N -L 8787:127.0.0.1:8787 -L 8788:127.0.0.1:8788 -L 8791:127.0.0.1:8791 -L 8792:127.0.0.1:8792 "root@$HOTE"
