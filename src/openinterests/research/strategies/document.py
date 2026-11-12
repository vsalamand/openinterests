"""THE STRATEGY DOCUMENT — one JSON document per version, in four parts (mandate §4).

- selection: a universe and an ordered list of criteria from the closed catalogue
  (`CATALOGUE`); every criterion must pass, in that order;
- result: `watch`, or a code-defined plan template; `alert` exists in the format
  and no runtime honours it;
- risk: the parameters of mandate §6, within the bounds written here;
- clock: when the strategy is judged.

The rules' fingerprint (`fingerprint`) is the sha256 of the four parts in a
canonical form: two versions with the same rules share it, whatever their name,
number or date. Nothing here reads a file or the network.
"""
from __future__ import annotations

import hashlib
import json
from decimal import Decimal, InvalidOperation

from openinterests.research.momentum_breakout import record as _rec

SCHEMA = "openinterests-strategy/1"
CLOCKS = ("4h-close", "session-openings",
          #: THE CLOSES OF ITS UNITS (timeframe mandate §3.1, 2026-10-17): judged at the closes of the units it
          #: reads, each unit reading its last candle closed at the judged instant. Only a version written after
          #: that mandate carries it; every version before keeps « 4h-close » and its behaviour
          "unit-closes")
LAST_CLOSED = "unit-closes"
RESULTS = ("watch", "plan:4h-structure-long", "plan:daily-breakout-long", "alert",
           #: A PLAN COMPOSED OF SEPARATE MODULES (Builder v3 §1bis), its composition stored
           "plan:composed")
#: The result an editor offers; the others exist to read the versions kept.
EDITABLE_RESULTS = ("watch", "plan:4h-structure-long", "plan:composed")
MARKETS = ("first", "all")
CAPITAL_BASES = ("reference", "hyperliquid_account_value")
CAP_MODES = ("alert", "block_at_approval", "block_at_issuance")

