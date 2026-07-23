#!/usr/bin/env bash
# Cron target — runs one OpenInterests daily brief from this (EU) host.
# Loads secrets from the repo-root .env, then runs the orchestrator, appending
# all output to data/cron.log. Called by the crontab entry that vps-setup.sh adds.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

# Pick up the latest code before running, so changes you push (e.g. from Claude
# Code on mobile) take effect on the next brief. Runtime data + .env are
# gitignored, so a hard reset never touches them.
git fetch --quiet origin main && git reset --hard --quiet origin/main || echo "code update skipped"

# Secrets: ANTHROPIC_API_KEY / TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID
set -a
[ -f .env ] && . ./.env
set +a

mkdir -p data
echo "=== $(date -u +%Y-%m-%dT%H:%MZ) run ===" >> data/cron.log
PYTHONPATH=src ./.venv/bin/python scripts/daily_brief.py >> data/cron.log 2>&1
