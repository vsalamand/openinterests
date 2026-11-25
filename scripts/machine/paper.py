#!/usr/bin/env python3
"""THE PAPER PILOT COMMAND — run, inject a test signal, replay, state.

    python scripts/machine/paper.py run
    python scripts/machine/paper.py inject --side long
    python scripts/machine/paper.py replay [--journal PATH]
    python scripts/machine/paper.py etat
    python scripts/machine/paper.py site      # rebuild the dashboard and its test scenarios
    python scripts/machine/paper.py demo --agent value-btc --version 1 [--at 2026-09-22T06:00:00Z]

Environment (names only; the values never print): `OI_PAPER_DIR` (journal
and site, outside any git tree), `OI_APPROVAL_DIR` (the shared approval
registries), `OI_TG_TOKEN_AGENT` and `OI_TG_CHAT_AGENT` (the approval bot),
`OI_PAPER_ACCOUNT` (the machine account address, read publicly for
`userFees`). The command refuses to start next to anything that names a
key. Exit codes: 0, 1 (replay differs), 2 (named refusal).
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.execution.l4 import registry  # noqa: E402
# noqa: E402
from openinterests.execution.l4.telegram_transport import TransportTelegram
from openinterests.app import pages as mb_pages  # noqa: E402
from openinterests.app import trades as mb_trades  # noqa: E402
from openinterests.app import dashboard  # noqa: E402
from openinterests.simulation import derive as dv  # noqa: E402
from openinterests.market.hl_info import Market  # noqa: E402
import hashlib  # noqa: E402
import time  # noqa: E402

from openinterests.simulation.model import driver_path, parse_utc  # noqa: E402
from openinterests.simulation.pilot import DEMO_DIR, JOURNAL, Pilot, PilotRefusal, refuse_keys  # noqa: E402
from openinterests.specialists import store  # noqa: E402

NOMS = ("OI_PAPER_DIR", "OI_APPROVAL_DIR", "OI_TG_TOKEN_AGENT",
        "OI_TG_CHAT_AGENT", "OI_PAPER_ACCOUNT")


def configuration(environ) -> dict:
    absents = [n for n in NOMS if not environ.get(n)]
    if absents:
        raise PilotRefusal(f"missing {absents}")
    try:
        chat = int(environ["OI_TG_CHAT_AGENT"])
    except ValueError:
        raise PilotRefusal("OI_TG_CHAT_AGENT is not an integer") from None
    #: L'ADRESSE DU DASHBOARD EST FACULTATIVE (Vincent, 2026-09-24) : sans
    #: elle, les messages ne portent aucun lien — jamais un lien mort. Elle
    #: n'est qu'un affichage : aucun calcul, aucune ligne de journal.
    url = str(environ.get("OI_PAPER_DASHBOARD_URL", "")).strip()
    if url and not url.startswith(("http://", "https://")):
        raise PilotRefusal("OI_PAPER_DASHBOARD_URL is not an http address")
    #: THE AGENT STORE IS FACULTATIVE (contract MVP 2 §6): without it, or
    #: before any activation, the pilot follows the EMA driver as before.
    agents = str(environ.get("OI_AGENTS_DIR", "")).strip()
    return {"paper_dir": environ["OI_PAPER_DIR"], "agents_dir": agents or None,
            "approval_dir": environ["OI_APPROVAL_DIR"],
            "jeton": environ["OI_TG_TOKEN_AGENT"], "chat": chat,
            "address": environ["OI_PAPER_ACCOUNT"],
            "dashboard_url": url or None}


def pilote(config, *, transport=None, market=None, render=None, demo=False) -> Pilot:
    dossier = Path(config["paper_dir"]) / DEMO_DIR if demo else config["paper_dir"]
    return Pilot(paper_dir=dossier, approval_dir=config["approval_dir"],
                 market=market or Market(), transport=transport or TransportTelegram(),
                 jeton=config["jeton"], chat=config["chat"],
                 address=config["address"], render=render,
                 dashboard_url=config.get("dashboard_url"),
                 agents_dir=config.get("agents_dir"), demo=demo,
                 retire_ema=not demo)


#: EACH PART OF THE MINUTE'S RENDER, TIMED (Vincent, 2026-11-04: « concurrence entre tâches »: this run took 12 s
#: of the VPS's one processor every minute): `{part: seconds}`, said in the unit's journal once a run
TIMES: dict = {}


def _timed(part):
    import contextlib

    @contextlib.contextmanager
    def scope():
        t0 = time.process_time()
        try:
            yield
        finally:
            TIMES[part] = TIMES.get(part, 0.0) + time.process_time() - t0
    return scope()


def render_live(snap, paper_dir) -> None:
    """The pilot's render: the five pages of the live snapshot, now — its capture reads sharing one
    decompression per day file (`capture.memo`)."""
    from openinterests.market import capture
    TIMES.clear()
    #: THE RENDER NAMES THE TRADER'S ACCOUNT, ITS FILES WITH IT (plan A2, lot L2) — every verb that renders, `run` and
    #: `site` alike; none on a bare layout holding data
    momentum = mb_pages.momentum_root(os.environ)
    with capture.memo(), render_account(momentum):
        _render_live(snap, paper_dir)
    with _timed("spot"):
        refresh_spot()
    #: SAID IN THE UNIT'S JOURNAL (2026-11-04: logged at INFO, the run's logging kept it silent)
    print("render cpu: " + " · ".join(f"{k} {v:.1f}s" for k, v in TIMES.items()), flush=True)


def render_account(momentum):
    """THE ACCOUNT THE MINUTE'S RENDER NAMES (plan A2, lot L2): the trader's (`acting`) — NOBODY'S when none is
    configured (a fresh root with no trader: Mainnet's first install, 2026-11-25, the render aborted on the first personal
    file it asked): the common pages' pass (`account_files.common`), no personal file asked, each account's part served
    at its request. Without Momentum's root, none."""
    from contextlib import nullcontext
    from openinterests.account import files as account_files
    if not momentum:
        return nullcontext()
    if account_files.configured(momentum):
        return account_files.acting(momentum)
    account_files.refuse_bare_layout(momentum)
    return account_files.common()


