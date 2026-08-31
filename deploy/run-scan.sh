#!/usr/bin/env bash
# Intraday-2.1 detection runner (docs/INTRADAY-2.1-LAUNCH.md): every 5
# minutes, window-guarded in the script itself ($0, no LLM). Installed
# into the VPS crontab by run-daily.sh, like the smoke line. flock keeps
# overlapping passes from double-emitting.
#
# It also writes straight into data/cards.jsonl and data/filtered_cards.jsonl
# (weekly review, 2026-08-09) — the same two files run-daily.sh/run-
# intraday.sh/run-eventcheck.sh cp-then-reset-hard-then-mv on every fire.
# The */5 schedule is guaranteed to land inside that window on any day
# run-intraday.sh (13:00 UTC) or run-eventcheck.sh (00:10 UTC) fires, and a
# scan append landing between their cp and mv is silently discarded by the
# final mv — exactly the funding_fade/witness cards the N=30/N=40 kill-or-
# freeze decision counts on. Hold BOTH of their locks (non-blocking) before
# writing anything: a busy slot just skips this pass, the next one 5
# minutes later picks it back up, and nothing is ever lost silently.
#
# ET UN SAUT SE JOURNALISE. TROUVÉ 2026-08-23 : les trois `flock -n ...
# || exit 0` ci-dessous sortaient en silence, sans une ligne nulle part.
# Le commentaire au-dessus affirme « nothing is ever lost silently » — et
# c'est faux dès qu'un verrou reste tenu : chaque passe des */5 sort à 0,
# l'étape 1 de l'agent (celle qui trouve les candidats, donc la seule
# avec l'étape 4 à produire du R) s'arrête net, et rien ne l'écrit. C'est
# mot pour mot l'incident du verrou intraday, cinq jours muets, sur la
# seule étape que le shadow zéro laisse tourner.
# Journalisé comme les trois runners, dans le MÊME fichier : une ligne
# `scan-skip:` horodatée par passe sautée. Information seulement — aucun
# seuil n'est posé ici : à */5 la bonne barre n'est pas celle des runners
# quotidiens, et toute barre qui REFUSE quelque chose est l'arbitrage de
# Vincent (clause du 2026-08-12).
_skip() {
  mkdir -p "$HOME/openinterests/data"
  echo "$(date -u +%FT%TZ) scan-skip: $1" \
    >> "$HOME/openinterests/data/daily_skips.log"
  exit 0
}
set -u
cd "$HOME/openinterests" || exit 0

# DECOMMISSION GUARD (2026-08-31): v4 pipeline decommissioned — V5.2 p.13.
if [ -f "$(dirname "$0")/.decommissioned" ]; then
  echo "$(date -u +%FT%TZ) decommissioned: $(basename "$0") exits (V5.2 partie 13)"
  exit 0
fi
exec 9>"$HOME/openinterests/data/.scan.lock"
flock -n 9 || _skip "another scan pass holds data/.scan.lock"
exec 7>/tmp/oi-daily.lock
flock -n 7 || _skip "a daily run holds /tmp/oi-daily.lock"
exec 8>/tmp/oi-intraday.lock
flock -n 8 || _skip "an intraday run holds /tmp/oi-intraday.lock"
set -a
[ -f .env ] && . ./.env
set +a
PYTHONPATH=src ./.venv/bin/python scripts/intraday_scan.py \
  >> "$HOME/openinterests/data/cron.log" 2>&1
