#!/usr/bin/env bash
# Intraday (Tactical Brief) runner — fired ~13:00 UTC by the intraday
# workflow, just before the New York open. Same hard-reset + DATA_KEEP dance
# as run-daily.sh; OI_PROFILE=intraday routes daily_brief to the tactical
# profile (4h-close triggers, "-tactical" artifact suffix, intraday cards
# cohort). BTC only for v1 — the ETH tactical cohort follows if this one
# generalizes.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

# Serialize runs: the first live day (2026-08-02) saw the delayed 13:00 cron
# land 3 minutes after a manual marker fire — two concurrent generations,
# a duplicate Telegram brief and a near-duplicate card. One at a time.
#
# Pull, then re-exec on the code just pulled — see run-daily.sh for why (git
# replaces this file under the running shell; without the re-exec a runner
# change lands one run late). It sits ABOVE the guards so they too run on
# fresh code. fd 9 survives the exec and the second shell does NOT re-take
# the lock, so it is held continuously across both.
if [ -z "${OI_RUNNER_REEXEC:-}" ]; then
  exec 9>/tmp/oi-intraday.lock
  # ATTENDRE, PAS MOURIR (2026-08-16, premier rouge du report planifie).
  # run-scan.sh (*/5) prend les verrous des runners AVANT que python ne
  # decide s'il est dans sa fenetre, et les garde pendant TOUTE la
  # passe. « 120 s couvrent n'importe quelle passe de scan » etait vrai
  # a son calibrage (2026-08-16) et faux dix jours plus tard : la passe
  # a grossi avec SOL/HYPE/ZEC, les RWA et les familles T6-T8, et le
  # cron de ce runner (13:00, SUR la grille */5) partait a la meme
  # seconde qu'une passe — saut a 13:02:01 pile trois jours de suite
  # (17-19 aout), le produit ne sortant que par le fallback GitHub en
  # derive. Verdict CTO 4/4 (docs/consult/2026-08-21-intraday-lock-
  # race-answers.md) : cron decale hors grille (13:03) ET budget monte
  # a 300 s — le decalage supprime la collision deterministe, le budget
  # absorbe une passe qui gonfle encore. Un VRAI double-run (un runner
  # pendu) depasse toujours 300 s et le saut reste journalise comme la
  # panne qu'il est.
  WAIT_START=$SECONDS
  if ! flock -w 300 9; then
    # LE MÊME CORRECTIF QUE run-daily, ET POUR LA MÊME RAISON. `exit 0`
    # sur un saut rend le cron VERT sans qu'aucun run ait eu lieu : c'est
    # ce qui a rendu la panne des 12-14 août invisible. Les trois runners
    # partagent ce motif ; en corriger un seul laisse les deux autres
    # capables de rejouer l'incident (constat [Q3/Q6] du gate).
    mkdir -p data
    echo "$(date -u +%FT%TZ) intraday-skip: another run holds the lock" \
      >> data/daily_skips.log
    echo "another intraday run is active — skipping"
    exit 75
  fi
  # Observabilite demandee par le round CTO : la duree d'attente reelle
  # est la seule mesure qui recalibrera le budget de 300 s un jour.
  [ $((SECONDS - WAIT_START)) -gt 2 ] && mkdir -p data \
    && echo "$(date -u +%FT%TZ) intraday-lock: waited $((SECONDS - WAIT_START))s" >> data/daily_skips.log
  DATA_KEEP="data/metrics.jsonl data/ratings.jsonl data/levels_outcomes.jsonl data/cards.jsonl data/market_history.jsonl data/shadow_cards.jsonl data/findings.jsonl data/filtered_cards.jsonl data/idea_pool.jsonl data/hlpos_state.json data/gen_budget.json data/dropped_axis_gate.jsonl data/stage7_reads.jsonl data/daily_skips.log $(ls data/hlflow_5m_*.jsonl data/hlwal_*.jsonl data/hlflushed_*.json data/hlpos_*.jsonl 2>/dev/null)"
  for f in $DATA_KEEP; do [ -f "$f" ] && cp -f "$f" "$f.keep"; done
  git fetch --quiet origin main && git reset --hard --quiet origin/main || echo "code update skipped"
  for f in $DATA_KEEP; do [ -f "$f.keep" ] && mv -f "$f.keep" "$f"; done
  export OI_RUNNER_REEXEC=1
  exec bash "$0" "$@"
fi

# DECOMMISSION GUARD (2026-08-31, Vincent's go on the V5.2 partie-13 kill):
# the v4 editorial pipeline is decommissioned. The flag file ships in git,
# so the guard lands via this script's own pull+re-exec on the next cron
# fire. One dated line proves the cron ran (the watchdog reads it as the
# mechanism's observable effect), then we stop before any product work.
if [ -f "deploy/.decommissioned" ]; then
  echo "$(date -u +%FT%TZ) decommissioned: $(basename "$0") exits (V5.2 partie 13)"
  exit 0
