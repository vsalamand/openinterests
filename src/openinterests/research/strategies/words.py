"""A STRATEGY IN THE EDITOR'S WORDS (mandate §1.2, mock-ups 10-strategy-editor): each
criterion as a label, its timeframe and its rule; the result and the risk as one
sentence each; and the diff of two versions, criterion by criterion. English, as every
product text. Nothing here reads a file or the network.
"""
from __future__ import annotations

from decimal import Decimal

D = Decimal

#: element → (label, where its data comes from)
LABELS = {
    "daily.close_vs_ema": ("Trend", "Daily"), "daily.rsi": ("RSI 14", "Daily"),
    "daily.adx": ("ADX 14", "Daily"), "daily.relative_strength_7d": ("Strength", "Daily"),
    "daily.relative_strength_24h_7d": ("Strength", "Daily"),
    "daily.change_24h": ("24h change", "Daily"), "daily.change_7d": ("7-day change", "Daily"),
    "daily.close_above_20d_high": ("20-day breakout", "Daily"), "daily.body": ("Candle body", "Daily"),
    "daily.upper_wick": ("Upper wick", "Daily"), "4h.structure_abc": ("Structure", "4h"),
    "4h.change_24h": ("24h change", "4h"), "4h.change_7d": ("7-day change", "4h"),
    "ctx.funding": ("Funding", "read"), "ctx.oi_vs_72h": ("Open interest", "read"),
    "ctx.oi_vs_24h": ("Open interest", "read"), "retired.market_cap": ("Market cap", "CoinGecko"),
    "retired.breakout_volume": ("Breakout volume", "intraday"), "level.key": ("Level", "4h close"),
}
KINDS = {"plan:4h-structure-long": "Plan · 4h structure long", "watch": "Watch",
         "plan:daily-breakout-long": "Plan · Daily breakout long", "alert": "Alert"}


def _pct(x, sign: bool = True) -> str:
    v = (D(x) * 100).normalize()
    return f"{'+' if sign and v > 0 else ''}{v:f} %"


def _money(x) -> str:
    v = D(x)
    return f"${(v / 1_000_000).normalize():f}M" if v >= 1_000_000 else f"${v.normalize():f}"


def rule(c: dict) -> str:
    """The criterion's rule, as the editor shows it (« 55 to 75 », « ≤ +30 % »)."""
    e, cmp, v = c["element"], c["comparison"], c["values"]
    if e == "daily.close_vs_ema":
        return f"close {'above' if cmp == 'closes_above' else 'below'} EMA {c['params']['n']}"
    if e == "daily.close_above_20d_high":
        return "close above the 20-day high"
    if e == "daily.relative_strength_7d":
        return "7-day change beats BTC or ETH"
    if e == "daily.relative_strength_24h_7d":
        return "24h and 7-day changes beat BTC or ETH"
    if e == "4h.structure_abc":
        return "A‑B‑C confirmed"
    if e in ("ctx.oi_vs_72h", "ctx.oi_vs_24h"):
        hours = "72 h" if e.endswith("72h") else "24 h"
        return f"{'higher' if cmp == 'rising' else 'lower'} than {hours} before"
    if e == "ctx.funding":
        return f"{'under' if cmp == 'below' else 'over'} {(D(v[0]) * 100).normalize():f} %/h"
    if e == "level.key":
        from .levels import NAMES
        how = {"closes_above": "above", "closes_below": "below", "crossed_up": "crossed up",
               "crossed_down": "crossed down"}.get(cmp) or f"within {D(v[0]).normalize():f} % of"
        return f"{how} {c['params']['timeframe']} · {NAMES[c['params']['element']]}"
    if e == "retired.market_cap":
        return f"over {_money(v[0])}"
    if e == "retired.breakout_volume":
        return f"over {D(v[0]).normalize():f}× its average"
    pct = e.startswith(("daily.change", "4h.change", "daily.body", "daily.upper"))
    fmt = (lambda x: _pct(x, sign=e.startswith(("daily.change", "4h.change")))) if pct else (
        lambda x: f"{D(x).normalize():f}")
    return {"between": lambda: f"{fmt(v[0])} to {fmt(v[1])}", "above": lambda: f"over {fmt(v[0])}",
            "below": lambda: f"under {fmt(v[0])}", "at_most": lambda: f"≤ {fmt(v[0])}",
            "at_least": lambda: f"≥ {fmt(v[0])}"}[cmp]()


