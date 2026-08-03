#!/usr/bin/env bash
# Post-close event check (~00:10 UTC) — regenerates the brief IMMEDIATELY
# when a daily close broke a standing swing trigger; $0 and silent otherwise.
# Same code-update + data-keep dance as run-daily.sh.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

DATA_KEEP="data/metrics.jsonl data/ratings.jsonl data/telegram_offset.json data/levels_outcomes.jsonl data/cards.jsonl data/market_history.jsonl data/telegram_messages.jsonl data/telegram_offset_BTC.json data/telegram_offset_ETH.json data/shadow_cards.jsonl"
for f in $DATA_KEEP; do [ -f "$f" ] && cp -f "$f" "$f.keep"; done
git fetch --quiet origin main && git reset --hard --quiet origin/main || echo "code update skipped"
for f in $DATA_KEEP; do [ -f "$f.keep" ] && mv -f "$f.keep" "$f"; done

set -a
[ -f .env ] && . ./.env
set +a

mkdir -p data
echo "=== $(date -u +%Y-%m-%dT%H:%MZ) event check ===" >> data/cron.log
PYTHONPATH=src ./.venv/bin/python scripts/event_check.py >> data/cron.log 2>&1
