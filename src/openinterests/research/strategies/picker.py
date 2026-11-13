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

#: THE TRADER'S QUESTIONS, in their fixed order (framing 61 §2): (id, name)
QUESTIONS = (("price", "Price"), ("activity", "Activity"), ("positioning", "Positioning change"),
             ("flows", "Spot / perps pressure"), ("volatility", "Volatility"), ("book", "Book & funding"))
NAMES = dict(QUESTIONS)
#: EACH MEASURE OF DATA (`readings.MEASURES`) UNDER ITS QUESTION
OF_METRIC = {"price_change": "price", "rsi": "price", "adx": "price",
             "volume_usd": "activity", "volume_spot": "activity", "volume_x": "activity", "volume_change": "activity",
             "spot_volume_change": "activity", "oi": "activity",
             "oi_change": "positioning", "spot_cvd": "flows", "spot_cvd_pct": "flows", "cvd_perps": "flows",
             "volatility": "volatility", "funding": "book"}
#: A READING SAID BY ITS MEASURES (`readings.READINGS`' conditions), never as a fact of the market
WORDS = {"Long build-up": "Price ↑ · OI ↑", "Short build-up": "Price ↓ · OI ↑", "Short covering": "Price ↑ · OI ↓",
         "Long unwinding": "Price ↓ · OI ↓", "Spot bid": "CVD spot > 0 · perps < 0",
         "Spot offer": "CVD spot < 0 · perps > 0", "Volume spike": "Volume ≥ 2× usual"}
OF_READING = {"Long build-up": "positioning", "Short build-up": "positioning", "Short covering": "positioning",
              "Long unwinding": "positioning", "Spot bid": "flows", "Spot offer": "flows", "Volume spike": "activity"}
#: A THRESHOLD TO START FROM, the catalogue's or the conventions' (Wilder's RSI and ADX), never a recommendation
START = {"rsi": ("at_most", "30"), "adx": ("at_least", "25"), "volume_x": ("at_least", "2"),
         "volatility": ("at_least", "1.5"), "cvd_perps": ("below", "0")}
SYMBOL = {"above": ">", "below": "<", "at_least": "≥", "at_most": "≤"}
OPS = tuple(SYMBOL)


def question_of(c: dict) -> str:
    """A condition's question — a criterion (`element`, `params`) or a Builder field (`reading`, `metric`, `level`)."""
    p = c.get("params") or c
    if c.get("element") == "m.level" or p.get("level"):
        return "price"
    if c.get("element") == "m.reading" or p.get("reading"):
        return OF_READING.get(p.get("reading"), "price")
    return OF_METRIC.get(p.get("metric"), "price")


def by_question(conditions) -> list:
    """`[(question name, [conditions])]` in the questions' fixed order."""
    order = [q for q, _ in QUESTIONS]
    groups = {}
    for c in conditions:
        groups.setdefault(question_of(c), []).append(c)
    return [(NAMES[q], groups[q]) for q in order if q in groups]


def words(c: dict) -> str:
    """A criterion in its measures' words: « Price ↓ · OI ↑ · 24h », « Price % · 7d < 0 », « Price vs EMA 20 · 1D > 0 % »."""
    from openinterests.research.momentum_breakout import columns
    p = c["params"]
    if c["element"] == "m.reading":
        return f"{WORDS.get(p['reading'], p['reading'])} · {p['window']}"
    if c["element"] == "m.level":
        return f"Price vs {p['level']} {SYMBOL[c['comparison']]} {c['values'][0]} %"
    unit = readings.unit_of(p["metric"], p["window"])
    return f"{columns.METRICS[p['metric']]['name']}{' · ' + unit if unit else ''} {SYMBOL[c['comparison']]} {c['values'][0]}"


def conditions(d: dict) -> list:
    """A version's conditions (its former Context and Setup), enabled, in the questions' order."""
    from .playbook import CONDITION_ROLES
    conds = [c for c in d["selection"]["criteria"] if c.get("role") in CONDITION_ROLES and c.get("enabled") is not False]
    return [c for _, cs in by_question(conds) for c in cs]


def catalogue() -> list:
    """THE PICKER'S ROWS BY QUESTION: `[{"id", "name", "rows": [{"key", "name", "windows" | "unit", "op", "value"}]}]` —
    the readings by their measures, every measure of Data, the price against each level."""
    from openinterests.research.momentum_breakout import columns
    rows = {q: [] for q, _ in QUESTIONS}
    for r in readings.NAMES:
        rows[OF_READING[r]].append({"key": f"r:{r}", "name": WORDS[r], "windows": list(readings.WINDOWS)})
    for m, q in OF_METRIC.items():
        op, v = START.get(m, ("above", "0"))
        fixed = m in readings.FIXED
        rows[q].append({"key": f"m:{m}", "name": columns.METRICS[m]["name"], "op": op, "value": v,
                        **({"unit": readings.FIXED[m] or "now"} if fixed else {"windows": list(readings.WINDOWS)})})
    for lv in readings.LEVELS:
        rows["price"].append({"key": f"l:{lv}", "name": f"Price vs {lv}", "op": "above", "value": "0", "unit": "%"})
    return [{"id": q, "name": n, "rows": rows[q]} for q, n in QUESTIONS if rows[q]]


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
