#!/usr/bin/env bash
# One-shot setup for a fresh Ubuntu EU VPS (runs the daily brief Mon–Fri 06:30 UTC).
#
# The repo is private, so clone it first (with the token), then run this script.
# On the VPS, paste this whole block (with your four real values):
#
#   export GITHUB_TOKEN=github_pat_xxx
#   export ANTHROPIC_API_KEY=sk-ant-xxx
#   export TELEGRAM_BOT_TOKEN=8942237957:xxx
#   export TELEGRAM_CHAT_ID=601661390
#   git clone "https://$GITHUB_TOKEN@github.com/vsalamand/openinterests.git" ~/openinterests
#   bash ~/openinterests/deploy/vps-setup.sh
#
# GITHUB_TOKEN = a fine-grained PAT with READ access to the openinterests repo (contents: read).
set -euo pipefail

: "${GITHUB_TOKEN:?set GITHUB_TOKEN (fine-grained PAT, read-only on the repo)}"
: "${ANTHROPIC_API_KEY:?set ANTHROPIC_API_KEY}"
: "${TELEGRAM_BOT_TOKEN:?set TELEGRAM_BOT_TOKEN}"
: "${TELEGRAM_CHAT_ID:?set TELEGRAM_CHAT_ID}"

echo "→ timezone UTC + packages"
sudo timedatectl set-timezone UTC || true
sudo apt-get update -y
sudo apt-get install -y python3 python3-venv git cron
sudo systemctl enable --now cron || true

REPO="$HOME/openinterests"
if [ ! -d "$REPO/.git" ]; then
  echo "→ cloning repo"
  git clone "https://${GITHUB_TOKEN}@github.com/vsalamand/openinterests.git" "$REPO"
fi
cd "$REPO"

echo "→ python venv + deps (PINNED — deploy/requirements.txt is the record)"
python3 -m venv .venv
./.venv/bin/pip install --quiet -r deploy/requirements.txt
# Playwright's chromium is a separate one-time download (plan charts).
./.venv/bin/playwright install chromium >/dev/null 2>&1 || true

echo "→ writing .env (chmod 600, gitignored)"
umask 077
cat > .env <<EOF
ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}
TELEGRAM_BOT_TOKEN=${TELEGRAM_BOT_TOKEN}
TELEGRAM_CHAT_ID=${TELEGRAM_CHAT_ID}
EOF
chmod +x deploy/run-daily.sh

echo "→ installing cron (daily 06:33 UTC, off the */5 scan grid)"
CRON="33 6 * * * $REPO/deploy/run-daily.sh >> $REPO/data/cron.log 2>&1"
( crontab -l 2>/dev/null | grep -v 'run-daily.sh' ; echo "$CRON" ) | crontab -

echo ""
echo "✅ Setup complete."
echo "   Cron:  $CRON"
echo "   Test it right now:"
echo "     $REPO/deploy/run-daily.sh && tail -n 20 $REPO/data/cron.log"
echo "   You should get a brief in Telegram, and the log should end with 'run: sent=True'."
