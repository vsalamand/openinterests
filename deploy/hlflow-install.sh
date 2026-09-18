#!/usr/bin/env bash
# INSTALL / REFRESH / RESTART THE HYPERLIQUID FLOW COLLECTOR.
#
# Sourced by run-daily.sh (every morning) and by restart-hlflow.sh (the
# on-demand channel). ONE implementation on purpose: a second copy of
# these fifteen lines is the twin-drift defect this project keeps
# paying for — the same fact changed on one surface and left stale on
# its twin.
#
# THE DAEMON (2026-08-13). Six of thirteen instruments sit on a venue
# whose candles carry no buy/sell split, so five of eight families
# cannot run there without it. Its collection CANNOT BE BACKFILLED —
# Hyperliquid serves no historical trades — so a day it does not run is
# a day lost for good.
#
# THE REST POLLER IT REPLACED was a workaround for a missing library
# and fragile in a way that mattered: a 280s loop in a 300s window left
# ~20-25s blind EVERY five minutes, always at the same clock phase —
# systematic loss correlated with time, not noise. And `recentTrades`
# is hard-capped at ten trades, about one second of BTC tape.
#
# EVERY CALL HERE IS TIME-BOXED. In run-daily this block sits BEFORE
# the brief, so anything that blocks does not degrade the product — it
# deletes it, silently, at 06:30. pip against a stalled mirror and
# `systemctl --user` against a user manager that will not come up are
# both HANGS rather than failures, and a hang has no exit code for
# `|| echo` to catch.

# Its ONE dependency. The venv on this box is maintained by hand
# (playwright, chromium), and a daemon whose library nobody remembered
# to install is a daemon that exits 1 three times and leaves the unit
# dead — loud, correct, and collecting nothing.
# COLLECTEUR RETIRÉ (décision Vincent 2026-09-18). Ce fichier est sourcé
# par run-daily.sh et restart-hlflow.sh : il rend la main ICI, avant toute
# installation, sans rien poser — ni dépendance, ni unité, ni ligne de cron.
# Tout ce qui suit est conservé tel quel (aucune suppression de code) et
# reste épinglé par ses tests ; il ne s'exécute plus. `return` vaut pour un
# fichier sourcé ; `exit` couvre une exécution directe.
return 0 2>/dev/null || exit 0

if [ -x ./.venv/bin/python ]; then
  ./.venv/bin/python -c "import websockets" 2>/dev/null \
    || { timeout 180 ./.venv/bin/pip install --quiet --timeout 30 websockets \
         && echo "venv: websockets installed (hlflow daemon)" \
         || echo "venv: websockets install FAILED — hlflow daemon will not run"; }
fi

# The unit is versioned in the repo, so the project's FIRST systemd
# service is not a thing that lives only on the box and nobody knows
# how to restart. `Restart=on-failure` + StartLimitBurst, NOT
# `Restart=always`: the comex arbitrated that a service restarting
# silently for ever is the failure this project pays for most.
UNIT_SRC="$HOME/openinterests/deploy/hlflow.service"
UNIT_DST="$HOME/.config/systemd/user/hlflow.service"
if [ -f "$UNIT_SRC" ]; then
  mkdir -p "$(dirname "$UNIT_DST")"
  if ! cmp -s "$UNIT_SRC" "$UNIT_DST"; then
    cp -f "$UNIT_SRC" "$UNIT_DST"
    timeout 15 systemctl --user daemon-reload 2>/dev/null \
      && echo "systemd: hlflow unit installed/updated"
  fi
  timeout 15 systemctl --user enable --now hlflow.service 2>/dev/null \
    || echo "systemd --user unavailable; hlflow daemon not started"
  # AND RESTART IT. The deploy model here is a hard reset to
  # origin/main: every process is started fresh afterwards, so the code
  # it runs is always the code just pulled. A DAEMON is the first thing
  # in this project that outlives its own deployment — without this
  # line it keeps running whatever it was launched with, for ever and
  # invisibly, including a version that collects nothing. Cost: the
  # ~30s of buffer since the last flush, and the SIGTERM handler
  # flushes even that.
  # L'INSTANT DU REDÉMARRAGE, exporté pour que le contrôle d'effet
  # puisse le lire — sur LES DEUX canaux, pas seulement celui qu'un
  # humain regarde. Constat [Q1/Q6] du gate : « le cas qui tourne sans
  # personne pour regarder est celui qui n'a pas le garde-fou », et
  # c'était la configuration exacte du 13 août.
  export HLFLOW_RESTART_TS
  HLFLOW_RESTART_TS=$(date -u +%s)
  timeout 20 systemctl --user restart hlflow.service 2>/dev/null \
    && echo "systemd: hlflow restarted onto the current code" \
    || echo "systemd: hlflow restart skipped (unit not available)"
fi

# The aggregator: folds the WAL into closed buckets and prunes. Cheap,
# $0, and separate from the daemon on purpose — the daemon's one job is
# to lose no trade, and anything it does beyond that is a way to die.
#
# `env` is not decoration. `flock` EXECS its command directly — it does
# not go through a shell — so `flock LOCK PYTHONPATH=src python ...`
# makes `PYTHONPATH=src` the program NAME. The first shipped line did
# exactly that, and every five-minute fire printed
#   flock: failed to execute PYTHONPATH=src: No such file or directory
# into cron.log while looking installed, scheduled and green. Found in
# production 2026-08-13 by a probe sent to ask something else.
# SÉQUENTIEL, PAS FUSIONNÉ (siège CTO, 2026-08-13) : l'instantané de
# positioning est un SECOND script sur le même tour d'horloge, jamais un
# ajout dans l'agrégateur. Le danger n'est pas qu'un appel au dex
# ÉCHOUE — c'est qu'il soit LENT : un dex qui répond en 90 secondes ne
# lève rien, il retarde le repli du WAL, et le WAL est la seule donnée
# de ce système qu'on ne peut pas reprendre. `;` et non `&&` : un
# instantané raté ne doit pas non plus empêcher le suivant.
HLAGG_LINE="*/5 * * * * cd \$HOME/openinterests && flock -n /tmp/oi-hlagg.lock env PYTHONPATH=src ./.venv/bin/python deploy/hlflow_ws.py --once >> \$HOME/openinterests/data/cron.log 2>&1; cd \$HOME/openinterests && flock -n /tmp/oi-hlpos.lock env PYTHONPATH=src ./.venv/bin/python deploy/hlpos_cron.py >> \$HOME/openinterests/data/cron.log 2>&1"
if ! crontab -l 2>/dev/null | grep -qF "$HLAGG_LINE"; then
  ( crontab -l 2>/dev/null | grep -v "hlflow_ws.py\|hlflow_collect.py"; echo "$HLAGG_LINE" ) | crontab - \
    && echo "vps crontab entry updated: hyperliquid flow aggregator"
fi