def refresh_spot() -> None:
    """THE SPOT VALUES THE PAGES SHOW, read again once they are written (2026-10-14: never in the render): the
    markets the render asked, within `spot.live.REFRESH_BUDGET_S`; the next minute's pages show them."""
    try:
        from openinterests.market.spot import live
        racine = mb_pages.momentum_root(os.environ)
        if racine:
            live.refresh(racine, now_ms=int(time.time() * 1000))
    except Exception:                                   # noqa: BLE001
        logging.getLogger(__name__).exception("spot values not refreshed")


def _render_live(snap, paper_dir) -> None:
    owned = ()
    brut = driver_path().read_bytes()
    site = Path(paper_dir) / "site"
    with _timed("fiches"):
        fiches = momentum_fiches()
    maintenant = time.time()
    with _timed("live"):
        live = momentum_live(fiches, now_ms=int(maintenant * 1000))
    with _timed("paper"):
        ctx = dashboard.context(rendered=maintenant,
                                driver_sha=hashlib.sha256(brut).hexdigest(),
                                screener=(site / "screener.html").exists(),
                                momentum=live["fiches"] if live else fiches, momentum_live=live)
        fichiers = dashboard.render(snap, ctx)
    #: THE PLAN PAGES AND THE SCREENER FOLLOW THEIR FICHE every minute (the
    #: trade, the trailing state, the live price) — with their Testnet trade.
    if live:
        #: MARKETS AT `/markets/` (Vincent, 2026-11-18): the root's index.html and `screener.html` are no page any more
        #: — their addresses redirect (`dashboard_server.former_section`) —, written no more and removed
        for gone in mb_pages.FORMER:
            fichiers.pop(gone, None)
        owned = mb_pages.FORMER
        try:
            from openinterests.market import capture
            from openinterests.ideas.strategies import engine, trade_top, words
            dexes = engine.tradable_dexes(live["root"], capture.latest(live["root"], now_ms=int(maintenant * 1000)))
            with _timed("momentum"):
                fichiers.update(mb_pages.render_live(live["root"], live["fiches"],
                                                     rendered_ms=int(maintenant * 1000),
                                                     marks=live["marks"], strategy_dexes=dexes,
                                                     label=lambda e: (words.LABELS.get(e) or (e,))[0],
                                                     top=trade_top.tops,
                                                     #: WHAT I RISK, read on Hyperliquid (swing trader experience mandate, lot 2)
                                                     read_book=mb_trades.read_book))
        except Exception:                               # noqa: BLE001
            logging.getLogger(__name__).exception("momentum live pages not rendered")
        #: THE STRATEGIES PAGES (Strategy Editor): the store read, never written; reached at
        #: their address until the fifth tab is validated.
        try:
            from openinterests.app import ui as mb_ui
            from openinterests.app import strategy_pages
            from openinterests.account import profile as mb_profile
            #: THE ACCOUNT CHIP AND ITS RISK DOT (Portfolio mandate rev. 3 §1.1, §1.2), as the minute's other pages
            from openinterests.account import files as account_files
            #: none in nobody's render (a fresh root, no trader: Mainnet's first install, 2026-11-25)
            with mb_ui.account(mb_pages.trader_account(live["root"]),
                               lambda: None if account_files.nobody() else mb_profile.risk_steps(live["root"])), \
                    _timed("strategies"):
                fichiers.update(strategy_pages.render(live["root"], fiches=live["fiches"],
                                                      now_ms=int(maintenant * 1000)))
            #: THE STRATEGIES' PAGES ARE THIS RENDER'S (lot 4 review): one it no longer writes — a strategy deleted,
            #: an archived one's Builder — is removed; only after a render that succeeded
            owned = owned + strategy_pages.OWNED
        except Exception:                               # noqa: BLE001
            logging.getLogger(__name__).exception("strategies pages not rendered")
    with _timed("write"):
        dashboard.write_site(fichiers, site, owned=owned)


