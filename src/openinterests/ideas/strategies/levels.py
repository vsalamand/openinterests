"""THE KEY-LEVEL MATRIX (mandate §5.2): six timeframes × seven elements, from the contract's
own Hyperliquid candles, CLOSED at the instant.

- 4H (4h candles), Daily (UTC day), Weekly (ISO week from Monday 00:00 UTC), Monthly,
  Quarterly, Yearly (calendar, UTC) — the last four from Daily candles plus the current
  day's closed 4h candles;
- Open, Current High, Current Low, Current Mid, Previous High, Previous Low, Previous Mid;
  Mid = (High + Low) / 2;
- « current » is the period holding the last closed 4h candle, from closed candles only;
  « previous » is the closed period before it; at a 4h close the 4H « current » is the
  candle that just closed;
- every value carries its period, the date of its extreme (its origin) and its state:
  EVOLVING (the period is still open; its Open is fixed once it opened) or CLOSED; a
  contract without a closed previous period has its previous elements UNDECIDABLE.

Nothing here reads a file or the network.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

D = Decimal
DAY, H4 = 86_400_000, 14_400_000
TIMEFRAMES = ("4H", "Daily", "Weekly", "Monthly", "Quarterly", "Yearly")
ELEMENTS = ("open", "cur_high", "cur_low", "cur_mid", "prev_high", "prev_low", "prev_mid")
NAMES = {"open": "Open", "cur_high": "Current High", "cur_low": "Current Low", "cur_mid": "Current Mid",
         "prev_high": "Previous High", "prev_low": "Previous Low", "prev_mid": "Previous Mid"}
EVOLVING, CLOSED, UNDECIDABLE = "evolving", "closed", "undecidable"


def _utc(ms: int) -> datetime:
    return datetime.fromtimestamp(ms / 1000, timezone.utc)


def _ms(dt: datetime) -> int:
    return int(dt.timestamp() * 1000)


def period_start(tf: str, ms: int) -> int:
    """The opening of the `tf` period holding instant `ms` (UTC)."""
    if tf == "4H":
        return ms // H4 * H4
    d = _utc(ms // DAY * DAY)
    if tf == "Daily":
        return _ms(d)
    if tf == "Weekly":
        return _ms(d) - d.weekday() * DAY
    month = {"Monthly": d.month, "Quarterly": (d.month - 1) // 3 * 3 + 1, "Yearly": 1}[tf]
    return _ms(d.replace(month=month, day=1))


def _extremes(candles: list) -> tuple:
    hi = max(candles, key=lambda k: (k["h"], -k["t"]))
    lo = min(candles, key=lambda k: (k["l"], k["t"]))
    return (hi["h"], hi["t"]), (lo["l"], lo["t"])


def _cell(value, origin, period, state) -> dict:
    return {"value": value, "origin_ms": origin, "period": period, "state": state}


def matrix(daily: list, four_hours: list, *, at_ms: int) -> dict:
    """{timeframe: {element: cell}} at instant `at_ms`, a cell being {value, origin_ms,
    period: (start, end), state}; an element without its data is {state: undecidable}."""
    d = [k for k in daily if k["t"] + DAY <= at_ms]
    f = [k for k in four_hours if k["t"] + H4 <= at_ms]
    if not f:
        return {tf: {e: {"state": UNDECIDABLE} for e in ELEMENTS} for tf in TIMEFRAMES}
    last = f[-1]
    out = {}
    for tf in TIMEFRAMES:
        if tf == "4H":
            cur, start, end = [last], last["t"], last["t"] + H4
            prev = [f[-2]] if len(f) > 1 else []
            prev_period = (start - H4, start)
            state = CLOSED
        else:
            start = period_start(tf, last["t"])
            end = _next(tf, start)
            today = last["t"] // DAY * DAY
            cur = [k for k in d if start <= k["t"] < today] + [k for k in f if k["t"] >= today]
            prev_start = period_start(tf, start - 1)
            prev = [k for k in d if prev_start <= k["t"] < start]
            prev_period = (prev_start, start)
            state = EVOLVING if end > at_ms else CLOSED
            if prev and prev[0]["t"] > prev_start:          # the contract listed inside it
                prev = []
        (ch, cht), (cl, clt) = _extremes(cur)
        row = {"open": _cell(cur[0]["o"], cur[0]["t"], (start, end), state),
               "cur_high": _cell(ch, cht, (start, end), state), "cur_low": _cell(cl, clt, (start, end), state),
               "cur_mid": _cell((ch + cl) / 2, None, (start, end), state)}
        if prev:
            (ph, pht), (pl, plt) = _extremes(prev)
            row.update(prev_high=_cell(ph, pht, prev_period, CLOSED), prev_low=_cell(pl, plt, prev_period, CLOSED),
                       prev_mid=_cell((ph + pl) / 2, None, prev_period, CLOSED))
        else:
            row.update({e: {"state": UNDECIDABLE, "reason": "no closed previous period in the contract's history"}
                        for e in ("prev_high", "prev_low", "prev_mid")})
        out[tf] = row
    return out


#: THE CHART'S KEY LEVELS (framing 88, the asset page for deciding a trade, lot 3: the indicator Key levels): yesterday's,
#: last week's and last month's highs and lows (C23), under TradingView's short names. BY THE CLOCK IN UTC, as TradingView's (review of
#: eaa9ed4d: the matrix's « previous » follows the last closed 4h candle, so from 00:00 to 04:00 UTC its previous day
#: is the day before yesterday): yesterday is the UTC day before the one holding `at_ms`, at any hour
KEY_LEVELS = (("PDH", "Daily", "prev_high"), ("PDL", "Daily", "prev_low"),
              ("PWH", "Weekly", "prev_high"), ("PWL", "Weekly", "prev_low"),
              ("PMH", "Monthly", "prev_high"), ("PML", "Monthly", "prev_low"))


def key_levels(daily: list, four_hours: list, *, at_ms: int) -> list:
    """`[{name, price}]`: the high and low of the UTC day, the ISO week and the month before the ones holding `at_ms`, from closed
    Daily candles; a period the candles do not cover from its start left out — never guessed. `four_hours` is unused,
    kept for the callers' one read."""
    closed = [k for k in daily if k["t"] + DAY <= at_ms]
    out = []
    for tf, high, low in (("Daily", "PDH", "PDL"), ("Weekly", "PWH", "PWL"), ("Monthly", "PMH", "PML")):
        start = period_start(tf, at_ms)
        prev_start = period_start(tf, start - 1)
        prev = [k for k in closed if prev_start <= k["t"] < start]
        if not prev or prev[0]["t"] > prev_start:
            continue
        (ph, _), (pl, _) = _extremes(prev)
        out += [{"name": high, "price": str(ph)}, {"name": low, "price": str(pl)}]
    return sorted(out, key=lambda x: [n for n, _tf, _e in KEY_LEVELS].index(x["name"]))


