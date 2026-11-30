"""THE MARKET READING — Trading Intelligence, lot 1 (`openinterests-reviews/81-trading-intelligence/CADRAGE.md`,
revision 3, §6.1 « Market Intelligence » and §7, lot 1; Vincent, 2026-11-30: « Le premier lot commun reste l'assemblage
des lectures de marché existantes : tendance Daily et 4H, participation, niveaux existants et contexte de l'univers »).

What the product already computes and assembles nowhere, for one market at a reference instant:
- THE TREND on the Daily and on 4h: `readings.trend`, as it is, on its inputs computed as the hourly facts pass computes
  them (`markets_facts.trend_of`, `levels_of` and the Builder's ADX judge: the last `indicators.WINDOW` closed candles
  of the unit, at least `indicators.MIN_CANDLES`; the EMA 20 and 50 on every closed candle read);
- PARTICIPATION at Data's periods: Volume × and the price's change over the last N closed hours (`closed_hours`, the
  pass's own functions), open interest against its capture a window earlier (`figures.change`, Markets'), read by
  Data's « Activity » and « Positioning change » (`readings.activity`, `readings.positioning`) — each counted once;
- THE REFERENCE LEVELS: the key-level matrix and its key references (`levels.matrix`, `levels.key_references`), as
  they are — no « levels that matter », no range bounds: they wait for the specification;
- THE FUNDING, as Data's « Book & funding » reads it (`readings.book`);
- THE MARKET'S REFERENCE, per the product's universes (`REFERENCES`);
and, over the universe, THE CONTEXT: each universe's reference's trend and its markets counted per trend state.

The same readings ON A ROW OF MARKETS' FACTS, as `app/columns.facts` already gives it — nothing more read (lot 1 file,
`81-trading-intelligence/LOT-1-MARKET-INTELLIGENCE.md`): `reading(f)`, a market's reading with Data's Price line;
`participation(f, window, side)`, volume and open interest as one element for a side; `outlook(rows, universe)`, the
universe's reference and its liquid markets counted by Daily trend.

Every value carries its source, its instant and the function that read it; a value the data cannot give is « not
evaluable » with its reason (`value` None, `why`), never guessed. Closed candles only, judged against the instant passed
in: no clock, no file, no network, and no order, account, execution or page module is loaded (`tests/
test_market_reading.py`). No outlook sentence, no rule, threshold or setup of its own."""
from __future__ import annotations

from decimal import Decimal

from openinterests.ideas import indicators, pivot4h
from openinterests.ideas.strategies import levels
from openinterests.market import closed_hours, figures, readings

D = Decimal
H, H4, DAY = 3_600_000, 4 * 3_600_000, 86_400_000
NOT_EVALUABLE = "not evaluable"
#: THE SCALES OF THE READING (framing 81, §6.1): the context on the Daily, the structure on 4h — `readings.trend`'s units
SCALES = ("1D", "4h")
#: THE TREND STATES `readings.trend` RETURNS, and a scale not evaluable
STATES = ("up", "down", "none", NOT_EVALUABLE)
#: THE PERIODS PARTICIPATION IS READ AT: Data's (`readings.WINDOWS`)
WINDOWS = readings.WINDOWS
#: THE KEY REFERENCES OF EACH SCALE: `levels.key_references`' setup unit — on 4h, the Daily's and longer periods; on the
#: Daily, the Weekly's and longer
KEY_UNITS = {"4h": "4h", "Daily": "Daily"}
#: THE MARKET OF REFERENCE OF A UNIVERSE (Hyperliquid's `perpCategories`, `columns.TYPES`): the product's own, from the
#: system rules (`ideas/systems/rdt-swing/v1.json`, `modes.relative-strength.references`; the test holds them equal) —
#: the other universes have none
REFERENCES = {"Crypto": "BTC", "Stocks": "xyz:SP500"}
#: A CAPTURE OLDER THAN THIS IS NOT CURRENT (`columns.CAPTURE_STALE_MS`, D4; the test holds them equal)
CAPTURE_STALE_MS = 15 * 60_000

CANDLES = {"1D": "Hyperliquid 1D candles", "4h": "Hyperliquid 4h candles", "1h": "Hyperliquid 1h candles"}
CAPTURE = "Hyperliquid asset contexts (capture)"
#: A MARKET HYPERLIQUID LISTS IN NO UNIVERSE (`columns.category_of`'s None) — never a universe not read
NOT_LISTED = "market not listed in a universe"


