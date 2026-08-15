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
  if ! flock -n 9; then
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
  DATA_KEEP="data/metrics.jsonl data/ratings.jsonl data/levels_outcomes.jsonl data/cards.jsonl data/market_history.jsonl data/shadow_cards.jsonl data/findings.jsonl data/filtered_cards.jsonl data/idea_pool.jsonl data/hlpos_state.json data/gen_budget.json data/dropped_axis_gate.jsonl data/daily_skips.log $(ls data/hlflow_5m_*.jsonl data/hlwal_*.jsonl data/hlflushed_*.json data/hlpos_*.jsonl 2>/dev/null)"
  for f in $DATA_KEEP; do [ -f "$f" ] && cp -f "$f" "$f.keep"; done
  git fetch --quiet origin main && git reset --hard --quiet origin/main || echo "code update skipped"
  for f in $DATA_KEEP; do [ -f "$f.keep" ] && mv -f "$f.keep" "$f"; done
  export OI_RUNNER_REEXEC=1
  exec bash "$0" "$@"
fi

set -a
[ -f .env ] && . ./.env
set +a

mkdir -p data
echo "=== $(date -u +%Y-%m-%dT%H:%MZ) event check ===" >> data/cron.log
PYTHONPATH=src ./.venv/bin/python scripts/event_check.py >> data/cron.log 2>&1
