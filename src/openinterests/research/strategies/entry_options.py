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

from openinterests.research.momentum_breakout import pivot4h
from openinterests.research.paper.strategy_ema import ema

from . import configuration as cf
from . import evaluate as ev
from . import levels as lv

FIBS = ("38.2", "50", "61.8")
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
    from openinterests.research.machine.l4.intention import BUY, SELL, representable_price
    from . import composer
    short = record["direction"] == "short"
    px = representable_price(float(D(o["price"])), side=SELL if short else BUY, sz_decimals=sz, ecart=D(0))
    if px is None:
        return dict(o, why="not representable on this contract")
    target = composer.at_limit(record["direction"], px, record["stop"], record["target"], sz)
    return dict(o, price=_plain(px), target=_plain(target["price"]))