#: THE CLOSED CATALOGUE (mandate §5.1). Each element: its group, what it measures,
#: the comparisons it admits, its parameters with their choices, and whether an
#: editor may offer it — a retired element only reads a version kept.
CATALOGUE = {
    "daily.close_vs_ema": ("Daily", "the Daily close against its EMA", ("closes_above", "closes_below"),
                           {"n": ("21", "50", "200")}),
    "daily.rsi": ("Daily", "RSI 14, Wilder, on Daily closes", ("between", "above", "below"),
                  {"n": ("14",)}),
    "daily.adx": ("Daily", "ADX 14 on Daily candles", ("above", "below"), {"n": ("14",)}),
    "daily.change_24h": ("Daily", "the last Daily candle's change", ("between", "at_most", "at_least"), {}),
    "daily.change_7d": ("Daily", "the change over seven Daily candles", ("between", "at_most", "at_least"), {}),
    "daily.close_above_20d_high": ("Daily", "the Daily close against the high of the 20 days before",
                                   ("closes_above",), {}),
    "daily.body": ("Daily", "the Daily candle's body over its range", ("at_least",), {}),
    "daily.upper_wick": ("Daily", "the Daily candle's upper wick over its range", ("at_most",), {}),
    "daily.relative_strength_7d": ("Daily", "the 7-day change against BTC or ETH", ("outperforms",),
                                   {"vs": ("BTC or ETH",)}),
    "daily.relative_strength_24h_7d": ("Daily", "the 24 h and 7-day changes against BTC or ETH",
                                       ("outperforms",), {"vs": ("BTC or ETH",)}),
    "4h.structure_abc": ("4h", "a confirmed A–B–C structure, the close between C and B",
                         ("confirmed",), {}),
    "4h.change_24h": ("4h", "the change over six closed 4h candles", ("at_most", "at_least"), {}),
    "4h.change_7d": ("4h", "the change over 42 closed 4h candles", ("at_most", "at_least"), {}),
    "ctx.funding": ("read at detection", "the hourly funding rate", ("below", "above"), {}),
    "ctx.oi_vs_72h": ("read at detection", "open interest against 72 h before",
                     ("rising", "falling", "at_least", "at_most", "between"), {}),
    "ctx.oi_vs_24h": ("read at detection", "open interest against 24 h before",
                     ("rising", "falling", "at_least", "at_most", "between"), {}),
    "level.key": ("key levels", "the 4h close against a level of the key-level matrix",
                  ("closes_above", "closes_below", "within_pct", "crossed_up", "crossed_down"),
                  {"timeframe": ("4H", "Daily", "Weekly", "Monthly", "Quarterly", "Yearly"),
                   "element": ("open", "cur_high", "cur_low", "cur_mid", "prev_high", "prev_low", "prev_mid")}),
    "divergence": ("divergence", "price against RSI 14 or the Binance USDⓈ-M CVD on two confirmed pivots",
                   ("bearish", "bullish"),
                   {"timeframe": ("1h", "4h", "Daily", "Weekly"), "indicator": ("rsi", "cvd", "both", "either"),
                    "pivot": ("1", "2", "3", "4", "5"),
                    #: THE PAIRING'S BOUND (Builder cadrage 42, R3): « none » for a divergence added now; absent, a
                    #: criterion saved before, its 60
                    "bound": ("60", "none"),
                    #: THE CVD'S SOURCE (Builder cadrage 42, § 7, lot C): « spot » (Binance spot) for a divergence added
                    #: now; absent, a criterion saved before, its Binance USDⓈ-M
                    "cvd": ("usdm", "spot")}),
    "retired.market_cap": ("retired", "CoinGecko market cap", ("above",), {}),
    "retired.breakout_volume": ("retired", "the breakout candle's quote volume against its average",
                                ("above",), {}),
}
#: THE BUILDER'S CRITERIA (Strategy Builder v2 mandate §3): one per indicator, its
#: timeframe or window a parameter. Whether one is computed today is `registry.status`'s
#: to say; one that is not gets no verdict. The engine's elements above stay readable and
#: their documents' fingerprints unchanged.
TIMEFRAMES = ("15m", "1h", "4h", "12h", "1D", "1W")
LEVEL_PERIODS = ("4H", "Daily", "Weekly", "Monthly", "Quarterly", "Yearly")
LEVEL_ELEMENTS = ("open", "cur_high", "cur_low", "cur_mid", "prev_high", "prev_low", "prev_mid")
CATALOGUE.update({
    "m.close_vs_ema": ("Trend", "the close against its EMA", ("closes_above", "closes_below"),
                       {"n": ("21", "50", "200"), "window": TIMEFRAMES}),
    "m.breakout_high": ("Trend", "the close above the high of the N candles before", ("closes_above",),
                        {"n": ("10", "20", "55"), "window": TIMEFRAMES}),
    #: a fast EMA against a slow one (usability mandate lot 10)
    "m.ema_vs_ema": ("Trend", "a fast EMA against a slow EMA", ("fast_above", "fast_below"),
                     {"fast": ("9", "21", "50"), "slow": ("50", "100", "200"), "window": TIMEFRAMES}),
    #: the mirror of the breakout (usability mandate lot 9)
    "m.breakdown_low": ("Trend", "the close below the low of the N candles before", ("closes_below",),
                        {"n": ("10", "20", "55"), "window": TIMEFRAMES}),
    "m.rsi": ("Momentum", "RSI 14, Wilder, on closed candles", ("between", "above", "below"), {"window": TIMEFRAMES}),
    "m.adx": ("Momentum", "ADX 14 on closed candles", ("above", "below"), {"window": TIMEFRAMES}),
    "m.change": ("Price change", "the price change over the window", ("between", "at_most", "at_least"),
                 {"window": ("1h", "4h", "24h", "7d", "30d")}),
    #: RANGE WIDTH (swing product mandate, lot 6c, D6 — Vincent 2026-10-15): the consolidation's and the compression's
    #: measure, a volatility abstention for any version
    "m.range_width": ("Price change", "the high–low band of the N closed candles before the signal candle, "
                      "over the last close of those N",
                      ("below", "above"), {"n": ("12", "20", "30"), "window": ("4h", "1D")}),
    "m.volume": ("Volume", "the notional volume over the window", ("above", "below"),
                 {"window": ("1h", "4h", "24h", "7d")}),
    "m.volume_change": ("Volume", "the volume against the window before, estimated as volume × close",
                        ("above", "below"), {"window": ("1h", "4h", "12h", "24h")}),
    #: THE SPOT CONTEXT (Builder cadrage 42, § 7, lot C): Binance spot, its pair from the versioned spot list
    "m.spot_volume_change": ("Volume", "Binance spot's quote volume against the window before",
                             ("above", "below"), {"window": ("1h", "4h", "12h", "24h")}),
    "m.spot_cvd": ("Volume", "Binance spot's taker buys minus taker sells over the window, in dollars",
                   ("above", "below"), {"window": ("4h", "24h")}),
    "m.oi_change": ("Open interest", "the open interest against the window before",
                    ("rising", "falling", "at_least", "at_most", "between"),
                    {"window": ("1h", "4h", "24h", "72h")}),
    "m.funding": ("Funding", "the hourly funding rate", ("below", "above"), {"window": ("now", "24h avg")}),
    "m.structure_abc": ("Structure", "a confirmed A–B–C structure, the close between C and B", ("confirmed",),
                        {"window": TIMEFRAMES}),
    #: THE SHORT A′–B′–C′ (Vincent, 2026-10-12): the mirror of the long's, 4h only, its B′→C′ leg ≥ 1 × ATR 14
    "m.structure_abc_short": ("Structure", "a confirmed A′–B′–C′ structure, the close between B′ and C′, "
                              "B′→C′ at least 1 × ATR 14", ("confirmed",), {"window": ("1h", "4h", "1D")}),
    "m.relative_strength": ("Relative strength", "the change against BTC's or ETH's", ("outperforms", "underperforms"),
                            {"window": ("4h", "24h", "7d")}),
    "m.body": ("Candle", "the closed candle's body over its range", ("at_least",), {"window": TIMEFRAMES}),
    "m.upper_wick": ("Candle", "the closed candle's upper wick over its range", ("at_most",), {"window": TIMEFRAMES}),
    #: THE SWING FAILURE'S BLOCK (Vincent, 2026-10-12): a period level or a swing pivot, swept (`sweep`)
    "level.condition": ("Key levels", "a candle's close against a named level",
                        ("closes_above", "closes_below", "within_pct", "crossed_up", "crossed_down",
                         "swept_above", "swept_below"),
                        {"candle": ("4H", "1H", "1D"), "level": LEVEL_ELEMENTS, "period": LEVEL_PERIODS,
                         "kind": ("period", "pivot", "b", "key"), "side": ("high", "low"), "strength": ("2", "3", "5"),
                         "life": (), "again": ("yes", "no")}),
})
#: THE MEASURES AND READINGS OF DATA (Trade Ideas mandate §3, §8): a condition on a row of Data — the same name, period
#: and source as Markets' column (`metrics.REGISTRY`) — or on a standard reading (`readings.READINGS`), judged on the
#: pass's facts. The simple strategy's Context and Setup; offered in the Builder with its four parts (lot F)
from openinterests.research.momentum_breakout import readings as _readings
DATA_METRICS = tuple(m for ms in _readings.MEASURES.values() for m in ms)
CATALOGUE.update({
    "m.reading": ("Data", "a standard reading of Data over the window", ("holds",),
                  {"reading": _readings.NAMES, "window": _readings.WINDOWS}),
    "m.data": ("Data", "a measure of Data over the window, in its column's unit",
               ("above", "below", "at_least", "at_most"), {"metric": DATA_METRICS, "window": _readings.WINDOWS}),
    "m.level": ("Data", "the price against a level of Data, in %", ("above", "below"), {"level": _readings.LEVELS}),
})
DATA_ELEMENTS = ("m.reading", "m.data", "m.level")
#: what an editor offers: not a retired element, nor yet Data's (they enter the Builder with the simple form, lot F)
EDITABLE_ELEMENTS = tuple(k for k, v in CATALOGUE.items() if v[0] != "retired" and k not in DATA_ELEMENTS)
#: How many values each comparison takes. « above » and « below » are strict; « at_most »,
#: « at_least » and « between » include their bounds — as the engine judges them.
ARITY = {"above": 1, "below": 1, "at_most": 1, "at_least": 1, "between": 2, "outperforms": 0, "underperforms": 0, "fast_above": 0, "fast_below": 0,
         "confirmed": 0, "rising": 0, "falling": 0, "closes_above": 0, "closes_below": 0,
         "within_pct": 1, "crossed_up": 0, "crossed_down": 0, "bearish": 0, "bullish": 0,
         "swept_above": 0, "swept_below": 0, "holds": 0}

