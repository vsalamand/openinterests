#!/usr/bin/env bash
# Cron target — runs one OpenInterests daily brief from this (EU) host.
# Loads secrets from the repo-root .env, then runs the orchestrator, appending
# all output to data/cron.log. Called by the crontab entry that vps-setup.sh adds.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

# PULL, THEN RE-EXEC (2026-08-07). `git reset --hard` REPLACES this file
# while bash is still reading it: the running shell keeps reading the old
# inode and finishes the run on the PREVIOUS version of this script, so
# every runner change landed one run late. That is how the check-in panel,
# merged at 09:24, was still missing from the 09:35 run's product list —
# a green job with a stale effect, the exact class the guardrails exist to
# kill. Everything below the re-exec therefore runs the code just pulled.
# fd 9 survives the exec, so the lock is held continuously — no window for
# a second run to slip in between the two shells.
if [ -z "${OI_RUNNER_REEXEC:-}" ]; then
  # Serialize runs (audit 2026-08-03): a marker fire landing minutes from
  # the 06:30 cron would race the DATA_KEEP cp/mv dance below and silently
  # drop rows appended by the other run. Same pattern as run-intraday.sh.
  exec 9>/tmp/oi-daily.lock
  # ATTENDRE, PAS MOURIR (2026-08-16, premier rouge du report planifie).
  # run-scan.sh (*/5) prend les verrous des runners AVANT que python ne
  # decide s'il est dans sa fenetre : quelques secondes de demarrage
  # toutes les 5 minutes. Le cron de ce runner tire a :30 pile — un
  # flock -n perdait la course et sautait le RUN DU JOUR entier (c'est
  # arrive le 16 aout : page servie figee, pas de check-in, pas de
  # market_history). Budget monte de 120 a 300 s le 2026-08-21 (verdict
  # CTO 4/4, docs/consult/2026-08-21-intraday-lock-race-answers.md) :
  # la passe de scan a grossi avec SOL/HYPE/ZEC/RWA/T6-T8 et depassait
  # 120 s. Un VRAI double-run (un runner pendu) depasse toujours ce
  # delai et le saut reste journalise comme la panne qu'il est.
  WAIT_START=$SECONDS
  if ! flock -w 300 9; then
    # LE SKIP EST UNE PANNE, PAS UN NON-ÉVÉNEMENT.
    #
    # TROUVÉ LE 2026-08-14, ET IL DURAIT DEPUIS DEUX JOURS : le dernier
    # run quotidien réel date du 12 août. Le verrou est resté tenu, le
    # cron a tiré chaque matin, ce bloc a écrit « skipping » et est
    # sorti en ZÉRO — donc cron vert, job vert, et AUCUN brief produit.
    # Pendant ce temps j'auditais le gate QA.
    #
    # C'est la classe de défaut de cette semaine appliquée au produit
    # lui-même : rien n'était faux, tout était muet. Un saut est
    # LÉGITIME (deux runs qui se croisent) ; un saut RÉPÉTÉ est une
    # panne, et rien ne les distinguait.
    #
    # Trace horodatée que `health_check` lit, et sortie NON NULLE.
    mkdir -p data
    echo "$(date -u +%FT%TZ) daily-skip: another run holds /tmp/oi-daily.lock" \
      >> data/daily_skips.log
    echo "another daily run is active — skipping" >> data/cron.log
    exit 75
  fi
  [ $((SECONDS - WAIT_START)) -gt 2 ] && mkdir -p data \
    && echo "$(date -u +%FT%TZ) daily-lock: waited $((SECONDS - WAIT_START))s" >> data/daily_skips.log
  # Pick up the latest code before running, so changes you push (e.g. from
  # Claude Code on mobile) take effect on the next brief. briefs/ and .env
  # are gitignored, but some runtime data files are TRACKED in git — a hard
  # reset would wipe the rows appended by previous local runs. Carry them
  # across the code update: the local copy wins.
  DATA_KEEP="data/metrics.jsonl data/ratings.jsonl data/levels_outcomes.jsonl data/cards.jsonl data/market_history.jsonl data/shadow_cards.jsonl data/findings.jsonl data/filtered_cards.jsonl data/idea_pool.jsonl data/daily_skips.log data/hlpos_state.json data/gen_budget.json data/dropped_axis_gate.jsonl data/stage7_reads.jsonl $(ls data/hlflow_5m_*.jsonl data/hlwal_*.jsonl data/hlflushed_*.json data/hlpos_*.jsonl 2>/dev/null)"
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

