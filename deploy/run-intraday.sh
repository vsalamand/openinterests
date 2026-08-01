#!/usr/bin/env bash
# Intraday (Tactical Brief) runner — fired ~13:00 UTC by the intraday
# workflow, just before the New York open. Same hard-reset + DATA_KEEP dance
# as run-daily.sh; OI_PROFILE=intraday routes daily_brief to the tactical
# profile (4h-close triggers, "-tactical" artifact suffix, intraday cards
# cohort). BTC only for v1 — the ETH tactical cohort follows if this one
# generalizes. No auto-panel here: the panel's product constraints are the
# swing brief's; the tactical panel comes with its own context later.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

DATA_KEEP="data/metrics.jsonl data/ratings.jsonl data/telegram_offset.json data/levels_outcomes.jsonl data/cards.jsonl data/market_history.jsonl data/telegram_messages.jsonl data/telegram_offset_BTC.json data/telegram_offset_ETH.json"
for f in $DATA_KEEP; do [ -f "$f" ] && cp -f "$f" "$f.keep"; done
git fetch --quiet origin main && git reset --hard --quiet origin/main || echo "code update skipped"
for f in $DATA_KEEP; do [ -f "$f.keep" ] && mv -f "$f.keep" "$f"; done

set -a
[ -f .env ] && . ./.env
set +a

mkdir -p data
echo "=== $(date -u +%Y-%m-%dT%H:%MZ) intraday run ===" >> data/cron.log
OI_PROFILE=intraday OI_ASSETS=BTC PYTHONPATH=src ./.venv/bin/python scripts/daily_brief.py >> data/cron.log 2>&1
