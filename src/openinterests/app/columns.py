"""MARKETS IN COLUMNS — manual trade process mandate, revision 6, §0quinquies.1 to .5 (UX-M1 validated by Vincent,
2026-11-02; mock-ups `openinterests-reviews/43-manual-trade-process/ux-m1/`).

A column, pump.fun's: a metric ranks it, highest or lowest first; its header names it with its unit (« Volume % »),
its window or unit beside (« 24h », « %/yr »), its filter, its order; then its rows — the asset, its state as a tag,
its price under it, the column's value large on the right, its level small under it. Every market of the latest
capture is read by one function (`facts`); a market whose value is not read is undetermined and never shown
(`status`), kept apart from one that fails a condition. The product's default set (`DEFAULT`): Open interest $
first, then Volume % · 24h, Open interest % · 24h, Funding rate %. The user's columns are kept on the server, in
`profile.json` beside the other settings (§0quinquies.5): one configuration, the phone's and the desktop's.
"""
from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation

from openinterests.market import metrics as _registry
from openinterests.app import ui
from openinterests.app.ui import h

D = Decimal

#: EACH METRIC, ITS NAME WITH ITS UNIT, ITS WINDOWS, ITS DESCRIPTION, ITS SOURCES — FROM THE METRICS' REGISTRY, the one
#: place they are described (metrics mandate §1.1, `metrics.REGISTRY`): Funding its display units instead of windows;
#: a source a column may name besides its default greyed in the menu when the metric is not read there
METRICS = _registry.columns()
DESC = {m: x["desc"] for m, x in METRICS.items()}
SOURCES_OF = {m: x["sources"] for m, x in METRICS.items() if x["sources"] != (x["source"],)}
#: THE VALUES THE HOURLY FACTS PASS GIVES (`strategies.markets_facts`, the Builder's judge); the others the capture's
FROM_FACTS = ("spot_cvd", "volume_change", "price_change", "cvd_perps", "spot_volume_change", "spot_cvd_pct", "rsi", "adx",
              "volume_usd", "volume_spot", "volatility", "volume_x", "cvd_perps_pct",
              #: DATA'S LEVELS AND THE VOLATILITY AGAINST ITS HISTORY (Trade Ideas mandate §5.5): in Data only
              "levels", "volatility_x",
              #: PRICE'S TREND ON 1D AND 4H (framing 61): each unit's last close, +DI, −DI, ATR 14 — in Data only
              "close", "di_plus", "di_minus", "atr")
#: A FACTS PASS OLDER THAN THIS IS NOT READ: its values are absent, never shown as now
FACTS_FRESH_MS = 2 * 3_600_000
#: THE SOURCES A COLUMN NAMES (arbitrage J): each metric's own; Coinbase, read by no pass yet, never active
SOURCES = ("Hyperliquid", "Binance", "Coinbase")
WINDOW_MS = {"1h": 3_600_000, "4h": 4 * 3_600_000, "24h": 24 * 3_600_000, "7d": 168 * 3_600_000}
FUNDING_HOURS = {"%/h": 1, "%/8h": 8, "%/yr": 24 * 365}
#: HYPERLIQUID'S ASSET TYPES, its own words (`perpCategories`); a market of the first DEX unlisted there is Crypto
TYPES = ("All", "Crypto", "Stocks", "Commodities", "Indices", "FX", "Pre-IPO", "Rates")
CATEGORY = {"crypto": "Crypto", "stocks": "Stocks", "stock": "Stocks", "commodities": "Commodities",
            "indices": "Indices", "fx": "FX", "preipo": "Pre-IPO", "rates": "Rates"}
#: THE BUILDER'S COMPARISONS, its words (Vincent: « autant d'options qu'il y en avait dans le Builder »)
OPS = {"above": "Above", "below": "Below", "at_least": "At least", "at_most": "At most", "between": "Between"}
#: THE PRODUCT'S DEFAULT SET (§0quinquies.1): every column without a filter — a filter is the user's choice
DEFAULT = ({"metric": "oi", "order": "highest", "type": "All"},
           {"metric": "volume_change", "order": "highest", "window": "24h"},
           {"metric": "oi_change", "order": "highest", "window": "24h"},
           {"metric": "funding", "order": "lowest", "window": "%/yr"})
#: MARKETS' VIEWS (metrics mandate rev. 3, §1.5; A1 validated by Vincent, 2026-11-11): « My columns », the columns the
#: user kept, untouched and the view that opens for them; three views the product proposes, each made of a column's
#: existing fields — its metric, its order, « Combined with », its name —, changed as any column and reset to its own.
#: Changing view or changing a proposed view never touches « My columns »; every view shares the bar
#: EXPLORE FIRST, « MY COLUMNS » LAST (Trade Ideas mandate §4.1, Vincent 2026-11-12: « un thème facultatif »)
#: THE FLOWS' VIEW NAMED AS DATA'S QUESTION (lot 2, third review); its id kept, so a view saved as « flows » still opens
#: OVERVIEW FIRST, THE VIEW THAT OPENS, EXPLORE NEXT, ONE GESTURE AWAY (Vincent, 2026-11-21, overall review point 2:
#: « Oui, Explore à un geste et préférences conservées. »)
VIEWS = (("overview", "Overview"), ("explore", "Explore"), ("pxoi", "Price × open interest"),
         ("flows", "Spot / perps pressure"),
         ("mine", "My columns"))
VIEW_IDS = tuple(v for v, _ in VIEWS)


from openinterests.market.readings import SPOT_FLOOR  # THE SPOT FLOOR (metrics mandate §0quater.5): one definition
from openinterests.market import readings as _readings

#: A COLUMN OF IDEAS (Trade Ideas mandate §4.2), RETIRED FROM MARKETS (Strategies mandate §6, Vincent 2026-11-14: « le
#: retrait de Trade Ideas de Markets »): neither proposed, offered nor drawn; one a profile kept is read as it was saved —
#: never rewritten nor lost — and set aside, every other column in its place (`view_columns`)
IDEAS, ALL = "ideas", "all"
IDEAS_ALL = {"kind": IDEAS, "strategies": ALL}
TRADE_IDEAS = "Trade Ideas"
PLAYBOOK = "/portfolio/playbook/"


def is_ideas(spec: dict) -> bool:
    return (spec or {}).get("kind") == IDEAS


def _rc(words: str) -> dict:
    """AN ANSWER'S COLUMN (Vincent, 2026-11-12: « Spot bid en titre et les metrics en description »; lot 2, fourth
    review: the same synthesis as Data's): Data's words its title, its rule's measures under it."""
    return dict(_readings.answer_column(words), name=words, reading=words)


_PROPOSED = {
    #: EXPLORE (§4.1): the readings — the ideas now live in Strategies (Strategies mandate §6)
    "explore": (_rc("Spot buying, perps selling"), _rc("OI rising as price falls"), _rc("Heavy volume")),
    #: OVERVIEW, THE REFERENCE LISTS' COLUMNS (Vincent, 2026-11-21: as Hyperliquid, Coinglass, CoinGecko list markets):
    #: Price %; the dollars traded — Hyperliquid's own 24h figure, read every capture, never estimated; Rel. volume stays
    #: in Explore, its tiny markets first until floors are agreed —; Open interest %; Funding, the lowest first (no
    #: order by extremity: a column ranks highest or lowest)
    "overview": ({"metric": "price_change", "order": "highest"}, {"metric": "volume_usd", "order": "highest"},
                 {"metric": "oi_change", "order": "highest"}, {"metric": "funding", "order": "lowest", "window": "%/yr"}),
    #: THE FOUR CASES SIDE BY SIDE, none put forward: ranked by Price %, its sign and Open interest %'s held
    "pxoi": tuple(_rc(r) for r in ("OI rising as price rises", "OI rising as price falls",
                                   "OI falling as price rises", "OI falling as price falls")),
    #: FLOWS' SPOT FLOOR (§0quater.5): the three columns ranked by CVD Spot % hold a spot volume of at least $1M over
    #: their period, written under their title and changed in « Combined with »
    "flows": ({"metric": "spot_cvd_pct", "order": "highest", "where": [dict(SPOT_FLOOR)]},
              {"metric": "cvd_perps", "order": "highest"},
              #: SPOT AND PERPS OF OPPOSITE SIGNS: CVD Spot % (the sign of CVD Spot $) and CVD Perps $
              _rc("Spot buying, perps selling"), _rc("Spot selling, perps buying")),
}
#: A PROFILE THAT NEVER KEPT A FILTER (§0quater.4, A3): 24h and « Volume Perps $ ≥ $1M » — changed and removed as any
#: criterion; its removal kept like any save, never put back. EVERY TYPE (Vincent, 2026-11-21, on the validation page:
#: « pas en crypto, il faut que ce soit sur tous les markets. […] ici on fait une app de trading d'assets digitaux, pas
#: de crypto seulement »): « All », never « Crypto »
#: NO FILTER ACTIVE (Vincent, 2026-11-21, on the validation page: « Aucun filtre actif par défaut. »): « Volume Perps $ ≥
#: $1M » no longer set at the opening — offered, as every criterion, by its chip
INITIAL_SCOPE = {"tf": "24h", "types": [], "where": []}
TOP = 50
MAX_COLUMNS, MAX_CONDITIONS, MAX_NAME = 8, 4, 32
#: MARKETS' GLOBAL FILTERS (cadrage `openinterests-reviews/50-markets-global-filters`, maquettes and D1 – D5 validated by
#: Vincent on 2026-11-09): one scope for every column — the columns' timeframe, the asset types (several at once), the
#: criteria, all to hold; each criterion keeps its own period, never the timeframe's
TIMEFRAMES = ("1h", "4h", "24h", "7d")
MAX_SCOPE = 6
#: AN INDICATOR'S PERIOD IS ITS CANDLES' (TradingView's convention): 24h = 1D, 7d = 1W
CANDLE_WORD = {"24h": "1D", "7d": "1W"}
INDICATORS = ("rsi", "adx", "volatility")
#: THE WINDOWS RETIRED (D1, validated 2026-11-09): a condition kept on one is never carried over to another period with
#: its threshold — it reads as not read until the migration removes it and says so (`scripts/machine/markets_migrate.py`)
RETIRED = ("12h", "30d", "72h")
#: A CAPTURE OLDER THAN THIS IS NOT SHOWN AS CURRENT (D4, validated 2026-11-09): three captures missed
CAPTURE_STALE_MS = 15 * 60_000


class Stale(ValueError):
    """A save naming a version older than the one kept: another page or device changed it since."""
#: A CHANGE'S LEVEL, small and grey under its % (Vincent, 2026-11-02): the open interest, the 24h volume, in dollars
LEVEL = {"oi_change": "oi", "volume_change": "volume", "volume_x": "volume"}
#: A LEVEL'S OWN PERIOD, said beside it when the column's is another (UX-M2, Vincent 2026-11-11: under Volume × at 7d,
#: the 24h volume is never read as the 7 days'); the open interest is a level now, without a period
LEVEL_PERIOD = {"volume": "24h"}


def level_text(metric: str, x, window: "str | None") -> str:
    """A COLUMN'S LEVEL under its value: « $40.0M », « $40.0M · 24h » when the column reads another period."""
    p = LEVEL_PERIOD.get(LEVEL[metric])
    return ui.money_short(x) + (f" · {p}" if p and window and window != p else "")
#: A CAPTURE EVERY 5 MINUTES (deploy/openinterests-momentum-capture.timer)
CAPTURE_MS = 5 * 60_000
OI, MARK, FUNDING, DAY_NOTIONAL = 0, 1, 3, 4


# -- the facts ---------------------------------------------------------------------------------------------------

def _d(x) -> "Decimal | None":
    return None if x is None else D(str(x))


def bases(root, capture) -> dict:
    """THE CAPTURES EACH WINDOW BEFORE `capture` (`facts`' `bases`): anchored on the capture's own time, never on the
    render's (audit of 2026-11-21: Markets and the asset page read two open interest changes for one capture) — {}
    without a capture or its time."""
    from openinterests.market import capture as _capture
    t = (capture or {}).get("t_ms")
    return {} if not t else {w: _capture.ctx_at(root, int(t) - ms) for w, ms in WINDOW_MS.items()}


def _change(now, before) -> "Decimal | None":
    return None if now is None or before is None or before <= 0 else (now / before - 1) * 100


def category_of(coin: str, categories: dict) -> str:
    """A market's asset type, Hyperliquid's word; a first-DEX market it does not list is Crypto; unlisted elsewhere,
    None — never guessed."""
    got = (categories or {}).get(coin)
    if got:
        return CATEGORY.get(str(got).lower())
    return "Crypto" if ":" not in coin else None


def default_window(metric: str) -> "str | None":
    m = METRICS[metric]
    return m.get("default") or (m["windows"][-1] if m["windows"] else None)


def facts(capture, bases=None, extra=None, now_ms: "int | None" = None) -> dict:
    """`{coin: {...}}` for every market of `capture`: its mark, its open interest in dollars (contracts × mark), its
    24h volume, its hourly funding, its type; and each window's change — the open interest's against the capture that
    window earlier (`bases`, `{"1h": {coin: values}, …}`, `capture.ctx_at`), the 24h volume's against the capture 24
    hours earlier, the price's against Hyperliquid's previous day price. A value not read is None, never zero.
    `now_ms` given (D4): a capture older than `CAPTURE_STALE_MS` gives no value at all — neither its own nor the facts
    pass's, its markets' prices being its —, never shown as current; else the facts pass is fresh against now, no
    longer against the capture."""
    ctx = (capture or {}).get("ctx", {})
    stale = is_stale(capture, now_ms)
    prev = (capture or {}).get("prev_day", {})
    cats = (capture or {}).get("categories", {})
    bases = bases or {}
    out = {}
    for coin, v in ctx.items():
        mark, oi_units, vol = _d(v[MARK]), _d(v[OI]), _d(v[DAY_NOTIONAL])
        def base(w, i):
            b = (bases.get(w) or {}).get(coin)
            return _d(b[i]) if b else None
        out[coin] = {
            "mark": mark, "oi": oi_units * mark, "volume": vol, "funding": _d(v[FUNDING]),
            "type": category_of(coin, cats),
            "oi_change": {w: _change(oi_units, base(w, OI)) for w in METRICS["oi_change"]["windows"]},
        }
        if stale:
            out[coin].update(oi=None, volume=None, funding=None, type=None,
                             oi_change={w: None for w in METRICS["oi_change"]["windows"]})
    for coin, f in out.items():
        got = {} if stale else _facts_of(extra, capture, coin, now_ms)
        for m in FROM_FACTS:
            f[m] = {w: _d(v) for w, v in (got.get(m) or {}).items()}
        #: VOLUME PERPS $ 24H IS HYPERLIQUID'S OWN (dayNtlVlm, every capture), never the candles' estimate
        f["volume_usd"]["24h"] = f["volume"]
        #: THE OTHER SOURCES A COLUMN ASKED (§0quinquies.12)
        f["src"] = {src: {m: {w: _d(v) for w, v in ws.items()} for m, ws in ms.items()}
                    for src, ms in (got.get("src") or {}).items()}
    del prev
    return out


def late_at(capture) -> "int | None":
    """The instant the capture stops being current (D4): its time plus `CAPTURE_STALE_MS`; None without a time."""
    t = (capture or {}).get("t_ms")
    return int(t) + CAPTURE_STALE_MS if t else None


def is_stale(capture, now_ms: "int | None") -> bool:
    """Is the capture older than `CAPTURE_STALE_MS` at `now_ms` (D4)? Never without a time to judge."""
    t = (capture or {}).get("t_ms")
    return bool(now_ms is not None and t and now_ms - int(t) > CAPTURE_STALE_MS)


def _facts_of(extra, capture, coin: str, now_ms: "int | None" = None) -> dict:
    """THE HOURLY FACTS PASS (`strategies.markets_facts`): the values of `coin`, when THEIR time — the market's own
    (`at`), else the document's — is fresh against now (D4), else against the capture; otherwise not read at all."""
    t = now_ms if now_ms is not None else (capture or {}).get("t_ms")
    if not extra or not t:
        return {}
    own = (extra.get("at") or {}).get(coin) if "at" in extra else extra.get("t_ms")
    if own is None or abs(int(t) - int(own)) > FACTS_FRESH_MS:
        return {}
    return (extra.get("markets") or {}).get(coin) or {}


def value(f: dict, metric: str, window: "str | None" = None, source: "str | None" = None) -> "Decimal | None":
    """A market's value for a column, in the column's unit: dollars, a %, Funding's rate in its display unit — on
    `source` when it is not the metric's default (§0quinquies.12): the facts pass's read of it, or None."""
    if source and source != METRICS[metric]["source"]:
        got = (((f.get("src") or {}).get(source) or {}).get(metric) or {})
        if metric == "funding":
            x = got.get("")
            return None if x is None else x * FUNDING_HOURS[window or "%/yr"] * 100
        return got.get("") if metric == "oi" else got.get(window or default_window(metric))
    if metric in ("oi", "volume"):
        return f.get(metric)
    if metric == "funding":
        return None if f.get("funding") is None else f["funding"] * FUNDING_HOURS[window or "%/yr"] * 100
    return (f.get(metric) or {}).get(window or default_window(metric))


