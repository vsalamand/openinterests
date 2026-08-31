#!/bin/bash
# Experiment #3 stage C — installe les crons du shadow M1-C1 + archivage.
# Idempotent. Exécuté sur le VPS (runner auto-hébergé ou SSH).
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
C1="5 0,4,8,12,16,20 * * * cd $REPO && python3 scripts/shadow_m1c1.py >> data/cron.log 2>&1"
C2="10 6 * * * cd $REPO && python3 scripts/archive_hl.py candles >> data/cron.log 2>&1 && python3 scripts/archive_hl.py funding >> data/cron.log 2>&1"
C3="15 * * * * cd $REPO && python3 scripts/archive_hl.py snapshot >> data/cron.log 2>&1"
( crontab -l 2>/dev/null | grep -v 'shadow_m1c1.py' | grep -v 'archive_hl.py' ; \
  echo "$C1"; echo "$C2"; echo "$C3" ) | crontab -
echo "crons exp3 installés :"
crontab -l | grep -E "shadow_m1c1|archive_hl"
# premier cycle immédiat = activation T_shadow journalisée
cd "$REPO" && python3 scripts/shadow_m1c1.py
echo "T_shadow :"
grep t_shadow data/shadow_m1c1.jsonl | tail -1