def momentum_live(fiches, *, now_ms=None) -> "dict | None":
    """Momentum's live data for the dashboard: the fiches with their Testnet
    trade, Testnet's marks (one public read per render, whenever anything needs
    them — `pages.marks_needed`: a plan active, a recommendation open or its
    trade running, an attempt in flight) and the trades' summary; None without
    Momentum."""
    #: A ROOT WITHOUT ANY PLAN STILL RENDERS (Mainnet's first install, 2026-11-25): Markets, Search, the style and the
    #: script are everybody's pages and depend on no plan — `None` only without Momentum's root
    racine = mb_pages.momentum_root(os.environ)
    if racine is None:
        return None
    try:
        from openinterests.app import web
        done = mb_pages.testnet_done(racine)
        avec = [dict(f, testnet_trade=done.get(f["plan_id"])) for f in fiches]
        #: NOT ONLY A FORMER MOMENTUM PLAN (production copy, 2026-10-15: every one closed, the marks were `{}` and
        #: every recommendation's page said « not listed on Testnet » over a desk that refused nothing)
        besoin = mb_pages.marks_needed(racine, fiches, now_ms=int(time.time() * 1000) if now_ms is None else now_ms)
        return {"root": racine, "fiches": avec, "summary": done,
                "marks": web.testnet_marks() if besoin else {}}
    except Exception:                                   # noqa: BLE001
        logging.getLogger(__name__).exception("momentum live data unreadable")
        return None


def momentum_fiches() -> list:
    """Momentum Breakout's plan fiches when its directory exists here
    (`OI_MOMENTUM_DIR`, else the default); nothing, never an error, otherwise
    — the pilot's own pages must never depend on them."""
    try:
        racine = mb_pages.momentum_root(os.environ)
        return mb_pages.load_fiches(racine) if racine else []
    except Exception:                                   # noqa: BLE001
        logging.getLogger(__name__).exception("momentum fiches unreadable")
        return []


def build_test_site(paper_dir) -> None:
    brut = driver_path().read_bytes()
    dashboard.write_site(dashboard.test_site(brut, hashlib.sha256(brut).hexdigest()),
                         Path(paper_dir) / "site", sole_owner_of=("test",))


def _replay(chemin, dashboard_url=None) -> int:
    etat = registry.read(chemin)
    if etat["verdict"] != registry.INTACT:
        print(f"journal {etat['verdict']}: {etat['why']}")
        return 2
    rendu = dv.replay(list(etat["lines"]), driver_path().read_bytes(),
                      dashboard_url=dashboard_url)
    print(json.dumps({k: rendu[k] for k in (
        "identical", "lines", "checkpoints_verified",
        "checkpoints_from_an_earlier_derivation", "journal_sha", "replayed_sha",
        "mismatches")}, indent=1))
    return 0 if rendu["identical"] else 1


