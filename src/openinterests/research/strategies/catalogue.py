"""THE BUILDER'S CATALOGUE, AS THE PAGE READS IT (Strategy Builder v2 mandate §3, §5): the
families and their metrics, each window with what the product computes today
(`registry.status`), the comparisons and preset ranges in the document's own units, the
key-level conditions, what is shown but never offered, and the limits the trader executes
(`limits.EXECUTION`). Built here once, never decided by the page.

`as_builder` reads an engine criterion of a kept version (Momentum's `daily.rsi`, …) as the
builder criterion with the same definition, so the page shows it checked under its metric;
the equivalence is proven on the recorded detections (tests/test_strategies_catalogue.py).
"""
from __future__ import annotations

from . import after_fill, composition
from .levels import NAMES as LEVEL_NAMES
from . import document as doc
from . import limits, registry, sweep, words

FAMILIES = ("Trend", "Momentum", "Price change", "Volume", "Open interest", "Funding", "Structure",
            "Relative strength", "Candle", "Divergence")
#: Values shown ×100 with a unit; the document keeps fractions.
PERCENT = {"m.oi_change": "%", "m.change": "%", "m.range_width": "%", "m.volume_change": "%", "m.body": "%", "m.upper_wick": "%", "m.funding": "%/h"}


def _p(label, cmp, *values, **params):
    return {"label": label, "comparison": cmp, "values": list(values), "params": params}


PRESETS = {
    "m.rsi": [_p("< 30", "below", "30"), _p("30 – 50", "between", "30", "50"), _p("50 – 70", "between", "50", "70"),
              _p("> 70", "above", "70")],
    "m.adx": [_p("> 20", "above", "20"), _p("> 25", "above", "25"), _p("> 40", "above", "40")],
    "m.change": [_p("≤ 0%", "at_most", "0"), _p("0 – 10%", "between", "0", "0.10"),
                 _p("10 – 30%", "between", "0.10", "0.30"), _p("≥ 30%", "at_least", "0.30")],
    "m.range_width": [_p("< 8%", "below", "0.08"), _p("< 12%", "below", "0.12"), _p("< 20%", "below", "0.20")],
    "m.volume": [_p("> $1M", "above", "1000000"), _p("> $5M", "above", "5000000"), _p("> $20M", "above", "20000000"),
                 _p("> $100M", "above", "100000000")],
    "m.volume_change": [_p("> 0%", "above", "0"), _p("> 50%", "above", "0.5"), _p("> 100%", "above", "1")],
    "m.spot_volume_change": [_p("> 0%", "above", "0"), _p("> 50%", "above", "0.5"), _p("> 100%", "above", "1")],
    "m.spot_cvd": [_p("net buying", "above", "0"), _p("net selling", "below", "0")],
    "m.oi_change": [_p("≥ +5%", "at_least", "0.05"), _p("≥ +10%", "at_least", "0.10"), _p("≤ −5%", "at_most", "-0.05")],
    "m.funding": [_p("< 0", "below", "0"), _p("< 0.01%/h", "below", "0.0001"), _p("> 0.03%/h", "above", "0.0003")],
    "m.body": [_p("≥ 50%", "at_least", "0.5"), _p("≥ 70%", "at_least", "0.7")],
    "m.upper_wick": [_p("≤ 20%", "at_most", "0.2"), _p("≤ 30%", "at_most", "0.3")],
    #: RECIPES FOR EVERY CRITERION (UX review 2026-10-09), parameters included
    "m.close_vs_ema": [_p("above EMA 50", "closes_above", n="50"), _p("above EMA 200", "closes_above", n="200"),
                       _p("below EMA 50", "closes_below", n="50")],
    "m.ema_vs_ema": [_p("EMA 21 > 50", "fast_above", fast="21", slow="50"), _p("EMA 50 > 200", "fast_above", fast="50", slow="200"),
                     _p("EMA 21 < 50", "fast_below", fast="21", slow="50")],
    "m.breakout_high": [_p("20-candle high", "closes_above", n="20"), _p("55-candle high", "closes_above", n="55")],
    "m.breakdown_low": [_p("20-candle low", "closes_below", n="20"), _p("55-candle low", "closes_below", n="55")],
    "m.relative_strength": [_p("beats BTC or ETH", "outperforms"), _p("trails BTC or ETH", "underperforms")],
    "divergence": [_p("bearish RSI", "bearish", indicator="rsi"), _p("bullish RSI", "bullish", indicator="rsi")],
    "m.structure_abc": [_p("confirmed", "confirmed")],
    "m.structure_abc_short": [_p("confirmed", "confirmed")],
}
STATUS_WORDS = {registry.COMPUTED: "Computed today", registry.CONFIGURABLE: "Not computed yet",
                registry.SIGNAL: "A signal to define", "history": "Needs longer history",
                "brick": "Not available yet", "source": "Not available yet"}
