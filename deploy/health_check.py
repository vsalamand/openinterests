#!/usr/bin/env python3
"""Deterministic invariant checks — the mechanical 80% of the 2026-08-03 audit.

A green job must mean the SYSTEM did its job, not merely that a script
exited 0 (the intraday workflow ran a leftover debug probe for two days,
green the whole time). This script asserts the resulting STATE:

  static checks (any checkout):
    - every scheduled/marker workflow still calls its production runner
      (catches temp probe edits left behind);
    - marker workflows keep their forced-push guard;
    - every runtime-written journal is in every runner's DATA_KEEP list
      AND gitignored (a tracked journal is a reset-wipe hazard);
  VPS checks (auto-detected via data/cron.log):
    - the two crontab entries are installed (daily 06:30, intraday 13:00);
    - a run logged today produced today's market_history row per asset;
    - a full brief published today produced shadow-journal activity.

Read-only, $0, no network. Exit 0 = all green; exit 1 = at least one FAIL
(warnings don't fail). Run by the report workflow and the weekly review.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
WF = REPO / ".github" / "workflows"

#: workflow file -> substring its SSH command must contain (the runner).
RUNNER_OF = {
    "intraday.yml": "run-intraday.sh",
    "run-now.yml": "run-daily.sh",
    "eventcheck.yml": "run-eventcheck.sh",
    "panel.yml": "analysis/panel.py",
    "report.yml": "resolver_check.py",
    "probe.yml": "deploy/.probe",
    "preview.yml": "deploy/preview.py",
    "web.yml": "deploy/setup-web.sh",
}
MARKER_WORKFLOWS = ["intraday.yml", "run-now.yml", "report.yml", "panel.yml",
                    "envsync.yml", "backup.yml", "probe.yml", "preview.yml",
                    "web.yml"]
#: journals written at runtime — each must ride DATA_KEEP and be gitignored.
JOURNALS = ["data/metrics.jsonl", "data/cards.jsonl", "data/shadow_cards.jsonl",
            "data/filtered_cards.jsonl",
            # Stage 1's harvest pool (docs/INTRADAY-CYCLE.md). Runtime-
            # written, so a runner that hard-resets without it in
            # DATA_KEEP silently drops every captured idea — and with it
            # the CAPTURE DATES, which are the temporal lock.
            "data/idea_pool.jsonl",
            "data/findings.jsonl",
            "data/market_history.jsonl", "data/levels_outcomes.jsonl",
            "data/ratings.jsonl"]
RUNNERS = ["deploy/run-daily.sh", "deploy/run-eventcheck.sh",
           "deploy/run-intraday.sh"]

fails: list = []
warns: list = []


def check(ok: bool, label: str, warn: bool = False) -> None:
    print(f"{'PASS' if ok else ('WARN' if warn else 'FAIL')}  {label}")
    if not ok:
        (warns if warn else fails).append(label)


#: Globs that must exclude the derived artefacts sharing the {date}-*.md
#: shape. Every one of them was a real bug: a panel file panelled itself,
#: a tactical brief counted as a swing one, and the agent digest fired the
#: auto-panel on a check-in day (2026-08-07).
#: 2026-08-14 adds four more, found the day the product-liveness alarm
#: shipped: it reported «last brief 6h old (2026-08-14-tenx.md)» on a
#: morning when BTC had published NOTHING. The Friday ideas pass, the
#: dashboard and the check-in all wear the {date}-*.md shape, so the
#: alarm meant to detect a dead product was being kept green by the
#: artefacts that keep running after it dies — its own failure class,
#: on its first day.
DERIVED_SUFFIXES = ("-panel-", "-tactical", "-agent", "-x.md",
                    "-dashboard", "-tenx", "-checkin")

#: A CHECK-IN IS A DELIVERY, just not a full brief: on a non-swing day
#: it is the whole product. `product_is_alive` counts it in its first
#: tier (did anything ship) and nowhere else.
_NOT_A_DELIVERY = tuple(s for s in DERIVED_SUFFIXES if s != "-checkin")


def static_checks() -> None:
    # The guard moved into the panel itself (2026-08-07): EVERY product is
    # skipped unless it produced something TODAY, which is the invariant
    # that actually matters — a glob in the runner could only ever
    # approximate it, and got it wrong twice.
    panel = (REPO / "analysis" / "panel.py").read_text(encoding="utf-8")
    check('not path.name.startswith(date)' in panel,
          "panel skips any product with nothing produced today")
    check('args.date or today' in panel,
          "panel keeps a --date escape hatch for manual older rounds")
    # The correction loop is the instrument (2026-08-07): open findings ride
    # back into the review, so a repeat is named a REGRESSION instead of
    # being re-filed as new for the sixth round running.
    reg = REPO / "docs" / "PANEL-FINDINGS.md"
    check(reg.exists(), "the panel-findings register exists")
    check("open_findings(" in panel,
          "panel feeds the open findings back to the reviewers")
    check("REGISTRE" in panel,
          "every review must end with the machine-readable REGISTRE block")
    for sh in ("deploy/run-daily.sh", "deploy/run-intraday.sh"):
        text = (REPO / sh).read_text(encoding="utf-8")
        check("findings.py --ingest" in text,
              f"{sh} journals the round's findings after the panel")
    # The research-integrity instruments (docs/RESEARCH-INTEGRITY.md,
    # chantier A + P1, 2026-08-11). Both exist because a real setup family
    # died of arithmetic while every test was green: the invariant makes an
    # aggregate account for the axes its own rows carry, the deck makes the
    # resolver reproduce a known result. A green suite that no longer RUNS
    # them is precisely the shape of failure they were built against.
    research = REPO / "docs" / "RESEARCH-FINDINGS.md"
    check(research.exists(), "the research-findings register exists")
    veto = (REPO / "analysis" / "veto22.py").read_text(encoding="utf-8")
    check("strata.is_categorical" in veto,
          "the veto replay carries every categorical annotation into its "
          "rows (R-01)")
    check("STRATIFICATION VIOLATION" in veto and "return 1" in veto,
          "a veto verdict that cannot account for its population exits "
          "non-zero")
    deck = REPO / "tests" / "fixtures" / "golden_deck.json"
    check(deck.exists() and len(json.loads(deck.read_text(encoding="utf-8")))
          >= 20, "the Golden Deck carries at least 20 calibration cases")
    builder = (REPO / "scripts" / "dev" / "build_golden_deck.py").read_text(
        encoding="utf-8")
    check("do NOT copy the resolver's answer into the fixture" in builder,
          "the deck builder refuses to write when the resolver disagrees "
          "with a hand-derived expectation")
    # Chantier A': the threshold curve is instrumented at emission and its
    # read was pre-registered BEFORE the first scored card. Both halves are
    # asserted, because either alone is worthless — instrumentation with no
    # protocol invites picking the winner after the fact, and a protocol
    # with no instrumentation never gets data.
    scan_src = (REPO / "scripts" / "intraday_scan.py").read_text(
        encoding="utf-8")
    check("sel_score" in scan_src and "sel_frontier" in scan_src,
          "every raw 2.2 card carries its confluence score and frontier "
          "flag (chantier A')")
    smr = (REPO / "analysis" / "select_min_read.py").read_text(
        encoding="utf-8")
    check("Written BEFORE the first card" in smr,
          "the threshold read states its own pre-registration")
    check("N_FRONTIER_MIN" in smr and "WINDOW_DAYS" in smr,
          "the threshold read carries a frontier floor and a maximum "
          "window")
    # Chantier C: ONE ledger across all domains. It lived inside veto22 and
    # counted intraday only, so five dead swing families were free.
    den = (REPO / "analysis" / "denominator.py").read_text(encoding="utf-8")
    check("import denominator" in veto,
          "the veto replay prints the SHARED ledger, not a local count")
    check("math.log" in den,
          "the hypothesis cap is derived from the declared error budget")
    check((REPO / "docs" / "COVERAGE-MAP.md").exists(),
          "the trading-school coverage map exists (chantier C)")
    # THE CTO SEAT, standing since 2026-08-13 (Vincent: every
    # architecture decision goes through it, systematically). The first
    # architecture round ran a six-seat comex and the two whose mandate
    # is monetisation and reading experience answered — correctly — that
    # a WebSocket daemon had no bearing on either. A committee with no
    # engineer cannot arbitrate an engineering decision, and this
    # project's expensive failures are engineering ones.
    consult = (REPO / "analysis" / "consult.py").read_text(encoding="utf-8")
    check("CTO (intégrité d'ingénierie" in consult,
          "the comex lens carries a CTO seat — an architecture decision "
          "that never met it has not been validated")
    check("EN SILENCE" in consult,
          "the CTO seat's mandate names WHAT BREAKS QUIETLY, which is "
          "the failure class this project actually pays for")
    check("(les 7)" in consult,
          "the comex asks for all SEVEN seats — a prompt still asking "
          "for six silently drops one, and it would drop the newest")
    claude_md = (REPO / "CLAUDE.md").read_text(encoding="utf-8")
    check("EVERY ARCHITECTURE DECISION GOES THROUGH THE CTO SEAT"
          in claude_md,
          "the standing rule is recorded where the agent reads it")
    ship = (REPO / ".claude" / "skills" / "ship" / "SKILL.md")
    check(ship.exists() and "CTO seat" in ship.read_text(encoding="utf-8"),
          "the ship loop carries the CTO step — governance written only "
          "as prose does not execute, which is the R-10 class")
    # Chantier D: archive-only instruments. Their caches are gitignored
    # like every other runtime journal — an un-ignored data file is a
    # reset-wipe hazard waiting for a careless `git add`.
    ignore = (REPO / ".gitignore").read_text(encoding="utf-8")
    check("data/archive_5m_*.jsonl" in ignore,
          "the chantier-D instrument archives are gitignored")
    check("ARCHIVE_ASSETS" in scan_src and "archive_instrument" in scan_src,
          "SOL and HYPE are archived by the scan (capture-or-lose)")
    # intraday-2.3 selection rewrite (panel 4/4 + arbitration). Each of the
    # three changes is asserted where it could silently regress.
    d22 = (REPO / "src" / "openinterests" / "intraday"
           / "detect22.py").read_text(encoding="utf-8")
    check("def select_verdict" in d22 and "structure veto" in d22,
          "structure is a VETO, not one point of the confluence count")
    check("MIN_JUDGEABLE" in d22 and "insufficient data" in d22,
          "unjudgeable axes leave the denominator, under a judgeable floor")
    check("def gamma_regime" in d22 and "GAMMA_FAMILIES" in d22,
          "dealer gamma selects the FAMILY rather than scoring a point")
    check("gamma_blocked" in scan_src,
          "a gamma-blocked family still journals its raw arm (the "
          "counterfactual that keeps the selector falsifiable)")
    smr_src = (REPO / "analysis" / "select_min_read.py").read_text(
        encoding="utf-8")
    check('"ruleset": card.get("ruleset")' in smr_src,
          "the threshold read carries the grid version, so the invariant "
          "refuses to pool two selection rules")
    # intraday-2.4: the two axes the panel found missing, and the counter
    # that must not drift from the detail it describes.
    check('detail["volume"]' in d22 and 'detail["spot_premium"]' in d22,
          "the grid scores volume and spot-in-level (intraday-2.4)")
    check("def unjudgeable" in d22 and "missing_axes" not in scan_src,
          "the unjudgeable count is read off the detail, not inferred "
          "from the flow dict")
    check("def is_frontier" in d22,
          "the frontier band is computed against each setup's own bar")
    # The gamma selector must read TODAY's tape, not the last brief: the
    # first two versions both read a cached state, and the second shipped
    # dead three weekdays in five because that file exists only on
    # full-brief days.
    check("_fetch_day_context" in scan_src and "DAY_CTX_TTL_S" in scan_src,
          "the day context is fetched LIVE from the venues, cached hourly")
    check('"source": "live"' in scan_src and '"source": "brief"' in scan_src,
          "every card records whether its gamma came from the venues or "
          "from a fallback brief")
    # P3's quota was declared fixed and public, then counted nowhere.
    quota = (REPO / "analysis" / "p3_quota.py").read_text(encoding="utf-8")
    check("TOKENS_PER_QUARTER" in quota and "REQUESTS" in quota,
          "the P3 reopening quota is COUNTED, not just declared")
    check('"refused"' in quota and '"pending"' in quota,
          "the P3 register records refusals and pending requests, not "
          "only grants")
    # Every product the reader receives is reviewed. "No panel on X" has
    # been a cost decision repeated as a quality one twice now.
    # THE DASHBOARD IS SERVED, and its setup must not leak what it makes.
    web = (REPO / "deploy" / "setup-web.sh").read_text(encoding="utf-8")
    check("basic_auth" in web and "hash-password" in web,
          "the dashboard is behind a password (the journal is private "
          "during calibration)")
    check("no-store" in web and "noindex" in web,
          "no cache and no crawler keeps a copy of the dashboard")
    check("effect check" in web and "http_code" in web,
          "the web setup asserts its EFFECT: a 401 unauthenticated and a "
          "200 authenticated, from outside")
    import re as _re
    # Not only `echo`: the first version of this guard scanned echoes and
    # gave false assurance while the password sat in a `curl -u` argv, where
    # any local `ps` reads it.
    # Writing it INTO A FILE is the point (the VPS .env); writing it to
    # stdout is the leak. The distinction is the redirect.
    leaks = [l for l in web.splitlines()
             if (_re.search(r"(echo|printf)[^#|>]*\$\{?PW\b", l)
                 and ">" not in l)
             # ANY argv, not just `-u`: the password rode
             # `caddy hash-password --plaintext "$PW"` and a
             # `--data-urlencode text=${MSG}` while this guard looked at one
             # flag and passed, asserting an invariant that did not hold.
             or _re.search(r"^\s*(?!#)(?!\s*MSG=)\S*(caddy|curl|python3?)\b"
                           r"[^#\n]*\$\{?(PW|MSG)\b", l)]
    check(not leaks, "the web password never reaches a job log or an argv")
    # THE TWO HALVES MUST NAME THE SAME DIRECTORY. The runner writes the
    # page and Caddy serves it; if they disagree the URL keeps returning a
    # placeholder while every job stays green.
    daily_src = (REPO / "scripts" / "daily_brief.py").read_text(encoding="utf-8")
    check("OI_PUBLIC_DIR" in web and "OI_PUBLIC_DIR" in daily_src,
          "the web setup tells the runner WHERE to write the page "
          "(OI_PUBLIC_DIR), so the served directory and the written one "
          "cannot drift apart")
    check("/var/www" in web and 'chmod 755 "$HOME"' not in web,
          "the served directory is OUTSIDE $HOME — serving from inside it "
          "meant opening traversal to every local account, past the 644 "
          "journals the password exists to protect")
    daily = (REPO / "deploy" / "run-daily.sh").read_text(encoding="utf-8")
    intra = (REPO / "deploy" / "run-intraday.sh").read_text(encoding="utf-8")
    for product in ("swing", "agent", "checkin"):
        check(f"{product}" in daily.split("panel.py")[1][:120],
              f"run-daily panels the {product} product")
    check("--products tactical" in intra,
          "run-intraday panels the day trade product")
    # The weekly 10x pass (2026-08-08): a new automation must assert its
    # wiring, or "I built it" and "it runs" silently diverge (guardrail 2).
    check("--tenx" in daily,
          "run-daily fires the Friday 10x pass (ideas -> round-2 queue)")
    check("--tenx" in (REPO / ".github" / "workflows" /
                       "panel.yml").read_text(encoding="utf-8"),
          "the panel marker can fire a manual 10x pass (tenx in deploy/.panel)")
    # The only check that runs on LIVE data. Every other test drives fakes,
    # which is why "green suite, broken product" kept happening.
    check((REPO / "deploy" / "smoke.py").exists(),
          "the real-data smoke exists")
    check("deploy/smoke.py" in daily,
          "run-daily installs the 05:30 real-data smoke cron")
    # THE LAB IS SMOKED TOO (2026-08-13). Until then the smoke covered
    # the BRIEF only: the seven-stage intraday agent had no daily
    # production verification of any kind, so a scan that quietly stopped
    # emitting — or an emission path that dropped a field the readouts
    # slice on — would have survived for days behind a green suite.
    smoke_src = (REPO / "deploy" / "smoke.py").read_text(encoding="utf-8")
    check("def lab_invariants" in smoke_src,
          "the smoke covers the intraday lab, not only the brief")
    for field in ("strict", "aperture", "arm", "family"):
        check(f'"{field}"' in smoke_src,
              f"the smoke asserts cards still carry `{field}` — the "
              "readouts slice on it and go blind without it")
    check("--no-lab" not in daily,
          "the scheduled smoke runs the lab checks (no --no-lab flag)")
    # A fix shipped after 06:30 must be judgeable before the next scheduled
    # run, or the reviewers keep scoring this morning's version and the
    # product looks stalled while it is in fact moving (2026-08-07).
    prev = REPO / "deploy" / "preview.py"
    check(prev.exists(), "the preview review path exists")
    if prev.exists():
        text = prev.read_text(encoding="utf-8")
        check("-preview" in text and "SCRATCH" in text,
              "a preview reviews a SCRATCH copy under its own round id")
    # The register's feed must reach git, or the fold-in needs a probe and
    # therefore a human who remembers (2026-08-07).
    backup = (WF / "backup.yml").read_text(encoding="utf-8")
    check("findings.jsonl" in backup,
          "the nightly backup carries the findings journal off the VPS")
    check('f"{date}-*.agent.png"' in panel,
          "the book's chart reaches the vision review")
    check('if product == "dashboard"' in panel,
          "the book's chart is reviewed with the DASHBOARD, where its "
          "state half moved (2026-08-07) — not with the agent product, "
          "whose glob would be empty six days a week")
    for product in ("agent", "checkin", "dashboard"):
        check(f'"{product}"' in panel, f"panel knows the {product} product")
    # THE BUDGET LINE'S OTHER HALF. The panels were the unmeasured half of
    # a 50$/month cap for a week; a meter that stops being written would
    # look exactly like a week with no panels.
    check("journal_usage(" in panel and "USAGE.append" in panel,
          "the panel meters its own token usage into the metrics journal")
    wr = (REPO / "src" / "openinterests" / "weekly_report.py").read_text(
        encoding="utf-8")
    check("tokens_in" in wr, "the budget line reads the panel meter")
    # A ROUND ID PER RUN, not per day: the register folds a round in
    # exactly once, so two previews sharing `{date}-preview` silently lost
    # the second one's findings.
    prev = (REPO / "deploy" / "preview.py").read_text(encoding="utf-8")
    check('f"{date}-preview-"' in prev,
          "a second preview the same day gets its own round id")
    # ...and so do the two SCHEDULED rounds. They shared the bare date, so
    # a fold-in between 06:30 and 13:05 dropped every tactical finding of
    # that day — the register's exactly-once rule working against it.
    ids = []
    for sh in ("run-daily.sh", "run-intraday.sh"):
        text = (REPO / "deploy" / sh).read_text(encoding="utf-8")
        m = re.search(r'findings\.py --ingest[\s\S]{0,300}?--date "([^"]+)"',
                      text)
        ids.append(m.group(1) if m else sh)
    check(len(set(ids)) == len(ids),
          "the two scheduled panel rounds ingest under distinct round ids")
    check("findings.digest(" in prev,
          "the preview prints its findings, so the round reaches the build "
          "session without a retrieval round-trip")
    daily = (REPO / "deploy" / "run-daily.sh").read_text(encoding="utf-8")
    check("dashboard" in daily,
          "the runner panels the dashboard, so the product carrying the "
          "trading agent's state is reviewed in PRODUCTION and not only "
          "in preview")
    # STAGE 1 IN PRODUCTION (2026-08-13). The R chain measured the binding
    # constraint — 0.50 selected setups a day — and stage 1 was the only
    # stage with no wiring at all: two built sources that ran when someone
    # typed the command. A discovery engine nobody fires is a script.
    check("analysis/harvest.py" in daily and "--write" in daily,
          "the runner harvests the journal's own anomalies daily ($0)")
    check("analysis/harvest_x.py" in daily,
          "the runner harvests the X source (weekday-guarded, ~$0.23/call)")
    check(re.search(r'date -u \+%u.*-le 5[\s\S]{0,200}harvest_x', daily)
          is not None,
          "the X harvest is weekday-guarded (Vincent 2026-08-12: no "
          "weekend calls) — a weekend fire is spend on a tape nobody trades")
    # THE HL FLOW COLLECTOR (2026-08-13). Five of eight families cannot
    # run on six of thirteen instruments without it, and its collection
    # CANNOT BE BACKFILLED — trades are not served historically, so a
    # day it does not run is a day lost for good.
    check("hlflow.service" in daily and "systemctl --user enable" in daily,
          "run-daily installs and enables the Hyperliquid flow DAEMON "
          "from the versioned unit — the project's first systemd service "
          "must not live only on the box")
    check("import websockets" in daily and "pip install" in daily,
          "run-daily installs the daemon's ONE dependency — a venv "
          "maintained by hand is how a daemon ships and collects nothing")
    check("timeout 180 ./.venv/bin/pip install" in daily
          and "timeout 15 systemctl --user enable" in daily,
          "the daemon's install block is TIME-BOXED — it runs before the "
          "brief, so a hang there does not degrade the product, it "
          "deletes it, and a hang has no exit code to fall back on")
    unit = (REPO / "deploy" / "hlflow.service").read_text(encoding="utf-8")
    directives = [ln.strip() for ln in unit.splitlines()
                  if ln.strip() and not ln.strip().startswith("#")]
    # THE ARBITRATED POLICY (comex, 2026-08-13, CTO seat present):
    # restart on a transient failure, DIE AND STAY DEAD on a persistent
    # one. A service restarting silently for ever is the failure this
    # project pays for most, and it would sit under a green check.
    check("Restart=on-failure" in directives
          and not any(d.startswith("Restart=always") for d in directives),
          "the daemon restarts on failure but does NOT restart for ever")
    check(any(d.startswith("StartLimitBurst") for d in directives),
          "a crash-loop stops the unit instead of spinning invisibly")
    check(any(d.startswith("MemoryMax") for d in directives),
          "the daemon is memory-capped — the OOM killer is a silent "
          "death on a 961 MB box (comex CTO seat)")
    check("hlflow_ws.py --once" in daily,
          "the aggregator runs separately from the daemon: the daemon's "
          "one job is to lose no trade")
    check("oi-hlagg.lock env PYTHONPATH=" in daily,
          "the aggregator's cron line hands flock an EXECUTABLE — flock "
          "execs directly, so an inline VAR=x becomes the program name "
          "and every fire dies into cron.log looking installed")
    coll = (REPO / "deploy" / "hlflow_ws.py").read_text(encoding="utf-8")
    check("MAX_BUFFERED_TRADES" in coll and "col.dropped" in coll,
          "the daemon bounds its buffer AND counts what it drops — a "
          "dropped trade we know about is a measurement, a reaped "
          "process is not")
    check("WAL_TTL_S" in coll and "prune" in coll,
          "the WAL and the buckets are bounded — an unbounded journal "
          "fills the disk silently (comex CTO seat)")
    # A CAP THAT TRIPS ON THE NORMAL CASE IS NOT A SAFETY NET. Every
    # workflow that can fire the FULL pipeline needs more than a quarter
    # of an hour; 2026-08-10 and 2026-08-13 were both recorded
    # `cancelled` — which reads like a human stopped them — and the
    # orphan risks holding the `flock -n` daily lock, so the next
    # scheduled run skips in silence.
    for wf in ("run-now.yml", "intraday.yml", "eventcheck.yml"):
        text = (REPO / ".github" / "workflows" / wf).read_text(encoding="utf-8")
        mins = [int(ln.split(":")[1]) for ln in text.splitlines()
                if ln.strip().startswith("timeout-minutes:")]
        check(bool(mins) and min(mins) >= 30,
              f"{wf} allows a full pipeline run to finish (>= 30 min)")
    check("systemctl --user restart hlflow.service" in daily,
          "the daemon is restarted onto freshly reset code every run — "
          "it is the first process here that outlives its deployment, "
          "so without this a fix never reaches it")
    check("sys.exit(143)" in coll and "_LIVE" in coll,
          "SIGTERM flushes before leaving — the daily restart must not "
          "cost the buffer, and collection cannot be backfilled")
    check("FLUSH_EVERY_S" in coll and "last_flush" in coll,
          "the daemon journals on a HEALTHY socket too — flushing only "
          "on a disconnect makes correct operation the losing case, "
          "which is how it collected nothing while reading `active`")
    flow = (REPO / "src" / "openinterests" / "intraday"
            / "hlflow.py").read_text(encoding="utf-8")
    check("class FlowStore" in flow and "def validate" in flow,
          "one store, validated BEFORE the disk — the only pattern kept "
          "from the reference implementation")
    check("assert_monotonic" in flow,
          "retrograde buckets are refused (comex Risk seat: nothing "
          "tested clock skew)")
    scan_txt = (REPO / "scripts" / "intraday_scan.py").read_text(
        encoding="utf-8")
    check("freshness.reason(" in scan_txt,
          "the scan REFUSES to detect on a stale cache (DataTooOld, from "
          "the reference) — the smoke reported freshness and nothing "
          "acted on it, so dead tape produced cards in silence")
    check("has_taker_flow(asset, day_candles)" in scan_txt,
          "the flow gate opens on the CANDLES, not on a venue name — "
          "otherwise the collected split would never be read")
    # A FAMILY of files, one per instrument, so DATA_KEEP carries the
    # GLOB rather than a list — a list would silently drop the flow of
    # the next instrument added, and this collection cannot be
    # backfilled. The glob is checked literally in each runner, and the
    # pattern is checked against .gitignore, because a tracked journal
    # is a reset-wipe hazard.
    ignored = (REPO / ".gitignore").read_text(encoding="utf-8")
    check("data/hlflow_5m_*.jsonl" in ignored,
          "the collected taker split is gitignored (reset-proof)")
    for sh in RUNNERS:
        text = (REPO / sh).read_text(encoding="utf-8")
        check("hlflow_5m_*.jsonl" in text,
              f"{sh} DATA_KEEP carries the collected-split glob — the "
              "collection cannot be backfilled")

    check("analysis/r_attribution.py" in daily,
          "the runner prints the R chain every morning, so stage 7 is a "
          "loop and not a script somebody remembers to run")
    for wf, runner in RUNNER_OF.items():
        p = WF / wf
        check(p.exists() and runner in p.read_text(encoding="utf-8"),
              f"{wf} calls {runner} (no leftover probe edit)")
    for wf in MARKER_WORKFLOWS:
        p = WF / wf
        check(p.exists() and "!github.event.forced" in p.read_text(encoding="utf-8"),
              f"{wf} keeps the forced-push guard")
    for sh in RUNNERS:
        text = (REPO / sh).read_text(encoding="utf-8")
        # The assignment sits inside the pull block since 2026-08-07, so it
        # is indented — anchor on the name, not the start of the line.
        m = re.search(r'^\s*DATA_KEEP="([^"]*)"', text, re.MULTILINE)
        kept = m.group(1).split() if m else []
        for j in JOURNALS:
            check(j in kept, f"{sh} DATA_KEEP carries {j}")
        # A runner must re-exec on the code it just pulled: git replaces the
        # script under the running shell, so without this every runner change
        # lands one run late (the check-in panel, merged 09:24, was missing
        # from the 09:35 run — green job, stale effect).
        check("OI_RUNNER_REEXEC" in text and 'exec bash "$0"' in text,
              f"{sh} re-execs on the code it just pulled")
    for j in JOURNALS:
        r = subprocess.run(["git", "check-ignore", "-q", j], cwd=REPO)
        check(r.returncode == 0, f"{j} is gitignored (reset-proof)")
        r = subprocess.run(["git", "ls-files", "--error-unmatch", j],
                           cwd=REPO, capture_output=True)
        check(r.returncode != 0, f"{j} is not git-tracked")


def product_is_alive(now_ts: int, repo=None) -> "tuple[bool, str]":
    """(ok, why) — HAS THE PRODUCT SHIPPED RECENTLY?

    The check that was missing, and it cost two days.

    Found 2026-08-14: the last real brief dated from the 12th. The cron
    fired every morning, the run started, the generation was PAID FOR —
    and the integrity gate rejected the brief on a provenance check that
    could not pass. cron.log said so, in writing, every single morning.
    Nothing read cron.log.

    Every other check in this file watches a MECHANISM: a crontab line,
    a unit's state, a journal that is gitignored. This one watches the
    only thing the reader cares about — did a brief come out.

    36h and not 24: the weekend carries no full brief, and an alarm that
    screams every Saturday is an alarm that gets turned off.

    THE DATE COMES FROM THE FILENAME, NOT THE MTIME. A brief is named
    for the day it covers ({date}-{ASSET}.md), and that name is written
    once. An mtime is not: a re-clone, a checkout, a backup restore all
    refresh it, and any of them would paint a dead product green for
    another 36h — green by absence, on the very check that exists to
    close that class (found by the QA gate on this diff).

    TWO TIERS, because a check-in is a delivery but not the product. A
    check-in day writes {date}-{ASSET}-checkin.md, so "something shipped
    in the last 36h" stays green through a week in which every FULL
    brief died at the gate — the same green-by-absence, one level down.
    So: anything within 36h, AND a full brief within 6 days (the widest
    normal gap is Thursday to Monday, four days).
    """
    root = repo or REPO
    briefs = root / "briefs"
    if not briefs.exists():
        return False, "no briefs/ directory at all"
    newest, name = None, None
    newest_full, full_name = None, None
    for f in briefs.glob("*.md"):
        if any(s in f.name for s in _NOT_A_DELIVERY):
            continue      # a panel, a dashboard, an ideas pass: not the product
        m = re.match(r"(\d{4}-\d{2}-\d{2})-", f.name)
        if not m:
            continue                     # not a dated product artefact
        try:
            d = datetime.strptime(m.group(1), "%Y-%m-%d").replace(
                tzinfo=timezone.utc)
        except ValueError:
            continue
        # A brief published at 06:30 UTC is stamped with its own day, so
        # the day alone would read 6h30 too old. The publication hour is
        # what the age is measured from.
        ts = int(d.timestamp()) + 6 * 3600 + 30 * 60
        if newest is None or ts > newest:
            newest, name = ts, f.name
        if "-checkin" not in f.name and (newest_full is None or ts > newest_full):
            newest_full, full_name = ts, f.name
    if not name:
        return False, "no brief has EVER been produced"
    age_h = int((now_ts - newest) / 3600)
    if age_h > 36:
        return False, (f"the last brief is {age_h}h old ({name}) — the "
                       "product has stopped shipping and nothing said so")
    if newest_full is None:
        return False, "check-ins only — no full brief has EVER been produced"
    full_d = int((now_ts - newest_full) / 86400)
    if full_d > 6:
        return False, (f"check-ins keep shipping but the last FULL brief is "
                       f"{full_d}d old ({full_name}) — the product is dead "
                       "behind a green surface")
    return True, f"last brief {age_h}h old ({name}), full brief {full_d}d old"


def vps_checks(today: str) -> None:
    cron = subprocess.run(["crontab", "-l"], capture_output=True, text=True).stdout
    check("run-daily.sh" in cron, "crontab: daily 06:30 entry installed")
    check(bool(re.search(r"^30 6 \* \* \* .*run-daily\.sh", cron, re.MULTILINE)),
          "crontab: daily entry fires 7/7 (weekend archives)")
    check("run-intraday.sh" in cron, "crontab: intraday weekday entry installed")
    check("deploy/smoke.py" in cron, "crontab: real-data smoke installed")
    # Intraday-2.2 forward lab (2026-08-09): the $0 scan runner —
    # every 5 minutes, window-guarded in the script itself.
    check(bool(re.search(r"^\*/5 \* \* \* \* .*run-scan\.sh", cron,
                         re.MULTILINE)),
          "crontab: intraday-2.2 scan (*/5) installed")
    # Smart-money archiver effect (2.2 §4, capture-or-lose): once the
    # watchlist exists, the scan must be heartbeating positions into
    # hl_smart.jsonl — a silent stall loses unrecoverable archive days.
    # Warn-only on quiet days (weekends have no scan window).
    wl = REPO / "data" / "hl_watchlist.json"
    if wl.exists():
        import time as _time
        smart = REPO / "data" / "hl_smart.jsonl"
        last_ts = 0
        if smart.exists():
            for ln in smart.read_text(encoding="utf-8",
                                      errors="ignore").splitlines()[-50:]:
                try:
                    last_ts = max(last_ts, int(json.loads(ln).get("ts") or 0))
                except (ValueError, AttributeError):
                    pass
        check(_time.time() - last_ts < 30 * 3600,
              "smart-money archiver heartbeat within 30h "
              "(data/hl_smart.jsonl; watchlist present)", warn=True)

    # The QA gate reviews inside a throwaway worktree under /tmp. Its
    # cleanup runs under the tree lock and gives up rather than write
    # .git without it, so an orphan is a legitimate outcome — but an
    # orphan nobody counts is disk filling in silence, and the CI log
    # that shouted about it is closed by the time anyone could read it.
    orphans = sorted(Path("/tmp").glob("oi-qa-wt-*"))
    check(len(orphans) < 3,
          f"QA worktrees not piling up in /tmp ({len(orphans)} present"
          + (f": {', '.join(p.name for p in orphans[:4])})" if orphans else ")"),
          warn=True)

    # THE PRODUCT FIRST. Everything above verifies a mechanism; this one
    # line verifies that a brief came OUT.
    ok, why = product_is_alive(int(datetime.now(timezone.utc).timestamp()))
    check(ok, f"the product is shipping: {why}")

    ran_today = f"=== {today}" in (REPO / "data" / "cron.log").read_text(
        encoding="utf-8", errors="ignore")[-20000:]
    if not ran_today:
        check(True, "no run logged today yet — journal effect checks skipped",
              warn=False)
        return
    hist = (REPO / "data" / "market_history.jsonl")
    rows = [ln for ln in (hist.read_text(encoding="utf-8").splitlines()
                          if hist.exists() else []) if f'"date": "{today}"' in ln
            or f'"date":"{today}"' in ln]
    check(bool(rows), f"market_history has today's row ({today})")

    briefs = [p for p in (REPO / "briefs").glob(f"{today}-*.md")
              if not any(s in p.name for s in DERIVED_SUFFIXES)]
    if briefs:
        sh = REPO / "data" / "shadow_cards.jsonl"
        shadow_today = sh.exists() and today in sh.read_text(encoding="utf-8")
        # Dedupe against a still-open identical pair is legitimate — warn,
        # don't fail, but make the silence visible.
        check(shadow_today, "a full brief today emits a shadow control card "
          "(if it did not: check data/shadow_cards.jsonl, DATA_KEEP)",
              warn=True)

    # The */5 scan runner (2026-08-09): the crontab check above only proves
    # the LINE exists, not that it produces anything (weekly-review finding
    # — guardrail #2, "a green job must assert its EFFECT"). Its own cache
    # is the cheapest real signal: a fresh candle means the last pass ran,
    # fetched, and wrote without throwing.
    scan_cache = REPO / "data" / "scan_5m_BTC.jsonl"
    last_ts = None
    if scan_cache.exists():
        lines = scan_cache.read_text(encoding="utf-8").splitlines()
        if lines:
            try:
                last_ts = json.loads(lines[-1]).get("t")
            except (json.JSONDecodeError, AttributeError):
                pass
    fresh = last_ts is not None and datetime.fromtimestamp(
        last_ts, timezone.utc).strftime("%Y-%m-%d") == today
    check(fresh, "intraday-2.1 scan cache has a fresh candle today "
          "(data/scan_5m_BTC.jsonl) — if not: check run-scan.sh in cron.log",
          warn=True)

    # STAGE 1'S EFFECT, on the ARTEFACT (finding R-10). The three checks
    # above in `wiring_checks` assert that the runner CALLS the harvests,
    # and all three were green on the day the block wrote zero rows: the
    # capture-date requirement refused every append and the pool did not
    # exist. A check on the invocation verifies wiring, and wiring is not
    # effect.
    #
    # A warning rather than a failure: the pool legitimately stops growing
    # once every anomaly the journal can produce is already captured — the
    # dedupe is one entry per source anomaly, by design. What must never
    # again be silent is the pool being ABSENT after the block has run.
    pool = REPO / "data" / "idea_pool.jsonl"
    check(pool.exists(),
          "stage 1's idea pool EXISTS (data/idea_pool.jsonl) — the file "
          "itself is the effect; the runner calling the harvest is not")
    if pool.exists():
        n = len([l for l in pool.read_text(encoding="utf-8").splitlines()
                 if l.strip()])
        check(n > 0, f"stage 1's idea pool holds {n} idea(s) — a pool that "
              "exists and is empty is the same silence one file later",
              warn=True)


def summary(fails: list, warns: list) -> str:
    """The last line — and the OPS section of the dashboard, which reads
    exactly this string.

    IT NAMES THEM. "0 failure(s), 1 warning(s)" told the reader something
    was wrong without saying what, on the one surface whose job is to make
    the system's state actionable (panel round 14, two voices). A warning
    nobody can act on is a warning nobody acts on. ONE line: `_health_
    summary` in the runner takes the last line of this output.
    """
    out = f"health: {len(fails)} failure(s), {len(warns)} warning(s)"
    if fails:
        out += " — FAIL: " + "; ".join(fails)
    if warns:
        out += " — WARN: " + "; ".join(warns)
    return out


def main() -> int:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    static_checks()
    if (REPO / "data" / "cron.log").exists():
        vps_checks(today)
    else:
        print("SKIP  VPS checks (no data/cron.log — static checkout)")
    print("\n" + summary(fails, warns))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