def criterion(c: dict) -> tuple:
    """(label, where, rule)."""
    label, where = LABELS[c["element"]]
    return label, where, rule(c)


def universe(doc: dict) -> tuple:
    u = doc["selection"]["universe"]
    where = "Hyperliquid's own market" if u["markets"] == "first" else "every Hyperliquid market"
    return "24h volume", "read", f"over {_money(u['notional_24h_floor'])} · {where}"


def result(doc: dict) -> str:
    """The result in one sentence, from the template's own words and the risk rules."""
    r, t, risk = doc["result"], doc["result"]["template"], doc["risk"]
    if r["kind"] != "plan:4h-structure-long":
        return "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in t.items()) or KINDS[r["kind"]]
    floor = t.get("target_above_b", "none")
    target = "Target the nearest credible level" + ("" if floor == "none" else f" at least {_pct(floor, False)} above B")
    sale = "all sold at the Target" if t.get("sale_at_target") == "the whole position" else "a third sold at the Target"
    trail = "no trailing stop" if t.get("trailing") == "none" else "trailing from +2R"
    return (f"Stop one step under C · {target} · buy limit leaves {D(risk['r_at_limit']).normalize():f}R · "
            f"valid {risk['validity_hours']} h · {sale} · {trail}")


def risk(doc: dict, *, capital: "str | None" = None) -> str:
    k = doc["risk"]
    base = (f"reference amount ${D(capital).normalize():f}" if capital and k["capital_base"] == "reference"
            else "reference amount" if k["capital_base"] == "reference" else "Hyperliquid account value")
    ex = k["exposure"]
    mode = {"alert": "alert only", "block_at_approval": "blocking at approval",
            "block_at_issuance": "blocking at issuance"}[ex["mode"]]
    return (f"Base {base} · {_pct(k['risk_per_plan'], False)} per plan at the buy limit · stop at most "
            f"{_pct(k['stop_max'], False)} · {k['plans_per_detection']} plans per detection · caps "
            f"{_pct(ex['per_instrument'], False)} / {_pct(ex['book'], False)} {mode}")


def _key(c: dict) -> tuple:
    return c["element"], tuple(sorted(c["params"].items()))


def diff(a: dict, b: dict) -> list:
    """Version `a` → version `b`, row by row: {"change": changed | added | removed | same,
    "label", "where", "before", "after"} for every criterion (in `b`'s order, the removed
    after), then the universe, the result and the risk."""
    rows, before = [], {_key(c): c for c in a["selection"]["criteria"]}
    for c in b["selection"]["criteria"]:
        label, where, after = criterion(c)
        old = before.pop(_key(c), None)
        if old is None:
            rows.append({"change": "added", "label": label, "where": where, "before": None, "after": after})
        else:
            prior = rule(old)
            rows.append({"change": "same" if prior == after else "changed", "label": label,
                         "where": where, "before": prior, "after": after})
    for c in before.values():
        label, where, prior = criterion(c)
        rows.append({"change": "removed", "label": label, "where": where, "before": prior, "after": None})
    for label, fa, fb in (("24h volume", universe(a)[2], universe(b)[2]), ("Result", result(a), result(b)),
                          ("Risk", risk(a), risk(b)), ("Clock", a["clock"], b["clock"])):
        rows.append({"change": "same" if fa == fb else "changed", "label": label, "where": "",
                     "before": fa, "after": fb})
    return rows
