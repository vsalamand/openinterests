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
    "daily.upper_wick": ("Upper wick", "Daily"), "4h.structure_abc": ("Pullback in an uptrend (A–B–C)", "4h"),
    "4h.change_24h": ("24h change", "4h"), "4h.change_7d": ("7-day change", "4h"),
    "ctx.funding": ("Funding", "now"), "ctx.oi_vs_72h": ("Open interest", "now"),
    "ctx.oi_vs_24h": ("Open interest", "now"), "retired.market_cap": ("Market cap", "CoinGecko"),
    "retired.breakout_volume": ("Breakout volume", "intraday"), "level.key": ("Level", "4h close"),
    "divergence": ("Divergence", "4h"),
    "m.close_vs_ema": ("Trend", ""), "m.breakout_high": ("Breakout", ""), "m.breakdown_low": ("Breakdown", ""),
    "m.ema_vs_ema": ("EMA against EMA", ""), "m.rsi": ("RSI 14", ""),
    "m.adx": ("ADX 14", ""), "m.change": ("Price change", ""), "m.range_width": ("Range width", ""), "m.volume": ("Volume", ""),
    "m.volume_change": ("Volume change", ""), "m.oi_change": ("Open interest", ""), "m.funding": ("Funding", ""),
    "m.spot_volume_change": ("Spot volume change", ""), "m.spot_cvd": ("Spot CVD", ""),
    "m.structure_abc": ("Pullback in an uptrend (A–B–C)", ""),
    "m.structure_abc_short": ("Pullback in a downtrend (A′–B′–C′)", ""), "m.relative_strength": ("Strength", ""), "m.body": ("Decisive candle", ""),
    "m.upper_wick": ("Closed near its high", ""), "level.condition": ("Level", ""),
    #: DATA'S READINGS AND MEASURES (Trade Ideas mandate §3): their own names, those of Markets' columns and Data
    "m.reading": ("Reading", ""), "m.data": ("Data", ""), "m.level": ("Price vs level", ""),
}
#: A builder criterion reads as the engine element of the same kind (Strategy Builder v2).
AS_ENGINE = {"m.close_vs_ema": "daily.close_vs_ema", "m.rsi": "daily.rsi", "m.adx": "daily.adx",
             "m.change": "daily.change_24h", "m.body": "daily.body", "m.upper_wick": "daily.upper_wick",
             "m.funding": "ctx.funding", "m.structure_abc": "4h.structure_abc", "m.volume": "universe",
             "m.oi_change": "ctx.oi_vs_24h", "level.condition": "level.key",
             "m.relative_strength": "daily.relative_strength_7d", "m.breakout_high": "daily.close_above_20d_high",
             "m.volume_change": "daily.change_24h"}
#: How the divergence criterion's indicator reads; the CVD's source is always named.
INDICATORS = {"rsi": "RSI 14", "cvd": "Binance USDⓈ-M CVD", "both": "RSI 14 and Binance USDⓈ-M CVD",
              "either": "RSI 14 or Binance USDⓈ-M CVD"}
KINDS = {"plan:4h-structure-long": "Plan · 4h structure long", "watch": "Watch",
         "plan:daily-breakout-long": "Plan · Daily breakout long", "alert": "Alert",
         "plan:composed": "Plan · composed (preview exploration)"}


def _pct(x, sign: bool = True) -> str:
    v = (D(x) * 100).normalize()
    return f"{'+' if sign and v > 0 else ''}{v:f}%"


def _money(x) -> str:
    v = D(x)
    return f"${(v / 1_000_000).normalize():f}M" if v >= 1_000_000 else f"${v.normalize():f}"


#: Hyperliquid settles funding every hour: the yearly figure is the hourly rate × 24 × 365,
#: an extrapolation of the rate now, never a forecast of what will be paid.
HOURS_A_YEAR = 24 * 365


