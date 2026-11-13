"""THE CONDITIONS AS A SCREENER (Strategies, lot 4; framing 61 §4, mockup S3): every measure of Data a condition reads,
grouped by the trader's question — Price, Activity, Positioning change, Spot / perps pressure, Volatility, Book &
funding —, each with its period and its threshold, and how many markets meet it now on the facts the hourly pass kept.
One place says a condition in its measures' words (« Price ↓ · OI ↑ · 24h ») for the library, the strategy's page and
the Builder; the readings keep their names as theses, never shown as facts (framing 61 §2).

Read only: the counts read `markets-facts.json` and the capture, as the Builder's check does (`ideas.diagnose`);
nothing is written, nothing read from the network."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from openinterests.research.momentum_breakout import readings

#: THE TRADER'S QUESTIONS ARE DATA'S FAMILIES (lot 4 review): their order, their names and each measure's are
#: `readings`' — `family_of`, `family_name`, the order of `by_family` —, never a list of this module's, so that Data, the
#: library, the strategy's page, the Builder and this screener say one thing once lot 2 renames them
#: EACH MEASURE OF DATA (`readings.MEASURES`) UNDER ITS FAMILY, each reading under its own
OF_METRIC = {m: readings.family_of({"element": "m.data", "params": {"metric": m}})
             for ms in readings.MEASURES.values() for m in ms}
OF_READING = {r: readings.family_of({"element": "m.reading", "params": {"reading": r}}) for r in readings.NAMES}


def questions() -> list:
    """`[(family id, its name)]` in Data's order — `readings.by_family`'s, probed with one condition per family."""
    probe = [{"element": "m.data", "params": {"metric": ms[0]}} for ms in readings.MEASURES.values() if ms]
    probe.append({"element": "m.level", "params": {"level": readings.LEVELS[0]}})
    return [(readings.family_of(group[0]), name) for name, group in readings.by_family(probe)]


#: A READING SAID BY ITS MEASURES (`readings.READINGS`' conditions), never as a fact of the market
WORDS = {"Long build-up": "Price ↑ · OI ↑", "Short build-up": "Price ↓ · OI ↑", "Short covering": "Price ↑ · OI ↓",
         "Long unwinding": "Price ↓ · OI ↓", "Spot bid": "CVD spot > 0 · perps < 0",
         "Spot offer": "CVD spot < 0 · perps > 0", "Volume spike": "Volume ≥ 2× usual"}
#: A THRESHOLD TO START FROM, the catalogue's or the conventions' (Wilder's RSI and ADX), never a recommendation
START = {"rsi": ("at_most", "30"), "adx": ("at_least", "25"), "volume_x": ("at_least", "2"),
         "volatility": ("at_least", "1.5"), "cvd_perps": ("below", "0")}
SYMBOL = {"above": ">", "below": "<", "at_least": "≥", "at_most": "≤"}
OPS = tuple(SYMBOL)


#: A READING THAT IS ONE MEASURE AT ONE THRESHOLD (lot 4 review: « Volume ≥ 2× usual » and « Volume × ≥ 2 » listed
#: apart, 29/60 each): the screener lists the measure alone, its threshold set to the reading's
SAME_AS = {"Volume spike": "volume_x"}
#: THE SCREENER'S ROW OF A MEASURE, in the words its conditions take (`words`)
ROW_NAMES = {"volume_x": "Volume × usual"}


def by_question(conditions) -> list:
    """`[(family name, [criteria])]` in Data's order: `readings.by_family`, the one grouping."""
    return readings.by_family(conditions)


def words(c: dict) -> str:
    """A criterion in its measures' words: « Price ↓ · OI ↑ · 24h », « Price % · 7d < 0 », « Price vs EMA 20 · 1D > 0 % »."""
    from openinterests.research.momentum_breakout import columns
    p = c["params"]
    if c["element"] == "m.reading":
        return f"{WORDS.get(p['reading'], p['reading'])} · {p['window']}"
    #: THE COMPARISON KEPT WHOLE (lot 4 review: « > 0 / % » wrapped apart at 400 px): no break inside « > 0 % »
    if c["element"] == "m.level":
        return f"Price vs {p['level']} {SYMBOL[c['comparison']]} {c['values'][0]} %"
    if p["metric"] == "volume_x":
        #: ONE MEASURE, ONE LABEL (lot 4 review): « Volume ≥ 1.5× usual · 24h », as the reading « Volume ≥ 2× usual »
        return f"Volume {SYMBOL[c['comparison']]} {c['values'][0]}× usual · {p['window']}"
    unit = readings.unit_of(p["metric"], p["window"])
    return (f"{columns.METRICS[p['metric']]['name']}{' · ' + unit if unit else ''} "
            f"{SYMBOL[c['comparison']]} {c['values'][0]}")