#: ONE RUN PROFILED ON DEMAND (Vincent, 2026-11-04: measure on the VPS without installing anything): a file of this
#: name in the paper directory makes the next run say its costliest functions in its journal; the run removes it
PROFILE_NEXT = "profile-next"


def profiled_once(paper_dir, call):
    """`call()`, profiled when `PROFILE_NEXT` is there (then removed): its 30 costliest functions printed."""
    flag = Path(paper_dir) / PROFILE_NEXT
    if not flag.exists():
        return call()
    flag.unlink(missing_ok=True)
    import cProfile
    import io
    import pstats
    pr = cProfile.Profile()
    pr.enable()
    try:
        return call()
    finally:
        pr.disable()
        buf = io.StringIO()
        pstats.Stats(pr, stream=buf).sort_stats("cumulative").print_stats(30)
        print("profile of this run:\n" + buf.getvalue()[-8000:], flush=True)


def main(argv=None, *, environ=None, transport=None, market=None, render=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    verbes = parser.add_subparsers(dest="verbe", required=True)
    verbes.add_parser("run")
    verbes.add_parser("inject").add_argument("--side", choices=("long", "short"),
                                             required=True)
    verbes.add_parser("replay").add_argument("--journal")
    verbes.add_parser("etat")
    verbes.add_parser("site")
    demo = verbes.add_parser("demo")
    demo.add_argument("--agent", required=True)
    demo.add_argument("--version", type=int, required=True)
    demo.add_argument("--at", help="setup decision instant, UTC; default: the latest")
    args = parser.parse_args(argv)
    environ = os.environ if environ is None else environ
    logging.basicConfig(level=logging.INFO, stream=sys.stderr,
                        format="%(asctime)s %(levelname)s %(message)s")
    try:
        refuse_keys(environ)
        if args.verbe == "replay" and args.journal:
            return _replay(Path(args.journal))
        config = configuration(environ)
        if args.verbe == "replay":
            return _replay(Path(config["paper_dir"]) / JOURNAL)
        if args.verbe == "site":
            build_test_site(config["paper_dir"])
            snap = dv.derive(registry.read(Path(config["paper_dir"]) / JOURNAL)["lines"],
                             driver_path().read_bytes())
            render_live(snap, config["paper_dir"])
            print("site rebuilt: live dashboard and test scenarios")
            return 0
        if args.verbe == "etat":
            snap = dv.derive(registry.read(Path(config["paper_dir"]) / JOURNAL)["lines"],
                             driver_path().read_bytes())
            print(json.dumps({"status": snap["status"], "signals": [
                {k: s[k] for k in ("label", "source", "decision", "status")}
                for s in snap["signals"]]}, indent=1, ensure_ascii=False))
            return 0
        if args.verbe == "demo":
            if not config.get("agents_dir"):
                raise PilotRefusal("OI_AGENTS_DIR is not set — no specialist to demonstrate")
            store.load(config["agents_dir"], args.agent, args.version)
            chemin = store.request_demo(config["paper_dir"], args.agent, args.version,
                                        t_signal=parse_utc(args.at) if args.at else None)
            print(f"demonstration requested: {chemin} — sent at the next run")
            return 0
        cote = None if args.verbe == "run" else (1 if args.side == "long" else -1)
        #: THE MINUTE'S RENDER NAMES THE TRADER'S ACCOUNT, ITS FILES WITH IT (plan A2, lot L2) — none on both layouts
        momentum = mb_pages.momentum_root(environ)
        with render_account(momentum):
            snap = profiled_once(config["paper_dir"], lambda: pilote(config, transport=transport, market=market,
                                                                     render=render or render_live).run(inject_side=cote))
        #: THE DEMONSTRATION PILOT, after the product's, in its own journal:
        #: it runs only once the admin has asked for a demonstration.
        if args.verbe == "run" and (Path(config["paper_dir"]) / DEMO_DIR).exists():
            pilote(config, transport=transport, market=market, demo=True).run()
        print(f"{len(snap['signals'])} signals · status {snap['status']['system']} "
              f"· data {snap['status']['data']}")
        return 0
    except PilotRefusal as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