def yearly(hourly) -> str:
    """« ≈ 87.6 % a year, indicative » for an hourly rate of 0.0001."""
    return f"≈ {(D(str(hourly)) * HOURS_A_YEAR * 100).quantize(D('0.1')).normalize():f}% a year, indicative"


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
    if e == "m.structure_abc_short":
        return "B′→C′ ≥ 1 × ATR 14"
    if e in ("ctx.oi_vs_72h", "ctx.oi_vs_24h"):
        hours = "72 h" if e.endswith("72h") else "24 h"
        return f"{'higher' if cmp == 'rising' else 'lower'} than {hours} before"
    if e == "ctx.funding":
        return f"{'under' if cmp == 'below' else 'over'} {(D(v[0]) * 100).normalize():f}%/h ({yearly(v[0])})"
    if e == "level.key":
        from .levels import NAMES
        how = {"closes_above": "above", "closes_below": "below", "crossed_up": "crossed up",
               "crossed_down": "crossed down"}.get(cmp) or f"within {D(v[0]).normalize():f}% of"
        return f"{how} {c['params']['timeframe']} · {NAMES[c['params']['element']]}"
    if e == "m.reading":
        return c["params"]["reading"]
    if e == "m.data":
        from openinterests.research.momentum_breakout import metrics
        how = {"above": ">", "below": "<", "at_least": "≥", "at_most": "≤"}[cmp]
        return f"{metrics.REGISTRY[c['params']['metric']]['name']} {how} {D(v[0]).normalize():f}"
    if e == "m.level":
        return f"price {'>' if cmp == 'above' else '<'} {c['params']['level']} {D(v[0]).normalize():+f}%"
    if e == "m.breakout_high":
        return f"close above the high of the {c['params'].get('n', '20')} candles before"
    if e == "m.breakdown_low":
        return f"close below the low of the {c['params'].get('n', '20')} candles before"
    if e == "m.range_width":
        return f"{'under' if cmp == 'below' else 'over'} {_pct(v[0], False)}"
    if e == "m.ema_vs_ema":
        return f"EMA {c['params']['fast']} {'above' if cmp == 'fast_above' else 'below'} EMA {c['params']['slow']}"
    if e == "m.relative_strength":
        return f"{c['params']['window']} change {'trails' if cmp == 'underperforms' else 'beats'} BTC or ETH"
    if e == "m.oi_change":
        if cmp in ("rising", "falling"):
            return f"{'higher' if cmp == 'rising' else 'lower'} than {c['params']['window']} before"
        span = {"at_least": lambda: f"at least {_pct(v[0], True)}", "at_most": lambda: f"at most {_pct(v[0], True)}",
                "between": lambda: f"{_pct(v[0], True)} to {_pct(v[1], True)}"}[cmp]()
        return f"{span} against {c['params']['window']} before"
    if e == "m.spot_cvd":
        #: « net buying · Binance spot » (maquette b1): its side, its source named
        return f"{'net buying' if cmp == 'above' and v[0] in ('0', 0) else 'net selling' if cmp == 'below' and v[0] in ('0', 0) else ('over ' if cmp == 'above' else 'under ') + _money(v[0])} · Binance spot"
    if e == "m.spot_volume_change":
        return f"{'over' if cmp == 'above' else 'under'} {_pct(v[0], False)} against the window before · Binance spot"
    if e in ("m.volume", "m.volume_change"):
        how = "over" if cmp == "above" else "under"
        return f"{how} {_money(v[0])}" if e == "m.volume" else f"{how} {_pct(v[0], False)} against the window before"
    if e == "level.condition" and cmp in ("swept_above", "swept_below"):
        return _sweep(c)
    if e == "level.condition" and c["params"].get("kind") == "key":
        #: THE AUTOMATIC KEY LEVEL (2026-10-27): its rule — the reference it retains is the proposal's
        return f"{'close above' if cmp == 'closes_above' else 'close below'} a key level · just crossed, else nearest ahead"
    if e == "level.condition" and c["params"].get("kind") in ("b", "pivot"):
        #: A CLOSE BEYOND B OR THE LAST CONFIRMED PIVOT (M3, revision 4)
        p, how = c["params"], "close above" if cmp == "closes_above" else "close below"
        return f"{how} B" if p["kind"] == "b" else f"{how} the last swing {p['side']} · confirmed by {p['strength']}"
    if e == "level.condition":
        p = c["params"]
        return rule(dict(c, element="level.key", params={"timeframe": p["period"], "element": p["level"]}))
    if e in AS_ENGINE:
        return rule(dict(c, element=AS_ENGINE[e]))
    if e == "divergence":
        p = c["params"]
        side = ("the last two confirmed highs — price higher, {i} lower" if cmp == "bearish" else
                "the last two confirmed lows — price lower, {i} higher").format(i=INDICATORS[p["indicator"]].replace("USDⓈ-M", "spot") if p.get("cvd") == "spot"
                                                 else INDICATORS[p["indicator"]])
        return f"{cmp}: {side}; a pivot is confirmed {p['pivot']} candles later"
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


