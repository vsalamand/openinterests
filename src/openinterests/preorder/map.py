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
#: extremes, 2026-12-18; 3: S2's flows, open interest, funding mean and premium, design 2.1.0; 4: S5's market class and
#: the US-session hours' ATR, design 2.5.0; 5: S5's D11 window, design 2.5.0, AD-95; 6: S6's volume and TPO profiles,
#: design 2.8.0, AD-111; 7: S7's Hyperliquid flow, accounts ratio and DVOL, design 2.8.0, AD-117 to AD-119; 8: S8's RSI
#: divergence per unit and the states' +DI and −DI, design 2.9.0, AD-123)
VERSION = 8
#: S8'S RSI DIVERGENCE (design 2.9.0, AD-123): the fewest closed candles a unit needs before it is read, THE FACTS PASS'S
#: OWN (`indicators.MIN_CANDLES`, under which `rsi_div` has no value): one threshold, so the review and the alerts never
#: part on a young unit (review of #1822, PO-REQ-114 « same side »); fewer, « not applicable », never « not read »
MOMENTUM_MIN_CANDLES = indicators.MIN_CANDLES
NOT_APPLICABLE = "not applicable"
#: S7'S SERIES (AD-117 to AD-119), by the name the « Not read » row says
HL_FLOW, RATIO, DVOL = "HL flow", "Accounts ratio", "DVOL"
#: S6'S PROFILES (design 2.8.0, AD-111): the fine candles they read, by the name the « Not read » row says
PROFILE = "Profile"
#: THE FINE CANDLES THE REVIEW'S TWO SESSIONS ARE DRAWN ON (AD-111), by their unit in seconds: the chart's opening
#: frame picks 5m for the day at 1h, 5m or 15m for the week at 4h (`profiles.fine_unit`)
FINE_OF = {300: "5m", 900: "15m"}
FINE = tuple(FINE_OF.values())


def fine_needs(close_ms: int) -> dict:
    """WHAT EACH SESSION'S PROFILE READS AT `close_ms`: `{"day": (interval, from ms), "week": …}`, from the previous
    session's open, the day first (what an intraday order shows)."""
    from openinterests.market import profiles as pf
    at = close_ms // 1000
    return {name: (FINE_OF.get(pf.fine_unit(per, unit_s, at)), (pf.per_start(at, per) - per) * 1000)
            for name, per, unit_s in (("day", pf.DAY_S, pf.DAY_UNIT_S), ("week", 7 * pf.DAY_S, pf.WEEK_UNIT_S))}


#: THE SERIES A MAP READS, BY THE NAME THE « NOT READ » ROW SAYS
CANDLES, CANDLES_4H, DAILY, FUNDING, LEVELS, BTC = "Candles", "4h candles", "Daily candles", "Funding", "Levels", "BTC"
#: S2'S (design 2.1.0, AD-72 to AD-74): the facts pass's flows of the coin, its open interest, its premium's 7 days
FLOWS, OPEN_INTEREST, PREMIUM = "Flows", "Open interest", "Premium"
#: S5'S D11 (design 2.5.0, AD-95): the facts pass's kept hours, an input of their own (never « Flows »: the two age apart)
FLOW_HOURS = "Flow hours"
#: D11'S WINDOW: the last 24 closed candles of the horizon's unit
FLOW_WINDOW = 24
#: THE TILES' WINDOWS A FLOW OR A MOVE IS READ ON (`horizon.WINDOWS`' `flow`, `oi`, `flow_alone`, `move`)
FLOW_WINDOWS = ("1h", "4h", "24h")
#: THE FACTS PASS'S FLOW VALUES THE FACTS READ (`markets_facts.facts_of`), each per window, as the tiles read them
FLOW_METRICS = ("cvd_perps_pct", "cvd_perps_volume", "spot_cvd_pct", "volume_spot", "spot_cvd_volume",
                "spot_cvd_source")
