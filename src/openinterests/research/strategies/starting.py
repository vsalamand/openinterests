"""THE STARTING STRATEGIES (Trade Ideas mandate §2, ratified by Vincent 2026-11-12): three simple strategies, one per
family of Data — Flows, Positioning, Activity —, active at installation, NOT EVALUATED: their economic interest is not
established. Each reads in four lines, in the words of Markets' columns and Data:

- Spot bid · Breakout (Long 4H): Context Spot bid · 24h; Setup Price % · 24h > 0; Trigger a 4H close above the
  20-candle high;
- Short build-up · Breakdown (Short 4H): Context Short build-up · 24h; Setup Price % · 7d < 0; Trigger a 4H close
  below the 20-candle low;
- Volume spike · Breakout (Long Daily): Context Volume spike · 24h; Setup Price % · 7d > 0; Trigger a Daily close above
  the 20-candle high.

Their plan: an entry up to 1 % beyond the trigger's close, the stop beyond the trigger candle, a Target at 2 R, valid
6 candles of its unit; their markets, Hyperliquid's perps with at least $5M of 24h volume; their size, the Profile's.
Origin of the numbers: 20 candles, 2 R, 6 candles and 1 % are the Builder's named values or defaults; ≥ 2 for Volume ×
and $5M are chosen for legibility, without a source. Nothing here reads a file or the network."""
from __future__ import annotations

from . import document as doc

FLOOR_24H = "5000000"


def _reading(name: str, window: str = "24h") -> dict:
    return {"element": "m.reading", "params": {"reading": name, "window": window}, "comparison": "holds", "values": [],
            "role": "context"}


def _price(window: str, cmp: str) -> dict:
    return {"element": "m.data", "params": {"metric": "price_change", "window": window}, "comparison": cmp,
            "values": ["0"], "role": "precondition"}


def _trigger(direction: str, window: str) -> dict:
    long = direction == "long"
    return {"element": "m.breakout_high" if long else "m.breakdown_low", "params": {"n": "20", "window": window},
            "comparison": "closes_above" if long else "closes_below", "values": [], "role": "setup"}


def _rules(direction: str, unit: str, criteria: list, validity: str = "6") -> dict:
    return {"selection": {"universe": {"markets": "all", "notional_24h_floor": FLOOR_24H}, "criteria": criteria},
            "result": {"kind": "plan:composed", "template": {},
                       "composition": {"form": "simple", "direction": direction,
                                       "configuration": {"kind": "signal", "timeframe": unit},
                                       "entry": {"kind": "confirmation", "max_over": "0.01"},
                                       "stop": {"kind": "signal_extreme"}, "target": {"kind": "r_multiple", "r": "2"},
                                       "validity": {"kind": "candles", "n": validity}}},
            "clock": doc.LAST_CLOSED}


#: (id, name, rules) — the name is the thesis: the reading, then the trigger (§2)
STARTING = (
    ("spot-bid-breakout", "Spot bid · Breakout",
     _rules("long", "4h", [_reading("Spot bid"), _price("24h", "above"), _trigger("long", "4h")])),
    ("short-build-up-breakdown", "Short build-up · Breakdown",
     _rules("short", "4h", [_reading("Short build-up"), _price("7d", "below"), _trigger("short", "4h")])),
    ("volume-spike-breakout", "Volume spike · Breakout",
     _rules("long", "Daily", [_reading("Volume spike"), _price("7d", "above"), _trigger("long", "1D")])),
)


#: INSTALLED ONCE (as the store's seed, activation mandate §2.1b): a starting strategy the user changed, renamed,
#: archived or removed is never written back
INSTALLED = ".starting-installed"


def install(root, *, now: str) -> list:
    """The starting strategies written once — each created and saved as its version 1, unless its id is taken —; the
    ids written. Switching them on is the register's (`activations`), never this function's."""
    from pathlib import Path
    from . import store
    mark = Path(root) / store.ROOT_NAME / INSTALLED
    if mark.exists():
        return []
    out = []
    for ident, name, rules in STARTING:
        if (Path(root) / store.ROOT_NAME / ident / "strategy.json").exists():
            continue                                    # its id already taken: never overwritten
        #: THE USER'S, LIKE ANY STRATEGY (Vincent, 2026-11-13: « une stratégie doit appartenir à un user, moi par défaut »)
        store.create(root, ident=ident, name=name, rules=rules, now=now,   # any other refusal is said, never skipped
                     owner=store.USER)
        store.save(root, ident, now=now)
        out.append(ident)
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text("the starting strategies' installation; never installed again\n")
    return out


#: THE SIMPLE BUILDER'S CHOICES (Trade Ideas mandate §6.4): a trigger on 4H or Daily over 20 or 55 candles; a measure of
#: Setup among Data's (`document.DATA_METRICS`), compared as Markets compares
SIMPLE_UNITS = {"4h": "4h", "Daily": "1D"}
TRIGGER_N = ("20", "55")
SETUP_OPS = ("above", "below", "at_least", "at_most")