def _sweep(c: dict) -> str:
    """« swing high swept above · confirmed by 2 · valid 12 candles · fires again » — a period level
    « Previous High · Weekly swept above · … »."""
    from . import sweep
    from .levels import NAMES
    p, how = c["params"], c["comparison"].replace("_", " ")
    level = (f"swing {p['side']} {how} · confirmed by {p['strength']}" if sweep.kind(c) == "pivot"
             else f"{NAMES[p['level']]} · {p['period']} {how}")
    return f"{level} · valid {sweep.life(c)} candles · fires {'again' if sweep.again(c) else 'once'}"


def criterion(c: dict) -> tuple:
    """(label, where, rule) — an inactive one's rule ends « · off »."""
    label, where, said = _criterion(c)
    return label, where, said + (" · off" if c.get("enabled") is False else "")


#: ONE VOCABULARY FOR A TIMEFRAME (UX review 2026-10-09): « Daily », never « 1D » beside it
WINDOW_NAMES = {"1D": "Daily", "1W": "Weekly"}


def range_window(c: dict) -> str:
    """« 20D », « 12×4h »: a range width's N candles and their timeframe."""
    p = c["params"]
    return f"{p['n']}D" if p["window"] == "1D" else f"{p['n']}×{p['window']}"


def _criterion(c: dict) -> tuple:
    label, where = LABELS[c["element"]]
    if c["element"] == "divergence":
        where = c["params"]["timeframe"]
    elif c["element"] == "level.condition" and c["comparison"] in ("swept_above", "swept_below"):
        where = c["params"]["candle"]                     # a sweep reads the candle's wick and close
    elif c["element"] == "level.condition":
        where = f"{WINDOW_NAMES.get(c['params']['candle'], c['params']['candle'])} close"
    elif c["element"] == "m.range_width":                # its N candles said with their timeframe: « 20D », « 12×4h »
        return label, range_window(c), rule(c)
    elif c["element"].startswith("m."):
        where = c["params"]["window"]
    return label, WINDOW_NAMES.get(where, where), rule(c)


def universe(doc: dict) -> tuple:
    u = doc["selection"]["universe"]
    where = "Hyperliquid's own market" if u["markets"] == "first" else "every Hyperliquid market"
    if u.get("allow"):
        names = ", ".join(u["allow"][:6]) + (f" and {len(u['allow']) - 6} more" if len(u["allow"]) > 6 else "")
        where = f"only {len(u['allow'])} market{'s' if len(u['allow']) != 1 else ''}: {names}"
    return "24h volume", "now", f"over {_money(u['notional_24h_floor'])} · {where}"


def result(doc: dict) -> str:
    """The result in one sentence, from the template's own words and the risk rules."""
    r, t, risk = doc["result"], doc["result"]["template"], doc["risk"]
    if r["kind"] != "plan:4h-structure-long":
        return "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in t.items()) or KINDS[r["kind"]]
    floor = t.get("target_above_b", "none")
    target = "Target the nearest credible level" + ("" if floor == "none" else f" at least {_pct(floor, False)} above B")
    sale = "all sold at the Target" if t.get("sale_at_target") == "the whole position" else "a third sold at the Target"
    trail = "no trailing stop" if t.get("trailing") == "none" else "trailing from +2R"
    return (f"Stop one step under C · {target} · maximum buy price leaves {D(risk['r_at_limit']).normalize():f}R · "
            f"valid {risk['validity_hours']} h · {sale} · {trail}")


def risk(doc: dict, *, capital: "str | None" = None) -> str:
    k = doc["risk"]
    base = (f"reference amount ${D(capital).normalize():f}" if capital and k["capital_base"] == "reference"
            else "reference amount" if k["capital_base"] == "reference" else "Hyperliquid account value")
    ex = k["exposure"]
    mode = {"alert": "alert only", "block_at_approval": "blocking at approval",
            "block_at_issuance": "blocking at issuance"}[ex["mode"]]
    cap = (f"{k['plans_per_detection']} plans per detection (until 2026-10-08)" if "plans_per_detection" in k
           else "no limit on plans per detection")
    return (f"Base {base} · {_pct(k['risk_per_plan'], False)} per plan at the maximum buy price · stop at most "
            f"{_pct(k['stop_max'], False)} · {cap} · caps "
            f"{_pct(ex['per_instrument'], False)} / {_pct(ex['book'], False)} {mode}"
            #: OPTIONAL (Vincent, 2026-10-16): said only when set, so two versions differing by it read apart
            + (f" · minimum RR at entry {D(k['min_rr_at_entry']).normalize():f}" if k.get("min_rr_at_entry") else ""))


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