#: THE RISK BOUNDS, written in code (mandate §6): (lowest, highest) allowed.
#: THE RISK A DRAFT MAY HOLD (Strategy Builder v2 mandate §2.5): any positive value — the
#: limits the trader executes live in `limits.EXECUTION`, read from its code, never here.
#: field → (the smallest value, whether it is included, the largest excluded or None).
RISK_RANGE = {"risk_per_plan": (Decimal("0"), False, None), "stop_max": (Decimal("0"), False, Decimal("1")),
              "r_at_limit": (Decimal("0"), False, None), "min_rr_at_entry": (Decimal("0"), False, None),
              "validity_hours": (1, True, None),
              "plans_per_detection": (1, True, None), "exposure_book": (Decimal("0"), True, None),
              "exposure_per_instrument": (Decimal("0"), True, None)}


class InvalidStrategy(ValueError):
    """A document that does not conform is never written."""


def _dec(x) -> "Decimal | None":
    try:
        d = Decimal(x) if isinstance(x, str) else None
    except InvalidOperation:
        return None
    return d if d is not None and d.is_finite() else None


#: FREE INTEGER PARAMETERS (Builder v3 §1, Vincent 2026-10-08): any value in the range, the
#: catalogue's own values only suggestions. The EMA reads every closed candle read (R4, Builder
#: cadrage 42); its bound 300 kept for saved versions. The breakout compares with the N candles before the last.
FREE = {("m.close_vs_ema", "n"): (2, 300), ("m.breakout_high", "n"): (2, 299), ("m.breakdown_low", "n"): (2, 299),
        ("m.ema_vs_ema", "fast"): (2, 300), ("m.range_width", "n"): (2, 300), ("m.ema_vs_ema", "slow"): (2, 300),
        #: a sweep's life, in whole candles of its own timeframe (Vincent, 2026-10-12)
        ("level.condition", "life"): (1, 100)}