def piece(value, *, source: str, at_ms, by: str, why: "str | None" = None, **more) -> dict:
    """A value with its source, its instant and the function that read it; `value` None is « not evaluable », `why`."""
    return {"value": value, "source": source, "at_ms": at_ms, "by": by,
            "why": None if value is not None else (why or NOT_EVALUABLE), **more}


# -- the trend ----------------------------------------------------------------------------------------------------

def _closed(candles, step: int, closed_at: int) -> list:
    return [k for k in candles if k["t"] + step <= closed_at]


def at_ms_signal(closed_at: int) -> int:
    """The last 4h signal candle's open at `closed_at` (`markets_facts.reading`'s `signal_candle_ms`)."""
    return closed_at // H4 * H4 - H4


def _trend_inputs(daily, four_hours, closed_at: int) -> tuple:
    """`(row, {unit: why}, {unit: instant})`: the row `readings.trend` reads — each unit's last close, +DI, −DI, ADX 14
    and ATR 14 on its last `indicators.WINDOW` closed candles (at least `MIN_CANDLES`; the Daily ADX the pass's own,
    below), the EMA 20 and 50 on every closed candle read (`markets_facts.levels_of` for the Daily, `trend_of` for
    4h)."""
    row, why, at = {"levels": {}}, {}, {}
    for unit, tag, cs, step in (("1D", "1D", daily, DAY), ("4h", "4H", four_hours, H4)):
        if isinstance(cs, str):
            why[unit] = cs
            continue
        whole = _closed(cs, step, closed_at)
        cut = whole[-indicators.WINDOW:]
        if len(cut) < indicators.MIN_CANDLES:
            why[unit] = "daily history too short" if unit == "1D" else "4h history too short"
            continue
        adx, plus, minus = indicators.dmi_last(cut, 14)
        if unit == "1D":
            #: THE DAILY ADX AS THE PASS WRITES IT: the Builder's judge (`facts_of` calls `evaluate.judge` without
            #: `last`) reads the Daily candles closed by the last 4h signal candle — from 00:00 to 04:00 UTC the day
            #: before the one +DI and −DI read (`trend_of`, `last=True`); reproduced, so that the reading is the row Data
            #: reads at every hour (independent review of 46e5fa08), never corrected here
            by_signal = _closed(cs, step, at_ms_signal(closed_at))[-indicators.WINDOW:]
            if len(by_signal) < indicators.MIN_CANDLES:
                why[unit] = "daily history too short"
                continue
            adx = indicators.adx_last(by_signal, 14)
        for m, x in (("close", cut[-1]["c"]), ("di_plus", plus), ("di_minus", minus), ("adx", adx),
                     ("atr", indicators.atr_last(cut, 14))):
            row.setdefault(m, {})[unit] = D(str(x))
        at[unit] = cut[-1]["t"] + step
        for n in (20, 50):
            if len(whole) < n:
                why[unit] = f"EMA {n} · {tag}: {len(whole)} closed candles, {n} needed"
                continue
            row["levels"][f"EMA {n} · {tag}"] = D(str(indicators.ema_last(whole, n)))
    return row, why, at


def trend(daily, four_hours, *, at_ms: int) -> dict:
    """`{"1D": piece, "4h": piece}`: `readings.trend` on each scale, its inputs beside it."""
    closed_at = at_ms // H * H
    row, why, at = _trend_inputs(daily, four_hours, closed_at)
    out = {}
    for unit, tag in (("1D", "1D"), ("4h", "4H")):
        state = readings.trend(row, unit)
        inputs = {m: (row.get(m) or {}).get(unit) for m in ("close", "di_plus", "di_minus", "adx", "atr")}
        inputs.update(ema_20=row["levels"].get(f"EMA 20 · {tag}"), ema_50=row["levels"].get(f"EMA 50 · {tag}"))
        out[unit] = piece(state, source=CANDLES[unit], at_ms=at.get(unit, at_ms), by="market.readings.trend",
                          why=why.get(unit), inputs=inputs)
    return out


# -- the capture --------------------------------------------------------------------------------------------------

def _capture_why(capture, at_ms: int) -> "str | None":
    """Why the market's capture line cannot be read at `at_ms` — none, after the instant, or no longer current."""
    if not capture or capture.get("t_ms") is None:
        return "no capture"
    if capture["t_ms"] > at_ms:
        return "capture after the instant"
    if at_ms - capture["t_ms"] > CAPTURE_STALE_MS:
        return f"capture older than {CAPTURE_STALE_MS // 60_000} minutes at the instant"
    return None