#: WHAT EACH ELEMENT MEASURES, WHEN IT IS COMPUTED AND WHEN IT CANNOT BE JUDGED (mandate
#: §5.1; mock-ups screens 4 and 6) — shown in the picker and when a value is set.
DAILY_AT = "the Daily close, 00:00 UTC (02:00 Paris); the forming day is never read"
FOUR_AT = "the last 4h close; the forming candle is never read"
READ_AT = "read at the detection, at most 60 s old"
HELP = {
    "daily.close_vs_ema": ("The Daily close against its N-day EMA.", DAILY_AT, "fewer than 50 closed Daily candles (200 for EMA 200)"),
    "daily.rsi": ("Relative Strength Index over 14 Daily candles, Wilder smoothing.", DAILY_AT, "fewer than 50 closed Daily candles"),
    "daily.adx": ("Average Directional Index over 14 Daily candles.", DAILY_AT, "fewer than 50 closed Daily candles"),
    "daily.relative_strength_7d": ("The 7-day change against BTC's or ETH's (BTC against ETH only, ETH against BTC only).", DAILY_AT, "the comparator's candle not served"),
    "daily.relative_strength_24h_7d": ("The 24h and 7-day changes against BTC's or ETH's.", DAILY_AT, "the comparator's candle not served"),
    "daily.change_24h": ("The last Daily candle's change, close to close.", DAILY_AT, "fewer than 50 closed Daily candles"),
    "daily.change_7d": ("The change over seven Daily candles, close to close.", DAILY_AT, "fewer than 50 closed Daily candles"),
    "daily.close_above_20d_high": ("The Daily close against the highest high of the 20 days before.", DAILY_AT, "fewer than 50 closed Daily candles"),
    "daily.body": ("A decisive Daily candle, rise or fall: its body over its range; the direction is not read.", DAILY_AT, "fewer than 50 closed Daily candles"),
    "daily.upper_wick": ("A Daily candle closed near its high, rise or fall: its upper wick over its range.", DAILY_AT, "fewer than 50 closed Daily candles"),
    "4h.structure_abc": ("A confirmed pivot high B, a higher low C after it, the close between C and B; pivots confirmed two candles later.", FOUR_AT, "fewer than 43 closed 4h candles, or a gap in the history"),
    "4h.change_24h": ("The change over six closed 4h candles.", FOUR_AT, "fewer than 43 closed 4h candles"),
    "4h.change_7d": ("The change over 42 closed 4h candles.", FOUR_AT, "fewer than 43 closed 4h candles"),
    "ctx.funding": ("Hyperliquid's hourly funding rate.", READ_AT, "the rate not read"),
    "ctx.oi_vs_72h": ("Open interest against the 5-minute capture 72 h before (±10 min).", READ_AT, "no capture in the window"),
    "ctx.oi_vs_24h": ("Open interest against the 5-minute capture 24 h before (±10 min).", READ_AT, "no capture in the window"),
    "level.key": ("The 4h close against one level of the key-level matrix: Open, current or previous High, Low or Mid, of a 4H, Daily, Weekly, Monthly, Quarterly or Yearly period, each dated, evolving or closed.", FOUR_AT, "no closed previous period in the contract's history"),
    "divergence": ("Price makes a higher high but RSI 14 a lower one: the move is losing strength (bearish). The mirror on lows is bullish. Price against RSI 14 or the cumulative volume delta of Binance USDⓈ-M (taker buy base volume) on two consecutive confirmed pivots at most 60 candles apart: a higher high with a lower indicator high (bearish), a lower low with a higher indicator low (bullish). Passes while its alert lives: until a close beyond the second pivot or 12 candles.", "the last 4h or Daily close; a pivot is confirmed N candles after it", "no confirmed pivot pair; for the CVD, a contract without a Binance USDⓈ-M equivalent or a missing kline"),
    **{e: (h, "the last close of the chosen timeframe; the forming candle is never read", u) for e, h, u in (
        ("m.close_vs_ema", "The close against its N-period EMA.", "fewer candles than the EMA needs"),
        ("m.breakout_high", "The close above the high of the N candles before.", "fewer than N + 1 closed candles"),
        ("m.breakdown_low", "The close below the low of the N candles before: the mirror of the breakout.", "fewer than N + 1 closed candles"),
        ("m.ema_vs_ema", "A fast EMA above or below a slow one — e.g. EMA 21 above EMA 50: the shorter trend leads the longer.", "fewer candles than the slower EMA needs"),
        ("m.rsi", "Relative Strength Index over 14 candles, Wilder smoothing.", "fewer than 50 closed candles"),
        ("m.adx", "Average Directional Index over 14 candles.", "fewer than 50 closed candles"),
        ("m.change", "The price change over the window.", "the window's first candle not served"),
        ("m.range_width", "The high–low band of the N candles before the signal candle, over their last close.", "fewer than N + 1 closed candles"),
        ("m.volume", "The notional volume over the window, Hyperliquid.", "the volume not read"),
        ("m.volume_change", "The volume against the window before, estimated as volume × close.", "a window not served"),
        ("m.spot_volume_change", "Binance spot's quote volume over the window against the window before, its pair from the versioned spot list.", "an hour not served, or no Binance spot pair"),
        ("m.spot_cvd", "Binance spot's taker buys minus taker sells over the window, in dollars: net buying above 0.", "an hour not served, or no Binance spot pair"),
        ("m.oi_change", "Open interest now against the window before, from the 5-minute captures.", "no capture in the window"),
        ("m.funding", "The hourly funding rate.", "the funding not read"),
        ("m.structure_abc", "A high B, a higher low C, price between them: the uptrend held its pullback. B and C are pivots confirmed two candles later; the close sits between C and B.", "too few closed candles"),
        ("m.structure_abc_short", "A high A′, a low B′, a lower high C′, price between B′ and C′; B′→C′ at least 1 × ATR 14. Pivots confirmed two candles later.", "fewer than 43 closed 4h candles"),
        ("m.relative_strength", "The change over the window beats BTC's or ETH's.", "a comparator's candle not served"),
        ("m.body", "A candle whose body fills most of its range — a rise or a fall, the direction is not read. The closed candle's body (|close − open|) as a share of its high–low range; the direction is not read.", "the candle not served"),
        ("m.upper_wick", "The close sits near the top of the candle, rise or fall: the closed candle's upper wick (high − the higher of open and close) as a share of its range.", "the candle not served"),
        ("level.condition", "A candle's close against a named level: open, current or previous high, low or mid of a period.", "no closed previous period"))},
    #: A STRATEGY'S THESIS, NOT DATA'S ANSWER (lot 2, fifth review): Data and Markets answer with `readings.ANSWERS`
    "m.reading": ("A named setup of the strategy, its own conditions on Data's measures, over the window.",
                  "the pass's facts, at the trigger's close", "a measure of the reading not read"),
    "m.data": ("A measure of Data over the window, in its column's unit.", "the pass's facts, at the trigger's close",
               "the measure not read"),
    "m.level": ("The price against a level of Data — an average or a VWAP —, in %.", "the pass's facts, at the trigger's close",
                "the level not read"),
}
#: A CRITERION ADDED STARTS FROM THESE: its first comparison, its first parameters.
DEFAULTS = {"daily.close_vs_ema": ("closes_above", [], {"n": "50"}), "daily.rsi": ("between", ["55", "75"], {"n": "14"}),
            "daily.adx": ("above", ["22"], {"n": "14"}), "daily.relative_strength_7d": ("outperforms", [], {"vs": "BTC or ETH"}),
            "daily.relative_strength_24h_7d": ("outperforms", [], {"vs": "BTC or ETH"}),
            "daily.change_24h": ("at_most", ["0.30"], {}), "daily.change_7d": ("at_most", ["0.60"], {}),
            "daily.close_above_20d_high": ("closes_above", [], {}), "daily.body": ("at_least", ["0.60"], {}),
            "daily.upper_wick": ("at_most", ["0.30"], {}), "4h.structure_abc": ("confirmed", [], {}),
            "4h.change_24h": ("at_most", ["0.30"], {}), "4h.change_7d": ("at_most", ["0.60"], {}),
            "ctx.funding": ("below", ["0.0001"], {}), "ctx.oi_vs_72h": ("rising", [], {}), "ctx.oi_vs_24h": ("rising", [], {}),
            "level.key": ("closes_below", [], {"timeframe": "Monthly", "element": "prev_high"}),
            "divergence": ("bearish", [], {"timeframe": "4h", "indicator": "rsi", "pivot": "2", "bound": "none", "cvd": "spot"}),
            "m.close_vs_ema": ("closes_above", [], {"n": "50", "window": "1D"}),
            "m.breakout_high": ("closes_above", [], {"n": "20", "window": "1D"}),
            "m.breakdown_low": ("closes_below", [], {"n": "20", "window": "1D"}),
            "m.ema_vs_ema": ("fast_above", [], {"fast": "21", "slow": "50", "window": "1D"}),
            "m.rsi": ("between", ["55", "75"], {"window": "1D"}), "m.adx": ("above", ["22"], {"window": "1D"}),
            "m.change": ("at_most", ["0.30"], {"window": "24h"}),
            "m.range_width": ("below", ["0.12"], {"n": "20", "window": "1D"}), "m.volume": ("above", ["5000000"], {"window": "24h"}),
            "m.volume_change": ("above", ["0.5"], {"window": "24h"}), "m.oi_change": ("rising", [], {"window": "72h"}),
            "m.spot_volume_change": ("above", ["0.5"], {"window": "24h"}), "m.spot_cvd": ("above", ["0"], {"window": "24h"}),
            "m.funding": ("below", ["0.0001"], {"window": "now"}), "m.structure_abc": ("confirmed", [], {"window": "4h"}),
            "m.structure_abc_short": ("confirmed", [], {"window": "4h"}),
            "m.relative_strength": ("outperforms", [], {"window": "7d"}),
            "m.body": ("at_least", ["0.60"], {"window": "1D"}), "m.upper_wick": ("at_most", ["0.30"], {"window": "1D"}),
            "level.condition": ("closes_above", [], {"candle": "4H", "level": "prev_high", "period": "Weekly"}),
            "m.reading": ("holds", [], {"reading": "Spot bid", "window": "24h"}),
            "m.data": ("above", ["0"], {"metric": "price_change", "window": "24h"}),
            "m.level": ("above", ["0"], {"level": "EMA 200 · 1W"})}