#: THE FACTS PASS RUNS HOURLY: its row is read while its last closed hour is under twice that old (PO-REQ-32)
FLOWS_BOUND_MS = H
#: A CAPTURE EVERY 5 MINUTES (`columns.CAPTURE_MS`); Binance's open interest history is hourly
CAPTURE_BOUND_MS = 5 * 60_000
#: THE FUNDING MEAN'S HOURS: the 24 hourly rates paid before the close, every one of them (AD-74)
MEAN_HOURS = 24
#: THE PREMIUM'S HOURS: the 7 days before the close, read when at least nine in ten of them were captured (AD-74)
PREMIUM_HOURS = 7 * 24
PREMIUM_MIN_HOURS = PREMIUM_HOURS * 9 // 10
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


def _floats(cs: list) -> list:
    """Kept candles as the chart reads them: `{t: seconds, o, h, l, c, v}` floats (`+q.o` of Hyperliquid's strings)."""
    return [{"t": int(k["t"]) // 1000, "o": float(k["o"]), "h": float(k["h"]), "l": float(k["l"]),
             "c": float(k["c"]), "v": float(k["v"])} for k in cs]


def profiles_of(given: dict, hours: list, four: list, close_ms: int) -> "tuple[dict | None, dict]":
    """THE REVIEW'S DAY AND WEEK PROFILES AT `close_ms` (design 2.8.0, AD-111, AD-112): `given`, the kept fine candles
    by session (`fine_needs`), else by interval (`FINE`); a string: why not read. EACH SESSION ON ITS OWN: one not read
    is absent, its facts « not read », the other served. The chart's rules (`market.profiles`): the day as the chart at 1h
    draws it at its opening frame, the week as the chart at 4h, each on the fine unit that frame picks
    (`profiles.fine_unit`), Row size Auto from the map's own 1h and 4h candles and the tick of the last 1h close
    (`chart.price_decimals`, the asset page's `p.dec` at the price), the TPO on those same 1h and 4h candles.
    `(profiles, input « Profile »)`: read when each fine series' last candle is the one closed by the close, not read at
    two fine candles late or more (PO-REQ-32) or with no candle; a session in its first unit has no current profile,
    read all the same (« no profile yet »)."""
    from openinterests.market import profiles as pf
    from openinterests.market.chart import price_decimals
    out, worst, missed = {}, None, None
    if not hours:
        return None, {"state": NOT_READ, "age_s": None, "why": "no closed 1h candle"}
    dec = price_decimals(hours[-1]["c"])
    hs = _floats(hours)
    for name, per, unit_s, chart_cs in (("day", pf.DAY_S, pf.DAY_UNIT_S, hours),
                                        ("week", 7 * pf.DAY_S, pf.WEEK_UNIT_S, four)):
        sec = pf.fine_unit(per, unit_s, close_ms // 1000)
        interval = FINE_OF.get(sec)
        cs = given.get(name, given.get(interval)) if isinstance(given, dict) and interval else given
        if interval is None or isinstance(cs, str) or cs is None:
            missed = missed or {"state": NOT_READ, "age_s": None,
                                "why": cs if isinstance(cs, str) else f"the {sec} s candles not given"}
            continue
        step = sec * 1000
        got = _closed(cs, step, close_ms)
        state = _fresh(int(got[-1]["t"]) + step if got else None, step, close_ms // step * step,
                       f"no closed {interval} candle kept")
        if state["state"] != READ:
            missed = missed or state
            continue
        s = pf.review_session(_floats(got), _floats(chart_cs), hs, per=per, unit_s=unit_s, close_s=close_ms // 1000,
                              dec=dec, heavy_x=float(rules.HEAVY_NODE_X), thin_x=float(rules.THIN_NODE_X))
        if s is None:
            missed = missed or {"state": NOT_READ, "age_s": None, "why": f"no {name} profile at the close"}
            continue
        out[name] = s
        worst = state if worst is None or (state["age_s"] or 0) > (worst["age_s"] or 0) else worst
    if not out:
        return None, missed
    return out, worst if missed is None else dict(worst, why=missed["why"])


def hl_flow_of(got) -> "tuple[dict | None, dict | None]":
    """HYPERLIQUID'S FLOW OF THE COIN (AD-117, `market.hl_flow.window`): `(flow, input « HL flow »)`; `(None, None)`
    when the coin is not subscribed (D10 not applicable, no input)."""
    if got is None:
        return None, None
    if isinstance(got, str):
        return None, {"state": NOT_READ, "age_s": None, "why": got}
    return got, {"state": READ, "age_s": 0, "why": None}


def _hourly(doc, close_ms: int, name: str) -> "tuple[list | None, dict | None]":
    """An outside hourly series kept (`preorder.outside`): its values up to the close, `(values, input)`; `(None, None)`
    when the market has none (not applicable); not read when its last hour is two hours behind the close's last."""
    if doc is None:
        return None, None
    hours = [(int(t), D(str(v))) for t, v in (doc.get("hours") or ()) if int(t) <= close_ms - H]
    if not hours:
        return None, {"state": NOT_READ, "age_s": None, "why": f"no {name} hour kept"}
    state = _fresh(hours[-1][0] + H, H, close_ms // H * H, f"no {name} hour kept")
    return (hours if state["state"] == READ else None), state


def ratio_of(doc, close_ms: int) -> "tuple[dict | None, dict | None]":
    """G13'S FIGURES (AD-118): the last hour's accounts ratio and the shares of the 30 days' hours at or under it and at
    or over it."""
    hours, state = _hourly(doc, close_ms, "accounts ratio")
    if hours is None:
        return None, state
    vals = [v for _t, v in hours[-720:]]
    last = vals[-1]
    n = D(len(vals))
    return {"t_ms": hours[-1][0], "last": str(last), "hours": len(vals),
            "at_or_under": str(D(sum(1 for v in vals if v <= last)) / n),
            "at_or_over": str(D(sum(1 for v in vals if v >= last)) / n)}, state


def dvol_of(doc, close_ms: int) -> "tuple[dict | None, dict | None]":
    """I8'S FIGURES (AD-119): DVOL's last close and its rank among the 720 hours before it (the share of them at or under
    it)."""
    hours, state = _hourly(doc, close_ms, "DVOL")
    if hours is None:
        return None, state
    before = [v for _t, v in hours[-721:-1]]
    last = hours[-1][1]
    rank = D(sum(1 for v in before if v <= last)) / D(len(before)) if before else None
    return {"t_ms": hours[-1][0], "last": str(last), "hours": len(before),
            "rank": None if rank is None else str(rank)}, state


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
                "stretch_atr": None, "di": None, "why": st.get("why")}
    obs = st.get("obs") or {}
    return {"name": st["state"], "adx": obs.get("adx"),
            "long": profiles.trend_name(st["state"], "Long", scale),
            "short": profiles.trend_name(st["state"], "Short", scale),
            "close": obs.get("close"), "ema20": obs.get("ema20"), "atr": obs.get("atr"),
            "stretch_atr": obs.get("stretch_atr"),
            #: +DI AND −DI BESIDE ITS ADX (design 2.9.0, AD-123): the RSI divergence's strong-trend silence reads the
            #: trend's direction on D7's own state
            "di": list(obs["di"]) if obs.get("di") is not None else None, "why": None}


def _plain(x):
    """A value as the map's cache writes it: Decimals as strings, the rest as given."""
    if isinstance(x, dict):
        return {k: _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    return str(x) if isinstance(x, D) else x


def momentum(by_unit: dict, inputs: dict) -> dict:
    """THE RSI DIVERGENCE OF EACH UNIT (design 2.9.0, AD-123; contract `market_map.momentum`): the product's one
    detection, `divergence.standing`, on the map's own closed candles of the unit (its last 200), the function called,
    never the facts pass's row read (AD-32, AD-63); None when no divergence holds or the unit's series is not read (its
    input says which), « not applicable » under `MOMENTUM_MIN_CANDLES` closed candles (a young market)."""
    from openinterests.ideas.strategies import divergence
    out = {}
    for unit, (cs, name) in by_unit.items():
        if (inputs.get(name) or {}).get("state") != READ:
            out[unit] = None
        elif len(cs) < MOMENTUM_MIN_CANDLES:
            out[unit] = NOT_APPLICABLE
        else:
            out[unit] = _plain(divergence.standing(cs))
    return out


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


def atr_us_session(hours: list) -> "D | None":
    """THE ATR 14 1H « MEASURED ON US-SESSION HOURS » (G9; design 2.5.0, AD-93): Wilder's ATR 14 on the closed 1h candles
    overlapping a regular US cash session, taken in order as one series (an overnight gap is the first session hour's
    true range: the open's risk); None with too few of them kept."""
    from openinterests.market import sessions
    cs = [k for k in hours if sessions.overlaps(sessions.US_CASH, int(k["t"]), int(k["t"]) + H)]
    return _atr(cs)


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


def moves(hours: list, close_ms: int) -> dict:
    """THE PRICE'S MOVE AND ITS VOLUME ON EACH OF THE TILES' WINDOWS (AD-72), on the map's own closed 1h candles with
    Markets' functions: the change in percent (`closed_hours.price_change`), in dollars on the same two closes, and the
    volume against its usual (`closed_hours.volume_x_kept`, three decimals, the value Markets shows). A window with an
    hour missing is absent, never shorter."""
    from openinterests.market import closed_hours
    by = {int(k["t"]): k for k in hours}
    out = {}
    for w in FLOW_WINDOWS:
        n = closed_hours.HOURS[w]
        pct, _why = closed_hours.price_change(by, close_ms, n)
        if pct is None:
            continue
        usd = by[close_ms - H]["c"] - by[close_ms - (n + 1) * H]["c"]
        vx, _why = closed_hours.volume_x_kept(hours, close_ms, n)
        out[w] = {"pct": _s(pct), "usd": _s(usd), "volume_x": _s(vx)}
    return out


def flow(given, close_ms: int, *, perps: bool, spot: bool) -> "tuple[dict | None, dict]":
    """THE FACTS PASS'S FLOWS OF THE COIN (AD-72): `given`, `{row: {metric: {window: value}}, t_ms}` as the asset page
    reads it, kept for `FLOW_METRICS` on `FLOW_WINDOWS`; read while its last closed hour is under twice its hourly bound
    from the close (PO-REQ-32). `perps`: Binance lists a contract (its flow applies); `spot`: the spot facts apply
    (`readings.has_pressure`)."""
    if not isinstance(given, dict):
        return None, {"state": NOT_READ, "age_s": None,
                      "why": given if isinstance(given, str) else "the facts pass's row not given"}
    row = given.get("row") or {}
    t = given.get("t_ms")
    if t is None or not row:
        return None, {"state": NOT_READ, "age_s": None, "why": "no row of the facts pass for the coin"}
    state = _fresh(int(t) // H * H, FLOWS_BOUND_MS, close_ms, "")
    kept = {m: {w: _s(v) for w, v in (row.get(m) or {}).items() if w in FLOW_WINDOWS and v is not None}
            for m in FLOW_METRICS}
    return {"t_ms": int(t), "perps": bool(perps), "spot": bool(spot), "row": kept}, state


def flow_window(given, hours: list, four: list, close_ms: int) -> "tuple[dict | None, dict]":
    """D11'S WINDOWS (AD-95): `given`, the facts pass's kept hours of the coin `{t_ms, delta}` (perps taker delta per
    closed hour, oldest first); read while its last hour is under twice an hour from the close (PO-REQ-32). For each
    unit, the last `FLOW_WINDOW` candles of the map's own series (Hyperliquid's) closed by the kept series' last hour
    (never after the close), `[{t, h, l, delta}]` oldest first, a 4h candle's delta the sum of its four hours; a unit
    whose candles or hours are not all there is its reason (a string)."""
    if not isinstance(given, dict) or given.get("t_ms") is None or not isinstance(given.get("delta"), list):
        return None, {"state": NOT_READ, "age_s": None,
                      "why": given if isinstance(given, str) else "the facts pass's hours not given"}
    t = int(given["t_ms"])
    state = _fresh(min(t, close_ms), FLOWS_BOUND_MS, close_ms, "")
    deltas = given["delta"]
    by_hour = {t - (len(deltas) - i) * H: d for i, d in enumerate(deltas)}
    end = min(t, close_ms) // H * H

    def unit(cs, step):
        closed = [k for k in cs if int(k["t"]) + step <= end][-FLOW_WINDOW:]
        if len(closed) < FLOW_WINDOW:
            return f"fewer than {FLOW_WINDOW} closed candles"
        out = []
        for k in closed:
            parts = [by_hour.get(int(k["t"]) + i * H) for i in range(step // H)]
            if any(p is None for p in parts):
                return "an hour of perps flow missing"
            out.append({"t": int(k["t"]), "h": _s(k["h"]), "l": _s(k["l"]), "delta": _s(sum(D(str(p)) for p in parts))})
        return out
    return {"t_ms": t, "1h": unit(hours, H), "4h": unit(four, H4)}, state


def open_interest(given, close_ms: int) -> "tuple[dict | None, dict]":
    """THE OPEN INTEREST'S CHANGE ON EACH WINDOW (AD-73): `given`, `{source, t_ms, bound_ms, now, mark, before: {window:
    contracts}}` — the capture nearest the close and those a window before it, or Binance's history where the capture
    does not hold the coin. The change in contracts as the OI tile computes it (`figures.change`); the dollars, the
    contracts added or removed at the mark now. Read while its newest value is under twice its bound old."""
    from openinterests.market import figures
    if not isinstance(given, dict) or given.get("now") is None:
        return None, {"state": NOT_READ, "age_s": None,
                      "why": given if isinstance(given, str) else "open interest not given"}
    now, mark = D(str(given["now"])), D(str(given["mark"])) if given.get("mark") is not None else None
    change, usd = {}, {}
    for w in FLOW_WINDOWS:
        before = (given.get("before") or {}).get(w)
        if before is None:
            continue
        before = D(str(before))
        x = figures.change(now, before)
        if x is None:
            continue
        change[w] = _s(x)
        if mark is not None:
            usd[w] = _s((now - before) * mark)
    state = _fresh(int(given["t_ms"]), int(given.get("bound_ms") or CAPTURE_BOUND_MS), close_ms, "")
    return {"source": given.get("source"), "t_ms": int(given["t_ms"]), "change": change, "usd": usd}, state


def at_instant(m: dict, now: "dict | None", now_ms: int) -> dict:
    """THE MAP WITH THE MARKET'S FIGURES OF THE REVIEW'S INSTANT (Winston's review of the shared data, 2026-12-23): `now`,
    what the asset page shows beside the ticket — `{oi, price_change, mark, flow}`: the capture's open interest and those
    a window before it (`open_interest`), the price's change and mark (`columns.facts`), the facts pass's row while the
    page holds it fresh. Each one absent keeps the close's. The volume against its usual, the levels, the states and
    every candle stay the close's. A copy: the map held is every account's."""
    if not now:
        return m
    out, inputs = dict(m), dict(m.get("inputs") or {})
    oi, state = open_interest(now.get("oi"), now_ms)
    if oi is not None and state["state"] == READ:
        out["oi"], inputs[OPEN_INTEREST] = oi, state
    mark, moved = now.get("mark"), dict(m.get("moves") or {})
    for w in FLOW_WINDOWS:
        pct = (now.get("price_change") or {}).get(w)
        if pct is not None and mark is not None and pct > -100:
            moved[w] = {"volume_x": None, **(moved.get(w) or {}), "pct": _s(pct), "usd": _s(mark - mark / (1 + pct / 100))}
    out["moves"] = moved
    given = now.get("flow")
    if isinstance(given, dict) and given.get("row") and given.get("t_ms") is not None:
        t = int(given["t_ms"])
        flows, state = flow(given, t // H * H, perps=bool(m.get("perps_market")), spot=bool(m.get("spot_market")))
        out["flow"], inputs[FLOWS] = flows, dict(state, age_s=max(0, now_ms - t) // 1000)
    return dict(out, inputs=inputs)


def binance_oi(rows, close_ms: int, symbol: str) -> "dict | str":
    """BINANCE'S OPEN INTEREST AS `open_interest` READS IT (source 8, AD-73), for the replay of past entries
    (`scripts/preorder_fire_rate.py`), the capture keeping 7 days: `rows`, `openInterestHist`'s hourly `[{t, n
    (contracts), usd}]`; the newest by the close, and those a window before it. The mark, its dollars over its
    contracts. The worker never reads it: the capture holds every market served."""
    if isinstance(rows, str):
        return rows
    by = {int(x["t"]): x for x in rows or () if int(x["t"]) <= close_ms}
    if not by:
        return f"Binance {symbol} open interest: no hour by the close"
    t = max(by)
    last = by[t]
    n = D(str(last["n"]))
    if n <= 0:
        return f"Binance {symbol} open interest: none at {t}"
    from openinterests.market.closed_hours import HOURS
    before = {w: str(by[t - HOURS[w] * H]["n"]) for w in FLOW_WINDOWS if t - HOURS[w] * H in by}
    return {"source": f"Binance {symbol}", "t_ms": t, "bound_ms": H, "now": str(n),
            "mark": str(D(str(last["usd"])) / n), "before": before}


def funding_mean(funding, close_ms: int) -> "D | None":
    """THE 24 H MEAN OF THE RATES PAID (AD-74): the mean of the `MEAN_HOURS` hourly rates paid up to the newest one paid
    by `close_ms` — the close's own, or the hour's before (the close's is paid, and kept, just after it: review of
    a9416a64); None unless every one of them is kept, or when the newest is older."""
    if not isinstance(funding, dict):
        return None
    every = {int(h): x for h, x in (funding.get("paid") or {}).items() if int(h) <= close_ms}
    last = max(every, default=None)
    if last is None or last < close_ms - H:
        return None
    paid = {h: D(str(x)) for h, x in every.items() if last - MEAN_HOURS * H < h}
    if len(paid) < MEAN_HOURS:
        return None
    return sum(paid.values(), D(0)) / len(paid)


def premium(given, close_ms: int) -> "tuple[dict | None, dict]":
    """THE PREMIUM OF THE PERP OVER ITS ORACLE (AD-74): `given`, `{now, t_ms, hours: [premium]}` — mark ÷ oracle − 1 at
    the capture nearest the close and at each of the 7 days' hours before it. Its top and bottom tenth (`statistics`'
    inclusive deciles) over those hours, with nine in ten of them; fewer, the tenths are None and `why` says it, the
    fresh « now » kept, so that a premium under D6's floor still decides it (AD-75, review of a9416a64). Read with a
    fresh « now »."""
    if not isinstance(given, dict) or given.get("now") is None:
        return None, {"state": NOT_READ, "age_s": None,
                      "why": given if isinstance(given, str) else "premium not given"}
    hours = [D(str(x)) for x in given.get("hours") or ()]
    state = _fresh(int(given["t_ms"]), int(given.get("bound_ms") or CAPTURE_BOUND_MS), close_ms, "")
    out = {"now": _s(D(str(given["now"]))), "p90": None, "p10": None, "hours": len(hours), "why": None}
    if len(hours) < PREMIUM_MIN_HOURS:
        out["why"] = f"{len(hours)} hours of the 7 days captured, {PREMIUM_MIN_HOURS} needed"
        return out, state
    deciles = statistics.quantiles(sorted(hours), n=10, method="inclusive")
    out["p90"], out["p10"] = _s(deciles[-1]), _s(deciles[0])
    return out, state


def build(coin: str, close_ms: int, series: dict) -> dict:
    """THE MAP OF `coin` AT THE 1H CLOSE `close_ms` (contract `market_map`), from `series`:
    - `1h`, `4h`, `1d`: candles `{t, o, h, l, c, v}` (Decimal), or why they were not read;
    - `funding`: `{paid: {hour_ms: rate}, in_force: {hour_ms: rate}}`, or why not;
    - `events`: `detect`'s events of the market since the current month's start, or why not;
    - `btc`: BTC's `{4h, 1d}` (None for BTC itself);
    - `sessions`: whether the market's class counts sessions (`account.context.sessions_of`; None, its type not read);
    - S2 (design 2.1.0): `flow`, the facts pass's row of the coin (`flow`); `oi` (`open_interest`); `premium`
      (`premium`); `perps_market`, whether Binance lists a contract for it (`binance.facts_symbol`); `spot_market`,
      whether a spot venue reads it, and `type`, Hyperliquid's type of the market (`readings.has_pressure`'s two).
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
    spot = readings.has_pressure({"type": series.get("type")}, series.get("spot_market"))
    flows, inputs[FLOWS] = flow(series.get("flow"), close_ms, perps=bool(series.get("perps_market")), spot=spot)
    flow_hours, inputs[FLOW_HOURS] = flow_window(series.get("flow_hours"), hours, four, close_ms)
    oi, inputs[OPEN_INTEREST] = open_interest(series.get("oi"), close_ms)
    prem, inputs[PREMIUM] = premium(series.get("premium"), close_ms)
    mean = funding_mean(series.get("funding"), close_ms)
    #: S5 (design 2.5.0, AD-92, AD-93): the market's class by the product's one rule, None when its type is not read;
    #: a stock's ATR on the US session's hours
    from openinterests.market import binance, sessions
    market_class = interpretation.CLASS_OF.get(series.get("type")) if series.get("type") else None
    market_hours = sessions.hours_of(market_class, coin,
                                     ((binance.LIST.get("markets") or {}).get("proofs") or {}).get(coin))
    us = atr_us_session(hours) if market_hours == sessions.US_CASH else None
    #: S6 (design 2.8.0, AD-111): the profiles, only when the fine candles were given (a version that reads them)
    profs = None
    if series.get("fine") is not None:
        profs, inputs[PROFILE] = profiles_of(series["fine"], hours, four, close_ms)
    #: S7 (design 2.8.0, AD-117 to AD-119): each only when given (a version that reads it); absent, not applicable
    outside = {}
    for key, name, of in (("hl_flow", HL_FLOW, lambda x: hl_flow_of(x)), ("ratio", RATIO, lambda x: ratio_of(x, close_ms)),
                          ("dvol", DVOL, lambda x: dvol_of(x, close_ms))):
        if key in series:
            outside[key], state = of(series[key])
            if state is not None:
                inputs[name] = state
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
        "moves": moves(hours, close_ms),
        "flow": flows,
        "flow_hours": flow_hours,
        "perps_market": bool(series.get("perps_market")),
        "spot_market": spot,
        "oi": oi,
        "funding_mean_24h": _s(mean),
        "premium": prem,
        #: HYPERLIQUID'S TYPE AS READ (None: its categories not read), apart from a type read with no class (Pre-IPO)
        "market_type": series.get("type") or None,
        "market_class": market_class,
        "market_hours": market_hours,
        "atr_1h_us": _s(us),
        "profiles": profs,
        "hl_flow": outside.get("hl_flow"), "ratio": outside.get("ratio"), "dvol": outside.get("dvol"),
        #: S8 (design 2.9.0, AD-123): the RSI divergence on the 1h, 4h and Daily candles already read here
        "momentum": momentum({"1h": (hours, CANDLES), "4h": (four, CANDLES_4H), "1d": (daily, DAILY)}, inputs),
        "inputs": inputs,
    }
