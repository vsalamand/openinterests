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
(warnings don't fail).

QUI LIT L'EXIT CODE, EN CONTINU (finding [Q3] du gate, 2026-08-16 —
« sinon la classe de défaut n'est pas close, seulement son instance ») :
`report.yml` tourne CHAQUE JOUR à 07:45 UTC et son étape « Dump » se
termine par `[ "$HC" -eq 0 ] && [ "$SM" -eq 0 ]` — un FAIL ici rend le
job GitHub rouge ET poste une notification sur le bot Telegram AGENT
(décision de Vincent, 2026-08-16 : alerte sans blocage). Un check de ce
fichier qui se désynchronise du code est donc visible en un jour au
plus, sur deux canaux. C'est ce circuit qui a exposé, dès son premier
passage, les deux invariants restés FAIL muets pendant des jours.
La revue hebdomadaire le lit aussi (docs/WEEKLY-REVIEW.md, étape 1).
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
    # Le canal de livraison de la revue hebdo (2026-08-17, Vincent :
    # « où est-ce que je les reçois ? ») — même classe que probe.yml,
    # un marqueur lu et consommé, jamais un runner de production.
    "notify.yml": "analysis/send_notify.py",
    "preview.yml": "deploy/preview.py",
    "web.yml": "deploy/setup-web.sh",
    "hlflow.yml": "deploy/restart-hlflow.sh",
    "qa.yml": "deploy/run-qa.sh",
    # Le canal d'installation du runner auto-heberge (round CTO
    # self-hosted-runner-v1, 2026-08-23) : action de PRODUCTION, son
    # propre canal, jamais la sonde.
    "runner.yml": "deploy/setup-runner.sh",
    # Le canal de déploiement du shadow M1-C1 + archivage (2026-09-01) —
    # le SEUL déploiement de la surface ACTIVE, et jusqu'ici absent de ce
    # garde (constat de l'audit hebdo du 2026-09-06) : une édition de
    # sonde laissée dessus aurait été invisible.
    "deploy-exp3.yml": "deploy/setup-exp3.sh",
}
MARKER_WORKFLOWS = ["intraday.yml", "run-now.yml", "report.yml", "panel.yml",
                    "envsync.yml", "backup.yml", "probe.yml", "preview.yml",
                    "web.yml", "hlflow.yml", "notify.yml",
                    "runner.yml"]