MINUS = "\u2212"


def _signed(v: Decimal, places: int, unit: str = "") -> str:
    q = v.quantize(D(1).scaleb(-places))
    return f"{'+' if q > 0 else MINUS if q < 0 else ''}{abs(q):f}{unit}"


def _short(x) -> str:
    """A big count in three figures: 23238105.97 → 23.2M."""
    v = D(x)
    for size, unit in ((D(10) ** 9, "B"), (D(10) ** 6, "M"), (D(10) ** 3, "k")):
        if abs(v) >= size:
            q = v / size
            return f"{q.quantize(D('0.01') if abs(q) < 10 else D('0.1') if abs(q) < 100 else D(1)):f}{unit}"
    return f"{v.normalize():f}"


def _pair(text: str) -> tuple:
    a, b = text.split(" vs ")
    return D(a), D(b)


def _like(x: Decimal, model: Decimal) -> Decimal:
    """x with as many decimals as the close it is compared with (an EMA beside its close)."""
    return x.quantize(D(1).scaleb(min(model.as_tuple().exponent, 0)))


def shown(element: str, value) -> str:
    """A verdict's value as the preview shows it (« 68.9 », « −3.9 % », « 11.615 › EMA 9.162 »)."""
    if element == "level.condition" and value is not None and " vs " not in str(value):
        return str(value)                                 # a sweep's rejection, already in words
    element = AS_ENGINE.get(element, element)
    if value is None:
        return "none"
    v = str(value)
    if element == "universe":
        return f"${_short(v)}"
    if element in ("daily.rsi", "daily.adx"):
        return f"{D(v).quantize(D('0.1')):f}"
    if element in ("daily.change_24h", "daily.change_7d", "4h.change_24h", "4h.change_7d"):
        return _signed(D(v) * 100, 1, "%")
    if element in ("daily.body", "daily.upper_wick"):
        return f"{(D(v) * 100).quantize(D(1)):f}% of the range"
    if element == "daily.close_above_20d_high":
        return f"20-day high {D(v).normalize():f}"
    if element.startswith("daily.relative_strength"):
        return "beats none" if v == "none" else f"beats {v}"
    if element == "ctx.funding":
        return f"{(D(v) * 100).normalize():f}%/h ({yearly(v)})"
    if element == "daily.close_vs_ema":
        a, b = _pair(v)
        return f"{a:f} {'›' if a > b else '‹'} EMA {_like(b, a):f}"
    if element in ("ctx.oi_vs_72h", "ctx.oi_vs_24h"):
        a, b = _pair(v)
        return f"{_short(a)} {'›' if a > b else '‹'} {_short(b)} ({_signed((a / b - 1) * 100, 1, '%')})"
    if element == "level.key":
        a, b = _pair(v)
        return f"{a:f} {'›' if a > b else '‹' if a < b else '='} {b:f}"
    return v


