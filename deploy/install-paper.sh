#!/usr/bin/env bash
# Installe ou met à jour le MVP 1 paper sur le VPS, à la main, en root :
#
#     bash deploy/install-paper.sh
#
# PRÉALABLES : le code à jour (deploy/update.sh) ; /etc/openinterests/
# approval.env (600) du service d'approbation. Le script ÉCRIT
# /etc/openinterests/paper.env (600) avec deux valeurs seulement : le
# répertoire paper et l'adresse PUBLIQUE du compte de la machine, lue dans
# la configuration existante du compte : le plan du canary mainnet commité
# (data/canary/mainnet/2026-09-22/CANARY-PLAN-mn2.json, champ `account`).
# Jamais une clé : aucun fichier de secrets n'est lu.
#
# CE QU'IL FAIT : crée le répertoire paper et le magasin des spécialistes
# hors de tout arbre git, copie les quatre unités versionnées, reconstruit le site (live et scénarios de test),
# active le minuteur du pilote et le dashboard lié à 127.0.0.1:8787, et
# redémarre le service d'approbation pour qu'il rende les fiches paper.
# Idempotent.
set -euo pipefail
OI_HOME="${OI_HOME:-/root/openinterests}"
APPROVAL_ENV=/etc/openinterests/approval.env
PAPER_ENV=/etc/openinterests/paper.env
PAPER_DIR="${OI_PAPER_DIR:-/var/lib/openinterests/paper}"
AGENTS_DIR="${OI_AGENTS_DIR:-/var/lib/openinterests/agents}"

[ -f "$APPROVAL_ENV" ] || { echo "install-paper: refus — $APPROVAL_ENV absent"; exit 1; }
if grep -qiE '^[A-Z_]*(PRIVATE|SECRET|_KEY|MNEMONIC|SEED)[A-Z_]*=' "$APPROVAL_ENV"; then
  echo "install-paper: refus — $APPROVAL_ENV nomme une clé ; le pilote paper ne le lira pas"; exit 1
fi
if [ ! -f "$PAPER_ENV" ]; then
  PLAN="$OI_HOME/data/canary/mainnet/2026-09-22/CANARY-PLAN-mn2.json"
  ADRESSE=$("$OI_HOME/.venv/bin/python" -c 'import json,sys; print(json.load(open(sys.argv[1]))["account"])' "$PLAN")
  echo "$ADRESSE" | grep -qE '^0x[0-9a-fA-F]{40}$' \
    || { echo "install-paper: refus — adresse du compte de la machine introuvable"; exit 1; }
  umask 077
  printf 'OI_PAPER_DIR=%s\nOI_PAPER_ACCOUNT=%s\n' "$PAPER_DIR" "$ADRESSE" > "$PAPER_ENV"
fi
[ "$(stat -c %a "$PAPER_ENV")" = "600" ] || { echo "install-paper: refus — $PAPER_ENV n'est pas en 600"; exit 1; }
#: LE MAGASIN DES SPÉCIALISTES (contrat MVP 2 §6), ajouté une fois à un
#: paper.env déjà écrit. Tant qu'aucun spécialiste n'est activé, le pilote
#: suit le driver EMA exactement comme avant.
if ! grep -q '^OI_AGENTS_DIR=' "$PAPER_ENV"; then
  printf 'OI_AGENTS_DIR=%s\n' "$AGENTS_DIR" >> "$PAPER_ENV"
fi

#: TROIS SECONDES PAR APPEL TELEGRAM, ET LA CAUSE N'EST PAS DANS LE CODE.
#: Ce VPS annonce une route IPv6 qui ne route pas : chaque connexion vers un
#: hôte à enregistrement AAAA — api.telegram.org en a un, api.hyperliquid.xyz
#: n'en a pas — attendait 3,08 s avant de basculer en IPv4 (10 ms). Un appui
#: coûte trois POST : 9,4 s mesurées dans le service le 2026-09-23, que
#: Vincent lisait comme une panne. Une ligne de précédence rend IPv4
#: prioritaire ; la retirer restaure le comportement par défaut.
PRECEDENCE='precedence ::ffff:0:0/96  100'
if ! grep -qF "$PRECEDENCE" /etc/gai.conf 2>/dev/null; then
  printf '\n# OpenInterests : IPv4 prioritaire — la route IPv6 annoncée ne route pas.\n%s\n' \
    "$PRECEDENCE" >> /etc/gai.conf
  echo "install-paper: IPv4 rendu prioritaire dans /etc/gai.conf"
fi

install -d -m 700 "$PAPER_DIR"
install -d -m 755 "$PAPER_DIR/site"
install -d -m 700 "$AGENTS_DIR"
set -a; . "$APPROVAL_ENV"; . "$PAPER_ENV"; set +a
"$OI_HOME/.venv/bin/python" "$OI_HOME/scripts/machine/paper.py" site
for UNIT in openinterests-paper.service openinterests-paper.timer openinterests-dashboard.service openinterests-admin.service; do
  install -m 644 "$OI_HOME/deploy/$UNIT" "/etc/systemd/system/$UNIT"
done
systemctl daemon-reload
systemctl restart openinterests-approval.service
systemctl enable --quiet --now openinterests-dashboard.service
systemctl enable --quiet --now openinterests-paper.timer
systemctl enable --quiet openinterests-admin.service
systemctl restart openinterests-admin.service
sleep 2
systemctl --no-pager --lines=3 status openinterests-approval.service openinterests-dashboard.service openinterests-admin.service openinterests-paper.timer || true