# Self-install/refresh the VPS crontab entry (idempotent, audit 2026-08-03):
# vps-setup.sh used to install a weekdays-only line while the product
# promises daily check-ins ("checks continue daily") — after a VPS rebuild
# the weekend archive rows and check-ins would silently vanish. Like
# run-intraday.sh, the runner heals its own schedule on every fire.
CRON_LINE="33 6 * * * \$HOME/openinterests/deploy/run-daily.sh >> \$HOME/openinterests/data/cron.log 2>&1"
if ! crontab -l 2>/dev/null | grep -qF "$CRON_LINE"; then
  ( crontab -l 2>/dev/null | grep -v "run-daily.sh"; echo "$CRON_LINE" ) | crontab - \
    && echo "vps crontab entry updated: daily 06:33 UTC (off the */5 scan grid)"
fi

# THE HYPERLIQUID FLOW COLLECTOR — install, refresh, restart.
# Shared with restart-hlflow.sh (the on-demand channel) so the two never
# drift apart. Everything about WHY lives in that script.
. "$HOME/openinterests/deploy/hlflow-install.sh"

# End-to-end smoke on REAL data, 05:30 UTC — an hour before the product
# goes out (2026-08-07). Every unit test drives fakes; live state has the
# shapes the market actually produces, and each of those reached the reader
# through a fully green suite. Own cron line so a failure is visible even
# on a day the brief does not run.
SMOKE_LINE="30 5 * * * cd \$HOME/openinterests && PYTHONPATH=src ./.venv/bin/python deploy/smoke.py >> \$HOME/openinterests/data/cron.log 2>&1"
if ! crontab -l 2>/dev/null | grep -qF "$SMOKE_LINE"; then
  ( crontab -l 2>/dev/null | grep -v "deploy/smoke.py"; echo "$SMOKE_LINE" ) | crontab - \
    && echo "vps crontab entry updated: smoke 05:30 UTC"
fi

# LE WATCHDOG D'EXÉCUTION (phase 0d, docs/PRODUIT-ROADMAP.md) : pour
# chaque mécanisme vivant, la date de son dernier EFFET observable —
# rouge au-delà de 48 h, alerte « message du matin » sur le bot AGENT.
# Sur le VPS et pas dans un workflow : l'instrument qui détecte les
# défauts de liaison ne peut pas dépendre d'une machine hors de celle
# qu'il surveille (invariant 6). 07:40 : après le run de 06:33, avant le
# report de 07:45 — et sans verrou, il est en lecture seule.
WATCHDOG_LINE="40 7 * * * cd \$HOME/openinterests && PYTHONPATH=src ./.venv/bin/python deploy/watchdog.py >> \$HOME/openinterests/data/cron.log 2>&1"
if ! crontab -l 2>/dev/null | grep -qF "$WATCHDOG_LINE"; then
  ( crontab -l 2>/dev/null | grep -v "deploy/watchdog.py"; echo "$WATCHDOG_LINE" ) | crontab - \
    && echo "vps crontab entry updated: watchdog 07:40 UTC"
fi

# Intraday-2.1 detection runner (docs/INTRADAY-2.1-LAUNCH.md): every 5
# minutes — the script window-guards itself (07-21 UTC weekdays + the
# 00:00 funding window) and exits in milliseconds otherwise. $0, no LLM.
SCAN_LINE="*/5 * * * * bash \$HOME/openinterests/deploy/run-scan.sh"
if ! crontab -l 2>/dev/null | grep -qF "$SCAN_LINE"; then
  ( crontab -l 2>/dev/null | grep -v "deploy/run-scan.sh"; echo "$SCAN_LINE" ) | crontab - \
    && echo "vps crontab entry updated: intraday-2.1 scan */5"
fi

# Secrets: ANTHROPIC_API_KEY / TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID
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