fi

# Weekdays only (Vincent 2026-08-02): weekend tape is thin and the reader
# does not day-trade it. Hard guard so stale crons and fallbacks obey too.
if [ "$(date -u +%u)" -gt 5 ]; then
  echo "weekend — day trade brief paused"
  exit 0
fi

# Self-install/refresh the VPS crontab entry (idempotent). GitHub's
# schedule fired 1h39 late on day one — a pre-New York brief that lands
# after the 13:30 UTC open misses its window. The VPS cron (like the 06:30
# swing run) is punctual; the GitHub schedule stays as a $0 fallback
# (skip-if-published). Any older run-intraday line is replaced.
CRON_LINE="3 13 * * 1-5 \$HOME/openinterests/deploy/run-intraday.sh --skip-if-published >> \$HOME/openinterests/data/cron.log 2>&1"
if ! crontab -l 2>/dev/null | grep -qF "$CRON_LINE"; then
  ( crontab -l 2>/dev/null | grep -v "run-intraday.sh"; echo "$CRON_LINE" ) | crontab - \
    && echo "vps crontab entry updated: intraday 13:03 UTC weekdays (off the */5 scan grid)"
fi

# --skip-if-published (cron fires pass it): a delayed schedule must not
# regenerate/resend a tactical brief already published today. Manual marker
# fires omit it — a resend is exactly what they are for.
if [ "${1:-}" = "--skip-if-published" ] \
   && ls "briefs/$(date -u +%F)"-*-tactical.md >/dev/null 2>&1; then
  echo "tactical brief already published today — schedule fire skipped"
  exit 0
fi

set -a
[ -f .env ] && . ./.env
set +a

# LE PRODUIT LECTEUR EST EN SHADOW (Vincent, 2026-08-15 : « Ok avec A »,
# sur la recommandation unanime des quatre voix du comex).
#
# Le fait qui a tranche : le produit lecteur perd -0,473R par trade et un
# controle mecanique 2R le bat (-0,166R). Publier des briefs perdants
# pendant qu'on repare la mesure n'etait defendable pour aucun siege.
#
# CE QUI CONTINUE : la generation, le gate, le lint, l'ecriture dans
# briefs/, l'EMISSION et la RESOLUTION des cartes (le R continue de
# s'accumuler, c'est la condition pour que le compteur de la phase 4
# demarre), le dashboard, le panel, le smoke, le bot AGENT. Seul le bot
# BRIEF se tait.
#
# SORTIE : quand le maillon selection est mesure proprement (phase 1
# reparee, phase 2 pre-enregistree). Arbitrage de Vincent, jamais de
# l'agent. Pour republier : supprimer la ligne ci-dessous.
#
# Ici et pas dans .env : une decision produit se lit dans le depot, pas
# dans un fichier de secrets que personne ne relit.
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

# LE FLUX DES SETUPS X, FENÊTRE PRÉ-NEW YORK (2026-08-23, « Ok go » de
# Vincent) : le deuxième tir quotidien, là où l'intraday du jour se
# publie. Jours de semaine par construction (ce runner l'est). ~$0.07.
PYTHONPATH=src ./.venv/bin/python analysis/x_setups.py \
  --window 1300 --write >> data/cron.log 2>&1 || true

mkdir -p data
echo "=== $(date -u +%Y-%m-%dT%H:%MZ) intraday run ===" >> data/cron.log
OI_PROFILE=intraday OI_ASSETS=BTC PYTHONPATH=src ./.venv/bin/python scripts/daily_brief.py >> data/cron.log 2>&1

# Auto-panel, tactical scope only (2026-08-01, Vincent: "le panel doit tout
# couvrir") — the tactical context (4h close, session structure, 0.2R
# friction) replaces the swing constraints; the swing panel runs at 06:30.
if ls briefs/"$(date -u +%F)"-*-tactical.md 2>/dev/null | grep -v -- '-panel-' | grep -q .; then
  echo "--- auto-panel tactical $(date -u +%H:%MZ) ---" >> data/cron.log
  PYTHONPATH=src ./.venv/bin/python analysis/panel.py --products tactical --assets BTC >> data/cron.log 2>&1 || true
  # Merge the round's findings into the register (2026-08-07). The panel
  # is worth what the correction loop is worth: without this the register
  # is a snapshot someone has to remember to write, and nobody does.
  # ITS OWN ROUND ID, and only its own file: the register folds a round in
  # exactly once, so sharing the bare date with the 06:30 runner meant one
  # of the two days' halves was always dropped at fold-in.
  PYTHONPATH=src ./.venv/bin/python analysis/findings.py --ingest \
    briefs/"$(date -u +%F)"-panel-*-tactical.md \
    --date "$(date -u +%F)-tactical" \
    >> data/cron.log 2>&1 || true
fi