def _and(names: list) -> str:
    names = names[:6] + ([f"{len(names) - 6} more"] if len(names) > 6 else [])
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _markets(doc: dict) -> str:
    u = doc["selection"]["universe"]
    where = (_and(list(u["allow"])) if u.get("allow") else
             "Hyperliquid's own market" if u["markets"] == "first" else "Every Hyperliquid market")
    return f"{where} over {_money(u['notional_24h_floor'])}"


def _conditions(doc: dict) -> list:
    said = []
    for c in doc["selection"]["criteria"]:
        if c.get("enabled") is False:
            continue
        label, where, rule_ = _criterion(c)
        if rule_ == "A‑B‑C confirmed":                   # the label already names the structure
            rule_ = "confirmed"
        said.append(f"{label} {rule_}" + (f" ({where})" if where and where not in ("read", "now") else ""))
    return said


def _when(doc: dict) -> str:
    said = _conditions(doc)
    return "when " + "; ".join(said) if said else "no criterion yet"


def _plan(doc: dict, comp: dict) -> list:
    from .levels import NAMES
    long_ = comp["direction"] == "long"
    under, e, st, t = ("under" if long_ else "above"), comp["entry"], comp["stop"], comp["target"]
    from . import configuration as cf
    if cf.is_v2(comp):
        cfg = comp["configuration"]
        what = ("A-B-C" if long_ else "A′-B′-C′") if cfg["kind"] == "structure" else "signal"
        side = f"{'buy up to' if long_ else 'sell down to'} {_pct(e['max_over'], False)} {'above' if long_ else 'below'}"
        entry = (f"{what} · {cf.WORDS[cfg['timeframe']]}, " + (
            f"entered at the confirmation, {side} its close" if e["kind"] == "confirmation" else
            (f"entered on a {cf.WORDS[e['timeframe']]} trigger within {e['wait']} {cf.WORDS[cfg['timeframe']]} candles "
             f"({cf.span(e['wait'], cfg['timeframe'])}), {side} its close") if "wait" in e else
            #: NO WAIT COUNTED (§ 3): until its Setup fails, a newer Setup, its invalidation or Dismiss
            f"entered on a {cf.WORDS[e['timeframe']]} confirmation while its Setup holds, {side} its close"))
    elif e["kind"] == "structure":
        entry = ("a limit buy at Confirm, at most the maximum buy price" if long_ else
                 "a limit sell at Confirm, at least the minimum sell price")
    else:
        entry = (f"{'buy up to' if long_ else 'sell down to'} {_pct(e['max_over'], False)} "
                 f"{'above' if long_ else 'below'} the {e['timeframe']} signal candle's close")
    swept = any(c.get("enabled") is not False and c["element"] == "level.condition"
                and c["comparison"] in ("swept_above", "swept_below") for c in doc["selection"]["criteria"])
    stop = {"c": lambda: "stop one step under C" if long_ else "stop one step above C′",
            "signal_extreme": lambda: (f"stop one step {under} the rejection candle's wick" if swept
                                       else f"stop one step {under} the signal candle"),
            "extreme_n": lambda: f"stop one step {under} the {'lowest low' if long_ else 'highest high'} "
                                 f"of the last {st['n']} candles",
            "level": lambda: f"stop one step {under} the {st['period']} {NAMES[st['level']]}",
            "share": lambda: f"stop {_pct(st['share'], False)} from the reference price"}[st["kind"]]()
    floor = (doc["result"].get("template") or {}).get("target_above_b", "none")
    target = {"key_level": lambda: "Target the nearest credible level"
                                   + ("" if floor in ("none", None) else f" at least {_pct(floor, False)} above B"),
              "r_multiple": lambda: f"Target {D(t['r']).normalize():f} R",
              "level": lambda: f"Target the {t['period']} {NAMES[t['level']]}"}[t["kind"]]()
    return ["Long" if long_ else "Short", entry, stop, target]


