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

from . import ui
from .ui import h

D = Decimal

#: EACH METRIC, ITS NAME WITH ITS UNIT, ITS WINDOWS — the Builder's for the same criterion (`strategies/document.py`),
#: those the capture reads; Funding its display units instead, the market's standards (%/h Hyperliquid's, %/8h
#: Binance's, %/yr annualised), on the last rate paid; Open interest $ its asset type instead (Hyperliquid's own
#: categories, `perpCategories`)
METRICS = {
    "oi": {"name": "Open interest $", "windows": ()},
    "volume_change": {"name": "Volume %", "windows": ("24h",)},
    "oi_change": {"name": "Open interest %", "windows": ("1h", "4h", "24h", "72h")},
    "funding": {"name": "Funding rate %", "windows": ("%/h", "%/8h", "%/yr")},
    "price_change": {"name": "Price %", "windows": ("24h",)},
}
WINDOW_MS = {"1h": 3_600_000, "4h": 4 * 3_600_000, "24h": 24 * 3_600_000, "72h": 72 * 3_600_000}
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
TOP = 50
MAX_COLUMNS, MAX_CONDITIONS, MAX_NAME = 8, 4, 32
#: A CHANGE'S LEVEL, small and grey under its % (Vincent, 2026-11-02): the open interest, the 24h volume, in dollars
LEVEL = {"oi_change": "oi", "volume_change": "volume"}
SOURCE = "Hyperliquid"
#: A CAPTURE EVERY 5 MINUTES (deploy/openinterests-momentum-capture.timer)
CAPTURE_MS = 5 * 60_000
OI, MARK, FUNDING, DAY_NOTIONAL = 0, 1, 3, 4


# -- the facts ---------------------------------------------------------------------------------------------------

def _d(x) -> "Decimal | None":
    return None if x is None else D(str(x))


def _change(now, before) -> "Decimal | None":
    return None if now is None or before is None or before <= 0 else (now / before - 1) * 100


def category_of(coin: str, categories: dict) -> str:
    """A market's asset type, Hyperliquid's word; a first-DEX market it does not list is Crypto; unlisted elsewhere,
    None — never guessed."""
    got = (categories or {}).get(coin)
    if got:
        return CATEGORY.get(str(got).lower())
    return "Crypto" if ":" not in coin else None


def facts(capture, bases=None) -> dict:
    """`{coin: {...}}` for every market of `capture`: its mark, its open interest in dollars (contracts × mark), its
    24h volume, its hourly funding, its type; and each window's change — the open interest's against the capture that
    window earlier (`bases`, `{"1h": {coin: values}, …}`, `capture.ctx_at`), the 24h volume's against the capture 24
    hours earlier, the price's against Hyperliquid's previous day price. A value not read is None, never zero."""
    ctx = (capture or {}).get("ctx", {})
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
            "volume_change": {"24h": _change(vol, base("24h", DAY_NOTIONAL))},
            "price_change": {"24h": _change(mark, _d(prev.get(coin)))},
        }
    return out


def value(f: dict, metric: str, window: "str | None" = None) -> "Decimal | None":
    """A market's value for a column, in the column's unit: dollars, a %, Funding's rate in its display unit."""
    if metric in ("oi", "volume"):
        return f.get(metric)
    if metric == "funding":
        return None if f.get("funding") is None else f["funding"] * FUNDING_HOURS[window or "%/yr"] * 100
    return (f.get(metric) or {}).get(window or METRICS[metric]["windows"][-1])


# -- the conditions ----------------------------------------------------------------------------------------------

def number(text) -> "Decimal | None":
    """A typed value: « 50 », « −2.5 », « 300M », « 1.2B », « 800K »; None when it is no number."""
    s = str(text or "").strip().replace("−", "-").replace(",", "").replace("$", "").replace("%", "")
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*([KMBkmb]?)", s)
    if not m:
        return None
    try:
        x = D(m.group(1))
    except InvalidOperation:
        return None
    return x * {"": 1, "K": 10 ** 3, "M": 10 ** 6, "B": 10 ** 9}[m.group(2).upper()]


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
        out.append((spec["metric"], spec.get("window"), f["op"], f["v"]))
    for c in spec.get("where") or ():
        out.append((c["metric"], c.get("window"), c["op"], c["v"]))
    return out