mkdir -p data
echo "=== $(date -u +%Y-%m-%dT%H:%MZ) run ===" >> data/cron.log
PYTHONPATH=src ./.venv/bin/python scripts/daily_brief.py >> data/cron.log 2>&1

# Auto-panel (2026-08-01, Vincent): every FULL brief published today gets the
# multi-AI review automatically — no marker needed. Conclusions persist in
# briefs/{date}-panel-{asset}.md (delta vs the prior round) and cron.log.
# Check-in days write no brief .md for today -> skipped, $0. Throttle later
# once quality plateaus ("on limitera le panel auto quand la qualité sera là").
# The agent digest is also a {date}-*.md file: without excluding it the
# guard fires on CHECK-IN days (2026-08-07: a full panel round re-reviewed
# yesterday's briefs, ~$0.15 and a polluted delta chain). health_check.py
# got this exclusion when the digest shipped; this glob did not.
# The panel now covers the check-in too (2026-08-07, Vincent: "le check-in
# aussi doit être évalué par le panel"), so it fires EVERY day; the
# panel itself skips any derived product that produced nothing today.
if true; then
  echo "--- auto-panel $(date -u +%H:%MZ) ---" >> data/cron.log
  PYTHONPATH=src ./.venv/bin/python analysis/panel.py --products swing,agent,checkin,dashboard >> data/cron.log 2>&1 || true
  # Merge the round's findings into the register (2026-08-07). The panel
  # is worth what the correction loop is worth: without this the register
  # is a snapshot someone has to remember to write, and nobody does.
  # ITS OWN ROUND ID, and only its own files. Both scheduled runners
  # ingested under the bare date, and the register folds a round in exactly
  # once — so an `--apply` between 06:30 and 13:05 silently dropped every
  # tactical finding of that day. The glob excludes the tactical panel too:
  # a re-run of this script after 13:05 would otherwise file the day-trade
  # findings inside the swing round.
  PYTHONPATH=src ./.venv/bin/python analysis/findings.py --ingest \
    $(ls briefs/"$(date -u +%F)"-panel-*.md 2>/dev/null | grep -v -- '-tactical') \
    --date "$(date -u +%F)-swing" \
    >> data/cron.log 2>&1 || true
fi

# LE CONTRÔLE D'EFFET DU COLLECTEUR, SUR LE CHEMIN QUOTIDIEN.
#
# Constat [Q1/Q6] du gate QA : le contrôle bâti pour attraper « le
# daemon tourne et n'a rien écrit » — le défaut du 13 août lui-même —
# n'existait que sur le canal MANUEL. Le redémarrage de 06:30, qui est
# le chemin NOMINAL et sans surveillance, redémarrait le même daemon
# par le même installeur SANS aucune vérification. C'était la
# configuration exacte de l'incident.
#
# Placé ICI, après le brief : la fenêtre de décantation ne doit pas
# retarder le produit. Et NON BLOQUANT — le brief est déjà parti, faire
# échouer le runner maintenant ne réparerait rien et apprendrait à
# ignorer son code de sortie. Ce qui compte est que ce soit ÉCRIT dans
# cron.log ET dans l'état que health_check lit.
if [ -n "${HLFLOW_RESTART_TS:-}" ]; then
  sleep "${HLFLOW_SETTLE_S:-45}"
  PYTHONPATH=src ./.venv/bin/python deploy/hlflow_effect.py \
    "$HLFLOW_RESTART_TS" >> data/cron.log 2>&1 \
    || echo "!! hlflow: le daemon tourne et n'a RIEN écrit depuis le \
redémarrage de ce run" >> data/cron.log
fi

# The weekly 10x pass (Vincent 2026-08-08): Friday, after the dashboard —
# one idea per voice per product, into briefs/{date}-tenx.md. It feeds the
# idea queue (docs/BACKLOG.md), never a mid-version change (versioned
# iteration, 2026-08-09 — adopted via its own pre-registered ruleset
# bump). The defect lenses converge on zero; this is the lens that asks
# the other question.
if [ "$(date -u +%u)" = "5" ]; then
  echo "--- tenx pass $(date -u +%H:%MZ) ---" >> data/cron.log
  PYTHONPATH=src ./.venv/bin/python analysis/panel.py --tenx >> data/cron.log 2>&1 || true
