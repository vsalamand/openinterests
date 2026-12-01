"""THE INTERPRETATION OF THE MARKET — one brick for the whole product, not a logic of the Home (framing 84,
`openinterests-reviews/84-interpretation-marche/CADRAGE.md`, §4.2 and §4.6; Vincent, 2026-12-01, « Market Outlook, GO »
in `81-trading-intelligence/DECISIONS-2026-11-30.md`: « Le référentiel du dossier 84 devient progressivement une brique
commune à tout le produit, pas une logique de la Home »).

What it says, each word from facts the product already computes — never a definition of its own:
- A MARKET'S STATE on one scale (`state`, `market_state`): a trader's word over `readings.trend` (as
  `market_reading.trend` computes its inputs, untouched: Break/Bounce V1 reads it), the 20-candle channel (sessions for
  Stocks, Commodities and FX), the volatility against its 90 days (`markets_facts.levels_of`, the Daily only), the
  strong pivots (`divergence.pivots`, Break/Bounce's strength) and the product's own divergence alerts
  (`divergence.alerts`). A price series broken by a split is read from the candle after its break
  (`markets_facts.broken`, Markets' and Data's own rule).
- A CLASS'S WORD AND OVERALL'S (`class_reading`): four classes — Crypto, Stocks (shares and indices together: « quelle
  différence entre indices et stocks ? C'est la même chose »), Commodities, FX —, one vote per instrument, the read
  markets deciding; under `BREADTH_MIN` read markets, the class is read through its FIXED market (`LEADS`).
- THE OUTLOOK (`outlook`, `write`): the cells, the ⓘ's text (O76) and every word's facts (O77), computed once a day by
  Markets' hourly pass from 05:00 UTC (`due`) on the Daily candles it keeps — nothing more read —, written to `FILE`
  for the Home; stale 25 hours after its instant (`shown`).

O75 (Vincent: « l'absence de tendance ne démontre pas un range et un creux plus haut ne démontre pas un retournement »):
a word that claims more than its facts is never shown — « Range » is « No trend » (Wilder's own words for an ADX under
20), « Topping » is « Lower high », « Bottoming » is « Higher low » (framing 84, §4.2, « O75 »).

No sentence (Vincent: « pas de phrase »), no prediction, no network, no clock: every function judges at the instant
passed in, on closed candles."""
from __future__ import annotations

import datetime
import json
import os
from decimal import Decimal as D
from pathlib import Path

from openinterests.ideas import indicators, pivot4h
from openinterests.ideas.strategies import divergence
from openinterests.market import market_reading, readings
from openinterests.market.closed_hours import _weekend

H, H4, DAY = 3_600_000, 4 * 3_600_000, 86_400_000
NOT_READ = "Not read"

# -- the thresholds: each a convention cited or a line of the product (framing 84, §4.1, 4) --------------------------
#: THE 20-CANDLE CHANNEL: the highest high and the lowest low of the 20 candles before the last (Donchian, as
#: `indicators.high_before`)
CHANNEL = 20
#: THE STRONG PIVOTS: five candles on each side (`sweep.STRENGTHS`' strongest, Break/Bounce `v1.json` `strong_pivot`)
STRONG = 5
#: A DIVERGENCE ALERT'S LIFE (`divergence.alerts(life=12)`, `sweep.LIFE`)
DIV_LIFE = 12
#: THE CLASSES (Vincent, 2026-12-01: indices are stocks), each Hyperliquid type's (`capture.CATEGORY`); Pre-IPO and
#: Rates are in none
CLASSES = ("Crypto", "Stocks", "Commodities", "FX")
CLASS_OF = {"Crypto": "Crypto", "Stocks": "Stocks", "Indices": "Stocks", "Commodities": "Commodities", "FX": "FX"}
#: THE CLASSES WHOSE UNDERLYING HAS NO WEEKEND SESSION: their channel counts sessions, Monday to Friday (decision
#: #1596, point 8, extended to commodities and FX; framing 84, V1: TSLA's calendar 20-day high was a Sunday's oracle)
SESSIONS = ("Stocks", "Commodities", "FX")
#: A BREADTH NEEDS AT LEAST 5 READ MARKETS — a product rule: the smallest count whose possible shares put at least two
#: values in each of the three zones (≤ 30 %, between, ≥ 70 %); framing 84, §4.6
BREADTH_MIN = 5
#: BREADTH (StockCharts, « Percent Above Moving Average »): the share of read markets closing above their EMA 50
BREADTH_WEAK, BREADTH_STRONG = 30, 70
#: THE MARKET A CLASS UNDER `BREADTH_MIN` IS READ THROUGH, FIXED (framing 84, T4: chosen by the day's volume, the word
#: changed with no state changing): the product's references (`market_reading.REFERENCES`), then the most traded of
#: the others; not read or absent, the most liquid read market
LEADS = {"Crypto": "BTC", "Stocks": "xyz:SP500", "Commodities": "xyz:GOLD", "FX": "xyz:EUR"}
#: THE OUTLOOK IS COMPUTED ONCE A DAY, at the first pass from 05:00 UTC (before 04:00 the product's Daily ADX still
#: reads the day before, `market_reading._trend_inputs`); STALE 25 HOURS AFTER ITS INSTANT: every cell « — »
FROM_HOUR = 5
STALE_MS = 25 * H
#: THE DAILY HISTORY READ: the facts pass's ordinary one (`markets_facts.DAYS`; it reads up to 1 500 days at a renewal —
#: an EMA 50 seeded 800 candles back differs by about 1e-13, no word moves)
DAYS = 800