def status(f: dict, spec: dict) -> str:
    """A MARKET AGAINST A COLUMN (§0quinquies.4): « in » (every condition read and held), « failed » (a condition
    read and not held, whatever is unread), « unknown » (none failed, one not read, or the ranking value not read).
    UNKNOWN is never FLAT, never shown. Open interest $'s asset type keeps only its markets."""
    if spec["metric"] == "oi" and spec.get("type", "All") != "All" and f.get("type") != spec["type"]:
        return "failed"
    held = []
    for metric, window, op, v in conditions_of(spec):
        x = value(f, metric, window)
        held.append(None if x is None else holds(x, op, v))
    if False in held:
        return "failed"
    if value(f, spec["metric"], spec.get("window")) is None or None in held:
        return "unknown"
    return "in"


def ranked(table: dict, spec: dict) -> tuple:
    """`(rows, unknown)`: the markets « in », ranked by the column's metric and window (its order), then by name; and,
    apart, the markets left undetermined — never shown, never counted on the page."""
    rows, unknown = [], []
    for coin, f in table.items():
        st = status(f, spec)
        if st == "in":
            rows.append((coin, f))
        elif st == "unknown":
            unknown.append(coin)
    sign = -1 if spec.get("order", "highest") == "highest" else 1
    rows.sort(key=lambda x: (sign * value(x[1], spec["metric"], spec.get("window")), x[0]))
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
            out["window"] = w if w in METRICS[metric]["windows"] else METRICS[metric]["windows"][-1]
    return out


def clean(doc) -> dict:
    """The configuration as kept: its columns, each a known metric, a window it has, an order, an optional filter on
    its own metric, its conditions (at most four, AND) and its name — a name only with a condition (Vincent,
    2026-11-02: a name only for a combined column); and the column the phone shows. Anything else is refused."""
    cols = (doc or {}).get("columns")
    if not isinstance(cols, list) or not 1 <= len(cols) <= MAX_COLUMNS:
        raise ValueError(f"between 1 and {MAX_COLUMNS} columns")
    out = []
    for c in cols:
        if not isinstance(c, dict) or c.get("metric") not in METRICS:
            raise ValueError("a column without a known metric")
        m = c["metric"]
        col = {"metric": m, "order": "lowest" if c.get("order") == "lowest" else "highest"}
        wins = METRICS[m]["windows"]
        if wins:
            col["window"] = c.get("window") if c.get("window") in wins else wins[-1]
        if m == "oi":
            col["type"] = c.get("type") if c.get("type") in TYPES else "All"
        if c.get("filter"):
            col["filter"] = _clean_cond(c["filter"], own=m)
        where = [_clean_cond(x) for x in (c.get("where") or [])]
        if len(where) > MAX_CONDITIONS:
            raise ValueError(f"at most {MAX_CONDITIONS} conditions")
        if where:
            col["where"] = where
            name = " ".join(str(c.get("name") or "").split())[:MAX_NAME]
            if name:
                col["name"] = name
        out.append(col)
    phone = (doc or {}).get("phone", 0)
    return {"columns": out, "phone": phone if isinstance(phone, int) and 0 <= phone < len(out) else 0}


def default() -> dict:
    return {"columns": [dict(c) for c in DEFAULT], "phone": 0}


def load(root) -> dict:
    """The user's columns, as kept in `profile.json`; the product's default set when none is kept or what is kept
    no longer reads."""
    from . import profile
    try:
        return clean((profile._doc(root) or {}).get("markets"))
    except (ValueError, TypeError, AttributeError, OSError):
        return default()