def simple_rules(fields: dict) -> dict:
    """A SIMPLE STRATEGY'S RULES FROM THE BUILDER'S FIELDS (§6.4): its direction and unit; its Context, a reading at a
    period; its Setup, a measure of Data compared to a value (optional); its trigger, N candles; its plan — the entry's
    share, the Target in R, the validity in candles. ValueError on a field outside these choices; the document's own
    checks follow at the store."""
    from decimal import Decimal, InvalidOperation
    from openinterests.research.momentum_breakout import readings
    d, unit = fields.get("direction"), fields.get("unit")
    if d not in ("long", "short") or unit not in SIMPLE_UNITS:
        raise ValueError("Long or Short, on 4H or Daily")
    crit = []
    #: CONTEXT AND SETUP, EACH A LIST OF READINGS OR MEASURES OF DATA (§6.4: « des mesures de Data et les lectures »)
    for role, items in (("context", fields.get("context") or ()), ("precondition", fields.get("setup") or ())):
        for c in items:
            #: A CARD SWITCHED OFF IS KEPT, NOT READ (the validated Builder's « On » switch)
            off = {"enabled": False} if c.get("on") is False else {}
            if c.get("level"):
                #: THE PRICE AGAINST A LEVEL OF DATA, in % (an average or a VWAP)
                if c["level"] not in readings.LEVELS or c.get("op") not in ("above", "below"):
                    raise ValueError("the price above or below a level of Data")
                try:
                    Decimal(str(c.get("value") or "0"))
                except InvalidOperation:
                    raise ValueError("a level's % is a number") from None
                crit.append({"element": "m.level", "params": {"level": c["level"]}, "comparison": c["op"],
                             "values": [str(c.get("value") or "0")], "role": role, **off})
                continue
            if c.get("window") not in readings.WINDOWS:
                raise ValueError("a period among 1h, 4h, 24h, 7d")
            if c.get("reading"):
                if c["reading"] not in readings.NAMES:
                    raise ValueError("a standard reading")
                crit.append(dict(_reading(c["reading"], c["window"]), role=role, **off))
                continue
            try:
                Decimal(str(c.get("value")))
            except InvalidOperation:
                raise ValueError("a measure's value is a number") from None
            if c.get("metric") not in doc.DATA_METRICS or c.get("op") not in SETUP_OPS:
                raise ValueError("a measure of Data, compared")
            crit.append({"element": "m.data", "params": {"metric": c["metric"], "window": c["window"]},
                         "comparison": c["op"], "values": [str(c["value"])], "role": role, **off})
    #: AT LEAST ONE CONDITION ON (Vincent, 2026-11-13: Context and Setup are one part, « Conditions »), never a trigger
    #: alone on every market
    if not any(c.get("on") is not False for c in [*(fields.get("context") or ()), *(fields.get("setup") or ())]):
        raise ValueError("a strategy reads at least one Condition")
    n = str(fields.get("n") or "20")
    if n not in TRIGGER_N:
        raise ValueError("a trigger over 20 or 55 candles")
    t = _trigger(d, SIMPLE_UNITS[unit])
    t["params"]["n"] = n
    #: A NEW STRATEGY'S VALIDITY, 3 CANDLES (framing 61 §5.2): the starting strategies, published, keep their 6
    from .configuration import DEFAULTS
    rules = _rules(d, unit, crit + [t], DEFAULTS["validity"]["n"])
    comp = rules["result"]["composition"]
    for key, path in (("entry_pct", ("entry", "max_over")), ("candles", ("validity", "n"))):
        if fields.get(key) not in (None, ""):
            v = str(fields[key])
            comp[path[0]][path[1]] = str(Decimal(v) / 100) if key == "entry_pct" else v
    #: THE STOP AND THE TARGET OF §6.4, the composition's kinds; « r » alone keeps the Target in R
    comp["stop"] = _stop(fields.get("stop") or {"kind": "signal_extreme"})
    comp["target"] = _target(fields.get("target") or {"kind": "r_multiple", "r": fields.get("r") or comp["target"]["r"]})
    return rules


def _num_text(x, what: str) -> str:
    from decimal import Decimal, InvalidOperation
    try:
        return f"{Decimal(str(x)).normalize():f}"                  # « 10 », never « 1E+1 »
    except InvalidOperation:
        raise ValueError(f"{what} is a number") from None


def _stop(s: dict) -> dict:
    k = s.get("kind")
    if k == "signal_extreme":
        return {"kind": k}
    if k == "extreme_n":
        return {"kind": k, "n": _num_text(s.get("n"), "N")}
    if k == "level":
        return {"kind": k, "level": str(s.get("level")), "period": str(s.get("period"))}
    if k == "share":
        from decimal import Decimal
        return {"kind": k, "share": f"{(Decimal(_num_text(s.get('share'), 'the stop’s %')) / 100).normalize():f}"}
    if k == "atr":
        return {"kind": k, "mult": _num_text(s.get("mult"), "the ATR's multiple")}
    raise ValueError("a stop beyond the trigger candle, the extreme of N candles, a key level, a share away, or N × ATR")


def _target(t: dict) -> dict:
    if t.get("kind") == "r_multiple":
        return {"kind": "r_multiple", "r": _num_text(t.get("r"), "R")}
    if t.get("kind") == "level":
        return {"kind": "level", "level": str(t.get("level")), "period": str(t.get("period"))}
    raise ValueError("a Target in R or at a key level")


def default_name(fields: dict) -> str:
    """THE NAME WRITES ITSELF (§6.4): the Context's reading, then the trigger's word — « Short covering · Breakout »."""
    ctx = (fields.get("context") or [{}])[0].get("reading")
    word = "Breakout" if fields.get("direction") == "long" else "Breakdown"
    return f"{ctx} · {word}" if ctx else word