# -- participation ------------------------------------------------------------------------------------------------

def participation_from_candles(hours, daily, capture, oi_before, *, at_ms: int) -> dict:
    """`{window: {volume_x, price_change, oi_change, activity, positioning}}` at Data's periods: the pass's measures over
    the last N closed hours, the open interest's change against its capture a window earlier, and Data's two readings
    of them."""
    end = at_ms // H * H
    by = {int(k["t"]): k for k in hours} if not isinstance(hours, str) else {}
    usd_at = {t: k["v"] * k["c"] for t, k in by.items()}
    cap_why = _capture_why(capture, at_ms)
    cap_at = (capture or {}).get("t_ms") if cap_why is None else at_ms
    out = {}
    for w in WINDOWS:
        n = closed_hours.HOURS[w]
        if isinstance(hours, str):
            vx, vx_why, pc, pc_why = None, hours, None, hours
        else:
            vx, vx_why = (closed_hours.volume_x_week(usd_at, daily, end) if w == "7d"
                          else closed_hours.volume_x(usd_at, end, n))
            #: THREE DECIMALS KEPT, as the pass writes Volume × (`markets_facts.facts_of`)
            vx = None if vx is None else vx.quantize(D("0.001"))
            pc, pc_why = closed_hours.price_change(by, end, n)
        oi, oi_why = None, cap_why
        if cap_why is None:
            base = (oi_before or {}).get(w)
            if not base or base.get("oi") is None:
                oi_why = f"no capture {w} earlier"
            elif base.get("t_ms") is None or base["t_ms"] > capture["t_ms"]:
                oi_why = f"the capture {w} earlier is dated after its capture"
            else:
                oi = figures.change(capture.get("oi"), base["oi"])
                oi_why = None if oi is not None else "open interest not read"
        row = {"volume_x": {w: vx}, "price_change": {w: pc}, "oi_change": {w: oi}}
        act, pos = readings.activity(row, w), readings.positioning(row, w)
        hours_source = CANDLES["1h"] + (" and 1D candles" if w == "7d" else "")
        out[w] = {
            "volume_x": piece(vx, source=hours_source, at_ms=end, why=vx_why,
                              by="market.closed_hours." + ("volume_x_week" if w == "7d" else "volume_x")),
            "price_change": piece(pc, source=CANDLES["1h"], at_ms=end, why=pc_why,
                                  by="market.closed_hours.price_change"),
            "oi_change": piece(oi, source=CAPTURE, at_ms=cap_at, why=oi_why, by="market.figures.change"),
            "activity": piece(act if act["tone"] != readings.NA else None, source=hours_source, at_ms=end,
                              why=vx_why, by="market.readings.activity"),
            "positioning": piece(pos if pos["tone"] != readings.NA else None,
                                 source=f"{CAPTURE} and {CANDLES['1h']}", at_ms=cap_at, why=oi_why,
                                 by="market.readings.positioning"),
        }
    return out


# -- the market ---------------------------------------------------------------------------------------------------

def market_reading(coin: str, *, at_ms: int, daily, four_hours, hours, capture: "dict | None" = None,
                   oi_before: "dict | None" = None) -> dict:
    """ONE MARKET AT `at_ms` (UTC ms), from its Hyperliquid candles — `daily`, `four_hours`, `hours`: lists of
    `{t, o, h, l, c, v}` in Decimal, oldest first, or the reason they were not read; a candle not closed at `at_ms` is
    never read — and its line of the capture: `capture` `{t_ms, oi (contracts), funding (hourly rate), universe
    (`columns.category_of`'s word, None unlisted)}`, `oi_before` `{window: {oi, t_ms}}` the captures a window earlier
    (`columns.bases`). Returns `{coin, at_ms, trend, participation, levels, funding, universe, reference}`."""
    cap_why = _capture_why(capture, at_ms)
    cap_at = capture["t_ms"] if cap_why is None else at_ms
    rate = capture.get("funding") if cap_why is None else None
    funding = piece(rate, source=CAPTURE, at_ms=cap_at, by="market.readings.book",
                    why=cap_why or "funding not read",
                    reading=None if rate is None else readings.book({"funding": D(str(rate))}))
    universe = capture.get("universe") if cap_why is None else None
    reference = REFERENCES.get(universe) if universe else None
    return {
        "coin": coin, "at_ms": at_ms,
        "trend": trend(daily, four_hours, at_ms=at_ms),
        "participation": participation_from_candles(hours, daily, capture, oi_before, at_ms=at_ms),
        "levels": reference_levels(daily, four_hours, at_ms=at_ms),
        "funding": funding,
        "universe": piece(universe, source="Hyperliquid perpCategories (capture)", at_ms=cap_at,
                          by="app.columns.category_of", why=cap_why or NOT_LISTED),
        "reference": piece(reference, source="ideas/systems/rdt-swing/v1.json", at_ms=cap_at,
                           by="market.market_reading.REFERENCES",
                           why=(cap_why or NOT_LISTED) if not universe
                           else f"no reference market for {universe}"),
    }


