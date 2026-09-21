#!/usr/bin/env bash
# Installe ou met à jour l'unité du récepteur d'approbation Telegram sur le
# VPS, à la main, depuis une session SSH root :
#
#     bash deploy/install-approval.sh
#
# PRÉALABLE, jamais écrit par ce script : /etc/openinterests/approval.env
# (mode 600, root), portant OI_TG_TOKEN_AGENT, OI_TG_CHAT_AGENT et
# OI_APPROVAL_DIR. Sans lui, le script refuse — un service sans secret ne
# démarre pas, et un secret ne s'invente pas ici.
#
# CE QU'IL FAIT : copie l'unité versionnée, crée le répertoire des registres
# hors de tout arbre git, recharge systemd, active et (re)démarre l'unité,
# puis montre son état. Aucun autre service, aucun cron, aucun fichier de
# l'arbre n'est touché. Idempotent : relancer ne change rien de plus.
set -euo pipefail
OI_HOME="${OI_HOME:-/root/openinterests}"
ENV_FILE=/etc/openinterests/approval.env
UNIT=openinterests-approval.service

[ -f "$ENV_FILE" ] || { echo "install-approval: refus — $ENV_FILE absent"; exit 1; }
[ "$(stat -c %a "$ENV_FILE")" = "600" ] || { echo "install-approval: refus — $ENV_FILE n'est pas en 600"; exit 1; }
grep -q '^OI_APPROVAL_DIR=' "$ENV_FILE" || { echo "install-approval: refus — OI_APPROVAL_DIR absent de $ENV_FILE"; exit 1; }
DIR=$(grep '^OI_APPROVAL_DIR=' "$ENV_FILE" | cut -d= -f2-)
[ -f "$OI_HOME/deploy/$UNIT" ] || { echo "install-approval: refus — $OI_HOME/deploy/$UNIT absent (mettre le code à jour d'abord)"; exit 1; }

install -d -m 700 "$DIR"
install -m 644 "$OI_HOME/deploy/$UNIT" "/etc/systemd/system/$UNIT"
systemctl daemon-reload
systemctl enable --quiet "$UNIT"
systemctl restart "$UNIT"
sleep 2
systemctl --no-pager --lines=5 status "$UNIT" || true