def sentence(doc: dict, *, capital: "str | None" = None) -> str:
    """THE STRATEGY IN ONE SENTENCE (usability mandate §2.1): markets · when · direction ·
    entry · stop · Target · size — from the document alone; execution reasons stay on the plan."""
    from .composition import read
    parts = [_markets(doc), _when(doc)]
    comp, kind = read(doc), doc["result"]["kind"]
    parts += _plan(doc, comp) if comp else [KINDS[kind]]
    if kind.startswith("plan:"):
        k = doc["risk"]
        base = ("the Hyperliquid account value" if k["capital_base"] != "reference" else
                "the reference capital" + (f" (${D(capital).normalize():f})" if capital else ""))
        parts.append(f"{_pct(k['risk_per_plan'], False)} of {base} at the worst allowed entry price")
    return " · ".join(parts)


def summary(doc: dict, *, capital: "str | None" = None) -> list:
    """THE SENTENCE IN FOUR SHORT LINES (UX review 2026-10-09): Markets · When · Trade · Size,
    the conditions counted on their line and listed apart — the same words as `sentence`."""
    from .composition import read
    said = _conditions(doc)
    n = len(said)
    when = ("no criterion yet" if not n else "1 condition" if n == 1 else f"{n} conditions, all passing")
    comp, kind = read(doc), doc["result"]["kind"]
    out = [{"label": "Markets", "text": _markets(doc)}, {"label": "When", "text": when, "items": said},
           {"label": "Trade", "text": " · ".join(_plan(doc, comp)) if comp else KINDS[kind]}]
    if kind.startswith("plan:"):
        out.append({"label": "Size", "text": sentence(doc, capital=capital).split(" · ")[-1]})
    return out