#: THE WORDS A MARKET'S STATE CAN SAY (framing 84, §4.2, after O75), and the qualifiers of a trend, one at a time
WORDS = ("Uptrend", "Downtrend", "Breakout", "Breakdown", "No trend", "Compression", "Choppy", "Uptrend pausing",
         "Pullback", "Lower high", "Downtrend pausing", "Rebound", "Higher low", NOT_READ)
QUALIFIERS = ("accelerating", "stretched", "momentum fading")
#: THE WORDS A CELL CAN SAY: a state's (without qualifier, a class read through its fixed market), or a count's
CLASS_WORDS = WORDS + ("Broad weakness", "Broad strength", "Mixed")
#: THE FAMILIES THE CLASS RULE COUNTS
FAMILIES = ("Uptrend", "Downtrend", "No trend", "Transition")

FILE = "market-outlook.json"
SCHEMA = "market-outlook/1"


class NotComputed(Exception):
    """The Outlook cannot be computed at this pass (its capture stale): the next pass computes it."""


# -- a market's state ------------------------------------------------------------------------------------------------

def series(cs: list, sessions: bool) -> list:
    """The candles a channel counts: every candle, or the weekday candles only for a class with sessions."""
    return [k for k in cs if not _weekend(k["t"])] if sessions else cs


def channel(cs: list, sessions: bool) -> tuple:
    """`(H20, B20)`: the highest high and the lowest low of the 20 candles before the last one of `series`."""
    ss = series(cs, sessions)[-CHANNEL - 1:-1]
    return max(k["h"] for k in ss), min(k["l"] for k in ss)


def structure(cs: list, kind: str) -> bool:
    """WHETHER THE CURRENT STRUCTURE SHOWS A LOWER HIGH (`kind` « H ») OR A HIGHER LOW (« L »): the last two strong
    pivots of that kind compare so, the latest within the channel's 20 candles, and no candle since went beyond it (an
    extreme not yet confirmed as a pivot would make the claim false)."""
    piv = [p for p in divergence.pivots(cs, STRONG) if p[2] == kind]
    if len(piv) < 2:
        return False
    (_, a, _), (j, b, _) = piv[-2], piv[-1]
    if j < len(cs) - CHANNEL:
        return False
    after = cs[j + 1:]
    return b < a and all(k["h"] <= b for k in after) if kind == "H" else b > a and all(k["l"] >= b for k in after)


def live_alerts(cs: list) -> list:
    """THE PRODUCT'S OWN RSI DIVERGENCE ALERTS on strong pivots (`divergence.alerts`, life 12), live at the last close."""
    events = divergence.divergences(cs, combine="rsi", n=STRONG)
    return [a for a in divergence.alerts(cs, events, n=STRONG, life=DIV_LIFE) if a["ended_ms"] is None]


