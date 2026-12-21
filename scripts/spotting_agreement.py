"""THE REVIEW'S AGREEMENT WITH SPOTTING ON THE LAST MONTH'S EVENTS (epic-pre-order-review, PRD 4.5 « The spotting
link », PO-REQ-108; technical design 2.4.0, AD-91): the proof of S4.2, before a week of served lines exists.

The events of the last 30 days on the nine watched markets, found again by spotting's pure detection
(`spotting.run.replay`) on Hyperliquid's public 1h and Daily candles and paid funding; each event's typical order
(`spotting.typical`) reviewed on a market map built as `scripts/preorder_fire_rate.py` builds one as of the event's
close (its cached public reads, under `~/.cache/openinterests/fire-rate/`); then `coach.agreement.shares` over the
month: per kind and fact, fired and shown, the digest's line. No price after a close is read for its facts, no outcome
computed.

Limits (AD-91): spotting's quiet filter and an event's life are not applied (a ceiling, as Mary's count); the flows are
Binance's klines and the open interest Binance's `openInterestHist` (the captures keep 7 days); Coinbase's spot trades
are not on this Mac; the markets' classes are the kept journals' categories when this Mac holds them (S5.5), else
Hyperliquid's own markets are read as « Crypto » and a builder's market (`xyz:…`) has no type, its 4h and Daily states,
and the facts reading them (D7, G5), not read. D11's hours are Binance USDⓈ-M's 1h rows to the close
(`preorder_fire_rate.flow_hours`). S6's and S7's series for a version reading them (`preorder_fire_rate.s7_series`):
the fine candles within Hyperliquid's latest 5,000, Binance's accounts ratio within its last 30 days, Deribit's DVOL;
never Hyperliquid's own flow (no history: D10 and D1 on it not applicable).

Not served; run on this Mac only. Usage, the month before and after a version (S5.5, the same end for both):
    python3 scripts/spotting_agreement.py [--days 30] [--coins BTC,ETH,…] [--catalogue v0003] [--now-ms <ms>]
        [--json <out.json>]"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from openinterests.coach import agreement as ag  # noqa: E402
from openinterests.preorder import catalogue as cm  # noqa: E402
from openinterests.spotting import typical as tp  # noqa: E402

H, H4, DAY = 3_600_000, 4 * 3_600_000, 86_400_000
#: THE NINE WATCHED MARKETS (the map's budget test, `tests/test_preorder_worker.py`)
NINE = ("BTC", "ETH", "ZEC", "PUMP", "AAVE", "xyz:META", "xyz:MSTR", "xyz:CL", "xyz:XYZ100")
#: HYPERLIQUID'S `fundingHistory` ANSWERS 500 ROWS AT MOST
FUNDING_PAGE = 500


def _fire_rate():
    spec = importlib.util.spec_from_file_location("preorder_fire_rate", ROOT / "scripts" / "preorder_fire_rate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def paid(fr, coin: str, start: int, end: int) -> dict:
    """The funding paid each hour in [start, end], `{paid: {hour_ms: rate}, in_force: {}}`, as `detect` reads it."""
    out, at = {}, start
    while at < end:
        got = fr._cached(f"{coin.replace(':', '_')}-funding-{at}-{end}.json",
                         lambda a=at: fr._post({"type": "fundingHistory", "coin": coin, "startTime": a,
                                                "endTime": end}))
        if not got:
            break
        for x in got:
            out[int(x["time"]) // H * H] = x["fundingRate"]
        nxt = max(int(x["time"]) for x in got) + 1
        if nxt <= at or len(got) < FUNDING_PAGE:
            break
        at = nxt
    return {"paid": out, "in_force": {}}


def run(coins, days: int, now_ms: int, version: "str | None" = None) -> dict:
    from openinterests.market import capture, interpretation
    from openinterests.preorder import map as pmap
    from openinterests.preorder import worker
    from openinterests.spotting import run as sr
    fr = _fire_rate()
    cat = cm.load(version)
    #: THE BUILDER MARKETS' CLASSES (S5.5): the kept journals' categories, when this Mac holds them (the market hours'
    #: facts read a stock's or a commodity's sessions); else « Crypto » and unknown as before
    cats = {}
    for f in sorted(fr.KEPT.glob("candles-0x*.json")):
        cats.update(json.loads(f.read_text()).get("categories") or {})
    end = now_ms // H * H
    first = end - days * DAY
    series, events = {}, []
    for coin in sorted(set(coins) | {"BTC"}):
        series[coin] = {u: fr.candles(coin, u, first - fr.SPAN[u], end + fr.STEP[u]) for u in ("1h", "4h", "1d")}
    for coin in coins:
        s = series[coin]
        hours = [k for k in s["1h"] if k["t"] + H <= end]
        daily = [k for k in s["1d"] if k["t"] + DAY <= end]
        events += sr.replay(None, coin, candles=hours, daily=daily, funding=paid(fr, coin, first - 2 * DAY, end),
                            first_ms=first, last_ms=end)
    events.sort(key=lambda e: (e["coin"], int(e["close_ms"])))
    scratch = Path(tempfile.mkdtemp(prefix="spotting-agreement-"))

    def map_of(coin, close):
        s = series[coin]
        #: AS OF THE CLOSE: the candles closed by it (`map.build` reads nothing later), the flows, the open interest
        #: and the premium of the hours to it
        hours = [k for k in s["1h"] if k["t"] + H <= close]
        daily = [k for k in s["1d"] if k["t"] + DAY <= close]
        #: THE MARKET'S CLASS AS `preorder_fire_rate.run` READS IT, here with no capture's categories: Hyperliquid's
        #: own markets are « Crypto » (sessions False, their 4h and Daily states read); a builder's market unknown
        cls = interpretation.CLASS_OF.get(capture.category_of(coin, cats))
        return pmap.build(coin, close, {
            "1h": hours, "4h": s["4h"], "1d": s["1d"],
            "events": worker.own_events(scratch, coin, close, hours, daily),
            "funding": fr.funding(coin, close), "sessions": None if cls is None else cls in interpretation.SESSIONS,
            "btc": None if coin == "BTC" else {"4h": series["BTC"]["4h"], "1d": series["BTC"]["1d"]},
            "flow": fr.flows(coin, close), "oi": fr.open_interest(coin, close), "premium": fr.premium(coin, close),
            "flow_hours": fr.flow_hours(coin, close),
            #: S6 AND S7 (design 2.8.0): the fine candles, the accounts ratio and DVOL, for a version reading them
            **fr.s7_series(coin, close, cat, end + H),
            **fr.listing(coin, cats)})
    #: D2 AND G4'S PREDICTED PART at the event's close, the hour's paid rate in its place (AD-101)
    lines = tp.review_events(events, map_of, cat, now_ms, live_of=fr.live_predicted)
    doc = ag.shares(events, lines, first, end + H, cat)
    doc.update(catalogue=cat.version, coins=list(coins), days=days,
               skipped=dict(Counter((x["skipped"] or "").split(":")[0] for x in lines if x["skipped"])),
               by_coin=dict(Counter(e["coin"] for e in events)))
    return doc


def table(doc: dict) -> str:
    """Per kind, the reviewed typical orders; per fact fired at least once, fired and shown with their shares."""
    out = ["| Kind | Orders | No order | Reviewed | Not reviewed | Would show |", "|---|---|---|---|---|---|"]
    for name, k in doc["kinds"].items():
        out.append(f"| {name} | {k['orders']} | {k['no_order']} | {k['reviewed']} | {k['not_reviewed']} | "
                   f"{k['would_show']} |")
    out += ["", "| Fact | Kind | Fired | Shown | Fired share | Shown share |", "|---|---|---|---|---|---|"]
    rows = []
    for name, k in doc["kinds"].items():
        for fid, f in k["facts"].items():
            rows.append((-f["shown"], -f["fired"], fid, name, f))
    for _s, _f, fid, name, f in sorted(rows):
        pct = lambda x: "" if x is None else f"{x * 100:.1f} %"     # noqa: E731
        out.append(f"| {fid} | {name} | {f['fired']} | {f['shown']} | {pct(f['fired_share'])} | "
                   f"{pct(f['shown_share'])} |")
    return "\n".join(out)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--coins", default=",".join(NINE))
    p.add_argument("--json", type=Path, default=None)
    p.add_argument("--catalogue", default=None, help="a packaged version (default: the one served)")
    p.add_argument("--now-ms", type=int, default=None, help="the month's end (default: now), to compare two versions")
    a = p.parse_args(argv)
    doc = run([c for c in a.coins.split(",") if c], a.days, a.now_ms or int(time.time() * 1000), a.catalogue)
    print(f"## The last {a.days} days on {len(doc['coins'])} markets, catalogue {doc['catalogue']}\n")
    print(f"{doc['line']}\n")
    print(f"Events by market {doc['by_coin']}; sides skipped by cause {doc['skipped']}\n")
    print(table(doc))
    if a.json:
        a.json.write_text(json.dumps(doc, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