def rule_name(c: dict) -> str:
    """A SETUP OR ENTRY RULE IN THE TRADER'S WORDS (Vincent, checkpoint A, 2026-10-17): « Pullback A-B-C »,
    « Breakout · 20-candle high », « Close above EMA 50 » — one name, the Builder's and the card's."""
    e, p = c["element"], c.get("params") or {}
    if e == "m.structure_abc":
        return "Pullback A-B-C"
    if e == "m.structure_abc_short":
        return "Pullback A′-B′-C′"
    if e == "m.breakout_high":
        return f"Breakout · {p.get('n') or '20'}-candle high"
    if e == "m.breakdown_low":
        return f"Breakdown · {p.get('n') or '20'}-candle low"
    if e == "m.close_vs_ema":
        return f"Close {'above' if c.get('comparison') == 'closes_above' else 'below'} EMA {p.get('n')}"
    if e == "level.condition" and p.get("kind") == "key":           # the automatic key level (2026-10-27)
        return f"Close {'above' if c.get('comparison') == 'closes_above' else 'below'} a key level · just crossed, else nearest ahead"
    #: AN IDENTIFIABLE LEVEL (M3, revision 4): the Entry sheet's own choice — « Close above B »
    from .armed import level_name
    name = level_name(c, c.get("comparison") == "closes_below")
    if name is not None:
        return f"Close {'above' if c['comparison'] == 'closes_above' else 'below'} the {name}" if name not in ("B", "B′") \
            else f"Close {'above' if c['comparison'] == 'closes_above' else 'below'} {name}"
    label, _where, said = criterion(c)
    return f"{label} · {said}"


def _unit_word(c: dict) -> str:
    """The unit whose closes judge the criterion, in the Builder's word — « 1H », « 4H », « Daily » —, or « »."""
    from .configuration import WORDS, unit
    return WORDS.get(unit(c), "")


def of(doc: dict, *, capital: "str | None" = None) -> dict:
    """The words of a whole document, for the editor's page."""
    return {"universe": list(universe(doc)), "criteria": [list(criterion(c)) for c in doc["selection"]["criteria"]],
            "rules": [rule_name(c) for c in doc["selection"]["criteria"]],
            "units": [_unit_word(c) for c in doc["selection"]["criteria"]],
            "kind": KINDS[doc["result"]["kind"]], "result": result(doc), "risk": risk(doc, capital=capital),
            "sentence": sentence(doc, capital=capital), "summary": summary(doc, capital=capital)}