def _s(x) -> "str | None":
    return None if x is None else str(x)


def not_read(why: "str | None") -> dict:
    return {"state": NOT_READ, "family": NOT_READ, "why": why or market_reading.NOT_EVALUABLE}


def state(cs: list, step: int, piece: dict, *, sessions: bool = False, vol: "D | None" = None) -> dict:
    """ONE SCALE'S STATE on its closed candles `cs` (oldest first), `piece` the trend `market_reading.trend` gives for
    that scale, `vol` the volatility against its 90 days (Daily only; None not read): `{state, family, obs}`, the first
    case of framing 84's table (§4.2) that holds; « Not read » with its reason when the trend is not, or the candles do
    not hold a channel and its previous close."""
    t = piece.get("value")
    if t is None or t == market_reading.NOT_EVALUABLE:
        return not_read(piece.get("why"))
    if len(series(cs, sessions)) < CHANNEL + 2:
        return not_read(f"fewer than {CHANNEL + 2} candles for the 20-candle channel")
    inp = piece["inputs"]
    c, e20, e50, atr = (D(str(inp[k])) for k in ("close", "ema_20", "ema_50", "atr"))
    adx = readings._shown("adx", inp["adx"])
    vx = readings._shown("volatility_x", vol) if step == DAY and vol is not None else None
    hi20, lo20 = channel(cs, sessions)
    #: THE CLOSE A CHANNEL JUDGES: the last session's for a class with sessions
    cc = series(cs, sessions)[-1]["c"]
    stretch = (c - e20) / atr if atr else None
    obs = {"close": _s(c), "ema20": _s(e20), "ema50": _s(e50), "adx": _s(adx), "atr": _s(atr),
           "di": [_s(inp["di_plus"]), _s(inp["di_minus"])], "hi20": _s(hi20), "lo20": _s(lo20), "vol_x": _s(vx),
           "stretch_atr": None if stretch is None else _s(stretch.quantize(D("0.001"))),
           "pos_in_channel": _s(((cc - lo20) / (hi20 - lo20)).quantize(D("0.01"))) if hi20 > lo20 else None,
           "above_50": c > e50}

    def out(word, family):
        return {"state": word, "family": family, "obs": obs}

    if t in ("up", "down"):
        up = t == "up"
        q = None
        if vx is not None and vx >= D(readings.EXPANDING) and (cc > hi20 if up else cc < lo20):
            q = "accelerating"
        elif stretch is not None and (stretch >= readings.STRETCH_ATR if up else stretch <= -readings.STRETCH_ATR):
            q = "stretched"
        elif any(a["side"] == ("bearish" if up else "bullish") for a in live_alerts(cs[-indicators.WINDOW:])):
            q = "momentum fading"
        name = "Uptrend" if up else "Downtrend"
        return out(name + (f" · {q}" if q else ""), name)
    if cc > hi20:
        return out("Breakout", "Transition")
    if cc < lo20:
        return out("Breakdown", "Transition")
    if adx < readings.TREND_ADX:
        #: O75: WILDER'S « NO TREND » (ADX under 20), never « Range » — no data shows two bounds the price returns from
        if vx is not None and vx <= D(readings.COMPRESSED):
            return out("Compression", "No trend")
        if vx is not None and vx >= D(readings.EXPANDING):
            return out("Choppy", "No trend")
        return out("No trend", "No trend")
    recent = cs[-indicators.WINDOW:]
    if e20 > e50:
        if c < e20:
            #: O75: THE FACT, « Lower high » — never « Topping »: a lower high does not show a top
            return out("Lower high" if structure(recent, "H") else "Pullback", "Transition")
        return out("Uptrend pausing", "Transition")
    if c > e20:
        return out("Higher low" if structure(recent, "L") else "Rebound", "Transition")
    return out("Downtrend pausing", "Transition")


def _day(ms: int) -> str:
    d = datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc)
    return f"{d.day} {d:%b}"


def _instant(ms: int) -> str:
    d = datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc)
    return f"{d.day} {d:%b %H:%M} UTC"


