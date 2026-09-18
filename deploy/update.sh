#!/usr/bin/env bash
# Met à jour le code actif du VPS — par avance rapide seulement, jamais par
# `git reset --hard`.
#
# POURQUOI CE SCRIPT (décision Vincent 2026-09-18). La mise à jour du VPS
# était un effet de bord des runners du produit v4 : `run-daily.sh` faisait
# `git reset --hard origin/main` à 06:33 AVANT de lire son drapeau de
# décommission, et `run-intraday.sh` à 13:03 en semaine. Un reset remet
# TOUT fichier suivi à la version du commit, données comprises : c'est ce
# qui a ramené chaque jour `data/hl/candles_*.jsonl.gz` à leur version du
# 31 août, et laissé le shadow à univers vide sur quatre cycles sur six.
# Ces runners sont retirés de la crontab ; ce script est le seul chemin.
#
# CE QU'IL GARANTIT, et le test `tests/test_update_sh.py` le prouve :
#   - jamais de réécriture : `merge --ff-only`, qui n'écrit que les fichiers
#     que le commit visé change, et refuse si l'arbre a divergé ;
#   - jamais un fichier non suivi touché — les données runtime (journaux,
#     archives, snapshots) sont non suivies ou ignorées, donc hors de portée
#     par construction ;
#   - un fichier suivi modifié localement fait REFUSER la mise à jour,
#     il n'est ni écrasé ni fusionné ;
#   - le verrou d'arbre est partagé avec `run-qa.sh` : un seul écrivain
#     dans `.git` à la fois.
#
# Usage, à la main, depuis une session SSH :   bash deploy/update.sh [ref]
# `ref` vaut `main` par défaut. Aucun cron ne l'appelle : une mise à jour
# est un acte explicite, jamais un événement de calendrier.
set -uo pipefail
cd "${OI_HOME:-$HOME/openinterests}" || { echo "update: dépôt introuvable"; exit 2; }
REF="${1:-main}"

if command -v flock >/dev/null 2>&1; then
  exec 8>"${OI_TREE_LOCK:-/tmp/oi-tree.lock}"
  flock -w "${TREE_LOCK_WAIT_S:-900}" 8 \
    || { echo "update: refus — l'arbre est occupé depuis plus de 15 min"; exit 1; }
else
  # Dit, jamais tu : la garantie « un seul écrivain dans .git » n'est pas
  # tenue sur une machine sans flock(1) (ce Mac de développement ; le VPS
  # l'a). Le préflight le lit, une dégradation silencieuse serait le défaut.
  echo "update: AVERTISSEMENT — flock(1) absent, mise à jour SANS verrou d'arbre" >&2
fi

DIRTY=$(git status --porcelain --untracked-files=no)
if [ -n "$DIRTY" ]; then
  echo "update: refus — des fichiers suivis sont modifiés localement, rien n'est écrasé :"
  printf '%s\n' "$DIRTY" | head -20
  exit 1
fi

git fetch --quiet origin "$REF" || { echo "update: refus — fetch de $REF impossible"; exit 1; }
BEFORE=$(git rev-parse HEAD)
if ! git merge --ff-only --quiet FETCH_HEAD; then
  echo "update: refus — HEAD ($BEFORE) n'est pas un ancêtre de $REF, l'arbre a divergé ; rien n'est écrit"
  exit 1
fi
AFTER=$(git rev-parse HEAD)
if [ "$BEFORE" = "$AFTER" ]; then
  echo "update: déjà à jour sur $AFTER ($REF)"
else
  echo "update: $BEFORE -> $AFTER ($REF)"
fi
exit 0