fi

# --------------------------------------------------------------- STAGE 1
# DISCOVERY, in production. The R chain's own measurement (2026-08-13)
# named the binding constraint and it is not selection quality: 0.50
# selected setups a day on intraday-2.2, 0.00 on 2.4 and 2.5. Stage 4's
# pre-registered read comes out at N=1 against a floor of 40, the journal
# harvest finds no anomaly because the journal is too small, and no
# portfolio policy refuses anything because at that throughput the book is
# never full. Every downstream stage is starved by the same number.
#
# And stage 1 was the ONE stage with no production wiring at all — two
# built sources that only ever ran when someone typed the command.
#
#   harvest.py   — our own journal's anomalies. $0, no LLM, every day.
#   harvest_x.py — the X source via Grok. MEASURED at $0.069 a call on
#                  the first production-shaped run (4 attributed
#                  mechanisms, 18 citations), so ~22 weekday calls a
#                  month is about $1.50 against the ~$50 cap. WEEKDAYS
#                  ONLY (Vincent, 2026-08-12: « les requêtes ne tournent
#                  évidemment pas le week-end non plus »). Removable by
#                  deleting this block.
#
# Both `|| true`: discovery never blocks a product, and a dead xAI key must
# cost the morning brief nothing.
echo "--- stage 1 harvest $(date -u +%H:%MZ) ---" >> data/cron.log
PYTHONPATH=src ./.venv/bin/python analysis/harvest.py \
  --journal data/filtered_cards.jsonl --write >> data/cron.log 2>&1 || true
if [ "$(date -u +%u)" -le 5 ]; then
  PYTHONPATH=src ./.venv/bin/python analysis/harvest_x.py \
    --write >> data/cron.log 2>&1 || true
fi
# La SECONDE question figée (2026-08-23, Vincent : « il y a probablement
# des setups spéciales week-end à chercher ») : le lundi seulement, sur
# le week-end qui vient de passer. ~$0.07/semaine. La question
# quotidienne et sa fenêtre du lundi (décision du 2026-08-12) restent
# intactes — les deux moissons coexistent, chacune figée à sa date.
if [ "$(date -u +%u)" -eq 1 ]; then
  PYTHONPATH=src ./.venv/bin/python analysis/harvest_x.py \
    --focus weekend --write >> data/cron.log 2>&1 || true
fi
# LE FLUX QUOTIDIEN DES SETUPS X (2026-08-23, « Ok go » de Vincent ;
# round daily-x-setups-v1, 4/4) : la fenêtre du matin, 7 jours sur 7 —
# un setup publié un jour est périmé le lendemain, chaque jour sans
# capture est irrécupérable. ~$0.07/tir. Bras témoin x-setups-1.0 :
# jamais publié, jamais poolé, gardes anti-hallucination avant toute
# journalisation (analysis/x_setups.py).
PYTHONPATH=src ./.venv/bin/python analysis/x_setups.py \
  --window 0633 --write >> data/cron.log 2>&1 || true

# LES RÈGLES CANDIDATES DÉCLARÉES SONT INSCRITES AU REGISTRE. Idempotent
# par construction (`register` refuse un nom déjà présent), donc rejouer
# à chaque passe ne duplique rien. Ici et pas dans un appel à la main :
# `research/prereg.py` existait depuis le 2026-08-15 et n'avait JAMAIS
# été appelé en production — un mécanisme construit puis jamais branché,
# la classe de défaut que ce projet paie en boucle. Aucune règle vive
# n'est modifiée par cette ligne ; elle pose une coupure train/test.
PYTHONPATH=src ./.venv/bin/python analysis/prereg_apply.py \
  >> data/cron.log 2>&1 || true

# The R chain, printed every morning. A decomposition nobody reads does
# not iterate — this line is what makes stage 7 a loop instead of a script
# somebody remembers to run.
echo "--- R chain $(date -u +%H:%MZ) ---" >> data/cron.log
PYTHONPATH=src ./.venv/bin/python analysis/r_attribution.py \
  --journal data/filtered_cards.jsonl >> data/cron.log 2>&1 || true

