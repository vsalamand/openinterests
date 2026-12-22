"""THE REVIEW'S FIRE RATE ON AN ACCOUNT'S KEPT ENTRIES (epic-pre-order-review, technical design 2.0.0, AD-46, AT-21; PRD
4.3 « The table read »: « Fire rate — per fact, share of entries fired, share shown — information, never a gate »).

Each entry the app journaled (`journal-<address>.json` of `epic-history-report/kept/`, in the private reviews clone) is
replayed as the order it was, at the last hour closed before it was sent: the market map built from public candles and
funding (Hyperliquid's `candleSnapshot`, `fundingHistory` with its premium, `meta`; from S2, Binance's USDⓈ-M and spot
1h klines and `openInterestHist` — the capture keeping 7 days; all cached under `~/.cache/openinterests/fire-rate/`),
the account's inputs from its kept fills before that instant, the horizon from its target, then every fact of the
packaged catalogue and the selection into three rows. Per fact: the entries it applied to, fired on, and was shown on.
No price after the entry is read for the facts, and no outcome, R or win is computed.

From S6 and S7 (design 2.8.0), for a version reading them: Hyperliquid's 5m and 15m candles (its latest 5,000 only),
Binance's accounts ratio (its last 30 days only) and Deribit's DVOL, cached as the rest; never Hyperliquid's own flow,
which has no history before its collector runs (`s7_series`).

Not served; run on this Mac only. Usage:
    python3 scripts/preorder_fire_rate.py [--kept <folder>] [--address <0x…>] [--catalogue v0005] [--now-ms <ms>]
        [--json <out.json>]"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
import time
import urllib.request
from collections import Counter
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from openinterests.execution import margin  # noqa: E402
from openinterests.market import horizon as hz  # noqa: E402
from openinterests.preorder import account as pa  # noqa: E402
from openinterests.preorder import catalogue as cm  # noqa: E402
from openinterests.preorder import facts as fx  # noqa: E402
from openinterests.preorder.select import select  # noqa: E402

KEPT = (Path.home() / ".cache" / "openinterests" / "reviews-repo" / "bmad" / "initiative-trading-agent" / "tickets"
        / "epic-history-report" / "kept")
CACHE = Path.home() / ".cache" / "openinterests" / "fire-rate"
URL = "https://api.hyperliquid.xyz/info"
H, H4, DAY = 3_600_000, 4 * 3_600_000, 86_400_000
#: WHAT A MAP READS BEFORE ITS CLOSE (`preorder.map`, `preorder.worker`): 721 hours, 340 four-hour candles, 800 days
SPAN = {"1h": 760 * H, "4h": 360 * H4, "1d": 820 * DAY}
STEP = {"1h": H, "4h": H4, "1d": DAY, "5m": 5 * 60_000, "15m": 15 * 60_000}
#: THE PREMIUM'S 7 DAYS (`preorder.map.PREMIUM_HOURS`)
PREMIUM_HOURS = 168


# -- the public reads, cached ------------------------------------------------------------------------------------------

def _post(body: dict):
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def _cached(name: str, fetch):
    path = CACHE / name
    if path.is_file():
        return json.loads(path.read_text())
    got = fetch()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(got))
    time.sleep(0.3)
    return got


def candles(coin: str, interval: str, start: int, end: int) -> list:
    """Closed and open candles of `interval` in [start, end], `{t, o, h, l, c, v}` in Decimal, oldest first."""
    rows, at = {}, start
    while at < end:
        key = f"{coin.replace(':', '_')}-{interval}-{at}-{end}.json"
        got = _cached(key, lambda a=at: _post({"type": "candleSnapshot", "req": {"coin": coin, "interval": interval,
                                                                                  "startTime": a, "endTime": end}}))
        if not got:
            break
        for k in got:
            rows[int(k["t"])] = k
        nxt = max(int(k["t"]) for k in got) + STEP[interval]
        if nxt <= at or len(got) < 4000:
            break
        at = nxt
    return [{"t": t, "o": D(k["o"]), "h": D(k["h"]), "l": D(k["l"]), "c": D(k["c"]), "v": D(k["v"])}
            for t, k in sorted(rows.items())]


def _funding_week(coin: str, close_ms: int) -> list:
    """Hyperliquid's `fundingHistory` over the 7 days and an hour to the close: each hour's rate paid and premium."""
    return _cached(f"{coin.replace(':', '_')}-funding-7d-{close_ms}.json",
                   lambda: _post({"type": "fundingHistory", "coin": coin,
                                  "startTime": close_ms - (PREMIUM_HOURS + 1) * H, "endTime": close_ms}))


def funding(coin: str, close_ms: int) -> dict:
    """The rates paid in the 25 hours to the close, `{paid: {hour_ms: rate}}` (`preorder.map.funding_in_force` and
    `funding_mean`, the worker's `FUNDING_SPAN_MS`)."""
    return {"paid": {int(x["time"]) // H * H: x["fundingRate"] for x in _funding_week(coin, close_ms)
                     if int(x["time"]) > close_ms - 25 * H}}


def live_predicted(coin: str, at_ms: int) -> dict:
    """WHAT D2 AND G4 READ AS THE PREDICTED RATE, REPLAYED (design 2.7.0, AD-101; `FIRE-RATES-S5.md`): no history of the
    predicted rate is kept, so the rate Hyperliquid paid for the hour under way at `at_ms` stands in its place, read
    fresh (`live`'s `predicted`, age 0); an hour not paid yet (or a builder's market, which the facts never read) gives
    nothing, read as « not read »."""
    if ":" in coin:
        return {}
    start = at_ms // H * H
    if start + H + 10 * 60_000 > time.time() * 1000:
        return {}                                       # not paid yet: never cached empty
    got = _cached(f"{coin}-funding-hour-{start}.json",
                  lambda: _post({"type": "fundingHistory", "coin": coin, "startTime": start + 1,
                                 "endTime": start + H + 10 * 60_000}))
    rate = next((x["fundingRate"] for x in got or () if int(x["time"]) // H * H == start + H), None)
    return {} if rate is None else {"predicted": {"rate": rate, "t_ms": start + H, "age_ms": 0}}


def premium(coin: str, close_ms: int) -> "dict | str":
    """THE PREMIUM'S PROXY (design 2.1.0 §9, limits): the capture keeps 7 days, so the replay reads `fundingHistory`'s
    hourly `premium` — its average over the hour, not the mark over the oracle at one instant — at the newest hour paid
    by the close (the close's own is paid just after it) and at each of the 168 hours before that one."""
    by = {int(x["time"]) // H * H: x["premium"] for x in _funding_week(coin, close_ms)
          if x.get("premium") is not None and int(x["time"]) <= close_ms}
    if not by:
        return "no premium paid by the close"
    t = max(by)
    return {"now": by[t], "t_ms": t, "bound_ms": H,
            "hours": [by[t - i * H] for i in range(1, PREMIUM_HOURS + 1) if t - i * H in by]}


def _get(url: str, prefix: str = "binance"):
    """A Binance read (or Deribit's, `prefix`), cached under its URL's digest."""
    import hashlib
    return _cached(f"{prefix}-{hashlib.sha256(url.encode()).hexdigest()[:24]}.json",
                   lambda: json.load(urllib.request.urlopen(url, timeout=30)))


def flow_hours(coin: str, close_ms: int) -> "dict | str":
    """D11'S KEPT HOURS AT THE CLOSE (map version 4, S5.3), as the facts pass keeps them: Binance USDⓈ-M 1h rows to
    the close (`markets_facts.usdm_rows`, cached reads), `markets_facts.flow_hours_of`; the reason when not served."""
    from openinterests.market import binance, markets_facts
    try:
        rows = markets_facts.usdm_rows(coin, "1h", close_ms - 101 * H, close_ms, get=_get)
    except binance.Unavailable as exc:
        return str(exc)
    return markets_facts.flow_hours_of(rows, close_ms) or "no hours"


# -- S6's and S7's series (design 2.8.0, AD-111, AD-118, AD-119), as the worker adds them for a version reading them --

#: THE FINE CANDLES' READ: Hyperliquid serves only the latest 5,000 candles of an interval (5m reaches about 17 days
#: back, 15m about 52), whatever the start asked; a close whose sessions open before the reach is « Profile » not read
FINE_READ_MS = 60 * DAY
#: THE ACCOUNTS RATIO'S FEWEST HOURS FOR A REPLAYED CLOSE: Binance serves its last 30 days only, so a close of the past
#: month reads between 7 and 30 days of hours, never its full 30 (said in the measure); fewer, « Accounts ratio » not
#: read
RATIO_MIN_HOURS = 7 * 24
#: DVOL'S READ: Deribit keeps its history, 70 days to the end cover a month of closes and the 720 hours before each
DVOL_READ_MS = 70 * DAY
_S7: dict = {}


def _fine_all(coin: str, end_ms: int) -> dict:
    key = ("fine", coin, end_ms)
    if key not in _S7:
        from openinterests.preorder import map as pmap
        _S7[key] = {iv: candles(coin, iv, end_ms - FINE_READ_MS, end_ms) for iv in pmap.FINE}
    return _S7[key]


def fine_at(coin: str, close_ms: int, end_ms: int) -> dict:
    """THE WORKER'S FINE CANDLES AT THE CLOSE (`Worker.series`' `fine`, `kept_candles.KEEP_OF`): each interval's candles
    closed by it, its kept length; an interval whose candles do not reach the open of the previous session a profile
    reads (`market.profiles.review_session`: the day's from yesterday's open, the week's from last week's Monday, on
    the unit `fine_unit` picks) is said not reachable, the map then says « Profile » not read (never a profile cut
    short, a wrong POC)."""
    from openinterests.market import profiles as pf
    from openinterests.market.kept_candles import KEEP_OF
    from openinterests.preorder import map as pmap
    got, close_s = _fine_all(coin, end_ms), close_ms // 1000
    need: dict = {}
    for per, unit_s in ((pf.DAY_S, pf.DAY_UNIT_S), (7 * pf.DAY_S, pf.WEEK_UNIT_S)):
        iv = pmap.FINE_OF.get(pf.fine_unit(per, unit_s, close_s))
        prev = (pf.per_start(close_s, per) - per) * 1000
        need[iv] = min(need.get(iv, prev), prev)
    out = {}
    for iv, cs in got.items():
        step = STEP[iv]
        if iv in need and (not cs or cs[0]["t"] > need[iv]):
            out[iv] = f"{iv} candles not reachable: Hyperliquid serves its latest 5,000"
        else:
            out[iv] = [k for k in cs if close_ms - KEEP_OF[iv] * step <= k["t"] and k["t"] + step <= close_ms]
    return out


def ratio_at(coin: str, close_ms: int, end_ms: int) -> "dict | None":
    """G13'S KEPT SERIES AT THE CLOSE (`preorder.outside.ratio`, read once to `end_ms` with cached reads, then cut at
    the close as the map cuts it); None where Binance lists no contract (not applicable), no hours when fewer than
    `RATIO_MIN_HOURS` precede the close (not read)."""
    from openinterests.preorder import outside
    key = ("ratio", coin, end_ms)
    if key not in _S7:
        doc = outside.ratio(tempfile.mkdtemp(prefix="fire-rate-ratio-"), coin, end_ms, get=_get)
        if doc is not None and not doc.get("hours"):
            print(f"{coin}: Binance's accounts ratio not read", file=sys.stderr)
        _S7[key] = doc
    doc = _S7[key]
    if doc is None:
        return None
    hours = [h for h in doc.get("hours") or () if int(h[0]) + H <= close_ms]
    return {"hours": hours if len(hours) >= RATIO_MIN_HOURS else []}


def dvol_at(coin: str, close_ms: int, end_ms: int) -> "dict | None":
    """I8'S KEPT SERIES AT THE CLOSE: Deribit's hourly DVOL closes read as `preorder.outside.dvol` reads them (pages
    backwards by `continuation`), `DVOL_READ_MS` to `end_ms`, cached; None for a market with no DVOL."""
    from openinterests.preorder import outside
    cur = outside.DVOL_OF.get(coin)
    if cur is None:
        return None
    key = ("dvol", cur, end_ms)
    if key not in _S7:
        start, end, out = end_ms - DVOL_READ_MS, end_ms, []
        while True:
            doc = _get(f"{outside.DERIBIT}?currency={cur}&start_timestamp={start}&end_timestamp={end}"
                       f"&resolution=3600", prefix="deribit")
            res = (doc or {}).get("result") or {}
            rows = [[int(r[0]) // H * H, str(r[4])] for r in res.get("data") or ()]
            out += [r for r in rows if r[0] + H <= end_ms]
            cont = res.get("continuation")
            if not cont or not rows or int(cont) <= start:
                break
            end = int(cont)
        _S7[key] = sorted({int(t): v for t, v in out}.items())
    return {"hours": [[t, v] for t, v in _S7[key] if t + H <= close_ms]}


def s7_series(coin: str, close_ms: int, cat, end_ms: int) -> dict:
    """WHAT `Worker.series` ADDS FOR A VERSION READING THEM (design 2.8.0): the fine candles (`fine`, S6), Binance's
    accounts ratio (`ratio`), Deribit's DVOL (`dvol`), each only when the version reads it, as of the close. Never
    Hyperliquid's own flow (`hl_flow`): no history of it exists before its collector runs, so D10 and D1 on it are not
    applicable in a replay. `end_ms`: the replay's end, each series read once up to it."""
    out = {}
    if cat.reads("profiles"):
        out["fine"] = fine_at(coin, close_ms, end_ms)
    if cat.reads("ratio"):
        out["ratio"] = ratio_at(coin, close_ms, end_ms)
    if cat.reads("dvol"):
        out["dvol"] = dvol_at(coin, close_ms, end_ms)
    return out


def flows(coin: str, close_ms: int) -> "dict | str":
    """THE FACTS PASS'S FLOWS AT THE CLOSE, recomputed as `markets_facts.facts_of` does on the tiles' three windows:
    Binance USDⓈ-M's share Σ delta ÷ Σ volume (`usdm_rows`), Binance spot's by `spot.flow.window` and its volume. Not
    Coinbase's collected trades, which this Mac does not keep (a limit)."""
    from openinterests.market import binance, markets_facts as mf
    from openinterests.market.closed_hours import HOURS, _hours
    from openinterests.market.spot import flow
    from openinterests.preorder import map as pmap
    row = {m: {} for m in pmap.FLOW_METRICS}
    start = close_ms - 25 * H
    try:
        p1 = mf.usdm_rows(coin, "1h", start, close_ms, get=_get)
    except binance.Unavailable:
        p1 = {}
    pair = binance.facts_spot_symbol(coin)
    try:
        s1 = binance.spot_rows(coin, "1h", start, close_ms, get=_get, pair=pair) if pair else {}
    except binance.Unavailable:
        s1 = {}
    for w in pmap.FLOW_WINDOWS:
        ts = _hours(close_ms, HOURS[w])
        if all(t in p1 for t in ts):
            delta, vol = sum((p1[t][0] for t in ts), D(0)), sum((p1[t][1] for t in ts), D(0))
            row["cvd_perps_volume"][w] = str(vol)
            if vol:
                row["cvd_perps_pct"][w] = str(delta / vol * 100)
        if s1 and all(t in s1 for t in ts):
            row["volume_spot"][w] = str(sum((s1[t][1] for t in ts), D(0)))
            got = flow.window({flow.BINANCE: flow.binance_series(s1)}, ts)
            if not isinstance(got, str):
                row["spot_cvd_volume"][w], row["spot_cvd_source"][w] = str(got["volume"]), got["name"]
                if got["volume"]:
                    row["spot_cvd_pct"][w] = str(got["delta"] / got["volume"] * 100)
    if not any(row.values()):
        return "no Binance flow read"
    return {"row": row, "t_ms": close_ms}


def open_interest(coin: str, close_ms: int) -> "dict | str":
    """BINANCE'S OPEN INTEREST HISTORY, the capture keeping 7 days (design 2.1.0 §9, limits): `openInterestHist`'s 30
    days, read where Binance lists the market (`binance.facts_symbol`)."""
    from openinterests.market import binance, markets_sources
    from openinterests.preorder import map as pmap
    sym = binance.facts_symbol(coin)
    if sym is None:
        return "no Binance contract"
    try:
        rows = markets_sources._oi_rows(sym, close_ms - 26 * H, close_ms, getter=_get)
    except Exception as exc:                            # noqa: BLE001 — not read, said
        return f"Binance {sym} open interest not read ({type(exc).__name__})"
    return pmap.binance_oi(rows, close_ms, sym)


def listing(coin: str, cats: dict) -> dict:
    """As the worker's `Reads.listing`: Binance's contract, a spot venue, Hyperliquid's type."""
    from openinterests.market import binance, capture
    from openinterests.market.spot import live
    return {"perps_market": binance.facts_symbol(coin) is not None,
            "spot_market": binance.facts_spot_symbol(coin) is not None or coin in live.COLLECTED,
            "type": capture.category_of(coin, cats)}


def max_leverage() -> dict:
    out = {}
    for dex in ("", "xyz"):
        got = _cached(f"meta-{dex or 'main'}.json", lambda d=dex: _post({"type": "meta", **({"dex": d} if d else {})}))
        out.update({u["name"]: int(u["maxLeverage"]) for u in got.get("universe") or ()})
    return out


# -- the entries -------------------------------------------------------------------------------------------------------

def entries(kept: Path, address: str) -> list:
    """Each journaled entry as the order it was: `{at, order}`, oldest first."""
    trades = json.loads((kept / f"journal-{address}.json").read_text())["trades"]
    out = []
    for t in trades.values():
        entry = t.get("limit") or t.get("avg_entry")
        if entry in (None, "") or not t.get("qty"):
            continue
        out.append({"at": int(t["at"]), "status": t.get("status"),
                    "order": {"coin": t["coin"], "side": "long" if t["long"] else "short",
                              "type": "limit" if t.get("limit") else "market", "entry": str(entry),
                              "stop": t.get("stop") or None, "target": t.get("target") or None, "size": str(t["qty"]),
                              "leverage": t.get("leverage")}})
    return sorted(out, key=lambda x: x["at"])


def position_at(fills: list, coin: str, at_ms: int, mark) -> "list | None":
    """The position on `coin` just before `at_ms` from the fills, as `assetPositions` gives it; its unrealized result at
    `mark` from the average of the fills that built it."""
    szi, cost = D(0), D(0)
    for x in fills:
        if x["coin"] != coin or int(x["time"]) >= at_ms:
            continue
        q = D(x["sz"]) if x["side"] == "B" else -D(x["sz"])
        start = D(str(x.get("startPosition") or 0))
        if start == 0 or (start > 0) != (start + q > 0) or start + q == 0:
            szi, cost = start + q, (start + q) * D(x["px"])
        elif abs(start + q) > abs(start):
            szi, cost = start + q, cost + q * D(x["px"])
        else:
            szi, cost = start + q, cost * (start + q) / start
    if szi == 0:
        return []
    avg = cost / szi
    return [{"position": {"coin": coin, "szi": str(szi), "entryPx": str(avg), "unrealizedPnl": str((D(mark) - avg) * szi)}}]


# -- the tally, pure -----------------------------------------------------------------------------------------------------

def tally(reviews: list, catalogue) -> dict:
    """`reviews`: `[(facts, selection)]`. Per fact id: applicable, read, fired, shown; the rows' shapes, the flag rows
    per entry (red or amber) and their median; « no new row » counts the tick, nothing shown (every flag already said)
    and the status rows alone."""
    per = {i: Counter() for i in catalogue.ids if i in fx.FACTS}
    shapes, flags_per = Counter(), []
    for facts, sel in reviews:
        shown = {r["id"] for r in sel["rows"]}
        for f in facts:
            c = per[f["id"]]
            c["applicable"] += f["applicable"]
            c["read"] += f["applicable"] and f["read"]
            c["fired"] += f["fired"]
            c["shown"] += f["id"] in shown and f["fired"]
        ids = [r["id"] for r in sel["rows"]]
        flags = sum(1 for r in sel["rows"] if r["colour"] in ("red", "amber"))
        flags_per.append(flags)
        #: THE TICK, ALONE OR WITH C1 UNDER IT (round 29): no flag either way
        shapes["no new row: ✓ Nothing flagged" if ids[:1] == [cm.NOTHING] else
               "no new row: nothing shown (already said)" if not ids else
               "no new row: status rows alone" if not flags else f"{flags} flag(s)"] += 1
        shapes["with « Not read »"] += cm.NOT_READ in ids
    no_new = sum(v for k, v in shapes.items() if k.startswith("no new row"))
    return {"entries": len(reviews), "facts": {i: dict(c) for i, c in per.items()}, "rows": dict(shapes),
            "no_new_row": no_new, "median_flags": statistics.median(flags_per) if flags_per else None}


def table(report: dict) -> str:
    n = report["entries"]

    def pct(k):
        return f"{k} ({k * 100 / n:.0f} %)" if n else "0"
    lines = [f"Entries: {n}", "", "| Fact | Applicable | Read | Fired | Shown |", "|---|---|---|---|---|"]
    for i, c in report["facts"].items():
        lines.append(f"| {i} | {c.get('applicable', 0)} | {c.get('read', 0)} | {pct(c.get('fired', 0))} | "
                     f"{pct(c.get('shown', 0))} |")
    lines += ["", "| Rows | Entries |", "|---|---|"] + [f"| {k} | {v} |" for k, v in sorted(report["rows"].items())]
    lines += ["", f"No new row: {report['no_new_row']} of {n}; median flag rows: {report['median_flags']}"]
    return "\n".join(lines)


# -- the replay ----------------------------------------------------------------------------------------------------------

def run(kept: Path, address: str, version: "str | None" = None, now_ms: "int | None" = None) -> dict:
    from openinterests.preorder import map as pmap
    from openinterests.preorder import worker
    from openinterests.market import capture, interpretation
    cat = cm.load(version)
    #: S7'S READS' END (design 2.8.0): the fine candles and the accounts ratio exist only back from now
    end_ms = (now_ms or int(time.time() * 1000)) // H * H
    es = entries(kept, address)
    fills = sorted(json.loads((kept / f"fills-{address}.json").read_text())["rows"], key=lambda x: int(x["time"]))
    fund = json.loads((kept / f"funding-{address}.json").read_text())["rows"]
    cats = json.loads((kept / f"candles-{address}.json").read_text()).get("categories") or {}
    tops = max_leverage()
    first, last = es[0]["at"] // H * H, es[-1]["at"] // H * H
    series = {}
    for coin in sorted({e["order"]["coin"] for e in es} | {"BTC"}):
        series[coin] = {u: candles(coin, u, first - SPAN[u], last + STEP[u]) for u in ("1h", "4h", "1d")}
    reviews, said, scratch = [], {}, Path(tempfile.mkdtemp(prefix="fire-rate-"))
    for e in es:
        o, close = dict(e["order"]), e["at"] // H * H
        coin = o["coin"]
        lev, top = o.pop("leverage", None), tops.get(coin)
        if lev is not None and top is not None:
            #: THE TICKET'S « Liq. price », as the page's caller gives it (AD-71)
            o["liquidation"] = str(margin.liquidation(D(o["entry"]), int(lev), int(top), short=o["side"] == "short"))
        s = series[coin]
        hours = [k for k in s["1h"] if k["t"] + H <= close]
        daily = [k for k in s["1d"] if k["t"] + DAY <= close]
        cls = interpretation.CLASS_OF.get(capture.category_of(coin, cats))
        m = pmap.build(coin, close, {
            "1h": hours, "4h": s["4h"], "1d": s["1d"],
            "events": worker.own_events(scratch, coin, close, hours, daily),
            "funding": funding(coin, close), "sessions": None if cls is None else cls in interpretation.SESSIONS,
            "btc": None if coin == "BTC" else {"4h": series["BTC"]["4h"], "1d": series["BTC"]["1d"]},
            #: S2 (design 2.1.0): the flows, the open interest and the premium as of the close, the market's listing
            "flow": flows(coin, close), "oi": open_interest(coin, close), "premium": premium(coin, close),
            #: S5 (map version 4): D11's kept hours as of the close
            "flow_hours": flow_hours(coin, close),
            #: S6 AND S7 (design 2.8.0): the fine candles, the accounts ratio and DVOL, for a version reading them
            **s7_series(coin, close, cat, end_ms),
            **listing(coin, cats)})
        #: THE ORDER'S INSTANT (S5: the market hours' facts read it, never the map's close)
        o["at_ms"] = int(e["at"])
        before = [x for x in fills if int(x["time"]) < e["at"]]
        acc = pa.assemble(coin, e["at"], fills=before, funding=[x for x in fund if int(x["time"]) < e["at"]],
                          positions=position_at(fills, coin, e["at"], o["entry"]),
                          record={"trades": [], "profiles": {}}, limits={}, fills_read_ms=e["at"])
        h = hz.read(o.get("target"), o["entry"], (m.get("atr") or {}).get("1d"), None)
        #: D2 AND G4'S PREDICTED PART (v0004 reads it): the hour's paid rate in its place (AD-101)
        live = live_predicted(coin, e["at"]) if cat.reads("predicted_funding") else None
        facts = fx.evaluate(o, m, acc, h, cat, live=live)
        #: THE FLAG ROWS ALREADY SHOWN TODAY ON THIS MARKET (PO-REQ-111), as S1.4's record will keep them
        today = said.setdefault((coin, e["at"] // DAY), [])
        sel = select(facts, cat, side=o["side"], said=today)
        today += [dict(r, side=o["side"]) for r in sel["rows"] if r["colour"] in ("red", "amber")]
        reviews.append((facts, sel))
    report = tally(reviews, cat)
    report.update(address=address, catalogue=cat.version, first_ms=es[0]["at"], last_ms=es[-1]["at"],
                  statuses=dict(Counter(e["status"] for e in es)))
    return report


# -- the book's live sample (design 2.5.0, S5.4, AD-101): Hyperliquid keeps no history of the book --------------------

#: THE NINE WATCHED MARKETS (`scripts/spotting_agreement.py`'s), sampled beside his traded ones
WATCHED = ("BTC", "ETH", "ZEC", "PUMP", "AAVE", "xyz:META", "xyz:MSTR", "xyz:CL", "xyz:XYZ100")
#: THE ROWS OF `CATALOGUE.md` THE BOOK FACTS ARE JUDGED BY (intraday only in S5)
BOOK_ROWS = (("I5", "Stop", "Stop may fill worse", "Stop may fill worse", "{usd} bids for {order}",
              "{usd} asks for {order}"),
             ("D5", "Flow", "Sellers stacked above", "Buyers stacked below", "{x}× the bids", "{x}× the asks"),
             ("T3", "Target", "Wall before target", "Wall before target", "{usd} sell at {price}",
              "{usd} buy at {price}"))


def book_catalogue():
    import copy
    doc = copy.deepcopy(cm.load().doc)
    for i, (fid, family, ll, sl, lr, sr) in enumerate(BOOK_ROWS):
        doc["rows"].append({"id": fid, "family": family, "horizons": ["intraday"], "colour": "amber",
                            "trace_only": False, "order": 900 + i, "left": {"long": ll, "short": sl},
                            "right": {"long": lr, "short": sr}})
    return cm.Catalogue(doc)


def templates(kept: Path, address: str) -> list:
    """HIS ENTRIES AS TEMPLATES (AD-101): each entry's side, its stop and target from the entry in ATR 14 1h at its own
    close, and its size in dollars; an entry without a stop or whose ATR is not read is left out."""
    from openinterests.ideas.indicators import atr_last
    out = []
    for e in entries(kept, address):
        o, close = e["order"], e["at"] // H * H
        if not o.get("stop"):
            continue
        hours = [k for k in candles(o["coin"], "1h", close - 40 * H, close) if k["t"] + H <= close][-30:]
        if len(hours) < 15:
            continue
        a = atr_last(hours)
        entry = D(o["entry"])
        out.append({"side": o["side"], "stop_atr": abs(entry - D(o["stop"])) / a,
                    "target_atr": None if not o.get("target") else abs(D(o["target"]) - entry) / a,
                    "usd": D(o["size"]) * entry, "coin": o["coin"]})
    return out


def _live_atr(coin: str, now_ms: int) -> "D | None":
    from openinterests.ideas.indicators import atr_last
    rows = _post({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1h", "startTime": now_ms - 40 * H,
                                                   "endTime": now_ms}})
    ks = [{"t": int(k["t"]), "o": D(k["o"]), "h": D(k["h"]), "l": D(k["l"]), "c": D(k["c"])} for k in rows or ()]
    ks = [k for k in ks if k["t"] + H <= now_ms][-30:]
    return atr_last(ks) if len(ks) >= 15 else None


def book_sample(kept: Path, address: str, *, wait_s: float = 30.0, rounds: int = 1) -> dict:
    """THE BOOK FACTS ON BOOKS READ NOW (AD-101): on the watched markets and his traded ones, each with every template
    of his entries (his stops and targets in ATR 14 1h multiples, his size in dollars), at the book's mid, intraday;
    two reads `wait_s` apart at each aggregation the templates need (full precision and the coarsest needed), the
    facts judged at the second. Per fact: the orders it applied to, read, fired. No typical order (intraday only)."""
    from openinterests.preorder import book as bk
    cat, tpl = book_catalogue(), templates(kept, address)
    coins = list(dict.fromkeys(list(WATCHED) + sorted({t["coin"] for t in tpl})))
    tally: dict = {f: Counter() for f, *_ in BOOK_ROWS}
    per_coin: dict = {}

    def read_all(c):
        """The coin's book at every aggregation, one after another (a few hundred ms)."""
        out = {}
        for n in bk.SIG_FIGS:
            body = {"type": "l2Book", "coin": c, **({} if n is None else {"nSigFigs": n})}
            got = bk.parse(_post(body), int(time.time() * 1000), n)
            if got is not None:
                out[n] = got
        return out

    for _round in range(rounds):
        now = int(time.time() * 1000)
        atrs = {c: _live_atr(c, now) for c in coins}
        first, second = {}, {}
        for c in coins:
            if atrs[c] is not None:
                first[c] = (time.time(), read_all(c))
        for c, (t0, _r) in first.items():
            #: THE SECOND READ 30 S AFTER THE COIN'S FIRST (T3's older read: 25 to 35 s, AD-98)
            time.sleep(max(0.0, t0 + wait_s - time.time()))
            second[c] = read_all(c)
        for c in second:
            full = second[c].get(None)
            m = None if full is None else bk.mid(full)
            if m is None:
                continue
            mp = {"coin": c, "atr": {"1h": str(atrs[c])}, "inputs": {fx.CANDLES: {"state": "read"}}}
            for t in tpl:
                long = t["side"] == "long"
                stop = m - t["stop_atr"] * atrs[c] if long else m + t["stop_atr"] * atrs[c]
                target = None if t["target_atr"] is None else (
                    m + t["target_atr"] * atrs[c] if long else m - t["target_atr"] * atrs[c])
                o = {"coin": c, "side": t["side"], "type": "limit", "entry": str(m), "stop": str(stop),
                     "target": None if target is None else str(target), "size": str(t["usd"] / m)}
                #: AS THE DESK WOULD HOLD THEM: the refresh's reads at the finest aggregation reaching this order's
                #: needs (`facts.book_needs`) and, in turn, at the finest reaching its stop's zone (I5's), the quote's
                #: full-precision read the newest
                needs = fx.book_needs(o, mp, (hz.INTRADAY, hz.TARGET_NEAR), cat)
                spans = [(D(needs["low"]), D(needs["high"]))]
                if needs.get("stop"):
                    spans.append((D(needs["stop"]["low"]), D(needs["stop"]["high"])))
                ns = [next((k for k in bk.SIG_FIGS if k in second[c]
                            and all(bk.reaches(second[c][k], p) for p in ends)), bk.SIG_FIGS[-1]) for ends in spans]
                reads = [r for r in [second[c].get(None)] + [second[c].get(n) for n in ns] + [first[c][1].get(None)]
                         + [first[c][1].get(n) for n in ns] if r is not None]
                newest = sorted({(r["t_ms"], r["nsig"]): r for r in reads}.values(), key=lambda r: -r["t_ms"])
                o["at_ms"] = newest[0]["t_ms"] + 1
                ctx = fx.Ctx(o, mp, None, (hz.INTRADAY, hz.TARGET_NEAR), cat, {"book": {"reads": newest}})
                for fid, *_ in BOOK_ROWS:
                    f = fx.FACTS[fid](ctx)
                    k = tally[fid]
                    k["orders"] += 1
                    k["applicable"] += f["applicable"]
                    k["read"] += f["applicable"] and f["read"]
                    k["fired"] += f["fired"]
                    pc = per_coin.setdefault(c, {x: Counter() for x, *_ in BOOK_ROWS})[fid]
                    pc["read"] += f["applicable"] and f["read"]
                    pc["fired"] += f["fired"]
    return {"templates": len(tpl), "coins": coins, "rounds": rounds, "wait_s": wait_s,
            "facts": {f: dict(k) for f, k in tally.items()},
            "per_coin": {c: {f: dict(k) for f, k in v.items()} for c, v in per_coin.items()}}


def book_table(report: dict) -> str:
    lines = [f"{report['templates']} templates of his entries on {len(report['coins'])} markets, "
             f"{report['rounds']} round(s), reads {report['wait_s']:.0f} s apart\n",
             "| Fact | Orders | Applicable | Read | Fired | Fired of read |", "|---|---|---|---|---|---|"]
    for fid, k in report["facts"].items():
        share = f"{k.get('fired', 0) * 100 / k['read']:.0f} %" if k.get("read") else "n/a"
        lines.append(f"| {fid} | {k.get('orders', 0)} | {k.get('applicable', 0)} | {k.get('read', 0)} | "
                     f"{k.get('fired', 0)} | {share} |")
    return "\n".join(lines)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--kept", type=Path, default=KEPT)
    p.add_argument("--address", default=None, help="the account whose kept journal is read (default: the only one)")
    p.add_argument("--json", type=Path, default=None)
    p.add_argument("--books", action="store_true", help="the book facts on books read now (S5.4, AD-101)")
    p.add_argument("--rounds", type=int, default=1)
    p.add_argument("--catalogue", default=None, help="a packaged version (default: the one served)")
    p.add_argument("--now-ms", type=int, default=None, help="S7's reads' end (default: now)")
    a = p.parse_args(argv)
    addresses = sorted(x.name[len("journal-"):-len(".json")] for x in a.kept.glob("journal-0x*.json"))
    if a.address:
        addresses = [a.address]
    if a.books:
        for address in addresses:
            report = book_sample(a.kept, address, rounds=a.rounds)
            print(f"## {address[:6]}…{address[-4:]}, the book's live sample\n\n{book_table(report)}\n")
            if a.json:
                a.json.write_text(json.dumps(report, indent=1, default=str))
        return 0
    for address in addresses:
        report = run(a.kept, address, a.catalogue, a.now_ms)
        print(f"## {address[:6]}…{address[-4:]}, catalogue {report['catalogue']}, entries by status "
              f"{report['statuses']}\n")
        print(table(report) + "\n")
        if a.json:
            a.json.write_text(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
