"""MARKETS' HOURLY FACTS PASS — manual trade process mandate §1.5 and lot 3 (revision 6, §0quinquies.1, .11, .12): for
every market of the latest capture, each Context metric Markets offers, at each of its windows, valued by THE BUILDER'S
OWN FUNCTIONS (`evaluate.judge` on a `Reading`, as the engine and the preview read one) — never a definition of its own;
Volatility the one exception, no Builder element: the order size's own function (`VOLATILITY`).
Written to `markets-facts.json` under the root as the pass goes, each market with its own time, the markets
never valued and the oldest first (`run`); the minute's render and the desk read it.

What it reads (measured, A5 — `openinterests-reviews/43-manual-trade-process/A5-MEASURE.md`): Hyperliquid's closed 1h,
4h and 12h candles of each market, kept per market and interval (`KEEP`) and read again from their last candle only once
it has closed — one request each, about 20 of the shared quota's weight —; its Daily candles from the engine's own
cache (`daily_cache`); Binance's spot candles (the spot CVD and volume) and USDⓈ-M candles (the perps' CVD), one request
per interval — its delta and its volume, the perps CVD's share of volume (metrics mandate §1.2). Paced by the shared
pacer, below the engine (never its priority). Volume × (metrics mandate §1.3) is computed from the candles already kept,
nothing more read. A value not read is absent, its reason kept: never zero, never guessed."""
from __future__ import annotations

import dataclasses
import gzip
import json
import os
from decimal import Decimal as D
from pathlib import Path

from openinterests.market import candles as cd
from openinterests.ideas import indicators

from . import binance
from openinterests.market.closed_hours import (DAY, HOURS, USUAL_DAYS, USUAL_MIN, VOLUME_X, WEEK_BLOCKS, WEEK_MIN,  # noqa: F401
                           _hours, _median, _weekend, price_change, volume_x, volume_x_week)
from openinterests.ideas.strategies import evaluate as ev
from openinterests.market.kept_candles import (  # noqa: F401 — moved there, re-exported
    CACHE, COMPOSED, KEEP, KEEP_OF, REFRESH_MS, TAIL_CANDLES, _load, _path, _save, composing, hour_usd, keep, kept,
    volume_x_kept)

FILE = "markets-facts.json"
#: THE DAILY HISTORY THE LEVELS READ (§5.5): 200 weeks for EMA 200 · 1W — reached market by market at its weekly
#: renewal (`RENEW_PER_PASS`), never read again all at once; the 800 days of before otherwise
LONG_DAYS, DAYS = 1_500, 800
RENEW_PER_PASS = 3
H = 3_600_000
#: COVERAGE (review of 2026-11-02): a market's facts are fresh for `FRESH_MS` from their own time — Markets'
#: `columns.FACTS_FRESH_MS`, the same —; a market without fresh facts for `LATE_MS` is late, and the pass says it
FRESH_MS = 2 * H
LATE_MS = 3 * H
#: THE DOCUMENT IS PUBLISHED EVERY `PUBLISH_EVERY` MARKETS, so that an interrupted pass keeps what it read and a market
#: valued is in Markets within minutes (measured 2026-11-03: by 25, the stale count fell in steps of 25)
PUBLISH_EVERY = 5
#: THE MARKETS TRADED MOST FIRST, AT EACH CLOSE (Winston's review of the shared data, 2026-12-23: the oldest first whatever
#: its volume, 51 of the 72 markets above $5M had facts over two hours old, BTC's 144 minutes): valued again once a close,
#: `SETTLED_MS` after it, before the others, which go from the oldest. AT MOST `LIQUID_MAX`: the others keep most of the
#: hour and their two hours (`FRESH_MS`)
LIQUID_USD, LIQUID_MAX, SETTLED_MS = 5_000_000, 80, 60_000
#: THE METRICS THE BUILDER'S JUDGE VALUES, its criterion and windows: the indicators on candles of the unit (24h is
#: their 1D, 7d their 1W) — 12h and the price over 30 days retired with Markets' windows (D1, lot L3)
METRICS = {
    "rsi": ("m.rsi", ("1h", "4h", "1D", "1W")),
    "adx": ("m.adx", ("1h", "4h", "1D", "1W")),
}
#: VOLATILITY (Portfolio mandate rev. 3 §1.7): ATR 14 (Wilder) ÷ last close × 100 on the DAILY candles alone — THE ORDER
#: SIZE'S OWN FUNCTION (`indicators.atr_pct_last`), called directly: no Builder element is Volatility 14, the one metric
#: of this pass the judge does not value. On the candles the judge reads (`evaluate._Facts.candles`, 1W its complete ISO
#: weeks), each unit's last closed by the pass's hour, the order size's Daily rule; nothing more read
VOLATILITY = ("1D",)
#: THE UNITS OF THE RSI'S REGULAR DIVERGENCE: the hour (the asset page's RSI tile, then a spotting alert's closed hour),
#: the 4h and the Daily (a spotting alert's 24 hours, `market_data.RSI_UNITS`)
RSI_DIV = ("1h", "4h", "1D")
#: « 4h » IS THE LAST 4 HOURS (D5, validated by Vincent 2026-11-09): `closed_hours.HOURS`, Markets' own definition
#: each metric over its windows: Hyperliquid's 1h candles (price, volume), Binance's spot 1h rows, its USDⓈ-M 1h rows
CANDLE_HOURS = {"price_change": ("1h", "4h", "24h", "7d"), "volume_change": ("1h", "4h", "24h", "7d"),
                "volume_usd": ("1h", "4h", "7d")}
SPOT_HOURS = {"spot_volume_change": ("1h", "4h", "24h", "7d"), "spot_cvd": ("1h", "4h", "24h", "7d"),
              "spot_cvd_pct": ("1h", "4h", "24h", "7d"), "volume_spot": ("1h", "4h", "24h", "7d")}
PERPS_HOURS = ("1h", "4h", "24h", "7d")
#: THE READS, LONGER, NEVER MORE: the spot over 15 days (two weeks for Spot volume % 7d), the USDⓈ-M 1h over 8 days —
#: one request each, under 1 000 rows
SPOT_DAYS, PERPS_DAYS = 15, 8
#: the spot's Daily candles Vol Spot × usual in 7d reads: the week of the window and the `WEEK_BLOCKS` before it, a day more
SPOT_WEEKS_DAYS = (WEEK_BLOCKS + 1) * 7 + 1
#: VOLUME × (metrics mandate rev. 3, §1.3): `closed_hours.volume_x` and `volume_x_week`, its windows and its usuals
#: kept for the reading of a former version: the perps' windows by their candles
PERPS_WINDOWS = {"4h": ("1h", 4), "24h": ("1h", 24)}


# -- one market's facts --------------------------------------------------------------------------------------------

#: D11'S KEPT HOURS (epic-pre-order-review, technical design 2.5.0, AD-95): the perps taker delta of each market's last
#: `FLOW_HOURS` closed hours (24 four-hour candles and the up to 3 hours of an unfinished one), from the USDⓈ-M 1h rows
#: the pass already reads, published beside the document in their own file (never in `FILE`: every page reading Markets
#: would carry 100 numbers a market)
HOURS_FILE = "markets-facts-hours.json"
FLOW_HOURS = 100