def _next(tf: str, start: int) -> int:
    if tf == "Daily":
        return start + DAY
    if tf == "Weekly":
        return start + 7 * DAY
    d = _utc(start)
    months = {"Monthly": 1, "Quarterly": 3, "Yearly": 12}[tf]
    m = d.month - 1 + months
    return _ms(d.replace(year=d.year + m // 12, month=m % 12 + 1, day=1))


def compare(level: "dict", closes: list, comparison: str, value=None) -> "bool | None":
    """The 4h close against a level: above, below, within x % of, crossed up, crossed down
    — a crossing compares the last two 4h closes with the level as it stood at each
    (`level` then a pair: (before, now)). None when the level is undecidable."""
    if comparison in ("crossed_up", "crossed_down"):
        before, now = level
        if before.get("state") == UNDECIDABLE or now.get("state") == UNDECIDABLE or len(closes) < 2:
            return None
        a, b = closes[-2], closes[-1]
        if comparison == "crossed_up":
            return a <= before["value"] and b > now["value"]
        return a >= before["value"] and b < now["value"]
    if level.get("state") == UNDECIDABLE:
        return None
    c, v = closes[-1], level["value"]
    if comparison == "closes_above":
        return c > v
    if comparison == "closes_below":
        return c < v
    if comparison == "within_pct":
        return abs(c / v - 1) <= D(value) / 100
    raise ValueError(comparison)


#: THE AUTOMATIC KEY LEVEL (Vincent, 2026-10-27; Playbook v15): the references it chooses among — a period's Open,
#: Previous High and Previous Low, of the periods STRICTLY LONGER than the setup's unit. A lot's scope, said as one:
#: no Current (it moves during the wait), no Mid, no EMA, pivot or B; nearness is a rule, not a proof of importance
KEY_ELEMENTS = ("open", "prev_high", "prev_low")
KEY_PERIODS = {"1h": TIMEFRAMES[0:], "4h": TIMEFRAMES[1:], "Daily": TIMEFRAMES[2:]}


def key_references(daily, four_hours, *, at_ms: int, setup_unit: str) -> tuple:
    """THE ADMISSIBLE REFERENCES KNOWN AT `at_ms` — `([(value, period, element, origin_ms), …], why)`; `why` names
    the first one not known: then nothing is chosen, and « no key level » is never said (independent review of
    #1093; Vincent, 2026-10-27):
    - EVERY CANDLE ITS WINDOW NEEDS IS SERVED: a previous period's every Daily candle; an Open's first day — its Daily
      candle, or the day's first 4h candle when the period opened today; a previous 4H, the 4h candle just before. A
      missing one makes the reference unknown, its day said;
    - NO PERIOD IS EVER PROVEN ABSENT: a venue's first candle, or the date a read was asked from, does not establish
      when a contract was listed, and no independent listing fact is recorded — a period the history served does not
      reach is unknown."""
    if isinstance(daily, str) or isinstance(four_hours, str):
        return [], daily if isinstance(daily, str) else four_hours
    m = matrix(daily, four_hours, at_ms=at_ms)
    f = [k for k in four_hours if k["t"] + H4 <= at_ms]
    if not f:
        return [], "4h candles not served"
    days = {k["t"] for k in daily if k["t"] + DAY <= at_ms}
    first, today, fours = (min(days) if days else None), f[-1]["t"] // DAY * DAY, {k["t"] for k in f}

    def hole(a: int, b: int) -> "int | None":
        """The first day of [a, b) without its Daily candle."""
        return next((t for t in range(a, b, DAY) if t not in days), None)

    def day(t: int) -> str:
        return _utc(t).strftime("%Y-%m-%d")
    out = []
    for tf in KEY_PERIODS[setup_unit]:
        if tf == "4H":
            last = f[-1]
            out.append((D(str(last["o"])), tf, "open", int(last["t"])))
            if len(f) < 2 or f[-2]["t"] != last["t"] - H4:
                return out, f"4h candle missing at {_utc(last['t'] - H4):%Y-%m-%d %H:%M} UTC"
            for el in ("prev_high", "prev_low"):
                out.append((D(str(m[tf][el]["value"])), tf, el, int(m[tf][el]["period"][0])))
            continue
        start = period_start(tf, f[-1]["t"])
        prev_start = period_start(tf, start - 1)
        for el in KEY_ELEMENTS:
            #: the window this reference reads, from its period's first day
            a, b = (start, start + DAY) if el == "open" else (prev_start, start)
            if el == "open" and start == today:
                if today not in fours:
                    return out, f"4h candle missing at {day(today)} 00:00 UTC"
            elif first is None or first > a:
                return out, f"{tf} · {NAMES[el]} unknown · history not covering it"
            elif hole(a, b) is not None:
                return out, f"Daily candle missing on {day(hole(a, b))}"
            cell = m[tf][el]
            if cell.get("state") == UNDECIDABLE:
                return out, f"{tf} · {NAMES[el]} unknown · {cell.get('reason') or 'not computed'}"
            out.append((D(str(cell["value"])), tf, el, int(cell["period"][0])))
    return out, None