def conditions(d: dict) -> list:
    """A version's conditions (its former Context and Setup), enabled, in the questions' order."""
    from .playbook import CONDITION_ROLES
    conds = [c for c in d["selection"]["criteria"] if c.get("role") in CONDITION_ROLES and c.get("enabled") is not False]
    return [c for _, cs in by_question(conds) for c in cs]


def catalogue() -> list:
    """THE PICKER'S ROWS BY QUESTION: `[{"id", "name", "rows": [{"key", "name", "windows" | "unit", "op", "value"}]}]` —
    the readings by their measures, every measure of Data, the price against each level."""
    from openinterests.research.momentum_breakout import columns
    qs = questions()
    rows = {q: [] for q, _ in qs}
    for r in readings.NAMES:
        if r in SAME_AS:
            continue                                    # the measure's own row says it, with its threshold
        rows[OF_READING[r]].append({"key": f"r:{r}", "name": WORDS[r], "windows": list(readings.WINDOWS)})
    for m, q in OF_METRIC.items():
        op, v = START.get(m, ("above", "0"))
        fixed = m in readings.FIXED
        rows[q].append({"key": f"m:{m}", "name": ROW_NAMES.get(m, columns.METRICS[m]["name"]), "op": op, "value": v,
                        **({"unit": readings.FIXED[m] or "now"} if fixed else {"windows": list(readings.WINDOWS)})})
    for lv in readings.LEVELS:
        rows["price"].append({"key": f"l:{lv}", "name": f"Price vs {lv}", "op": "above", "value": "0", "unit": "%"})
    return [{"id": q, "name": n, "rows": rows[q]} for q, n in qs if rows[q]]


def _item(it: dict) -> "dict | None":
    """A picker's condition checked, or None: a reading at a period; a measure compared to a number; a level."""
    if not isinstance(it, dict):
        return None
    if it.get("reading"):
        return it if it["reading"] in readings.NAMES and it.get("window") in readings.WINDOWS else None
    try:
        Decimal(str(it.get("value")))
    except InvalidOperation:
        return None
    if it.get("level"):
        return it if it["level"] in readings.LEVELS and it.get("op") in ("above", "below") else None
    if it.get("metric") not in OF_METRIC or it.get("op") not in OPS:
        return None
    return it if it["metric"] in readings.FIXED or it.get("window") in readings.WINDOWS else None


def _holds(row: dict, it: dict) -> "bool | None":
    """One market's row against one condition — the judge's definitions (`evaluate._data`); None when not read."""
    from openinterests.research.momentum_breakout import columns
    if it.get("reading"):
        got = readings.judge(row, it["reading"], it["window"])
        return None if got == "unknown" else got == "in"
    x = (readings.level_gap(row, it["level"]) if it.get("level")
         else readings.measure(row, it["metric"], it.get("window") or "24h"))
    return None if x is None else columns.holds(x, it["op"], [it["value"]])


def counts(root, items: list, *, now_ms: int) -> dict:
    """MARKETS NOW (mockup S3's « 110 / 335 »): for each condition, `[markets meeting it, markets where it is read]` on
    each market's facts still fresh (`markets_facts.FRESH_MS`); a condition outside the picker's, None. `at_ms`, the
    newest facts' instant. Nothing written."""
    from openinterests.research import ideas
    from openinterests.research.momentum_breakout import capture, columns
    from . import markets_facts as mf
    kept = mf.load(root)
    j = ideas.Judge.__new__(ideas.Judge)
    j.latest = lambda t: capture.latest(root, now_ms=t)
    j.bases_at = lambda t: {w: capture.ctx_at(root, t - ms) for w, ms in columns.WINDOW_MS.items()}
    j.cap = j.bases = None
    rows, ats = [], []
    for coin, got in sorted((kept.get("markets") or {}).items()):
        t = int((kept.get("at") or {}).get(coin) or 0)
        if not t or now_ms - t > mf.FRESH_MS:
            continue                                    # facts not fresh: no market « now »
        rows.append(j.row(coin, got, t))
        ats.append(t)
    out = []
    for it in items if isinstance(items, list) else []:
        it = _item(it)
        if it is None:
            out.append(None)
            continue
        got = [x for x in (_holds(r, it) for r in rows) if x is not None]
        out.append([sum(got), len(got)])
    return {"counts": out, "markets": len(rows), "at_ms": max(ats) if ats else None}