def save(root, doc, *, at_ms: int) -> dict:
    """Keep the configuration in `profile.json`, beside the other settings, nowhere else; refused unread."""
    from pathlib import Path
    from . import profile
    got = dict(clean(doc), set_at_ms=int(at_ms))
    profile._atomic(Path(root) / profile.PROFILE, {**profile._doc(root), "markets": got})
    return got


# -- the page ------------------------------------------------------------------------------------------------------

def clock(ms_left: int) -> str:
    """« 2:41 »: minutes and seconds left, never negative."""
    sec = max(0, ms_left) // 1000
    return f"{sec // 60}:{sec % 60:02d}"


def pct(x, places="0.1") -> str:
    """« 7.8% », « −13.1% »: the minus spelled, no space before % (Vincent, 2026-11-02)."""
    q = D(str(x)).quantize(D(places))
    return ("−" if q < 0 else "") + f"{abs(q)}%"


def value_text(metric: str, x) -> str:
    if metric in ("oi", "volume"):
        return ui.money_short(x)
    if metric == "funding":
        return pct(x)
    q = D(str(x)).quantize(D("0.1"))
    return ("↑ " if q > 0 else "↓ " if q < 0 else "") + f"{abs(q)}%"


def tone(metric: str, x) -> str:
    if metric in ("oi", "volume") or x is None or x == 0:
        return ""
    return " pos" if x > 0 else " neg"


def title(spec: dict) -> str:
    """A column's title: its name if it has one, else its metric's (§0quinquies.3)."""
    return spec.get("name") or METRICS[spec["metric"]]["name"]


def window_word(spec: dict) -> "str | None":
    """What the header's drop-down says: the window or unit; Open interest $'s type; a named column's metric with it,
    its value's meaning kept visible (the second independent review)."""
    w = spec.get("type", "All") if spec["metric"] == "oi" else spec.get("window")
    return f'{METRICS[spec["metric"]]["name"]} · {w}' if spec.get("name") else w


CHEV = '<svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5"></path></svg>'
FUNNEL = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16l-6 7.5V19l-4-2v-4.5z"></path></svg>'
DOWN = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M6 13l6 6 6-6"></path></svg>'
UP = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 19V5M6 11l6-6 6 6"></path></svg>'


def tag(words: str) -> str:
    """A MARKET'S STATE AS A TAG beside its name (« Manual », « Limit », « Partly filled », « Long », « Short »); a
    short's in red."""
    return f'<span class="stag{" sh" if words == "Short" else ""}">{h(words)}</span>' if words else ""


def row(coin: str, f: dict, *, spec: dict, state: str = "", href: "str | None" = None, oi_total=None) -> str:
    """A COLUMN'S ROW: logo; the name and its state's tag; the price under them, live; the column's value on the
    right, large, its level small under it — the open interest's share of every market for « Open interest $ »."""
    m = spec["metric"]
    v = value(f, m, spec.get("window"))
    under = ""
    if m in LEVEL and f.get(LEVEL[m]) is not None:
        under = ui.money_short(f[LEVEL[m]])
    elif m == "oi" and oi_total:
        under = pct(v / oi_total * 100)
    tag_ = "a" if href else "div"
    return (f'<{tag_} class="row cr"{f" href={chr(34)}{h(href)}{chr(34)}" if href else ""} data-net="main"'
            f' data-coin="{h(coin)}">{ui.logo(coin)}<div class="mid"><div class="name">{ui.name(coin)}{tag(state)}</div>'
            f'<div class="sub cp" data-px>{h(ui.price_text(f["mark"]))}</div></div>'
            f'<div class="end"><div class="px cv{tone(m, v)}">{h(value_text(m, v))}</div>'
            + (f'<div class="sub lv">{h(under)}</div>' if under else "") + f'</div></{tag_}>')