def reference_levels(daily, four_hours, *, at_ms: int) -> dict:
    """`{matrix, key_references: {"4h", "Daily"}}`: the key-level matrix and the key references of each scale, as
    `levels` gives them — a reference the history does not establish leaves its scale not evaluable, its known part
    kept (`known`)."""
    source = f"{CANDLES['1D']} and {CANDLES['4h']}"
    if isinstance(daily, str) or isinstance(four_hours, str):
        matrix = piece(None, source=source, at_ms=at_ms, by="ideas.strategies.levels.matrix",
                       why=daily if isinstance(daily, str) else four_hours)
    else:
        matrix = piece(levels.matrix(daily, four_hours, at_ms=at_ms), source=source, at_ms=at_ms,
                       by="ideas.strategies.levels.matrix")
    keys = {}
    for scale, unit in KEY_UNITS.items():
        refs, why = levels.key_references(daily, four_hours, at_ms=at_ms, setup_unit=unit)
        keys[scale] = piece(refs if why is None else None, source=source, at_ms=at_ms,
                            by="ideas.strategies.levels.key_references", why=why, known=refs)
    return {"matrix": matrix, "key_references": keys}


# -- the universe -------------------------------------------------------------------------------------------------

def universe_context(markets: list, *, at_ms: int) -> dict:
    """THE UNIVERSE CONTEXT at `at_ms`, from market readings of that instant (`market_reading`; another instant is
    refused): for each universe read, its reference's trend on each scale (« not evaluable » when the reference was not
    read) and its markets counted per trend state and scale; the markets listed in no universe, by name, and apart the
    markets whose universe was not read (their capture absent, stale or later) — UNKNOWN is never « no universe »."""
    if any(m["at_ms"] != at_ms for m in markets):
        raise ValueError("every market reading of a universe context is at its instant")
    by_coin = {m["coin"]: m for m in markets}
    out, unlisted, unread = {}, [], []
    for m in markets:
        u = m["universe"]["value"]
        if u is None:
            (unlisted if m["universe"]["why"] == NOT_LISTED else unread).append(m["coin"])
            continue
        if u not in out:
            out[u] = {"markets": 0, "by_state": {s: {x: 0 for x in STATES} for s in SCALES},
                      "reference": _reference(u, by_coin, at_ms)}
        out[u]["markets"] += 1
        for s in SCALES:
            out[u]["by_state"][s][m["trend"][s]["value"] or NOT_EVALUABLE] += 1
    return {"at_ms": at_ms, "universes": out, "not_classified": sorted(unlisted),
            "universe_not_read": sorted(unread)}


def _reference(universe: str, by_coin: dict, at_ms: int) -> dict:
    coin = REFERENCES.get(universe)
    if coin is None:
        return {"coin": None, "why": f"no reference market for {universe}", "trend": None}
    read = by_coin.get(coin)
    if read is None:
        return {"coin": coin, "why": None,
                "trend": {s: piece(None, source=CANDLES[s], at_ms=at_ms, by="market.readings.trend",
                                   why=f"{coin} not read at the instant") for s in SCALES}}
    return {"coin": coin, "why": None, "trend": {s: read["trend"][s] for s in SCALES}}


# -- on a row of Markets' facts: a market's reading, its participation, a universe's outlook ----------------------
#: (`openinterests-reviews/81-trading-intelligence/LOT-1-MARKET-INTELLIGENCE.md`, « Ce que le lot livre »): the same
#: readings on the row `app/columns.facts` already gives — the pages and Markets call them on the rows they hold, nothing
#: more read; every word is `readings`', none written here