#: OPTIONAL PARAMETERS, read at their default when absent — a saved criterion is never
#: rewritten, its fingerprint never moves.
OPTIONAL = {("m.breakout_high", "n"): "20", ("m.breakdown_low", "n"): "20", ("divergence", "bound"): "60", ("divergence", "cvd"): "usdm",
            #: the key-level condition's kind and its sweep's settings — and the period level's own, which a
            #: swing pivot does not name; `sweep.check` says which belong together
            ("level.condition", "kind"): "period", ("level.condition", "life"): "12", ("level.condition", "again"): "yes",
            ("level.condition", "level"): None, ("level.condition", "period"): None,
            ("level.condition", "side"): None, ("level.condition", "strength"): None}


def _criterion(c, path, errors):
    if not isinstance(c, dict) or not {"element", "params", "comparison", "values"} <= set(c) <= {
            "element", "params", "comparison", "values", "enabled", "role"}:
        errors.append(f"{path}: a criterion is {{element, params, comparison, values}}")
        return
    #: INACTIVE, ITS SETTINGS KEPT (Builder v3 §8.3, choice B): only `false` is ever written —
    #: absent means on, so a version saved before never changes
    if "enabled" in c and c["enabled"] is not False:
        errors.append(f"{path}.enabled: only false is written; absent means on")
    spec = CATALOGUE.get(c["element"])
    if spec is None:
        errors.append(f"{path}.element: {c['element']!r} is not in the catalogue")
        return
    _group, _what, comparisons, params = spec
    if c["comparison"] not in comparisons:
        errors.append(f"{path}.comparison: {c['comparison']!r} not in {list(comparisons)}")
    optional = {k for (e, k) in OPTIONAL if e == c["element"]}
    if not isinstance(c["params"], dict) or not set(params) - optional <= set(c["params"]) <= set(params):
        errors.append(f"{path}.params: expected {sorted(params)}")
    else:
        for k, v in c["params"].items():
            free = FREE.get((c["element"], k))
            if free is not None:
                if not (isinstance(v, str) and v.isdigit() and free[0] <= int(v) <= free[1]):
                    errors.append(f"{path}.params.{k}: {v!r} is a whole number from {free[0]} to {free[1]}")
            elif v not in params[k]:
                errors.append(f"{path}.params.{k}: {v!r} not in {list(params[k])}")
    if c["element"] == "level.condition" and isinstance(c["params"], dict) and c["comparison"] in comparisons:
        from . import sweep
        errors += [f"{path}.params: {why}" for why in sweep.check(c)]
    values = c["values"]
    if not isinstance(values, list) or any(_dec(v) is None for v in values):
        errors.append(f"{path}.values: a list of decimal strings")
    elif len(values) != ARITY.get(c["comparison"], len(values)):
        errors.append(f"{path}.values: {c['comparison']} takes {ARITY[c['comparison']]}")
    elif c["comparison"] == "between" and not _dec(values[0]) <= _dec(values[1]):
        errors.append(f"{path}.values: the lower bound first")


