#!/usr/bin/env bash
# Post-close event check (~00:10 UTC) — regenerates the brief IMMEDIATELY
# when a daily close broke a standing swing trigger; $0 and silent otherwise.
# Same code-update + data-keep dance as run-daily.sh.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

# Pull, then re-exec on the code just pulled — see run-daily.sh for why
# (git replaces this file under the running shell; without the re-exec a
# runner change lands one run late). fd 9 survives the exec, so the lock is
# held continuously across both shells.
if [ -z "${OI_RUNNER_REEXEC:-}" ]; then
  # Same lock as run-daily.sh: an event regen must not race a marker fire —
  # both share the working tree and the DATA_KEEP cp/mv dance.
  exec 9>/tmp/oi-daily.lock
  # ATTENDRE, PAS MOURIR (2026-08-16, premier rouge du report planifie).
  # run-scan.sh (*/5) prend les verrous des runners AVANT que python ne
  # decide s'il est dans sa fenetre : quelques secondes de demarrage
  # toutes les 5 minutes. Le cron de ce runner tire a :30 pile — un
  # flock -n perdait la course et sautait le RUN DU JOUR entier (c'est
  # arrive le 16 aout : page servie figee, pas de check-in, pas de
  # market_history). Budget monte de 120 a 300 s le 2026-08-21 (verdict
  # CTO 4/4, docs/consult/2026-08-21-intraday-lock-race-answers.md) :
  # la passe de scan a grossi avec SOL/HYPE/ZEC/RWA/T6-T8 et depassait
  # 120 s. Un VRAI double-run (un runner pendu) depasse toujours ce
  # delai et le saut reste journalise comme la panne qu'il est.
  WAIT_START=$SECONDS
  if ! flock -w 300 9; then
    # LE MÊME CORRECTIF QUE run-daily, ET POUR LA MÊME RAISON. `exit 0`
    # sur un saut rend le cron VERT sans qu'aucun run ait eu lieu : c'est
    # ce qui a rendu la panne des 12-14 août invisible. Les trois runners
    # partagent ce motif ; en corriger un seul laisse les deux autres
    # capables de rejouer l'incident (constat [Q3/Q6] du gate).
    mkdir -p data
    echo "$(date -u +%FT%TZ) eventcheck-skip: another run holds the lock" \
      >> data/daily_skips.log
    echo "another daily/eventcheck run is active — skipping"
    exit 75
  fi
  [ $((SECONDS - WAIT_START)) -gt 2 ] && mkdir -p data \
    && echo "$(date -u +%FT%TZ) eventcheck-lock: waited $((SECONDS - WAIT_START))s" >> data/daily_skips.log
  DATA_KEEP="data/metrics.jsonl data/ratings.jsonl data/levels_outcomes.jsonl data/cards.jsonl data/market_history.jsonl data/shadow_cards.jsonl data/findings.jsonl data/filtered_cards.jsonl data/idea_pool.jsonl data/hlpos_state.json data/gen_budget.json data/dropped_axis_gate.jsonl data/stage7_reads.jsonl data/daily_skips.log $(ls data/hlflow_5m_*.jsonl data/hlwal_*.jsonl data/hlflushed_*.json data/hlpos_*.jsonl 2>/dev/null)"
  for f in $DATA_KEEP; do [ -f "$f" ] && cp -f "$f" "$f.keep"; done
  git fetch --quiet origin main && git reset --hard --quiet origin/main || echo "code update skipped"
  for f in $DATA_KEEP; do [ -f "$f.keep" ] && mv -f "$f.keep" "$f"; done
  export OI_RUNNER_REEXEC=1
  exec bash "$0" "$@"
fi

# DECOMMISSION GUARD (2026-08-31): v4 pipeline decommissioned — V5.2 p.13.
if [ -f "$(dirname "$0")/.decommissioned" ]; then
  echo "$(date -u +%FT%TZ) decommissioned: $(basename "$0") exits (V5.2 partie 13)"
  exit 0
fi

set -a
[ -f .env ] && . ./.env
set +a

# LE PRODUIT LECTEUR EST EN SHADOW (Vincent, 2026-08-15 : « Ok avec A »).
#
# CE RUNNER PUBLIE UN BRIEF COMPLET : une cloture qui casse un trigger
# permanent declenche tout le pipeline, de nuit. Il etait absent du
# premier armement, et le controle de parite ne regardait que
# run-daily/run-intraday — donc la decision « le lecteur ne recoit plus
# de brief perdant » avait un trou que rien de vert ne signalait
# (constat [Q4] du gate QA). C'est exactement le defaut « shadow qui ne
# coupe rien » que le meme lot venait de fermer ailleurs.
#
# SORTIE : voir deploy/run-daily.sh. Pour republier, supprimer la ligne
# ci-dessous DANS LES TROIS runners — health_check echoue sinon.
export OI_SHADOW=1
# LE CRAN ZERO (Vincent, 2026-08-16 : « je veux qu'on passe a zero a
# moins que ca empeche de faire tourner l'agent de trading ») : en
# shadow, la generation Sonnet, le judge et les panels payaient encore
# ~30-45 $/mois pour des briefs sans destinataire. Ce cran les coupe ;
# l'agent de trading (scan, cartes, chaine R, etape 7, calibration,
# dashboard, bot AGENT) ne consomme aucun LLM et continue tel quel.
# Inerte sans OI_SHADOW=1. A la sortie du shadow, supprimer LES DEUX
# lignes dans les trois runners.
export OI_SHADOW_ZERO=1

mkdir -p data
echo "=== $(date -u +%Y-%m-%dT%H:%MZ) event check ===" >> data/cron.log
PYTHONPATH=src ./.venv/bin/python scripts/event_check.py >> data/cron.log 2>&1
