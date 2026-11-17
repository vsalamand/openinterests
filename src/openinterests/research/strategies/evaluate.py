"""THE THREE-STATE EVALUATOR (mandate §5.1): every criterion of a strategy judged on one
instrument at one instant — PASS, FAIL or UNDECIDABLE — with its value, the instant of
its data and its reason. An instrument is selected when every criterion passes;
undecidable never counts as a pass. Every criterion is judged (the preview shows them
all); `first` is the first that did not pass, in the document's order — the one reason
the production detection records, in its own words.

A `Reading` is what was read for one instrument at one instant: its Daily and 4h
candles (or the reason they were not read), the asset context read at the instant,
the open interest of the captures 72 h and 24 h before, and the comparators' changes.
Only candles CLOSED by the instant are used: a forming candle is never read. The
values come from the engine's own functions (`indicators`, `pivot4h`); nothing here
reads a file or the network.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from openinterests.research.momentum_breakout import indicators, pivot4h

from openinterests.market import binance
from . import divergence as dv
from . import levels as lv
from . import registry, short_abc
from . import sweep as sw

D = Decimal
PASS, FAIL, UNDECIDABLE = "pass", "fail", "undecidable"
#: A criterion configured in a draft whose computation is not delivered (Strategy Builder v2
#: mandate §2.4): no verdict, the instrument incomplete — never selected.
NOT_COMPUTED = "not_computed"
#: AN INACTIVE CRITERION (Builder v3 §8.3): its settings kept, never judged, never blocking
OFF = "off"
DAY, H4 = 86_400_000, pivot4h.FOUR_HOURS_MS
NO_STRUCTURE = "no confirmed structure (pivot high, then a higher low, price between)"
RETIRED = "a retired element is not evaluated"


@dataclass(frozen=True)
class Verdict:
    element: str
    state: str
    value: "str | None"
    at_ms: "int | None"
    reason: "str | None"


@dataclass
class Reading:
    coin: str
    signal_candle_ms: int                    # the 4h candle that closed at the instant
    at_ms: int                               # the instant (the asset contexts' read)
    daily: "list | str" = "Daily candles not read"
    four_hours: "list | str" = "4h candles not read"
    ctx: "dict | None" = None                # day_notional, funding, oi_now, mark
    oi_d3: "tuple | None" = None             # (open interest, capture instant)
    oi_d1: "tuple | None" = None
    comparators: "dict | None" = None        # {"BTC": (change_24h, change_7d), …}
    deltas: "dict | None" = None             # {"4h" | "1d": Binance USDⓈ-M net taker delta per candle, or why not read}
    candles: "dict | None" = None            # {"15m" | "1h" | "12h": candles, or why not read}
    #: {"1h" | "4h" | "1d" | "1w": Binance spot (delta base, quote volume $, delta $) per candle, or why not read} (lot C)
    spot: "dict | None" = None
    comparators_4h: "dict | None" = None     # {"BTC": change over the last closed 4h candle, …}
    oi_past: "dict | None" = None            # {"1h" | "4h": (open interest, capture instant) or None}
    funding_24h: "tuple | str | None" = None  # (average hourly funding, captures) or why not
    #: THE JUDGED INSTANT (timeframe mandate §3.1): a version on the clock of its units' closes reads, for each
    #: unit, its last candle closed by it — at 11:00 the 1h of 11:00, the Daily of 00:00 UTC; None, the rule before
    closed_at_ms: "int | None" = None
    comparators_closed: "dict | None" = None  # the comparators' changes from the Daily closed by `closed_at_ms`
    #: THE MARKET'S ROW OF MARKETS' FACTS at the judged pass (`columns.facts`): Data's readings and measures (Trade Ideas
    #: mandate §3); None, not read — their conditions undecidable, never a pass
    markets: "dict | None" = None


def _pct(x) -> str:
    return f"{(D(x) * 100).normalize():f} %"


class _Facts:
    """The values one reading gives, computed once, from closed candles only."""

    def __init__(self, r: Reading, last: bool = False):
        self.r, self.last = r, last
        self._daily = self._four = None
        self._whole = {}
        if last and r.closed_at_ms is None:
            raise ValueError("a version on its units' closes is judged at an instant: closed_at_ms")

    def until(self, before: int) -> int:
        """The instant a unit's candles must have closed by: the judged instant for a version on its units'
        closes (§3.1), else `before`, the rule before."""
        return self.r.closed_at_ms if self.last else before

    def comparators(self) -> dict:
        return (self.r.comparators_closed if self.last else self.r.comparators) or {}

    def daily(self, full: bool = False):
        """(closed Daily candles, the instant their last one closed) or the reason. `full`: every closed candle read,
        for an EMA (§ 3 of the Builder cadrage, R4); otherwise the last `indicators.WINDOW`."""
        if full:
            return self._full("1D")
        if self._daily is None:
            cs = self.r.daily
            if isinstance(cs, str):
                self._daily = cs
            else:
                cs = [k for k in cs if k["t"] + DAY <= self.until(self.r.signal_candle_ms)][-indicators.WINDOW:]
                self._daily = ((cs, cs[-1]["t"] + DAY) if len(cs) >= indicators.MIN_CANDLES
                               else "daily history too short")
        return self._daily

    def _full(self, tf: str):
        """THE WHOLE HISTORY READ OF A UNIT, FOR AN EMA (Builder cadrage 42, § 3, R4 ratified 2026-11-01): the
        standard EMA is seeded by the SMA of the first n closes of everything read — never restarted on the last
        300 candles, whose seed still weighs ≈ 37 % in an EMA 200. The same candles as `candles`, untruncated."""
        if tf not in self._whole:
            self._whole[tf] = self.candles(tf, _cut=False)
        return self._whole[tf]

    def candles(self, tf: str, full: bool = False, _cut: bool = True):
        """(the closed candles of `tf`, the instant their last one closed) or the reason: 1D
        as the Daily judge reads them; 4h closed by the 4h close; 1W the ISO weeks complete
        by then; 15m, 1h and 12h closed by the read instant. `full`: every closed candle read (an EMA's)."""
        if full:
            return self._full(tf)
        if tf == "1D" and _cut:
            return self.daily()
        if tf == "1D":
            cs = self.r.daily
            if isinstance(cs, str):
                return cs
            cs = [k for k in cs if k["t"] + DAY <= self.until(self.r.signal_candle_ms)]
            return (cs, cs[-1]["t"] + DAY) if len(cs) >= indicators.MIN_CANDLES else "daily history too short"
        if tf == "1W":
            got = self.daily()
            if isinstance(got, str):
                return got
            cs = _weeks(self.r.daily if not isinstance(self.r.daily, str) else [], self.until(self.r.signal_candle_ms))
            step = 7 * DAY
        else:
            step = {"15m": 900_000, "1h": 3_600_000, "4h": H4, "12h": 12 * 3_600_000}[tf]
            cs = self.r.four_hours if tf == "4h" else (self.r.candles or {}).get(tf, f"{tf} candles not read")
            if isinstance(cs, str):
                return cs
            end = self.until(self.r.signal_candle_ms + H4 if tf == "4h" else self.r.at_ms)
            cs = [k for k in cs if k["t"] + step <= end]
        if _cut:
            cs = cs[-indicators.WINDOW:]
        return (cs, cs[-1]["t"] + step) if len(cs) >= indicators.MIN_CANDLES else f"{tf} history too short"

    def four(self):
        """(structure facts, the instant the last 4h candle closed) or the reason."""
        if self._four is None:
            cs = self.r.four_hours
            if isinstance(cs, str):
                self._four = cs
            else:
                cs = ([k for k in cs if k["t"] + H4 <= self.r.closed_at_ms] if self.last
                      else [k for k in cs if k["t"] <= self.r.signal_candle_ms])
                try:
                    self._four = (pivot4h.structure_facts(cs), cs[-1]["t"] + H4)
                except (indicators.TooShort, IndexError):
                    self._four = "4h history too short"
        return self._four


def _weeks(daily: list, signal_ms: int) -> list:
    """ISO weeks (Monday 00:00 UTC) of the Daily candles closed by the 4h close, complete only."""
    weeks = {}
    for k in daily:
        if k["t"] + DAY <= signal_ms:
            weeks.setdefault(k["t"] - ((k["t"] // DAY + 3) % 7) * DAY, []).append(k)   # 1 Jan 1970: a Thursday
    return [{"t": t, "o": w[0]["o"], "h": max(k["h"] for k in w), "l": min(k["l"] for k in w), "c": w[-1]["c"],
             "v": sum(k["v"] for k in w)} for t, w in sorted(weeks.items()) if len(w) == 7]


def _compare(value: D, comparison: str, values: list) -> bool:
    v = [D(x) for x in values]
    return {"above": lambda: value > v[0], "below": lambda: value < v[0],
            "at_most": lambda: value <= v[0], "at_least": lambda: value >= v[0],
            "between": lambda: v[0] <= value <= v[1]}[comparison]()


def _daily(f, c, coin, got=None, tf="1D"):
    """The Daily judge — or, given `got`, the same judge on another timeframe's (`tf`) closed candles."""
    got = f.daily() if got is None else got
    if isinstance(got, str):
        return UNDECIDABLE, None, None, got
    cs, at = got
    e, cmp, values = c["element"], c["comparison"], c["values"]
    if e == "daily.close_vs_ema":
        n = int(c["params"]["n"])
        whole = f.candles(tf, full=True)
        cs = whole[0] if not isinstance(whole, str) else cs
        if len(cs) < n:
            return UNDECIDABLE, None, at, f"history too short: EMA {n} needs {n} closed candles, {len(cs)} available"
        ema = indicators.ema_last(cs, n)
        ok = cs[-1]["c"] > ema if cmp == "closes_above" else cs[-1]["c"] < ema
        side = "below" if cmp == "closes_above" else "above"
        return (PASS if ok else FAIL), f"{cs[-1]['c']} vs {ema:.6g}", at, None if ok else f"{side} the {n} EMA"
    if e in ("daily.relative_strength_7d", "daily.relative_strength_24h_7d"):
        mine = (indicators.change(cs, 1), indicators.change(cs, 7))
        theirs = {n: v for n, v in f.comparators().items() if n in indicators.comparators(coin)}
        if not theirs:
            return UNDECIDABLE, None, at, "comparator candle not served"
        both = e.endswith("24h_7d")
        beaten = [n for n, t in theirs.items() if (indicators.beats(mine, t) if both else mine[1] > t[1])]
        ok = bool(beaten)
        return (PASS if ok else FAIL), (" · ".join(beaten) or "none"), at, None if ok else (
            "no outperformance" if both else "no 7-day outperformance")
    if e == "daily.close_above_20d_high":
        n = int(c["params"].get("n", 20))
        if len(cs) < n + 1:
            return UNDECIDABLE, None, at, f"history too short: {n + 1} closed candles needed, {len(cs)} available"
        high = indicators.high_before(cs, n)
        ok = indicators.breakout(cs) if n == 20 else cs[-1]["c"] > high
        return (PASS if ok else FAIL), str(high), at, None if ok else "no breakout"
    if e in ("daily.body", "daily.upper_wick"):
        clean = indicators.cleanliness(cs[-1])
        if clean is None:
            return FAIL, None, at, "breakout not clean"
        value = clean[0] if e == "daily.body" else clean[1]
        ok = _compare(value, cmp, values)
        return (PASS if ok else FAIL), str(value), at, None if ok else "breakout not clean"
    value = {"daily.rsi": lambda: indicators.rsi_last(cs, 14), "daily.adx": lambda: indicators.adx_last(cs, 14),
             "daily.change_24h": lambda: indicators.change(cs, 1),
             "daily.change_7d": lambda: indicators.change(cs, 7)}[e]()
    ok = _compare(value, cmp, values)
    reason = {"daily.rsi": "RSI out of band", "daily.adx": f"ADX ≤ {values[0]}" if values else "ADX",
              "daily.change_24h": "24 h change out of band",
              "daily.change_7d": "7-day change out of band"}[e]
    return (PASS if ok else FAIL), str(value), at, None if ok else reason


def _four_hours(f, c):
    got = f.four()
    if isinstance(got, str):
        return UNDECIDABLE, None, None, got
    facts, at = got
    e = c["element"]
    if e == "4h.structure_abc":
        s = facts["structure"]
        if s is None:
            return FAIL, None, at, NO_STRUCTURE
        return PASS, f"A {s['origin']} · B {s['entry']} · C {s['low']}", at, None
    key, what = ("change_24h", "24 h change") if e == "4h.change_24h" else ("change_7d", "7-day change")
    ok = _compare(facts[key], c["comparison"], c["values"])
    side = "above" if c["comparison"] == "at_most" else "below"
    return (PASS if ok else FAIL), str(facts[key]), at, None if ok else f"{what} {side} {_pct(c['values'][0])}"


def _level(r: Reading, c, candle: str = "4H", f: "_Facts | None" = None):
    """A candle's close against a level of the matrix (mandate §5.2), from closed candles only;
    a crossing judges each of the last two closes against the level as it stood then. The
    4H close is the engine's; a 1H close is the last closed by the read, a 1D close the last
    closed by the 4h close, the matrix taken from the candles closed by then."""
    step = {"4H": H4, "1H": 3_600_000, "1D": DAY}[candle]
    src = r.four_hours if candle == "4H" else r.daily if candle == "1D" else (r.candles or {}).get("1h", "1h candles not read")
    if isinstance(src, str):
        return UNDECIDABLE, None, None, src
    daily = [] if isinstance(r.daily, str) else r.daily
    end = (f or _Facts(r)).until(r.at_ms if candle == "1H" else r.signal_candle_ms + H4)
    closes = [k for k in src if k["t"] + step <= end]
    if not closes:
        return UNDECIDABLE, None, None, f"no closed {candle} candle"
    close_ms = end if candle == "4H" and not (f and f.last) else closes[-1]["t"] + step
    four = [] if isinstance(r.four_hours, str) else r.four_hours       # the matrix keeps those closed by its instant
    tf, el, cmp = c["params"]["timeframe"], c["params"]["element"], c["comparison"]
    name = f"{tf} · {lv.NAMES[el]}"
    now = lv.matrix(daily, four, at_ms=close_ms)[tf][el]
    if cmp.startswith("crossed"):
        level = (lv.matrix(daily, four, at_ms=close_ms - step)[tf][el], now)
    else:
        level = now
    got = lv.compare(level, [k["c"] for k in closes], cmp, (c["values"] or [None])[0])
    if got is None:
        return UNDECIDABLE, None, close_ms, now.get("reason") or f"{name} not known"
    value = f"{closes[-1]['c']} vs {now['value']}"
    said = {"4H": "4h", "1H": "1h", "1D": "Daily"}[candle]
    return (PASS if got else FAIL), value, close_ms, None if got else f"{said} close not {_how(cmp, c['values'])} {name}"


def _sweep_candles(r: Reading, candle: str, f: "_Facts | None" = None) -> "list | str":
    """The closed candles a key-level condition reads: 4H and Daily closed by the 4h close, 1H by the read."""
    step = sw.STEP[candle]
    src = r.four_hours if candle == "4H" else r.daily if candle == "1D" else (r.candles or {}).get("1h", "1h candles not read")
    if isinstance(src, str):
        return src
    end = (f or _Facts(r)).until(r.at_ms if candle == "1H" else r.signal_candle_ms + H4)
    return [k for k in src if k["t"] + step <= end]


def _sweep_judged(r: Reading, c: dict, f: "_Facts | None" = None) -> dict:
    candle = c["params"]["candle"]
    cs = _sweep_candles(r, candle, f)
    if isinstance(cs, str):
        return {"state": UNDECIDABLE, "reason": cs, "anchor": None}
    return sw.judge(c, cs, daily=[] if isinstance(r.daily, str) else r.daily,
                    four=[] if isinstance(r.four_hours, str) else r.four_hours, candle=candle)


def _sweep(r: Reading, c: dict, f: "_Facts | None" = None):
    """A SWEEP OF A KEY LEVEL (the swing failure's block, `sweep`): dated at the close the level is read at."""
    got = _sweep_judged(r, c, f)
    candle = c["params"]["candle"]
    cs = _sweep_candles(r, candle, f)
    at = None if isinstance(cs, str) or not cs else (cs[-1]["t"] + sw.STEP[candle] if candle == "1H" or (f and f.last)
                                                     else r.signal_candle_ms + H4)
    return got["state"], got.get("value"), at, got["reason"]


def _pivot_close(r: Reading, c, f: "_Facts | None" = None):
    """A CLOSE BEYOND THE LAST CONFIRMED SWING PIVOT (M3, revision 4): the last closed candle of its unit against the
    last pivot of its side confirmed before it opened (`sweep.last_pivot`)."""
    p, candle = c["params"], c["params"]["candle"]
    cs = _sweep_candles(r, candle, f)
    if isinstance(cs, str) or not cs:
        return UNDECIDABLE, None, None, cs or f"no closed {candle} candle"
    at, said = cs[-1]["t"] + sw.STEP[candle], sw.SAID[candle]
    got = sw.last_pivot(cs, int(p["strength"]), p["side"], len(cs) - 1)
    if got is None:
        return FAIL, None, at, f"no confirmed swing {p['side']} before the last {said} close"
    above = c["comparison"] == "closes_above"
    ok = sw._beyond(cs[-1]["c"], got[0], above)
    return (PASS if ok else FAIL), f"{cs[-1]['c']} vs {got[0]}", at, \
        None if ok else f"{said} close not {'above' if above else 'below'} the swing {p['side']} {got[0]}"


def sweep_anchor(doc: dict, r: Reading) -> "dict | None":
    """The rejection candle of the strategy's first active sweep that passes — the signal's identity
    and the wick a signal-candle stop stays beyond — or None."""
    f = facts(doc, r)
    for c in doc["selection"]["criteria"]:
        if c.get("enabled") is not False and sw.is_sweep(c):
            got = _sweep_judged(r, c, f)
            if got["state"] == PASS:
                return got["anchor"]
    return None


def _how(cmp: str, values: list) -> str:
    return {"closes_above": "above", "closes_below": "below", "crossed_up": "crossing up",
            "crossed_down": "crossing down"}.get(cmp) or f"within {values[0]} % of"


def _context(r: Reading, c):
    if r.ctx is None:
        return UNDECIDABLE, None, None, "Hyperliquid context unreadable"
    e, at = c["element"], r.at_ms
    if e == "ctx.funding":
        f = r.ctx.get("funding")
        if f is None:
            return UNDECIDABLE, None, at, "funding unknown"
        f = D(f)
        ok = _compare(f, c["comparison"], c["values"])
        #: the reason follows the comparison; « below » keeps the engine's words
        reason = None if ok else ("funding below threshold" if c["comparison"] == "above" else
                                  "funding extreme" if f >= pivot4h.FUNDING_EXTREME else "funding above threshold")
        return (PASS if ok else FAIL), str(f), at, reason
    past = r.oi_d3 if e == "ctx.oi_vs_72h" else r.oi_d1
    if past is None:                         # judged first, as the engine does
        return UNDECIDABLE, None, at, "Hyperliquid open-interest history missing"
    if r.ctx.get("oi_now") is None:
        return UNDECIDABLE, None, at, "open interest not read"
    return _oi(D(r.ctx["oi_now"]), D(past[0]), c, past[1], None)


def _oi(now, before, c, at, w):
    """Open interest now against before: its direction, or its change by magnitude (Builder v3
    §1: « at least +5 % », as a ratio of the capture before)."""
    cmp = c["comparison"]
    if cmp in ("rising", "falling"):
        ok = now > before if cmp == "rising" else now < before
        why = f"open interest not {cmp}" + (f" over {w}" if w else "")
    else:
        ok = before > 0 and _compare(now / before - 1, cmp, c["values"])
        why = "open interest change out of band" + (f" over {w}" if w else "")
    return (PASS if ok else FAIL), f"{now} vs {before}", at, None if ok else why


def _q(x) -> str:
    return f"{D(x).quantize(D('0.1')):f}"


#: A divergence's timeframe → (its candle, the Binance USDⓈ-M interval of its deltas).
DIVERGENCE_TF = {"1h": (3_600_000, "1h"), "4h": (H4, "4h"), "Daily": (DAY, "1d"),
                 #: THE WEEKLY (Builder v3 §8.5): ISO weeks from Monday, built from the Daily
                 #: candles closed by the 4h close; Binance's 1w klines start on Monday too
                 "Weekly": (7 * DAY, "1w")}


def divergence_events(r: Reading, c: dict, f: "_Facts | None" = None) -> "tuple | str":
    """(closed candles, the divergences of the criterion's side, their alerts), or why not."""
    p = c["params"]
    step, key = DIVERGENCE_TF[p["timeframe"]]
    cs = r.four_hours if p["timeframe"] == "4h" else r.daily if p["timeframe"] in ("Daily", "Weekly") else (
        (r.candles or {}).get("1h", "1h candles not read"))
    if isinstance(cs, str):
        return cs
    f = f or _Facts(r)
    if p["timeframe"] == "Weekly":
        cs = _weeks(cs, f.until(r.signal_candle_ms + H4))
    end = f.until(r.at_ms if p["timeframe"] == "1h" else r.signal_candle_ms + H4)   # 1h: closed by the read
    cs = [k for k in cs if k["t"] + step <= end]
    n, src = int(p["pivot"]), (r.deltas or {}).get(key)
    #: SPOT FOR A NEW VERSION (Builder cadrage 42, § 7, lot C): its CVD Binance spot's; absent, a saved one's USDⓈ-M
    if p.get("cvd") == "spot":
        src = (r.spot or {}).get(key, f"{binance.SPOT_NAME} not read")
        src = {t: v[0] for t, v in src.items()} if isinstance(src, dict) else src
    #: NO 60-CANDLE BOUND FOR A NEW VERSION (R3): « none » pairs pivots however far; absent, a saved one's 60
    k = None if p.get("bound") == "none" else 60
    events = [e for e in dv.divergences(cs, deltas=src if isinstance(src, dict) else None,
                                        combine=p["indicator"], n=n, k=k) if e["side"] == c["comparison"]]
    if isinstance(src, str):                           # the source was not read: said by its reason
        for e in events:
            if e["cvd"][1] == UNDECIDABLE:
                e["cvd"] = (None, UNDECIDABLE, src)
    return cs, events, dv.alerts(cs, events, n=n)


def source_name(coin: str, spot: bool = False) -> str:
    """« Binance spot TAOUSDT » for a divergence on spot, « Binance USDⓈ-M TAOUSDT » for one saved before."""
    return (binance.spot_name(coin) or binance.SPOT_NAME) if spot else (binance.name(coin) or binance.NAME)


#: THE SPOT CONTEXT (Builder cadrage 42, § 7, lot C): read on Binance spot's closed 1h candles — the hours of the window
SPOT_METRICS = ("m.spot_volume_change", "m.spot_cvd")
SPOT_HOURS = {"1h": 1, "4h": 4, "12h": 12, "24h": 24}


def _spot(r: Reading, c: dict, w: str):
    """Spot volume change: the quote volume of the window's hours against the window before; Spot CVD: Σ (taker buy −
    taker sell) in dollars over the window's hours (the trade page's « CVD 24h », Binance spot). Every hour of the
    window(s) closed and served, else undecidable with its reason — an incomplete window is never summed."""
    rows = (r.spot or {}).get("1h", f"{binance.SPOT_NAME} not read")
    if isinstance(rows, str):
        return UNDECIDABLE, None, None, rows
    n, hour = SPOT_HOURS[w], 3_600_000
    end = (r.closed_at_ms or r.at_ms) // hour * hour
    span = 2 * n if c["element"] == "m.spot_volume_change" else n
    want = [end - (i + 1) * hour for i in range(span)][::-1]
    gone = [t for t in want if t not in rows]
    if gone:
        return UNDECIDABLE, None, end, f"{binance.spot_name(r.coin)} kline missing for the hour of {_utc(gone[0])}"
    if c["element"] == "m.spot_cvd":
        value = sum((rows[t][2] for t in want), D(0))
        what = "spot CVD"
    else:
        before, now = sum((rows[t][1] for t in want[:n]), D(0)), sum((rows[t][1] for t in want[n:]), D(0))
        if not before:
            return UNDECIDABLE, None, end, "no spot volume in the window before"
        value, what = now / before - 1, "spot volume change"
    ok = _compare(value, c["comparison"], c["values"])
    return (PASS if ok else FAIL), str(value), end, None if ok else f"{w} {what} out of band"


def describe(e: dict, coin: str, indicator: str, spot: bool = False) -> str:
    """« 309.44 → 309.99 · RSI 50.3 → 41.0 · Binance USDⓈ-M TAOUSDT −10619 »."""
    out = f"{e['first'][1]} → {e['second'][1]}"
    if indicator != "cvd":
        ra, rb = e["rsi"][:2]
        out += f" · RSI {_q(ra)} → {_q(rb)}" if ra is not None and rb is not None else " · RSI unknown"
    if indicator != "rsi":
        net = e["cvd"][0]
        out += f" · {source_name(coin, spot)} " + (
            f"{'+' if net > 0 else '−' if net < 0 else ''}{abs(net).quantize(D(1)):f}" if net is not None else "unknown")
    return out


def _divergence(r: Reading, c: dict, f: "_Facts | None" = None):
    got = divergence_events(r, c, f)
    if isinstance(got, str):
        return UNDECIDABLE, None, None, got
    cs, events, alerts = got
    if not cs:
        return UNDECIDABLE, None, None, "no closed candle"
    step = DIVERGENCE_TF[c["params"]["timeframe"]][0]
    #: the 4h and Daily verdicts are dated at the 4h close, a 1h one at its own last close
    close_ms = cs[-1]["t"] + step if c["params"]["timeframe"] == "1h" or (f and f.last) else r.signal_candle_ms + H4
    side, how, spot = c["comparison"], c["params"]["indicator"], c["params"].get("cvd") == "spot"
    live = [a for a in alerts if a["ended_ms"] is None]
    if live:
        last = max((e for e in events if e["state"] == PASS), key=lambda e: e["confirmed_ms"])
        return PASS, describe(last, r.coin, how, spot), close_ms, None
    recent = [e for e in events if e["state"] == UNDECIDABLE and e["confirmed_ms"] > close_ms - 12 * step]
    if recent:
        e = recent[-1]
        why = e["cvd"][2] if e["cvd"][1] == UNDECIDABLE else "RSI unknown"
        if isinstance(why, int):
            why = f"{source_name(r.coin, spot)} kline missing for the candle of {_utc(why)}"
        return UNDECIDABLE, describe(e, r.coin, how, spot), close_ms, why
    return FAIL, None, close_ms, f"no live {side} divergence"


def _utc(ms: int) -> str:
    from datetime import datetime, timezone
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%-d %b %H:%M UTC")


def short_structure(r: Reading, f: "_Facts | None" = None) -> "dict | str":
    """The short A′–B′–C′ on the reading's 4h candles closed by its 4h close — the candles the
    long's structure reads — or why there is none."""
    got = _short_candles(r, f)
    return got if isinstance(got, str) else short_abc.structure(got)


def _short_candles(r: Reading, f: "_Facts | None" = None) -> "list | str":
    cs = r.four_hours
    if isinstance(cs, str):
        return cs
    cs = ([k for k in cs if k["t"] + H4 <= r.closed_at_ms] if f and f.last
          else [k for k in cs if k["t"] <= r.signal_candle_ms])
    return cs if len(cs) >= pivot4h.BACK_7D + 1 else "4h history too short"


def _short_structure(r: Reading, f: "_Facts | None" = None):
    cs = _short_candles(r, f)
    if isinstance(cs, str):                              # unknown is never a fail
        return UNDECIDABLE, None, None, cs
    s, at = short_abc.structure(cs), (cs[-1]["t"] + H4 if f and f.last else r.signal_candle_ms + H4)
    if isinstance(s, str):
        return FAIL, None, at, s
    return PASS, f"A′ {s['origin']} · B′ {s['entry']} · C′ {s['low']}", at, None


STEP = {"1h": 3_600_000, "4h": H4, "1D": DAY}


def structure_on(f: "_Facts", w: str, short: bool = False) -> "tuple":
    """(the structure on the unit `w` — A–B–C, or a short's A′–B′–C′ in the long's slots — or why none, the instant
    of the last candle read) on the candles closed by the judged instant, or (why not read, None)."""
    got = f.candles(w)
    if isinstance(got, str):
        return got, None
    cs, at = got
    if short:
        return short_abc.structure(cs, step=STEP[w]), at
    return pivot4h.structure(cs, step=STEP[w]) or NO_STRUCTURE, at


def _structure(f, w, short):
    """THE A–B–C ON ITS UNIT (timeframe mandate §6) for a version on its units' closes: the rule of the 4h one,
    on the unit's closed candles."""
    s, at = structure_on(f, w, short)
    if at is None:
        return UNDECIDABLE, None, None, s
    if isinstance(s, str):
        return FAIL, None, at, s
    p = "′" if short else ""
    return PASS, f"A{p} {s['origin']} · B{p} {s['entry']} · C{p} {s['low']}", at, None


def _generic(f, c, r):
    """A builder criterion: its engine judge when it has the same definition, its value when
    the engine already reads it, otherwise no verdict."""
    st = registry.status(c, f.last)
    if st != registry.COMPUTED:
        return NOT_COMPUTED, None, None, ("a signal to define" if st == registry.SIGNAL else "not computed yet")
    e, w = c["element"], registry.window(c)
    if e in ("m.structure_abc", "m.structure_abc_short") and f.last:
        return _structure(f, w, short=e == "m.structure_abc_short")
    if e in ("m.reading", "m.data", "m.level"):
        return _data(r, c)
    if e == "level.condition" and sw.is_sweep(c):
        return _sweep(r, c, f)
    if e == "level.condition" and sw.kind(c) == "pivot":
        return _pivot_close(r, c, f)
    if e == "level.condition" and sw.kind(c) == "b":
        #: B IS THE CONFIGURATION'S (M3, revision 4): judged at the Entry, where its structure is known
        return UNDECIDABLE, None, None, "B is read at the Entry of its structure"
    if e == "level.condition" and sw.kind(c) == "key":
        #: THE AUTOMATIC KEY LEVEL (2026-10-27): chosen at the Entry, by its crossing — never read again apart
        return UNDECIDABLE, None, None, "a key level is read at the Entry"
    if e == "m.structure_abc_short":                    # the short A′–B′–C′, on the 4h candles the long reads
        return _short_structure(r, f)
    if e in registry.CANDLE_KINDS and w in registry.CANDLE_WINDOWS:
        return _daily(f, {"element": registry.CANDLE_KINDS[e], "comparison": c["comparison"], "values": c["values"],
                          "params": {"n": c["params"].get("n", "20" if e == "m.breakout_high" else "14")}},
                      r.coin, f.candles(w), tf=w)
    if e == "m.relative_strength" and c["comparison"] == "underperforms":   # the mirror of beating, lot 11
        got = f.candles("4h") if w == "4h" else f.daily()
        if isinstance(got, str):
            return UNDECIDABLE, None, None, got
        cs, at = got
        if w == "4h":
            mine, theirs = indicators.change(cs, 1), dict(r.comparators_4h or {})
        else:
            back, k = (1, 0) if w == "24h" else (7, 1)
            mine, theirs = indicators.change(cs, back), {n: v[k] for n, v in f.comparators().items()}
        theirs = {n: v for n, v in theirs.items() if n in indicators.comparators(r.coin)}
        if not theirs:
            return UNDECIDABLE, None, at, "comparator candle not served"
        trailed = [n for n, v in theirs.items() if mine < v]
        return (PASS if trailed else FAIL), (" · ".join(trailed) or "none"), at, None if trailed else f"no {w} underperformance"
    if e == "m.ema_vs_ema":                             # a fast EMA against a slow one, each on the whole history read
        got = f.candles(w, full=True)
        if isinstance(got, str):
            return UNDECIDABLE, None, None, got
        cs, at = got
        fast, slow = int(c["params"]["fast"]), int(c["params"]["slow"])
        for n in (fast, slow):
            if len(cs) < n:
                return UNDECIDABLE, None, at, f"history too short: EMA {n} needs {n} closed candles, {len(cs)} available"
        a, b = indicators.ema_last(cs, fast), indicators.ema_last(cs, slow)
        ok = a > b if c["comparison"] == "fast_above" else a < b
        return ((PASS if ok else FAIL), f"EMA {fast} {a:.6g} vs EMA {slow} {b:.6g}", at,
                None if ok else f"EMA {fast} {'below' if c['comparison'] == 'fast_above' else 'above'} EMA {slow}")
    if e == "m.breakdown_low":                          # the close below the low of the N candles before
        got = f.candles(w)
        if isinstance(got, str):
            return UNDECIDABLE, None, None, got
        cs, at = got
        n = int(c["params"].get("n", "20"))
        if len(cs) < n + 1:
            return UNDECIDABLE, None, at, f"history too short: {n + 1} closed candles needed, {len(cs)} available"
        low = min(k["l"] for k in cs[-1 - n:-1])
        ok = cs[-1]["c"] < low
        return (PASS if ok else FAIL), str(low), at, None if ok else "no breakdown"
    if e == "m.range_width":                            # the base: the N candles before the signal candle
        got = f.candles(w)
        if isinstance(got, str):
            return UNDECIDABLE, None, None, got
        cs, at = got
        n = int(c["params"]["n"])
        if len(cs) < n + 1:
            return UNDECIDABLE, None, at, f"history too short: {n + 1} closed candles needed, {len(cs)} available"
        base = cs[-1 - n:-1]                            # the signal candle (the last closed) never widens it
        value = (max(k["h"] for k in base) - min(k["l"] for k in base)) / base[-1]["c"]
        ok = _compare(value, c["comparison"], c["values"])
        return (PASS if ok else FAIL), str(value), at, None if ok else f"{w} range width out of band"
    if e in SPOT_METRICS:
        return _spot(r, c, w)
    if (e, w) in registry.WINDOW_SOURCE:
        tf, n = registry.WINDOW_SOURCE[(e, w)]
        got = f.candles(tf)
        if isinstance(got, str):
            return UNDECIDABLE, None, None, got
        cs, at = got
        if len(cs) < 2 * n + 1:
            return UNDECIDABLE, None, at, f"{tf} history too short"
        vol = lambda ks: sum((k["v"] * k["c"] for k in ks), D(0))      # noqa: E731
        value = (cs[-1]["c"] / cs[-1 - n]["c"] - 1 if e == "m.change" else vol(cs[-n:]) if e == "m.volume"
                 else (vol(cs[-n:]) / vol(cs[-2 * n:-n]) - 1 if vol(cs[-2 * n:-n]) else None))
        if value is None:
            return UNDECIDABLE, None, at, "no volume in the window before"
        ok = _compare(value, c["comparison"], c["values"])
        what = {"m.change": "price change", "m.volume": "volume", "m.volume_change": "volume change"}[e]
        return (PASS if ok else FAIL), str(value), at, None if ok else f"{w} {what} out of band"
    if e == "level.condition" and w in ("1H", "1D"):
        p = c["params"]
        return _level(r, {"comparison": c["comparison"], "values": c["values"],
                          "params": {"timeframe": p["period"], "element": p["level"]}}, candle=w, f=f)
    if e == "m.oi_change" and w in ("1h", "4h"):
        past = (r.oi_past or {}).get(w)
        if past is None:
            return UNDECIDABLE, None, r.at_ms, f"no capture {w} before"
        if r.ctx is None or r.ctx.get("oi_now") is None:
            return UNDECIDABLE, None, r.at_ms, "open interest not read"
        return _oi(D(r.ctx["oi_now"]), D(past[0]), c, past[1], w)
    if e == "m.funding" and w == "24h avg":
        got = r.funding_24h
        if not isinstance(got, tuple):
            return UNDECIDABLE, None, r.at_ms, got or "funding average not read"
        ok = _compare(got[0], c["comparison"], c["values"])
        return (PASS if ok else FAIL), str(got[0]), r.at_ms, None if ok else "24 h average funding out of band"
    if e == "m.relative_strength" and w in ("24h", "4h"):
        if w == "24h":
            got = f.daily()
            if isinstance(got, str):
                return UNDECIDABLE, None, None, got
            cs, at = got
            mine, theirs = indicators.change(cs, 1), {k: v[0] for k, v in f.comparators().items()}
        else:
            got = f.candles("4h")
            if isinstance(got, str):
                return UNDECIDABLE, None, None, got
            cs, at = got
            mine, theirs = indicators.change(cs, 1), dict(r.comparators_4h or {})
        theirs = {k: v for k, v in theirs.items() if k in indicators.comparators(r.coin)}
        if not theirs:
            return UNDECIDABLE, None, at, "comparator candle not served"
        beaten = [k for k, v in theirs.items() if mine > v]
        return (PASS if beaten else FAIL), (" · ".join(beaten) or "none"), at, None if beaten else f"no {w} outperformance"
    alias = registry.ALIASES.get((e, w))
    if alias is not None:
        v = judge({"element": alias[0], "comparison": c["comparison"], "values": c["values"],
                   "params": alias[1](c["params"])}, r, f)
        return v.state, v.value, v.at_ms, v.reason
    if e == "m.volume":
        if r.ctx is None:
            return UNDECIDABLE, None, None, "Hyperliquid context unreadable"
        ntl = D(r.ctx["day_notional"])
        ok = _compare(ntl, c["comparison"], c["values"])
        return (PASS if ok else FAIL), str(ntl), r.at_ms, None if ok else "24 h volume out of band"
    got = f.four()                                       # m.change over 24h or 7d, from 4h closes
    if isinstance(got, str):
        return UNDECIDABLE, None, None, got
    facts, at = got
    value = facts["change_24h" if w == "24h" else "change_7d"]
    ok = _compare(D(str(value)), c["comparison"], c["values"])
    what, cmp = ("24 h change" if w == "24h" else "7-day change"), c["comparison"]
    said = f"{what} out of band" if cmp == "between" else f"{what} {'above' if cmp == 'at_most' else 'below'} {_pct(c['values'][0])}"
    return (PASS if ok else FAIL), str(value), at, None if ok else said            # the engine's words


def _data(r: Reading, c: dict):
    """A READING OR A MEASURE OF DATA (Trade Ideas mandate §3), on the market's row of Markets' facts: the reading by its
    one definition (`readings.judge`), the measure by its column's value against the criterion's — the column's unit;
    a value not read is undecidable, never a pass."""
    from openinterests.research.momentum_breakout import columns, metrics, readings
    p = c["params"]
    if r.markets is None:
        return UNDECIDABLE, None, None, "Markets' facts not read"
    if c["element"] == "m.reading":
        got = readings.judge(r.markets, p["reading"], p["window"])
        if got == "unknown":
            return UNDECIDABLE, None, None, f"{p['reading']} · {p['window']} not read"
        return (PASS if got == "in" else FAIL), p["reading"], r.at_ms, None
    if c["element"] == "m.level":
        x = readings.level_gap(r.markets, p["level"])
        if x is None:
            return UNDECIDABLE, None, None, f"price vs {p['level']} not read"
        return (PASS if columns.holds(x, c["comparison"], c["values"]) else FAIL), str(x), r.at_ms, None
    x = readings.measure(r.markets, p["metric"], p["window"])
    name = metrics.REGISTRY[p["metric"]]["name"]
    if x is None:
        return UNDECIDABLE, None, None, f"{name} · {p['window']} not read"
    return (PASS if columns.holds(x, c["comparison"], c["values"]) else FAIL), str(x), r.at_ms, None


def judge(c: dict, r: Reading, facts: "_Facts | None" = None) -> Verdict:
    f = facts or _Facts(r)
    e = c["element"]
    if registry.generic(e):
        return Verdict(e, *_generic(f, c, r))
    if e.startswith("retired."):
        out = (UNDECIDABLE, None, None, RETIRED)
    elif e.startswith("daily."):
        out = _daily(f, c, r.coin)
    elif e.startswith("4h."):
        out = _four_hours(f, c)
    elif e == "level.key":
        out = _level(r, c, f=f)
    elif e == "divergence":
        out = _divergence(r, c, f)
    else:
        out = _context(r, c)
    return Verdict(e, *out)


def _role(c: dict, v: Verdict) -> Verdict:
    """AN ABSTENTION MET (lot 6a): the verdict unchanged — it fails, so it blocks — its reason saying the strategy
    abstains and why (« abstains · ADX D ≥ 25 »). Every other verdict, an undecidable abstention's included, as is."""
    if c.get("role") != "abstain" or v.state != FAIL:
        return v
    from .trade_top import abstains_when
    return Verdict(v.element, v.state, v.value, v.at_ms, f"abstains · {abstains_when(c)}")


STRENGTH = ("daily.relative_strength_7d", "daily.relative_strength_24h_7d")


def relative_gaps(r: Reading, c: dict, last: bool = False) -> "dict | None":
    """THE 7-DAY GAPS TO THE COMPARATORS, in points (Vincent, 2026-10-14): `{"BTC": "+12.3", "ETH": "+8.1"}` — the
    instrument's 7-day change minus each comparator's, × 100, from the same closed Daily candles and comparators the
    judge reads (`_daily`); None when they are not read. Shown beside the verdict, never judged."""
    if c.get("element") not in STRENGTH:
        return None
    f = _Facts(r, last)
    got = f.daily()
    if isinstance(got, str):
        return None
    cs, _at = got
    try:
        mine = indicators.change(cs, 7)
    except Exception:                                   # noqa: BLE001 — too short: no gap
        return None
    theirs = {n: v for n, v in f.comparators().items() if n in indicators.comparators(r.coin)}
    return {n: f"{((mine - t[1]) * 100).quantize(D('0.1')):+f}" for n, t in theirs.items()} or None


def facts(doc: dict, r: Reading) -> _Facts:
    """The facts of `r` as the version `doc` reads them: each unit's last candle closed at the judged instant for a
    version on its units' closes (§3.1), the rule before for every other."""
    from .document import last_closed
    return _Facts(r, last_closed(doc))


def evaluate(doc: dict, r: Reading) -> dict:
    """{"universe": Verdict, "verdicts": [Verdict…], "selected": bool, "first": Verdict | None}."""
    floor = D(doc["selection"]["universe"]["notional_24h_floor"])
    allow = doc["selection"]["universe"].get("allow")
    if allow is not None and r.coin not in allow:
        uni = Verdict("universe", FAIL, None, r.at_ms, "not in the strategy's list of markets")
    elif r.ctx is None:
        uni = Verdict("universe", UNDECIDABLE, None, None, "Hyperliquid context unreadable")
    else:
        ntl = D(r.ctx["day_notional"])
        ok = ntl > floor
        uni = Verdict("universe", PASS if ok else FAIL, str(ntl), r.at_ms,
                      None if ok else f"24 h volume ≤ ${(floor / 1_000_000).normalize():f} M")
    f = facts(doc, r)
    verdicts = [Verdict(c["element"], OFF, None, None, "inactive: its settings kept, not judged")
                if c.get("enabled") is False else _role(c, judge(c, r, f)) for c in doc["selection"]["criteria"]]
    first = next((v for v in [uni, *verdicts] if v.state not in (PASS, OFF)), None)
    return {"universe": uni, "verdicts": verdicts, "selected": first is None, "first": first}