# LE KPI QUALITÉ DU GATE, tiré tous les jours. Construit le 2026-08-14 et
# branché à RIEN le même jour : un instrument qui mesure la distance
# entre « le code est juste » et « la chose déployée fait son travail »,
# que personne n'exécutait. `|| true` comme les autres lectures — un KPI
# ne bloque pas un produit.
# LES HYPOTHESES PRE-ENREGISTREES, lues sur les cartes qu'elles ont le
# DROIT de voir (phase 2, siege Risk 4 voix sur 4 le 2026-08-15). Le
# filtre temporel est applique par le module lui-meme, donc il ne peut
# pas etre oublie ; ce qui pouvait l'etre, c'est de LANCER le lecteur —
# la lentille « qui lit la sortie », que ce projet a deja payee deux
# fois le meme jour. Sortie non nulle si une entree du registre a ete
# editee apres coup : la, on veut le savoir.
# ETAPE 7 — LA BOUCLE, le dimanche seulement.
#
# La regle est ecrite avant le code (INTRADAY-CYCLE.md §4) : le cycle
# est quotidien, l'optimisation est HEBDOMADAIRE, au plus un bump par
# semaine motive par un terme lisible de la decomposition. La lancer
# tous les jours en ferait un generateur de propositions, donc de
# derive — c'est exactement ce que la regle interdit.
#
# La decomposition tournait deja tous les matins et personne ne la
# consommait : c'est ce trou que cette ligne ferme.
if [ "$(date -u +%u)" = "7" ]; then
  echo "--- etape 7 $(date -u +%H:%MZ) ---" >> data/cron.log
  # PAS DE `|| true` ICI. La sortie de l'etape 7 est un RAPPORT, pas une
  # trace : un echec avale par `|| true` reproduirait le defaut que
  # cette etape existe pour fermer (finding [Q3] de la revue). Le
  # rapport s'ecrit dans briefs/{date}-stage7.md, et health_check
  # verifie sa fraicheur.
  if ! PYTHONPATH=src ./.venv/bin/python analysis/optimise.py \
      --journal data/filtered_cards.jsonl >> data/cron.log 2>&1; then
    echo "!! ETAPE 7 EN ECHEC — aucun rapport ecrit" >> data/cron.log
  fi
  # LA CALIBRATION PAR AXE (phase 3, Vincent 2026-08-16 : calibrer
  # maintenant, recalibrer chaque semaine). Exploratoire, sans droit
  # d'action — et pas de `|| true` pour la meme raison que l'etape 7 :
  # c'est un RAPPORT, un echec avale serait un instrument mort muet.
  if ! PYTHONPATH=src ./.venv/bin/python analysis/axis_calibration.py \
      --journal data/filtered_cards.jsonl >> data/cron.log 2>&1; then
    echo "!! CALIBRATION EN ECHEC — aucun rapport ecrit" >> data/cron.log
  fi
  # LE RECENSEMENT DE LA SELECTION (comex 2026-08-16, 4/4 : le fait
  # alarmant est la selection a ZERO carte). Raisons de non-selection
  # en rejouant select_verdict importee, funnel axis_gate, n effectif
  # par clusters de fills. Pas de `|| true` : meme doctrine que
  # l'etape 7 — un rapport qui ne s'ecrit pas doit se voir.
  if ! PYTHONPATH=src ./.venv/bin/python analysis/selection_census.py \
      --journal data/filtered_cards.jsonl >> data/cron.log 2>&1; then
    echo "!! RECENSEMENT SELECTION EN ECHEC — aucun rapport ecrit" >> data/cron.log
  fi
fi

echo "--- prereg $(date -u +%H:%MZ) ---" >> data/cron.log
PYTHONPATH=src ./.venv/bin/python analysis/prereg_read.py \
  --journal data/filtered_cards.jsonl >> data/cron.log 2>&1 \
  || echo "!! REGISTRE ALTERE ou lecture en echec" >> data/cron.log

echo "--- gate KPI $(date -u +%H:%MZ) ---" >> data/cron.log
PYTHONPATH=src ./.venv/bin/python analysis/gate_failures.py \
  --days 30 >> data/cron.log 2>&1 || true
