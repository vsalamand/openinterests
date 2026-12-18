"""THE MARKET MAP (epic-pre-order-review, technical design 2.0.0, S1.2; contract `market_map`): what the review reads of
one market at one closed hour, computed once per coin and close and shared by every ticket and every account. Market
level, no address.

Pure over the series given as of `close_ms` (spine AD-51): no clock, no file, no network, as `spotting.detect`. Every
notion is the product's own, imported, never copied (AD-32, AD-63):
- the key levels in force, `detect.levels_at` (`levels.key_levels`); swept when a closed 1h candle of their current
  period traded through them, reclaimed when `detect` found a « swept then reclaimed » event naming them in it (AD-65);
- the strict swing pivots on 1h and 4h, `sweep.pivots` at strength 2 over the last 72 closed candles of the unit, kept
  unswept, and the equal highs and lows within 0.1 ATR 14 1h (AD-64, `preorder.rules`);
- ATR 14 (Wilder, `indicators.atr_last` on the last `indicators.WINDOW` closed candles) on 1h, 4h, 1D and 1W (the
  weeks of `markets_facts.weeks`), the median of the 1h ATR over the kept hours (`indicators.atr_series`);
- the Volatility tile's figure and Data's averages, `markets_facts.levels_of` (the one `interpretation.volatility_x`
  calls, AD-70);
- the 4h and 1D states, `interpretation.market_state` and `interpretation.state` as the history reads them
  (`account.context`), their ADX, and their names against each side, `profiles.trend_name`; BTC's the same;
- the funding rate in force for the hour (`kept_series`' funding in force, else the last paid rate).

Each series carries its state in `inputs` (AD-37): « not read » when absent or older than twice its freshness bound
(PO-REQ-32). A value is computed from what was read and never guessed; the facts read `inputs` before using it."""
from __future__ import annotations

import statistics
from decimal import Decimal as D

from openinterests.account import profiles
from openinterests.ideas import indicators
from openinterests.ideas.strategies import evaluate, levels as key_levels, sweep
from openinterests.market import interpretation, market_reading, markets_facts, readings
from openinterests.market.series_break import since_break
from openinterests.preorder import rules
from openinterests.spotting import detect

H, H4, DAY = 3_600_000, 4 * 3_600_000, 86_400_000
#: THE MAP'S SHAPE, written in every map and its cache: a cache of another version is built again (2: the 72 hours'
#: extremes, 2026-12-18)
VERSION = 2
#: THE SERIES A MAP READS, BY THE NAME THE « NOT READ » ROW SAYS
CANDLES, CANDLES_4H, DAILY, FUNDING, LEVELS, BTC = "Candles", "4h candles", "Daily candles", "Funding", "Levels", "BTC"
READ, NOT_READ = "read", "not_read"
#: THE CANDLE UNITS, their length, and the freshness bound of each (PRD « Sources », 1: the last closed candle)
STEP = {"1h": H, "4h": H4, "1d": DAY}
#: THE FUNDING'S FRESHNESS BOUND (PRD « Sources », 5: funding kept hourly)
FUNDING_BOUND_MS = H
#: A SERIES OLDER THAN TWICE ITS BOUND IS NOT READ (PO-REQ-32)
STALE_TIMES = 2
ATR_N = 14
#: THE HOURS THE 1H ATR'S MEDIAN IS TAKEN OVER: the kept 721 closed hours (`kept_candles.KEEP_OF`), 30 days (AD-70)
MEDIAN_HOURS = 721
#: THE EVENTS THE MAP CARRIES: `detect`'s level events of the last 24 hours (contract `market_map.events`)
EVENT_KINDS = (detect.RECLAIM, detect.BREAK_HOLD)
EVENTS_MS = DAY
#: THE AVERAGES, in Data's order (`readings.LEVELS`)
AVERAGES = readings.LEVELS


def _s(x) -> "str | None":
    return None if x is None else str(x)


def _closed(cs, step: int, close_ms: int) -> list:
    """The candles of a series closed by `close_ms`, oldest first; [] for a series not read."""
    if isinstance(cs, str) or not cs:
        return []
    return sorted((k for k in cs if int(k["t"]) + step <= close_ms), key=lambda k: int(k["t"]))