def column(table: dict, spec: dict, *, states: dict, hrefs: dict, index: int = 0, phone: bool = False) -> str:
    """ONE COLUMN: its header — its title and menu, its window or unit, its filter (outlined when it filters), its
    order — then its first `TOP` rows and its foot (« 24 markets · Hyperliquid », « 50 of 230 · Hyperliquid »). A
    named column keeps its title's line whole, its drop-down under it."""
    rows, _unknown = ranked(table, spec)
    oi_total = sum((f["oi"] for f in table.values() if f.get("oi") is not None), D(0))
    order = spec.get("order", "highest")
    w = window_word(spec)
    dd = f'<button type="button" class="dd" data-act="window">{h(w)}{CHEV}</button>' if w else ""
    named = bool(spec.get("name"))
    head = (f'<div class="chd{" named" if named else ""}"><button type="button" class="ctitle" data-act="menu">'
            f'<span class="ctn">{h(title(spec))}</span>{CHEV}</button>' + ("" if named else dd)
            + '<span class="grow"></span>'
            f'<button type="button" class="cbtn{" on" if spec.get("filter") else ""}" data-act="filter" aria-label="Filter">'
            f'{FUNNEL}</button>'
            f'<button type="button" class="cbtn srt" data-act="order" aria-label="{"Highest" if order == "highest" else "Lowest"} first">'
            f'{DOWN if order == "highest" else UP}</button></div>' + (f'<div class="chd2">{dd}</div>' if named else ""))
    body = "".join(row(c, f, spec=spec, state=states.get(c, ""), href=hrefs.get(c), oi_total=oi_total)
                   for c, f in rows[:TOP])
    n = len(rows)
    foot = (f"{TOP} of {n}" if n > TOP else f"{n} market{'s' if n != 1 else ''}") + f" · {SOURCE}"
    return (f'<section class="rd{" ph" if phone else ""}" data-col="{index}">{head}{body}'
            f'<div class="rfoot">{h(foot)}</div></section>')


def board(capture, *, bases=None, states=None, hrefs=None, config=None, now_ms: "int | None" = None) -> str:
    """MARKETS' BODY: the search, the capture's instant and the next one, then the columns side by side — as many
    as the width holds on a desktop, the phone's column alone on a phone. Nothing captured yet: the placeholder,
    never a word."""
    config = config or default()
    t = (capture or {}).get("t_ms")
    #: « Updated 23:55 · next in 2:41 » (the mock-ups): the capture's instant, Paris, and the next capture's countdown
    nxt = t + CAPTURE_MS if t else None
    when = (f'<span class="cap">Updated {ui.paris(t)} · next in <span id="nextcap" data-at="{nxt}">'
            f'{h(clock(nxt - now_ms) if now_ms is not None else "")}</span></span>' if t else ui.skeleton("span", cls="cap"))
    head = (f'<div class="rhead"><a class="iconbtn" href="search.html" aria-label="Search">{ui.ICON_SEARCH}</a>'
            f'<span class="grow"></span>{when}</div>')
    table = facts(capture, bases)
    cols = "".join(column(table, s, states=states or {}, hrefs=hrefs or {}, index=i, phone=i == config["phone"])
                   for i, s in enumerate(config["columns"]))
    add = ('<div class="rd addcol"><button type="button" data-act="add">+ Column</button></div>'
           if len(config["columns"]) < MAX_COLUMNS else "")
    return (head + f'<div class="board">{cols}{add}</div>'
            + data(table, config, states=states or {}, hrefs=hrefs or {}))


