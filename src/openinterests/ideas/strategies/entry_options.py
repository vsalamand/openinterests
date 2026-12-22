"""THE LIMITS A TRADE CAN BE ENTERED AT, CHOSEN AT THE TRADE (Builder cadrage 42, § 1 and § 2; R5 ratified by Vincent
2026-11-01): the conditions a limit sits on, priced from the candles CLOSED at the recommendation's close — Market is the
plan's own entry, never listed here.

- **Fib 38.2 · 50 · 61.8 %** — Low (a Long): the last swing low confirmed (Williams' pivot, 2 candles each side) on the
  Setup's unit at or before the Setup's close; High: the highest high of the entry unit's closed candles from the one that
  made that low to the instant. Price = High − x × (High − Low). A Short is the mirror: High the last swing high, Low the
  lowest low since, Price = Low + x × (High − Low).
- **Nearest support** (« Nearest resistance » for a Short; R5) — the admissible key reference closest under the price
  (above, a Short's): Open, Previous high or Previous low of the periods longer than the Setup's unit
  (`levels.key_references`); equal values, the longer period. One the strategy names itself appears once, under its name.
- **A level the strategy names** — its period levels (« Weekly · Previous low »), at their value at the instant. Never a
  level it does not name.
- **EMA 20 · 50 · 200** — on the Setup's unit, on the whole history read (R4), at its last close before the instant.

Each option is `{"name", "price", "words"}` — `words` its anchors or its origin, said where its price is shown; an EMA's
carries its `curve`, `[[time s, value], …]`, drawn on the chart once it is chosen. Whether an
option can live (the stop, the price now, the Target) is judged where the price now is read, at the trade. An option its
candles cannot price is not listed and its reason is kept (`unknown`): never a price guessed.
Pure: nothing here reads a file or the network."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.ideas import pivot4h
from openinterests.simulation.strategy_ema import ema

from openinterests.orders import manual

from . import configuration as cf
from . import evaluate as ev
from . import levels as lv

FIBS = ("38.2", "50", "61.8")
#: A MANUAL TRADE'S FIB (D4, Vincent 2026-11-07: « regarder les standards et ce qui se fait »): the standard levels, and
#: swings as TradingView's Auto Fib Retracement finds them — a ZigZag: a pivot is the extreme of DEPTH candles around it
#: (half each side), the line turns only on a move of DEVIATION × ATR(ATR_N) from its last point
MANUAL_FIBS = ("23.6", "38.2", "50", "61.8", "78.6")
ZZ_DEPTH, ZZ_DEVIATION, ZZ_ATR = 10, 3, 10
EMAS = (20, 50, 200)
#: AN EMA'S CURVE ON THE CHART: its last points on the Setup's unit, enough for any frame the page opens on
CURVE = 150
#: THE NEAREST KEY REFERENCE, BY SIDE (R5): a Long's limit sits under the price, a Short's above it
NEAREST = {"long": "Nearest support", "short": "Nearest resistance"}
_UNIT = {"1h": "1h", "4h": "4h", "Daily": "1D"}


def _plain(x) -> str:
    return format(D(str(x)).normalize(), "f")


def level_name(period: str, element: str) -> str:
    """« Weekly · Previous low », « Monthly · Open » — the matrix's level in the page's words."""
    words = lv.NAMES[element]
    return f"{period} · {words[:1]}{words[1:].lower()}"


def _closed(r: ev.Reading, tf: str) -> "list | str":
    got = ev._Facts(r, True).candles(_UNIT[tf], full=True)
    return got if isinstance(got, str) else got[0]


def fib(setup: list, entry: list, *, step: int, setup_close_ms: int, short: bool) -> "tuple | str":
    """(low, high, the anchor's candle time) of the retracement, or why it cannot be drawn. `setup` the Setup unit's
    closed candles (each `step` long), `entry` the entry unit's."""
    last = max((i for i, k in enumerate(setup) if k["t"] + step <= setup_close_ms), default=None)
    if last is None:
        return "no Setup candle closed"
    side = "H" if short else "L"
    piv = [(i, p) for i, p, s in pivot4h._pivots(setup, last) if s == side and i + pivot4h.PIVOT_SIDE <= last]
    if not piv:
        return f"no swing {'high' if short else 'low'} confirmed on the Setup's unit"
    i, anchor = piv[-1]
    t0 = setup[i]["t"]
    key = "h" if short else "l"
    #: THE ENTRY UNIT'S CANDLE THAT MADE THE ANCHOR: within the Setup candle, at its extreme
    start = next((k["t"] for k in entry if t0 <= k["t"] < t0 + step and k[key] == anchor), None)
    if start is None:
        return "the anchor's candle is not in the entry unit's history read"
    since = [k for k in entry if k["t"] >= start]
    far = min(k["l"] for k in since) if short else max(k["h"] for k in since)
    low, high = (far, anchor) if short else (anchor, far)
    if high <= low:
        return "no retracement since the anchor"
    return D(str(low)), D(str(high)), t0


def compute(doc: dict, r: ev.Reading, record: dict, *, at_ms: int, sz: "int | None" = None) -> dict:
    """`{"at_ms", "options": [...], "unknown": {name: why}}` for the recommendation `record` issued at the close `at_ms`
    (its configuration, direction, stop and Target read from it), `r` the reading judged at that close; given the
    contract's size decimals `sz`, each option on the price grid with its Target (`_on_the_grid`)."""
    rules = cf.read(doc)
    setup_tf, entry_tf = rules["configuration"]["timeframe"], rules["entry"]["timeframe"]
    short = record["direction"] == "short"
    price = D(str(record["entry"]["reference_price"] or record["entry"]["worst_entry"]))
    options, unknown = [], {}
    setup, entry = _closed(r, setup_tf), _closed(r, entry_tf)
    # -- Fib ----------------------------------------------------------------------------------------------------------
    got = (setup if isinstance(setup, str) else entry if isinstance(entry, str)
           else fib(setup, entry, step=cf.STEP[setup_tf], setup_close_ms=int(record["configuration"]["confirmed_ms"]),
                    short=short))
    if isinstance(got, str):
        unknown["Fib"] = got
    else:
        low, high, _t = got
        for x in FIBS:
            px = low + D(x) / 100 * (high - low) if short else high - D(x) / 100 * (high - low)
            ends = f"{_plain(high)} → {_plain(low)}" if short else f"{_plain(low)} → {_plain(high)}"
            options.append({"name": f"Fib {x} %", "price": _plain(px), "words": f"Fib {x} % · {ends}"})
    # -- the levels the strategy names, then the nearest key reference (R5) ------------------------------------------
    m = lv.matrix(r.daily if not isinstance(r.daily, str) else [],
                  r.four_hours if not isinstance(r.four_hours, str) else [], at_ms=at_ms)
    named = []
    for c in doc["selection"]["criteria"]:
        if c.get("enabled") is False:
            continue
        p = c.get("params") or {}
        if c["element"] == "level.key":
            pair = (p.get("timeframe"), p.get("element"))
        elif c["element"] == "level.condition" and p.get("kind", "period") == "period":
            pair = (p.get("period"), p.get("level"))
        else:
            continue
        cell = (m.get(pair[0]) or {}).get(pair[1]) or {}
        if pair in named or "value" not in cell:
            if pair not in named and pair[0] in lv.TIMEFRAMES and pair[1] in lv.ELEMENTS:
                unknown[level_name(*pair)] = "its level is not known at this close"
            continue
        named.append(pair)
        options.append({"name": level_name(*pair), "price": _plain(cell["value"]), "words": level_name(*pair)})
    refs, why = lv.key_references(r.daily, r.four_hours, at_ms=at_ms, setup_unit=setup_tf)
    #: A REFERENCE NOT KNOWN CHOOSES NOTHING (independent review of #1093): its reason is said, never a nearer one
    side = [] if why else [x for x in refs if (x[0] > price if short else x[0] < price)]
    if side:
        rank = {tf: i for i, tf in enumerate(lv.TIMEFRAMES)}
        near = (min if short else max)(x[0] for x in side)
        value, period, element, _origin = max([x for x in side if x[0] == near], key=lambda x: rank[x[1]])
        #: ONE PLACE FOR ONE LEVEL: a reference the strategy names, or one at a named level's value, under its name
        names = {level_name(*n) for n in named}
        if (period, element) not in named and not any(o["name"] in names and D(o["price"]) == value for o in options):
            options.append({"name": NEAREST["short" if short else "long"], "price": _plain(value),
                            "words": level_name(period, element)})
    else:
        unknown[NEAREST["short" if short else "long"]] = why or f"no key reference {'above' if short else 'under'} the price"
    # -- EMA on the Setup's unit, the whole history read (R4) --------------------------------------------------------
    for n in EMAS:
        if isinstance(setup, str) or len(setup) < n:
            unknown[f"EMA {n}"] = setup if isinstance(setup, str) else f"{setup_tf} history too short for EMA {n}"
            continue
        series = ema([k["c"] for k in setup], n)
        #: THE CURVE THE LIMIT SITS ON, DRAWN WHEN IT IS CHOSEN (maquette j6): its last points, each at its candle
        curve = [[int(k["t"]) // 1000, float(v)] for k, v in zip(setup[n - 1:], series)][-CURVE:]
        options.append({"name": f"EMA {n}", "price": _plain(series[-1]), "words": f"EMA {n} · {setup_tf}",
                        "curve": curve})
    if sz is not None:
        options = [_on_the_grid(o, record, sz) for o in options]
    return {"at_ms": int(at_ms), "options": options, **({"unknown": unknown} if unknown else {})}


def _on_the_grid(o: dict, record: dict, sz: int) -> dict:
    """AN OPTION AS ITS ORDER WOULD SEND IT: its price at the contract's step (a buy rounded down, a sell up) and its
    Target — in R from that price, as a limit's always is (`composer.at_limit`); a level's unchanged. One the contract
    cannot represent keeps its price and says so."""
    from openinterests.execution.l4.intention import BUY, SELL, representable_price
    from . import composer
    short = record["direction"] == "short"
    px = representable_price(float(D(o["price"])), side=SELL if short else BUY, sz_decimals=sz, ecart=D(0))
    if px is None:
        return dict(o, why="not representable on this contract")
    target = composer.at_limit(record["direction"], px, record["stop"], record["target"], sz)
    return dict(o, price=_plain(px), target=_plain(target["price"]))


# -- a manual trade's assisted prices (manual trade process mandate §1.3, lot 2b) ---------------------------------------

#: THE CHART'S UNITS THE MENUS PRICE ON (A7): 15m and 1W have none
MANUAL_UNITS = {"1h": "1h", "4h": "4h", "1d": "Daily"}
#: A PERIOD'S LEVELS A MANUAL TRADE IS OFFERED (mandate §1.3): Open, Previous high, Previous low of the periods longer
#: than the unit
PERIOD_ELEMENTS = ("open", "prev_high", "prev_low")


def zigzag(candles: list) -> list:
    """THE SWINGS OF `candles` (closed, oldest first), as TradingView's Auto Fib Retracement draws them: `[(index, price,
    "H" | "L")]`, alternating — a candle the highest (lowest) of `ZZ_DEPTH` around it, kept when it turns from the last
    point by `ZZ_DEVIATION` × ATR(`ZZ_ATR`) relative to the close, both read on the candle that confirms it (half the
    depth later; Wilder's ATR, as `ta.atr`, none before its first `ZZ_ATR` candles: no turn), else a more extreme point
    of the same side moves the last one."""
    half = ZZ_DEPTH // 2
    hi = [D(str(k["h"])) for k in candles]
    lo = [D(str(k["l"])) for k in candles]
    cl = [D(str(k["c"])) for k in candles]
    tr = [hi[0] - lo[0]] + [max(hi[i] - lo[i], abs(hi[i] - cl[i - 1]), abs(lo[i] - cl[i - 1])) for i in range(1, len(candles))]
    atr = [None] * len(candles)
    for j in range(ZZ_ATR - 1, len(candles)):
        atr[j] = (sum(tr[:ZZ_ATR]) / ZZ_ATR if j == ZZ_ATR - 1
                  else (atr[j - 1] * (ZZ_ATR - 1) + tr[j]) / ZZ_ATR)
    out = []
    for i in range(half, len(candles) - half):
        b = i + half                                    # the candle that confirms it
        turn = atr[b] / cl[b] * ZZ_DEVIATION if atr[b] is not None and cl[b] else None
        for side, px, ok in (("H", hi[i], hi[i] == max(hi[i - half:i + half + 1])),
                             ("L", lo[i], lo[i] == min(lo[i - half:i + half + 1]))):
            if not ok:
                continue
            if out and out[-1][2] == side:
                if (px > out[-1][1]) if side == "H" else (px < out[-1][1]):
                    out[-1] = (i, px, side)
                continue
            if out and (turn is None or abs(px / out[-1][1] - 1) < turn):
                continue
            out.append((i, px, side))
    return out


def manual_fib(candles: list, *, step: int, at_ms: int, short: bool) -> "dict":
    """A MANUAL TRADE'S RETRACEMENT (D4): the last move whose start still holds — a Long's last swing low (`zigzag`) no
    closed candle's low under since, to the highest high since; a Short's last swing high no closed candle's high over
    since, to the lowest low since (its last candle at that extreme). `{"low", "high", "t_low", "t_high"}`, or `{"why"}` (with the candle `t` of a one-candle move)."""
    closed = [k for k in candles if k["t"] + step <= at_ms]
    if not closed:
        return {"why": "no candle closed"}
    side = "H" if short else "L"
    starts = [z for z in zigzag(closed) if z[2] == side]
    for i, px, _s in reversed(starts):
        after = closed[i + 1:]
        if any(D(str(k["h"])) > px for k in after) if short else any(D(str(k["l"])) < px for k in after):
            continue
        since = closed[i:]
        #: THE LAST CANDLE AT THE EXTREME: the price back to it later is a move, never « one candle »
        ext = (min(D(str(k["l"])) for k in since) if short else max(D(str(k["h"])) for k in since))
        far = next(k for k in reversed(since) if D(str(k["l"] if short else k["h"])) == ext)
        if far is closed[i]:
            return {"why": "one-candle move", "t": closed[i]["t"]}
        end = D(str(far["l"] if short else far["h"]))
        low, high = (end, px) if short else (px, end)
        return {"low": low, "high": high, "t_low": far["t"] if short else closed[i]["t"],
                "t_high": closed[i]["t"] if short else far["t"]}
    return {"why": "start broken" if starts else f"no swing {'high' if short else 'low'} on the unit"}


#: THE MOVES A MANUAL ENTRY'S FIB IS OFFERED ON (R1, reviews/47, ratified by Vincent 2026-11-07): up to three
MOVES = 3
#: A PERIOD'S WORD IN A PREVIOUS LEVEL'S NAME, AND ITS LETTER IN THE SHORT ONE (R6: TradingView's key-levels scripts)
_PREV = {"4H": "4H", "Daily": "Day", "Weekly": "Week", "Monthly": "Month", "Quarterly": "Quarter", "Yearly": "Year"}
_LETTER = {"4H": "4H", "Daily": "D", "Weekly": "W", "Monthly": "M", "Quarterly": "Q", "Yearly": "Y"}


def level_label(period: str, element: str) -> str:
    """THE LEVEL'S NORMAL NAME, AS THE LIST SAYS IT (R6, Vincent 2026-11-07: « afficher le nom normal »): « Weekly Open »,
    « Previous Day High »."""
    if element == "open":
        return f"{period} Open"
    return f"Previous {_PREV[period]} {'High' if element == 'prev_high' else 'Low'}"


def level_short(period: str, element: str) -> str:
    """THE LEVEL'S SHORT NAME, AS THE CHART SAYS IT (R6: « le raccourci est plutôt pour le chart »): « WO », « PDH »,
    « P4HL »."""
    if element == "open":
        return f"{_LETTER[period]}O"
    return f"P{_LETTER[period]}{'H' if element == 'prev_high' else 'L'}"


def fib_moves(candles: list, *, step: int, at_ms: int, short: bool, n: int = MOVES) -> list:
    """THE MOVES ON OFFER, NEWEST FIRST (R1): from each swing high (a Long's low) of the ZigZag (`zigzag`) still holding
    — no closed candle beyond it since — to the extreme reached since, its last candle at that extreme; a move of one
    candle is not one. The first is the default, `manual_fib`'s. `[{"low", "high", "t_low", "t_high"}]`."""
    closed = [k for k in candles if k["t"] + step <= at_ms]
    if not closed:
        return []
    out = []
    for i, px, side in reversed(zigzag(closed)):
        if side != ("H" if short else "L"):
            continue
        if any(D(str(k["h"])) > px for k in closed[i + 1:]) if short else any(D(str(k["l"])) < px for k in closed[i + 1:]):
            continue
        since = closed[i:]
        ext = min(D(str(k["l"])) for k in since) if short else max(D(str(k["h"])) for k in since)
        far = next(k for k in reversed(since) if D(str(k["l"] if short else k["h"])) == ext)
        if far is closed[i]:
            continue
        low, high = (ext, px) if short else (px, ext)
        out.append({"low": low, "high": high, "t_low": far["t"] if short else closed[i]["t"],
                    "t_high": closed[i]["t"] if short else far["t"]})
        if len(out) == n:
            break
    return out


def _rr(entry_px, stop_px, target_px) -> "str | None":
    """A TRADE'S RR, ONE DECIMAL, HALF UP — as the window's field writes it (independent review: 1.25 read « 1.2 » on its
    row, « 1.3 » in the field)."""
    from decimal import ROUND_HALF_UP
    #: NONE ONCE THE STOP IS AT OR PAST THE ENTRY: nothing is risked any more (the window's `rrw`, the same rule)
    if None in (entry_px, stop_px, target_px) or (target_px - entry_px) * (entry_px - stop_px) <= 0:
        return None
    return str(((target_px - entry_px) / (entry_px - stop_px)).quantize(D("0.1"), rounding=ROUND_HALF_UP))


def manual_options(unit_candles: "list | str", daily: "list | str", four_hours: "list | str", *, unit: str,
                   at_ms: int, direction: str, price, entry=None, stop=None, target=None, sz=None,
                   reference: str = "entry", frozen: "dict | None" = None) -> dict:
    """THE ASSISTED PRICES OF A MANUAL TRADE on the chart's unit (`unit`: 1h, 4h, 1d — A7), from the candles CLOSED at
    `at_ms`, with explicit anchors — no strategy document (mandate §1.3, lot 2b; reviews/47, R1–R10 decided by Vincent
    2026-11-07). `{"entry", "stop", "target", "moves", "fib", "price", "unknown"}`, each option `{"name", "label",
    "price", "words"}` and, when it cannot serve, `why`; `rr` once the two other prices are set:
    - THE MOVES (R1): up to three (`fib_moves`), newest first — or, a Fib's price taken, its move kept (R2, `frozen`)
      first, with its own unit. The move in use is the first: its five Fib levels in the Entry's list (`fib`: True),
      every move's in `moves[i]["levels"]`; `fib` says the move in use, or why none.
    - ENTRY (a limit): the move's Fib 23.6 · 38.2 · 50 · 61.8 · 78.6 %; EMA 20 · 50 · 200 on the unit; the periods'
      Open, Previous high and Previous low longer than the unit — usable on the price's side, short of the stop and the
      Target set (R5).
    - STOP: the move's start (« Swing high » a Short's, R4) and the periods' levels, AT the level (R7), beyond the entry.
    - TARGET: the move's end (R4) and the periods' levels, beyond the entry.
    `label` the list's normal name (R6, « Weekly Open »), `words` the chart's short one (« WO », « Fib 50% · 4H · a → b »).
    Pure: nothing here reads a file or the network."""
    if unit not in MANUAL_UNITS:
        return {"entry": [], "stop": [], "target": [], "unknown": {"*": "not available on this unit"}}
    short = direction == "short"
    tf = MANUAL_UNITS[unit]
    words = ui_unit(tf)
    px = D(str(price))
    e = D(str(entry)) if entry not in (None, "") else px
    s = D(str(stop)) if stop not in (None, "") else None
    t = D(str(target)) if target not in (None, "") else None
    unknown = {}
    levels = []                                         # (value, name, label, short) of the period levels
    if isinstance(daily, str) or isinstance(four_hours, str):
        unknown["levels"] = daily if isinstance(daily, str) else four_hours
    else:
        m = lv.matrix(daily, four_hours, at_ms=at_ms)
        for period in lv.KEY_PERIODS[tf]:
            for el in PERIOD_ELEMENTS:
                cell = (m.get(period) or {}).get(el) or {}
                if "value" in cell:
                    levels.append((D(str(cell["value"])), level_name(period, el), level_label(period, el),
                                   level_short(period, el)))

    def side_of(v, ref, below: bool) -> bool:
        return v < ref if below else v > ref

    rr = _rr

    def entry_why(v) -> "str | None":
        #: THE PRICE'S SIDE FIRST, THEN THE TARGET'S AND THE STOP'S (R5): an entry at or beyond either serves nothing
        if not side_of(v, px, not short):
            return "under the price" if short else "above the price"
        if t is not None and (v <= t if short else v >= t):
            return "under the target" if short else "above the target"
        if s is not None and (v >= s if short else v <= s):
            return "above the stop" if short else "under the stop"
        return None

    # -- the moves ------------------------------------------------------------------------------------------------------
    moves, fib_ends = [], None
    if not isinstance(unit_candles, str):
        moves = [dict(mv, unit=unit) for mv in fib_moves(unit_candles, step=cf.STEP[tf], at_ms=at_ms, short=short)]
        #: « LATEST » THE MARKET'S LAST MOVE ON THIS UNIT, KEPT OR NOT (independent review of the built windows)
        if moves:
            moves[0]["latest"] = True
        if not moves:
            #: NONE ON OFFER: why, as before (one candle, its start broken, no swing)
            fib_ends = {k: v for k, v in manual_fib(unit_candles, step=cf.STEP[tf], at_ms=at_ms, short=short).items()}
    kept = manual.frozen_move(frozen)
    if kept:
        #: THE MOVE A PRICE WAS TAKEN ON, FIRST, WHATEVER THE UNIT SHOWN (R2): its own unit, never repeated below
        same = [mv for mv in moves if mv["unit"] == kept["unit"] and D(str(mv["low"])) == D(kept["low"])
                and D(str(mv["high"])) == D(kept["high"])]
        moves = [dict(kept, low=D(kept["low"]), high=D(kept["high"]), frozen=True,
                      **({"latest": True} if any(mv.get("latest") for mv in same) else {}))] + [mv for mv in moves if mv not in same]
        fib_ends = None

    def fib_levels(mv) -> list:
        low, high = D(str(mv["low"])), D(str(mv["high"]))
        u = ui_unit(MANUAL_UNITS[mv["unit"]])
        ends = f"{_plain(high)} → {_plain(low)}" if short else f"{_plain(low)} → {_plain(high)}"
        return [{"name": f"Fib {x}% · {u}", "label": f"Fib {x}%", "fib": True, "unit": mv["unit"],
                 "price": low + D(x) / 100 * (high - low) if short else high - D(x) / 100 * (high - low),
                 "words": f"Fib {x}% · {u} · {ends}"} for x in MANUAL_FIBS]
    if moves:
        fib_ends = {k: (_plain(v) if k in ("low", "high") else v) for k, v in moves[0].items() if k not in ("frozen", "latest")}

    # -- entry ---------------------------------------------------------------------------------------------------------
    out_e = []
    if not isinstance(unit_candles, str):
        for n in EMAS:
            if len(unit_candles) < n:
                unknown[f"EMA {n}"] = f"{words} history too short for EMA {n}"
                continue
            nm = f"EMA {n} · {words}"
            out_e.append({"name": nm, "label": nm, "price": D(str(ema([D(str(k["c"])) for k in unit_candles], n)[-1])),
                          "words": nm})
    else:
        unknown["swing"] = unit_candles
    out_e += [{"name": n, "label": la, "price": v, "words": sh} for v, n, la, sh in levels]
    # -- stop and target: the move's two ends (R4), the periods' levels -------------------------------------------------
    out_s, out_t = [], []
    if moves:
        mv = moves[0]
        u = ui_unit(MANUAL_UNITS[mv["unit"]])
        start, end = (D(str(mv["high"])), D(str(mv["low"]))) if short else (D(str(mv["low"])), D(str(mv["high"])))
        sn, tn = (f"Swing high · {u}", f"Swing low · {u}") if short else (f"Swing low · {u}", f"Swing high · {u}")
        out_s.append({"name": sn, "label": sn, "price": start, "words": sn})
        out_t.append({"name": tn, "label": tn, "price": end, "words": tn})
    elif fib_ends and "why" in fib_ends:
        unknown["Swing"] = fib_ends["why"]
    #: THE EMAS SERVE A STOP AND A TARGET TOO (Vincent's test, 2026-11-08: « pas non plus les EMAs »)
    emas = [dict(o) for o in out_e if o["name"].startswith("EMA ")]
    out_s += [dict(o) for o in emas] + [{"name": n, "label": la, "price": v, "words": sh} for v, n, la, sh in levels]
    out_t += [dict(o) for o in emas] + [{"name": n, "label": la, "price": v, "words": sh} for v, n, la, sh in levels]

    #: EACH PRICE ONE THE CONTRACT CAN SEND (`sz`, its size decimals), as the Builder's own options (`_on_the_grid`):
    #: a buy rounded down, a sell up — the entry the trade's side, its stop and Target the other
    from openinterests.execution.l4.intention import BUY, SELL, representable_price

    def grid(xs, side):
        if sz is None:
            return xs
        out = []
        for o in xs:
            v = representable_price(float(o["price"]), side=side, sz_decimals=sz, ecart=D(0))
            out.append(dict(o, price=D(str(v))) if v is not None else dict(o, why="not representable on this contract"))
        return out
    entry_side, exit_side = (SELL, BUY) if short else (BUY, SELL)

    def judged_entries(xs):
        out = []
        for o in grid(xs, entry_side):
            if not o.get("why"):
                o = dict(o, **({"why": entry_why(o["price"])} if entry_why(o["price"]) else {}))
            if not o.get("why") and rr(o["price"], s, t):
                o = dict(o, rr=rr(o["price"], s, t))
            out.append(o)
        return out
    out_e = judged_entries(out_e)
    out_s = grid(out_s, exit_side)
    for i, o in enumerate(out_s):
        if o.get("why"):
            continue
        #: THE LEVEL ITSELF, BEYOND THE ENTRY (R7: the stop at the level, no step beyond)
        if o["price"] == e:
            out_s[i] = dict(o, why=f"at the {reference}")
        elif not side_of(o["price"], e, not short):
            out_s[i] = dict(o, why=f"under the {reference}" if short else f"above the {reference}")
        elif rr(e, o["price"], t):
            out_s[i] = dict(o, rr=rr(e, o["price"], t))
    out_t = grid(out_t, exit_side)
    for i, o in enumerate(out_t):
        if o.get("why"):
            continue
        if not side_of(o["price"], e, short):
            out_t[i] = dict(o, why="above the entry" if short else "under the entry")
        elif rr(e, s, o["price"]):
            out_t[i] = dict(o, rr=rr(e, s, o["price"]))

    def order(xs, ref):
        seen, out = set(), []
        for o in sorted(xs, key=lambda o: (bool(o.get("why")), abs(o["price"] - ref))):
            key = (o["name"], o["price"])
            if key not in seen:
                seen.add(key)
                out.append(dict(o, price=_plain(o["price"])))
        return out
    offered = []
    for mv in moves:
        offered.append({**{k: (_plain(v) if k in ("low", "high") else v) for k, v in mv.items()},
                        "levels": order(judged_entries(fib_levels(mv)), px)})
    if moves:
        out_e = out_e + [o for o in judged_entries(fib_levels(moves[0]))]
    #: WHAT EACH WINDOW MEASURES FROM (R5): the price now for an Entry, the entry for a Stop and a Target
    return {"unit": unit, "price": _plain(px), "ref": _plain(e), "dir": "short" if short else "long",
            "entry": order(out_e, px), "stop": order(out_s, e),
            "target": order(out_t, e), "moves": offered,
            **({"fib": fib_ends} if fib_ends else {}), **({"unknown": unknown} if unknown else {})}


def ui_unit(tf: str) -> str:
    return {"1h": "1H", "4h": "4H", "Daily": "1D"}[tf]