# -- the conditions ----------------------------------------------------------------------------------------------

def number(text) -> "Decimal | None":
    """A typed value: « 50 », « −2.5 », « 300M », « 1.2B », « 800K »; None when it is no number."""
    from openinterests.app.typed import plain
    s = re.fullmatch(r"(.*?)\s*([KMBkmb]?)", str(text or "").strip().replace("−", "-").replace("%", ""), re.S)
    #: THE ONE RULE OF A TYPED NUMBER (`typed.plain`): « 1,5M » is 1.5M, never 15M
    p = plain(s.group(1))
    if p is None:
        return None
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*([KMBkmb]?)", p + s.group(2))
    if not m:
        return None
    try:
        x = D(m.group(1))
    except InvalidOperation:
        return None
    return x * {"": 1, "K": 10 ** 3, "M": 10 ** 6, "B": 10 ** 9}[m.group(2).upper()]


#: A VALUE AS IT IS SHOWN (lot 2, fifth review: « one rule for every threshold »): every threshold of Markets and Data
#: judges the figure the trader reads, rounded as `value_text` and Data's detail round it — « 2.0× » is 2×, « +2.0% » is
#: 2 %, « $1.0M » is a million
MONEY = ("oi", "volume", "volume_usd", "volume_spot", "spot_cvd", "cvd_perps")


#: FUNDING'S RATE PER HOUR OR PER 8 HOURS, FOUR DECIMALS (lot 2, sixth review): as Data's detail writes it (« 0.0050%/h »)
#: — never « 0.0% »; per year, the APR's one
RATE_UNITS = ("%/h", "%/8h")


def as_shown(metric: str, x, window: "str | None" = None) -> "Decimal | None":
    if x is None:
        return None
    x = D(str(x))
    if metric == "funding":
        return x.quantize(D("0.0001") if window in RATE_UNITS else D("0.1"))
    if metric == "volume_x":
        return x.quantize(D("0.1") if abs(x) < 100 else D("1"))
    if metric in MONEY:
        for size in (D(10) ** 9, D(10) ** 6, D(10) ** 3):
            if abs(x) >= size:
                return (x / size).quantize(D("0.1")) * size
        return x.quantize(D("1"))
    q = x.quantize(D("0.1"))
    #: A SMALL CHANGE KEEPS ITS SIGN as `value_text` writes it (« +0.04% »), two decimals; under 0.005 % it is 0.00 %, no
    #: direction anywhere (sixth review)
    return x.quantize(D("0.01")) if q == 0 and x != 0 and metric not in ("rsi", "adx") else q


def holds(x: Decimal, op: str, v) -> bool:
    a = number(v[0])
    if op == "above":
        return x > a
    if op == "below":
        return x < a
    if op == "at_least":
        return x >= a
    if op == "at_most":
        return x <= a
    return a <= x <= number(v[1])


def conditions_of(spec: dict) -> list:
    """A column's conditions, all to hold (AND): its filter, on its own metric and window, then « Combined with »
    (§0quinquies.2) — `(metric, window, op, values)`."""
    out = []
    f = spec.get("filter")
    if f:
        out.append((spec["metric"], spec.get("filter_window", spec.get("window")), f["op"], f["v"]))
    for c in spec.get("where") or ():
        out.append((c["metric"], c.get("window"), c["op"], c["v"]))
    return out


def status(f: dict, spec: dict, *, shown: bool = True) -> str:
    """A MARKET AGAINST A COLUMN (§0quinquies.4): « in » (every condition read and held), « failed » (a condition
    read and not held, whatever is unread), « unknown » (none failed, one not read, or the ranking value not read).
    UNKNOWN is never FLAT, never shown. A column's asset type (« Asset type » among its conditions; formerly Open
    interest $'s alone) keeps only its markets; a type not read is unknown."""
    held = []
    if spec.get("type", "All") != "All":
        held.append(None if not f.get("type") else f["type"] == spec["type"])
    for metric, window, op, v in conditions_of(spec):
        #: AS SHOWN for Markets (`as_shown`); a strategy's own judge (`readings.judge`) reads the value itself
        x = as_shown(metric, value(f, metric, window), window) if shown else value(f, metric, window)
        held.append(None if x is None else holds(x, op, v))
    if False in held:
        return "failed"
    if value(f, spec["metric"], spec.get("window"), spec.get("source")) is None or None in held:
        return "unknown"
    return "in"


def tf_window(metric: str, tf: str) -> "str | None":
    """A metric's window at the columns' timeframe: the timeframe itself, an indicator's candles (24h = 1D); none for a
    metric without windows; Funding keeps its unit (its own selector)."""
    if metric == "funding" or not METRICS[metric]["windows"]:
        return None
    if metric == "volatility":
        return "1D"                                     # always on its Daily candles, the order size's measure
    return CANDLE_WORD.get(tf, tf) if metric in INDICATORS else tf


def effective(spec: dict, scope: "dict | None") -> dict:
    """A COLUMN AT THE SCOPE'S TIMEFRAME (D1, Vincent 2026-11-09: « partout pareil »): its window and its conditions'
    the timeframe's — Funding's unit its own; a condition kept on a retired window reads as not read, never at another
    period with its threshold."""
    tf = (scope or {}).get("tf") or "24h"
    out = dict(spec)
    if spec["metric"] != "funding" and METRICS[spec["metric"]]["windows"]:
        out["window"] = tf_window(spec["metric"], tf)
        if spec.get("window") in RETIRED and spec.get("filter"):
            out["filter_window"] = "retired"
    if spec.get("where"):
        out["where"] = [c if c["metric"] == "funding" or not METRICS[c["metric"]]["windows"]
                        else dict(c, window="retired" if c.get("window") in RETIRED else tf_window(c["metric"], tf))
                        for c in spec["where"]]
    return out


def crit_window(c: dict, tf: str = "24h") -> "str | None":
    """A global criterion's window: Funding's unit; else the timeframe chosen above (Vincent, 2026-11-09: « ce qui est
    mesuré, c'est en fonction du time frame qui est choisi »), an indicator's in candles."""
    if c["metric"] == "funding":
        #: ITS UNIT AS KEPT — a scope's criterion keeps it as « unit », a column's condition as « window » (lot 2, seventh
        #: review: a column of ideas judged « Funding %/h ≥ 0.01 » in APR)
        return c.get("unit") or c.get("window") or "%/yr"
    return tf_window(c["metric"], tf)


def admit(f: dict, scope: "dict | None", *, cats_read: bool = True) -> str:
    """A MARKET AGAINST THE SCOPE: « in », « failed » (a type or a criterion read and not held decides), « unknown » (none
    failed, one not read). A type is unknown when the market has none (`category_of`): a builder DEX's market Hyperliquid
    did not class, or whose categories were not read at this capture. CATEGORIES UNREAD (2026-11-21, the initial
    « Crypto » — before, no type was judged and a visitor's opening emptied): a market of Hyperliquid's first DEX is
    Crypto, the same rule as when the categories do not list it (`TYPES`), 179 of 179 first-DEX markets on 2026-11-21;
    `cats_read` kept for the callers."""
    unknown = False
    types = (scope or {}).get("types") or []
    if types:
        if not f.get("type"):
            unknown = True
        elif f["type"] not in types:
            return "failed"
    for c in (scope or {}).get("where") or ():
        w = crit_window(c, (scope or {}).get("tf") or "24h")
        x = as_shown(c["metric"], value(f, c["metric"], w, c.get("source")), w)
        if x is None:
            unknown = True
        elif not holds(x, c["op"], c["v"]):
            return "failed"
    return "unknown" if unknown else "in"


def ranked(table: dict, spec: dict, *, scope: "dict | None" = None, cats_read: bool = True) -> tuple:
    """`(rows, unknown)`: the markets « in » — the scope's first, then the column's —, ranked by the column's metric and
    window (its order), then by name; and, apart, the markets left undetermined — never shown, never counted."""
    rows, unknown = [], []
    spec = effective(spec, scope)
    for coin, f in table.items():
        at = admit(f, scope, cats_read=cats_read)
        if at == "failed":
            continue
        st = status(f, spec)
        if at == "unknown" and st == "in":
            st = "unknown"
        if st == "in":
            rows.append((coin, f))
        elif st == "unknown":
            unknown.append(coin)
    sign = -1 if spec.get("order", "highest") == "highest" else 1
    rows.sort(key=lambda x: (sign * value(x[1], spec["metric"], spec.get("window"), spec.get("source")), x[0]))
    return rows, sorted(unknown)


# -- the configuration, kept on the server ---------------------------------------------------------------------------

def _clean_cond(c, *, own: "str | None" = None) -> dict:
    metric = own or c.get("metric")
    if metric not in METRICS:
        raise ValueError(f"unknown metric {metric!r}")
    op = c.get("op")
    if op not in OPS:
        raise ValueError(f"unknown comparison {op!r}")
    v = [str(x).strip() for x in (c.get("v") or [])][: 2 if op == "between" else 1]
    if len(v) != (2 if op == "between" else 1) or any(number(x) is None for x in v):
        raise ValueError("a value is not a number")
    out = {"op": op, "v": v}
    if own is None:
        out["metric"] = metric
        w = c.get("window")
        if METRICS[metric]["windows"]:
            #: A RETIRED WINDOW KEPT AS IT IS (D1): never replaced by another period under the same threshold
            out["window"] = w if w in METRICS[metric]["windows"] or w in RETIRED else default_window(metric)
    return out


def clean(doc) -> dict:
    """The configuration as kept: the columns (`clean_columns`) and the scope (`clean_scope`)."""
    return dict(clean_columns(doc), scope=clean_scope((doc or {}).get("scope")))


def clean_scope(sc) -> dict:
    """THE SCOPE AS KEPT: a timeframe of `TIMEFRAMES`; the asset types, Hyperliquid's, each once, in its order; at most
    `MAX_SCOPE` criteria, each a known metric, a comparison and its numbers, its period for a metric that has windows
    (any of `TIMEFRAMES`, 24h by default), its unit for Funding. Anything else is refused."""
    if sc is None:
        sc = {}
    if not isinstance(sc, dict):
        raise ValueError("a scope is a mapping")
    tf = sc.get("tf") or "24h"
    if tf not in TIMEFRAMES:
        raise ValueError(f"unknown timeframe {tf!r}")
    types = sc.get("types") or []
    if not isinstance(types, list) or any(t not in TYPES[1:] for t in types):
        raise ValueError("unknown asset type")
    where = sc.get("where") or []
    if not isinstance(where, list) or len(where) > MAX_SCOPE:
        raise ValueError(f"at most {MAX_SCOPE} filters")
    out = []
    for c in where:
        if not isinstance(c, dict) or c.get("metric") not in METRICS:
            raise ValueError("a filter without a known metric")
        m = c["metric"]
        x = {"metric": m, **_clean_cond({"op": c.get("op"), "v": c.get("v")}, own=m)}
        if m == "funding":
            if (c.get("unit") or "%/yr") not in FUNDING_HOURS:
                raise ValueError("unknown unit")
            x["unit"] = c.get("unit") or "%/yr"
        #: NO PERIOD OF ITS OWN: the timeframe's (a former page's `win` is dropped)
        out.append(x)
    return {"tf": tf, "types": [t for t in TYPES[1:] if t in types], "where": out}


def clean_columns(doc) -> dict:
    """The columns as kept: each a known metric, a window it has, an order, an optional filter on its own metric, its
    conditions (at most four, AND) and its name — a name only with a condition (Vincent, 2026-11-02: a name only for a
    combined column); and the column the phone shows. Anything else is refused."""
    cols = (doc or {}).get("columns")
    if not isinstance(cols, list) or not 1 <= len(cols) <= MAX_COLUMNS:
        raise ValueError(f"between 1 and {MAX_COLUMNS} columns")
    out = []
    for c in cols:
        if is_ideas(c):
            out.append(_clean_ideas(c))
            continue
        if not isinstance(c, dict) or c.get("metric") not in METRICS:
            raise ValueError("a column without a known metric")
        m = c["metric"]
        col = {"metric": m, "order": "lowest" if c.get("order") == "lowest" else "highest"}
        wins = METRICS[m]["windows"]
        if wins:
            #: A RETIRED WINDOW KEPT (D1): its filter never judged at another period with its threshold
            col["window"] = c.get("window") if c.get("window") in wins or c.get("window") in RETIRED else default_window(m)
        #: A COLUMN'S ASSET TYPE (« Asset type » among its conditions, any metric; formerly Open interest $'s)
        if c.get("type") in TYPES[1:]:
            col["type"] = c["type"]
        elif m == "oi":
            col["type"] = "All"
        src = c.get("source")
        if src and src != METRICS[m]["source"]:
            if src not in METRICS[m]["sources"]:
                raise ValueError(f"{METRICS[m]['name']} is not read on {src}")
            col["source"] = src
        if c.get("filter"):
            col["filter"] = _clean_cond(c["filter"], own=m)
        where = [_clean_cond(x) for x in (c.get("where") or [])]
        if len(where) > MAX_CONDITIONS:
            raise ValueError(f"at most {MAX_CONDITIONS} conditions")
        if where:
            col["where"] = where
        #: ANY COLUMN NAMED (Vincent's test, 2026-11-03: « on ne peut pas renommer cette colonne »), combined or not
        name = " ".join(str(c.get("name") or "").split())[:MAX_NAME]
        if name:
            col["name"] = name
        #: A READING'S COLUMN keeps its reading while it is that reading — its metric, its order, its conditions —: its
        #: measures said under its name (§4.1); changed, it is a column like any other
        r = c.get("reading")
        if r in _readings.FORMER and _same_reading(col, r, _readings.column(r)):
            #: A NAMED SETUP SAVED UNCHANGED opens as the answer that says it — its title the answer's only when the
            #: user kept the setup's name; a name of their own stays (lot 2, fifth review)
            own, saved = col.get("name"), col
            col = clean_columns({"columns": [_rc(_readings.FORMER[r])]})["columns"][0]
            if own and own != r:
                col["name"] = own
            #: ITS PERIOD AND ITS ORDER KEPT (Codex on a053415b: « Long build-up » saved on 7d, lowest, came back 24h,
            #: highest) — the user's settings, never reset by the migration
            for k in ("window", "order"):
                if saved.get(k) is not None:
                    col[k] = saved[k]
        elif r in _readings.ANSWERS and _same_reading(col, r, _readings.answer_column(r)):
            col["reading"] = r
        elif (r in _readings.FORMER or r in _readings.ANSWERS) and col.get("name") == r:
            #: CHANGED SINCE, it is a plain column: the setup's or the answer's name, which no longer says it (Data says
            #: « Heavy volume » from 2×, never from 3×), gives way to its rule — ≤ 32 characters — or its metric's
            #: (lot 2, fifth and sixth reviews)
            rule = rule_text(col)
            if rule and len(rule) <= MAX_NAME:
                col["name"] = rule
            else:
                del col["name"]
        out.append(col)
    phone = (doc or {}).get("phone", 0)
    return {"columns": out, "phone": phone if isinstance(phone, int) and 0 <= phone < len(out) else 0}


def _same_reading(col: dict, name: str, want: dict) -> bool:
    """Is the column still the reading: its metric and its conditions — THE ORDER IS NOT PART OF IT (lot 2, sixth
    review: sorting an answer's column kept it that answer)."""
    cond = lambda xs: [(x["metric"], x["op"], list(x["v"])) for x in xs]          # noqa: E731
    return col["metric"] == want["metric"] and not col.get("filter") \
        and cond(col.get("where") or []) == cond(want["where"]) and col.get("type", "All") == "All"