def _bounded(name, value, path, errors):
    lo, included, hi = RISK_RANGE[name]
    v = value if isinstance(lo, int) else _dec(value)
    if v is None or isinstance(v, bool) or not isinstance(v, (int, Decimal)) or v < lo or (v == lo and not included) \
            or (hi is not None and v >= hi):
        errors.append(f"{path}: {value!r} must be {'at least' if included else 'above'} {lo}"
                      + (f" and below {hi}" if hi is not None else ""))


SPEC = {
    "schema": _rec.enum(SCHEMA), "id": _rec.STR, "name": _rec.STR, "version": _rec.INT,
    "from_version": _rec.opt(_rec.INT), "created_at": _rec.TIME, "rules_text": _rec.STR,
    "selection": {"universe": {"markets": _rec.enum(*MARKETS), "notional_24h_floor": _rec.DEC,
                               #: ONLY THESE MARKETS (Builder v3 §1): absent, every market of `markets`
                               "allow": _rec.added(_rec.listof(_rec.STR))},
                  "criteria": _rec.listof(_rec.STR)},           # each judged by `_criterion`
    "result": {"kind": _rec.enum(*RESULTS), "template": _rec.listof(_rec.STR),
               "composition": _rec.added(_rec.listof(_rec.STR))},    # judged by `composition.check`
    #: absent from a simple strategy alone (Trade Ideas mandate §8): its size is the Profile's, « Your risk settings »
    "risk": _rec.added({"capital_base": _rec.enum(*CAPITAL_BASES), "risk_per_plan": _rec.DEC,
             "stop_max": _rec.DEC, "r_at_limit": _rec.opt(_rec.DEC), "validity_hours": _rec.INT,
             #: absent since 2026-10-08: no cap on plans per detection
             "plans_per_detection": _rec.added(_rec.INT),
             #: THE MINIMUM RR AT ENTRY (Vincent, 2026-10-16): optional; absent — every version before — no control
             "min_rr_at_entry": _rec.added(_rec.DEC),
             "exposure": {"per_instrument": _rec.DEC, "book": _rec.DEC,
                          "mode": _rec.enum(*CAP_MODES)}}),
    "clock": _rec.enum(*CLOCKS),
}