def _fresh(state_of_last: "int | None", bound: int, due: int, why_absent: str) -> dict:
    """`{state, age_s, why}` of a series whose newest value is for `state_of_last` (ms), due at `due`."""
    if state_of_last is None:
        return {"state": NOT_READ, "age_s": None, "why": why_absent}
    age = max(0, due - state_of_last)
    if age >= STALE_TIMES * bound:
        return {"state": NOT_READ, "age_s": age // 1000,
                "why": f"newest {age // 1000} s before the close, past twice its bound of {bound // 1000} s"}
    return {"state": READ, "age_s": age // 1000, "why": None}


def candles_input(cs, unit: str, close_ms: int) -> dict:
    """A candle series' state at `close_ms`: its last closed candle due at the unit's last close."""
    if isinstance(cs, str):
        return {"state": NOT_READ, "age_s": None, "why": cs}
    step = STEP[unit]
    got = _closed(cs, step, close_ms)
    return _fresh(int(got[-1]["t"]) + step if got else None, step, close_ms // step * step,
                  f"no closed {unit} candle kept")


def _atr(cs: list) -> "D | None":
    try:
        return indicators.atr_last(cs[-indicators.WINDOW:], ATR_N)
    except indicators.TooShort:
        return None


def atr_median(hours: list) -> "D | None":
    """THE 1H ATR'S MEDIAN OVER THE KEPT HOURS (AD-70): the median of Wilder's ATR 14 after each of them; None when fewer
    than `MEDIAN_HOURS` are kept — never a shorter window."""
    if len(hours) < MEDIAN_HOURS:
        return None
    return statistics.median(indicators.atr_series(hours[-MEDIAN_HOURS:], ATR_N))


def averages_and_volatility(coin: str, daily: list, hours: list, close_ms: int) -> "tuple[list, D | None]":
    """Data's averages (`readings.LEVELS`) and the Volatility tile's figure, as Markets' facts pass computes them
    (`markets_facts.levels_of`, the function `interpretation.volatility_x` calls): only those whose whole history was
    read."""
    r = evaluate.Reading(coin=coin, signal_candle_ms=market_reading.at_ms_signal(close_ms), at_ms=close_ms, daily=daily,
                         closed_at_ms=close_ms, candles={"1h": hours})
    got, _why = markets_facts.levels_of(r)
    lv = got.get("levels") or {}
    vx = (got.get("volatility_x") or {}).get("90d")
    return [{"name": n, "price": lv[n]} for n in AVERAGES if n in lv], (None if vx is None else D(vx))


def _named(st: dict, scale: str) -> dict:
    """A state as the map keeps it: the product's word, its ADX as shown, its name against each side (DIM-8, DIM-9)."""
    if st.get("state") == interpretation.NOT_READ:
        return {"name": None, "adx": None, "long": None, "short": None, "close": None, "ema20": None, "atr": None,
                "stretch_atr": None, "why": st.get("why")}
    obs = st.get("obs") or {}
    return {"name": st["state"], "adx": obs.get("adx"),
            "long": profiles.trend_name(st["state"], "Long", scale),
            "short": profiles.trend_name(st["state"], "Short", scale),
            "close": obs.get("close"), "ema20": obs.get("ema20"), "atr": obs.get("atr"),
            "stretch_atr": obs.get("stretch_atr"), "why": None}


def states(coin: str, daily, four, close_ms: int, sessions: "bool | None") -> dict:
    """THE 4H AND 1D STATES AT `close_ms`, as the history names them at a trade's first fill (`account.context`): the
    Daily, the Outlook's own `interpretation.market_state`; the 4h, `interpretation.state` on the closed 4h candles with
    `market_reading.trend`'s 4h piece and no volatility. A market whose type is not read (`sessions` None) is not read."""
    if sessions is None:
        why = "market categories not read"
        return {"4h": _named(interpretation.not_read(why), "4h"), "1d": _named(interpretation.not_read(why), "1D")}
    day = interpretation.market_state(coin, None if isinstance(daily, str) else daily, at_ms=close_ms,
                                      sessions=sessions)
    unread = four if isinstance(four, str) else "the 4h candle closed last not kept"
    four = _closed(four, H4, close_ms)[-interpretation.DAYS:]
    if not four or int(four[-1]["t"]) != close_ms // H4 * H4 - H4:
        st4 = interpretation.not_read(unread)
    else:
        piece = market_reading.trend("Daily not read here", four, at_ms=close_ms)["4h"]
        st4 = interpretation.state(four, H4, piece, sessions=sessions, vol=None)
    return {"4h": _named(st4, "4h"), "1d": _named(day, "1D")}


def levels(daily: list, hours: list, events, close_ms: int) -> list:
    """THE KEY LEVELS IN FORCE FOR THE CANDLE CLOSING AT `close_ms` (AD-65): `detect.levels_at`'s, each swept when a closed
    1h candle of its current period traded through it (None with no 1h candle read), reclaimed when a « swept then
    reclaimed » event of `detect` named it in that period (None with no events read)."""
    got = detect.levels_at(daily, close_ms - H) or []
    out = []
    for x in got:
        name, price = x["name"], D(str(x["price"]))
        start = key_levels.period_start(detect.PERIOD_OF[name], close_ms - H)
        high = name in detect.HIGHS
        #: UNKNOWN, NEVER FALSE, when the hours read do not reach back to the period's start (review of 38cf7abe: the
        #: month's first hours out of the kept 721 on its 31st day)
        swept = None if not hours or int(hours[0]["t"]) > start else any(
            (k["h"] > price) if high else (k["l"] < price) for k in hours if int(k["t"]) >= start)
        reclaimed = None
        if not isinstance(events, str) and events is not None:
            reclaimed = any(e.get("kind") == detect.RECLAIM and int(e["close_ms"]) - H >= start
                            and int(e["close_ms"]) <= close_ms and name in [y["name"] for y in e.get("levels") or ()]
                            for e in events)
        out.append({"name": name, "price": _s(price), "swept": swept, "reclaimed": reclaimed})
    return out


def pivots(cs: list, atr_1h: "D | None") -> list:
    """THE STRICT SWING PIVOTS OF ONE UNIT (AD-64): `sweep.pivots` at `rules.PIVOT_STRENGTH` over the last
    `rules.PIVOT_BACK` closed candles, kept when no later candle's low went under a low (high over a high); each with the
    open of its equal, the nearest pivot of its kind within `rules.EQUAL_ATR_1H` ATR 14 1h (None without an ATR)."""
    cs = cs[-rules.PIVOT_BACK:]
    out = []
    for side in ("high", "low"):
        high = side == "high"
        found = []
        for i, price in sweep.pivots(cs, rules.PIVOT_STRENGTH, side):
            if any((k["h"] > price) if high else (k["l"] < price) for k in cs[i + 1:]):
                continue
            found.append((price, int(cs[i]["t"])))
        tol = None if atr_1h is None else atr_1h * rules.EQUAL_ATR_1H
        for price, t in found:
            twins = [(abs(p - price), -u, u) for p, u in found if u != t and tol is not None and abs(p - price) <= tol]
            out.append({"side": side, "price": _s(price), "open_ms": t, "equal_with": min(twins)[2] if twins else None})
    return sorted(out, key=lambda p: (p["open_ms"], p["side"]))


def extremes(hours: list) -> "dict | None":
    """THE HIGHEST HIGH AND LOWEST LOW OF THE LAST `rules.PIVOT_BACK` CLOSED 1H CANDLES, the window the 1h pivots are
    read in: a single pivot is a pool only when it is that extreme, the « 3-day » high or low (catalogue « Pools and
    obstacles »). Read on the candles, never among the pivots: the window's first candles can hold the extreme and are
    never pivots (review of 71b1a348). None without a candle."""
    cs = hours[-rules.PIVOT_BACK:]
    if not cs:
        return None
    return {"high": _s(max(k["h"] for k in cs)), "low": _s(min(k["l"] for k in cs))}


def recent_events(events, close_ms: int) -> list:
    """`detect`'s level events of the last 24 hours, one line per level named."""
    if isinstance(events, str) or not events:
        return []
    out = []
    for e in events:
        if e.get("kind") not in EVENT_KINDS or not close_ms - EVENTS_MS < int(e["close_ms"]) <= close_ms:
            continue
        out += [{"kind": e["kind"], "level": x["name"], "price": _s(x["price"]), "close_ms": int(e["close_ms"])}
                for x in e.get("levels") or ()]
    return sorted(out, key=lambda x: (x["close_ms"], x["level"]))


def funding_in_force(funding, close_ms: int) -> "tuple[dict | None, dict]":
    """THE FUNDING RATE IN FORCE FOR THE HOUR (AD-71): the rate in force kept for the newest hour by `close_ms`, else the
    newest rate paid; its state against the hourly bound."""
    if not isinstance(funding, dict):
        return None, {"state": NOT_READ, "age_s": None, "why": funding if isinstance(funding, str) else "not kept"}
    best = None
    for kind in ("in_force", "paid"):
        rates = {int(h): x for h, x in (funding.get(kind) or {}).items() if int(h) <= close_ms}
        if rates and (best is None or max(rates) > best[0]):
            best = (max(rates), D(str(rates[max(rates)])))
    if best is None:
        return None, {"state": NOT_READ, "age_s": None, "why": "no funding rate kept"}
    state = _fresh(best[0], FUNDING_BOUND_MS, close_ms, "")
    return {"rate": _s(best[1]), "hour_ms": best[0]}, state


def build(coin: str, close_ms: int, series: dict) -> dict:
    """THE MAP OF `coin` AT THE 1H CLOSE `close_ms` (contract `market_map`), from `series`:
    - `1h`, `4h`, `1d`: candles `{t, o, h, l, c, v}` (Decimal), or why they were not read;
    - `funding`: `{paid: {hour_ms: rate}, in_force: {hour_ms: rate}}`, or why not;
    - `events`: `detect`'s events of the market since the current month's start, or why not;
    - `btc`: BTC's `{4h, 1d}` (None for BTC itself);
    - `sessions`: whether the market's class counts sessions (`account.context.sessions_of`; None, its type not read).
    Only what closed by `close_ms` is read: the same series give the same map at any later instant. Each series is read
    from the candle after its last break (a split, never adjusted: `series_break.since_break`), as Markets' facts pass
    reads it (`markets_facts.unbroken`) before its averages and the Volatility figure; the states read the series as
    the history does (`interpretation.market_state` cuts the Daily itself)."""
    hours = since_break(coin, _closed(series.get("1h"), H, close_ms))[0]
    four = since_break(coin, _closed(series.get("4h"), H4, close_ms))[0]
    daily = since_break(coin, _closed(series.get("1d"), DAY, close_ms))[0]
    events = series.get("events")
    sessions = series.get("sessions", False)
    weeks = markets_facts.weeks(daily, close_ms)
    atr = {"1h": _atr(hours), "4h": _atr(four), "1d": _atr(daily), "1w": _atr(weeks)}
    averages, vol_x = averages_and_volatility(coin, daily, hours, close_ms)
    day_open = close_ms // DAY * DAY
    today = [k for k in hours if int(k["t"]) >= day_open]
    day_range = (max(k["h"] for k in today) - min(k["l"] for k in today)) if today else D(0)
    rate, funding_state = funding_in_force(series.get("funding"), close_ms)
    inputs = {CANDLES: candles_input(series.get("1h"), "1h", close_ms),
              CANDLES_4H: candles_input(series.get("4h"), "4h", close_ms),
              DAILY: candles_input(series.get("1d"), "1d", close_ms),
              FUNDING: funding_state,
              LEVELS: ({"state": NOT_READ, "age_s": None, "why": events} if isinstance(events, str) else
                       {"state": NOT_READ, "age_s": None, "why": "no events read"} if events is None else
                       {"state": READ, "age_s": 0, "why": None})}
    if detect.levels_at(daily, close_ms - H) is None:
        #: NO LEVEL IN FORCE IS « NOT READ », never an empty list read (review of 38cf7abe): the Daily candle of the day
        #: before is not among those read
        inputs[LEVELS] = {"state": NOT_READ, "age_s": None, "why": "the Daily candle of the day before not kept"}
    own = states(coin, series.get("1d"), series.get("4h"), close_ms, sessions)
    btc = series.get("btc")
    if coin == "BTC":
        btc_state = own
    elif btc is None:
        btc_state = None
        inputs[BTC] = {"state": NOT_READ, "age_s": None, "why": "BTC's candles not given"}
    else:
        btc_state = states("BTC", btc.get("1d"), btc.get("4h"), close_ms, False)
        b4, bd = candles_input(btc.get("4h"), "4h", close_ms), candles_input(btc.get("1d"), "1d", close_ms)
        inputs[BTC] = b4 if b4["state"] == NOT_READ else bd
    return {
        "v": VERSION, "coin": coin, "close_ms": close_ms, "built_ms": None,
        "atr": {u: _s(x) for u, x in atr.items()},
        "atr1h_median_30d": _s(atr_median(hours)),
        "volatility_x_90d": _s(vol_x),
        "day": {"open_ms": day_open, "range": _s(day_range)},
        "levels": levels(daily, hours, events, close_ms),
        "pivots": {"1h": pivots(hours, atr["1h"]), "4h": pivots(four, atr["1h"])},
        "extremes_72h": extremes(hours),
        "averages": averages,
        "events": recent_events(events, close_ms),
        "state": own,
        "btc_state": btc_state,
        "funding_in_force": rate,
        "inputs": inputs,
    }