UNAVAILABLE_NAMES = {"market_cap": "Market cap", "oi_market_cap": "Open interest / market cap",
                     "long_short": "Long / short ratio", "liquidations": "Liquidations"}


#: WHAT ONE TYPES TO FIND A CRITERION, beyond its label and family (Vincent, 2026-10-08:
#: « il manque OI change » — it was there, under « Open interest »).
SYNONYMS = {"m.oi_change": "OI open interest change", "m.close_vs_ema": "EMA moving average trend",
            "m.funding": "funding rate annualized", "m.body": "candle body decisive",
            "m.upper_wick": "candle wick", "divergence": "RSI CVD divergence pivot",
            "m.rsi": "RSI momentum", "m.adx": "ADX trend strength", "m.change": "price change percent",
            "m.range_width": "range width band consolidation compression volatility",
            "m.volume": "volume notional liquidity", "m.volume_change": "volume change",
            "m.spot_volume_change": "spot volume change Binance", "m.spot_cvd": "spot CVD net buying selling taker flow Binance",
            "m.structure_abc": "ABC A-B-C structure pivot higher low",
            "m.structure_abc_short": "ABC A-B-C structure pivot lower high short downtrend", "m.breakout_high": "breakout high", "m.breakdown_low": "breakdown low short", "m.ema_vs_ema": "EMA cross moving average fast slow",
            "m.relative_strength": "relative strength outperformance BTC ETH"}
#: WHAT THE DATA ALLOWS, said where a value is free (Builder v3 §1: « EMA libre » never hides it)
LIMITS = {"m.close_vs_ema": "Computed on every closed candle read (800 Daily, 1 000 on another unit): an EMA of N "
                            "needs N of them; fewer, and the criterion reads « history too short ».",
          "m.breakout_high": "The close against the high of the N closed candles before it; fewer than N + 1, "
                             "and the criterion reads « history too short ».",
          "m.breakdown_low": "The close against the low of the N closed candles before it; fewer than N + 1, "
                             "and the criterion reads « history too short »."}
#: THE RECOGNISED LENGTHS, NAMED, NO NUMBER TO TYPE (Builder cadrage 42, § 3; Vincent 2026-10-31): what the Builder
#: offers a new criterion — EMA 20 · 50 · 200 (StockCharts), the 20- and 55-candle breakout (Faith, Original Turtle
#: Trading Rules), Donchian's 20-candle range width. A saved version keeps its length: `document.FREE` still validates it.
NAMED = {("m.close_vs_ema", "n"): ("20", "50", "200"), ("m.breakout_high", "n"): ("20", "55"),
         ("m.breakdown_low", "n"): ("20", "55"), ("m.range_width", "n"): ("20",)}
#: A parameter's name as the builder shows it; the stored key never changes (fingerprints).
PARAM_LABELS = {"pivot": "pivot confirmed after (candles)", "indicator": "indicator", "n": "period",
                "fast": "fast EMA", "slow": "slow EMA"}


#: THE DIRECTION A CRITERION SERVES (usability mandate §2.4) — the structure's describes
#: today's engine, never a choice: its Short is under study.
BADGES = {"divergence": "Bearish → Short · Bullish → Long", "m.body": "Long or Short",
          "m.upper_wick": "Long or Short", "m.structure_abc": "Long"}
_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 44" width="120" height="44" '
        'fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">{}</svg>')