#: journals written at runtime — each must ride DATA_KEEP and be gitignored.
JOURNALS = ["data/metrics.jsonl", "data/cards.jsonl", "data/shadow_cards.jsonl",
            "data/filtered_cards.jsonl",
            # Stage 1's harvest pool (docs/INTRADAY-CYCLE.md). Runtime-
            # written, so a runner that hard-resets without it in
            # DATA_KEEP silently drops every captured idea — and with it
            # the CAPTURE DATES, which are the temporal lock.
            "data/idea_pool.jsonl",
            "data/findings.jsonl",
            # Les setups tués par `axis_gate` (phase 1.1, siège CTO
            # 2026-08-15). Le SEUL point de perte de capture du scan :
            # non préservé, on reperd exactement ce qu'on vient de
            # commencer à mesurer, et « pas d'alpha » redevient
            # indiscernable de « pas de données ».
            "data/dropped_axis_gate.jsonl",
            # Le journal immuable des lectures dominicales de l'étape 7
            # (comex 2026-08-16, verrou (b), 4 voix sur 4) : le compteur
            # de persistance de la barre B se DÉRIVE de ces lignes.
            # Perdu au reset, la barre repart de zéro en silence et un
            # terme peut motiver un bump avec une persistance inventée.
            "data/stage7_reads.jsonl",
            "data/market_history.jsonl", "data/levels_outcomes.jsonl",
            "data/ratings.jsonl",
            # Le compteur d'alertes du cron de positioning. Non
            # couvert par `data/hlpos_*.jsonl` : un `.json` sans `l`,
            # donc traçable par git et effaçable par le reset — les
            # compteurs `fail_*` seraient repartis de zéro chaque
            # matin et le seuil de deux échecs jamais franchi
            # (constat [Q6] du gate).
            "data/hlpos_state.json",
            # Le plafond de générations (Vincent 2026-08-14). Effacé
            # par le reset, il se remet à zéro chaque matin et ne
            # borne plus rien — un plafond qui ne compte pas est un
            # plafond décoratif.
            "data/gen_budget.json"]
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
#: 2026-08-23 ajoute les trois RAPPORTS D'ANALYSE du dimanche, et c'est
#: la MÊME classe une troisième fois : l'étape 7, le recensement de
#: sélection et la calibration par axe (livrés les 15-16 août) portent
#: la forme `{date}-*.md` et n'ont jamais rejoint cette liste. Ils sont
#: donc comptés comme des LIVRAISONS : `product_is_alive` aurait tenu
#: ses deux alarmes au vert un dimanche où le produit n'a rien publié —
#: y compris « le dernier brief COMPLET a 6 jours, le produit est mort
#: derrière une surface verte », que trois fichiers d'analyse suffisent
#: à éteindre. Masqué aujourd'hui par le cran zéro (qui lit la
#: fraîcheur de market_history), donc dormant jusqu'au jour où le
#: shadow sort — c'est-à-dire le jour exact où l'alarme redevient
#: nécessaire. Trouvé en démasquant le saut silencieux de `ran_today` :
#: le WARN « un brief complet émet une carte de contrôle » réclamait
#: une carte shadow pour trois rapports d'analyse.
DERIVED_SUFFIXES = ("-panel-", "-tactical", "-agent", "-x.md",
                    "-dashboard", "-tenx", "-checkin",
                    "-stage7", "-selection", "-calibration")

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
    # THE QA GATE (2026-08-13, Vincent: "rien ne merge sans passage qa").
    # A leader in the CTO's team, not a comex seat: the CTO answers
    # before ("what breaks quietly by design"), QA answers after ("is the
    # proof real or asserted"). Sonnet, not Fable — defect volume against
    # a written grid.
    # DÉSYNCHRONISÉ PUIS RÉPARÉ (2026-08-16, premier rouge du report
    # planifié) : ce check assertait `models=ANTHROPIC_MODELS`, l'état
    # d'AVANT le correctif sans-repli du 2026-08-15 (Vincent : « CE
    # N'EST PAS NORMAL D'UTILISER FABLE ») — le code est passé au tuple
    # à un élément et l'invariant est resté sur l'ancien monde, en FAIL
    # muet pendant que rien ne lisait l'exit code. Il asserte maintenant
    # le contrat COURANT, qui est plus fort : un seul modèle, Sonnet,
    # aucun repli possible.
    qa = (REPO / "analysis" / "qa.py").read_text(encoding="utf-8")
    check("models=(QA_MODEL,)" in qa
          and 'QA_MODEL = "claude-sonnet-5"' in qa
          and "FRONTIER_ANTHROPIC_MODELS" not in qa,
          "the QA gate runs on Sonnet, not Fable (Vincent's cost call)")
    check("return BLOCK" in qa,
          "the QA gate fails CLOSED — an unreadable verdict must never "
          "become an authorisation to merge")
    ship_md = (REPO / ".claude" / "skills" / "ship" / "SKILL.md").read_text(
        encoding="utf-8")
    for name in ("run-qa.sh", "restart-hlflow.sh"):
        sh = (REPO / "deploy" / name).read_text(encoding="utf-8")
        check("/tmp/oi-tree.lock" in sh and "flock -w" in sh,
              f"{name} serialises on the shared git tree — two channels "
              "fetching one ~/openinterests corrupted each other's refs "
              "on the QA runner's first fire")
    check((REPO / "deploy" / "run-qa.sh").exists(),
          "the QA gate has its own runner — it squatted the probe, whose "
          "10-minute cap is correct for a diagnostic and an amputation "
          "for a chunked review")
    check("analysis/qa.py" in ship_md,
          "the ship loop runs the QA gate — a gate nobody invokes is the "
          "R-10 class, a check wired to no decision")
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
    # THE HL FLOW COLLECTOR (2026-08-13). Its install/refresh/restart
    # block is SHARED between run-daily (every morning) and
    # restart-hlflow (the on-demand production channel), so the two can
    # never drift — a second copy of it is the twin defect this project
    # keeps paying for. run-daily must still SOURCE it, or the whole
    # block silently stops running.
    installer = (REPO / "deploy"
                 / "hlflow-install.sh").read_text(encoding="utf-8")
    check("deploy/hlflow-install.sh" in daily,
          "run-daily sources the shared collector installer — extracted, "
          "it must stay wired or the daemon is never deployed at all")
    # THE HL FLOW COLLECTOR (2026-08-13). Five of eight families cannot
    # run on six of thirteen instruments without it, and its collection
    # CANNOT BE BACKFILLED — trades are not served historically, so a
    # day it does not run is a day lost for good.
    check("hlflow.service" in installer and "systemctl --user enable" in installer,
          "run-daily installs and enables the Hyperliquid flow DAEMON "
          "from the versioned unit — the project's first systemd service "
          "must not live only on the box")
    check("import websockets" in installer and "pip install" in installer,
          "run-daily installs the daemon's ONE dependency — a venv "
          "maintained by hand is how a daemon ships and collects nothing")
    check("timeout 180 ./.venv/bin/pip install" in installer
          and "timeout 15 systemctl --user enable" in installer,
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
    check("hlflow_ws.py --once" in installer,
          "the aggregator runs separately from the daemon: the daemon's "
          "one job is to lose no trade")
    check("*/5 * * * *" in installer and "hlflow_ws.py --once" in installer,
          "the aggregator's crontab line still gets installed — it moved "
          "out of run-daily into the shared installer, and its absence "
          "would be a regression onto the 13 August component")
    check("oi-hlagg.lock env PYTHONPATH=" in installer,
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
    # qa.yml rejoint la liste : le gate relit un diff par MORCEAUX
    # avec un appel modele par morceau, donc plusieurs minutes sont
    # son cas NORMAL — il a deja ete ampute une fois par le plafond
    # de 10 min de la sonde, qu'il squattait le temps d'exister.
    for wf in ("run-now.yml", "intraday.yml", "eventcheck.yml",
               "qa.yml"):
        text = (REPO / ".github" / "workflows" / wf).read_text(encoding="utf-8")
        mins = [int(ln.split(":")[1]) for ln in text.splitlines()
                if ln.strip().startswith("timeout-minutes:")]
        check(bool(mins) and min(mins) >= 30,
              f"{wf} allows a full pipeline run to finish (>= 30 min)")
    # UN VERROU QUE DEUX ÉCRIVAINS SUR TROIS IGNORENT N'EST PAS UN
    # VERROU. Tous les canaux de marqueur partagent UN seul
    # ~/openinterests. `qa.yml` prenait `/tmp/oi-tree.lock` avant
    # d'écrire dans `.git` ; `probe.yml` et `report.yml` fetchaient sans
    # le prendre. Cause épinglée le 2026-08-15, après avoir été déclarée
    # NON épinglée la veille :
    #     error: cannot lock ref 'refs/remotes/origin/<branche>':
    #            is at 0ac3735 but expected f859862
    # Une sonde fetchait pendant que le gate fetchait ; le gate sortait
    # en erreur SANS AVOIR RIEN JUGÉ — un blocage qui ressemble à un
    # verdict, ce que ce gate existe précisément pour ne pas être.
    #
    # L'ASSERTION PORTE SUR LA LIGNE EXÉCUTABLE, PAS SUR LE FICHIER
    # (constat [Q5] du gate QA sur la première version) : un `flock`
    # retiré du code mais cité dans un COMMENTAIRE — et les commentaires
    # ajoutés dans probe.yml le citent — passait vert. Chaque ligne qui
    # contient `git fetch` doit elle-même porter le verrou.
    for wf in ("probe.yml", "report.yml", "qa.yml"):
        text = (WF / wf).read_text(encoding="utf-8")
        fetches = [ln for ln in text.splitlines()
                   if "git fetch" in ln and not ln.strip().startswith("#")]
        for ln in fetches:
            check("flock" in ln and "/tmp/oi-tree.lock" in ln,
                  f"{wf}: the line running `git fetch` takes the tree lock "
                  "(one tree, one writer at a time)")
    # LE REGISTRE DE PRÉ-ENREGISTREMENT EST-IL LU, ET INTACT ?
    #
    # Phase 2 (siège Risk, 4 voix sur 4, 2026-08-15). La règle « un seuil
    # ne se juge que sur des cartes futures » existait dans un document
    # depuis le 2026-08-11 et demandait à quelqu'un de se souvenir, six
    # semaines plus tard, de ce qui était déjà vu. Elle est structurelle
    # maintenant — à condition que le lecteur tourne.
    # L'ETAPE 7 A-T-ELLE UN DECLENCHEUR ? La decomposition du R tournait
    # tous les matins sans que rien ne la consomme — l'etape 7 du cycle
    # existait en pieces et ne rebouclait pas. Cette assertion est ce qui
    # empeche qu'elle y retourne.
    check("analysis/optimise.py" in daily,
          "run-daily runs stage 7 weekly — the R decomposition had no "
          "consumer, which is what separates measuring from learning")
    # DÉSYNCHRONISÉ PUIS RÉPARÉ (2026-08-16, premier rouge du report
    # planifié) : l'ancienne version exigeait `optimise.py` à moins de
    # 400 caractères du garde dominical — les blocs de commentaires du
    # runner l'ont poussé au-delà et le check est passé FAIL en silence.
    # La forme robuste : extraire le bloc `if ... = "7" ... fi` (le `fi`
    # fermant est en colonne 0, les blocs internes sont indentés) et
    # asserter que CHAQUE appel d'optimise.py vit dedans — la distance
    # en caractères n'a jamais été l'invariant, le garde l'est.
    _sun = re.search(r'if \[ "\$\(date -u \+%u\)" = "7" \]([\s\S]*?)\nfi\b',
                     daily)
    check(_sun is not None and "optimise.py" in _sun.group(1)
          and daily.count("optimise.py") == _sun.group(1).count("optimise.py"),
          "stage 7 fires WEEKLY, not daily — a proposal generator run "
          "every morning is a drift generator")
    # Le recensement de la sélection vit dans le MÊME bloc dominical
    # (comex 2026-08-16) — même cadence, même doctrine sans `|| true`.
    check(_sun is not None and "selection_census.py" in _sun.group(1),
          "the Sunday block runs the selection census — the converged "
          "answer to 'why zero selected cards' needs a weekly reader")
    check("analysis/prereg_read.py" in daily,
          "run-daily reads the pre-registered hypotheses — a registry "
          "nobody executes is a document of intent")
    # LE RUNNER ATTEND LE SCAN, IL NE MEURT PAS DESSUS (2026-08-16,
    # premier rouge du report planifié) : run-scan.sh (*/5) tient les
    # verrous des runners pendant TOUTE sa passe, et un `flock -n` à
    # :30 pile perdait la course et sautait le RUN DU JOUR. Budget
    # monté de 120 à 300 s le 2026-08-21 (verdict CTO 4/4) : la passe
    # de scan a grossi avec SOL/HYPE/ZEC/RWA/T6-T8 et dépassait 120 s
    # à 13:00 — saut à 13:02:01 pile trois jours de suite. L'attente
    # reste BORNÉE : un vrai double-run dépasse toujours 300 s et le
    # saut reste journalisé comme la panne qu'il est. Le scan, lui,
    # DOIT rester non-bloquant — une passe de 5 minutes qui attend est
    # une passe qui s'empile.
    for runner in ("run-daily.sh", "run-eventcheck.sh", "run-intraday.sh"):
        rtext = (REPO / "deploy" / runner).read_text(encoding="utf-8")
        check("flock -w 300 9" in rtext and "if ! flock -n 9" not in rtext,
              f"{runner} WAITS (bounded) for the 5-min scan's lock instead "
              "of skipping the whole day on a seconds-long race")
    scan_sh = (REPO / "deploy" / "run-scan.sh").read_text(encoding="utf-8")
    check(scan_sh.count("flock -n") >= 3 and "flock -w" not in scan_sh,
          "run-scan stays NON-blocking on every lock — a 5-minute pass "
          "that waits is a pass that piles up")
    sys.path.insert(0, str(REPO / "src"))
    from openinterests.research import prereg as _prereg
    entries = _prereg.load(REPO / "docs" / "PREREGISTRATIONS.jsonl")
    check(not any(e.get("tampered") for e in entries),
          "no pre-registered hypothesis was edited after the fact "
          "(a threshold moved afterwards makes the timestamp decorative)")

    # LE SHADOW EST-IL RÉELLEMENT ARMÉ DANS LES DEUX RUNNERS ?
    #
    # Vincent a tranché « A » le 2026-08-15 : le produit lecteur ne
    # publie plus. Un shadow armé dans run-daily et oublié dans
    # run-intraday publierait le brief de 13:00 en croyant se taire —
    # une décision appliquée à moitié, ce qui est pire que pas appliquée
    # du tout, parce que personne ne la vérifie deux fois.
    # LES TROIS runners, pas deux : `run-eventcheck.sh` publie un BRIEF
    # COMPLET quand une clôture casse un trigger permanent, de nuit. Il
    # manquait au premier armement et la parité ne le regardait pas —
    # la décision avait donc un trou que rien de vert ne signalait
    # (constat [Q4] du gate QA).
    armed = {sh: "OI_SHADOW=1" in (REPO / "deploy" / sh).read_text(
        encoding="utf-8")
        for sh in ("run-daily.sh", "run-intraday.sh", "run-eventcheck.sh")}
    check(all(armed.values()) or not any(armed.values()),
          "the shadow decision is applied to EVERY publishing runner or to "
          "none (armed: "
          + ", ".join(k for k, v in sorted(armed.items()) if v)
          + " / not armed: "
          + (", ".join(k for k, v in sorted(armed.items()) if not v) or "—")
          + ") — a half-applied product decision publishes what it claims "
            "to silence")
    # LE CRAN ZÉRO suit la même règle (Vincent, 2026-08-16) : armé dans
    # un runner et pas l'autre, le 06:30 paierait la génération que le
    # 13:00 croit coupée — une décision de coût appliquée à moitié. Et
    # jamais SANS le shadow : zéro sans shadow serait un produit qui
    # publie sans rien générer (le code le rend inerte, ce check rend
    # l'incohérence VISIBLE au lieu de silencieusement inoffensive).
    zero = {sh: "OI_SHADOW_ZERO=1" in (REPO / "deploy" / sh).read_text(
        encoding="utf-8")
        for sh in ("run-daily.sh", "run-intraday.sh", "run-eventcheck.sh")}
    check(all(zero.values()) or not any(zero.values()),
          "the shadow ZERO notch is armed in EVERY runner or in none "
          "(armed: "
          + (", ".join(k for k, v in sorted(zero.items()) if v) or "—")
          + ") — a half-applied cost decision keeps paying what it claims "
            "to cut")
    check(not any(zero.values()) or all(armed.values()),
          "the zero notch never rides without the shadow itself — "
          "OI_SHADOW_ZERO=1 without OI_SHADOW=1 is an inert flag that "
          "reads as a decision")
    # PHASE 0a DE LA ROADMAP (docs/PRODUIT-ROADMAP.md, 2026-08-29) : LE
    # PANEL EST COUPÉ PAR DESTINATION. La décision du 2026-08-16 a coexisté
    # treize jours avec des rounds payés chaque jour — le cran zéro coupait
    # la génération dans daily_brief, mais le panel est un AUTRE processus
    # et ses chemins d'appel (dont un `if true` dans run-daily.sh) ne
    # portaient aucun garde. Deux assertions, au sens du principe
    # affirmation → observable → preuve → horodatage : le garde existe au
    # seuil de la dépense (wiring), et le journal des métriques ne porte
    # AUCUNE ligne d'usage panel datée d'après la coupure (effet — lu sur
    # le VPS, où le journal vit ; voir panel_spend_after_cut).
    check("shadow.zero_cost(env)" in panel,
          "panel.py carries the zero-notch guard at its own threshold — "
          "the spend — so every call site is covered by destination")
    ok, why = panel_spend_after_cut()
    check(ok, "panel spend since the 0a cut: " + why)
    # PHASE 0d : le watchdog d'exécution est CÂBLÉ — le script existe, le
    # runner installe son cron, le smoke écrit la trace datée que la table
    # lit. L'effet (il a tourné, il alerte) se vérifie côté VPS dans
    # vps_checks — ceci n'est que le wiring, jamais la preuve.
    check((REPO / "deploy" / "watchdog.py").exists(),
          "deploy/watchdog.py exists (phase 0d execution monitor)")
    daily_wd = (REPO / "deploy" / "run-daily.sh").read_text(encoding="utf-8")
    check("deploy/watchdog.py" in daily_wd and "WATCHDOG_LINE" in daily_wd,
          "run-daily installs the watchdog cron line (07:40 UTC)")
    smoke_wd = (REPO / "deploy" / "smoke.py").read_text(encoding="utf-8")
    check("smoke_last.json" in smoke_wd,
          "smoke writes its dated execution trace (data/smoke_last.json)")

    # UNE QUESTION POSÉE À UN SIÈGE A-T-ELLE SA RÉPONSE DANS LE DÉPÔT ?
    #
    # Le 2026-08-15, répondre à « que dit le CTO » a demandé de
    # l'archéologie sur des identifiants de run GitHub — et a révélé que
    # DEUX rounds CTO avaient échoué sans que personne le remarque. Un
    # siège muet se lit alors comme un siège d'accord, ce qui est la
    # pire lecture possible d'une absence.
    #
    # WARN et pas FAIL : une question posée aujourd'hui attend
    # légitimement sa réponse. Au-delà de deux jours, c'est un oubli.
    from datetime import date as _date, timedelta as _td
    cutoff = str(_date.today() - _td(days=2))
    for q in sorted((REPO / "docs" / "consult").glob("*.md")):
        if q.stem.endswith("-answers"):
            continue
        if q.name[:10] >= cutoff:          # posée il y a moins de 2 jours
            continue
        check(q.with_name(q.stem + "-answers.md").exists(),
              f"docs/consult/{q.name} carries its seat answers in the repo "
              "(a verdict nobody can retrieve was not rendered)", warn=True)
    # LE KPI QUALITÉ EST-IL LU ? Il a été construit et branché à rien le
    # même jour (2026-08-14) — la classe « qui lit la sortie » reproduite
    # dans l'instrument censé la mesurer. Cette assertion est ce qui
    # empêche qu'il y retourne.
    check("analysis/gate_failures.py" in daily,
          "run-daily prints the gate quality KPI — an instrument nobody "
          "runs measures nothing, which is the defect it exists to name")
    wr = (REPO / "src" / "openinterests" / "weekly_report.py").read_text(
        encoding="utf-8")
    check("gate_kpi_line(" in wr and "gate_kpi_line(rows)" in wr,
          "the weekly report carries the gate rejection rate in OPS")
    check("hlflow_effect.py" in daily,
          "the DAILY path runs the effect check too — it was on the "
          "manual channel only, so the unattended 06:30 restart had no "
          "guard at all, which is the 13 August configuration exactly")
    # LE MÊME NOM DES DEUX CÔTÉS, LU DES DEUX CÔTÉS. Vérifier la chaîne
    # dans l'installeur puis, séparément, dans le lecteur, ne détecte pas
    # une DIVERGENCE — et il y en avait une : l'installeur exportait
    # HLFLOW_RESTART_TS, `hlflow_effect.py` lisait RESTART_TS. Le
    # contrôle censé garantir que les deux canaux restent synchronisés
    # était aveugle à exactement ce qu'il surveille (constat [Q6]).
    eff = (REPO / "deploy" / "hlflow_effect.py").read_text(encoding="utf-8")
    exported = set(re.findall(r"export\s+([A-Z_]*RESTART_TS)", installer))
    read = set(re.findall(r'environ\.get\("([A-Z_]*RESTART_TS)"', eff))
    check(bool(exported) and exported == read,
          f"the restart instant carries ONE name end to end "
          f"(installer exports {sorted(exported) or '—'}, the effect "
          f"check reads {sorted(read) or '—'})")
    check("systemctl --user restart hlflow.service" in installer,
          "the daemon is restarted onto freshly reset code every run — "
          "it is the first process here that outlives its deployment, "
          "so without this a fix never reaches it")
    check("os._exit(143)" in coll and "_LIVE" in coll,
          "SIGTERM flushes then EXITS HARD — the daily restart must not "
          "cost the buffer, and a SystemExit unwinding an asyncio loop "
          "left the unit stuck `deactivating` on the first deploy")
    check("hlpos" not in coll,
          "the WAL aggregator kept its SINGLE job (CTO seat): a slow dex "
          "call would not raise, it would DELAY the WAL fold — and the "
          "WAL is the one thing here that cannot be re-taken")
    check("hlpos_cron.py" in installer and "oi-hlpos.lock" in installer,
          "the positioning snapshot is a SECOND script on the same clock, "
          "with its own lock")
    cron_src = (REPO / "deploy" / "hlpos_cron.py").read_text(encoding="utf-8")
    # PAS DE LECTURE DE TEXTE SOURCE ICI (constat [Q5] du gate : elle
    # resterait verte sur du code mort). Le COMPORTEMENT est couvert par
    # tests/test_hlpos.py, qui appelle `snapshot()` avec un dex mort et
    # un book manquant et assère les alertes produites. Ce qui reste ici
    # est ce qu'un test ne peut pas voir : que le cron ait trois issues,
    # donc qu'il puisse dire « dégradé ».
    # Le COMPORTEMENT des trois codes est couvert par un test qui
    # appelle `main()` ; ici on n'assère plus de texte source (constat
    # [Q5] : la constante peut exister et n'être jamais atteinte).
    # ON APPELLE, ON NE LIT PAS LE SOURCE (constat [Q5] du gate : la
    # version précédente cherchait "def pair_by_name" dans le fichier,
    # ce qui reste vert sur une fonction devenue morte — le défaut que
    # le commentaire trois lignes plus haut venait justement de refuser
    # de commettre).
    sys.path.insert(0, str(REPO / "src"))
    from openinterests.intraday import hlpos as _hlpos
    _drifted = _hlpos.pair_by_name(
        [{"universe": [{"name": "INCONNU"}, {"name": "GOLD"}]},
         [{"openInterest": "999"}, {"openInterest": "100"}]],
        {"xyz:GOLD"}, "xyz")
    check(_drifted == [{"book": "xyz:GOLD", "oi": 100.0, "funding": None}],
          "a book inserted by the dex cannot shift gold's open interest "
          "onto another name (pairing is by NAME, not by array index)")
    _holed = _hlpos.usable_window(
        [{"t": 1000, "oi_btc": 1.0}, {"t": 4000, "oi_btc": 2.0}], 4000, 86400)
    check(len(_holed) == 1,
          "a holed series is REFUSED, never interpolated — two points ten "
          "minutes apart would make a fabricated OI change nothing in the "
          "data would flag")
    check("data/hlpos_*.jsonl" in daily,
          "the positioning archive rides DATA_KEEP — it cannot be "
          "backfilled, so a reset that wipes it loses those days for good")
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
    # qa.yml left MARKER_WORKFLOWS 2026-09-06 (CI capacity chantier,
    # PRs #423-427): it is `workflow_call`-only now, never push-triggered,
    # so it cannot carry `!github.event.forced` itself — the guard moved
    # to its caller. tests.yml's own guard is deliberately a STEP, not a
    # job `if:` (a job an `if:` skips reads as "success" to branch
    # protection, exactly what a guard must not do) — assert that step
    # instead of the retired string.
    tests_yml = (WF / "tests.yml").read_text(encoding="utf-8")
    check("github.event.forced" in tests_yml and "exit 1" in tests_yml,
          "tests.yml refuses a forced push as a failing step, covering "
          "qa.yml (called via workflow_call, itself unable to guard)")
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


def shadow_zero_is_armed(repo=None) -> bool:
    """Le cran zéro du shadow est-il armé dans le dépôt ?

    Même autorité que la visibilité du shadow : le TEXTE des runners, où
    la décision vit (`export OI_SHADOW_ZERO=1`, littéral — le contrat).
    `any` et pas `all` : un seul runner armé suffit à couper une
    génération ; la parité entre runners est un échec à part entière.
    Un dépôt de test sans `deploy/` lit simplement « désarmé ».
    """
    root = repo or REPO
    try:
        return any(
            "OI_SHADOW_ZERO=1" in (root / "deploy" / sh).read_text(
                encoding="utf-8")
            for sh in ("run-daily.sh", "run-intraday.sh",
                       "run-eventcheck.sh"))
    except OSError:
        return False


#: Premier jour UTC où le garde du panel est en production. Les rounds du
#: 2026-08-29 (06:33, 13:03) ont pu tourner AVANT le merge du garde — le
#: contrôle d'effet commence donc au lendemain, pour ne jamais compter
#: comme fuite un round antérieur à la coupure. SI LE SHADOW SORT PUIS
#: QUE LE CRAN ZÉRO EST RÉARMÉ un jour : le réarmement est une nouvelle
#: décision, et cette date se met à jour dans la MÊME livraison — sinon
#: les rounds légitimes de l'intervalle seraient comptés comme fuite.
PANEL_CUT_DAY = "2026-08-30"


def panel_spend_after_cut(repo=None) -> "tuple[bool, str]":
    """(ok, why) — LE PANEL A-T-IL DÉPENSÉ APRÈS SA COUPURE ?

    Le contrôle d'EFFET de la phase 0a : le garde dans panel.py est du
    wiring, ceci est la preuve. Chaque round de panel écrit une ligne
    `product: "panel"` dans data/metrics.jsonl (journal_usage) — tant que
    le cran zéro est armé dans les runners, toute ligne datée d'après
    PANEL_CUT_DAY est un round payé contre la décision. Lu sur le VPS, où
    le journal vit ; un arbre de dev sans journal lit « rien à lire ».
    """
    root = repo or REPO
    if not shadow_zero_is_armed(repo=root):
        return True, "cran zéro désarmé — le panel a le droit de dépenser"
    mp = root / "data" / "metrics.jsonl"
    if not mp.exists():
        return True, "pas de journal de métriques ici — rien à lire"
    bad = []
    try:
        for ln in mp.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(ln)
            except ValueError:
                continue
            if row.get("product") == "panel" \
                    and str(row.get("ts", ""))[:10] >= PANEL_CUT_DAY:
                bad.append(f"{row.get('ts')} ({row.get('round')})")
    except OSError:
        return True, "journal illisible — rien à conclure"
    if bad:
        return False, ("des jetons panel dépensés APRÈS la coupure : "
                       + ", ".join(bad[:6]))
    return True, (f"aucune ligne d'usage panel depuis {PANEL_CUT_DAY} — "
                  "la coupure par destination tient")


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
    # LE CRAN ZÉRO DU SHADOW (Vincent, 2026-08-16) : la génération est
    # coupée, donc « pas de brief complet frais » est la DÉCISION, pas
    # une panne — l'alarme qui hurlerait chaque mardi serait éteinte en
    # une semaine. La vitalité change d'instrument, elle ne disparaît
    # pas : market_history est écrite par CHAQUE run avant le garde
    # zéro, week-ends compris, donc une archive fraîche prouve que le
    # pipeline tourne, et une archive vieille reste un rouge franc.
    if shadow_zero_is_armed(root):
        newest = None
        hist = root / "data" / "market_history.jsonl"
        try:
            for ln in hist.read_text(
                    encoding="utf-8").splitlines()[-40:]:
                m = re.search(r'"date":\s*"(\d{4}-\d{2}-\d{2})"', ln)
                if not m:
                    continue
                d = datetime.strptime(m.group(1), "%Y-%m-%d").replace(
                    tzinfo=timezone.utc)
                ts = int(d.timestamp()) + 6 * 3600 + 30 * 60
                newest = ts if newest is None else max(newest, ts)
        except OSError:
            newest = None
        if newest is None:
            return False, ("shadow zéro armé et aucune ligne "
                           "market_history — le run quotidien ne tourne "
                           "pas du tout")
        age_h = int((now_ts - newest) / 3600)
        if age_h > 36:
            return False, (f"shadow zéro armé et market_history vieille "
                           f"de {age_h}h — le pipeline a cessé de tourner "
                           "derrière un silence décidé")
        return True, (f"shadow zéro : le lecteur est volontairement muet, "
                      f"le pipeline vit (market_history {age_h}h)")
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


def _fresh_skip_lines(now_ts: int, repo, predicate) -> "list | None":
    """Lines of `data/daily_skips.log` within the last 3 days that
    `predicate` accepts, or `None` if the file does not exist yet.

    THREE runners write to this ONE file, over TWO unrelated locks:
    `run-daily.sh` and `run-eventcheck.sh` share `/tmp/oi-daily.lock`
    ("daily-skip:"/"eventcheck-skip:"), `run-intraday.sh` holds its OWN
    `/tmp/oi-intraday.lock` ("intraday-skip:"). `predicate` is what
    keeps a caller from pooling them — see `daily_skips`.

    ET DEPUIS LE 2026-08-21, CE FICHIER PORTE UN QUATRIÈME TYPE
    D'ÉVÉNEMENT : la durée d'attente d'un verrou (`*-lock: waited Ns`),
    écrite par un run qui a ATTENDU PUIS RÉUSSI — l'inverse exact d'un
    saut. Le prédicat doit donc être POSITIF (ne matcher que les sauts
    réels) et jamais négatif : `"intraday-skip:" not in ln` acceptait
    les trois lignes d'attente, et deux runs contendus-mais-réussis en
    trois jours auraient déclenché « le verrou est coincé, le produit ne
    livre pas » sur des runs qui ont livré. Le correctif du 08-21 rend
    justement l'attente NORMALE : la fausse alarme était programmée.

    ET LE FILTRE PASSE AVANT LA FENÊTRE, jamais après (leçon déjà payée
    le 2026-08-16 sur `lab_cards[-10:]` du smoke, où le trafic swing
    chassait les cartes du labo hors de la fenêtre) : les lignes
    d'attente, bien plus fréquentes que les sauts, pousseraient sinon
    un vrai saut hors des vingt dernières lignes.
    """
    root = repo or REPO
    log = root / "data" / "daily_skips.log"
    if not log.exists():
        return None
    from datetime import datetime as _dt
    fresh = []
    for ln in [l for l in log.read_text(encoding="utf-8").splitlines()
              if l.strip() and predicate(l)][-20:]:
        try:
            ts = _dt.strptime(ln.split()[0], "%Y-%m-%dT%H:%M:%SZ")
            if now_ts - ts.replace(tzinfo=timezone.utc).timestamp() < 3 * 86400:
                fresh.append(ln)
        except Exception:                # noqa: BLE001
            continue
    return fresh


def daily_skips(now_ts: int, repo=None) -> "tuple[bool, str]":
    """Un saut est légitime ; deux de suite sont une panne.

    `run-daily`/`run-eventcheck` journalisent chaque saut horodaté sur
    `/tmp/oi-daily.lock` depuis 2026-08-14. Sans ce compteur, un verrou
    coincé est indiscernable de deux runs qui se croisent une fois — et
    c'est cette indistinction qui a laissé le produit à l'arrêt deux
    jours.

    TROUVÉ 2026-08-18 : `run-intraday.sh` écrit ses propres sauts
    ("intraday-skip:") dans ce MÊME fichier, sur un verrou SÉPARÉ
    (`/tmp/oi-intraday.lock`) — les compter ensemble faisait d'un saut
    daily isolé (légitime) plus un saut intraday isolé (légitime,
    ailleurs) un « 2 en 3 jours » qui accusait le mauvais verrou d'être
    coincé. Exclus ici ; `intraday_skips` les lit séparément.

    TROUVÉ 2026-08-23 : le prédicat était NÉGATIF (« tout sauf
    intraday-skip »), et depuis le 2026-08-21 ce fichier porte aussi les
    lignes d'ATTENTE (`*-lock: waited Ns`) écrites par un run qui a
    attendu puis RÉUSSI. Deux runs contendus-mais-réussis en trois jours
    auraient donc rendu FAIL « le produit ne livre pas » — sur des runs
    qui ont livré. Le prédicat est positif maintenant : seuls les sauts
    réels comptent.
    """
    fresh = _fresh_skip_lines(
        now_ts, repo,
        lambda ln: "daily-skip:" in ln or "eventcheck-skip:" in ln)
    if fresh is None:
        return True, "no daily skip recorded"
    if len(fresh) >= 2:
        return False, (f"{len(fresh)} daily/eventcheck runs skipped in "
                       "3 days — /tmp/oi-daily.lock is stuck, the "
                       "product is not shipping")
    return True, f"{len(fresh)} daily skip(s) in 3 days"


def scan_skips(now_ts: int, repo=None) -> "tuple[bool, str]":
    """Combien de passes du scan des */5 ont sauté faute de verrou.

    INFORMATION SEULEMENT — jamais un échec. `run-scan.sh` journalise ses
    sauts depuis le 2026-08-23 (avant, il sortait à 0 en silence : un
    verrou tenu arrêtait l'étape 1 de l'agent sans une ligne nulle part,
    l'incident du verrou intraday sur la seule étape que le shadow zéro
    laisse tourner). Une ligne qu'aucun lecteur ne relit est le défaut
    d'un cran au-dessus, d'où ce compte ici.

    AUCUN SEUIL N'EST POSÉ. À */5 la bonne barre n'est pas celle des
    runners quotidiens — deux sauts sur 288 passes sont normaux, deux
    sauts sur deux ne le sont pas — et toute barre qui REFUSE quelque
    chose est l'arbitrage de Vincent (clause du 2026-08-12). Le compte
    est publié, la barre attend sa décision.
    """
    fresh = _fresh_skip_lines(now_ts, repo, lambda ln: "scan-skip:" in ln)
    if fresh is None:
        return True, "no scan skip recorded"
    return True, (f"{len(fresh)} scan pass(es) skipped on a lock in 3 days "
                  "(information only — no bar set)")


#: Premier jour de capture du bras x-setups (2026-08-24, tir 06:33) ;
#: l'alerte « zéro capté deux jours de suite » (siège CTO, round
#: daily-x-setups-v1 : « un jour à zéro setup est-il un marché calme ou
#: une panne Grok ? ») ne s'arme qu'après deux jours pleins.
X_SETUPS_SINCE = "2026-08-24"


#: Le runner auto-hébergé est-il CENSÉ tourner ? `None` tant qu'il n'est
#: pas installé — sinon le contrôle ci-dessous crierait tous les jours
#: pour une machine qui n'existe pas, et une alerte qui se déclenche à
#: vide est une alerte que personne ne lit (la leçon du contrôle
#: week-end du scan). On bascule cette constante DANS le même commit que
#: la migration de `qa`/`probe` vers le runner, jamais avant.
#:
#: ARMÉE LE 2026-09-04, dans le commit même qui fait passer le job `qa`
#: sur `[self-hosted, vps]`. À partir d'ici, si le service du runner
#: s'arrête, les jobs n'ÉCHOUENT pas — ils font la QUEUE, indéfiniment, et
#: un verdict qui n'arrive jamais ressemble à un verdict qui tarde. C'est
#: le mode que cette constante existe pour rendre visible ; la laisser à
#: `None` un jour de plus livrerait la migration sans son garde-fou.
RUNNER_EXPECTED_SINCE = "2026-09-04"

def runner_unit(repo=None) -> str:
    """Le nom du service systemd, LU dans `setup-runner.sh` — jamais
    recopié (constat [Q6] du gate QA, 2026-08-23).

    Le nom vivait en dur des deux côtés : le script qui CRÉE l'unité, et
    la constante qui la VÉRIFIE. Renommer d'un côté seulement, et
    `runner_service()` interrogerait un service qui n'existe plus, en
    rendant vert par absence de correspondance — le défaut de surface
    jumelle, dans le garde-fou lui-même. Même discipline que
    `is_scan_card` ce matin : une décision, un seul endroit.
    """
    root = repo or REPO
    try:
        src = (root / "deploy" / "setup-runner.sh").read_text(encoding="utf-8")
    except OSError:
        return ""
    m = re.search(r"^UNIT=/etc/systemd/system/(\S+)\.service\s*$",
                  src, re.MULTILINE)
    return m.group(1) if m else ""


def runner_service(runner=None) -> "tuple[bool, str]":
    """Le runner auto-hébergé tourne-t-il ? (round CTO 2026-08-23, 4/4 GO
    « garde-fou dans le même commit que l'installation ».)

    LE MODE DE PANNE QU'IL FERME, et il est du type le plus cher ici :
    **un runner hors ligne ne fait pas échouer les jobs, il les met en
    file, indéfiniment.** Pas de rouge, pas d'alerte, pas de délai côté
    dépôt — le gate ne rend simplement jamais de verdict, et l'agent
    fusionne par API. « Vert par absence » déplacé d'un cran.

    POURQUOI `systemctl` ET PAS L'API GITHUB, contrairement à ce que le
    siège proposait : ce script tourne SUR le VPS, sans jeton GitHub, et
    en poser un ici mettrait une clé d'administration du dépôt sur la
    machine — exactement ce que la ligne « un runner qui lit les clés
    est un incident en attente » demande d'éviter. La vérification
    locale attrape en plus un cas que l'API ne voit pas : le service
    arrêté alors que GitHub garde le runner marqué `online` jusqu'à
    l'expiration de son sondage.

    CE QU'ELLE NE COUVRE PAS, dit franchement : le runner « en ligne
    mais bloqué » (processus vivant, jobs jamais lancés — mode nommé par
    ChatGPT). C'est le `timeout-minutes` au niveau du job qui force le
    rouge dans ce cas, et c'est lui la PREMIÈRE ligne — la correction de
    Claude : « un check quotidien pour un défaut qui bloque par job est
    mal calibré ; la fenêtre aveugle est de 24 h alors que l'agent
    fusionne en minutes ». Ce contrôle-ci est la défense en profondeur.
    """
    if RUNNER_EXPECTED_SINCE is None:
        return True, "self-hosted runner not expected yet (not installed)"
    unit = runner or runner_unit()
    if not unit:
        return False, ("cannot read the unit name out of setup-runner.sh — "
                       "the guard cannot check what it cannot name")
    try:
        out = subprocess.run(["systemctl", "is-active", unit],
                             capture_output=True, text=True, timeout=10)
        state = (out.stdout or "").strip() or "unknown"
    except (OSError, subprocess.SubprocessError) as e:
        return False, (f"cannot read {unit} state ({type(e).__name__}) — "
                       "undecidable, and a gate whose runner cannot be "
                       "checked is a gate that may be queueing in silence")
    if state != "active":
        return False, (f"{unit} is '{state}' — qa/probe jobs are QUEUEING, "
                       "not failing: no verdict will ever come, and a "
                       "merge would go through unjudged")
    return True, f"{unit} active (expected since {RUNNER_EXPECTED_SINCE})"


def runner_armed_coherently(repo=None) -> "tuple[bool, str]":
    """Le garde-fou est-il ARMÉ en même temps que la bascule ?

    CONSTAT [Q5] DU GATE QA (2026-08-23) : `RUNNER_EXPECTED_SINCE = None`
    livre le garde-fou INERTE, actif seulement à un commit ultérieur
    « non garanti d'arriver ». C'est mot pour mot ce que `prereg` a fait
    pendant huit jours ce mois-ci — construit, relu, fusionné, branché à
    rien.

    Une promesse ne ferme pas cette classe ; un contrôle si. Les deux
    faits doivent bouger ENSEMBLE : un workflow qui tourne sur le runner
    sans attente armée est un gate sans filet, et une attente armée sans
    aucun workflow dessus est une alarme qui criera à vide.
    """
    root = repo or REPO
    on_runner = []
    wf = root / ".github" / "workflows"
    if wf.is_dir():
        for f in sorted(wf.glob("*.yml")):
            try:
                txt = f.read_text(encoding="utf-8")
            except OSError:
                continue
            for ln in txt.splitlines():
                st = ln.strip()
                if st.startswith("runs-on:") and "self-hosted" in st:
                    on_runner.append(f.name)
                    break
    armed = RUNNER_EXPECTED_SINCE is not None
    if on_runner and not armed:
        return False, (f"{', '.join(on_runner)} run(s) on the self-hosted "
                       "runner but RUNNER_EXPECTED_SINCE is None — the "
                       "guard is inert: an offline runner would queue "
                       "those jobs for ever and nothing would say so")
    if armed and not on_runner:
        return False, ("RUNNER_EXPECTED_SINCE is armed but no workflow "
                       "runs on the self-hosted runner — an alarm that "
                       "fires over an empty room stops being read")
    if armed:
        return True, f"{len(on_runner)} workflow(s) on the runner, guard armed"
    return True, "no workflow on the self-hosted runner yet, guard idle"


def prereg_applied(repo=None) -> "tuple[bool, str]":
    """La règle candidate déclarée est-elle VRAIMENT au registre ?

    L'EFFET, PAS L'INVOCATION (garde-fou du 2026-08-03). `run-daily.sh`
    appelle `analysis/prereg_apply.py` derrière un `|| true` : la ligne
    peut échouer chaque matin sans que rien ne rougisse. Or ce qui
    compte n'est pas que le script tourne, c'est que la coupure
    train/test EXISTE — sans elle, la candidate n'est jugée sur rien et
    on ne l'apprendrait qu'en allant lire le registre à la main.

    Et c'est exactement l'histoire de ce module : `research/prereg.py`
    a vécu du 2026-08-15 au 2026-08-23 sans un seul appel en production,
    invisible parce que rien ne vérifiait son effet.

    AVERTISSEMENT, JAMAIS UN ÉCHEC : la déclaration peut légitimement
    être vide (aucune candidate en cours), et le verrou du comex peut
    légitimement refuser une inscription. Aucun des deux n'est une
    panne — mais un écart entre ce qui est déclaré et ce qui est inscrit
    se lit.
    """
    root = repo or REPO
    declared = set()
    try:
        src = (root / "analysis" / "prereg_apply.py").read_text(
            encoding="utf-8")
        declared = set(re.findall(r'name="([^"]+)"', src))
    except OSError:
        return True, "prereg_apply.py absent — rien de déclaré"
    if not declared:
        return True, "aucune règle candidate déclarée"
    reg = root / "data" / "prereg.jsonl"
    if not reg.exists():
        return False, (f"{len(declared)} candidate(s) déclarée(s) et AUCUN "
                       "registre — prereg_apply.py n'a jamais abouti")
    try:
        known = {json.loads(ln).get("name")
                 for ln in reg.read_text(encoding="utf-8").splitlines()
                 if ln.strip()}
    except (OSError, ValueError):
        return False, "registre illisible (data/prereg.jsonl)"
    missing = sorted(declared - known)
    if missing:
        return False, (f"déclarée(s) mais jamais inscrite(s) : "
                       f"{', '.join(missing)} — la coupure train/test "
                       "n'existe pas, la candidate n'est jugée sur rien")
    return True, f"{len(declared)} candidate(s) déclarée(s), toutes inscrites"


#: The collector cron fires every 4h (scripts/shadow_m1c1.py). Two missed
#: cycles in a row is a real stall, not scheduler jitter.
SHADOW_M1C1_BUDGET_H = 12


def shadow_m1c1_alive(now_ts: int, repo=None) -> "tuple[bool, str]":
    """(ok, why) — data/shadow_m1c1.jsonl is now, per docs/PILOTAGE.md,
    "l'unique génération de preuve admissible restante" for the whole live
    research program (Experiment #3, M1-C1, T_shadow since 2026-09-01).

    NOTHING WATCHED IT until the 2026-09-06 weekly audit found the gap:
    the legacy v4 pipeline had just gone silent for six days behind its
    OWN decommission guard, unnoticed until this same review — and the
    one journal that actually matters now had no equivalent net at all. A
    stalled collector (cron dropped, an unhandled exception, Binance
    IP-blocking the VPS) would sit silent until the readout at N>=40
    trades, months from now, with the gap discovered too late to matter."""
    root = repo or REPO
    path = root / "data" / "shadow_m1c1.jsonl"
    if not path.exists():
        return False, "data/shadow_m1c1.jsonl absent — the collector has never run"
    last_cycle, saw_t_shadow = None, False
    for ln in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        try:
            row = json.loads(ln)
        except ValueError:
            continue
        event = row.get("event")
        if event == "cycle":
            last_cycle = row.get("t")
        elif event == "t_shadow":
            saw_t_shadow = True
    if not saw_t_shadow:
        return False, "no t_shadow event journaled — stage C never activated"
    if last_cycle is None:
        return False, "no cycle event journaled — the collector never completed a pass"
    age_h = (now_ts - last_cycle) / 3600
    if age_h > SHADOW_M1C1_BUDGET_H:
        return False, (f"last cycle {age_h:.0f}h ago (budget "
                       f"{SHADOW_M1C1_BUDGET_H}h) — the sole admissible "
                       "evidence stream may have stalled")
    return True, f"last cycle {age_h:.0f}h ago"


def x_setups_quiet(now_ts: int, repo=None) -> "tuple[bool, str]":
    """WARN si le bras x-setups n'a rien émis depuis 2 jours pleins.

    Un avertissement, jamais un échec : le rendement de Grok est
    variable par nature (des journées à zéro mécanisme existent sur la
    moisson d'idées), mais DEUX jours de silence sur un flux qui compte
    deux tirs par jour se lit — et sans lecteur, ce bras peut mourir en
    silence pendant une semaine (la classe du 13 août)."""
    from datetime import datetime as _dt, timezone as _tz
    root = repo or REPO
    day0 = _dt.strptime(X_SETUPS_SINCE, "%Y-%m-%d").replace(tzinfo=_tz.utc)
    if now_ts < day0.timestamp() + 2 * 86400:
        return True, "x-setups arm too young to judge (armed from "                      f"{X_SETUPS_SINCE} + 2d)"
    log = root / "data" / "filtered_cards.jsonl"
    if not log.exists():
        # APRÈS l'armement, un journal qui n'existe PAS est le cas le
        # plus grave, pas un cas à sauter : « jamais tourné » et « pas
        # encore l'heure » rendus identiques, c'est mot pour mot
        # l'agrégateur du 13 août ([Q2] du gate sur cette livraison).
        return False, ("filtered journal absent after the x-setups arm "
                       "armed — the flow may never have run at all")
    cutoff = _dt.fromtimestamp(now_ts - 2 * 86400, _tz.utc).strftime(
        "%Y-%m-%dT%H:%M")
    for ln in log.read_text(encoding="utf-8").splitlines()[::-1]:
        if '"xs-' not in ln:
            continue
        try:
            ev = json.loads(ln)
        except ValueError:
            continue
        if str(ev.get("ts") or "") >= cutoff:
            return True, "x-setups captured within the last 2 days"
    return False, ("no x-setups card captured in 2 days — quiet market or "
                   "broken Grok flow? read the `x-setups` counter lines "
                   "in cron.log")


def intraday_skips(now_ts: int, repo=None) -> "tuple[bool, str]":
    """`daily_skips`'s counterpart on `/tmp/oi-intraday.lock` — same
    rule (one skip is legitimate, two in 3 days is a stuck lock), read
    from the same shared log but its own line prefix, so an intraday
    incident is never silently pooled into (or hidden behind) a daily
    one."""
    fresh = _fresh_skip_lines(now_ts, repo,
                              lambda ln: "intraday-skip:" in ln)
    if fresh is None:
        return True, "no intraday skip recorded"
    if len(fresh) >= 2:
        return False, (f"{len(fresh)} intraday runs skipped in 3 days — "
                       "/tmp/oi-intraday.lock is stuck, the product is "
                       "not shipping")
    return True, f"{len(fresh)} intraday skip(s) in 3 days"


def scan_freshness_verdict(scheduled, last_ts, today) -> "tuple[bool, bool, str]":
    """`(ok, warn, message)` pour la fraîcheur du cache 5m du scan.

    Extrait de `vps_checks` pour être TESTABLE (constat [Q3] du gate,
    2026-08-23). La branche « on ne sait pas » disait `warn=False`,
    c'est-à-dire un PASS indiscernable d'un vrai — l'inverse exact de ce
    que son propre commentaire affirmait. Un défaut logé dans un écart
    entre le commentaire et le code exécuté ne se referme pas en
    corrigeant la ligne : il se referme en rendant la décision
    exerçable par un test.

    `scheduled` est le verdict de `intraday_scan.in_window` : `True`
    (le scan doit tourner), `False` (hors fenêtre : week-end ou hors
    07:00-21:00 UTC) ou `None` (import impossible — indécidable).
    """
    if scheduled is None:
        return True, True, ("intraday-2.1 scan window undecidable "
                            "(intraday_scan not importable here) — "
                            "freshness not checked")
    if not scheduled:
        return True, False, ("intraday-2.1 scan is off-window right now "
                             "(weekend or outside 07:00-21:00 UTC) — no "
                             "candle expected")
    fresh = last_ts is not None and datetime.fromtimestamp(
        last_ts, timezone.utc).strftime("%Y-%m-%d") == today
    return fresh, True, ("intraday-2.1 scan cache has a fresh candle today "
                         "(data/scan_5m_BTC.jsonl) — if not: check "
                         "run-scan.sh in cron.log")


#: Date de mise en service de l'étape 7. Elle borne la période pendant
#: laquelle « aucun rapport » est un état normal. Sans elle, le contrôle
#: rendait vert POUR TOUJOURS si `optimise.py` échouait systématiquement
#: — « jamais tourné » et « pas encore dimanche » rendus identiques, ce
#: qui est mot pour mot l'agrégateur qui n'a jamais démarré et dont
#: personne ne s'est aperçu (finding [Q5] du gate sur cette livraison).
STAGE7_SINCE = "2026-08-15"

#: Neuf jours après la mise en service, deux dimanches sont passés. Au
#: delà, l'absence de rapport n'est plus de la patience.
STAGE7_GRACE_DAYS = 9


#: Ce que porte un « pas encore » — la seule raison qui reste un simple
#: avertissement. Nommé ici plutôt qu'écrit au site d'appel pour que la
#: règle de sévérité soit une FONCTION qu'un test exécute, et pas une
#: expression qu'un test relit dans le source.
STAGE7_WAITING = "aucun rapport encore"


def stage7_is_only_waiting(why: str) -> bool:
    """La raison rendue est-elle de l'attente (WARN) ou une panne (FAIL) ?"""
    return STAGE7_WAITING in why


def stage7_has_a_reader(now_ts: int, briefs=None,
                        since: str = STAGE7_SINCE) -> "tuple[bool, str]":
    """(ok, pourquoi) — le rapport hebdomadaire de l'étape 7 existe-t-il ?

    FINDING [Q3] DE LA REVUE, sur la première livraison de l'étape 7 :
    sa sortie partait dans `cron.log` derrière `|| true`. Aucun lecteur,
    et un échec avalé — exactement le défaut que cette étape existe pour
    fermer, reproduit dans sa propre livraison.

    Le rapport s'écrit maintenant daté dans `briefs/`, et ce contrôle est
    son lecteur. Trois états, pas deux :

    * pas de rapport, moins de neuf jours depuis la mise en service :
      normal, l'étape est hebdomadaire — WARN ;
    * pas de rapport au-delà : l'étape n'a JAMAIS tourné — FAIL ;
    * rapport plus vieux que huit jours : elle a CESSÉ — FAIL.

    Les deux derniers rendent `False`, et l'appelant les remonte en
    échec. Le premier seul reste un avertissement.
    """
    from datetime import datetime as _dt

    def _days_since(day: str) -> float:
        return (now_ts - _dt.strptime(day, "%Y-%m-%d").replace(
            tzinfo=timezone.utc).timestamp()) / 86400

    d = Path(briefs) if briefs else (REPO / "briefs")
    reports = sorted(d.glob("*-stage7.md")) if d.exists() else []
    if not reports:
        try:
            waited = _days_since(since)
        except ValueError:
            return False, f"STAGE7_SINCE illisible : {since!r}"
        if waited > STAGE7_GRACE_DAYS:
            return False, (
                f"aucun rapport {waited:.0f} jours après la mise en "
                f"service ({since}) — l'étape 7 n'a jamais tourné")
        return True, (f"{STAGE7_WAITING}, {waited:.0f} j depuis "
                      f"{since} — l'étape 7 est hebdomadaire")
    last = reports[-1].name[:10]
    try:
        age = _days_since(last)
    except ValueError:
        return False, f"nom de rapport illisible : {reports[-1].name}"
    if age > 8:
        return False, (f"dernier rapport il y a {age:.0f} jours ({last}) — "
                       "l'étape 7 a cessé de tourner")
    return True, f"dernier rapport {last} ({age:.0f} j)"


def shadow_is_visible(env=None, public_dir=None) -> "tuple[bool, str]":
    """(ok, pourquoi) — si le produit est en shadow, la page le DIT-elle ?

    Vincent a choisi le shadow le 2026-08-15 : le produit lecteur ne
    publie plus, les cartes continuent. Un lecteur qui cesse de recevoir
    ses briefs sans rien voir nulle part ne peut pas distinguer une
    DÉCISION d'une PANNE — et ce projet a déjà payé deux jours d'arrêt
    produit que personne n'a vus. La bannière n'est donc pas décorative :
    elle est ce qui rend la décision lisible.

    Conditionnelle dans les deux sens : shadow éteint ⇒ pas de bannière
    attendue ; shadow allumé ⇒ bannière obligatoire sur la page servie.

    L'ARMEMENT SE LIT DANS LES RUNNERS, PAS DANS L'ENVIRONNEMENT DU
    PROCESSUS (2026-08-16, trouvé en relisant le premier report.yml
    vert) : la décision vit dans le dépôt (`export OI_SHADOW=1` dans
    les trois runners, clause du 2026-08-15), mais ce contrôle lisait
    `os.environ` — or report.yml lance health_check hors des runners,
    donc sans la variable. La branche « bannière obligatoire » ne
    s'exécutait dans AUCUN contexte qui la consomme : le contrôle
    rendait « pas de shadow » pendant que le shadow supprimait des
    envois — vert par absence, la classe du 13 août, dans le contrôle
    construit pour la fermer. `env` reste le seam des tests ; sans lui,
    l'autorité est le texte des runners, comme pour la parité.
    """
    sys.path.insert(0, str(REPO / "src"))
    from openinterests import shadow as _shadow
    if env is not None:
        armed = _shadow.is_shadow(env)
    else:
        # ANY, pas ALL : un seul runner armé suffit à supprimer des
        # envois, donc à exiger la bannière ; la parité runner-à-runner
        # est déjà un échec à part entière (contrôle ci-dessus).
        armed = any(
            "OI_SHADOW=1" in (REPO / "deploy" / sh).read_text(
                encoding="utf-8")
            for sh in ("run-daily.sh", "run-intraday.sh",
                       "run-eventcheck.sh"))
    if not armed:
        return True, "le produit publie (pas de shadow)"
    page = Path(public_dir) if public_dir else Path("/var/www/openinterests")
    index = page / "index.html"
    if not index.exists():
        return False, f"shadow actif et aucune page servie en {index}"
    html = index.read_text(encoding="utf-8", errors="ignore")
    if "SHADOW" not in html:
        return False, ("shadow actif et la page servie ne le dit pas — "
                       "un arrêt de publication invisible se lit comme "
                       "une panne")
    return True, "shadow actif et annoncé sur la page"


def north_star_is_displayed(repo=None, public_dir=None) -> "tuple[bool, str]":
    """(ok, pourquoi) — le R cumulé est-il SUR LA PAGE SERVIE ?

    UN CONTRÔLE D'EFFET, PAS D'INVOCATION (lentille 1 du gate QA). Un
    `grep` sur `dashboard.py` prouverait que le code sait afficher le
    chiffre ; il ne prouverait pas qu'il l'affiche. C'est exactement la
    distance que ce projet paie en boucle — le code est juste, la chose
    déployée est muette — et elle vient de coûter le pire cas possible :
    la north star (clause du 2026-08-12, le R cumulé arbitre tous les
    arbitrages) n'était calculée NULLE PART jusqu'au 2026-08-15, sur un
    dashboard vert, avec 1332 tests verts.

    La règle est conditionnelle, parce qu'une page sans résolution n'a
    rien à afficher : **s'il existe au moins une résolution produit,
    alors la page servie porte le bandeau**. Un journal vide passe ; un
    journal plein sur une page muette échoue. C'est la forme exacte du
    défaut « vert par absence ».

    CONSTAT [Q6] DU GATE QA, sur la première version de cette fonction :
    elle comptait les résolutions par le MOTIF TEXTE `'"event":
    "resolved"'`, alors que `report.py` définit une résolution par
    `status in SCORED`. Rien ne forçait les deux à coïncider — et si le
    journal n'écrit jamais cette forme exacte (séparateurs compacts,
    `sort_keys`, un champ renommé), le compte tombe à zéro et le
    contrôle rend « rien à afficher » VERT POUR TOUJOURS, y compris sur
    une page muette avec un journal plein. Le vert par absence à
    l'intérieur de l'instrument qui prétend le fermer.

    Donc : le journal est lu par LE CODE DU JOURNAL, et la population
    comptée est celle que la page affiche — `realised_totals`, la même
    fonction que les deux surfaces.
    """
    root = Path(repo) if repo else REPO
    page = Path(public_dir) if public_dir else Path("/var/www/openinterests")
    journal = root / "data" / "cards.jsonl"
    if not journal.exists():
        return True, "aucun journal de cartes produit — rien à afficher"
    sys.path.insert(0, str(REPO / "src"))
    from openinterests.cards import journal as journal_mod
    from openinterests.cards.report import realised_totals
    from openinterests.dashboard import NORTH_STAR_LABEL
    states = list(journal_mod.cards_state(
        journal_mod.load_events(journal)).values())
    resolved = realised_totals(states)["resolved"]
    if not resolved:
        return True, "aucune résolution produit — rien à afficher"
    index = page / "index.html"
    if not index.exists():
        return False, (f"{resolved} résolutions journalisées et aucune page "
                       f"servie en {index}")
    html = index.read_text(encoding="utf-8", errors="ignore")
    if NORTH_STAR_LABEL not in html:
        return False, (f"{resolved} résolutions journalisées et la page "
                       f"servie ne porte pas le bandeau « {NORTH_STAR_LABEL} »"
                       " — la north star est de nouveau invisible")
    return True, f"bandeau présent, {resolved} résolutions au journal"


def hlpos_alerts(now_ts: int, data_dir=None,
                 expect_running: bool = False) -> "tuple[bool, str]":
    """(ok, pourquoi) — l'alerte de positioning a-t-elle un LECTEUR ?

    CONSTAT [Q3] DU GATE QA : les alertes de `hlpos_cron` n'étaient
    qu'un `print` dans cron.log, « exactement la classe de défaut muet
    du 13 août — une erreur écrite dans un log que personne ne relit
    n'est pas une alerte ». Ceci EST le lecteur : health_check tourne
    déjà dans la boucle (report.yml + revue hebdo), et il échoue quand
    une alerte récente traîne.

    Fenêtre de 6 h : au-delà, une alerte est de l'histoire, pas un
    incident — et une alerte qui ne s'éteint jamais devient un mur de
    bruit qu'on apprend à ignorer, ce qui la ramène au point de départ.
    """
    import json as _json
    d = data_dir or (REPO / "data")
    path = d / "hlpos_state.json"
    if not path.exists():
        # CONSTAT [Q1] DU GATE : « un cron mort dès le premier tir
        # (ImportError, venv cassé) n'écrit jamais hlpos_state.json : il
        # reste indéfiniment dans le cas cold-start = vert. Rien ne
        # distingue "pas encore déployé" de "déployé et jamais démarré". »
        #
        # Le marqueur de déploiement est le CONTEXTE : `vps_checks` ne
        # tourne que quand data/cron.log existe, c'est-à-dire sur la
        # machine de production. Là, l'absence d'état n'est pas un
        # démarrage à froid, c'est un script qui n'a jamais démarré.
        if expect_running:
            return False, ("no hlpos_state.json on a live box — the "
                           "positioning cron has NEVER run")
        return True, "no positioning state yet (cold start)"
    try:
        st = _json.loads(path.read_text(encoding="utf-8"))
    except Exception:                        # noqa: BLE001
        return False, "hlpos_state.json is unreadable"
    # UN CRON QUI NE TIRE JAMAIS EST VERT PARTOUT — constat [Q1] du
    # gate, et c'est « exactement la classe de l'agrégateur du 13
    # août ». Lire `alerts` sans lire `last_run` ne voit pas un script
    # mort : il n'écrit simplement plus d'alertes.
    #
    # 20 minutes = quatre pas de 5. Un tir manqué est du bruit, quatre
    # est un script qui ne démarre plus.
    last = int(st.get("last_run") or 0)
    if now_ts - last > 20 * 60:
        return False, (f"the positioning cron has not run for "
                       f"{(now_ts - last) // 60} min — the archive it "
                       "keeps CANNOT be backfilled")
    alerts = st.get("alerts") or []
    if not alerts:
        return True, "no positioning alert"
    age = now_ts - int(st.get("alerts_at") or 0)
    if age > 6 * 3600:
        return True, f"positioning alert is {age // 3600}h old (stale)"
    return False, "; ".join(alerts)


def unread_tracebacks(text: str) -> list:
    """Les tracebacks Python présentes dans `text`, une entrée par
    traceback (la ligne d'exception finale, ex. `ValueError: ...`).

    Fonction PURE, extraite de `vps_checks` pour être testable sans
    dépendre de `REPO / "data" / "cron.log"` (2026-08-17, siège CTO).
    Une ligne de traceback commence en colonne 0 avec `Error` ou
    `Exception` — les lignes `File "...", line N` et les carets `^^^`
    sont indentés et donc ignorés par construction, jamais par un motif
    de nom de fichier fragile.
    """
    return [(m.group(1) or "").strip() for m in re.finditer(
        r"^Traceback \(most recent call last\):\n(?:.*\n)*?"
        r"^(\S.*(?:Error|Exception)[^\n]*)$", text, re.M)]


def _since_last_run(text: str) -> str:
    """`text` from its LAST run-boundary line onward (`=== ... run ===`
    / `intraday run ===` / `event check ===`) — the three, and only
    three, lines this shape ever gets written to `cron.log`
    (`run-daily.sh`, `run-intraday.sh`, `run-eventcheck.sh`, each one
    line per fire).

    FOUND 2026-08-18, in the report the day after the gate_failures.py
    fix shipped: `unread_tracebacks` kept FAILING on the traceback that
    fix had already closed. `cron.log` is never rotated, so a fixed
    defect's OLD traceback sits inside the byte-bounded tail
    (`[-200000:]`) for as long as that many characters of log keep
    accumulating slower than it takes to push the old bytes out — days,
    at this log's density. The instrument was judging a run that
    already ended, not the one that just ran; a fix could ship and this
    check would keep reporting it broken regardless. Anchoring on the
    most recent run boundary makes it judge THIS run, always — the
    literal point of a daily check.
    """
    marks = [m.start() for m in re.finditer(r"^=== .* ===\s*$", text, re.M)]
    return text[marks[-1]:] if marks else text


def last_run_day(text: str) -> "str | None":
    """La DATE du dernier repère de run de `text`, ou None si la fenêtre
    n'en contient aucun.

    MÊME DÉFAUT QUE LES TRACEBACKS, UN CRAN PLUS BAS, ET IL COÛTAIT PLUS
    CHER (trouvé le 2026-08-23) : `ran_today` cherchait `=== {today}`
    dans les 20 000 DERNIERS caractères de `cron.log`. Mesuré ce
    matin-là : l'en-tête du run de 06:33 était à 41 163 caractères de la
    fin — deux fois hors fenêtre — parce que le run écrit lui-même
    beaucoup, puis le scan `*/5` empile ~20 000 caractères par heure.
    Le contrôle concluait donc « no run logged today yet » et RENDAIT LA
    MAIN : tous les contrôles d'effet du jour (ligne market_history,
    carte de contrôle shadow) étaient sautés en silence, chaque jour,
    depuis que le scan a grossi. Vert par absence, dans l'instrument
    construit pour fermer cette classe.

    Un compte d'octets ne dit rien de QUAND. On lit donc la date du
    dernier repère RÉEL, et l'absence de repère dans la fenêtre devient
    un signal explicite au lieu de se déguiser en « pas encore tourné ».
    """
    days = re.findall(r"^=== (\d{4}-\d{2}-\d{2})T\d{2}:\d{2}Z .*===\s*$",
                      text, re.M)
    return days[-1] if days else None


def vps_checks(today: str) -> None:
    cron = subprocess.run(["crontab", "-l"], capture_output=True, text=True).stdout
    check("run-daily.sh" in cron, "crontab: daily 06:33 entry installed")
    # 06:33 et non 06:30 depuis le 2026-08-21 (verdict CTO 4/4) : les
    # minutes des runners quittent la grille */5 du scan, qui tient les
    # verrous pendant toute sa passe — un départ à la même seconde
    # perdait la course de façon déterministe.
    check(bool(re.search(r"^33 6 \* \* \* .*run-daily\.sh", cron, re.MULTILINE)),
          "crontab: daily entry fires 7/7 (weekend archives)")
    check("run-intraday.sh" in cron, "crontab: intraday weekday entry installed")
    # La MINUTE est l'invariant, pas la seule présence (finding [Q5] du
    # gate sur ce correctif) : le cœur du fix est 13:00 → 13:03, hors
    # grille */5 — une ligne retombée sur `0 13` (rollback partiel,
    # édition manuelle) rejouerait la collision avec un check vert.
    check(bool(re.search(r"^3 13 \* \* 1-5 .*run-intraday\.sh", cron,
                         re.MULTILINE)),
          "crontab: intraday entry fires at 13:03 (off the */5 scan grid)")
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
    # LE WATCHLIST ABSENT NE DOIT PAS FAIRE DISPARAÎTRE LE CONTRÔLE.
    # TROUVÉ 2026-08-23 : sans `data/hl_watchlist.json`, TROIS choses se
    # taisent ensemble — `intraday_scan.archive_smart_money` rend 0 sans
    # rien dire, ce contrôle sautait entièrement, et l'axe smart-money
    # (24/7, capture-or-lose, irrécupérable a posteriori par
    # construction) mourait sans une ligne nulle part. Le fichier a été
    # écrit UNE fois à la main le 11/08 par `analysis/hl_traders.py`, il
    # n'est ni suivi par git ni dans DATA_KEEP : rien ne le régénère.
    # Un contrôle qui s'efface avec son entrée est vert par absence.
    wl = REPO / "data" / "hl_watchlist.json"
    check(wl.exists(),
          "smart-money watchlist present (data/hl_watchlist.json) — sans "
          "lui l'archive 24/7 capture-or-lose ne tourne pas et rien "
          "d'autre ne le dirait", warn=True)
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

    _now = int(datetime.now(timezone.utc).timestamp())
    # LE PRODUIT D'ABORD. Tout le reste de ce fichier vérifie des
    # mécanismes ; ces deux lignes vérifient qu'un brief est SORTI.
    ok, why = product_is_alive(_now)
    check(ok, f"the product is shipping: {why}")
    ok, why = daily_skips(_now)
    check(ok, f"daily runs are not being skipped: {why}")
    ok, why = intraday_skips(_now)
    check(ok, f"intraday runs are not being skipped: {why}")
    # Divulgation, pas une barre : le compte est publié, le seuil attend
    # l'arbitrage de Vincent (clause du 2026-08-12).
    ok, why = scan_skips(_now)
    check(ok, f"scan passes on a held lock: {why}")
    ok, why = x_setups_quiet(_now)
    check(ok, f"x-setups flow: {why}", warn=True)
    ok, why = prereg_applied()
    check(ok, f"pre-registered candidate rules: {why}", warn=True)
    ok, why = runner_service()
    check(ok, f"self-hosted runner: {why}")
    ok, why = runner_armed_coherently()
    check(ok, f"runner guard vs workflows: {why}")
    ok, why = hlpos_alerts(_now, expect_running=True)
    check(ok, f"positioning alerts: {why}")
    ok, why = north_star_is_displayed()
    check(ok, f"the north star is on the page: {why}")
    ok, why = shadow_is_visible()
    check(ok, f"shadow state: {why}")
    ok, why = shadow_m1c1_alive(_now)
    check(ok, f"M1-C1 shadow forward (sole admissible evidence stream): {why}")
    # PHASE 0d (roadmap v4) : LE CRITÈRE DE FIN DE PHASE, EXÉCUTABLE —
    # health_check ne peut plus passer au vert si un mécanisme livré n'a
    # produit aucun effet observable au-delà de son budget (48 h par
    # défaut). La table vit dans deploy/watchdog.py (le cron de 07:40 qui
    # alerte sur le bot AGENT) ; ici elle est REJOUÉE, pas relue — un état
    # de watchdog périmé ne pourrait pas tenir ce contrôle au vert.
    try:
        import importlib.util as _ilu
        _ws = _ilu.spec_from_file_location("oi_watchdog",
                                           REPO / "deploy" / "watchdog.py")
        _wd = _ilu.module_from_spec(_ws)
        _ws.loader.exec_module(_wd)
        _rows = _wd.collect(repo=REPO)
        # LE WATCHDOG LUI-MÊME EST UN MÉCANISME VIVANT : sa trace datée
        # (data/watchdog_state.json) prouve que l'ALERTE de 07:40 tourne —
        # la table ne prouve que la lecture. Une LIGNE de la même table,
        # jugée par le même verdict() : la fenêtre de mise en service n'a
        # qu'une implémentation (constat twin-surfaces de la revue de code
        # sur la première version de ce bloc).
        _wstate = REPO / "data" / "watchdog_state.json"
        _wts = None
        if _wstate.exists():
            try:
                _wts = _wd._ts(str(json.loads(_wstate.read_text(
                    encoding="utf-8")).get("ts") or ""))
            except ValueError:
                pass
        _rows.append(("watchdog lui-même (trace datée)", _wts, 48,
                      "data/watchdog_state.json — le cron de 07:40",
                      _wd.WATCHDOG_SINCE))
        _reds, _wlines = _wd.verdict(_rows, _now)
        for _ln in _wlines:
            print("      " + _ln)
        check(not _reds,
              "every living mechanism produced an observable effect within "
              "its budget — red: "
              + (", ".join(r[0] for r in _reds) or "none"))
    except Exception as _exc:  # noqa: BLE001 — un moniteur illisible est un échec
        check(False, "watchdog table unreadable: "
                     f"{type(_exc).__name__}: {str(_exc)[:200]}")
    # LA SÉVÉRITÉ SUIT LA CAUSE (finding [Q3] du gate). Tout était en
    # `warn` : « aucun rapport encore » (normal) et « l'étape a cessé de
    # tourner » (une panne) arrivaient au même niveau, dans un projet
    # dont l'historique est fait de pannes restées au niveau log.
    # L'attente est un avertissement ; l'arrêt est un échec.
    ok, why = stage7_has_a_reader(_now)
    check(ok, f"stage 7: {why}", warn=stage7_is_only_waiting(why))
    # ET LA LIGNE D'ÉCHEC DU RUNNER A UN LECTEUR (finding [Q4]).
    # `run-daily.sh` écrit « ETAPE 7 EN ECHEC » dans cron.log sans
    # propager de code de sortie, et cron ne lit rien. Sans ceci, un
    # échec qui se répète chaque dimanche reste invisible tant que le
    # rapport de la semaine précédente n'a pas huit jours.
    _s7log = (REPO / "data" / "cron.log")
    _s7tail = _s7log.read_text(encoding="utf-8", errors="ignore")[-200000:] \
        if _s7log.exists() else ""
    check("ETAPE 7 EN ECHEC" not in _s7tail,
          "stage 7 never logged a failed run in the recent log")
    # LE COMPTEUR D'ÉCHECS D'ÉCRITURE DU JOURNAL DES REJETS A UN LECTEUR.
    # Sans ceci il ne partait que dans cron.log — « écrit dans un log que
    # personne ne relit », la classe exacte que ce journal existe pour
    # fermer (constat [Q3] du gate QA).
    log = (REPO / "data" / "cron.log")
    tail = log.read_text(encoding="utf-8", errors="ignore")[-200000:] \
        if log.exists() else ""
    # VERT PAR ABSENCE, FERMÉ (finding [Q5] de la revue) : zéro occurrence
    # du motif et zéro échec d'écriture étaient indistinguables. Le scan
    # émet désormais la clé à 0 systématiquement, donc son ABSENCE
    # signifie que l'écrivain n'a pas tourné — ce qu'on veut savoir.
    unwritten = [int(n) for n in
                 re.findall(r'"dropped_unwritten":\s*(\d+)', tail)]
    stuck = [n for n in unwritten if n > 0]
    if not unwritten:
        check(False, "no scan reported dropped_unwritten in the recent log "
                     "— the dropped-setup journal has no proof it ran",
              warn=True)
    else:
        check(not stuck,
              "the dropped-setup journal wrote every line it tried "
              + (f"({sum(stuck)} failed write(s) — the only real capture "
                 "loss is losing itself)" if stuck else
                 f"({len(unwritten)} scan(s) reported in)"))
    # AUCUNE TRACE PYTHON NON LUE DEPUIS LE DERNIER RUN (siège CTO,
    # 2026-08-17 : « ce qui casse en silence »). Les sept vrais défauts
    # trouvés cette semaine partagent une seule forme — un instrument
    # faux depuis sa propre naissance, jamais détecté avant qu'un
    # humain relise `cron.log` à la main. `gate_failures.py` a levé
    # `ValueError` sur CHAQUE ligne depuis sa création le 14/08,
    # avalé par le `|| true` du runner, invisible trois jours parce que
    # la revue hebdo qui aurait dû le lire ne tournait pas. Ce contrôle
    # ferme le trou : une trace que rien n'a lue devient un rouge
    # quotidien, pas une découverte hebdomadaire hasardeuse.
    #
    # BORNÉ AU DERNIER RUN, PAS AU DERNIER TAMPON D'OCTETS (trouvé le
    # 2026-08-18 : le correctif du 08-17 était déployé et vérifié, ce
    # contrôle échouait quand même sur la MÊME trace, trois runs plus
    # tard — `cron.log` n'est jamais tourné, donc une trace corrigée
    # reste dans les 200 000 derniers caractères tant que le journal ne
    # grossit pas plus vite qu'elle n'en sort). `_since_last_run` borne
    # sur le dernier repère de run, pas sur un compte d'octets qui ne
    # dit rien de QUAND.
    tbs = unread_tracebacks(_since_last_run(tail))
    if tbs:
        check(False,
              f"cron.log carries {len(tbs)} unread Python "
              f"traceback(s) since the last run — first: {tbs[0][:120]}")
    else:
        check(True, "no unread Python traceback since the last run")
    # LA DATE DU DERNIER REPÈRE, PAS UN MOTIF DANS UN TAMPON D'OCTETS
    # (voir `last_run_day` : la fenêtre de 20 000 caractères ratait le
    # run du matin de deux fois sa taille, et sautait en silence tous
    # les contrôles ci-dessous).
    last_day = last_run_day(tail)
    if last_day is None:
        # PAS « pas encore tourné » : la fenêtre ne porte aucun repère,
        # donc on ne SAIT pas. Le dire, plutôt que de rendre vert.
        check(False, "cron.log holds no run boundary in the recent window — "
                     "journal effect checks cannot be decided (log volume?)",
              warn=True)
        return
    if last_day != today:
        check(True, f"no run logged today yet (last: {last_day}) — "
                    "journal effect checks skipped", warn=False)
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
    # MAIS SEULEMENT QUAND LE SCAN EST CENSÉ TOURNER. TROUVÉ 2026-08-23 :
    # `intraday_scan.in_window` exige un JOUR DE SEMAINE (07:00-21:00 UTC,
    # plus la fenêtre de funding), donc samedi et dimanche aucune bougie
    # n'est écrite — par conception. Ce contrôle avertissait quand même,
    # tous les week-ends depuis sa création. Une alerte qui se déclenche
    # deux jours sur sept sans rien signaler est une alerte que personne
    # ne lit, et c'est comme ça que la vraie passe inaperçue : exactement
    # la classe que ce script existe pour fermer, dans le script lui-même.
    #
    # LA FENÊTRE EST IMPORTÉE, jamais réécrite ici. Un calendrier recopié
    # dans l'instrument diverge du calendrier de production à la première
    # évolution — le défaut de surface jumelle, déjà payé le 2026-08-23
    # sur le comptage du gate. Import échoué (dépendances absentes hors
    # VPS) : on DIT qu'on ne sait pas, on ne rend pas vert.
    sys.path.insert(0, str(REPO / "src"))
    sys.path.insert(0, str(REPO / "scripts"))
    try:
        from intraday_scan import in_window as _scan_in_window
        scheduled = _scan_in_window(int(datetime.now(timezone.utc).timestamp()))
    except Exception:                       # noqa: BLE001
        scheduled = None
    # TROUVÉ 2026-08-23 (revue hebdo) : la branche « indécidable »
    # rendait `warn=False`, c'est-à-dire un PASS — le contraire exact de
    # ce que dit le commentaire ci-dessus ("on ne rend pas vert"). La
    # décision vit maintenant dans `scan_freshness_verdict`, une fonction
    # pure et testée : un écart commentaire/code ne peut plus s'y loger
    # sans casser un test.
    _ok, _warn, _msg = scan_freshness_verdict(scheduled, last_ts, today)
    check(_ok, _msg, warn=_warn)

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
