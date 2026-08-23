#!/usr/bin/env python3
"""Have the panel judge the code that is shipped NOW, not this morning's.

The loop had a hole nobody could see until the register made it visible:
the artefact of record is the FIRST one of the day (a resend is a delivery,
not a new edition — 2026-08-07), and the panel only reviews the day's
record. So every fix shipped after 06:30 waited until the next scheduled
run to be judged, and in the meantime the reviewers kept scoring the
morning's version and reporting the same findings. Three rounds of that
looks exactly like a product that does not improve.

This regenerates today's artefacts from the CURRENT code into a scratch
directory — the check-in, the agent's EVENTS, the dashboard (which carries
the book since the 2026-08-07 split) and the charts of each — and runs the
panel against that directory. Nothing touches the record: no Telegram, no
cards, no delta chain in briefs/, and the findings are journalled under a
`{date}-preview` round so a preview never inflates a real round's count.

Usage (VPS): PYTHONPATH=src ./.venv/bin/python deploy/preview.py
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
BRIEFS = REPO / "briefs"
SCRATCH = BRIEFS / ".preview"

#: 2026-08-09 (weekly review): preview.yml has no concurrency group and
#: preview.py had no lock or cooldown of its own — nothing stopped a burst
#: of small ship-loop commits from each firing a full panel round before
#: the previous one's findings were even read. 2026-08-08 fired 7 rounds in
#: one day (~750K panel tokens that day alone) with no automated signal;
#: it was caught by a human reading metrics.jsonl by hand. The lock
#: (fcntl, non-blocking) guards the SCRATCH rmtree/rebuild race between two
#: near-simultaneous triggers; the cooldown is the actual cost guard — a
#: round takes several minutes across vendors, and iterating faster than
#: that means reading nothing between ship and re-ship. `OI_PREVIEW_FORCE=1`
#: overrides it for the rare case that really needs a fast re-judge.
PREVIEW_LOCK = REPO / "data" / ".preview.lock"
PREVIEW_LAST_RUN = REPO / "data" / ".preview-last-run"
PREVIEW_COOLDOWN_S = 15 * 60


def _git_sha() -> str:
    """The commit the artefacts were rebuilt from — short, or "" if git is
    unavailable. A round that cannot say which version it judged cannot be
    told apart from one whose findings are already fixed."""
    try:
        import subprocess
        out = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short",
                              "HEAD"], capture_output=True, text=True,
                             timeout=10)
        return (out.stdout or "").strip()
    except Exception:  # noqa: BLE001 — never blocks a preview
        return ""


def _shadow_reason(env: "dict | None" = None) -> "str | None":
    """None quand le panel peut tirer ; sinon la raison du saut.

    LE PREVIEW EST EN PAUSE TANT QUE LE PRODUIT LECTEUR EST EN SHADOW
    (2026-08-23, Vincent : « Oui en pause »). Ce canal existe pour faire
    NOTER par le panel la version shippée du produit lecteur — or ce
    produit ne publie plus depuis le 2026-08-15, et le cran zéro du
    2026-08-16 a déjà coupé la génération, le judge et les panels
    quotidiens pour la même raison. Le preview était le dernier payeur
    resté debout : mesuré sur le cycle en cours, 242 minutes de runner
    et une tournée de tous les vendeurs par round, pour noter des
    artefacts que personne ne reçoit.

    LA REPRISE EST AUTOMATIQUE : la condition est lue sur `OI_SHADOW`,
    pas sur un interrupteur séparé. À la sortie du shadow, le preview
    redevient utile le jour même sans que personne ait à s'en souvenir —
    un second interrupteur qu'il faudrait penser à rebasculer serait la
    panne muette habituelle.

    La RECONSTRUCTION, elle, continue : elle est gratuite et c'est elle
    qui prouve que les artefacts se rebâtissent depuis HEAD. Seul
    l'appel au panel — la dépense — est coupé, même découpe que
    `shadow.zero_cost` au seuil de génération.
    """
    src = os.environ if env is None else env
    if str(src.get("OI_PREVIEW_FORCE") or "") == "1":
        return None
    sys.path.insert(0, str(REPO / "src"))
    from openinterests import shadow as _shadow
    if _shadow.is_shadow(src):
        return ("le produit lecteur est en shadow — le panel de preview "
                "noterait des artefacts que personne ne reçoit "
                "(OI_PREVIEW_FORCE=1 pour passer outre)")
    return None


def _cooldown_reason(now_ts: int) -> "str | None":
    """None when a round may fire; else the reason it is skipping."""
    if os.environ.get("OI_PREVIEW_FORCE") == "1":
        return None
    if not PREVIEW_LAST_RUN.exists():
        return None
    try:
        last = int(PREVIEW_LAST_RUN.read_text(encoding="utf-8").strip())
    except (ValueError, OSError):
        return None
    elapsed = now_ts - last
    if elapsed < PREVIEW_COOLDOWN_S:
        return (f"last preview round {elapsed}s ago, under the "
                f"{PREVIEW_COOLDOWN_S}s cooldown (OI_PREVIEW_FORCE=1 to "
                "override)")
    return None


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build(date: str, assets: list, now_ts: int) -> list:
    """Regenerate the artefacts into SCRATCH. Returns what was written."""
    db = _load("daily_brief", REPO / "scripts" / "daily_brief.py")
    from openinterests.renderers.plan_chart import (plan_chart_html,
                                                    screenshot_html,
                                                    screenshot_many)
    from openinterests import levels_tracker
    if SCRATCH.exists():
        shutil.rmtree(SCRATCH)
    SCRATCH.mkdir(parents=True)
    written, spots, books, shots = [], {}, [], []
    cards_path = REPO / "data" / "cards.jsonl"

    for asset in assets:
        # A CHECK-IN day writes no brief, so there is no `{date}-{asset}.
        # state.json` — the day's state lives in the tmp cache the runner
        # keeps (`.{date}-{asset}-state.tmp.json`). Looking only for the
        # first one made the very first preview rebuild nothing at all.
        cached = next((c for c in (BRIEFS / f"{date}-{asset}.state.json",
                                   BRIEFS / f".{date}-{asset}-state.tmp.json")
                       if c.exists()), None)
        if cached is None:
            print(f"(no state cached for {asset} on {date} — skipped)")
            continue
        state = json.loads(cached.read_text(encoding="utf-8"))
        spot = (state.get("structure") or {}).get("spot_usd")
        if spot:
            spots[asset] = float(spot)
        # The check-in reads the STANDING plan from the real briefs dir and
        # writes its copy to the scratch one.
        note = db._swing_checkin(BRIEFS, date, state, now_ts, asset=asset)
        if note:
            p = SCRATCH / f"{date}-{asset}-checkin.md"
            p.write_text(db._as_read(note), encoding="utf-8")
            written.append(p)
        standing = levels_tracker.latest_prior_read(BRIEFS, date, asset=asset,
                                                    include_today=True)
        if standing is None:
            continue
        try:
            read = db.read_from_dict(standing)   # it returns the dict, not a path
        except Exception as e:  # noqa: BLE001 — a chart never blocks a review
            print(f"({asset}: standing read unusable — {type(e).__name__})")
            continue
        # THE BOOK IS WHAT IS HELD **AND** WHAT IS PENDING, exactly as the
        # runner builds it. Previewing the fills alone drew a chart the
        # reader never receives — an all-waiting book previewed with zero
        # position boxes, and once the footer became conditional it also
        # dropped the dash clause the real chart carries. A preview that
        # differs from production is worse than no preview: the panel
        # spends its findings on an artefact nobody was ever sent.
        # BOTH cohorts, exactly as the runner draws the dashboard's book —
        # an intraday-only book previewed as no chart at all.
        out = SCRATCH / f"{date}-{asset}.png"
        html = plan_chart_html(state, read, variant="brief")
        if html and screenshot_html(html, out):
            written.append(out)
        books.append((asset, state, read))
        # The check-in's own chart is the brief-variant image under the
        # check-in's name — the panel pairs a chart with its artefact by
        # filename, so it has to carry that name here too.
        src = SCRATCH / f"{date}-{asset}.png"
        if src.exists():
            dst = SCRATCH / f"{date}-{asset}-checkin.png"
            shutil.copyfile(src, dst)
            written.append(dst)

    # ONE PICTURE PER CARD, from the runner's OWN rule — not a third copy
    # of it. This block said "exactly as the runner builds it" and drew
    # every card into one frame, so the round-17 panel filed V-95 as a
    # regression against a split that had shipped hours earlier: the
    # preview was reviewing an artefact production no longer produces.
    # ONE QUEUE, ACROSS ASSETS, which is why it runs after the loop:
    # asking per asset caps five orders per asset where production caps
    # five across them, and draws cards production never draws.
    book = db._book_chart_cards(cards_path, spots)
    for asset, state, read in books:
        for i, card in enumerate(book.get(asset) or []):
            # `.{i}.agent.png`, not `.agent{i}.png`: the panel pairs an
            # image with its product on a `{date}-*.agent.png` glob, and
            # an index inside the suffix makes every card invisible to it.
            out = SCRATCH / f"{date}-{asset}.{i}.agent.png"
            html = plan_chart_html(state, read, filled=[card],
                                   variant="agent")
            if html:
                shots.append((html, out))
                written.append(out)
    # ONE BROWSER, like the runner's page: a launch per card is a dozen
    # Chromium starts for one preview.
    if shots:
        screenshot_many(shots)
        written = [w for w in written if w.exists()]

    # EVENTS, like the runner sends (2026-08-07). A quiet day produces no
    # agent artefact at all, and the panel then has nothing to review —
    # which is correct: there was no product that day.
    # A PREVIEW NEVER CONSUMES AN EVENT: it passes no `seen` set and
    # writes no marker, so the real run still announces the conflict.
    events = db._agent_events(cards_path, date, spots)[0] if spots else ""
    if events:
        p = SCRATCH / f"{date}-agent.md"
        p.write_text(db._as_read("<b>Trading agent</b>\n\n" + events),
                     encoding="utf-8")
        written.append(p)
    # THE DASHBOARD now carries the state half, so it is a reader-facing
    # product and needs its instrument like every other one.
    try:
        if not spots:
            raise RuntimeError("no asset priced today")
        from openinterests import weekly_report
        p = SCRATCH / f"{date}-dashboard.md"
        p.write_text(db._as_read(weekly_report.build_report(
            metrics_path=REPO / "data" / "metrics.jsonl",
            outcomes_path=REPO / "data" / "levels_outcomes.jsonl",
            cards_path=cards_path,
            shadow_path=REPO / "data" / "shadow_cards.jsonl",
            book=db._agent_book(cards_path, spots, now_ts,
                                include_events=False).splitlines(),
            # The real OPS line, or the reviewers spend a finding on a
            # divergence of the PREVIEW rather than of the product.
            health_line=db._health_summary(),
            now_ts=now_ts)), encoding="utf-8")
        written.append(p)
    except Exception as e:  # noqa: BLE001 — a preview never blocks
        print(f"(dashboard preview unavailable — {type(e).__name__})")
    return written


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--assets", default="BTC,ETH")
    ap.add_argument("--products", default="checkin,agent,dashboard")
    ap.add_argument("--date", default=None)
    ap.add_argument("--build-only", action="store_true")
    args = ap.parse_args(argv)

    # Concurrency guard: two near-simultaneous triggers must not race the
    # SCRATCH rmtree/rebuild in `build()`. Non-blocking — a busy slot skips
    # rather than queuing behind a round that may finish reviewing a
    # different commit than the one that just tried to start.
    PREVIEW_LOCK.parent.mkdir(parents=True, exist_ok=True)
    lock_fh = open(PREVIEW_LOCK, "a")
    import fcntl
    try:
        fcntl.flock(lock_fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("preview: another round is already running — skipping")
        return 0

    date = args.date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    # Stamp the artefacts with the hour they SHIP at, not the hour the
    # preview runs. Two rounds in a row the reviewers spent a finding on
    # "14:26 UTC for a 06:30 check-in" — an artefact of the review, not of
    # the product, and a finding slot burned each time.
    scheduled = datetime.strptime(f"{date} 06:30", "%Y-%m-%d %H:%M").replace(
        tzinfo=timezone.utc)
    now_ts = int(scheduled.timestamp())
    assets = [a.strip().upper() for a in args.assets.split(",") if a.strip()]

    written = build(date, assets, now_ts)
    print(f"preview: {len(written)} artefact(s) rebuilt from HEAD")
    for p in written:
        print(f"  {p.name}")
    if not written or args.build_only:
        return 0

    # Cost guard: a panel round calls every vendor across every product —
    # the same spend as a scheduled round. AFTER build (never blocks a
    # build-only rebuild) and BEFORE the panel call (the token spend).
    wall_ts = int(time.time())
    reason = _shadow_reason() or _cooldown_reason(wall_ts)
    if reason is not None:
        print(f"preview: skipping the panel round — {reason}")
        return 0

    # ONE ROUND ID PER RUN, not per day. The register folds a round in
    # exactly once, keyed on this id — so a second preview on the same day
    # shared `{date}-preview` with the first and its findings were silently
    # dropped at fold-in time. Silent under-reporting is the one failure
    # the register exists to prevent, and it was sitting in the register's
    # own feed. The stamp is the wall clock of THIS run (the artefacts are
    # stamped 06:30 on purpose; the round is not an artefact).
    # …AND THE COMMIT IT JUDGED. Vincent, 2026-08-08: *"pourquoi les rounds
    # démarrent avant les dernières versions shippées ?"* — the preview
    # resets to `origin/main` when it STARTS, so anything merged while it
    # runs is not in the artefacts it built, and its findings can come
    # back already fixed. That is the exact failure the preview was built
    # to end, one level up. Nothing recorded WHICH version a round judged,
    # so nobody could tell. The sha is in the round id now: every finding
    # in the journal, and every row the register folds in, is anchored to
    # a version that can be diffed against what shipped since.
    head = _git_sha()
    round_id = (f"{date}-preview-"
                + datetime.now(timezone.utc).strftime("%H%M")
                + (f"-{head}" if head else ""))
    print(f"preview: judging {head or 'unknown'} "
          f"({len(written)} artefact(s) rebuilt)")
    panel = _load("panel", REPO / "analysis" / "panel.py")
    # `wall_ts` is when THIS round started spending — written BEFORE the
    # call, not after (found by `/code-review`): panel.main() iterates
    # every asset x product and an unhandled exception partway through
    # (a real vendor call already spent) would otherwise propagate out of
    # main() with the cooldown never written at all, leaving the NEXT
    # trigger free to re-fire immediately on top of a round that already
    # spent — the exact cost blowup this guard exists to stop.
    PREVIEW_LAST_RUN.write_text(str(wall_ts), encoding="utf-8")
    # THE SPEND IS REAL and belongs on the budget line — a preview calls
    # the same vendors as the scheduled round. It carries the preview's own
    # round id so the two are distinguishable in the journal.
    rc = panel.main(["--products", args.products, "--assets", ",".join(assets),
                     "--date", date], briefs_dir=SCRATCH, round_id=round_id)
    # Journal the findings under a PREVIEW round: a preview must never
    # inflate a real round's seen-count, and the register's exactly-once
    # rule keys on the round id.
    findings = _load("findings", REPO / "analysis" / "findings.py")
    rows = findings.ingest(sorted(SCRATCH.glob(f"{date}-panel-*.md")),
                           today=round_id)
    print(f"preview: {len(rows)} finding(s) journalled for {round_id}")
    # AND WHAT THEY SAY. The journal is on the VPS; this log is how the
    # round reaches the build session, and "34 finding(s)" cost a whole
    # retrieval round-trip through a full panel transcript to recover forty
    # short lines.
    print(findings.digest(rows))
    return rc


if __name__ == "__main__":
    sys.exit(main())
