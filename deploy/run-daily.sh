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
  if ! flock -n 9; then
    echo "another daily run is active — skipping"
    exit 0
  fi
  # Pick up the latest code before running, so changes you push (e.g. from
  # Claude Code on mobile) take effect on the next brief. briefs/ and .env
  # are gitignored, but some runtime data files are TRACKED in git — a hard
  # reset would wipe the rows appended by previous local runs. Carry them
  # across the code update: the local copy wins.
  DATA_KEEP="data/metrics.jsonl data/ratings.jsonl data/levels_outcomes.jsonl data/cards.jsonl data/market_history.jsonl data/shadow_cards.jsonl data/findings.jsonl data/filtered_cards.jsonl data/idea_pool.jsonl $(ls data/hlflow_5m_*.jsonl data/hlwal_*.jsonl 2>/dev/null)"
  for f in $DATA_KEEP; do [ -f "$f" ] && cp -f "$f" "$f.keep"; done
  git fetch --quiet origin main && git reset --hard --quiet origin/main || echo "code update skipped"
  for f in $DATA_KEEP; do [ -f "$f.keep" ] && mv -f "$f.keep" "$f"; done
  export OI_RUNNER_REEXEC=1
  exec bash "$0" "$@"
fi

# Self-install/refresh the VPS crontab entry (idempotent, audit 2026-08-03):
# vps-setup.sh used to install a weekdays-only line while the product
# promises daily check-ins ("checks continue daily") — after a VPS rebuild
# the weekend archive rows and check-ins would silently vanish. Like
# run-intraday.sh, the runner heals its own schedule on every fire.
CRON_LINE="30 6 * * * \$HOME/openinterests/deploy/run-daily.sh >> \$HOME/openinterests/data/cron.log 2>&1"
if ! crontab -l 2>/dev/null | grep -qF "$CRON_LINE"; then
  ( crontab -l 2>/dev/null | grep -v "run-daily.sh"; echo "$CRON_LINE" ) | crontab - \
    && echo "vps crontab entry updated: daily 06:30 UTC"
fi

# End-to-end smoke on REAL data, 05:30 UTC — an hour before the product
# goes out (2026-08-07). Every unit test drives fakes; live state has the
# shapes the market actually produces, and each of those reached the reader
# through a fully green suite. Own cron line so a failure is visible even
# on a day the brief does not run.
# THE HYPERLIQUID FLOW DAEMON (2026-08-13). Six of thirteen instruments
# sit on a venue whose candles carry no buy/sell split, so five of eight
# families cannot run there.
#
# THE REST POLLER IT REPLACES was a workaround for a missing library and
# fragile in a way that mattered: a 280s loop in a 300s window left
# ~20-25s blind EVERY five minutes, always at the same clock phase —
# systematic loss correlated with time, not noise. And `recentTrades` is
# hard-capped at ten trades, about one second of BTC tape.
#
# The unit is versioned in the repo (deploy/hlflow.service) and installed
# from it, so the project's FIRST systemd service is not a thing that
# lives only on the box and nobody knows how to restart.
#
# `Restart=on-failure` + StartLimitBurst, NOT `Restart=always`: the
# comex arbitrated that a service restarting silently for ever is the
# failure this project pays for most. A crash-loop stops the unit and
# leaves it visible.
# Its ONE dependency, installed here rather than by hand. The venv on
# this box is maintained manually (playwright, chromium), and a daemon
# whose library nobody remembered to install is a daemon that exits 1
# three times and leaves the unit dead — loud, correct, and collecting
# nothing. Guarded by an import so it is a no-op after the first run,
# and `|| echo` so a PyPI outage at 06:30 never takes the brief down
# with it: the collector may be degraded, the product may not.
#
# EVERY CALL HERE IS TIME-BOXED. This block sits BEFORE the brief, so
# anything that blocks in it does not degrade the product — it deletes
# it, silently, at 06:30. pip against a stalled mirror and
# `systemctl --user` against a user manager that will not come up are
# both hangs rather than failures, and a hang has no exit code to fall
# back on.
if [ -x ./.venv/bin/python ]; then
  ./.venv/bin/python -c "import websockets" 2>/dev/null \
    || { timeout 180 ./.venv/bin/pip install --quiet --timeout 30 websockets \
         && echo "venv: websockets installed (hlflow daemon)" \
         || echo "venv: websockets install FAILED — hlflow daemon will not run"; }
fi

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
  # AND RESTART IT, EVERY RUN. This script's entire deploy model is the
  # hard reset above: the code changes under a process that is started
  # fresh each time. A DAEMON is the first thing here that outlives its
  # own deployment, so without this line it keeps running whatever code
  # it was launched with — for ever, invisibly, including the version
  # that collected nothing. Cost: the ~30s of buffer since the last
  # flush, once a day, and the SIGTERM handler flushes even that.
  timeout 20 systemctl --user restart hlflow.service 2>/dev/null \
    && echo "systemd: hlflow restarted onto the freshly reset code" \
    || echo "systemd: hlflow restart skipped (unit not available)"
fi

# The aggregator: folds the WAL into closed buckets and prunes. Cheap,
# $0, and separate from the daemon on purpose — the daemon's one job is
# to lose no trade, and anything it does beyond that is a way to die.
# `env` is not decoration. `flock` EXECS its command directly — it does
# not go through a shell — so `flock LOCK PYTHONPATH=src python ...`
# makes `PYTHONPATH=src` the program NAME. The shipped line did exactly
# that and every fire since printed
#   flock: failed to execute PYTHONPATH=src: No such file or directory
# into cron.log, which nobody reads line by line. Found in production
# 2026-08-13 by a probe looking for something else.
HLAGG_LINE="*/5 * * * * cd \$HOME/openinterests && flock -n /tmp/oi-hlagg.lock env PYTHONPATH=src ./.venv/bin/python deploy/hlflow_ws.py --once >> \$HOME/openinterests/data/cron.log 2>&1"
if ! crontab -l 2>/dev/null | grep -qF "$HLAGG_LINE"; then
  ( crontab -l 2>/dev/null | grep -v "hlflow_ws.py\|hlflow_collect.py"; echo "$HLAGG_LINE" ) | crontab - \
    && echo "vps crontab entry updated: hyperliquid flow aggregator"
fi

SMOKE_LINE="30 5 * * * cd \$HOME/openinterests && PYTHONPATH=src ./.venv/bin/python deploy/smoke.py >> \$HOME/openinterests/data/cron.log 2>&1"
if ! crontab -l 2>/dev/null | grep -qF "$SMOKE_LINE"; then
  ( crontab -l 2>/dev/null | grep -v "deploy/smoke.py"; echo "$SMOKE_LINE" ) | crontab - \
    && echo "vps crontab entry updated: smoke 05:30 UTC"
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

# The weekly 10x pass (Vincent 2026-08-08): Friday, after the dashboard —
# one idea per voice per product, into briefs/{date}-tenx.md. It feeds the
# ROUND-2 idea queue (docs/BACKLOG.md), read at the Friday ritual; it
# never changes anything mid-round. The defect lenses converge on zero;
# this is the lens that asks the other question.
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

# The R chain, printed every morning. A decomposition nobody reads does
# not iterate — this line is what makes stage 7 a loop instead of a script
# somebody remembers to run.
echo "--- R chain $(date -u +%H:%MZ) ---" >> data/cron.log
PYTHONPATH=src ./.venv/bin/python analysis/r_attribution.py \
  --journal data/filtered_cards.jsonl >> data/cron.log 2>&1 || true