def volatility_x(coin: str, day: list, at_ms: int) -> "D | None":
    """THE VOLATILITY AGAINST ITS 90 DAYS, as Markets' facts pass computes it (`markets_facts.levels_of`); None not read."""
    from openinterests.ideas.strategies import evaluate as ev
    from openinterests.market import markets_facts
    closed_at = at_ms // H * H
    r = ev.Reading(coin=coin, signal_candle_ms=market_reading.at_ms_signal(closed_at), at_ms=at_ms, daily=day,
                   closed_at_ms=closed_at)
    x = (markets_facts.levels_of(r)[0].get("volatility_x") or {}).get("90d")
    return None if x is None else D(x)


def market_state(coin: str, daily: "list | None", *, at_ms: int, sessions: bool) -> dict:
    """A MARKET'S DAILY STATE at `at_ms` from its kept Daily candles: « Not read » when the Daily candle just closed is
    not among them; a series broken by a split read from the candle after its break (`markets_facts.broken`, the break
    said in `series`)."""
    from openinterests.market import markets_facts
    closed_at = at_ms // H * H
    last = closed_at // DAY * DAY - DAY
    day = [k for k in (daily or []) if k["t"] + DAY <= closed_at][-DAYS:]
    if not day or day[-1]["t"] != last:
        return not_read(f"the Daily candle of {_day(last)} not kept yet")
    broke = None
    i = markets_facts.broken(coin, day)
    if i is not None:
        broke = f"price series broken at the Daily candle of {_day(day[i]['t'])} (a split, never adjusted): read from the candle after"
        day = day[i + 1:]
    piece = market_reading.trend(day, "4h candles not read", at_ms=at_ms)["1D"]
    got = state(day, DAY, piece, sessions=sessions, vol=volatility_x(coin, day, at_ms) if day else None)
    if broke:
        got["series"] = broke
        if got["state"] == NOT_READ:
            got["why"] = f"{broke}; {got['why']}"
    return got


# -- a class ---------------------------------------------------------------------------------------------------------

def underlying(coin: str) -> str:
    """The instrument a market trades, whatever its deployer: `xyz:SNDK` and `io:SNDK` are one."""
    return coin.split(":", 1)[-1]


def one_vote(markets: dict) -> dict:
    """ONE VOTE PER UNDERLYING: of the markets on the same instrument (two deployers), the most liquid only."""
    best = {}
    for coin, m in markets.items():
        k = underlying(coin)
        if k not in best or m["volume"] > markets[best[k]]["volume"]:
            best[k] = coin
    return {c: markets[c] for c in best.values()}


def class_reading(states: list, *, coins: "list | None" = None, volumes: "list | None" = None,
                  lead: "str | None" = None) -> dict:
    """THE WORD OF A CLASS (framing 84, §4.6) over its markets' Daily states, one per instrument, and the CASE that gave
    it (O77): more unread than read, « Not read »; under `BREADTH_MIN` read markets, its fixed market's state without
    qualifier (`lead`; not read or absent, the most liquid read one); a majority (more than half of the read) in
    Downtrend or Uptrend; a majority with no trend — « Compression » or « Choppy » when that alone is one, else
    « No trend »; from `BREADTH_MIN`, 30 % or fewer closing above their EMA 50 « Broad weakness », 70 % or more « Broad
    strength »; else « Mixed »."""
    idx = [i for i, s in enumerate(states) if s["family"] != NOT_READ]
    read = [states[i] for i in idx]
    n, unread = len(read), len(states) - len(read)
    if not read or unread > n:
        return {"word": NOT_READ, "case": "not read", "read": n, "unread": unread}
    if n < BREADTH_MIN and coins and volumes:
        at = [i for i in idx if coins[i] == lead]
        i = at[0] if at else max(idx, key=lambda j: volumes[j])
        return {"word": states[i]["state"].split(" · ")[0], "case": "lead", "lead": coins[i], "read": n,
                "unread": unread}
    fam = {f: sum(1 for s in read if s["family"] == f) for f in FAMILIES}
    for f in ("Downtrend", "Uptrend"):
        if fam[f] * 2 > n:
            return {"word": f, "case": "majority", "count": fam[f], "read": n, "unread": unread}
    if fam["No trend"] * 2 > n:
        for w in ("Compression", "Choppy"):
            k = sum(1 for s in read if s["state"] == w)
            if k * 2 > n:
                return {"word": w, "case": "majority", "count": k, "read": n, "unread": unread}
        return {"word": "No trend", "case": "majority", "count": fam["No trend"], "read": n, "unread": unread}
    if n < BREADTH_MIN:
        return {"word": "Mixed", "case": "mixed", "read": n, "unread": unread}
    above = sum(1 for s in read if s["obs"]["above_50"])
    if above * 100 <= n * BREADTH_WEAK:
        return {"word": "Broad weakness", "case": "breadth", "above_50": above, "read": n, "unread": unread}
    if above * 100 >= n * BREADTH_STRONG:
        return {"word": "Broad strength", "case": "breadth", "above_50": above, "read": n, "unread": unread}
    return {"word": "Mixed", "case": "mixed", "above_50": above, "read": n, "unread": unread}