#: ONE SMALL DRAWING EACH (≤ 1 KB): what the criterion looks for, not a chart.
SCHEMATICS = {
    "divergence": _SVG.format('<polyline points="4,30 30,14 46,24 56,8"/><polyline stroke-dasharray="3 3" '
                              'points="66,20 90,10 116,16" opacity=".7"/><text x="64" y="42" font-size="8" '
                              'fill="currentColor" stroke="none">RSI: lower high</text><text x="4" y="42" '
                              'font-size="8" fill="currentColor" stroke="none">price: higher</text>'),
    "m.body": _SVG.format('<line x1="60" y1="4" x2="60" y2="40"/><rect x="50" y="8" width="20" height="28" '
                          'fill="currentColor" opacity=".35"/>'),
    "m.upper_wick": _SVG.format('<line x1="60" y1="6" x2="60" y2="40"/><rect x="50" y="9" width="20" '
                                'height="18" fill="currentColor" opacity=".35"/><text x="76" y="11" '
                                'font-size="8" fill="currentColor" stroke="none">close near high</text>'),
    "m.structure_abc": _SVG.format('<polyline points="4,38 34,8 64,26 96,14"/><text x="2" y="44" font-size="8" '
                                   'fill="currentColor" stroke="none">A</text><text x="31" y="7" font-size="8" '
                                   'fill="currentColor" stroke="none">B</text><text x="61" y="36" font-size="8" '
                                   'fill="currentColor" stroke="none">C</text>'),
}


#: THE PLAIN LINE OF A TECHNICAL EXPLANATION (UX review 2026-10-09): shown; the rest folded
PLAIN = {"divergence": "Price makes a higher high but RSI 14 a lower one: the move is losing strength (bearish). "
                       "The mirror on lows is bullish.",
         "m.structure_abc": "A high B, a higher low C, price between them: the uptrend held its pullback.",
         "m.body": "A candle whose body fills most of its range — a rise or a fall, the direction is not read.",
         "m.upper_wick": "The close sits near the top of the candle, rise or fall:"}


def _plain(e: str, what: str) -> tuple:
    p = PLAIN.get(e)
    if p and what.startswith(p):
        return p.rstrip(":") + ("." if p.endswith(":") else ""), what[len(p):].strip()
    return what, ""


def _windows(e: str) -> list:
    key = "timeframe" if e == "divergence" else registry.WINDOW.get(e, "window")
    out = []
    for w in doc.CATALOGUE[e][3][key]:
        params = dict(words.DEFAULTS[e][2], **{key: w})
        st = registry.status({"element": e, "params": params, "comparison": "", "values": []})
        out.append({"window": w, "status": st, "says": STATUS_WORDS[st]})
        #: ON ITS UNITS' CLOSES (timeframe mandate §6): the status for such a version, when it differs
        v2 = registry.status({"element": e, "params": params, "comparison": "", "values": []}, last=True)
        if v2 != st:
            out[-1]["v2"] = v2
    for w, (st, why) in registry.UNAVAILABLE.get(e, {}).items():
        out.append({"window": w, "status": st, "says": f"{STATUS_WORDS[st]}: {why}"})
    return out


def _metric(e: str) -> dict:
    group, what, comparisons, params = doc.CATALOGUE[e]
    key = "timeframe" if e == "divergence" else registry.WINDOW.get(e, "window")
    plain, how = _plain(e, words.HELP[e][0])
    return {"id": e, "label": words.LABELS[e][0], "what": words.HELP[e][0], "plain": plain, "how": how,
            "undecidable": words.HELP[e][2],
            "windows": _windows(e), "window_param": key,
            "comparisons": [[c, doc.ARITY.get(c, 0)] for c in comparisons],
            "params": {k: list(NAMED.get((e, k), v)) for k, v in params.items() if k != key},
            "defaults": {"comparison": words.DEFAULTS[e][0], "values": list(words.DEFAULTS[e][1]),
                         "params": dict(words.DEFAULTS[e][2])},
            "presets": PRESETS.get(e, []), "unit": PERCENT.get(e, "$" if e == "m.volume" else ""),
            "search": SYNONYMS.get(e, ""), "param_labels": {k: PARAM_LABELS.get(k, k) for k in params if k != key},
            #: a free parameter: its range, the values above only suggestions
            "free": {k: list(doc.FREE[(e, k)]) for k in params if (e, k) in doc.FREE and (e, k) not in NAMED},
            "limit": LIMITS.get(e, ""),
            "badge": BADGES.get(e, ""), "schematic": SCHEMATICS.get(e, ""),
            #: an event can be a Setup rule (timeframe mandate): what the Setup sheet's catalogue offers
            "event": __import__("openinterests.research.strategies.roles", fromlist=["x"]).ELEMENTS.get(e) == "event"}