def validate(doc: dict, *, editable: bool = False) -> list:
    """Every way `doc` departs from the format; empty when it conforms. `editable`:
    what an editor may write (no retired element, no kept-only result)."""
    errors = []
    for key in ("selection", "result"):
        if not isinstance(doc.get(key), dict):
            errors.append(f"$.{key}: not an object")
    if errors:
        return errors
    stripped = dict(doc, selection=dict(doc["selection"], criteria=[]),
                    result=dict(doc["result"], template=[],
                                **({"composition": []} if "composition" in doc["result"] else {})))
    #: THE SHAPE by the plan fiche's own checker; the criteria and the template, below.
    _rec._check(stripped, SPEC, "$", errors)
    for i, c in enumerate(doc["selection"].get("criteria") or []):
        _criterion(c, f"$.selection.criteria[{i}]", errors)
        if editable and isinstance(c, dict) and (CATALOGUE.get(c.get("element")) or ("",))[0] == "retired":
            errors.append(f"$.selection.criteria[{i}]: {c.get('element')!r} is retired")
    #: THE ROLES (lot 6a): optional, all or none, each fitting its criterion's kind — absent, nothing changes
    from . import roles
    from . import configuration as _cf
    v2 = last_closed(doc)
    simple = _cf.is_simple(doc["result"].get("composition"))
    errors += [f"$.selection.criteria[{i}].role: {why}"
               for i, why in roles.check(doc["selection"].get("criteria") or [], v2, simple)]
    #: A SIMPLE STRATEGY (Trade Ideas mandate §2): on its units' closes, a composed plan, no risk of its own; every other
    #: version keeps its risk
    if simple and (not v2 or doc["result"].get("kind") != "plan:composed" or "risk" in doc):
        errors.append("$: a simple strategy is judged at its units' closes, its plan composed, its size the Profile's")
    elif not simple and "risk" not in doc:
        errors.append("$.risk: missing")
    allow = (doc["selection"].get("universe") or {}).get("allow")
    if allow is not None and (not allow or len(set(allow)) != len(allow) or any(
            not isinstance(a, str) or not a or a != a.strip() for a in allow)):
        errors.append("$.selection.universe.allow: a non-empty list of distinct market names")
    comp = doc["result"].get("composition")
    from . import configuration
    #: CONFIGURATION → ENTRY (timeframe mandate): the composition of a version on its units' closes, and only of one
    if v2 and doc["result"].get("kind") not in ("watch", "plan:composed"):
        errors.append("$.result.kind: a version on its units' closes is a watch or a composed plan")
    if configuration.is_v2(comp) != (v2 and doc["result"].get("kind") == "plan:composed"):
        errors.append("$.result.composition: a configuration and its entry are the plan of a version on its units' "
                      "closes, and only of one")
    elif configuration.is_v2(comp):
        errors += configuration.check(comp, doc["selection"].get("criteria") or [])
    if not (configuration.is_v2(comp) and v2) and (doc["result"].get("kind") == "plan:composed" or comp is not None):
        from . import composition
        if doc["result"].get("kind") != "plan:composed":
            errors.append("$.result.composition: only a composed plan stores a composition")
        else:
            structure = any(isinstance(c, dict) and c.get("enabled") is not False and (
                c.get("element") == "4h.structure_abc" or (c.get("element") == "m.structure_abc" and (
                    c.get("params") or {}).get("window") == "4h")) for c in doc["selection"].get("criteria") or [])
            short = any(isinstance(c, dict) and c.get("enabled") is not False
                        and c.get("element") == "m.structure_abc_short" for c in doc["selection"].get("criteria") or [])
            errors += composition.check(comp, has_structure=structure, has_short_structure=short,
                                        criteria=doc["selection"].get("criteria") or ())
    template = doc["result"].get("template")
    if not isinstance(template, dict) or any(not isinstance(v, str) for v in template.values()):
        errors.append("$.result.template: an object of strings")
    if editable and doc["result"].get("kind") not in EDITABLE_RESULTS:
        errors.append(f"$.result.kind: {doc['result'].get('kind')!r} is kept-only")
    if doc["result"].get("kind") == "plan:4h-structure-long" and not any(
            isinstance(c, dict) and (c.get("element") == "4h.structure_abc" or (
                c.get("element") == "m.structure_abc" and (c.get("params") or {}).get("window") == "4h"))
            for c in doc["selection"].get("criteria") or []):
        errors.append("$.result.kind: the 4h structure plan needs the 4h structure criterion")
    risk = doc.get("risk") if isinstance(doc.get("risk"), dict) else {}
    for name in ("risk_per_plan", "stop_max", "validity_hours", "plans_per_detection", "min_rr_at_entry"):
        if name in risk:
            _bounded(name, risk[name], f"$.risk.{name}", errors)
    if risk.get("r_at_limit") is not None:
        _bounded("r_at_limit", risk["r_at_limit"], "$.risk.r_at_limit", errors)
    for name in ("book", "per_instrument"):
        if isinstance(risk.get("exposure"), dict) and name in risk["exposure"]:
            _bounded(f"exposure_{name}", risk["exposure"][name], f"$.risk.exposure.{name}", errors)
    return errors


def last_closed(doc: dict) -> bool:
    """Whether the version reads, for each unit, its last candle closed at the judged instant (§3.1)."""
    return doc.get("clock") == LAST_CLOSED


def rules(doc: dict) -> dict:
    """The four parts that ARE the strategy, without its name, number or date."""
    return {k: doc[k] for k in ("selection", "result", "risk", "clock") if k in doc}


def fingerprint(doc: dict) -> str:
    """sha256 of the rules in a canonical form (sorted keys, no spaces)."""
    canon = json.dumps(rules(doc), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canon.encode()).hexdigest()


def check(doc: dict, *, editable: bool = False) -> dict:
    errors = validate(doc, editable=editable)
    if errors:
        raise InvalidStrategy("; ".join(errors))
    return doc
