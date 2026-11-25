#!/usr/bin/env python3
"""THE STRATEGY EDITOR'S PROCESS (mandate §3, lot 5) — the single admin's writes on the
strategy store and the previews, as a JSON API on 127.0.0.1 only:

    OI_MOMENTUM_DIR=… python3 scripts/machine/strategy_editor.py --port 8790

The dashboard's server forwards `/api/strategies/…` to it (`--strategies 8790`). At
start, Momentum's versions are exported into the store once. It writes drafts and
versions under `<OI_MOMENTUM_DIR>/strategies/`, and a Scan now request under
`recommendations/scan-requests/` (the engine's unit scans), and nothing else; it runs no strategy,
issues no plan, sizes no order and sends no message; its previews read Hyperliquid's
public data under the VPS's shared pacer, one preview at a time. Its unit and the
dashboard's forwarding flag are a deployment decision of Vincent's (deploy/, draft).
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from openinterests.market import candles as cd  # noqa: E402
from openinterests.ideas.strategies import document as sdoc  # noqa: E402
from openinterests.ideas.strategies import editor as ed  # noqa: E402
from openinterests.ideas.strategies import preview as pv  # noqa: E402
from openinterests.ideas.strategies import store  # noqa: E402


def _said() -> str:
    """« Testnet » or « Mainnet »: the circuit's network, as the pages and the messages say it (Mainnet readiness
    plan, M1)."""
    from openinterests.execution import network
    return network.label(network.current())


def _shown() -> "str | None":
    """« Testnet » on Testnet, None on Mainnet: Mainnet is never named (Vincent, 2026-10-19)."""
    from openinterests.execution import network
    return network.shown()


def _where() -> str:
    """Where an order goes, in a sentence: « Testnet », or « Hyperliquid » on Mainnet."""
    from openinterests.execution import network
    return network.where()


def _pre() -> str:
    """« Testnet » before a noun on Testnet, nothing on Mainnet."""
    from openinterests.execution import network
    return network.prefix()

log = logging.getLogger("strategy-editor")


def _testnet(body: dict) -> dict:
    """The circuit's network's public `info`, through THE ONE READER and its kept connections (2026-11-04: a proposed
    prices' opening paid a new TLS connection each time)."""
    from openinterests.execution import network
    return network.reader(timeout=5)(body)


def profiled(run):
    """The proposed prices' service, profiled on demand (2026-11-04: 0.73–1.0 s an opening on the VPS, its market
    read cached): a request carrying `profile` writes its costliest functions to the editor's journal."""
    def wrapped(body: dict) -> dict:
        if not body.get("profile"):
            return run(body)
        import cProfile
        import io
        import pstats
        pr = cProfile.Profile()
        t0 = time.perf_counter()
        pr.enable()
        try:
            return run(body)
        finally:
            pr.disable()
            buf = io.StringIO()
            pstats.Stats(pr, stream=buf).sort_stats("cumulative").print_stats(25)
            log.info("profile assisted %s: %.0f ms\n%s", body.get("coin"), (time.perf_counter() - t0) * 1000,
                     buf.getvalue()[-6000:])
    return wrapped


def account(root, *, pacer=None, post=_testnet, clock=time.time) -> "dict | None":
    """THE EXECUTION ACCOUNT, READ NOW (mandate §6): its value and its withdrawable on
    Testnet, from its public address in the trader's state — never a key — dated at the
    read; None when unread, and then no size is guessed."""
    import json
    from decimal import Decimal
    from openinterests.execution import trader
    try:
        address = json.loads(trader.paths(root)["state"].read_text()).get("account")
    except (OSError, ValueError):
        return None
    if not address:
        return None
    if pacer is not None:
        pacer.spend(2)
    try:
        body = post({"type": "clearinghouseState", "user": address})
        return {"value": str(Decimal(body["marginSummary"]["accountValue"])),
                "withdrawable": str(Decimal(body["withdrawable"])), "at_ms": int(clock() * 1000), "network": _where()}
    except Exception as exc:                            # noqa: BLE001
        log.warning("account unread: %s", type(exc).__name__)
        return None


def previewer(root, *, clock=time.time, pacer=None, read=cd.read, contexts=None, oi_at=None, acct=None, klines=None):
    """The preview callable the API serves: {"id", "coins", "draft": bool, "version": n, "base": m,
    "chart": the market whose plan carries its chart} —
    a draft against the version it came from, a version alone or against another (mandate §1.6)."""
    lock = threading.Lock()
    from openinterests.market import capture

    def run(body: dict) -> dict:
        ident = str(body.get("id") or "")
        coins = [str(c) for c in (body.get("coins") or [])][:pv.MAX_INSTRUMENTS + 1]
        versions = store.versions(root, ident)
        draft = store.draft(root, ident)
        if body.get("draft"):
            if draft is None:
                raise ed.Refused(f"{ident} has no draft")
            doc, base = draft, next((v for v in versions if v["version"] == draft["from_version"]), None)
        else:
            n = int(body.get("version") or (versions[-1]["version"] if versions else 0))
            doc = next((v for v in versions if v["version"] == n), None)
            if doc is None:
                raise ed.Refused(f"{ident} has no version {n}")
            m = body.get("base")
            base = None if m is None else next((v for v in versions if v["version"] == int(m)), None)
            if m is not None and base is None:
                raise ed.Refused(f"{ident} has no version {m}")
        #: THE PROFILE'S ALLOCATED CAPITAL, the one capital (Mainnet readiness plan, M1b)
        from openinterests.account import profile
        cap = profile.allocated(root)
        plans = doc["result"]["kind"].startswith("plan:")
        capital = {"reference": None if cap is None else {"amount": cap["amount"], "at": cap["set_at"]},
                   "account": ((acct or (lambda: account(root, pacer=pacer, clock=clock)))() if plans else None)}
        if not lock.acquire(blocking=False):
            raise ed.Refused("a preview is already running — try again in a moment")
        try:
            out = pv.run({k: v for k, v in doc.items() if k != "sha256"}, coins, root=root,
                         now_ms=int(clock() * 1000), base=base, capital=capital, read=read,
                         contexts=contexts or capture.read, pacer=pacer, oi_at=oi_at,
                         chart=str(body["chart"]) if body.get("chart") else None,
                         **({"klines": klines} if klines else {}))
            out["of"] = {"name": doc["name"], "version": doc["version"], "draft": bool(body.get("draft")),
                         "from_version": doc.get("from_version"), "base_version": None if base is None else base["version"]}
            store.record_preview(root, ident, {
                "at_ms": int(clock() * 1000), "on": "draft" if body.get("draft") else f"v{doc['version']}",
                "fingerprint": sdoc.fingerprint(doc), "coins": coins,
                "result": json.loads(json.dumps(out, default=str))})
            return out
        except ValueError as exc:
            raise ed.Refused(str(exc)) from None
        finally:
            lock.release()
    return run


def checker(root, *, clock=time.time, check=None):
    """THE BUILDER'S CHECK OF A SIMPLE STRATEGY, FOR ANY ACCOUNT (plan A6, lot 9): on the data the facts pass keeps —
    nothing read from the network, nothing saved, nothing switched on —; never refused for another Check (Vincent,
    2026-11-18: the « one at a time » lock dropped, the Check a filter over the pass's table, #1411)."""
    from openinterests.ideas import trade_ideas as ideas
    run = check or (lambda body, now_ms: ideas.check(root, body, now_ms=now_ms))

    def go(body: dict) -> dict:
        from openinterests.app import idea_list
        #: A STRATEGY IT MAY NOT READ IS NONE (plan A6, lot 9; Codex adversarial review of the opening): another's
        #: archived or never-saved id lends no production, answered as an id that does not exist
        if body.get("id") is not None and body.get("id") not in idea_list.allowed(root):
            body = {k: v for k, v in body.items() if k != "id"}
        return run(body, int(clock() * 1000))
    return go


def matrix(root, *, clock=time.time, pacer=None, read=cd.read):
    """The key-level matrix of one contract now (mandate §5.2), for the level picker."""
    from openinterests.ideas.strategies import levels as lv

    def run(body: dict) -> dict:
        coin = str(body.get("coin") or "")
        if not coin:
            raise ed.Refused("which contract?")
        now = int(clock() * 1000)
        try:
            daily = read(coin, "1d", now - pv.DAILY_DAYS * pv.DAY, now, pacer=pacer)
            four = read(coin, "4h", now - 40 * pv.DAY, now, pacer=pacer)
        except cd.Unavailable:
            raise ed.Refused(f"{coin}: candles not served") from None
        m = lv.matrix(daily, four, at_ms=now)
        cell = lambda c: ({"state": c["state"], "reason": c.get("reason")} if c["state"] == lv.UNDECIDABLE else
                          {"value": str(c["value"]), "origin_ms": c["origin_ms"], "period": list(c["period"]),
                           "state": c["state"]})
        return {"coin": coin, "at_ms": now, "history_from_ms": daily[0]["t"] if daily else None,
                "names": lv.NAMES, "matrix": {tf: {e: cell(m[tf][e]) for e in lv.ELEMENTS} for tf in lv.TIMEFRAMES}}
    return run


def assisted_pacer(root, **kwargs):
    """What a ticket's proposed prices spend from (`manual_assist.assisted`): the pages' share, and what it cannot hold
    lent by the background (`candles.ProposedPacer`)."""
    return cd.pages_pacer(root, **kwargs)


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    a = argparse.ArgumentParser()
    a.add_argument("--port", type=int, default=8790)
    args = a.parse_args(argv)
    root = Path(os.environ["OI_MOMENTUM_DIR"])
    from openinterests.account import files as account_files
    account_files.refuse_bare_layout(root)             # personal files left at the bare root: no start (A2, L2)
    #: THE STORE IS NEVER SEEDED IN SERVICE (timeframe mandate §5, lot 6): Momentum's v1–v6 are in it already
    log.info("strategy store at %s", root / store.ROOT_NAME)
    pacer = cd.pacer_for(root, "strategy-editor")
    from openinterests.ideas.strategies import manual_assist
    api = ed.handler(ed.Editor(root), preview=previewer(root, pacer=pacer), levels=matrix(root, pacer=pacer),
                     #: A TICKET'S PROPOSED PRICES ARE A PAGE'S READS (framing 67, « Recommandation » 4b: counted outside
                     #: any share as « strategy-editor », 82 at 17:05:11 on 2026-11-23 — 26 + 34 + 22, one call): within
                     #: the pages' share, never the background's ceiling (`candles.pages_pacer`)
                     assisted=profiled(manual_assist.assisted(root, post=_testnet, pacer=assisted_pacer(root))),
                     #: THE BUILDER'S CHECK OF A SIMPLE STRATEGY (D4, 2026-11-13): its Conditions → Trigger now, and the
                     #: ideas its rules in service produced at the last close — for any account, what it may read (A6, lot 9)
                     ideas_preview=checker(root))
    log.info("strategy editor on 127.0.0.1:%s", args.port)
    serve(args.port, api).serve_forever()
    return 0


class Server(ThreadingHTTPServer):
    """A BURST OF CONNECTIONS QUEUED, NEVER REFUSED (the simulated load, 2026-11-20: twenty Builder « Check » sent
    together, nine connections reset by `socketserver`'s backlog of five)."""
    request_queue_size = 128


def serve(port: int, api) -> Server:
    return Server(("127.0.0.1", port), api)


if __name__ == "__main__":
    raise SystemExit(main())