def flow_hours_of(rows, end_ms: int) -> "dict | None":
    """`{t_ms: the last closed hour's close, delta: [FLOW_HOURS dollars as strings, oldest first, None where Binance
    gave no row]}` of the USDⓈ-M 1h rows (`usdm_rows`) closed by `end_ms`; None when they were not read or hold none."""
    if not isinstance(rows, dict):
        return None
    end = int(end_ms) // H * H
    opens = [end - (FLOW_HOURS - i) * H for i in range(FLOW_HOURS)]
    #: A ROW IS `(delta, volume)` (`usdm_rows`), or the delta alone (`binance.deltas_usd`'s shape)
    delta = [None if t not in rows else str(rows[t][0] if isinstance(rows[t], tuple) else rows[t]) for t in opens]
    if all(d is None for d in delta):
        return None
    return {"t_ms": end, "delta": delta}


def load_hours(root) -> dict:
    """`{coin: {t_ms, delta}}` as the last pass published them; {} before any or unreadable."""
    try:
        doc = json.loads((Path(root) / HOURS_FILE).read_text())
        return {c: v for c, v in (doc.get("hours") or {}).items() if isinstance(v, dict)}
    except (OSError, ValueError, AttributeError):
        return {}


def _perps_usd(rows: dict, interval: str, n: int, end_ms: int) -> "D | None":
    step = binance.STEP[interval]
    want = [end_ms // step * step - (i + 1) * step for i in range(n)]
    if not all(t in rows for t in want):
        return None
    return sum((rows[t] for t in want), D(0))


#: DATA'S LEVELS (Trade Ideas mandate §5.5, Vincent 2026-11-12): (label, interval, kind, length) — on Hyperliquid's closed
#: candles; a level exists only with its whole history (« si elle n'est pas dispo tu ne l'affiches pas »)
LEVELS = (("EMA 20 · 1D", "1d", "ema", 20), ("EMA 50 · 1D", "1d", "ema", 50), ("SMA 200 · 1D", "1d", "sma", 200),
          ("SMA 50 · 1W", "1w", "sma", 50), ("EMA 200 · 1W", "1w", "ema", 200))
#: ROLLING VWAPS: Σ typical price × volume ÷ Σ volume over the last N consecutive closed hours — a candle approximation
VWAPS = (("VWAP 1D", 24), ("VWAP 7D", 168), ("VWAP 30D", 720))
#: VOLATILITY AGAINST ITS HISTORY: today's against the median of the 90 valid daily values before it (revue GPT de 7.6)
VOL_HISTORY = 90


WEEK = 7 * 86_400_000


def weeks(day: list, end: int) -> list:
    """HYPERLIQUID'S WEEKS FROM THE DAILY CANDLES: a week opens on Thursday 00:00 UTC (the epoch's grid, as its `1w`
    candles); only a week whose seven days are all read and closed by `end`."""
    by = {}
    for k in day:
        by.setdefault(k["t"] // WEEK * WEEK, []).append(k)
    out = []
    for t in sorted(by):
        ks = sorted(by[t], key=lambda k: k["t"])
        if len(ks) != 7 or t + WEEK > end:
            continue
        out.append({"t": t, "o": ks[0]["o"], "h": max(D(str(k["h"])) for k in ks), "l": min(D(str(k["l"])) for k in ks),
                    "c": ks[-1]["c"], "v": sum(D(str(k.get("v", 0))) for k in ks)})
    return out


def levels_of(r: ev.Reading) -> tuple:
    """`({"levels": {label: price}, "volatility_x": {"90d": x}}, {key: why})`: the moving averages, the rolling VWAPs and
    the volatility against its history, each only when its whole history was read; never a shorter window."""
    import statistics
    out, why = {}, {}
    end = r.closed_at_ms
    day = [k for k in (r.daily if isinstance(r.daily, list) else []) if k["t"] + 86_400_000 <= end]
    wk = weeks(day, end)
    for label, iv, kind, n in LEVELS:
        cs = day if iv == "1d" else wk
        if len(cs) < n:
            why[f"levels|{label}"] = f"{len(cs)} closed candles, {n} needed"
            continue
        x = indicators.ema_last(cs, n) if kind == "ema" else sum(D(str(k["c"])) for k in cs[-n:]) / n
        out.setdefault("levels", {})[label] = str(x)
    ones = (r.candles or {}).get("1h")
    ones = sorted(ones, key=lambda k: k["t"]) if isinstance(ones, list) else []
    by = {k["t"]: k for k in ones}
    for label, n in VWAPS:
        hours = [by.get(end - (i + 1) * H) for i in range(n)]
        if None in hours:
            why[f"levels|{label}"] = f"{sum(x is None for x in hours)} of {n} hours not read"
            continue
        vol = sum(D(str(k["v"])) for k in hours)
        if vol <= 0:
            why[f"levels|{label}"] = "no volume"
            continue
        tp = sum((D(str(k["h"])) + D(str(k["l"])) + D(str(k["c"]))) / 3 * D(str(k["v"])) for k in hours)
        out.setdefault("levels", {})[label] = str(tp / vol)
    now = indicators.atr_pct_last(day) if day else None
    before = [indicators.atr_pct_last(day[:e]) for e in range(len(day) - VOL_HISTORY, len(day))] \
        if len(day) > VOL_HISTORY else []
    if now is None or len(before) != VOL_HISTORY or None in before:
        why["volatility_x|90d"] = f"fewer than {VOL_HISTORY} valid daily values before today's"
    else:
        med = statistics.median(before)
        if med > 0:
            out["volatility_x"] = {"90d": str(now / med)}
    return out, why


#: THE LEVELS THEME'S PERIODS (framing 93-markets-levels, lot 2a; Vincent, 2026-12-14: « previous day high and low,
#: previous week high and low, previous months high and low […] previous quarter high and low, previous year high and
#: low, current year, current quarter »): UTC days, weeks from Monday; the running quarter and year through yesterday
PERIODS = ("day", "week", "month", "quarter", "quarter_prev", "year", "year_prev")


def _period_bounds(now_ms: int) -> dict:
    """{period: (first day's ms, the ms after its last day)} for the UTC day of `now_ms`."""
    import datetime as dt
    utc = dt.timezone.utc
    t = dt.datetime.fromtimestamp(now_ms / 1000, utc)
    today = dt.datetime(t.year, t.month, t.day, tzinfo=utc)

    def back(d, months):
        m = d.year * 12 + d.month - 1 - months
        return dt.datetime(m // 12, m % 12 + 1, 1, tzinfo=utc)

    week = today - dt.timedelta(days=today.weekday())
    month = dt.datetime(today.year, today.month, 1, tzinfo=utc)
    quarter = dt.datetime(today.year, 3 * ((today.month - 1) // 3) + 1, 1, tzinfo=utc)
    year = dt.datetime(today.year, 1, 1, tzinfo=utc)
    spans = {"day": (today - dt.timedelta(days=1), today), "week": (week - dt.timedelta(days=7), week),
             "month": (back(month, 1), month), "quarter": (quarter, today), "quarter_prev": (back(quarter, 3), quarter),
             "year": (year, today), "year_prev": (back(year, 12), year)}
    return {k: (int(a.timestamp() * 1000), int(b.timestamp() * 1000)) for k, (a, b) in spans.items()}


def period_levels_of(r: ev.Reading, *, cut: bool = False) -> tuple:
    """`({"period_high"|"period_low": {period: price}}, {key: why})`: each `PERIODS`' high and low on the market's closed
    daily candles. `cut`: the series was read from after a split (`unbroken`), so a period starting before its first
    candle is not read — never a level mixing two scales (xyz:SNDK's 8-for-1 of 2026-11-20 put its « 2026 Low » 33 %
    away from a price « within half an ATR », the mock-ups' review of 2026-12-14). A market listed inside a period reads
    the days it has."""
    out, why = {}, {}
    end = r.closed_at_ms
    bounds = _period_bounds(end)
    every = r.daily if isinstance(r.daily, list) else []
    first = every[0]["t"] if every else None
    #: ONLY THE DAYS SINCE LAST YEAR'S FIRST: the series holds up to 1,500 days, every market every hour
    day = [k for k in every if bounds["year_prev"][0] <= k["t"] and k["t"] + DAY <= end]
    for p, (a, b) in bounds.items():
        keys = (f"period_high|{p}", f"period_low|{p}")
        if isinstance(r.daily, str):
            why.update(dict.fromkeys(keys, r.daily))
            continue
        if cut and first is not None and a < first:
            why.update(dict.fromkeys(keys, "price series broken by a split inside the period"))
            out.setdefault("period_unread", {})[p] = "split"
            continue
        span = [k for k in day if a <= k["t"] < b]
        if span and b > day[-1]["t"] + DAY:
            #: ITS LAST DAY NOT SERVED YET (review of e524ae93: Sunday's candle late on Monday's first pass made last
            #: week's high Saturday's) — read at a later pass, never a period short of its end
            why.update(dict.fromkeys(keys, "the period's last daily candle is not served yet"))
            out.setdefault("period_unread", {})[p] = "late"
            continue
        if not span:
            why.update(dict.fromkeys(keys, "no daily candle in the period"))
            continue
        out.setdefault("period_high", {})[p] = str(max(D(str(k["h"])) for k in span))
        out.setdefault("period_low", {})[p] = str(min(D(str(k["l"])) for k in span))
    #: THE DAY THESE PERIODS ARE COUNTED FROM (review of 5e3cd4fc): a page reads them only on that UTC day, never
    #: yesterday's « previous day » in the twenty minutes after midnight before this pass runs again. A period without a
    #: candle (the market listed after it) is no level at all; one in `period_unread` is a level not known
    out["period_of"] = {"": str(bounds["day"][1])}
    return out, why


#: A PRICE SERIES BROKEN BY A SPLIT (framing 84, fourth review W2): its rule, `GAP`, `JUMP` and `broken`, is
#: `market/series_break.py`'s since the Break / Bounce engine reads it too (2026-12-01) — re-exported here, unchanged
from openinterests.market.series_break import GAP, JUMP, _away, broken, since_break  # noqa: E402,F401


def unbroken(r: ev.Reading) -> tuple:
    """`(reading, {"series|<unit>": why})`: the reading with each of its Hyperliquid candle series read from the candle
    after its last break (`broken`), and the break said."""
    import datetime
    why = {}

    def cut(unit, cs):
        kept, i = since_break(r.coin, cs)
        if i is None:
            return cs
        at = datetime.datetime.fromtimestamp(cs[i]["t"] / 1000, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")
        why[f"series|{unit}"] = (f"price series broken at the {unit} candle of {at} UTC (a split, never adjusted): read "
                                 f"from the candle after")
        return kept

    candles = r.candles if not isinstance(r.candles, dict) else {k: cut(k, v) for k, v in r.candles.items()}
    return dataclasses.replace(r, daily=cut("1D", r.daily), four_hours=cut("4h", r.four_hours),
                               candles=candles), why


def facts_of(r: ev.Reading, perps: "dict | str" = "not read", coinbase: "dict | str | None" = None) -> tuple:
    """`({metric: {window: value}}, {metric|window: why})` for one market's reading: the indicators as the Builder's
    judge gives them; every change and every sum over the last N closed hours (D5) — an hour missing makes the value
    absent with its reason, never a shorter window. Each Hyperliquid candle series is read from after its last break
    (`unbroken`). `coinbase`: Coinbase's 1h `{open: (delta $, volume $)}` of a market whose trades are collected
    (`coinbase_hours`), a reason when its store was not read, None when it is not collected."""
    c1, whole = (r.candles or {}).get("1h"), r
    r, why = unbroken(r)
    out = {}
    #: THE HOUR ITS PRICE CHANGED SCALE, a split's (`series_break`), among the 1h candles kept: a change read from two
    #: captures on either side of it is no move (`columns.facts`)
    if isinstance(c1, list) and c1:
        out["hours_to"] = {"": str(int(c1[-1]["t"]) + H)}     # how far its hours are read: a step after it is not judged
    at = broken(whole.coin, c1) if isinstance(c1, list) else None
    if at is not None:
        out["split_ms"] = {"": str(int(c1[at]["t"]))}
    #: THE LEVELS THEME'S HIGHS AND LOWS (framing 93-markets-levels, lot 2a), after the split's cut said in `why`
    more, unread = period_levels_of(r, cut="series|1D" in why)
    out.update(more)
    why.update(unread)

    def put(m, w, x):
        out.setdefault(m, {})[w] = str(x)

    for m, (element, windows) in METRICS.items():
        for w in windows:
            v = ev.judge({"element": element, "comparison": "above", "values": ["-1e30"], "params": {"window": w}}, r)
            if v.value is None:
                why[f"{m}|{w}"] = v.reason or "not read"
                continue
            try:
                x = D(str(v.value))
            except Exception:                               # noqa: BLE001 — a value that is no number: not kept
                why[f"{m}|{w}"] = "not a number"
                continue
            #: A CHANGE IN PERCENT, as Markets says it (the Builder compares fractions)
            put(m, w, x * 100 if m.endswith("_change") else x)
    f = ev._Facts(r, last=True)
    for w in VOLATILITY:
        got = f.candles(w)
        x = None if isinstance(got, str) else indicators.atr_pct_last(got[0], 14)
        if x is None:
            why[f"volatility|{w}"] = got if isinstance(got, str) else "no positive close"
        else:
            put("volatility", w, x)
    #: THE RSI TILE'S DIVERGENCE (framing 88, §9 ter, C2: « nouvelle pour le 1h »): on the 1h candles the RSI 1h is
    #: judged on, the regular divergence of their last two confirmed pivots — 1 bullish, −1 bearish, 0 none. AND ON THE
    #: 4H AND DAILY CANDLES THE RSI 4H AND 1D ARE JUDGED ON: a spotting alert's 24-hour window (Swing, a funding flip)
    #: reads them (`market_data.RSI_UNITS`; framing 95-spotting-notifications, « Bullish RSI div 4h » since round 29 of
    #: the pre-order review); no page reads them.
    #: THE ONE DETECTION (pre-order review design 2.9.0, AD-123): `last_regular` is `divergence.standing`'s side on the
    #: last 200 of these candles, 0 once a close went beyond its second pivot — the review's map reads the same
    #: function on the same closed candles (`preorder.map.momentum`), so both say one side at one close
    from openinterests.ideas.strategies import divergence
    for unit in RSI_DIV:
        got = f.candles(unit)
        if isinstance(got, str):
            why[f"rsi_div|{unit}"] = got
        else:
            side = divergence.last_regular(got[0])
            put("rsi_div", unit, 1 if side == "bullish" else -1 if side == "bearish" else 0)
    end = (r.closed_at_ms or r.at_ms) // H * H
    #: HYPERLIQUID'S 1H CANDLES: the price's change, the volume's change and the volume in dollars (Σ volume × close —
    #: an estimate; the 24h figure is Hyperliquid's own, from the capture)
    c1 = (r.candles or {}).get("1h")
    by = {int(k["t"]): k for k in c1} if isinstance(c1, list) else {}
    usd = lambda ts: sum((by[t]["v"] * by[t]["c"] for t in ts), D(0))          # noqa: E731
    for m, windows in CANDLE_HOURS.items():
        for w in windows:
            n = HOURS[w]
            now_, before = _hours(end, n), _hours(end, n, back=1)
            need = now_ + (before if m == "volume_change" else []) + ([end - (n + 1) * H] if m == "price_change" else [])
            if not by or not all(t in by for t in need):
                why[f"{m}|{w}"] = c1 if isinstance(c1, str) else "an hour missing in the window"
                continue
            if m == "price_change":
                put(m, w, price_change(by, end, n)[0])
            elif m == "volume_usd":
                put(m, w, usd(now_))
            elif usd(before):
                put(m, w, (usd(now_) / usd(before) - 1) * 100)
            else:
                why[f"{m}|{w}"] = "no volume in the window before"
    #: VOLUME × (§1.3): Hyperliquid's 1h candles, its Daily for 7d
    usd_at = hour_usd(by.values())
    for w in VOLUME_X:
        if not by:
            x, reason = None, c1 if isinstance(c1, str) else "no 1h candles"
        elif w == "7d":
            x, reason = volume_x_week(usd_at, r.daily, end)
        else:
            x, reason = volume_x(usd_at, end, HOURS[w])
        if x is None:
            why[f"volume_x|{w}"] = reason
        else:
            #: THREE DECIMALS KEPT (shown with one): a ratio needs no more, and Markets' page carries it for every market
            #: and period — the server and the page rank on this same value
            put("volume_x", w, x.quantize(D("0.001")))
    #: BINANCE'S SPOT 1H ROWS {open: (delta base, quote volume $, delta $)}: its volume, its change, its CVD in dollars and
    #: as a share of its volume — A RATIO, Σ delta ÷ Σ volume of the same hours, never a sum of hourly shares
    rows = (r.spot or {}).get("1h")
    #: THE CVD SPOT, BINANCE SPOT + COINBASE BY THE ONE RULE (framing 83 §6 step 2, O74: `spot.flow.window`): every venue
    #: that reads the market whole on the window summed, delta and volume on the same hours, else Binance spot alone,
    #: else Coinbase alone where Binance lists no pair — the venues named per window (`spot_cvd_source`). The spot volume
    #: and its change stay Binance spot's; the Builder's own spot criteria read `r.spot`, untouched
    from openinterests.market.spot import flow
    series = {} if rows == binance.NO_SPOT_PAIR else {flow.BINANCE: flow.binance_series(rows)}
    if coinbase is not None:
        series[flow.COINBASE] = coinbase
    for w in SPOT_HOURS["spot_cvd"]:
        got = flow.window(series, _hours(end, HOURS[w]))
        if isinstance(got, str):
            why[f"spot_cvd|{w}"] = why[f"spot_cvd_pct|{w}"] = got
            continue
        put("spot_cvd", w, got["delta"])
        out.setdefault("spot_cvd_source", {})[w] = got["name"]
        #: THE VOLUME OF THE VENUES IT SUMS, the base of its share: the Pressure reading's floor for a market Coinbase
        #: alone reads (`readings.pressure`), Binance spot's own volume staying `volume_spot`
        put("spot_cvd_volume", w, got["volume"])
        if got["volume"]:
            put("spot_cvd_pct", w, got["delta"] / got["volume"] * 100)
        else:
            why[f"spot_cvd_pct|{w}"] = "no spot volume in the window"
    for m, windows in SPOT_HOURS.items():
        if m in ("spot_cvd", "spot_cvd_pct"):
            continue
        for w in windows:
            n = HOURS[w]
            now_, before = _hours(end, n), _hours(end, n, back=1)
            need = now_ + (before if m == "spot_volume_change" else [])
            if not isinstance(rows, dict) or not all(t in rows for t in need):
                why[f"{m}|{w}"] = rows if isinstance(rows, str) else "an hour missing in the window"
                continue
            vol = sum((rows[t][1] for t in now_), D(0))
            if m == "volume_spot":
                put(m, w, vol)
            else:
                prev = sum((rows[t][1] for t in before), D(0))
                if prev:
                    put(m, w, (vol / prev - 1) * 100)
                else:
                    why[f"{m}|{w}"] = "no spot volume in the window before"
    #: SPOT VOLUME × ITS USUAL (framing 88, C13: Vol Spot's one reference, as Vol Perps'): `closed_hours.volume_x` on
    #: Binance spot's 1h quote volume, in 1h, 4h and 24h — the `SPOT_DAYS` of spot hours kept cover its 13 days; in 7d,
    #: `volume_x_week` on its Daily quote volume, as Vol Perps' (`markets_reading` reads them)
    spot_usd = {t: x[1] for t, x in rows.items()} if isinstance(rows, dict) else {}
    sd = (r.spot or {}).get("1d", "no spot Daily candles")
    spot_daily = [{"t": t, "v": x[1], "c": 1} for t, x in sorted(sd.items())] if isinstance(sd, dict) else sd
    for w in ("1h", "4h", "24h", "7d"):
        if not spot_usd:
            x, reason = None, rows if isinstance(rows, str) else "no spot hours"
        elif w == "7d":
            x, reason = volume_x_week(spot_usd, spot_daily, end)
        else:
            x, reason = volume_x(spot_usd, end, HOURS[w])
        if x is None:
            why[f"spot_volume_x|{w}"] = reason
        else:
            put("spot_volume_x", w, x.quantize(D("0.001")))
    #: BINANCE'S USDⓈ-M 1H ROWS {open: (delta $, volume $)}: the perps' CVD over the last N closed hours, and ITS SHARE
    #: OF THE VOLUME OF THE SAME HOURS (§1.2) — A RATIO, Σ delta ÷ Σ volume, as the spot's; a row without its volume (a
    #: former reader's, `{open: delta $}`) gives the CVD alone
    p1 = perps.get("1h") if isinstance(perps, dict) else perps
    for w in PERPS_HOURS:
        now_ = _hours(end, HOURS[w])
        if not isinstance(p1, dict) or not all(t in p1 for t in now_):
            why[f"cvd_perps|{w}"] = why[f"cvd_perps_pct|{w}"] = p1 if isinstance(p1, str) else "an hour missing in the window"
            continue
        got = [p1[t] for t in now_]
        delta = sum((x[0] if isinstance(x, tuple) else x for x in got), D(0))
        put("cvd_perps", w, delta)
        vol = sum((x[1] for x in got), D(0)) if all(isinstance(x, tuple) for x in got) else None
        if vol is not None:
            #: ITS VOLUME, THE FLOOR UNDER WHICH ITS SHARE NAMES NO SIDE (framing 88, C19, `readings.perps_pressure`)
            put("cvd_perps_volume", w, vol)
        if vol:
            put("cvd_perps_pct", w, delta / vol * 100)
        else:
            why[f"cvd_perps_pct|{w}"] = "perps volume not read" if vol is None else "no perps volume in the window"
    #: DATA'S LEVELS AND THE VOLATILITY AGAINST ITS HISTORY (Trade Ideas mandate §5.5)
    more, unread = levels_of(r)
    out.update(more)
    why.update(unread)
    #: PRICE'S TREND ON TWO UNITS (framing 61): its inputs, the 4H averages among Data's levels
    more, unread = trend_of(r)
    out.setdefault("levels", {}).update(more.pop("levels", {}))
    out.update(more)
    why.update(unread)
    return out, why


#: THE UNITS PRICE'S TREND IS READ ON (framing 61, « Règles de lecture tranchées après recherche »): the direction on the
#: Daily, the current move on 4H — the same rule on each (`readings.trend`)
TREND_UNITS = ("1D", "4h")
TREND_EMAS = (("EMA 20 · 4H", 20), ("EMA 50 · 4H", 50))


def trend_of(r: ev.Reading) -> tuple:
    """`({"close"|"di_plus"|"di_minus"|"atr": {unit: x}, "levels": {"EMA 20 · 4H": x, …}}, {key: why})`: on each unit,
    the last closed candle's close, Wilder's +DI and −DI and ATR 14 — on the ADX's own candles (`m.adx`'s), so the four
    agree —; the 4H EMA 20 and 50 on the whole 4H history read, as an EMA's (the Daily's are `levels_of`'s)."""
    out, why = {}, {}
    f = ev._Facts(r, last=True)
    for w in TREND_UNITS:
        got = f.candles(w)
        if isinstance(got, str):
            for m in ("close", "di_plus", "di_minus", "atr"):
                why[f"{m}|{w}"] = got
            continue
        cs = got[0]
        _adx, plus, minus = indicators.dmi_last(cs, 14)
        for m, x in (("close", cs[-1]["c"]), ("di_plus", plus), ("di_minus", minus), ("atr", indicators.atr_last(cs, 14))):
            out.setdefault(m, {})[w] = str(x)
    got = f.candles("4h", full=True)
    for label, n in TREND_EMAS:
        if isinstance(got, str) or len(got[0]) < n:
            why[f"levels|{label}"] = got if isinstance(got, str) else f"{len(got[0])} closed candles, {n} needed"
            continue
        out.setdefault("levels", {})[label] = str(indicators.ema_last(got[0], n))
    return out, why


def usdm_rows(coin: str, interval: str, start_ms: int, end_ms: int, *, get=None) -> dict:
    """{candle open ms: (net taker delta $, quote volume $)} of the Binance USDⓈ-M candles closed by `end_ms` — THE SAME
    ONE REQUEST as `binance.deltas_usd` (its delta, 2 × taker buy quote − quote volume), its volume `r[7]` kept too:
    the perps CVD's share of volume (metrics mandate §1.2) reads nothing more."""
    #: MARKETS' SECTION TOO (framing 83 §6 step 1): the HIP-3 dexes' contracts, TradFi included — read here alone
    s = binance.facts_symbol(coin)
    if s is None:
        raise binance.Unavailable(f"no {binance.NAME} equivalent")
    step = binance.STEP[interval]
    try:
        rows = (get or binance._get)(f"{binance.KLINES}?symbol={s}&interval={interval}&startTime={start_ms}"
                                     f"&endTime={end_ms - 1}&limit=1500")
        return {int(x[0]): (2 * D(x[10]) - D(x[7]), D(x[7])) for x in rows if int(x[0]) + step <= end_ms}
    except (OSError, ValueError, KeyError, IndexError, TypeError, ArithmeticError) as exc:
        raise binance.Unavailable(f"{binance.NAME} {s} klines not served ({type(exc).__name__})") from None


#: THE SPOT'S DAILY CANDLES KEPT FOR THE UTC DAY (the review of 9661b0df: one more Binance request per market, about
#: 1.1 s measured, made the hourly pass of 356 markets, already at 54 of its 59 minutes, risk ending incomplete): read
#: at a market's first pass of the day, its closed Daily candles the same until the next
SPOT_DAILY_DIR = "markets_spot_daily"


def spot_daily_kept(root, rows):
    """`rows` with its « 1d » read once per UTC day and market, kept under `root` (`SPOT_DAILY_DIR`); every other read
    as it is. A read that fails is never kept: the next pass reads again."""
    from openinterests.market.candles import _safe

    def read(coin, iv, start_ms, end_ms):
        if iv != "1d":
            return rows(coin, iv, start_ms, end_ms)
        day, path = end_ms // DAY, Path(root) / SPOT_DAILY_DIR / f"{_safe(coin)}.json"
        try:
            kept = json.loads(path.read_text())
            if kept["coin"] == coin and kept["day"] == day:
                return {int(t): tuple(D(x) for x in v) for t, v in kept["rows"].items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError):
            pass
        got = rows(coin, iv, start_ms, end_ms)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"coin": coin, "day": day,
                                   "rows": {str(t): [str(x) for x in v] for t, v in got.items()}}))
        os.replace(tmp, path)
        return got
    return read


def markets_reading(r: ev.Reading, coin: str, rows, *, now_ms: int) -> ev.Reading:
    """THE READING MARKETS' FACTS ARE VALUED ON (framing 83 §6 step 1 bis): `r` itself, or — for a market the strategies'
    spot list does not name and Markets' section does (`xyz:EUR` by EURUSDT) — a copy holding that pair's rows. `r`, which
    the trade ideas' judge and the Builder's spot criteria read, is never changed."""
    def read(iv, days):
        try:
            return rows(coin, iv, now_ms - days * 86_400_000, now_ms)
        except binance.Unavailable as exc:
            return str(exc)
    if binance.facts_spot_symbol(coin) is None:
        return r
    spot = dict(r.spot or {})
    if spot.get("1h") == binance.NO_SPOT_PAIR:
        spot["1h"] = read("1h", SPOT_DAYS)
    #: THE SPOT'S DAILY CANDLES, FOR VOL SPOT × USUAL IN 7D (framing 88, C13, as Vol Perps' 7d reads Hyperliquid's Daily):
    #: the same source and pair as its hours, its `WEEK_BLOCKS` weeks before the window and the window's own; Markets'
    #: copy only, the trade ideas' reading never holds it
    spot["1d"] = read("1d", SPOT_WEEKS_DAYS)
    return dataclasses.replace(r, spot=spot)


def coinbase_hours(coin: str, spot_root=None) -> "dict | str | None":
    """COINBASE'S 1H FLOWS OF A MARKET WHOSE TRADES ARE COLLECTED (framing 83 §6 step 2): `{open: (delta $, volume $)}`
    from the collector's store, on this machine's disk — no network —; None for a market not collected; the reason
    when its store cannot be read (the CVD Spot then Binance spot's alone, named)."""
    from openinterests.market.spot import flow, live
    product = (live.COLLECTED.get(coin) or {}).get("product")
    if product is None:
        return None
    try:
        return flow.coinbase_series(live.spot_dir(spot_root), product, "1h")
    except (OSError, ValueError, EOFError) as exc:
        return f"Coinbase {product} store not read ({type(exc).__name__})"


def renewal_due(root, coin: str, *, now_ms: int) -> bool:
    """Is one of the market's kept series a week old (`REFRESH_MS`) — its Daily too, in the engine's cache
    (`daily_cache.REFRESH_DAYS`)?"""
    for iv in ("1h", "4h", "12h"):
        doc = _load(root, coin, iv)
        if doc and doc["rows"] and now_ms - doc["full_ms"] >= REFRESH_MS:
            return True
    from . import daily_cache
    kept = daily_cache._load(root, coin)
    return bool(kept and now_ms // daily_cache.DAY - kept["full_day"] >= daily_cache.REFRESH_DAYS)


def reading(root, coin: str, *, now_ms: int, read, daily_read, spot_rows=binance.spot_rows,
            perps_rows=None, renew: bool = True, writer: str = "markets") -> tuple:
    """`(Reading, perps)`: one market's candles — Hyperliquid's 1h, 4h, 12h kept (`kept`), its Daily from the engine's
    cache —, Binance's spot rows and USDⓈ-M rows; a read that fails is its reason, never a guess. `writer`: the reader
    keeping the series (« spotting » for the closed hour's alert, epic-spotting-notifications AD-3)."""
    H4 = 4 * H

    def get(fn, *a, **k):
        try:
            return fn(*a, **k)
        except (cd.Unavailable, binance.Unavailable) as exc:
            return str(exc)
    #: THE READS UNCHANGED (lot L3): the 12h kept, its cost the one the pass's deadline was measured on — its values
    #: retired from Markets, not its read; removing it is its own change, measured
    c1, c4, c12 = (get(kept, root, coin, iv, now_ms=now_ms, read=read, renew=renew, writer=writer)
                  for iv in ("1h", "4h", "12h"))
    #: A DAILY RENEWAL BEYOND THE PASS'S BUDGET waits for a later pass, its week-old series serving its tail
    #: THE LONGER HISTORY AT ITS RENEWAL; otherwise as much of it as the series kept holds — a hit, nothing more read
    from . import daily_cache
    held = daily_cache.from_day(root, coin)
    start = now_ms - LONG_DAYS * 86_400_000 if renew else min(
        now_ms - DAYS * 86_400_000, max(now_ms - LONG_DAYS * 86_400_000, held * 86_400_000 if held is not None else now_ms))
    daily = (get(daily_read, coin, "1d", start, now_ms) if renew else
             get(daily_read, coin, "1d", start, now_ms, renew=False))
    #: THE BUILDER'S SPOT CRITERIA READ THE SPOT 1H CANDLES ALONE (`evaluate._spot`): two days serve every window
    spot = {"1h": get(spot_rows, coin, "1h", now_ms - SPOT_DAYS * 86_400_000, now_ms)}
    perps = {"1h": get(perps_rows or usdm_rows, coin, "1h", now_ms - PERPS_DAYS * 86_400_000, now_ms)}
    r = ev.Reading(coin=coin, signal_candle_ms=now_ms // H4 * H4 - H4, at_ms=now_ms, daily=daily, four_hours=c4,
                   candles={"1h": c1, "12h": c12}, spot=spot, closed_at_ms=now_ms // H * H)
    return r, perps


def asked(config: dict) -> dict:
    """`{source: {metric, …}}`: the other sources Markets' columns ask (§0quinquies.12) — nothing else is read."""
    from openinterests.app import columns
    out = {}
    #: « MY COLUMNS » AND EVERY PROPOSED VIEW CHANGED (metrics mandate §1.5): what any view shows is read
    views = [col for v in ((config or {}).get("custom") or {}).values() for col in (v or {}).get("columns") or ()]
    for c in [*((config or {}).get("columns") or ()), *views]:
        src = c.get("source")
        if src and src != columns.METRICS[c["metric"]]["source"]:
            out.setdefault(src, set()).add(c["metric"])
    return out


#: THE DAY'S CLOSE FIRST (Portfolio mandate revision 3, §1.6): an order is sized on the Daily candle just closed only;
#: market by market, the heavy pass after midnight reached the last one about 74 minutes later (measured 2026-11-09)
DAILY_FIRST = True


def daily_close_first(root, coins, *, now_ms: int, daily_read, stop=lambda: False,
                      renew_per_pass: int = RENEW_PER_PASS) -> int:
    """Read the Daily tail of every market whose kept series lacks the day just closed, before anything else; the
    number read. The same reads the pass makes in its turn (`reading`: three days, the engine's cache), only earlier:
    composed (`composing`), each is that market's 1h tail, closed at the pass's start — read once in the pass only
    because the day's first pass values on the candles closed at its start (`run`); valued at its own instant after
    the full hour, it was read twice (the VPS's 00:20 pass of 2026-11-25: 2 × 21 a market, 135 of 357 valued). A market
    without a series, and the first `renew_per_pass` markets due for their weekly renewal (the pass reads them whole,
    first, in its turn), are left to the pass. Nothing is valued here."""
    from . import daily_cache
    n, renewals = 0, 0
    for coin in coins:
        if stop():
            break
        if renewals < renew_per_pass and renewal_due(root, coin, now_ms=now_ms):
            renewals += 1
            continue
        if not daily_cache.lacks_day(root, coin, now_ms=now_ms):
            continue
        try:
            daily_read(coin, "1d", now_ms - 800 * 86_400_000, now_ms, renew=False)
        except Interrupted:
            break
        except cd.Unavailable:
            continue
        n += 1
    return n


def traded_most(root, coins, *, now_ms: int) -> list:
    """THE MARKETS TRADED MOST, `LIQUID_USD` a day at least, the largest volume first, `LIQUID_MAX` at most: the last
    capture's 24h volume, no read. No capture: none, the pass goes from the oldest as before."""
    from openinterests.market import capture
    try:
        ctx = (capture.latest(root, now_ms=now_ms) or {}).get("ctx") or {}
        usd = {c: float(ctx[c][capture.DAY_NOTIONAL]) for c in coins if ctx.get(c) and ctx[c][capture.DAY_NOTIONAL] is not None}
    except (OSError, ValueError, TypeError, IndexError, KeyError):
        return []
    return sorted((c for c, v in usd.items() if v >= LIQUID_USD), key=lambda c: (-usd[c], c))[:LIQUID_MAX]


def run(root, coins, *, now_ms: int, read, daily_read, spot_rows=binance.spot_rows, perps_rows=None,
        coinbase_rows=coinbase_hours, markets_spot_rows=binance.facts_spot_rows, sources=None, readers=None,
        stop=lambda: False, progress=lambda coin: None,
        renew_per_pass: int = RENEW_PER_PASS, clock=None, on_daily=lambda n: None,
        on_valued=lambda coin, r, got, t: None) -> dict:
    """THE PASS, over the whole universe hour after hour (review of 2026-11-02): the markets never valued first, then
    the oldest; each market valued at its own instant (`clock()`, ms; `now_ms` without one) on the candles closed
    then, its facts fresh from that instant (`at`), published every `PUBLISH_EVERY` markets and at the end;
    no new market once `stop()` says so. The document says which markets have no fresh facts (`pending`), which have
    none for `LATE_MS` (`late`), and whether this pass valued the whole universe (`complete`); a value read and
    unavailable stays in `unknown` with its reason, never pending. `sources`, `{source: metrics}` (`asked`): those
    metrics read on that source too (`markets_sources`), under `src`. `on_valued(coin, reading, facts, instant)`: told of
    each market valued, its reading and its facts — the trade ideas' judge (Trade Ideas mandate §4.3), never here."""
    from . import markets_sources as ms
    readers = readers or ms.READERS
    coins = list(dict.fromkeys(coins))
    prev = load(root)
    spot_kept = spot_daily_kept(root, markets_spot_rows)
    #: A DOCUMENT WRITTEN BEFORE THE TIMES PER MARKET: its markets at its time
    at = prev.get("at") if "at" in prev else {c: prev.get("t_ms") for c in {**(prev.get("markets") or {}),
                                                                           **(prev.get("unknown") or {})}}
    at = {c: int(t) for c, t in (at or {}).items() if c in coins and t is not None}
    markets = {c: v for c, v in (prev.get("markets") or {}).items() if c in coins}
    unknown = {c: v for c, v in (prev.get("unknown") or {}).items() if c in coins}
    seen = {c: int(t) for c, t in (prev.get("seen") or {}).items() if c in coins}
    for c in coins:
        seen.setdefault(c, int(now_ms))
    #: D11'S HOURS (AD-95): a market not valued this pass keeps its last ones, their age judged by their reader
    hours = {c: v for c, v in load_hours(root).items() if c in coins}
    state = {"renewals": 0, "done": 0, "complete": False}

    def instant() -> int:
        return int(clock()) if clock else int(now_ms)

    def publish() -> dict:
        cur = instant()
        #: « complete » only at the end of a pass that valued the whole universe: never while it runs
        doc = {"t_ms": int(now_ms), "markets": markets, "unknown": unknown, "at": at, "seen": seen,
               "universe": len(coins), "complete": state["complete"],
               "pending": sorted(c for c in coins if c not in at or cur - at[c] > FRESH_MS),
               "late": sorted(c for c in coins if cur - at.get(c, seen[c]) > LATE_MS)}
        try:
            hp = Path(root) / HOURS_FILE
            htmp = hp.with_name(f".{hp.name}.tmp")
            htmp.write_text(json.dumps({"t_ms": int(now_ms), "hours": hours}, separators=(",", ":")))
            os.replace(htmp, hp)
        except OSError:
            pass                                        # D11's hours never fail the pass's document
        p = Path(root) / FILE
        tmp = p.with_name(f".{p.name}.tmp")
        tmp.write_text(json.dumps(doc, separators=(",", ":")))
        os.replace(tmp, p)
        return doc

    liquid = traded_most(root, coins, now_ms=now_ms)

    def due(c: str, t: int) -> bool:
        """A market traded most not valued since the last close settled."""
        return at.get(c, -1) < (t - SETTLED_MS) // H * H + SETTLED_MS

    order = [c for c in liquid if due(c, now_ms)]
    order += sorted((c for c in coins if c not in set(order)), key=lambda c: (at.get(c, -1), c))
    early = 0
    if DAILY_FIRST:
        early = daily_close_first(root, order, now_ms=now_ms, daily_read=daily_read, stop=stop,
                                  renew_per_pass=renew_per_pass)
        on_daily(early)
    #: ONE 1H READ A MARKET AT THE DAY'S CLOSE (the VPS's 00:20 pass of 2026-11-25: 8 232 spent, 135 of 357 valued):
    #: in the day's first pass, once its daily step has read, every market is valued on the candles closed at the
    #: pass's start — the hours that step brought up, never read again for the hour closing while the pass runs (its
    #: facts take that hour at the next pass). Only that pass: a market lacking the day at every pass (three on the VPS)
    #: never moves an ordinary pass to its start
    first_of_day = prev.get("t_ms") is None or int(prev["t_ms"]) // 86_400_000 < int(now_ms) // 86_400_000
    at_start = bool(early) and first_of_day
    left, valued = dict.fromkeys(order), set()
    while left and not stop():
        t = instant()
        #: A CLOSE PASSED DURING THE PASS: the markets traded most come first again — never in a pass held to its start's
        #: candles, which would read nothing newer
        coin = next((c for c in liquid if due(c, t)), None) if not at_start else None
        coin = coin if coin is not None else next(iter(left))
        left.pop(coin, None)
        renew = state["renewals"] < renew_per_pass and renewal_due(root, coin, now_ms=t)
        try:
            r, perps = reading(root, coin, now_ms=now_ms if at_start else t, read=read, daily_read=daily_read,
                               spot_rows=spot_rows, perps_rows=perps_rows, renew=renew)
            if at_start:
                #: ITS CANDLES CLOSED AT THE PASS'S START, ITS JUDGMENT AT ITS OWN INSTANT (Codex's review of 6b0adf0f):
                #: the trade ideas' window (`receivable`) and their `judged_at_ms` read `at_ms` — never antedated
                r = dataclasses.replace(r, at_ms=t)
            got, why = facts_of(markets_reading(r, coin, spot_kept, now_ms=now_ms if at_start else t), perps,
                                coinbase_rows(coin))
            try:
                kept_hours = flow_hours_of(perps.get("1h") if isinstance(perps, dict) else None,
                                           now_ms if at_start else t)
            except (TypeError, ValueError, IndexError, ArithmeticError):
                kept_hours = None                       # D11's hours never fail a market's facts
            for src, want in (sources or {}).items():
                try:
                    o = readers[src](coin, t, set(want))
                except ms.Unread as exc:
                    o = {"values": {}, "unknown": {f"{m}|*": str(exc) for m in want}}
                if o["values"]:
                    got.setdefault("src", {})[src] = o["values"]
                why.update({f"{src}:{k}": v for k, v in o["unknown"].items()})
        except Interrupted:
            #: THE DEADLINE CAME WHILE THE ENGINE READ, OR ITS LAST READ'S TIME (any source's): this market keeps what
            #: was published, the pass ends
            break
        state["renewals"] += renew
        if kept_hours is not None:
            hours[coin] = kept_hours
        markets.pop(coin, None)
        unknown.pop(coin, None)
        if got:
            markets[coin] = got
        if why:
            unknown[coin] = why
        at[coin] = t
        valued.add(coin)
        state["done"] += 1
        try:
            on_valued(coin, r, got, t)
        except Interrupted:
            #: ITS LAST READ'S TIME CAME IN THE CALLBACK (Codex's review of 11fa20a6: the trade ideas' size decimals,
            #: read with the pass's bounded pacer): this market keeps its facts, the pass publishes and ends
            progress(coin)
            break
        progress(coin)
        if state["done"] % PUBLISH_EVERY == 0:
            publish()
    state["complete"] = len(valued) == len(coins)
    return publish()


#: THE ENGINES MARKETS' PASS YIELDS TO (`engine_reading`): the strategies' engine, and the Break / Bounce engine's pass
#: (`scripts/machine/hypotheses_pass.py`; Testnet, 2026-12-01: sharing the background's ceiling with Markets' pass, its
#: 4h close was killed at 15 minutes, warm cache included)
#: SPOTTING'S HOURLY RUN TOO (epic-spotting-notifications, AD-4): its alerts leave within 15 minutes of the close; and the
#: scan behind the Home's « Trending » (framing 109-spotting), whose record is an hour old until it ends
ENGINES = ("strategies", "hypotheses", "spotting", "spotting-scan")


def engine_reading(root, *, now_s: float, who=ENGINES, within_s: float = 60) -> bool:
    """HAS AN ENGINE READ IN THE LAST MINUTE? — its pass or a scan asked from the page (the shared read ledger,
    `candles.SharedPacer`): the facts pass yields to it entirely (review of 2026-11-02, the engine's priority). `who`:
    one reader's name, or several."""
    who = (who,) if isinstance(who, str) else tuple(who)
    import time as _time
    folder = Path(root) / "reads"
    for day in sorted({_time.strftime("%Y-%m-%d", _time.gmtime(now_s - within_s)),
                       _time.strftime("%Y-%m-%d", _time.gmtime(now_s))}):
        try:
            with open(folder / f"reads-{day}.jsonl", "rb") as f:
                f.seek(0, 2)
                start = max(0, f.tell() - 65_536)
                f.seek(start)
                #: a line cut by the seek is dropped
                tail = f.read().decode("utf-8", "replace").splitlines()[1 if start else 0:]
        except OSError:
            continue
        for line in reversed(tail):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("t", 0) < now_s - within_s:
                break
            if d.get("who") in who:
                return True
    return False


class Interrupted(BaseException):
    """The pass's deadline reached while it yielded to the engine: the market being valued is left as it was — never a
    source unavailable (`cd.Unavailable` is a reason; this is not). NOT AN `Exception` (Codex's review of
    98f7557b): raised inside another source's reader by its guarded requests, no generic handler of that reader absorbs
    it."""


def yielding(read, *, busy, sleep, stop, every_s: float = 5):
    """`read`, waiting while `busy()` — the engine reading; the deadline reached meanwhile (`stop()`) reads nothing
    and raises `Interrupted` (review of 2026-11-03: the engine's priority holds to the end)."""
    def wrapped(*a, **k):
        while busy():
            if stop():
                raise Interrupted("the pass's deadline came while the engine was reading")
            sleep(every_s)
        return read(*a, **k)
    return wrapped


def verdict(doc: dict, *, valued: int, seconds: float) -> tuple:
    """`(exit code, line)` for the unit: what this pass valued and what the universe's coverage is; 1 — the unit's
    alert — when a market has had no fresh facts for `LATE_MS`, the coverage durably incomplete."""
    late = doc.get("late") or []
    line = (f"valued {valued} of {doc.get('universe', 0)} markets in {seconds:.0f} s, this pass "
            f"{'complete' if doc.get('complete') else 'incomplete'}; {len(doc.get('pending') or [])} pending; "
            f"{len(late)} late" + (f": {', '.join(late[:10])}" if late else ""))
    return (1 if late else 0), line


#: THE CLOSED HOUR'S ROWS SPOTTING WRITES (epic-spotting-notifications, technical design AD-15): `{markets, at}` as the
#: facts pass's own document, for the markets with an event only
CLOSED_HOURS = ("spotting", "facts.json")


def _read(row: dict) -> set:
    """The values a facts row holds: `metric` or `metric|window`, the other sources' (`src`) aside."""
    out = set()
    for k, v in row.items():
        if k == "src" or v is None:
            continue
        if isinstance(v, dict):
            out |= {f"{k}|{w}" for w, x in v.items() if x is not None}
        else:
            out.add(k)
    return out


def with_closed_hours(doc: dict, root) -> dict:
    """THE FACTS DOCUMENT WITH SPOTTING'S NEWER ROWS (AD-15): for a market whose closed-hour row spotting wrote after
    the facts pass valued it, that row — so that the asset page shows the hour an alert read, not the hour before.
    `doc` unchanged when spotting wrote nothing."""
    try:
        closed = json.loads(Path(root).joinpath(*CLOSED_HOURS).read_text())
    except (OSError, ValueError):
        return doc
    rows, times = (closed or {}).get("markets") or {}, (closed or {}).get("at") or {}
    markets = dict(doc.get("markets") or {})
    #: A DOCUMENT DATED AS A WHOLE (no `at`): each market keeps the document's time
    at = dict(doc["at"]) if "at" in doc else {c: doc.get("t_ms") for c in markets}
    newer = False
    for coin, t in times.items():
        try:
            if coin in rows and int(t) > int(at.get(coin) if at.get(coin) is not None else -1):
                #: SPOTTING'S ROW WHOLE OR NOT AT ALL (adversarial review, then its correction's): a row missing a
                #: value the pass's has (a venue timed out during spotting's run) leaves the pass's row, dated as it
                #: is — never a hole, never an older value dated as the hour's
                old = markets.get(coin) or {}
                if _read(old) - _read(rows[coin] or {}):
                    continue
                row = dict(rows[coin])
                #: THE OTHER SOURCES' READS, which only the facts pass makes, kept
                if "src" not in row and "src" in old:
                    row["src"] = old["src"]
                markets[coin], at[coin], newer = row, int(t), True
        except (TypeError, ValueError):
            continue
    return dict(doc, markets=markets, at=at) if newer else doc


def load(root) -> dict:
    """The last pass's facts; `{}` before any or unreadable — every value then not read."""
    try:
        return json.loads((Path(root) / FILE).read_text())
    except (OSError, ValueError):
        return {}


def freshness(doc: dict, *, now_ms: int, listed=None) -> dict:
    """MARKETS' FRESHNESS, READ ONLY FROM WHAT THE PASS WROTE (`FILE`; framing 67, compromise 1: the background's one
    ceiling slows the pass — on Testnet to 61 a minute while a signed asset page is open): the pass it is from (`t_ms`,
    `complete`), the markets listed (`listed`, else the pass's universe), those with data (valued, `at`), those fresh
    (FRESH_MS), and the age of the newest and the oldest market's data, in seconds — None before any pass."""
    at = {c: int(t) for c, t in (doc.get("at") or {}).items() if isinstance(t, (int, float))}
    names = set(listed) if listed is not None else None
    universe = len(names) if names is not None else int(doc.get("universe") or 0)
    held = [c for c in at if names is None or c in names]
    ages = sorted(now_ms - at[c] for c in held)
    return {"pass_ms": doc.get("t_ms"), "complete": bool(doc.get("complete")), "listed": universe,
            "with_data": len(held), "coverage": round(len(held) / universe, 4) if universe else None,
            "fresh": sum(1 for a in ages if a <= FRESH_MS), "pending": len(doc.get("pending") or []),
            "late": len(doc.get("late") or []), "newest_s": ages[0] // 1000 if ages else None,
            "oldest_s": ages[-1] // 1000 if ages else None}


#: THE LAG'S TREND ACROSS PASSES: a change of the oldest market's age smaller than this, pass to pass, is stable
TREND_TOLERANCE_S = 300


def lag_trend(samples: list) -> str:
    """WHETHER MARKETS' LAG IS STABLE OR GROWING ACROSS SUCCESSIVE PASSES, from samples of `freshness` taken over time:
    for each pass seen (`pass_ms`), the smallest age of its oldest market — what that pass caught up to —; « growing »
    when it grows by more than TREND_TOLERANCE_S from each pass to the next, « shrinking » when it falls so, « stable »
    otherwise; « one pass seen » before two."""
    best: dict = {}
    for x in samples:
        if x.get("pass_ms") is not None and x.get("oldest_s") is not None:
            best[x["pass_ms"]] = min(best.get(x["pass_ms"], x["oldest_s"]), x["oldest_s"])
    lags = [best[k] for k in sorted(best)]
    if len(lags) < 2:
        return "one pass seen"
    steps = [b - a for a, b in zip(lags, lags[1:])]
    if all(d > TREND_TOLERANCE_S for d in steps):
        return "growing"
    if all(d < -TREND_TOLERANCE_S for d in steps):
        return "shrinking"
    return "stable"
