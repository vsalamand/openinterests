#!/usr/bin/env bash
# Intraday-2.1 detection runner (docs/INTRADAY-2.1-LAUNCH.md): every 5
# minutes, window-guarded in the script itself ($0, no LLM). Installed
# into the VPS crontab by run-daily.sh, like the smoke line. flock keeps
# overlapping passes from double-emitting.
set -u
cd "$HOME/openinterests" || exit 0
exec 9>"$HOME/openinterests/data/.scan.lock"
flock -n 9 || exit 0
set -a
[ -f .env ] && . ./.env
set +a
PYTHONPATH=src ./.venv/bin/python scripts/intraday_scan.py \
  >> "$HOME/openinterests/data/cron.log" 2>&1