#: THE COLUMNS' STYLE, the mock-ups' (UX-M1, validated): at 900 px and wider, Markets takes the whole width and shows
#: as many columns as it holds — three from 900 px, four from 1180 px, five from 1500 px —; under, the phone's column
CSS = """
.wrap:has(.page.wide){max-width:none}.page.wide{max-width:none}
.rhead{display:flex;align-items:center;gap:10px;margin:12px 16px 0}.rhead .cap{font-size:13px;color:#9A9A96}
.board{display:grid;grid-template-columns:minmax(0,1fr);margin-top:6px}
.board>.rd{display:none}.board>.rd.ph{display:block}
.rd{min-width:0;position:relative}
.chd{display:flex;align-items:center;gap:4px;min-width:0;padding:10px 12px 10px 16px;border-bottom:1px solid #1F1F24}
.chd.named{border-bottom:0;padding-bottom:2px}.chd.named .ctitle{max-width:78%}
.chd2{display:flex;padding:0 12px 8px 14px;border-bottom:1px solid #1F1F24}
.ctitle{display:inline-flex;align-items:center;gap:6px;min-width:0;max-width:62%;padding:0;border:0;background:none;
 color:#F2F2F0;font:600 15.5px 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer;white-space:nowrap}
.ctn{overflow:hidden;text-overflow:ellipsis;min-width:0}
.chev{width:14px;height:14px;flex:none;stroke:#9A9A96;fill:none;stroke-width:2}
.chd .dd,.chd2 .dd{display:inline-flex;align-items:center;gap:2px;flex:none;margin-left:2px;padding:3px 4px 3px 7px;
 border:1px solid #2A2A30;border-radius:9px;background:#141416;color:#C9C9C5;font:500 12.5px 'IBM Plex Sans',system-ui,sans-serif;
 cursor:pointer}
.chd2 .dd{margin-left:0}
.cbtn{display:inline-flex;align-items:center;justify-content:center;flex:none;width:28px;height:28px;border-radius:10px;
 border:1px solid transparent;background:none;cursor:pointer}
.cbtn svg{width:19px;height:19px;stroke:#C9C9C5;fill:none;stroke-width:1.8;stroke-linejoin:round}
.cbtn.on{border-color:#4ADE80;background:rgba(74,222,128,.08)}.cbtn.on svg{stroke:#4ADE80}
.row.cr .sub,.row.cr .end{display:block}.row.cr .sub.cp{color:#9A9A96}
.row.cr .px.cv{font-size:16px;font-weight:600}.row.cr .sub.lv{text-align:right;color:#8A8A93;font-size:13px}
.stag{padding:1px 7px;border-radius:6px;background:#1C2A20;color:#4ADE80;font-size:12px;font-weight:600;white-space:nowrap}
.stag.sh{background:#2A1A1E;color:#FB7185}
.rfoot{padding:10px 16px 0;font-size:13px;color:#6E6E6A}
.board>.rd.addcol{text-align:center;padding-top:14px}
.addcol button{min-height:44px;padding:0 16px;border-radius:12px;border:1px dashed #3A3A42;background:none;color:#C9C9C5;
 font:500 14.5px 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
@media(min-width:900px){
 .page.wide{padding:0 12px}
 .board{grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
 .board>.rd:nth-child(-n+3){display:block}.board>.rd.ph:nth-child(n+4){display:none}
}
@media(min-width:1180px){.board{grid-template-columns:repeat(4,minmax(0,1fr))}.board>.rd:nth-child(4){display:block}}
@media(min-width:1500px){.board{grid-template-columns:repeat(5,minmax(0,1fr))}.board>.rd:nth-child(5){display:block}}
"""


def data(table: dict, config: dict, *, states: dict, hrefs: dict) -> str:
    """WHAT THE PAGE'S SCRIPT REDRAWS FROM (lot 5): the facts, the configuration, the states — as JSON in the page."""
    def j(x):
        return None if x is None else float(x)
    rows = {c: {"mark": j(f["mark"]), "oi": j(f["oi"]), "volume": j(f["volume"]), "funding": j(f["funding"]),
                "type": f["type"], **{m: {w: j(x) for w, x in f[m].items()} for m in ("oi_change", "volume_change",
                                                                                    "price_change")}}
            for c, f in table.items()}
    doc = json.dumps({"facts": rows, "config": config, "states": states, "hrefs": hrefs}, separators=(",", ":"))
    safe = doc.replace("</", "<\\/")
    return f'<script id="oidata" type="application/json">{safe}</script>'