#: THE PERIOD OF A MARKET'S READING: the day's
PERIOD = "24h"
#: THE SIDES A PARTICIPATION IS READ FOR
SIDES = ("long", "short")
#: POSITIONING'S WORDS WHEN OPEN INTEREST RISES WITH THE PRICE GOING EACH SIDE'S WAY (`readings.positioning`)
OI_WITH = {"long": "OI rising as price rises", "short": "OI rising as price falls"}


def reading(f: dict) -> dict:
    """A MARKET'S READING on its row of facts: `trend_1d`, `trend_4h` (`readings.trend`: « up », « down », « none », None
    when an input is not read); `words`, `line2`, `tone`, Data's Price line (`readings.price`); `activity`,
    `positioning`, `volatility`, `book`, Data's interpretations for the day; `read`, whether each was read whole."""
    price = readings.price(f)
    got = {"activity": readings.activity(f, PERIOD), "positioning": readings.positioning(f, PERIOD),
           "volatility": readings.volatility(f), "book": readings.book(f)}
    return {"trend_1d": readings.trend(f, "1D"), "trend_4h": readings.trend(f, "4h"),
            "words": price["words"], "line2": price["line2"], "tone": price["tone"], **got,
            "read": {"price": price["read"], **{k: r["read"] for k, r in got.items()}}}


def participation(f: dict, window: str, side: str) -> "str | None":
    """ONE ELEMENT, VOLUME AND OPEN INTEREST COUNTED ONCE (LOT-1 file): « favorable » when Data's Activity says « Heavy
    volume » or its Positioning change says open interest rising as the price goes `side`'s way; « unfavorable » when
    Activity says « Thin volume »; « neutral » otherwise; None when what is not read could change the answer — never
    « neutral » for a reading not made. The spot and perps flows do not enter (study 76)."""
    if side not in SIDES:
        raise ValueError(f"a side is one of {SIDES}")
    act, pos = readings.activity(f, window), readings.positioning(f, window)
    heavy = None if act["tone"] == readings.NA else act["words"].startswith("Heavy volume")
    thin = None if act["tone"] == readings.NA else act["words"].startswith("Thin volume")
    #: « OI RISING » ALONE: the price not read — its way unknown —, or read flat as shown (0.00 %, `figures.as_shown`) —
    #: no side's way (review of 6a51f64e)
    price_unread = (f.get("price_change") or {}).get(window) is None
    with_side = (None if pos["tone"] == readings.NA or (pos["words"] == "OI rising" and price_unread)
                 else pos["words"] == OI_WITH[side])
    if heavy or with_side:
        return "favorable"
    if heavy is None or with_side is None:
        return None
    return "unfavorable" if thin else "neutral"


def liquid(f: dict) -> "bool | None":
    """IS THE MARKET LIQUID: its 24h notional (`columns.facts`' « volume », Hyperliquid's) above the product's floor
    (`pivot4h.liquid`, `scan.LIQUIDITY_FLOOR`); None when not read."""
    v = f.get("volume")
    return None if v is None else pivot4h.liquid(D(str(v)))


def outlook(rows: dict, universe: str) -> dict:
    """A UNIVERSE'S OUTLOOK on the rows of Markets' facts (`{coin: row}`, `columns.facts`): its reference (`REFERENCES`)
    and that reference's `reading` (None when it has none or its row is absent); its LIQUID markets (`liquid`) — the
    rows of that type (`columns.TYPES`' word) — counted by `trend_1d`: up, down, none, and not_read, never « none »;
    `n` their number, the four counts' sum; `liquidity_not_read`, its markets whose 24h notional was not read;
    `rows_not_read`, the rows whose type and notional were not read (a stale capture's, `columns.facts`, D4: the
    universe they belong to unknown — an unlisted market, its notional read, is in no universe); `read`, none of either
    — « LES NON LUES SONT COMPTÉES, PAS MASQUÉES » (LOT-1 file): never zero counts as if read."""
    ref = REFERENCES.get(universe)
    counts = {"up": 0, "down": 0, "none": 0, "not_read": 0}
    unread = 0
    no_type = sum(1 for f in rows.values() if f.get("type") is None and f.get("volume") is None)
    for f in rows.values():
        if f.get("type") != universe:
            continue
        ok = liquid(f)
        if ok is None:
            unread += 1
        elif ok:
            counts[readings.trend(f, "1D") or "not_read"] += 1
    return {"universe": universe, "reference": ref, "reading": reading(rows[ref]) if ref in rows else None,
            "counts": counts, "n": sum(counts.values()), "liquidity_not_read": unread, "rows_not_read": no_type,
            "read": unread == 0 and no_type == 0}
