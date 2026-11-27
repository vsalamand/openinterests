"""MARKETS' HOURLY FACTS PASS — manual trade process mandate §1.5 and lot 3 (revision 6, §0quinquies.1, .11, .12): for
every market of the latest capture, each Context metric Markets offers, at each of its windows, valued by THE BUILDER'S
OWN FUNCTIONS (`evaluate.judge` on a `Reading`, as the engine and the preview read one) — never a definition of its own;
Volatility the one exception, no Builder element: the order size's own function (`VOLATILITY`).
Written to `markets-facts.json` under the root as the pass goes, each market with its own time, the markets
never valued and the oldest first (`run`); the minute's render and the desk read it.

What it reads (measured, A5 — `openinterests-reviews/43-manual-trade-process/A5-MEASURE.md`): Hyperliquid's closed 1h,
4h and 12h candles of each market, kept per market and interval (`KEEP`) and read again from their last candle only once
it has closed — one request each, about 20 of the shared quota's weight —; its Daily candles from the engine's own
cache (`daily_cache`); Binance's spot candles (the spot CVD and volume), one request per interval; the perps' CVD and
its share of volume (metrics mandate §1.2) from Hyperliquid's own trades, the collector's verified hours (`perp_flow`). Paced by the shared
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
from . import perp_flow
from openinterests.ideas.strategies import evaluate as ev

FILE = "markets-facts.json"
#: THE CANDLES KEPT PER MARKET AND INTERVAL, enough for the Builder's indicators (`indicators.WINDOW`, 300) and for
#: a change over two weeks of 1h candles (Volume % 7d, lot L2: 2 × 168 + 1)
KEEP = 340
#: MORE KEPT ON THE HOURS (Trade Ideas mandate §5.5): 720 closed hours for VWAP 30D
KEEP_OF = {"1h": 721}
#: THE DAILY HISTORY THE LEVELS READ (§5.5): 200 weeks for EMA 200 · 1W — reached market by market at its weekly
#: renewal (`RENEW_PER_PASS`), never read again all at once; the 800 days of before otherwise
LONG_DAYS, DAYS = 1_500, 800
CACHE = Path("markets-facts") / "candles"


def keep(interval: str) -> int:
    return KEEP_OF.get(interval, KEEP)
#: A SERIES READ WHOLE AGAIN AFTER A WEEK, whatever its tail said — at most `RENEW_PER_PASS` markets a pass, its Daily
#: included, so the renewal of a universe filled in one evening spreads over many passes instead of weighing on one.
#: THE FEWEST THAT RENEW EVERY MARKET WITHIN ITS WEEK (the coordinator, 2026-11-24): 356 markets over 168 passes a week
#: need 2.1 a pass; one pass in four renewing nothing (incomplete before reaching them), 2.8 — so 3. Seven was the
#: heavy hour's ceiling (2026-11-03: 30 left 0.8 minute of margin, 10 left 3, 7 since the Daily renewal reads 1 500
#: days), each renewal 124 of weight the pass now needs; a universe filled in one evening renewed over about 5 days,
#: its tails serving meanwhile
REFRESH_MS = 7 * 86_400_000
RENEW_PER_PASS = 3
H = 3_600_000
#: COVERAGE (review of 2026-11-02): a market's facts are fresh for `FRESH_MS` from their own time — Markets'
#: `columns.FACTS_FRESH_MS`, the same —; a market without fresh facts for `LATE_MS` is late, and the pass says it
FRESH_MS = 2 * H
LATE_MS = 3 * H
#: THE DOCUMENT IS PUBLISHED EVERY `PUBLISH_EVERY` MARKETS, so that an interrupted pass keeps what it read and a market
#: valued is in Markets within minutes (measured 2026-11-03: by 25, the stale count fell in steps of 25)
PUBLISH_EVERY = 5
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
#: « 4h » IS THE LAST 4 HOURS (D5, validated by Vincent 2026-11-09): every change and every sum of Markets over the last
#: N closed hours — Markets' own definition; the strategies keep theirs (the Builder's judge, untouched)
HOURS = {"1h": 1, "4h": 4, "24h": 24, "7d": 168}
#: each metric over its windows: Hyperliquid's 1h candles (price, volume), Binance's spot 1h rows, Hyperliquid's flow
CANDLE_HOURS = {"price_change": ("1h", "4h", "24h", "7d"), "volume_change": ("1h", "4h", "24h", "7d"),
                "volume_usd": ("1h", "4h", "7d")}
SPOT_HOURS = {"spot_volume_change": ("1h", "4h", "24h", "7d"), "spot_cvd": ("1h", "4h", "24h", "7d"),
              "spot_cvd_pct": ("1h", "4h", "24h", "7d"), "volume_spot": ("1h", "4h", "24h", "7d")}
PERPS_HOURS = ("1h", "4h", "24h", "7d")
#: THE READS, LONGER, NEVER MORE: the spot over 15 days (two weeks for Spot volume % 7d) — one request, under 1 000
#: rows —; Hyperliquid's flow over 8 days, the collector's files
SPOT_DAYS, PERPS_DAYS = 15, 8
#: VOLUME × (metrics mandate rev. 3, §1.3): the perps' volume of the period against its usual for this market — in 1h,
#: 4h and 24h each closed hour against the median of the same UTC hour on the days of the same kind AS THAT HOUR
#: (Monday to Friday, or Saturday and Sunday) among the `USUAL_DAYS` before, at least `USUAL_MIN` of them; in 7d the
#: last 168 hours against the median of the `WEEK_BLOCKS` closed 7-day blocks before (Daily candles), at least
#: `WEEK_MIN`. Volume × close, numerator and denominator alike; the 1h candles kept suffice (24 + 13 × 24 ≤ `KEEP`)
VOLUME_X = ("1h", "4h", "24h", "7d")
USUAL_DAYS, USUAL_MIN = 13, 3
WEEK_BLOCKS, WEEK_MIN = 12, 6
DAY = 24 * H
#: kept for the reading of a former version: the perps' windows by their candles
PERPS_WINDOWS = {"4h": ("1h", 4), "24h": ("1h", 24)}


# -- the candles kept ----------------------------------------------------------------------------------------------

def _path(root, coin: str, interval: str) -> Path:
    from openinterests.market.chart import _safe
    return Path(root) / CACHE / interval / f"{_safe(coin)}.json.gz"


def _load(root, coin, interval) -> "dict | None":
    try:
        with gzip.open(_path(root, coin, interval), "rt") as f:
            doc = json.load(f)
        doc["rows"] = [{k: (D(v) if k in "ohlcv" else v) for k, v in r.items()} for r in doc["rows"]]
        return doc
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _save(root, coin, interval, rows: list, full_ms: int) -> None:
    p = _path(root, coin, interval)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.tmp")
    #: ONE WRITE (2026-11-15): `json.dump` into the gzip file wrote each token apart — half of the heavy hour's time
    text = json.dumps({"full_ms": full_ms, "rows": [{k: (str(v) if k in "ohlcv" else v) for k, v in r.items()}
                                                    for r in rows[-keep(interval):]]}, separators=(",", ":"))
    with gzip.open(tmp, "wt") as f:
        f.write(text)
    os.replace(tmp, p)


def kept(root, coin: str, interval: str, *, now_ms: int, read, renew: bool = True) -> list:
    """THE CLOSED CANDLES OF `coin` ON `interval`, the last `KEEP`: from the series kept when its last candle is the one
    closed last; its tail read and appended once a newer one has closed (the overlap must be the same candles, else the
    whole series is read again); read whole when missing or a week old (`renew`; otherwise its tail still serves). A
    read that fails raises `cd.Unavailable`."""
    step = cd.INTERVAL_MS[interval]
    last_closed = now_ms // step * step - step
    doc = _load(root, coin, interval)
    if doc and doc["rows"] and (not renew or now_ms - doc["full_ms"] < REFRESH_MS):
        rows = doc["rows"]
        if rows[-1]["t"] >= last_closed:
            return rows
        tail = read(coin, interval, rows[-1]["t"], now_ms)
        same = {r["t"]: r for r in tail}
        if rows[-1]["t"] in same and same[rows[-1]["t"]] == rows[-1]:
            rows = rows + [r for r in tail if r["t"] > rows[-1]["t"]]
            _save(root, coin, interval, rows, doc["full_ms"])
            return rows[-keep(interval):]
    rows = read(coin, interval, now_ms - (KEEP + 2) * step, now_ms)
    #: A SERIES KEPT LONGER (`KEEP_OF`) GROWS BY ITS TAILS, never by a longer read: its renewal reads the `KEEP` last
    #: candles, as before, and keeps the older ones it held — the pass's weight unchanged (the heavy hour's simulation)
    if interval in KEEP_OF and doc and doc["rows"] and rows and doc["rows"][-1]["t"] >= rows[0]["t"] - step:
        rows = [r for r in doc["rows"] if r["t"] < rows[0]["t"]] + rows          # only when they meet: no hole
    _save(root, coin, interval, rows, now_ms)
    return rows[-keep(interval):]


# -- the longer tails composed from the hours kept (framing 68, step α) ----------------------------------------------

#: THE INTERVALS COMPOSED FROM THE 1H SERIES KEPT, their candles so many hours; a tail at most so many candles (the
#: pass's tails; the Daily cache's three days) — more is a history, REST's
COMPOSED = {"4h": 4, "12h": 12, "1d": 24}
TAIL_CANDLES = 4


def composing(root, read):
    """THE PASS'S `read`, ITS 4H, 12H AND DAILY TAILS COMPOSED FROM ITS OWN 1H SERIES, READ BY REST (the coordinator's
    decision of 2026-11-24: the market data leaves the trading minute): the 1h kept brought up to its last closed hour
    (`kept`, the read the pass makes anyway, only earlier for the Daily's first reads), then each closed candle of the
    span answered as the cache keeps it when it does (its overlap meets itself: never a re-read for a volume written
    otherwise; a REST correction of it seen at the weekly renewal), else composed from its hours (`candles.compose`).
    REST reads, exactly as before, a history (more than `TAIL_CANDLES`), a span with nothing closed, an hour missing
    from the series (a market listed inside the interval: never a candle composed short), an interval without a trade,
    a 1h series that cannot be read. No WebSocket in the path, no switch."""
    from . import daily_cache

    def kept_rows(coin, interval):
        if interval == "1d":
            doc = daily_cache._load(root, coin)
        else:
            doc = _load(root, coin, interval)
        return {r["t"]: r for r in (doc or {}).get("rows") or ()}

    def wrapped(coin, interval, start, now, **k):
        if interval not in COMPOSED:
            return read(coin, interval, start, now, **k)
        step = cd.INTERVAL_MS[interval]
        first, last = start // step * step, (now - step) // step * step
        if not 1 <= (last - first) // step + 1 <= TAIL_CANDLES:
            return read(coin, interval, start, now, **k)
        try:
            hours = {r["t"]: r for r in kept(root, coin, "1h", now_ms=now, read=read, renew=False)}
        except cd.Unavailable:
            return read(coin, interval, start, now, **k)
        mine, out = kept_rows(coin, interval), []
        for t in range(first, last + 1, step):
            if t in mine:
                out.append(mine[t])
                continue
            them = [hours.get(h) for h in range(t, t + step, H)]
            candle = None if None in them else cd.compose(them, t)
            if candle is None:
                return read(coin, interval, start, now, **k)
            out.append(candle)
        return out
    return wrapped


# -- one market's facts --------------------------------------------------------------------------------------------

def _perps_usd(rows: dict, interval: str, n: int, end_ms: int) -> "D | None":
    step = binance.STEP[interval]
    want = [end_ms // step * step - (i + 1) * step for i in range(n)]
    if not all(t in rows for t in want):
        return None
    return sum((rows[t] for t in want), D(0))


def _hours(end: int, n: int, *, back: int = 0) -> list:
    """The open times of the `n` closed hours before `end` (and, `back` windows earlier, the ones before them)."""
    return [end - (back * n + i + 1) * H for i in range(n)][::-1]


def _weekend(t: int) -> bool:
    """Is the UTC day of `t` a Saturday or a Sunday? (1970-01-01 was a Thursday.)"""
    return (t // DAY + 3) % 7 >= 5


def _median(xs: list) -> D:
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def volume_x(usd_at: dict, end: int, n: int) -> tuple:
    """`(ratio, "")` or `(None, why)`: the `n` closed hours before `end` over the sum of their usuals — each hour's the
    median of the same UTC hour on the days of the same kind as that hour, among the `USUAL_DAYS` before (§1.3)."""
    now_sum = usual_sum = D(0)
    for t in _hours(end, n):
        if t not in usd_at:
            return None, "an hour missing in the window"
        same = [usd_at[u] for u in (t - d * DAY for d in range(1, USUAL_DAYS + 1))
                if u in usd_at and _weekend(u) == _weekend(t)]
        if len(same) < USUAL_MIN:
            return None, f"fewer than {USUAL_MIN} comparable hours in two weeks"
        now_sum += usd_at[t]
        usual_sum += _median(same)
    if not usual_sum:
        return None, "no usual volume"
    return now_sum / usual_sum, ""


def volume_x_week(usd_at: dict, daily, end: int) -> tuple:
    """`(ratio, "")` or `(None, why)`: the last 168 closed hours over the median of the `WEEK_BLOCKS` closed 7-day
    blocks of Daily candles before them, without overlap (§1.3)."""
    hours = _hours(end, 168)
    if not all(t in usd_at for t in hours):
        return None, "an hour missing in the window"
    if isinstance(daily, str) or not daily:
        return None, daily if isinstance(daily, str) else "no Daily candles"
    by_day = {int(k["t"]): k["v"] * k["c"] for k in daily}
    edge = hours[0] // DAY * DAY
    blocks = []
    for b in range(WEEK_BLOCKS):
        days = [edge - (b * 7 + i + 1) * DAY for i in range(7)]
        if all(d in by_day for d in days):
            blocks.append(sum((by_day[d] for d in days), D(0)))
    if len(blocks) < WEEK_MIN:
        return None, f"fewer than {WEEK_MIN} weeks before"
    usual = _median(blocks)
    if not usual:
        return None, "no usual volume"
    return sum((usd_at[t] for t in hours), D(0)) / usual, ""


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


def facts_of(r: ev.Reading, perps: "dict | str" = "not read") -> tuple:
    """`({metric: {window: value}}, {metric|window: why})` for one market's reading: the indicators as the Builder's
    judge gives them; every change and every sum over the last N closed hours (D5) — an hour missing makes the value
    absent with its reason, never a shorter window."""
    out, why = {}, {}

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
                put(m, w, (by[now_[-1]]["c"] / by[end - (n + 1) * H]["c"] - 1) * 100)
            elif m == "volume_usd":
                put(m, w, usd(now_))
            elif usd(before):
                put(m, w, (usd(now_) / usd(before) - 1) * 100)
            else:
                why[f"{m}|{w}"] = "no volume in the window before"
    #: VOLUME × (§1.3): Hyperliquid's 1h candles, its Daily for 7d
    usd_at = {t: k["v"] * k["c"] for t, k in by.items()}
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
    for m, windows in SPOT_HOURS.items():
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
            elif m == "spot_cvd":
                put(m, w, sum((rows[t][2] for t in now_), D(0)))
            elif m == "spot_cvd_pct":
                if vol:
                    put(m, w, sum((rows[t][2] for t in now_), D(0)) / vol * 100)
                else:
                    why[f"{m}|{w}"] = "no spot volume in the window"
            else:
                prev = sum((rows[t][1] for t in before), D(0))
                if prev:
                    put(m, w, (vol / prev - 1) * 100)
                else:
                    why[f"{m}|{w}"] = "no spot volume in the window before"
    #: HYPERLIQUID'S OWN FLOW, 1H ROWS {open: (delta $, volume $, volume in base units)} (`perp_flow`; Vincent,
    #: 2026-11-27): the perps' CVD over the last N closed hours, and ITS SHARE OF THE VOLUME OF THE SAME HOURS (§1.2) — A
    #: RATIO, Σ delta ÷ Σ volume, as the spot's. EACH HOUR VERIFIED ONCE MORE AGAINST THE 1H CANDLE THIS PASS READ
    #: ITSELF: its volume equal to the flow's, else a hole; A WINDOW ONLY WHEN EVERY HOUR OF IT IS VERIFIED, never a part
    #: presented as the whole. A row of two (a former reader's, `(delta $, volume $)`) or one (`delta $`) is not checked
    p1 = perps.get("1h") if isinstance(perps, dict) else perps

    def verified(t):
        x = p1.get(t)
        if x is None:
            return False
        if not isinstance(x, tuple) or len(x) < 3:
            return True
        return t in by and by[t]["v"] == x[2]
    for w in PERPS_HOURS:
        now_ = _hours(end, HOURS[w])
        if not isinstance(p1, dict) or not all(verified(t) for t in now_):
            why[f"cvd_perps|{w}"] = why[f"cvd_perps_pct|{w}"] = p1 if isinstance(p1, str) else "an hour missing in the window"
            continue
        got = [p1[t] for t in now_]
        delta = sum((x[0] if isinstance(x, tuple) else x for x in got), D(0))
        put("cvd_perps", w, delta)
        vol = sum((x[1] for x in got), D(0)) if all(isinstance(x, tuple) for x in got) else None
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
    s = binance.symbol(coin)
    if s is None:
        raise binance.Unavailable(f"no {binance.NAME} equivalent")
    step = binance.STEP[interval]
    try:
        rows = (get or binance._get)(f"{binance.KLINES}?symbol={s}&interval={interval}&startTime={start_ms}"
                                     f"&endTime={end_ms - 1}&limit=1500")
        return {int(x[0]): (2 * D(x[10]) - D(x[7]), D(x[7])) for x in rows if int(x[0]) + step <= end_ms}
    except (OSError, ValueError, KeyError, IndexError, TypeError, ArithmeticError) as exc:
        raise binance.Unavailable(f"{binance.NAME} {s} klines not served ({type(exc).__name__})") from None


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
            perps_rows=None, renew: bool = True) -> tuple:
    """`(Reading, perps)`: one market's candles — Hyperliquid's 1h, 4h, 12h kept (`kept`), its Daily from the engine's
    cache —, Binance's spot rows and USDⓈ-M rows; a read that fails is its reason, never a guess."""
    H4 = 4 * H

    def get(fn, *a, **k):
        try:
            return fn(*a, **k)
        except (cd.Unavailable, binance.Unavailable) as exc:
            return str(exc)
    #: THE READS UNCHANGED (lot L3): the 12h kept, its cost the one the pass's deadline was measured on — its values
    #: retired from Markets, not its read; removing it is its own change, measured
    c1, c4, c12 = (get(kept, root, coin, iv, now_ms=now_ms, read=read, renew=renew) for iv in ("1h", "4h", "12h"))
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
    #: THE PERPS' FLOW, HYPERLIQUID'S OWN (`perp_flow`, the collector's verified hours; Vincent, 2026-11-27) — Binance
    #: USDⓈ-M's no longer read
    perps = {"1h": get(perps_rows or perp_flow.reader(root), coin, "1h", now_ms - PERPS_DAYS * 86_400_000, now_ms)}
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


def run(root, coins, *, now_ms: int, read, daily_read, spot_rows=binance.spot_rows, perps_rows=None,
        sources=None, readers=None, stop=lambda: False, progress=lambda coin: None,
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
    #: ONE READER OF HYPERLIQUID'S FLOW FOR THE WHOLE PASS: its files read once, then only what was added
    perps_rows = perps_rows or perp_flow.reader(root)
    readers = readers or ms.READERS
    coins = list(dict.fromkeys(coins))
    prev = load(root)
    #: A DOCUMENT WRITTEN BEFORE THE TIMES PER MARKET: its markets at its time
    at = prev.get("at") if "at" in prev else {c: prev.get("t_ms") for c in {**(prev.get("markets") or {}),
                                                                           **(prev.get("unknown") or {})}}
    at = {c: int(t) for c, t in (at or {}).items() if c in coins and t is not None}
    markets = {c: v for c, v in (prev.get("markets") or {}).items() if c in coins}
    unknown = {c: v for c, v in (prev.get("unknown") or {}).items() if c in coins}
    seen = {c: int(t) for c, t in (prev.get("seen") or {}).items() if c in coins}
    for c in coins:
        seen.setdefault(c, int(now_ms))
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
        p = Path(root) / FILE
        tmp = p.with_name(f".{p.name}.tmp")
        tmp.write_text(json.dumps(doc, separators=(",", ":")))
        os.replace(tmp, p)
        return doc

    order = sorted(coins, key=lambda c: (at.get(c, -1), c))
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
    for coin in order:
        if stop():
            break
        t = instant()
        renew = state["renewals"] < renew_per_pass and renewal_due(root, coin, now_ms=t)
        try:
            r, perps = reading(root, coin, now_ms=now_ms if at_start else t, read=read, daily_read=daily_read,
                               spot_rows=spot_rows, perps_rows=perps_rows, renew=renew)
            if at_start:
                #: ITS CANDLES CLOSED AT THE PASS'S START, ITS JUDGMENT AT ITS OWN INSTANT (Codex's review of 6b0adf0f):
                #: the trade ideas' window (`receivable`) and their `judged_at_ms` read `at_ms` — never antedated
                r = dataclasses.replace(r, at_ms=t)
            got, why = facts_of(r, perps)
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
        markets.pop(coin, None)
        unknown.pop(coin, None)
        if got:
            markets[coin] = got
        if why:
            unknown[coin] = why
        at[coin] = t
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
    state["complete"] = state["done"] == len(coins)
    return publish()


def engine_reading(root, *, now_s: float, who: str = "strategies", within_s: float = 60) -> bool:
    """HAS THE ENGINE READ IN THE LAST MINUTE? — its pass or a scan asked from the page (the shared read ledger,
    `candles.SharedPacer`): the facts pass yields to it entirely (review of 2026-11-02, the engine's priority)."""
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
            if d.get("who") == who:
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
