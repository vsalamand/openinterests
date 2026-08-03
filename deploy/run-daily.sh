#!/usr/bin/env bash
# Cron target — runs one OpenInterests daily brief from this (EU) host.
# Loads secrets from the repo-root .env, then runs the orchestrator, appending
# all output to data/cron.log. Called by the crontab entry that vps-setup.sh adds.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

# Pick up the latest code before running, so changes you push (e.g. from Claude
# Code on mobile) take effect on the next brief. briefs/ and .env are gitignored,
# but the runtime data files (metrics/ratings/offset) are TRACKED in git — a
# hard reset would wipe the rows appended by previous local runs. Carry them
# across the code update: the local copy wins.
DATA_KEEP="data/metrics.jsonl data/ratings.jsonl data/telegram_offset.json data/levels_outcomes.jsonl data/cards.jsonl data/market_history.jsonl data/telegram_messages.jsonl data/telegram_offset_BTC.json data/telegram_offset_ETH.json data/shadow_cards.jsonl"
for f in $DATA_KEEP; do [ -f "$f" ] && cp -f "$f" "$f.keep"; done
git fetch --quiet origin main && git reset --hard --quiet origin/main || echo "code update skipped"
for f in $DATA_KEEP; do [ -f "$f.keep" ] && mv -f "$f.keep" "$f"; done

# Secrets: ANTHROPIC_API_KEY / TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID
set -a
[ -f .env ] && . ./.env
set +a

mkdir -p data
echo "=== $(date -u +%Y-%m-%dT%H:%MZ) run ===" >> data/cron.log
PYTHONPATH=src ./.venv/bin/python scripts/daily_brief.py >> data/cron.log 2>&1

# Auto-panel (2026-08-01, Vincent): every FULL brief published today gets the
# multi-AI review automatically — no marker needed. Conclusions persist in
# briefs/{date}-panel-{asset}.md (delta vs the prior round) and cron.log.
# Check-in days write no brief .md for today -> skipped, $0. Throttle later
# once quality plateaus ("on limitera le panel auto quand la qualité sera là").
if ls briefs/"$(date -u +%F)"-*.md 2>/dev/null | grep -v -- '-panel-\|-tactical' | grep -q .; then
  echo "--- auto-panel $(date -u +%H:%MZ) ---" >> data/cron.log
  PYTHONPATH=src ./.venv/bin/python analysis/panel.py --products swing >> data/cron.log 2>&1 || true
fi