def _clean_ideas(c: dict) -> dict:
    """A COLUMN OF IDEAS AS KEPT (§4.2): every active strategy's or the strategies named (ids), newest or oldest first,
    its conditions (« Combined with », AND) and its name."""
    st = c.get("strategies", ALL)
    if st != ALL and not (isinstance(st, list) and st and len(st) <= MAX_COLUMNS
                          and all(isinstance(x, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", x) for x in st)):
        raise ValueError("a column of ideas names its strategies")
    col = {"kind": IDEAS, "strategies": ALL if st == ALL else list(dict.fromkeys(st)),
           "order": "oldest" if c.get("order") == "oldest" else "newest"}
    where = [_clean_cond(x) for x in (c.get("where") or [])]
    if len(where) > MAX_CONDITIONS:
        raise ValueError(f"at most {MAX_CONDITIONS} conditions")
    if where:
        col["where"] = where
    name = " ".join(str(c.get("name") or "").split())[:MAX_NAME]
    if name:
        col["name"] = name
    return col


#: THE PROPOSED VIEWS AS A COLUMN IS KEPT: each column's window its metric's default, a condition's its metric's
PROPOSED = {k: tuple(clean_columns({"columns": list(v)})["columns"]) for k, v in _PROPOSED.items()}


def default() -> dict:
    """A PROFILE THAT KEPT NOTHING, A VISITOR INCLUDED: Overview (Vincent, 2026-11-21: Explore one gesture away; formerly
    Explore, Trade Ideas mandate §4.1), « My columns » empty (`mine` False; `columns` the former default set, kept for the
    callers that read one), the initial filter. A profile that kept columns or a view opens on them (`load`)."""
    return {"columns": [dict(c) for c in DEFAULT], "phone": 0, "mine": False, "view": "overview", "custom": {},
            "scope": json.loads(json.dumps(INITIAL_SCOPE))}


def clean_views(doc) -> dict:
    """THE VIEWS AS KEPT: the active one, one of `VIEWS`; the proposed views the user changed, each its columns as a
    column is kept (`clean_columns`). Anything else is refused."""
    if not isinstance(doc, dict) or doc.get("view") not in VIEW_IDS:
        raise ValueError("unknown view")
    custom = doc.get("custom") or {}
    if not isinstance(custom, dict) or any(k not in PROPOSED for k in custom):
        raise ValueError("unknown view")
    return {"view": doc["view"], "custom": {k: {"columns": clean_columns(v)["columns"]} for k, v in custom.items()}}


def saved_columns(config: dict) -> list:
    """THE ACTIVE VIEW'S COLUMNS AS SAVED: « My columns » — none when nothing is kept —, a proposed view's as the user
    changed it, else as the product proposes it; a column of ideas kept among them."""
    view = (config or {}).get("view") or "mine"
    if view == "mine":
        return [dict(c) for c in config["columns"]] if config.get("mine", True) else []
    got = (config.get("custom") or {}).get(view)
    return [dict(c) for c in (got["columns"] if got else PROPOSED[view])]


def view_columns(config: dict) -> list:
    """THE ACTIVE VIEW'S COLUMNS, each at its saved place — a kept `?from=<n>` names the column it named (Strategies
    mandate §6) —; a column of ideas set aside, the view's first other column read at its place, never drawn by Markets
    (`board`); a view of ideas alone, none."""
    cols = saved_columns(config)
    first = next((c for c in cols if not is_ideas(c)), None)
    return [] if first is None else [dict(first) if is_ideas(c) else c for c in cols]


def view_phone(config: dict) -> int:
    """The column a phone shows first: « My columns »' kept one, a proposed view's first."""
    n = len(view_columns(config))
    p = config.get("phone", 0) if (config.get("view") or "mine") == "mine" else 0
    return p if isinstance(p, int) and 0 <= p < n else 0


def _kept(root) -> "dict | None":
    from openinterests.account import profile
    try:
        m = (profile._doc(root) or {}).get("markets")
    except (ValueError, TypeError, AttributeError, OSError):
        return None
    return m if isinstance(m, dict) else None


def load(root) -> dict:
    """The user's columns and scope as kept in `profile.json`, each with its version (`v`, `scope_v`) when one is
    kept; the product's default where nothing is kept or what is kept no longer reads — each part on its own."""
    out, m = default(), _kept(root)
    if m is None:
        return out
    try:
        out.update(clean_columns(m))
        #: COLUMNS KEPT: they are « My columns », byte for byte, and the view that opens (§1.5)
        out.update(mine=True, view="mine")
        if m.get("set_at_ms") is not None:
            out["v"] = m["set_at_ms"]
    except (ValueError, TypeError, AttributeError):
        pass
    #: A FILTER EVER KEPT IS NEVER TOUCHED (§0quater.4): the initial one only where none was ever saved
    if m.get("scope_set_at_ms") is not None:
        out["scope"] = {"tf": "24h", "types": [], "where": []}
    try:
        if m.get("scope_set_at_ms") is not None or m.get("scope") is not None:
            out["scope"] = clean_scope(m.get("scope"))
        if m.get("scope_set_at_ms") is not None:
            out["scope_v"] = m["scope_set_at_ms"]
    except (ValueError, TypeError, AttributeError):
        pass
    try:
        if m.get("views") is not None:
            out.update(clean_views(m["views"]))
        if m.get("views_set_at_ms") is not None:
            out["views_v"] = m["views_set_at_ms"]
    except (ValueError, TypeError, AttributeError):
        pass
    return out


def _write(root, change, *, version_key: str, base) -> dict:
    """ONE SAVE AT A TIME (verification-contradictoire): the desk serves requests in threads — two saves reading the
    same version at once would both pass the check, the second erasing the first; `profile.json`'s one lock
    (Portfolio mandate §1.5), the capital's, the risk's and Notifications' writes held off too."""
    from openinterests.account import profile
    with profile.locked(root):
        return _write_locked(root, change, version_key=version_key, base=base)


def _write_locked(root, change, *, version_key: str, base) -> dict:
    """One part of `profile.json`'s `markets` written, the rest kept: refused (`Stale`) when the version it was built
    on (`base`) is not the one kept — another page or device changed it since (independent review of v1); a kept block
    that no longer reads is set aside (`markets_unreadable`), never overwritten silently."""
    from pathlib import Path
    from openinterests.account import profile
    whole = profile._doc(root) or {}
    m = whole.get("markets") if isinstance(whole.get("markets"), dict) else None
    kept = (m or {}).get(version_key)
    if kept is not None and base != kept:
        raise Stale("changed elsewhere")
    new, block = dict(whole), {}
    if m is not None:
        #: EACH PART KEPT AS IT IS, ONE ABSENT NEVER « UNREADABLE » (a profile that kept views before any column)
        for keys, check in ((("columns", "phone", "set_at_ms"), clean_columns), (("scope", "scope_set_at_ms"),
                            lambda x: clean_scope(x.get("scope"))), (("views", "views_set_at_ms"),
                                                                     lambda x: clean_views(x.get("views")))):
            if keys[0] not in m:
                continue
            try:
                check(m)
                block.update({k: m[k] for k in keys if k in m})
            except (ValueError, TypeError, AttributeError):
                new["markets_unreadable"] = m
    #: A VERSION ALWAYS NEWER than the one kept, two saves in the same millisecond included
    change = dict(change, **{version_key: max(int(change[version_key]), int(kept or 0) + 1)})
    new["markets"] = {**block, **change}
    profile._atomic(profile.profile_path(root), new)
    return load(root)


def migrate(doc: dict) -> tuple:
    """THE COLUMNS TO THE ONE TIMEFRAME (D1, lot L3): `(columns, report)`. A column's or a condition's threshold set on
    another period than the timeframe's (24h, the default) is removed and said — never carried over to another period;
    a column's own period becomes the timeframe's, said too; Open interest $'s type stays, as its « Asset type »
    condition. Pure: `scripts/machine/markets_migrate.py` reads it dry first, then writes it with its version."""
    tf = ((doc or {}).get("scope") or {}).get("tf") or "24h"
    cols, said = [], []
    for c in (doc or {}).get("columns") or []:
        c, m = dict(c), c["metric"]
        name = c.get("name") or METRICS[m]["name"]
        at = tf_window(m, tf)
        if at is not None and c.get("window") != at:
            if c.get("filter"):
                said.append(f"{name}: filter {OPS[c['filter']['op']].lower()} {' – '.join(c['filter']['v'])} "
                            f"on {c.get('window')} removed")
                del c["filter"]
            said.append(f"{name}: {c.get('window')} → {at}, the timeframe's")
            c["window"] = at
        #: A COLUMN'S ASSET TYPE SAID (independent review of L3): no longer in its header, now among its conditions
        if c.get("type") in TYPES[1:]:
            said.append(f"{name}: asset type {c['type']} kept, now among its conditions")
        kept = []
        for w in c.get("where") or []:
            wat = tf_window(w["metric"], tf)
            if wat is not None and w.get("window") != wat:
                said.append(f"{name}: condition {METRICS[w['metric']]['name']} {OPS[w['op']].lower()} {' – '.join(w['v'])} "
                            f"on {w.get('window')} removed")
                continue
            kept.append(w)
        if kept:
            c["where"] = kept
        else:
            c.pop("where", None)
        cols.append(c)
    return {"columns": cols, "phone": (doc or {}).get("phone", 0)}, said


def save(root, doc, *, at_ms: int) -> dict:
    """Keep the columns in `profile.json`, beside the scope and the other settings, nowhere else; refused unread, or
    built on an older version (`doc["v"]`). A save naming views (`custom`) keeps them instead (`save_views`): one route,
    the desk's, unchanged."""
    if isinstance(doc, dict) and "custom" in doc:
        return save_views(root, doc, at_ms=at_ms)
    if isinstance(doc, dict) and "view" in doc and "columns" not in doc:
        return save_view(root, doc["view"])
    got = clean_columns(doc)
    return _write(root, dict(got, set_at_ms=int(at_ms)), version_key="set_at_ms", base=(doc or {}).get("v"))


def save_views(root, doc, *, at_ms: int) -> dict:
    """Keep the active view and the proposed views changed, beside the columns, never touching them; refused unread, or
    built on an older version (`doc["views_v"]`) — two devices never overwrite each other."""
    got = clean_views(doc)
    return _write(root, {"views": got, "views_set_at_ms": int(at_ms)}, version_key="views_set_at_ms",
                  base=doc.get("views_v"))


def save_view(root, view) -> dict:
    """THE VIEW CHOSEN, NAVIGATION (independent review before UX-M2): kept for the next opening, the last chosen on any
    device winning — never refused as older, never bumping the version of the proposed views changed, never touching
    them nor « My columns »; an open page keeps the view it shows (`SCRIPT`, `adopt`)."""
    if view not in VIEW_IDS:
        raise ValueError("unknown view")
    from pathlib import Path
    from openinterests.account import profile
    with profile.locked(root):
        whole = profile._doc(root) or {}
        m = whole.get("markets") if isinstance(whole.get("markets"), dict) else {}
        try:
            got = clean_views(m["views"]) if m.get("views") is not None else {"custom": {}}
        except (ValueError, TypeError, AttributeError):
            got = {"custom": {}}
        new = dict(whole, markets=dict(m, views=dict(got, view=view)))
        profile._atomic(profile.profile_path(root), new)
    return load(root)


def save_scope(root, sc, *, at_ms: int) -> dict:
    """Keep the scope in `profile.json`, beside the columns; refused unread, or built on an older version (`sc["v"]`)."""
    got = clean_scope({k: v for k, v in (sc or {}).items() if k != "v"} if isinstance(sc, dict) else sc)
    return _write(root, {"scope": got, "scope_set_at_ms": int(at_ms)}, version_key="scope_set_at_ms",
                  base=(sc or {}).get("v") if isinstance(sc, dict) else None)


# -- the page ------------------------------------------------------------------------------------------------------

def clock(ms_left: int) -> str:
    """« 2:41 »: minutes and seconds left, never negative."""
    sec = max(0, ms_left) // 1000
    return f"{sec // 60}:{sec % 60:02d}"


def pct(x, places="0.1") -> str:
    """« 7.8% », « −13.1% »: the minus spelled, no space before % (Vincent, 2026-11-02)."""
    q = D(str(x)).quantize(D(places))
    return ("−" if q < 0 else "") + f"{abs(q)}%"


def value_text(metric: str, x, window: "str | None" = None) -> str:
    if metric == "volume_x":
        #: « 1.4× », « 434× »: a ratio, one decimal under 100
        q = D(str(x)).quantize(D("0.1") if abs(x) < 100 else D("1"))
        return f"{q}×"
    if metric in ("oi", "volume", "volume_usd", "volume_spot"):
        return ui.money_short(x)
    if metric in ("spot_cvd", "cvd_perps"):
        return ("+" if x > 0 else "−" if x < 0 else "") + ui.money_short(abs(x))
    if metric in ("rsi", "adx"):
        return f"{D(str(x)).quantize(D('0.1'))}"
    if metric == "funding" and window in RATE_UNITS:
        q = as_shown(metric, x, window)
        return f'{"−" if q < 0 else ""}{abs(q)}%'
    #: A VALUE TOO SMALL FOR ONE DECIMAL KEEPS ITS SIGN (independent review: « OI 0.0% » under « Open interest % > 0 »):
    #: two decimals; ROUNDED TO 0.00 %, NO DIRECTION (lot 2, sixth review): « 0.00% », as the thresholds judge it
    q = D(str(x)).quantize(D("0.1"))
    small = q == 0 and x != 0
    if small:
        q = D(str(x)).quantize(D("0.01"))
        if q == 0:
            return "0.00%"
    said = f"{abs(q)}%"
    if metric in ("spot_cvd_pct", "cvd_perps_pct"):
        return ("+" if x > 0 else "−" if x < 0 else "") + said if small else ("+" if x > 0 else "") + pct(x)
    if metric in ("funding", "volatility"):
        return pct(x)
    #: SIGNED, NEVER AN ARROW (Vincent, 2026-11-14: « les variations signées partout (« −3.2% », « +3.2% »), plutôt que
    #: les flèches »): « −3.2% », « +0.04% », « 0.0% » — the product's own signed percent, `q` already at its places
    return ui.signed_pct(q, "0.01" if small else "0.1")


#: THE BIG FIGURE SAYS WHAT IT MEASURES WHERE A % COULD BE READ AS THE PRICE (Vincent, 2026-11-21, overall review point
#: 2: « l'unité figure dans chaque gros chiffre »; Explore's green « +25.5% » was the spot buyers' share): the measure's
#: short word before it, as under a combined column (« OI +38.7% »); Price % the one bare %, Funding its unit after it
FIGURE_WORD = {"oi_change": "OI", "volume_change": "Vol", "spot_volume_change": "Spot vol",
               "spot_cvd_pct": "Spot CVD", "cvd_perps_pct": "Perps CVD"}


def figure_text(metric: str, x, window: "str | None" = None) -> str:
    """A COLUMN'S BIG FIGURE: « OI +12.5% », « Spot CVD +25.5% », « 8.8%/yr », « +5.0% » for the price, « 258× »."""
    said = value_text(metric, x, window)
    if metric == "funding":
        return said + (window or "%/yr")[1:]
    return f"{FIGURE_WORD[metric]} {said}" if metric in FIGURE_WORD else said


def tone(metric: str, x) -> str:
    if metric in ("oi", "volume", "volume_usd", "volume_spot", "volume_x", *INDICATORS) or x is None or x == 0:
        return ""
    return " pos" if x > 0 else " neg"


def title(spec: dict) -> str:
    """A column's title: its name if it has one, else its metric's (§0quinquies.3); a column of ideas « Trade Ideas »."""
    if is_ideas(spec):
        return spec.get("name") or TRADE_IDEAS
    return spec.get("name") or METRICS[spec["metric"]]["name"]


def window_word(spec: dict) -> "str | None":
    """What the header's drop-down says: Funding's unit alone — no timeframe in a header, the bar's (Vincent,
    2026-11-09) —; a named column's metric under its name, its value's meaning kept visible."""
    if is_ideas(spec) or spec.get("reading"):
        return None
    w = (spec.get("window") or "%/yr") if spec["metric"] == "funding" else None
    if spec.get("name"):
        return f'{METRICS[spec["metric"]]["name"]} · {w}' if w else METRICS[spec["metric"]]["name"]
    return w


#: A CONDITION'S SIGN, as the bar's chips write it
SYMBOL = {"above": ">", "below": "<", "at_least": "≥", "at_most": "≤"}
#: THE METRICS A PERIOD CHANGES THE SIZE OF: their threshold says its period (« Volume Spot $ 24h ≥ $1M », §1.5)
SUMS = ("volume_usd", "volume_spot", "spot_cvd", "cvd_perps")


def cond_text(c: dict) -> str:
    """A condition in clear: « Price % < 0 », « Volume Spot $ 24h ≥ $1M » — a sum's threshold with its period."""
    from . import markets_filters as mf
    m = c["metric"]
    amt = (lambda t: "0" if number(t) == 0 else mf.amount(m, t))
    said = (f"{amt(c['v'][0])}–{amt(c['v'][1])}" if c["op"] == "between" else f"{SYMBOL[c['op']]} {amt(c['v'][0])}")
    w = c.get("window") if m in SUMS and any(number(x) for x in c["v"]) else None
    if m == "funding":
        #: FUNDING'S UNIT SAID, as the filter bar says it (« Funding rate %/h ≥ 0.01% »; seventh review)
        return f"Funding rate {c.get('window') or c.get('unit') or '%/yr'} {said}"
    return f"{METRICS[m]['name']}{' ' + w if w else ''} {said}"


def rule_text(spec: dict) -> "str | None":
    """A COMBINED COLUMN'S RULE, under its title in place of its metric's description (§1.5): its asset type, its
    conditions in clear, its venue when not Hyperliquid; None for a column of one metric. A READING'S COLUMN, its measures
    (« Price ↓ · OI ↑ », Trade Ideas mandate §4.1); a column of ideas, its conditions alone."""
    if spec.get("reading"):
        return _readings.ANSWER_FACTS[spec["reading"]]
    if is_ideas(spec):
        return " · ".join(cond_text(c) for c in spec.get("where") or ()) or None
    parts = ([spec["type"]] if spec.get("type", "All") != "All" else []) + [cond_text(c) for c in spec.get("where") or ()]
    if not parts:
        return None
    src = spec.get("source") or METRICS[spec["metric"]]["source"]
    return " · ".join(parts + ([src] if src != "Hyperliquid" else []))


def second(f: dict, spec: dict) -> "str | None":
    """UNDER A COMBINED COLUMN'S VALUE, its first condition on another metric (« OI +38.7% », « Perps −$3.7M »)."""
    for c in spec.get("where") or ():
        if c["metric"] != spec["metric"]:
            x = value(f, c["metric"], c.get("window"))
            return None if x is None else f'{METRICS[c["metric"]]["short"]} {value_text(c["metric"], x, c.get("window"))}'
    return None


CHEV = '<svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5"></path></svg>'
FUNNEL = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16l-6 7.5V19l-4-2v-4.5z"></path></svg>'
DOWN = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M6 13l6 6 6-6"></path></svg>'
UP = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 19V5M6 11l6-6 6 6"></path></svg>'


def tag(words: str) -> str:
    """A MARKET'S STATE AS A TAG beside its name (« Long », « Short », « On the book »); a short's in red, an order's
    grey, as on Positions."""
    #: ONE PILL FOR A SIDE IN THE APP (Vincent, 2026-11-10: Markets' tag as Positions'): Positions' own
    words = ui.said(words)
    cls = {"Short": "pill side short"}.get(words, "pill side")
    return f'<span class="{cls}">{h(words)}</span>' if words else ""


def row(coin: str, f: dict, *, spec: dict, state: str = "", href: "str | None" = None, oi_total=None,
        here: bool = False, net: str = "main") -> str:
    """A COLUMN'S ROW: logo; the name and its state's tag; the price under them, live; the column's value on the
    right, large, its level small under it — the open interest's share of every market for « Open interest $ »."""
    m = spec["metric"]
    v = value(f, m, spec.get("window"), spec.get("source"))
    under = ""
    other = spec.get("source") and spec["source"] != METRICS[m]["source"]
    if spec.get("where"):
        under = second(f, spec) or ""
    elif other:
        pass                                            # another source's level is not read: none said under it
    elif m in LEVEL and f.get(LEVEL[m]) is not None:
        under = level_text(m, f[LEVEL[m]], spec.get("window"))
    elif m == "oi" and oi_total:
        under = pct(v / oi_total * 100)
    tag_ = "a" if href else "div"
    #: ON ANOTHER NETWORK THAN THE CAPTURE'S (the asset page's left pane, Testnet): its price blurred until the live one,
    #: never the capture's (review 44, D1)
    px = (f'<div class="sub cp" data-px>{h(ui.price_text(f["mark"]))}</div>' if net == "main"
          else '<div class="sub cp oi-sk" data-px aria-busy="true"></div>')
    return (f'<{tag_} class="row cr{" here" if here else ""}"{f" href={chr(34)}{h(href)}{chr(34)}" if href else ""}'
            f' data-net="{h(net)}" data-coin="{h(coin)}">{ui.logo(coin)}<div class="mid"><div class="name">{ui.name(coin)}'
            f'{tag(state)}</div>{px}</div>'
            f'<div class="end"><div class="px cv{tone(m, as_shown(m, v, spec.get("window")))}">'
            f'{h(figure_text(m, v, spec.get("window")))}</div>'
            + (f'<div class="sub lv">{h(under)}</div>' if under else "") + f'</div></{tag_}>')


def ideas_of(ideas, spec: dict, table: dict, *, scope: "dict | None", strategies, untraded=frozenset(),
             cats_read: bool = True) -> tuple:
    """A COLUMN OF IDEAS' ROWS (§4.2): `(shown, hidden by filters, not traded here)` — the live ideas of its active
    strategies, a market the order's network does not trade counted apart (§5.4), the others through the bar's filters
    and its own conditions; the newest first, or the oldest. Several ideas on a market are several rows."""
    active = [x["id"] for x in strategies or ()]
    ids = active if spec.get("strategies", ALL) == ALL else [x for x in spec["strategies"] if x in active]
    pool = [i for i in ideas or () if i["strategy"] in ids]
    off = [i for i in pool if i["coin"] in untraded]
    shown, hidden = [], 0
    for i in pool:
        if i["coin"] in untraded:
            continue
        f = table.get(i["coin"])
        ok = f is not None and admit(f, scope, cats_read=cats_read) == "in" and all(
            (x := as_shown(c["metric"], value(f, c["metric"], cw := crit_window(c, (scope or {}).get("tf") or "24h")), cw))
            is not None
            and holds(x, c["op"], c["v"]) for c in spec.get("where") or ())
        if ok:
            shown.append(i)
        else:
            hidden += 1
    shown.sort(key=lambda i: i["coin"])
    shown.sort(key=lambda i: int(i["close_ms"]), reverse=spec.get("order") != "oldest")
    return shown, hidden, len(off)


def nth(index: int, of: int) -> str:
    """ON A PHONE, THE COLUMN'S TITLE IS THE COLUMNS' SWITCHER (Trade Ideas mandate §4.1): « 1/4 » beside it."""
    return f'<span class="nth">{index + 1}/{of}</span>' if of > 1 else ""


def ideas_column(ideas, table: dict, spec: dict, *, strategies, states: dict, index: int = 0, phone: bool = False,
                 scope: "dict | None" = None, untraded=frozenset(), cats_read: bool = True, here: "str | None" = None,
                 of: int = 0) -> str:
    """ONE COLUMN OF IDEAS (§4.2, the maquettes' parcours 1): its title and menu, what feeds it, its order; each row the
    market, its price, its side — Long green, Short red — and, in « Trade Ideas », its strategy; its foot the count, the
    ideas the filters hide, those the order's network does not trade. Without an active strategy, « No active strategy »
    and one gesture, « Choose strategies »; a strategy switched off, « Inactive »."""
    names = {x["id"]: x for x in strategies or ()}
    every = spec.get("strategies", ALL) == ALL
    mine = None if every else next((names[x] for x in spec["strategies"] if x in names), None)
    shown, hidden, off = ideas_of(ideas, spec, table, scope=scope, strategies=strategies, untraded=untraded,
                                  cats_read=cats_read)
    order = spec.get("order", "newest")
    if every:
        n = len(names)
        desc = f"From {n} active strateg{'y' if n == 1 else 'ies'}" if n else "No active strategy"
    else:
        desc = mine["sub"] if mine else "Inactive"
    rule = rule_text(spec)
    head = (f'<div class="chd"><button type="button" class="ctitle" data-act="menu"><span class="ctn">{h(title(spec))}'
            f'</span>{CHEV}{nth(index, of)}</button><span class="grow"></span>'
            f'<button type="button" class="cbtn srt" data-act="order" aria-label="{"Newest" if order == "newest" else "Oldest"} first">'
            f'{DOWN if order == "newest" else UP}</button></div>'
            f'<div class="cdsc">{h(desc + (" · " + rule if rule else ""))}</div>')
    rows = ""
    for i in shown:
        f, long = table[i["coin"]], i["direction"] == "long"
        href = ui.asset_href(i["coin"], index) + f"&idea={i['id']}"
        under = f'<div class="sub lv">{h(i["name"])}</div>' if every else ""
        rows += (f'<a class="row cr{" here" if i["coin"] == here else ""}" href="{h(href)}" data-net="main" '
                 f'data-coin="{h(i["coin"])}" data-idea="{h(i["id"])}">{ui.logo(i["coin"])}<div class="mid"><div class="name">'
                 f'{ui.name(i["coin"])}{tag(states.get(i["coin"], ""))}</div>'
                 f'<div class="sub cp" data-px>{h(ui.price_text(f["mark"]))}</div></div>'
                 f'<div class="end"><div class="px cv {"pos" if long else "neg"}">{"Long" if long else "Short"}</div>'
                 f'{under}</div></a>')
    if not names and every:
        rows = (f'<div class="cempty"><b>No ideas</b><a class="btn" href="{PLAYBOOK}">Choose strategies</a></div>')
    elif not rows:
        #: WHEN THE NEXT ONES CAN COME (review of the journeys, 2026-11-12: « No ideas » said nothing of what follows):
        #: the next 4H close — every unit's close is one (Daily's at 00:00 UTC) —, in the device's time
        import time as _t
        nxt = (int(_t.time() * 1000) // (4 * 3_600_000) + 1) * 4 * 3_600_000
        rows = f'<div class="cempty"><b>No ideas</b><span class="sub">Next close {ui.at(nxt)}</span></div>'
    n = len(shown)
    foot = (f"{n} idea{'s' if n != 1 else ''}" + (f" · {hidden} hidden by filters" if hidden else "")
            + (f" · {off} not traded on Testnet" if off else ""))
    #: « 0 ideas » UNDER « No ideas » SAYS IT TWICE (review of the journeys): the foot only when it adds something
    foot_html = f'<div class="rfoot">{h(foot)}</div>' if n or hidden or off else ""
    return f'<section class="rd ideas{" ph" if phone else ""}" data-col="{index}">{head}{rows}{foot_html}</section>'


#: ONE ASSET ON EVERY COLUMN (Vincent, 2026-11-21): the field beside the bar, read by the columns' script (`named`)
ASSET_FIELD = ('<label class="gq"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/>'
               '<path d="M16 16l4.5 4.5"/></svg><input id="oiq" type="search" placeholder="Asset" autocomplete="off" '
               'spellcheck="false" aria-label="Show one asset in every column"></label>')


def column(table: dict, spec: dict, *, states: dict, hrefs: dict, index: int = 0, phone: bool = False,
           here: "str | None" = None, net: str = "main", off=frozenset(), scope: "dict | None" = None,
           cats_read: bool = True, of: int = 0, at: "int | None" = None) -> str:
    """ONE COLUMN (`at`: its place among the `of` drawn, its index by default): its header — its title and menu, its
    window or unit, its filter (outlined when it filters), its order — then its first `TOP` rows and its foot
    (« 24 markets · Hyperliquid », « 50 of 230 · Hyperliquid »). A named column keeps its title's line whole, its
    drop-down under it."""
    rows, unknown = ranked(table, spec, scope=scope, cats_read=cats_read)
    shown = effective(spec, scope)
    oi_total = sum((f["oi"] for f in table.values() if f.get("oi") is not None), D(0))
    order = spec.get("order", "highest")
    w = window_word(spec)
    dd = ((f'<button type="button" class="dd" data-act="window">{h(w)}{CHEV}</button>' if spec["metric"] == "funding"
           else f'<span class="cmeta">{h(w)}</span>') if w else "")
    named = bool(spec.get("name"))
    #: A NAMED COLUMN WHOSE RULE ALREADY SAYS ITS METRIC (« CVD Spot % > 0 · … »): no second line repeating it — one thing,
    #: one place —; otherwise the metric stays under the name, and Funding's unit always
    if named and spec["metric"] != "funding" and METRICS[spec["metric"]]["name"] in (rule_text(shown) or ""):
        dd = ""
    head = (f'<div class="chd{" named" if named else ""}"><button type="button" class="ctitle" data-act="menu">'
            f'<span class="ctn">{h(title(spec))}</span>{CHEV}{nth(index if at is None else at, of)}</button>'
            + ("" if named else dd)
            + '<span class="grow"></span>'
            f'<button type="button" class="cbtn{" on" if spec.get("filter") else ""}" data-act="filter" aria-label="Filter">'
            f'{FUNNEL}</button>'
            f'<button type="button" class="cbtn srt" data-act="order" aria-label="{"Highest" if order == "highest" else "Lowest"} first">'
            f'{DOWN if order == "highest" else UP}</button></div>' + (f'<div class="chd2">{dd}</div>' if named and dd else "")
            #: ITS METRIC SAID UNDER IT (Portfolio mandate rev. 3 §1.7): the description it was chosen by; A COMBINED
            #: COLUMN'S RULE in its place (metrics mandate §1.5)
            + (f'<div class="cdsc rule">{h(rule_text(shown))}</div>' if rule_text(shown)
               else f'<div class="cdsc">{h(METRICS[spec["metric"]]["desc"])}</div>'))
    #: EVERY ROW OPENS ITS ASSET'S PAGE, this column its left pane (§0quinquies.7); a strategy's trade, its own page
    body = "".join(row(c, f, spec=shown, state=states.get(c, ""), href=hrefs.get(c) or ui.asset_href(c, index),
                       oi_total=oi_total, here=c == here, net="main" if c in off else net) for c, f in rows[:TOP])
    n = len(rows)
    unread = not_read(table, spec, unknown)
    foot = (f"{TOP} of {n}" if n > TOP else f"{n} market{'s' if n != 1 else ''}") \
        + (f" · {unread} not read" if unread else "") + f" · {spec.get('source') or METRICS[spec['metric']]['source']}"
    return (f'<section class="rd{" ph" if phone else ""}" data-col="{index}">{head}{body}'
            f'<div class="rfoot">{h(foot)}</div></section>')


def _spot_market(coin: str) -> bool:
    """A Binance spot market for the coin (the spot CVD's venue), as the asset page reads it."""
    from openinterests.market.spot import lists
    return bool(lists.source(coin, "binance-spot"))


def not_read(table: dict, spec: dict, unknown) -> int:
    """AN ANSWER'S COLUMN SAYS THE MARKETS IT COULD NOT READ (lot 2, fifth review): the markets whose inputs for that
    answer are unread — the 24h spot CVD the asset page reads in the browser among them —, where the question applies;
    never silently absent. 0 for any other column."""
    q = (_readings.ANSWERS.get(spec.get("reading") or "") or (None,))[0]
    if q is None:
        return 0
    return sum(1 for c in unknown if q != "pressure" or _readings.has_pressure(table[c], _spot_market(c)))


def landing(cols: list, kept: int, filled) -> int:
    """THE COLUMN A PHONE OPENS ON WITHOUT A CHOICE MADE (D3, Vincent, 2026-11-13; Strategies mandate §6: « retombe sur
    sa règle générale »): `kept` when it has rows; else the first column with rows; else `kept` — never a column of
    ideas set aside, the first drawn in its stead. `filled(spec)` says a column has rows."""
    drawn = [i for i, s in enumerate(cols) if not is_ideas(s)]
    if not drawn or (kept in drawn and filled(cols[kept])):
        return kept
    return next((i for i in drawn if filled(cols[i])), kept if kept in drawn else drawn[0])


def board(capture, *, bases=None, states=None, hrefs=None, config=None, now_ms: "int | None" = None,
          extra=None, ideas=None, strategies=None, untraded=frozenset(), common: bool = False) -> str:
    """MARKETS' BODY: the search, the capture's instant and the next one, then the columns side by side — as many
    as the width holds on a desktop, the phone's column alone on a phone. Nothing captured yet: the placeholder,
    never a word. `common` (plan A3, lot 2): the bar, the view's name and the columns blurred and inert until the
    account's part redraws them at its setting (`ui.LIVE_JS`)."""
    wait = ' oi-part" aria-busy="true" inert="' if common else ""
    config = config or default()
    t = (capture or {}).get("t_ms")
    #: « Updated 23:55 · next in 2:41 » (the mock-ups): the capture's instant, Paris, and the next capture's countdown
    nxt = t + CAPTURE_MS if t else None
    when = (f'<span class="cap">Updated {ui.paris(t)} · next in <span id="nextcap" data-at="{nxt}">'
            f'{h(clock(nxt - now_ms) if now_ms is not None else "")}</span></span>' if t else ui.skeleton("span", cls="cap"))
    stale = is_stale(capture, now_ms)
    if stale:
        #: THE VALIDATED MAQUETTE (s16, s16b): the line in amber, « Data delayed » in the body
        when = when.replace('<span class="cap">', '<span class="cap late">', 1)
    #: THE GLOBAL FILTERS ON THE LINE THE SEARCH HELD (maquettes v7, validated): the search is in the navigation bar
    from . import markets_filters
    head = (f'<div class="rhead gfh"><div class="gf{wait}" id="oifilters">'
            f'{markets_filters.bar(config.get("scope"), view=dict(VIEWS)[config.get("view") or "mine"])}</div>'
            f'{ASSET_FIELD}{when}</div>')
    table = facts(capture, bases, extra, now_ms=now_ms)
    cats = categories_read(capture)
    #: THE ACTIVE VIEW'S COLUMNS (§1.5): « My columns » or a proposed view, each at its saved place — a column of
    #: ideas kept is not drawn (Strategies mandate §6), the others keep their `data-col` and their `?from=<n>`
    shown_, ph = saved_columns(config), view_phone(config)
    drawn = [i for i, s in enumerate(shown_) if not is_ideas(s)]
    #: A PHONE LANDS ON ROWS (D3, Vincent, 2026-11-13): the column kept, unless it is empty — then the first column
    #: with rows; the page's script keeps a choice made and never moves on a refresh
    ph = landing(shown_, ph, lambda s: bool(ranked(table, s, scope=config.get("scope"), cats_read=cats)[0]))
    cols = "".join(column(table, shown_[i], states=states or {}, hrefs=hrefs or {}, index=i, phone=i == ph,
                          scope=config.get("scope"), cats_read=cats, of=len(drawn), at=k)
                   for k, i in enumerate(drawn))
    add = ('<div class="rd addcol"><button type="button" data-act="add">+ Column</button></div>'
           if len(shown_) < MAX_COLUMNS else "")
    said = empty_state(table, config.get("scope"), stale=stale, cats_read=cats)
    return (head + f'<div class="gempty{wait}" id="oiempty"{"" if said else " hidden"}>{said}</div>'
            + f'<div class="board{wait}">{cols}{add}</div>'
            + data(table, config, states=states or {}, hrefs=hrefs or {}, cats_read=cats, stale=stale, late_at=late_at(capture),
                   ideas=ideas, strategies=strategies, untraded=untraded, common=common)
            + f'<script>{markets_filters.SCRIPT}</script>')


def tabs(cols: list, active: int) -> str:
    """ON A PHONE, THE VIEW'S COLUMNS AS TABS (§1.5, A2 validated 2026-11-11): every column reached — the row scrolls,
    a name whole up to `MAX_NAME`, `MAX_COLUMNS` of them —, the active one opening its column's menu, « + Column » at
    the end; hidden on a desktop, where the columns stand side by side."""
    return ('<div class="ctabs" id="oitabs" role="tablist">'
            + "".join(f'<button type="button" role="tab" data-ct="{i}" class="{"on" if i == active else ""}" '
                      f'aria-selected="{"true" if i == active else "false"}">{h(title(s))}</button>'
                      for i, s in enumerate(cols))
            + ('<button type="button" class="ctadd" data-ct="add">+ Column</button>' if len(cols) < MAX_COLUMNS else "")
            + "</div>")


#: DATA LATE, SAID AS EVERY STATE THAT HOLDS THE USER BACK (Vincent, 2026-11-10: « l'espace de tag comme quand les
#: ordres sont en pause ou les stratégies sont en pause »): the grey pill of « New orders paused », never a card
DELAYED = '<div class="ppill"><i></i>Data delayed</div>'


def empty_state(table: dict, scope: "dict | None", *, stale: bool, cats_read: bool = True) -> str:
    """WHAT MARKETS SAYS WHEN IT SHOWS NOTHING (D4, cadrage §6, maquettes s15 – s16b): the capture late, or filters no
    market is read for — « Data delayed », never a message pushing to loosen a filter —; filters no market passes:
    « No market matches » and « Clear filters »; else nothing. The page's script says the same (`SCRIPT`, `empty`)."""
    scope = scope or {}
    on = bool(scope.get("types") or scope.get("where"))
    got = [admit(f, scope, cats_read=cats_read) for f in table.values()]
    n, failed = got.count("in"), got.count("failed")
    if stale or (on and not n and not failed):
        return DELAYED
    if on and not n:
        return '<b>No market matches</b><button type="button" data-clear="1">Clear filters</button>'
    return ""


def categories_read(capture) -> bool:
    """Were Hyperliquid's categories read at this capture? An empty list is not read (`capture.categories`)."""
    return bool((capture or {}).get("categories"))


#: THE COLUMNS' STYLE, the mock-ups' (UX-M1, validated): at 900 px and wider, Markets takes the whole width and shows
#: as many columns as it holds — three from 900 px, four from 1180 px, five from 1500 px —; under, the phone's column
CSS = """
.wrap:has(.page.wide){max-width:none}.page.wide{max-width:none}
.rhead{display:flex;align-items:center;gap:10px;margin:12px 16px 0}.rhead .cap{font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.board{display:grid;grid-template-columns:minmax(0,1fr);margin-top:6px}
.board>.rd{display:none}
@media(max-width:899px){.board>.rd.ph{display:block}}
.rd{min-width:0;position:relative}
.chd{display:flex;align-items:center;gap:4px;min-width:0;padding:10px 12px 10px 16px;border-bottom:1px solid var(--oi-line)}
.chd.named{border-bottom:0;padding-bottom:2px}.chd.named .ctitle{max-width:78%}
.chd2{display:flex;padding:0 12px 8px 14px;border-bottom:1px solid var(--oi-line)}
.ctitle{display:inline-flex;align-items:center;gap:6px;min-width:0;flex:1 1 auto;max-width:none;padding:0;border:0;background:none;
 color:var(--oi-text);font:600 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer;white-space:nowrap}
.ctn{overflow:hidden;text-overflow:ellipsis;min-width:0}
.cdsc{margin-top:-8px;padding:0 12px 9px 16px;border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-xs);color:var(--oi-sub);
 white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.chd:has(+.cdsc),.chd2:has(+.cdsc){border-bottom:0}
.chev{width:14px;height:14px;flex:none;stroke:var(--oi-sub);fill:none;stroke-width:2}
.chd .dd,.chd2 .dd{display:inline-flex;align-items:center;gap:2px;flex:none;margin-left:2px;padding:3px 4px 3px 7px;
 border:1px solid #2A2A30;border-radius:9px;background:var(--oi-raise);color:var(--oi-soft);font:500 var(--oi-fs-sm) 'IBM Plex Sans',system-ui,sans-serif;
 cursor:pointer}
.chd2 .dd{margin-left:0}
.cbtn{display:inline-flex;align-items:center;justify-content:center;flex:none;width:28px;height:28px;border-radius:10px;
 border:1px solid transparent;background:none;cursor:pointer}
.cbtn svg{width:19px;height:19px;stroke:var(--oi-soft);fill:none;stroke-width:1.8;stroke-linejoin:round}
.cbtn.on{border-color:var(--oi-up);background:rgba(74,222,128,.08)}.cbtn.on svg{stroke:var(--oi-up)}
.row.cr .sub,.row.cr .end{display:block}.row.cr .sub.cp{color:var(--oi-sub)}
.row.cr .px.cv{font-size:var(--oi-fs-lg);font-weight:600}.row.cr .sub.lv{text-align:right;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.row.cr .name .pill{white-space:nowrap}
.rfoot{padding:10px 16px 0;font-size:var(--oi-fs-sm);color:var(--oi-dim)}
.board>.rd.addcol{text-align:center;padding-top:14px}
.addcol button{min-height:44px;padding:0 16px;border-radius:12px;border:1px dashed #3A3A42;background:none;color:var(--oi-soft);
 font:500 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
@media(min-width:900px){
 .page.wide{padding:0 12px}
 .board{grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
 .board>.rd:nth-child(-n+3){display:block}
}
@media(min-width:1180px){.board{grid-template-columns:repeat(4,minmax(0,1fr))}.board>.rd:nth-child(4){display:block}}
@media(min-width:1500px){.board{grid-template-columns:repeat(5,minmax(0,1fr))}.board>.rd:nth-child(5){display:block}}
.cdsc.rule{white-space:normal}.chd.named+.cdsc{margin-top:0;padding-top:2px}
.ctabs{display:none}
.nth{display:none}.cempty{display:flex;flex-direction:column;align-items:flex-start;gap:10px;padding:18px 16px;color:var(--oi-sub)}
.cempty b{font-weight:600;color:var(--oi-text)}
@media(max-width:899px){.nth{display:inline;margin-left:2px;font-size:var(--oi-fs-xs);color:var(--oi-soft);font-weight:400}}
@media(max-width:899px){
 .ctabs{display:flex;gap:16px;overflow-x:auto;scrollbar-width:none;margin:10px 0 0;padding:0 16px;border-bottom:1px solid var(--oi-line)}
 .ctabs::-webkit-scrollbar{display:none}
 .ctabs button{flex:none;min-height:40px;padding:0;border:0;border-bottom:2px solid transparent;background:none;color:var(--oi-sub);
  font:500 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;white-space:nowrap;cursor:pointer}
 .ctabs button.on{color:var(--oi-text);border-bottom-color:var(--oi-up)}
 .ctabs .ctadd{color:var(--oi-soft)}
 .board{margin-top:0}
}
"""


#: THE PAGE'S SCRIPT (lot 5): it redraws the columns from the page's facts exactly as `column` writes them — the same
#: ranking, statuses and texts —, opens a column's menu, its window, its filter, its order, « + Column », and keeps the
#: configuration on the server (`/api/markets/columns`); refused, the menu stays open and says why
SCRIPT = r"""(function(){
var E=document.getElementById("oidata");if(!E)return;var D=JSON.parse(E.textContent),C=null,F=D.facts,M=D.metrics;
var B=document.querySelector(".board"),T=document.getElementById("oitabs"),CHEV='@CHEV@',FUN='@FUN@',DN='@DOWN@',UPA='@UP@',INFO='@INFO@';
//: THE VIEWS (metrics mandate §1.5): the setting as kept (`columns.load`) read into the page's — « My columns » (none
//: when nothing is kept), the active view, the proposed views changed, their versions — and the active view's columns
//: drawn; the tab a phone shows remembered per view on the device, once chosen (D3, 2026-11-13: « conserve-le »)
var TAB={};
function viewCols(o){if(o.view==="mine")return o.mine;var g=(o.custom||{})[o.view];return g?g.columns:D.proposed[o.view];}
function tabOf(o){var t=TAB[o.view];if(t==null){try{var x=localStorage.getItem("oiTab."+o.view);if(x!=null)t=+x;}catch(e){}}
  if(t==null||isNaN(t)||(o.columns[t]&&!real(o.columns[t])))return null;return t>=0&&t<o.columns.length?t:0;}
//: A PHONE LANDS ON ROWS (D3, Vincent, 2026-11-13), as `columns.landing`: without a choice made, the column kept unless
//: empty — then the first column with rows; never a column of ideas set aside. Decided once, on the page's opening:
//: a refresh never moves it
//: A COLUMN OF IDEAS KEPT IS SET ASIDE (Strategies mandate §6): kept in the setting as saved, never drawn on Markets —
//: the others keep their index —; on an asset's pane, the view's first other column stands at its place
function real(s){return s.kind!=="ideas";}
function first(){for(var k=0;k<C.columns.length;k++)if(real(C.columns[k]))return k;return -1;}
function filled(s){return real(s)&&ranked(s).length>0;}
function landing(){var k=C.view==="mine"?C.mphone:0,cs=C.columns,i;if(!(k>=0&&k<cs.length))k=0;if(!cs.length||filled(cs[k]))return k;
  for(i=0;i<cs.length;i++)if(filled(cs[i]))return i;return real(cs[k])||first()<0?k:first();}
//: AN OPEN PAGE KEEPS THE VIEW IT SHOWS (independent review before UX-M2): another device's choice opens next time
function adopt(j){var o={v:j.v,scope:j.scope,scope_v:j.scope_v,views_v:j.views_v,view:C?C.view:(j.view||"mine"),
    custom:JSON.parse(JSON.stringify(j.custom||{})),mine:j.mine===false?[]:JSON.parse(JSON.stringify(j.columns||[])),mphone:j.phone||0};
  o.columns=JSON.parse(JSON.stringify(viewCols(o)));o.phone=tabOf(o);
  //: A PHONE ALWAYS SHOWS ONE COLUMN, WHATEVER ADOPTS THE SETTING (issue #1342: the opening's `fresh` and the minute's
  //: `refresh` adopted it without a tab chosen — `tabOf` null — and the phone showed none): the tab chosen, else the column
  //: shown while it exists, else the landing
  //: — the page's first adoption excepted: its landing is set once the script is whole (`P0`, below)
  var again=!!C,was=again?C.phone:null;if(o.phone==null&&was!=null&&was<o.columns.length&&real(o.columns[was]))o.phone=was;
  C=o;if(again&&C.phone==null)C.phone=landing();}
adopt(D.config);
var LP=@LP@;
function title(s){return s.name||M[s.metric].name;}
//: ON A PHONE, « 1/3 »: the column's place among those drawn
function nth(i){var n=0,k=0;C.columns.forEach(function(s,j){if(real(s)){n++;if(j<i)k++;}});
  return n>1?'<span class="nth">'+(k+1)+"/"+n+"</span>":"";}
//: A MARKET'S IMAGE BY HYPERLIQUID'S OWN NAME FOR IT (`ui.logo_url`, Vincent 2026-11-27): `kPEPE` drawn from `PEPE.svg`
function logoUrl(c){return "https://app.hyperliquid.xyz/coins/"+(c.charAt(0)==="k"&&c.indexOf("km:")!==0?c.slice(1):c)+".svg";}
function lg(c){return '<img class="logo" src="'+esc(logoUrl(c))+'" alt="" loading="lazy" onerror="this.style.visibility=\'hidden\'">';}
function tagOf(st){if(st==="On the book")st="";return st?'<span class="'+(st==="Short"?"pill side short":st==="On the book"?"pill tag opill":"pill side")+'">'+esc(st)+"</span>":"";}
function level(f,s){var u=f.u[s.metric]||"",p=LP[s.metric];return u&&p&&s.window&&s.window!==p?u+" · "+p:u;}
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#x27;"}[c];});}
function key(m,w,src){return m+"|"+(w||"")+(src&&src!==M[m].source?"|"+src:"");}
function num(t){var s=String(t==null?"":t).trim().replace(/−/g,"-").replace(/[,$%]/g,"");
  var m=/^(-?\d+(?:\.\d+)?)\s*([KMBkmb]?)$/.exec(s);if(!m)return null;return +m[1]*({"":1,K:1e3,M:1e6,B:1e9})[m[2].toUpperCase()];}
function holds(x,op,v){var a=num(v[0]);if(op==="above")return x>a;if(op==="below")return x<a;if(op==="at_least")return x>=a;
  if(op==="at_most")return x<=a;return a<=x&&x<=num(v[1]);}
function conds(s){var o=[];if(s.filter)o.push([s.metric,s.filter_window||s.window,s.filter.op,s.filter.v]);
  (s.where||[]).forEach(function(c){o.push([c.metric,c.window,c.op,c.v]);});return o;}
//: A THRESHOLD JUDGES THE VALUE AS SHOWN (`columns.as_shown`, lot 2, fifth review): its rounded figure where it differs
function sv(f,k){var s=f.s&&f.s[k];return s!=null?s:f.v[k];}
function status(f,s){var held=conds(s).map(function(c){var x=sv(f,key(c[0],c[1]));return x==null?null:holds(x,c[2],c[3]);});
  if((s.type||"All")!=="All")held.push(f.type?f.type===s.type:null);
  if(held.indexOf(false)>=0)return "failed";if(f.v[key(s.metric,s.window,s.source)]==null||held.indexOf(null)>=0)return "unknown";return "in";}
//: THE SCOPE FIRST (global filters, lot L1): the universe every column ranks, as `columns.admit` judges it
//: a criterion on the scope's timeframe; Funding's unit its own
function cwin(c,tf){return c.metric==="funding"?(c.unit||c.window||"%/yr"):tfw(c.metric,tf||"24h");}
function admit(f,scope){var sc=scope||C.scope||{},u=false,ty=sc.types||[],wh=sc.where||[];
  if(ty.length){if(!f.type)u=true;else if(ty.indexOf(f.type)<0)return "failed";}
  for(var i=0;i<wh.length;i++){var c=wh[i],x=sv(f,key(c.metric,cwin(c,sc.tf),c.source));if(x==null){u=true;continue;}
    if(!holds(x,c.op,c.v))return "failed";}return u?"unknown":"in";}
//: A COLUMN AT THE SCOPE'S TIMEFRAME, as `columns.effective` (D1): its window and its conditions' the timeframe's —
//: Funding's unit its own —; a condition on a retired window not read
var RETIRED={"12h":1,"30d":1,"72h":1};
function tfw(m,tf){if(m==="funding"||!M[m].windows.length)return null;if(m==="volatility")return "1D";
  return (m==="rsi"||m==="adx")?({"24h":"1D","7d":"1W"}[tf]||tf):tf;}
function effective(s){var tf=(C.scope||{}).tf||"24h",o=JSON.parse(JSON.stringify(s));
  if(s.metric!=="funding"&&M[s.metric].windows.length){o.window=tfw(s.metric,tf);if(RETIRED[s.window]&&s.filter)o.filter_window="retired";}
  if(o.where)o.where=o.where.map(function(c){return c.metric==="funding"||!M[c.metric].windows.length?c
    :Object.assign({},c,{window:RETIRED[c.window]?"retired":tfw(c.metric,tf)});});return o;}
//: AN ANSWER'S MARKETS NOT READ (`columns.not_read`): undetermined where the question applies — a Pressure answer,
//: a crypto with a Binance spot market
function unread(s){var q=s.reading&&D.aq[s.reading];if(!q)return 0;var e=effective(s),n=0;
  Object.keys(F).forEach(function(c){var f=F[c],a=admit(f);if(a==="failed")return;var st=status(f,e);
    if((st==="unknown"||(st==="in"&&a==="unknown"))&&(q!=="pressure"||(f.sp&&(!f.type||f.type==="Crypto"))))n++;});return n;}
//: ONE ASSET ON EVERY COLUMN (Vincent, 2026-11-21: « un petit filtre aussi pour afficher un seul asset sur toutes les
//: colonnes affichées »): a name typed in Markets' field (`#oiq`) keeps the markets it names — its exact name when one
//: is, else those it begins — in every column, beyond the scope and a column's own filter: its value, if read
var Q="";
function named(c){if(!Q)return true;var n=c.toLowerCase(),b=n.split(":").pop();
  var exact=Object.keys(F).some(function(x){var y=x.toLowerCase();return y===Q||y.split(":").pop()===Q;});
  return exact?(n===Q||b===Q):(n.indexOf(Q)===0||b.indexOf(Q)===0);}
function ranked(s){s=effective(s);var k=key(s.metric,s.window,s.source),sg=(s.order||"highest")==="highest"?-1:1,r=[];
  Object.keys(F).forEach(function(c){if(Q?named(c)&&F[c].v[k]!=null:admit(F[c])==="in"&&status(F[c],s)==="in")r.push(c);});
  r.sort(function(a,b){var d=sg*F[a].v[k]-sg*F[b].v[k];return d?d:(a<b?-1:a>b?1:0);});return r;}
//: NO TIMEFRAME IN A HEADER, the bar's (Vincent, 2026-11-09): Funding's unit alone; a named column its metric under it
function wword(s){if(s.reading)return null;var w=s.metric==="funding"?(s.window||"%/yr"):null;return s.name?(w?M[s.metric].name+" · "+w:M[s.metric].name):w;}
function slug(c){return c.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"");}
function row(c,s,i){var f=F[c],k=key(s.metric,s.window,s.source),x=f.v[k],st=D.states[c]||"",href=D.hrefs[c]||"/asset/"+slug(c)+"/?from="+i,t=href?"a":"div";
  var tone=(s.metric==="oi"||s.metric==="volume_usd"||s.metric==="volume_spot"||s.metric==="volume_x"||s.metric==="rsi"||s.metric==="adx"||s.metric==="volatility"||!sv(f,k))?"":(sv(f,k)>0?" pos":" neg"),
    u=(s.where||[]).length?second(f,s):s.source&&s.source!==M[s.metric].source?"":level(f,s);
  var net=(D.off||[]).indexOf(c)>=0?"main":(D.net||"main"),px=net==="main"?'<div class="sub cp" data-px>'+esc(f.px)+"</div>"
   :'<div class="sub cp oi-sk" data-px aria-busy="true"></div>';
  return "<"+t+' class="row cr'+(c===D.here?" here":"")+'"'+(href?' href="'+esc(href)+'"':"")+' data-net="'+net+'" data-coin="'+esc(c)+'">'
   +lg(c)
   +'<div class="mid"><div class="name">'+f.name+(st&&st!=="On the book"?'<span class="'+(st==="Short"?"pill side short":st==="On the book"?"pill tag opill":"pill side")+'">'+esc(st)+"</span>":"")+"</div>"
   +px+'</div><div class="end"><div class="px cv'+tone+'">'+esc(fig(s,f.t[k]))+"</div>"
   +(u?'<div class="sub lv">'+esc(u)+"</div>":"")+"</div></"+t+">";}
//: THE BIG FIGURE SAYS WHAT IT MEASURES (`columns.figure_text`): the measure's word before it, Funding's unit after it
function fig(s,t){if(t==null)return t;if(s.metric==="funding")return t+(s.window||"%/yr").slice(1);var w=D.fw[s.metric];return w?w+" "+t:t;}
//: A COMBINED COLUMN (§1.5): its rule in clear under its title, as `columns.rule_text`; under each value its first
//: condition on another metric, as `columns.second`
var SUMS={volume_usd:1,volume_spot:1,spot_cvd:1,cvd_perps:1},SYMB={above:">",below:"<",at_least:"≥",at_most:"≤"};
function money(t){var x=num(t);if(x==null)return String(t);var a=Math.abs(x),us=[[1e12,"T"],[1e9,"B"],[1e6,"M"],[1e3,"K"],[1,""]],i=0;
  while(i<4&&a<us[i][0])i++;if(i>0&&Math.round(a/us[i][0]*10)/10>=1000)i--;var u=us[i];
  return "$"+(x<0?"−":"")+(Math.round(a/u[0]*10)/10).toFixed(1).replace(/\.0$/,"")+u[1];}
function amount(m,t){if(num(t)===0)return "0";if(SUMS[m]||m==="oi")return money(t);var x=num(t),s=x==null?String(t):String(x);
  return s.replace("-","−")+(m==="rsi"||m==="adx"?"":"%");}
function ctext(c){var m=c.metric,said=c.op==="between"?amount(m,c.v[0])+"–"+amount(m,c.v[1]):SYMB[c.op]+" "+amount(m,c.v[0]),
  w=SUMS[m]&&c.v.some(function(x){return num(x);})?c.window:null;
  if(m==="funding")return "Funding rate "+(c.window||c.unit||"%/yr")+" "+said;return M[m].name+(w?" "+w:"")+" "+said;}
function rule(s){if(s.reading)return D.rfacts[s.reading];var p=((s.type||"All")!=="All"?[s.type]:[]).concat((s.where||[]).map(ctext));if(!p.length)return null;
  var src=s.source||M[s.metric].source;return p.concat(src!=="Hyperliquid"?[src]:[]).join(" · ");}
function second(f,s){var w=s.where||[];for(var i=0;i<w.length;i++){var c=w[i];if(c.metric!==s.metric){var t=f.t[key(c.metric,c.window)];
  return t==null?"":M[c.metric].short+" "+t;}}return "";}
//: THE NEXT FIFTY WHEN THE LIST'S END COMES INTO VIEW (Vincent's test, 2026-11-03: « charger la suite »)
var N={};function shown(i){return N[i]||D.top;}
function column(s,i){if(!real(s))return D.only!=null&&first()>=0?column(C.columns[first()],i):"";var r=ranked(s),w=wword(s),named=!!s.name,o=s.order||"highest",top=shown(i),e=effective(s);
  if(named&&s.metric!=="funding"&&(rule(e)||"").indexOf(M[s.metric].name)>=0)w=null;
  var dd=w?(s.metric==="funding"?'<button type="button" class="dd" data-act="window">'+esc(w)+CHEV+"</button>":'<span class="cmeta">'+esc(w)+"</span>"):"";
  var h='<div class="chd'+(named?" named":"")+'"><button type="button" class="ctitle" data-act="menu"><span class="ctn">'
   +esc(s.name||M[s.metric].name)+"</span>"+CHEV+nth(i)+"</button>"+(named?"":dd)+'<span class="grow"></span>'
   +'<button type="button" class="cbtn'+(s.filter?" on":"")+'" data-act="filter" aria-label="Filter">'+FUN+"</button>"
   +'<button type="button" class="cbtn srt" data-act="order" aria-label="'+(o==="highest"?"Highest":"Lowest")+' first">'
   +(o==="highest"?DN:UPA)+"</button></div>"+(named&&dd?'<div class="chd2">'+dd+"</div>":"")
   +(rule(e)?'<div class="cdsc rule">'+esc(rule(e))+"</div>":'<div class="cdsc">'+esc(M[s.metric].desc)+"</div>");
  var n=r.length,un=unread(s),foot=(n>top?top+" of "+n:n+" market"+(n!==1?"s":""))+(un?" · "+un+" not read":"")
    +" · "+(s.source||M[s.metric].source);
  return '<section class="rd'+(i===C.phone?" ph":"")+'" data-col="'+i+'">'+h+r.slice(0,top).map(function(c){return row(c,e,i);}).join("")
   +'<div class="rfoot">'+esc(foot)+"</div></section>";}
//: AN ASSET'S LEFT PANE IS ONE COLUMN (`D.only`, Vincent's test, 2026-11-03: its menus did nothing), the asset marked
function draw(){var o=D.only!=null&&!C.columns[D.only]?0:D.only;if(C.columns[C.phone]&&!real(C.columns[C.phone]))C.phone=first();
  B.innerHTML=o!=null?(C.columns[o]?column(C.columns[o],o):""):C.columns.map(column).join("")+(C.columns.length<D.max[0]?
  '<div class="rd addcol"><button type="button" data-act="add">+ Column</button></div>':"");tabs();watch();empty();}
//: ON A PHONE, THE VIEW'S COLUMNS AS TABS (§1.5, A2): every one reached and named whole, the active one brought on
//: screen; a tap on another shows it, on the active one opens its column's menu; « + Column » at the end
//: ON A PHONE THE COLUMN'S TITLE IS THE COLUMNS' SWITCHER (Trade Ideas mandate §4.1, Vincent 2026-11-12: tabs that run
//: off the screen do not work on the mobile web): no tab bar
function tabs(){}
function reveal(){if(!T)return;var on=T.querySelector(".on");
  if(on&&(on.offsetLeft<T.scrollLeft||on.offsetLeft+on.offsetWidth>T.scrollLeft+T.clientWidth))T.scrollLeft=Math.max(0,on.offsetLeft-16);}
//: HOW MANY MARKETS A SCOPE ADMITS (the phone's « Show N markets »)
function count(sc){var n=0;Object.keys(F).forEach(function(c){if(admit(F[c],sc)==="in")n++;});return n;}
//: THE EMPTY STATES (D4 and the cadrage §6): data late — never a message that would push to loosen a filter —; no market
//: through the scope — « No market matches », « Clear filters »
function empty(){late();var Z=document.getElementById("oiempty");if(!Z)return;var sc=C.scope||{},on=(sc.types||[]).length||(sc.where||[]).length;
  var n=0,f=0;Object.keys(F).forEach(function(c){var a=admit(F[c]);if(a==="in")n++;else if(a==="failed")f++;});
  var html=D.stale||(on&&!n&&!f)?'<div class="ppill"><i></i>Data delayed</div>':on&&!n?'<b>No market matches</b><button type="button" data-clear="1">Clear filters</button>':"";
  //: A NAME TYPED (`named`, Codex on 036576e2): the markets it names, beyond the filters — none, its own words
  if(Q&&!D.stale)html=Object.keys(F).some(named)?"":"<b>No market matches</b>";
  if(Z.innerHTML!==html)Z.innerHTML=html;Z.hidden=!html;}
function late(){var L=document.getElementById("oilate");if(L)L.hidden=!D.stale;}
var IO=window.IntersectionObserver?new IntersectionObserver(function(es){es.forEach(function(e){if(!e.isIntersecting)return;
  var sec=e.target.closest("[data-col]"),i=+sec.dataset.col,s=C.columns[i];if(s&&!real(s))s=C.columns[first()];if(!s||ranked(s).length<=shown(i))return;
  N[i]=shown(i)+D.top;IO.unobserve(e.target);var t=document.createElement("div");t.innerHTML=column(s,i);
  sec.parentNode.replaceChild(t.firstChild,sec);watch();});}):null;
function watch(){if(IO)B.querySelectorAll(".rfoot").forEach(function(f){IO.observe(f);});}
//: THE MINUTE'S FIGURES DRAWN IN PLACE (2026-11-03): the rows loaded and the scroll kept, never a reload
//: A RENDER OLDER THAN THE SETTING THIS PAGE HOLDS NEVER REPLACES IT (lot L1): the versions decide
function newer(a,b){return (a.v||0)>=(b.v||0)&&(a.scope_v||0)>=(b.scope_v||0)&&(a.views_v||0)>=(b.views_v||0);}
function same(a,b){return (a.v||0)===(b.v||0)&&(a.scope_v||0)===(b.scope_v||0)&&(a.views_v||0)===(b.views_v||0);}
function refresh(nd){F=nd.facts;D.states=nd.states;D.hrefs=nd.hrefs;D.nocats=nd.nocats;D.stale=nd.stale;D.late_at=nd.late_at;//: a setting being saved here is never replaced by the render (the bar's or the columns')
  var busy=saving()||(window.oiFilters&&window.oiFilters.busy());
  if(!C||(newer(nd.config,C)&&!busy))adopt(nd.config);draw();
  //: the bar says the scope the columns hold — another device's, when the render brings it
  if(window.oiFilters)window.oiFilters.draw();}
//: D4 ON THE PAGE'S OWN CLOCK (GPT review of L3: an asset's pane kept its rows past 15 minutes during the visit): a
//: capture that ages past `late_at` while the page is open is no longer shown as current — Markets and an asset's
//: left pane alike, whether or not the server writes the page again; the chart, the preparation and the trade untouched
function age(){if(D.stale||!D.late_at||Date.now()<=D.late_at)return;D.stale=true;F={};draw();
  var cp=document.querySelector(".rhead .cap");if(cp)cp.classList.add("late");}
setInterval(age,15000);document.addEventListener("visibilitychange",age);
//: THE SETTING KEPT, AT THE PAGE'S OPENING AND ON ITS RETURN (Vincent, 2026-11-09: a column changed, back from an
//: asset, shown as before — the page is written once a minute): the server's adopted when newer, a save under way
//: never overwritten
function fresh(){fetch("/api/markets/columns",{cache:"no-store"}).then(function(r){return r.json();}).then(function(j){
  if(!j||!j.ok||!j.columns||saving()||(window.oiFilters&&window.oiFilters.busy()))return;
  if(!newer(j,C)||same(j,C))return;
  adopt(j);N={};draw();if(window.oiFilters)window.oiFilters.draw();}).catch(function(){});}
fresh();window.addEventListener("pageshow",function(e){if(e.persisted)fresh();});
function setScope(sc,v){C.scope=sc;if(v!=null)C.scope_v=v;N={};draw();}
document.addEventListener("input",function(e){if(!e.target||e.target.id!=="oiq")return;Q=e.target.value.trim().toLowerCase();draw();});
window.oiColumns={draw:draw,refresh:refresh,ranked:ranked,status:status,admit:admit,config:function(){return C;},count:count,
  saving:function(){return saving();},setView:function(id){setView(id);},
  setScope:setScope,ctx:function(){return {M:M,F:F,D:D};}};
//: THE TAB REMEMBERED FOR THE VISIT, drawn at once when the server wrote another
var P0=landing();if(C.phone==null)C.phone=P0;
if(D.only==null&&C.phone!==P0)draw();else{watch();reveal();}
var P=null,S=null;
function close(){fclose();if(P){P.remove();P=null;}if(S){S.remove();S=null;}}
//: A FAMILY'S SHEET OVER THE EDITOR (§1.7): the app's sheet, its content the page's template; closed alone
var FP=null,FS=null;
function fclose(){if(FP){FP.remove();FP=null;}if(FS){FS.remove();FS=null;}}
function fiche(a,id){fclose();var t=document.getElementById("oifam-"+id);if(!t)return;FP=document.createElement("div");
  FP.className="cpop ffiche";FP.setAttribute("role","dialog");FP.setAttribute("aria-label",t.dataset.title);
  FP.innerHTML='<div class="ph3">'+esc(t.dataset.title)+"</div>"+t.innerHTML;FP.addEventListener("click",function(e){e.stopPropagation();});
  if(window.innerWidth<900){FS=document.createElement("div");FS.className="cscrim ffs";FS.onclick=function(e){e.stopPropagation();fclose();};
    document.body.appendChild(FS);FP.classList.add("sheet");document.body.appendChild(FP);return;}
  var r=a.getBoundingClientRect();document.body.appendChild(FP);var w=FP.offsetWidth;FP.style.top=(window.scrollY+r.bottom+6)+"px";
  FP.style.left=Math.max(8,Math.min(window.scrollX+r.left,window.scrollX+innerWidth-w-8))+"px";}
//: A SAVE NAMES THE VERSION IT CHANGES (`v`): refused as older, the page takes the setting kept and says so
//: ONE SAVE AT A TIME, THE LATEST WINS (independent review of L3: two quick taps sent the same version, the second
//: refused as older): the change shown at once; one request in flight, the next sent with the version the previous
//: one returned; refused or failed, the last kept columns back and said — in the menu, else a toast. The scope is the
//: bar's, never touched here
//: A VIEW'S CHANGE IS KEPT WHERE IT BELONGS (§1.5): « My columns » as the columns, a proposed view and the active view
//: among the views — « My columns » never touched by a view —; one request in flight, the next sent with the versions
//: the previous one returned
var CK=null,WM=false,WV=false,CS=null,CB=false;
function saving(){return CB||WM||WV;}
function snap(){return JSON.parse(JSON.stringify(C));}
function save(next,say){if(!saving())CK=snap();
  if(C.view==="mine"){C.mine=next.columns;C.mphone=next.phone;WM=true;}else{C.custom[C.view]={columns:next.columns};WV=true;}
  C.columns=next.columns;C.phone=next.phone<next.columns.length?next.phone:0;TAB[C.view]=C.phone;draw();CS=say;if(!CB)cflush();}
//: THE VIEW CHOSEN IS NAVIGATION: shown at once, kept for the next opening — never refused, never a change to undo
function setView(id){C.view=id;C.columns=JSON.parse(JSON.stringify(viewCols(C)));C.phone=tabOf(C);N={};if(C.phone==null)C.phone=landing();
  draw();if(window.oiFilters)window.oiFilters.draw();
  fetch("/api/markets/columns",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify({view:id})}).catch(function(){});}
function resetView(say){if(!saving())CK=snap();delete C.custom[C.view];C.columns=JSON.parse(JSON.stringify(D.proposed[C.view]));
  C.phone=0;TAB[C.view]=0;WV=true;CS=say;draw();if(!CB)cflush();}
function cback(j,say,line){WM=WV=false;CB=false;if(j&&j.stale)adopt(j);else if(CK)C=CK;draw();if(window.oiFilters)window.oiFilters.draw();
  if(say&&say.isConnected)say.textContent=line;else ctoast(line);}
function cflush(){var say=CS,body;CB=true;
  if(WV){WV=false;body={view:C.view,custom:C.custom,views_v:C.views_v};}else{WM=false;body={columns:C.mine,phone:C.mphone,v:C.v};}
  fetch("/api/markets/columns",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify(body)}).then(function(r){return r.status===401?null:r.json();}).then(function(j){
    //: A VISITOR'S CHANGE ASKS « CONNECT » (UX-B1 decision 14, mockup 00b): the setting kept back, the window opened;
    //: AN ACCOUNT'S PAGE WHOSE SESSION ENDED (Codex on 8128e40f): read anew, nothing of the account kept
    if(!j&&document.documentElement.hasAttribute("data-account"))return location.reload();
    if(!j){WM=WV=CB=false;if(CK)C=CK;draw();if(window.oiFilters)window.oiFilters.draw();close();
      return window.oiWalletLoad(function(){window.oiWallet.open();});}
    if(j.ok){C.v=j.v;C.views_v=j.views_v;CB=false;if(WV||WM)return cflush();
      var t=C.phone;adopt(j);if(t<C.columns.length)C.phone=t;if(C.phone==null)C.phone=landing();draw();if(window.oiFilters)window.oiFilters.draw();if(say)close();return;}
    cback(j,say,j.stale?"Changed on another page; the setting kept is shown.":(j.say||"Not saved"));})
  .catch(function(){cback(null,say,"Not saved");});}
//: THE TOAST, the asset page's (Vincent, 2026-11-08: the web's standard)
function ctoast(line){var t=document.createElement("div");t.className="oitoast no";t.setAttribute("role","status");
  t.innerHTML="<i></i><div><b>Not saved</b><span>"+esc(line==="Not saved"?"No answer. Try again.":line)+"</span></div>";
  document.body.appendChild(t);setTimeout(function(){t.classList.add("out");setTimeout(function(){t.remove();},400);},7000);}
function copy(){return JSON.parse(JSON.stringify(C));}
function open(anchor,html){close();P=document.createElement("div");P.className="cpop";P.setAttribute("role","dialog");P.innerHTML=html;
  P.addEventListener("click",function(e){e.stopPropagation();});
  if(window.innerWidth<900){S=document.createElement("div");S.className="cscrim";S.onclick=close;document.body.appendChild(S);
    P.classList.add("sheet");document.body.appendChild(P);return P;}
  var r=anchor.getBoundingClientRect();document.body.appendChild(P);var w=P.offsetWidth;
  P.style.top=(window.scrollY+r.bottom+6)+"px";P.style.left=Math.max(8,Math.min(window.scrollX+r.left,window.scrollX+innerWidth-w-8))+"px";return P;}
//: A MENU FILLED AFTER IT OPENED KEPT INSIDE THE WINDOW (real screens of lot L3: the last column's, cut on its right)
function fit(){if(!P||P.classList.contains("sheet"))return;var w=P.offsetWidth,l=parseFloat(P.style.left)||0;
  if(l+w>window.scrollX+innerWidth-8)P.style.left=Math.max(8,window.scrollX+innerWidth-w-8)+"px";}
function foot(){return '<div class="psay" aria-live="polite"></div><div class="pfoot"><button type="button" class="pno">Cancel</button>'
  +'<button type="button" class="pgo">Save</button></div>';}
function chips(list,on,attr){return '<div class="pchips">'+list.map(function(x){return '<button type="button" '+attr+'="'+esc(x[0])
  +'" class="'+(x[0]===on?"on":"")+'">'+esc(x[1])+"</button>";}).join("")+"</div>";}
function selectOf(cls,list,on){return '<select class="'+cls+'">'+list.map(function(x){return '<option value="'+esc(x[0])+'"'
  +(x[0]===on?" selected":"")+">"+esc(x[1])+"</option>";}).join("")+"</select>";}
var OPS=Object.keys(D.ops).map(function(k){return [k,D.ops[k]];});
function values(op,v){v=v||[];return '<div class="pvals"><input class="pv" inputmode="decimal" value="'+esc(v[0]||"")+'" placeholder="Value">'
  +(op==="between"?'<span>–</span><input class="pv" inputmode="decimal" value="'+esc(v[1]||"")+'" placeholder="To">':"")+"</div>";}
//: FUNDING'S UNIT, ITS HEADER'S ONLY MENU (Vincent, 2026-11-09: not a timeframe)
function windowMenu(btn,i){var s=C.columns[i],list=M[s.metric].windows,on=s.window||"%/yr";
  var p=open(btn,'<div class="plist">'+list.map(function(w){return '<button type="button" data-w="'+esc(w)+'" class="'+(w===on?"on":"")+'">'
   +esc(w)+"</button>";}).join("")+'</div><div class="psay" aria-live="polite"></div>');
  p.onclick=function(e){var b=e.target.closest("[data-w]");if(!b)return;var n=copy();
    n.columns[i].window=b.dataset.w;n.phone=i;save(n,p.querySelector(".psay"));};}
function filterMenu(btn,i){var s=C.columns[i],f=s.filter||{op:"at_least",v:[]},op=f.op;
  //: the filter's title says the period it reads — the timeframe's, Funding's unit (the header no longer does)
  var w=s.metric==="funding"?(s.window||"%/yr"):effective(s).window;
  var p=open(btn,'<div class="ph3">'+esc(M[s.metric].name)+(w?" · "+esc(w):"")+"</div>"
   +'<div class="pop">'+chips(OPS,op,"data-op")+values(op,f.v)+"</div>"+foot());
  function paint(){p.querySelector(".pop").innerHTML=chips(OPS,op,"data-op")+values(op,
    Array.prototype.map.call(p.querySelectorAll(".pv"),function(x){return x.value;}));}
  p.onclick=function(e){var o=e.target.closest("[data-op]");if(o){op=o.dataset.op;paint();return;}
    if(e.target.closest(".pno"))return close();if(!e.target.closest(".pgo"))return;
    var v=Array.prototype.map.call(p.querySelectorAll(".pv"),function(x){return x.value.trim();}),n=copy();
    if(!v[0])delete n.columns[i].filter;else n.columns[i].filter={op:op,v:v};n.phone=i;save(n,p.querySelector(".psay"));};}
//: A CONDITION FOLLOWS THE TIMEFRAME (D1): no window of its own; « Asset type » one of them (formerly Open interest $'s
//: header), any column
function metricsList(){return [["__type","Asset type"]].concat(Object.keys(M).map(function(k){return [k,M[k].name];}));}
//: THE METRICS UNDER THEIR FAMILY (§1.5): the editor's chips, each family's name with its ⓘ; the conditions' list grouped
function famChips(on){return D.fams.map(function(f){if(!f.metrics.length)return "";return '<div class="pfam"><span>'+esc(f.name)
  +'</span><button type="button" class="pfi" data-fam="'+f.id+'" aria-label="'+esc(f.name)+'">'+INFO+"</button></div>"
  +chips(f.metrics.map(function(k){return [k,M[k].name];}),on,"data-m");}).join("");}
function condSelect(on){return '<select class="cm"><option value="__type"'+(on==="__type"?" selected":"")+'>Asset type</option>'
  +D.fams.map(function(f){return '<optgroup label="'+esc(f.name)+'">'+f.metrics.map(function(k){return '<option value="'+k+'"'
  +(k===on?" selected":"")+">"+esc(M[k].name)+"</option>";}).join("")+"</optgroup>";}).join("")+"</select>";}
function condRow(c){return '<div class="cond"><div class="cl1">'+condSelect(c.metric)
   +'<button type="button" class="cx" aria-label="Remove">×</button></div><div class="cl2">'+selectOf("co",OPS,c.op)+values(c.op,c.v)+"</div></div>";}
function typeRow(t){return '<div class="cond"><div class="cl1">'+condSelect("__type")
   +'<button type="button" class="cx" aria-label="Remove">×</button></div><div class="cl2">'
   +selectOf("ct",D.types.slice(1).map(function(x){return [x,x];}),t)+"</div></div>";}
function menu(btn,i,draft){var s=JSON.parse(JSON.stringify(draft||C.columns[i])),where=s.where||[];
  var p=open(btn,'<div class="ph3">Column</div><div class="pmenu"></div>'+foot()+'<div class="prm"></div>');
  function read(){var ty=null;where=[];Array.prototype.forEach.call(p.querySelectorAll(".cond"),function(r){var cm=r.querySelector(".cm").value;
    if(cm==="__type"){var ct=r.querySelector(".ct");ty=ct?ct.value:D.types[1];return;}
    var v=Array.prototype.map.call(r.querySelectorAll(".pv"),function(x){return x.value;}),co=r.querySelector(".co");
    where.push({metric:cm,op:co?co.value:"at_least",v:v});});
    if(ty)s.type=ty;else if(s.metric==="oi")s.type="All";else delete s.type;
    var nm=p.querySelector(".pname");if(nm)s.name=nm.value;}
  //: THE READINGS, FIRST IN THE MENU (Trade Ideas mandate §4.1): the standard readings by their name — the ideas no
  //: longer offered (Strategies mandate §6)
  function fams(){return '<div class="pfam"><span>Readings</span></div>'+chips(Object.keys(D.readings).map(function(k){return [k,k];}),s.reading||null,"data-r")
    +famChips(s.reading?null:s.metric);}
  function paint(){p.querySelector(".pmenu").innerHTML='<div class="pl">Ranked by</div>'+fams()
     +'<div class="pl">Combined with</div>'+((s.type&&s.type!=="All")?[typeRow(s.type)]:[]).concat(where.map(condRow)).join('<div class="pand">AND</div>')
     +(where.length<D.max[1]?'<button type="button" class="padd">+ Add condition</button>':"")
     +'<div class="pl">Column name</div><input class="pname" maxlength="'+D.max[2]+'" value="'+esc(s.name||"")+'" placeholder="'+esc(title(s))+'">'
     +'<div class="pl">Source</div><div class="pseg">'+["Hyperliquid","Binance","Coinbase"].map(function(x){
       var on=x===(s.source||M[s.metric].source),ok=M[s.metric].sources.indexOf(x)>=0;
       return '<button type="button" data-src="'+x+'" class="'+(on?"on":"")+'"'+(ok?"":" disabled")+">"+x+"</button>";}).join("")+"</div>";
    p.querySelector(".prm").innerHTML=(!draft&&C.view==="mine"&&i<D["default"].length?'<button type="button" class="preset">Reset to default</button>':"")
     +(!draft&&C.view!=="mine"?'<button type="button" class="pview">Reset view</button>':"")
     +(!draft&&C.columns.filter(real).length>1&&D.only==null?'<button type="button" class="pdel">Remove this column</button>':"");fit();}
  paint();
  p.onchange=function(e){if(e.target.closest(".cm,.co,.ct")){read();paint();}};
  p.onclick=function(e){var t=e.target,n;
    var fi=t.closest("[data-fam]");if(fi)return fiche(fi,fi.dataset.fam);
    if(t.closest(".pview"))return resetView(p.querySelector(".psay"));
    var sb=t.closest("[data-src]");if(sb&&!sb.disabled){read();if(sb.dataset.src===M[s.metric].source)delete s.source;
      else s.source=sb.dataset.src;paint();return;}
    var rc=t.closest("[data-r]");if(rc){read();s=JSON.parse(JSON.stringify(D.readings[rc.dataset.r]));where=s.where||[];paint();return;}
    var m=t.closest("[data-m]");if(m){read();if(s.reading||s.metric!==m.dataset.m){if(s.reading)delete s.name;
      s={metric:m.dataset.m,order:"highest",name:s.name};if(!s.name)delete s.name;
      var ws=M[s.metric].windows;if(ws.length)s.window=M[s.metric]["default"];}paint();return;}
    if(t.closest(".padd")){read();where.push({metric:"funding",window:"%/yr",op:"below",v:[""]});paint();return;}
    //: × on « Asset type » removes the type; on a condition, that condition (the type's row not counted)
    var x=t.closest(".cx");if(x){read();if(x.closest(".cond").querySelector(".ct")){if(s.metric==="oi")s.type="All";else delete s.type;}
      else where.splice(Array.prototype.indexOf.call(p.querySelectorAll(".cond:not(:has(.ct)) .cx"),x),1);paint();return;}
    if(t.closest(".pno"))return close();
    if(t.closest(".preset")){n=copy();n.columns[i]=JSON.parse(JSON.stringify(D["default"][i]));n.phone=i;return save(n,p.querySelector(".psay"));}
    if(t.closest(".pdel")){n=copy();n.columns.splice(i,1);n.phone=Math.min(n.phone,n.columns.length-1);return save(n,p.querySelector(".psay"));}
    if(!t.closest(".pgo"))return;
    read();s.where=where.filter(function(c){return (c.v[0]||"").trim();});if(!s.where.length)delete s.where;
    if(!(s.name||"").trim())delete s.name;
    if(s.reading){var want=D.readings[s.reading],cs=function(xs){return JSON.stringify((xs||[]).map(function(c){return [c.metric,c.op,c.v];}));};
      //: THE ORDER IS NOT PART OF IT (`columns._same_reading`); changed otherwise, its name gives way to its rule
      if(s.metric!==want.metric||s.filter||(s.type&&s.type!=="All")||cs(s.where)!==cs(want.where)){var was=s.reading;delete s.reading;
        if(s.name===was){var ru=rule(effective(s));if(ru&&ru.length<=D.max[2])s.name=ru;else delete s.name;}}}
    n=copy();if(draft)n.columns.push(s);else n.columns[i]=s;n.phone=draft?n.columns.length-1:i;save(n,p.querySelector(".psay"));};}
B.addEventListener("click",function(e){var b=e.target.closest("[data-act]");if(!b)return;var a=b.dataset.act;
  if(a==="add")return menu(b,C.columns.length,{metric:"price_change",order:"highest",window:"24h"});
  //: A GESTURE ON THE PANE'S STAND-IN ACTS ON THE COLUMN IT STANDS FOR
  var i=+b.closest("[data-col]").dataset.col;if(C.columns[i]&&!real(C.columns[i]))i=first();
  if(a==="order"){var n=copy(),c=n.columns[i];c.order=c.order==="lowest"?"highest":"lowest";n.phone=i;return save(n,null);}
  if(a==="window")return windowMenu(b,i);if(a==="filter")return filterMenu(b,i);
  if(a==="menu")return window.innerWidth<900&&D.only==null?switcher(b,i):menu(b,i,null);});
//: ON A PHONE, THE TITLE OPENS THE VIEW'S COLUMNS (Trade Ideas mandate §4.1): the current one checked, « + Column »,
//: and « Edit this column » last — the column's menu
function switcher(btn,i){var p=open(btn,'<div class="ph3">Columns</div><div class="plist sw">'+C.columns.map(function(s,k){
    if(!real(s))return "";return '<button type="button" data-sw="'+k+'" class="'+(k===i?"on":"")+'"><span>'+esc(title(s))+"</span><span>"+(k===i?"✓":"")+"</span></button>";}).join("")
   +(C.columns.length<D.max[0]?'<button type="button" data-sw="add"><span>+ Column</span><span></span></button>':"")
   +'<button type="button" data-sw="edit" class="ed"><span>Edit this column</span><span>›</span></button></div>');
  p.onclick=function(e){var b=e.target.closest("[data-sw]");if(!b)return;var k=b.dataset.sw;
    if(k==="edit")return menu(btn,i,null);
    if(k==="add")return menu(btn,C.columns.length,{metric:"price_change",order:"highest",window:"24h"});
    close();C.phone=+k;TAB[C.view]=C.phone;try{localStorage.setItem("oiTab."+C.view,String(C.phone));}catch(x){}draw();};}
if(T)T.addEventListener("click",function(e){var b=e.target.closest("[data-ct]");if(!b)return;var k=b.dataset.ct;
  if(k==="add")return menu(b,C.columns.length,{metric:"price_change",order:"highest",window:"24h"});
  var i=+k;if(i===C.phone){var t=B.querySelector('[data-col="'+i+'"] .ctitle');return menu(t||b,i,null);}
  C.phone=i;TAB[C.view]=i;try{localStorage.setItem("oiTab."+C.view,String(i));}catch(x){}draw();});
document.addEventListener("keydown",function(e){if(e.key==="Escape"){if(FP)fclose();else close();}});
document.addEventListener("click",function(e){if(FP&&!FP.contains(e.target)){fclose();return;}
  if(P&&!P.contains(e.target)&&!e.target.closest("[data-act]")&&!e.target.closest("[data-ct]"))close();});
})();""".replace("@CHEV@", CHEV.replace("'", "\\'")).replace("@FUN@", FUNNEL).replace("@DOWN@", DOWN).replace("@UP@", UP)
SCRIPT = SCRIPT.replace("@INFO@", ui.ICON_INFO).replace(
    "@LP@", json.dumps({m: LEVEL_PERIOD[l] for m, l in LEVEL.items() if l in LEVEL_PERIOD}, separators=(",", ":")))

#: THE MENUS' STYLE: anchored under their control on a desktop, a sheet from the bottom on a phone
POP_CSS = """
.cpop{position:absolute;z-index:40;width:340px;max-width:calc(100vw - 16px);padding:14px;border-radius:14px;background:var(--oi-raise);
 border:1px solid var(--oi-line2);box-shadow:0 16px 40px rgba(0,0,0,.55);font-size:var(--oi-fs-md);color:var(--oi-text)}
.cpop:has(.cond){width:380px}
.cpop.sheet{position:fixed;left:0;right:0;bottom:0;top:auto;width:auto;max-width:none;max-height:86vh;overflow:auto;
 border-radius:16px 16px 0 0;padding:16px 16px calc(16px + env(safe-area-inset-bottom))}
.cscrim{position:fixed;inset:0;z-index:39;background:rgba(0,0,0,.5)}
.cpop .ph3{font-size:var(--oi-fs-lg);font-weight:600;padding-bottom:10px;border-bottom:1px solid var(--oi-chip);margin-bottom:6px}
.cpop .pl{color:var(--oi-sub);font-size:var(--oi-fs-sm);margin:12px 0 8px}
.pchips{display:flex;flex-wrap:wrap;gap:8px}
.pchips button,.plist button,.pseg button{min-height:38px;padding:0 12px;border-radius:10px;border:1px solid var(--oi-line2);background:none;
 color:var(--oi-text);font:500 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.pchips button.on,.plist button.on{border-color:var(--oi-up);color:var(--oi-up);background:rgba(74,222,128,.08)}
.plist{display:flex;flex-direction:column;gap:6px}.plist button{text-align:left}
.plist.sw button{display:flex;justify-content:space-between;align-items:center}.plist.sw .ed{color:var(--oi-sub)}
.pvals{display:flex;align-items:center;gap:8px;margin-top:10px}.pvals span{color:var(--oi-sub)}
.cpop input,.cpop select{min-height:40px;border-radius:10px;border:1px solid var(--oi-line2);background:#0F0F11;color:var(--oi-text);
 font:500 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;padding:0 10px}
.cpop .pv,.cpop .pname{flex:1;min-width:0;width:100%}
.cond{display:flex;flex-direction:column;gap:8px}.cond .cl1,.cond .cl2{display:flex;align-items:center;gap:8px}
.cond .cl2 .pvals{flex:1;margin:0}.cond .cx{margin-left:auto;width:32px;height:32px;border:0;background:none;color:var(--oi-sub);font-size:var(--oi-fs-xl);cursor:pointer}
.pand{color:var(--oi-dim);font-size:var(--oi-fs-xs);letter-spacing:.08em;margin:10px 0}
.padd{margin-top:10px;min-height:40px;padding:0 14px;border-radius:10px;border:1px dashed #3A3A42;background:none;color:var(--oi-soft);
 font:500 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.pseg{display:inline-flex;gap:4px;padding:4px;border-radius:12px;border:1px solid var(--oi-line2)}.pseg button{border:0}
.pseg button.on{background:var(--oi-chip)}.pseg button:disabled{color:#5A5A58;cursor:default}
.psay{color:var(--oi-down);font-size:var(--oi-fs-sm);min-height:0;margin-top:8px}.psay:empty{display:none}
.pfoot{display:flex;justify-content:space-between;align-items:center;margin-top:14px;padding-top:12px;border-top:1px solid var(--oi-chip)}
.pfoot .pno{min-height:44px;padding:0 12px;border:0;background:none;color:var(--oi-text);font:500 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.pfoot .pgo{min-height:44px;padding:0 22px;border:0;border-radius:12px;background:var(--oi-up);color:#06210F;font:600 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.prm{display:flex;justify-content:space-between;margin-top:8px}.prm:empty{display:none}
.prm button{min-height:40px;border:0;background:none;color:var(--oi-sub);font:500 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.prm .pdel{color:var(--oi-down)}
.pfam{display:flex;align-items:center;gap:2px;margin:12px 0 8px;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.pfi{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;margin:-6px 0;padding:0;border:0;
 background:none;color:var(--oi-sub);cursor:pointer}
.pfi svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round}
.cpop.ffiche{z-index:42}.cscrim.ffs{z-index:41}
.cpop .fq{margin:0 0 4px;color:var(--oi-sub)}
.cpop .fm,.cpop .fr{margin-top:12px}.cpop .fm b,.cpop .fr b{font-weight:600}
.cpop .fm p,.cpop .fr p{margin:2px 0 0;color:var(--oi-sub)}
.cpop .fm span{display:block;margin-top:2px;color:var(--oi-dim);font-size:var(--oi-fs-xs)}
.cpop .fm+.pl{margin-top:16px;padding-top:12px;border-top:1px solid var(--oi-chip);color:var(--oi-text);font-weight:600}
"""


def data(table: dict, config: dict, *, states: dict, hrefs: dict, only: "int | None" = None,
         here: "str | None" = None, net: str = "main", per: "dict | None" = None, off=frozenset(),
         cats_read: bool = True, stale: bool = False, late_at: "int | None" = None, ideas=None, strategies=None,
         untraded=frozenset(), full: "str | None" = None, common: bool = False) -> str:
    """WHAT THE PAGE'S SCRIPT REDRAWS FROM (lot 5): for every market, each value of each metric and window as a number
    — to rank and to filter — and as its text, written here once, so that the script shows exactly what this module
    shows; the configuration; the states and their pages. JSON in the page. `per`: `per_market(table)`, if kept.
    `full`: an asset's pane (`only`) — its column's and its scope's metrics only (`pane_metrics`), the rest read at that
    address when the pane is about to change (Vincent, 2026-11-15: « allège les pages en ciblant notamment les données
    Markets embarquées dans Asset »)."""
    out = per if per is not None else per_market(table)
    if full and only is not None:
        out = slim(out, pane_metrics(config or default(), only))
    doc = json.dumps({"facts": out, "config": config, "states": states, "hrefs": hrefs,
                      **({"full": full, "have": sorted(pane_metrics(config or default(), only))}
                         if full and only is not None else {}),
                      "metrics": {m: {"name": x["name"], "windows": list(x["windows"]), "source": x["source"],
                                      "sources": list(x["sources"]), "default": default_window(m), "desc": x["desc"],
                                      "short": x["short"]}
                                  for m, x in METRICS.items()},
                      #: THE VIEWS AND THE FAMILIES (metrics mandate §1.5): the menu's entries, the proposed columns,
                      #: the editor's chips under their family's name
                      "views": [list(v) for v in VIEWS], "proposed": PROPOSED,
                      #: GROUPED BY DATA'S QUESTIONS (framing 61, lot 2, second review): each metric under the question
                      #: whose detail shows it (`readings.QUESTION_OF`), as the strategy's page groups its conditions
                      "fams": [{"id": q, "name": n, "metrics": [m for m in METRICS if _readings.QUESTION_OF.get(m) == q]}
                               for q, n in _readings.QUESTIONS],
                      "types": list(TYPES), "ops": OPS, "default": list(DEFAULT), "top": TOP, "fw": FIGURE_WORD,
                      "max": [MAX_COLUMNS, MAX_CONDITIONS, MAX_NAME], "only": only, "here": here,
                      "net": net, "off": sorted(off),
                      **({"nocats": True} if not cats_read and ((config or {}).get("scope") or {}).get("types") else {}),
                      #: A COMMON PAGE'S CATEGORIES UNREAD, for the account's setting the page then takes (plan A3, lot 2)
                      **({"cats_unread": True} if common and not cats_read else {}),
                      **({"stale": True} if stale else {}),
                      #: THE READINGS' COLUMNS AND WHAT EACH SAYS UNDER ITS NAME (§4.1): the menu's « Readings » family
                      "readings": {n: clean_columns({"columns": [_rc(n)]})["columns"][0] for n in _readings.ANSWERS},
                      "rfacts": _readings.ANSWER_FACTS,
                      "aq": {w: x[0] for w, x in _readings.ANSWERS.items()},
                      #: WHEN THE CAPTURE STOPS BEING CURRENT (D4), for the page's own clock
                      **({"late_at": int(late_at)} if late_at is not None else {})},
                     separators=(",", ":"))
    safe = doc.replace("</", "<\\/")
    #: EACH FAMILY'S SHEET (§1.7), opened from the column editor's ⓘ: facts only, no reading outside an asset
    sheets = "".join(ui.sheet(f"oifam-{q}", n, _registry.question_sheet(
        [m for m in METRICS if _readings.QUESTION_OF.get(m) == q])) for q, n in _readings.QUESTIONS)
    return (f'<script id="oidata" type="application/json">{safe}</script>{sheets}'
            f'<script>{PANE_SCRIPT if full and only is not None else SCRIPT}</script>')


def pane_metrics(config: dict, only: int) -> set:
    """THE METRICS AN ASSET'S PANE READS WHILE IT IS ONLY SHOWN: its column's (`view_columns`, the one at `only`, else the
    view's first) — ranked by, and its conditions — and the scope's conditions'."""
    shown = view_columns(config)
    out = set()
    for spec in ([shown[only]] if 0 <= only < len(shown) else []) + shown[:1]:
        out.add(spec["metric"])
        out.update(c["metric"] for c in spec.get("where") or [])
    out.update(c["metric"] for c in ((config.get("scope") or {}).get("where") or []))
    return out


def slim(per: dict, metrics: set) -> dict:
    """`per_market`'s facts, each market's values, texts and values as shown for `metrics` only; the rest as it is."""
    def keep(d):
        return {k: x for k, x in d.items() if k.split("|", 1)[0] in metrics}
    return {c: {**f, "v": keep(f["v"]), "t": keep(f["t"]), **({"s": keep(f["s"])} if f.get("s") else {})}
            for c, f in per.items()}


#: AN ASSET'S PANE CARRIES ITS COLUMN'S FACTS ONLY (Vincent, 2026-11-15: « allège les pages », `slim`): the rest read
#: once from the desk (`D.full`) as the pane is about to change — the pointer or a touch on its header, else its first
#: gesture, held until the facts are read, then done as before; a failed read leaves the pane as it is, the next gesture
#: reads again. On the asset's page only (`PANE_SCRIPT`): Markets keeps its facts whole, its script as it is
_GESTURES = 'B.addEventListener("click",function(e){var b=e.target.closest("[data-act]");if(!b)return;var a=b.dataset.act;'
_LAZY = r"""var FULL=null;
function full(){if(!D.full)return Promise.resolve();
  if(!FULL)FULL=fetch(D.full,{cache:"no-store"}).then(function(r){if(!r.ok)throw r.status;return r.json();})
    .then(function(j){F=j.facts;D.full=null;play();}).catch(function(x){FULL=null;throw x;});return FULL;}
["pointerover","touchstart","focusin"].forEach(function(k){B.addEventListener(k,function(e){
  if(D.full&&e.target.closest&&e.target.closest(".chd"))full().catch(function(){});},{passive:true});});
//: EACH GESTURE MADE WHILE THEY ARE READ KEPT, IN ITS ORDER, done by whichever read succeeds, before any newer one (Codex's adversarial review of 2fbbbf11: a second gesture,
//: replayed on a button the first drew again, was lost): its act and its column, done on the pane as it then stands
var Q=[];
//: ON THE PANE AS IT THEN STANDS (Codex's adversarial review of 9a3fcfd1: its column removed by a newer setting, the
//: gesture was dropped): the pane shows one column — its own, else the one it shows now
function play(){var q=Q;Q=[];q.forEach(function(x){var b=x.i==null?B.querySelector('.addcol [data-act="'+x.a+'"]')
    :B.querySelector('[data-col="'+x.i+'"] [data-act="'+x.a+'"]')||B.querySelector('[data-col] [data-act="'+x.a+'"]');
  if(b)b.click();});}
//: A FAILED READ KEEPS THEM (Codex's adversarial review of 8f47c491: discarded): read again every 1.5 s, five times at
//: most — then the next gesture, or the pointer on the header, asks again, the ones before it still kept
function again(done,n){full().then(done,function(){if(n<5)setTimeout(function(){again(done,n+1);},1500);else R=null;});}
var R=null;
B.addEventListener("click",function(e){if(!D.full)return;var b=e.target.closest("[data-act]");if(!b)return;
  e.stopImmediatePropagation();e.preventDefault();var c=b.closest("[data-col]");
  Q.push({a:b.dataset.act,i:c?c.dataset.col:null});if(!R){R=1;again(function(){R=null;play();},0);}},true);
//: AND EVERY REDRAW NEEDING A METRIC THE PAGE DOES NOT CARRY (Codex's adversarial review of 88380f19: another device's
//: column adopted at the opening, `fresh`, drawn empty): its facts read first, the rows shown kept until then
function needs(){var sc=C.scope||{},cs=C.columns,k=first(),m={},s=cs[D.only]&&real(cs[D.only])?cs[D.only]:cs[k];
  [s,cs[k]].forEach(function(x){if(!x)return;m[x.metric]=1;(x.where||[]).forEach(function(c){m[c.metric]=1;});});
  (sc.where||[]).forEach(function(c){m[c.metric]=1;});return Object.keys(m);}
function missing(){return D.full&&needs().some(function(x){return D.have.indexOf(x)<0;});}
var draw0=draw;
draw=function(){if(missing()){again(function(){draw0();},0);return;}draw0();};
//: AND THE NEXT ROWS LOADED ON SCROLL (Codex, same review): no ranking from facts the page does not carry — the rows
//: shown stay until the redraw
var ranked0=ranked;
ranked=function(s){return missing()?[]:ranked0(s);};
window.oiColumns.draw=draw;
//: THE MINUTE'S FIGURES READ AGAIN IN PLACE (Vincent, 2026-11-27: « au bout d'un moment la colonne de gauche se vide et
//: affiche data delayed »): an asset's page is never written again, its pane judged the capture it was drawn from past
//: fifteen minutes (`age`) — it reads Markets' facts whole each minute, with their capture's lateness (D4), and draws
//: them as Markets' minute does (`refresh`); a menu open, a setting being saved or the page hidden waits for the next
var FACTS=D.full;
setInterval(function(){if(!FACTS||document.hidden||saving()||(window.oiFilters&&window.oiFilters.busy())
    ||document.querySelector(".cpop,.cscrim"))return;
  fetch(FACTS,{cache:"no-store"}).then(function(r){if(!r.ok)throw r.status;return r.json();}).then(function(j){
    if(!j||!j.facts||saving()||document.querySelector(".cpop,.cscrim"))return;
    F=j.stale?{}:j.facts;D.full=null;D.stale=!!j.stale;D.late_at=j.late_at||null;draw();}).catch(function(){});},60000);
"""
assert SCRIPT.count(_GESTURES) == 1
PANE_SCRIPT = SCRIPT.replace(_GESTURES, _LAZY + _GESTURES)


def per_market(table: dict) -> dict:
    """Every market's values as numbers, their texts, what goes under them and its price text: the heavy part of `data`,
    the same for every page while its table holds (2026-11-04: 0.12 s of a warm asset page)."""
    oi_total = sum((f["oi"] for f in table.values() if f.get("oi") is not None), D(0))
    out = {}
    for coin, f in table.items():
        vals, texts, sh = {}, {}, {}
        for m, spec in METRICS.items():
            for w in spec["windows"] or (None,):
                x = value(f, m, w)
                key = f"{m}|{w or ''}"
                vals[key] = None if x is None else float(x)
                #: THE VALUE AS SHOWN, where it differs, for the script's thresholds (`as_shown`); ranking keeps the value
                if x is not None and as_shown(m, x, w) != x:
                    sh[key] = float(as_shown(m, x, w))
                if x is not None:
                    texts[key] = value_text(m, x, w)
                for src in spec["sources"][1:] if spec["sources"][0] == spec["source"] else ():
                    y = value(f, m, w, src)
                    if y is not None:
                        vals[f"{key}|{src}"], texts[f"{key}|{src}"] = float(y), value_text(m, y, w)
                        if as_shown(m, y, w) != y:
                            sh[f"{key}|{src}"] = float(as_shown(m, y, w))
        under = {m: ui.money_short(f[l]) for m, l in LEVEL.items() if f.get(l) is not None}
        if oi_total and f.get("oi") is not None:
            under["oi"] = pct(f["oi"] / oi_total * 100)
        out[coin] = {"v": vals, "t": texts, "u": under, "type": f["type"], "name": ui.name(coin),
                     "px": ui.price_text(f["mark"]), "sp": _spot_market(coin), **({"s": sh} if sh else {})}
    return out
