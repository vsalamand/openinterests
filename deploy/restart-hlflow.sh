#!/usr/bin/env bash
# DEPLOY THE FLOW COLLECTOR, ON DEMAND — a PRODUCTION action, so its own
# runner (deploy/.hlflow -> hlflow.yml), never the read-only probe. Same
# convention as deploy/.web for setup-web.sh.
#
# WHY THIS EXISTS. The collector's data cannot be backfilled: Hyperliquid
# serves no historical trades, so an hour it spends running a broken
# version is an hour gone for good on every instrument. Before this, the
# only way to get a fix onto the daemon was run-daily at 06:30 — which
# also regenerates briefs, fires the multi-AI panel and re-sends to
# Telegram. Paying a full pipeline to restart a service is the kind of
# cost that makes people wait instead, and waiting is what loses the
# tape.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
# COLLECTEUR RETIRÉ (décision Vincent 2026-09-18). La chaîne legacy de flux
# taker, positions et agrégation cinq minutes est arrêtée sur le VPS : service
# désactivé, lignes de cron retirées. Ce canal sourçait hlflow-install.sh, qui
# réactiverait le service et réinstallerait la ligne */5 : il refuse donc
# AVANT tout fetch. Le code reste dans l'arbre (aucune suppression) ; le
# relancer serait une décision de Vincent, pas un push de marqueur.
echo "restart-hlflow: refus — collecteur de flux retiré le 2026-09-18 (décision Vincent) ; ce canal ne redémarre plus rien"
exit 1

# THE REF IS AN ARGUMENT, and that closes an order trap this project has
# already paid for twice. The marker fires on the push that touches it,
# and that push lands on the BRANCH — so a script that hardcodes `main`
# deploys a version that does not yet contain the fix being shipped,
# runs green, and reports success about the wrong code. The workflow
# passes its own ref; `main` stays the default for a manual dispatch.
REF="${1:-main}"

# TARGETED CHECKOUT, NOT A HARD RESET. run-daily resets the whole tree
# and protects the journals with its DATA_KEEP dance; racing that from a
# second process is how rows get dropped silently. This channel takes
# only the collector's own files and cannot touch data/ at all — and
# a test fails the day the installer starts using one that is not in
# this list, which would silently run `main`'s version of it.

# UN SEUL ARBRE, DONC UN SEUL ÉCRIVAIN À LA FOIS.
#
# Le 1er run de ce canal est mort là-dessus :
#   error: cannot lock ref 'refs/remotes/origin/<branche>':
#          is at 033c5f2 but expected 3625acc
# La sonde précédente tournait encore et tenait la ref pendant que ce
# job la refetchait. Tous les canaux de marqueur partagent UN seul
# ~/openinterests, et rien ne les sérialisait : chacun a été écrit
# comme s'il était seul.
#
# `-w`, pas `-n` : une revue qui attend son tour est correcte, une
# revue sautée en silence ne l'est pas — et un `-n` ici rendrait 0
# sans avoir rien jugé, ce qui est un feu vert imaginaire.
exec 8>/tmp/oi-tree.lock
flock -w "${TREE_LOCK_WAIT_S:-900}" 8 \
  || { echo "ABORT: l'arbre est occupé depuis plus de 15 min"; exit 1; }

git fetch --quiet origin "$REF" || { echo "fetch $REF failed"; exit 1; }
git checkout --quiet FETCH_HEAD -- \
  deploy/hlflow_ws.py deploy/hlflow.service deploy/hlflow-install.sh \
  deploy/hlflow_effect.py deploy/hlpos_cron.py \
  src/openinterests/intraday/hlflow.py \
  src/openinterests/intraday/hlpos.py \
  src/openinterests/intraday/instruments.py \
  || { echo "checkout failed"; exit 1; }
echo "collector files at $REF $(git rev-parse --short FETCH_HEAD)"

# AVANT le redémarrage, pas après (constat [Q1] du gate) : l'installeur
# sourcé ci-dessous fait déjà le `systemctl restart`, et un daemon qui
# signe sa connexion dans l'intervalle serait horodaté AVANT RESTART_TS
# — faux rouge sur le seul cas où la signature est la seule écriture
# garantie, c'est-à-dire sur une tape calme.
RESTART_TS=$(date -u +%s)

. "$HOME/openinterests/deploy/hlflow-install.sh"

# THE EFFECT CHECK, not the invocation (guardrail 2026-08-03, and the
# R-10 finding: a green job that asserts nothing is a job that watches a
# defect happen).
#
# THE FIRST VERSION OF THIS CHECK WAS SELF-DEFEATING, and the QA gate
# caught it on its own first run. It asked "does data/hlflow_health.json
# exist" — but the OUTGOING daemon's SIGTERM handler writes exactly that
# file on its way out. From the second deploy onward the file is always
# there, always recent, written by the process that just DIED, so a new
# daemon writing nothing would have passed every single time. The check
# built to catch the half-hour-at-zero-bytes would have hidden it.
#
# So the assertion is now on the CONTENT: written AFTER this restart,
# and not a farewell note.
sleep "${HLFLOW_SETTLE_S:-40}"
STATE=$(timeout 10 systemctl --user is-active hlflow.service 2>&1)
echo "hlflow: $STATE"
timeout 10 systemctl --user show hlflow.service \
  -p NRestarts -p MemoryCurrent -p ActiveEnterTimestamp 2>&1 | head -3

[ -f data/hlflow_health.json ] && echo "health: $(cat data/hlflow_health.json)"
# TROIS ISSUES, PAS DEUX (constat [Q3] du gate QA). Le vérificateur peut
# lui-même planter — un ImportError, un venv cassé — et la version
# précédente aurait alors affiché « the daemon is ACTIVE and has produced
# nothing » : une panne du CONTRÔLE déguisée en défaut du CONTRÔLÉ. Le
# code 2 est réservé à « je n'ai pas pu vérifier », qui bloque aussi mais
# ne dit pas la même chose.
EFFECT=0
./.venv/bin/python deploy/hlflow_effect.py "$RESTART_TS"
case "$?" in
  0) EFFECT=1 ;;
  1) EFFECT=0 ;;
  *) EFFECT=x ;;
esac

# The WAL is printed, never gating: these six markets have sessions, and
# a quiet weekend tape is not a fault. The daemon signs its START in the
# health file precisely so silence and death stay distinguishable.
ls -l data/hlwal_*.jsonl 2>/dev/null | head -15 || echo "no WAL yet"

if [ "$STATE" != "active" ]; then
  echo "!! FAILED: the unit is '$STATE', not active"
  exit 1
fi
if [ "$EFFECT" = "x" ]; then
  echo "!! FAILED: the effect CHECKER itself did not run (exit >1)."
  echo "!! This says nothing about the daemon — fix the checker first."
  exit 1
fi
if [ "$EFFECT" != "1" ]; then
  echo "!! FAILED: the daemon is ACTIVE and has produced nothing since"
  echo "!! this restart. That is the exact state this channel exists to"
  echo "!! catch, and it must never leave the job green."
  exit 1
fi
echo "OK: active, and the health record is this daemon's own."