# -- the Outlook ---------------------------------------------------------------------------------------------------

def thresholds() -> dict:
    """Every threshold a word of the Outlook is judged on (O77), as written."""
    return {"liquidity_usd": str(pivot4h.LIQUIDITY_FLOOR), "majority": "more than half of the markets read",
            "breadth_min": BREADTH_MIN, "breadth_weak_pct": BREADTH_WEAK, "breadth_strong_pct": BREADTH_STRONG,
            "trend_adx": readings.TREND_ADX, "trend_atr_buffer": readings.ATR_BUFFER,
            "stretch_atr": readings.STRETCH_ATR, "volatility_expanding": readings.EXPANDING,
            "volatility_compressed": readings.COMPRESSED, "channel": CHANNEL, "strong_pivot": STRONG,
            "divergence_life": DIV_LIFE, "stale_hours": STALE_MS // H, "leads": dict(LEADS)}


def info(doc: dict) -> str:
    """THE TEXT BEHIND OVERALL'S ⓘ (O76): its perimeter — the liquid markets read, one per instrument —, its instant,
    and what it is not."""
    n, read = doc["markets_listed"], doc["markets_read"]
    #: THE FOUR CLASSES NAMED (review of 5d6e45b8): Pre-IPO, Rates and the markets of no type are not counted
    who = f"the {n} crypto, stock, commodity and FX markets" if read == n else \
        f"{read} of the {n} crypto, stock, commodity and FX markets"
    floor = f"${(pivot4h.LIQUIDITY_FLOOR / 1_000_000).normalize():f}M"
    return (f"Overall reads {who} listed on Hyperliquid with more than {floor} of 24h volume, one per instrument, on "
            f"their Daily close of {_day(doc['close_ms'])}. Computed {_instant(doc['at_ms'])}. Our liquid universe, not "
            f"the global macro context.")


def outlook(markets: dict, *, at_ms: int) -> dict:
    """THE OUTLOOK at `at_ms` from `{coin: {"type": Hyperliquid's type, "volume": 24h notional, "daily": candles}}`:
    the liquid markets of the four classes, one vote per instrument, each judged on its Daily (`market_state`); each
    class's word and Overall's (`class_reading`); the cells; the ⓘ (O76); every word's facts (O77)."""
    liquid = {c: m for c, m in markets.items() if CLASS_OF.get(m.get("type")) and m.get("volume") is not None
              and pivot4h.liquid(D(str(m["volume"])))}
    voters = one_vote(liquid)
    order = sorted(voters, key=lambda c: (-D(str(voters[c]["volume"])), c))
    rows = {}
    for c in order:
        cls = CLASS_OF[voters[c]["type"]]
        s = market_state(c, voters[c].get("daily"), at_ms=at_ms, sessions=cls in SESSIONS)
        rows[c] = {"class": cls, "type": voters[c]["type"], "volume": str(voters[c]["volume"]), **s}
    classes = {}
    for cls in CLASSES:
        cs = [c for c in order if rows[c]["class"] == cls]
        got = class_reading([rows[c] for c in cs], coins=cs, volumes=[D(rows[c]["volume"]) for c in cs],
                            lead=LEADS[cls])
        by = {}
        for c in cs:
            by.setdefault(rows[c]["state"], []).append(c)
        classes[cls] = {**got, "markets": len(cs), "states": by}
    overall = class_reading([rows[c] for c in order])
    by = {}
    for c in order:
        by.setdefault(rows[c]["state"], []).append(c)
    overall.update(markets=len(order), states=by)
    cells = [{"cell": "Overall", "label": "Overall", "word": overall["word"]}]
    for cls in CLASSES:
        lead = classes[cls].get("lead")
        cells.append({"cell": cls, "label": f"{cls} · {underlying(lead)}" if lead else cls,
                      "word": classes[cls]["word"], **({"lead": lead} if lead else {})})
    closed_at = at_ms // H * H
    doc = {"schema": SCHEMA, "at_ms": at_ms, "close_ms": closed_at // DAY * DAY - DAY,
           "stale_after_ms": at_ms + STALE_MS, "cells": cells, "markets_listed": len(order),
           "markets_read": overall["read"], "overall": overall, "classes": classes,
           "not_voting": sorted(set(liquid) - set(voters)), "markets": rows, "thresholds": thresholds()}
    doc["info"] = info(doc)
    return doc


def shown(doc: dict, now_ms: int) -> dict:
    """WHAT THE HOME SHOWS of an Outlook at `now_ms`: the Outlook; 25 hours after its instant, every cell « — » and the
    ⓘ still saying the instant of the last computation (O2's stale state)."""
    stale = now_ms - doc["at_ms"] > STALE_MS
    cells = [{**c, "word": "—"} for c in doc["cells"]] if stale else doc["cells"]
    return {**doc, "cells": cells, "stale": stale}


# -- the file the pass writes, the Home reads ------------------------------------------------------------------------

def load(root) -> "dict | None":
    """The last Outlook written; None before any, or unreadable — the Home then shows « — »."""
    try:
        doc = json.loads((Path(root) / FILE).read_text())
        return doc if doc.get("schema") == SCHEMA else None
    except (OSError, ValueError):
        return None


def due(doc: "dict | None", *, now_ms: int) -> bool:
    """Is the day's Outlook to compute at `now_ms`: from 05:00 UTC, when none was computed this UTC day."""
    if now_ms % DAY < FROM_HOUR * H:
        return False
    return doc is None or doc["at_ms"] // DAY < now_ms // DAY


def write(root, *, now_ms: int, latest: dict) -> dict:
    """COMPUTE THE OUTLOOK AND WRITE IT (`FILE`, replaced whole): the markets and their 24h volume from `latest`, the
    capture the pass read (`capture.latest`), stale beyond `market_reading.CAPTURE_STALE_MS` — `NotComputed`, the next
    pass computes it —; each liquid market's Daily candles from the engine's cache (`daily_cache`), nothing read."""
    from openinterests.market import capture, daily_cache
    t = (latest or {}).get("t_ms")
    if not t or now_ms - int(t) > market_reading.CAPTURE_STALE_MS:
        raise NotComputed("the capture is stale")
    cats = latest.get("categories") or {}
    markets = {}
    for coin, v in (latest.get("ctx") or {}).items():
        kind = capture.category_of(coin, cats)
        vol = v[capture.DAY_NOTIONAL]
        m = {"type": kind, "volume": None if vol is None else D(str(vol))}
        if CLASS_OF.get(kind) and m["volume"] is not None and pivot4h.liquid(m["volume"]):
            kept = daily_cache._load(root, coin)
            m["daily"] = kept["rows"] if kept else None
        markets[coin] = m
    doc = outlook(markets, at_ms=now_ms)
    #: OVERALL NOT READ (no liquid market, or more unread than read — the night's Daily candles not kept yet): nothing
    #: written, the next pass computes it; the former Outlook goes stale meanwhile, never a day of « Not read »
    if doc["overall"]["word"] == NOT_READ:
        raise NotComputed(f"Overall not read: {doc['markets_read']} of {doc['markets_listed']} markets read")
    p = Path(root) / FILE
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps(doc, separators=(",", ":")))
    os.replace(tmp, p)
    return doc


def summary(doc: dict) -> str:
    """The pass's line: each cell's word, the markets read."""
    return (" · ".join(f"{c['label']} {c['word']}" for c in doc["cells"])
            + f"; {doc['markets_read']} of {doc['markets_listed']} markets read")