def payload() -> dict:
    """Everything the builder page shows about the catalogue, in one JSON document."""
    families = {f: [] for f in FAMILIES}
    for e, spec in doc.CATALOGUE.items():
        if (e.startswith("m.") and e not in doc.DATA_ELEMENTS) or e == "divergence":
            families["Divergence" if e == "divergence" else spec[0]].append(_metric(e))
    lv = doc.CATALOGUE["level.condition"][3]
    return {
        "families": [{"name": f, "metrics": ms} for f, ms in families.items()],
        "unavailable": [{"name": UNAVAILABLE_NAMES[k], "windows": [{"window": w, "status": st,
                                                                    "says": f"{STATUS_WORDS[st]}: {why}"}
                                                                   for w, (st, why) in v.items()]}
                        for k, v in registry.UNAVAILABLE.items() if k in UNAVAILABLE_NAMES],
        "levels": {"candles": [{"window": w, "status": registry.status(
                       {"element": "level.condition", "params": {"candle": w}, "comparison": "", "values": []})}
                               for w in lv["candle"]],
                   "levels": lv["level"], "periods": lv["period"],
                   "comparisons": list(doc.CATALOGUE["level.condition"][2]),
                   #: THE SWING FAILURE'S BLOCK (Vincent, 2026-10-12): two kinds of level, a sweep's settings
                   #: B (M3, revision 4) is the Entry sheet's, never the sweep block's
                   "kinds": [k for k in lv["kind"] if k in sweep.KINDS], "sides": list(lv["side"]),
                   "strengths": list(lv["strength"]),
                   "sweeps": list(sweep.SWEEPS), "life": sweep.LIFE, "life_range": list(sweep.LIFE_RANGE),
                   "hours": {k: v // 3_600_000 for k, v in sweep.STEP.items()}},
        "limits": {k: [str(v), how, limits.KIND[k]] for k, (v, how) in limits.EXECUTION.items()},
        #: THE COMPOSER'S OPTIONS (Builder v3 §1bis.1) and its exploration defaults
        "composer": {"after_fill": {"kinds": after_fill.KINDS, "levels": after_fill.LEVELS},
                     "entries": composition.ENTRIES, "timeframes": list(composition.SIGNAL_TIMEFRAMES),
                     "stops": composition.STOPS, "targets": composition.TARGETS, "validities": composition.VALIDITIES,
                     "levels": LEVEL_NAMES, "periods": list(composition.LEVEL_PERIODS), "defaults": composition.DEFAULTS,
                     #: the waits the Entry sheet proposes (timeframe mandate §3.3): prefilled, never the engine's
                     "waits": __import__("openinterests.research.strategies.configuration", fromlist=["x"]).PROPOSED_WAIT,
                     "momentum": {"direction": "long", "entry": {"kind": "structure"}, "stop": {"kind": "c"},
                                  "target": {"kind": "key_level"}, "validity": {"kind": "hours", "hours": "48"}}},
    }


#: An engine criterion with no builder equivalent of the same definition stays as it is.
_ENGINE = {engine: (e, w) for (e, w), (engine, _p) in registry.ALIASES.items() if engine != "level.key"}
_ENGINE.update({"4h.change_24h": ("m.change", "24h"), "4h.change_7d": ("m.change", "7d")})


def as_builder(c: dict) -> "dict | None":
    """The builder criterion with exactly `c`'s definition, or None (then `c` is kept as is);
    an inactive criterion's twin is inactive too."""
    twin = _as_builder(c)
    if twin is not None and c.get("enabled") is False:
        twin = dict(twin, enabled=False)
    return twin


def _as_builder(c: dict) -> "dict | None":
    e = c["element"]
    if registry.generic(e) or e == "divergence":
        return c
    if e == "level.key":
        p = c["params"]
        return dict(c, element="level.condition",
                    params={"candle": "4H", "level": p["element"], "period": p["timeframe"]})
    if e not in _ENGINE:
        return None
    g, w = _ENGINE[e]
    params = {"window": w}
    if g == "m.close_vs_ema":
        params["n"] = c["params"]["n"]
    return {"element": g, "comparison": c["comparison"], "values": list(c["values"]), "params": params}
