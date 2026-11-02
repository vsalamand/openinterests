"""MARKETS IN COLUMNS — manual trade process mandate, revision 6, §0quinquies.1 to .4 (UX-M1 validated by Vincent,
2026-11-02; mock-ups `openinterests-reviews/43-manual-trade-process/ux-m1/`).

A column, pump.fun's: a metric ranks it, highest or lowest first; its header names it with its unit (« Volume % »),
its window or unit beside (« 24h », « %/yr »); then its rows — the asset, its state as a tag, its price under it, the
column's value large on the right, its level small under it. Every market of the latest capture is read by the same
function (`facts`); a market whose ranking value is not read is undetermined and never shown (`status`), kept apart
from one that fails a condition. The product's default set (`DEFAULT`): Open interest $ first, then Volume % · 24h,
Open interest % · 24h, Funding rate %. As many columns as the width holds on a desktop, one on a phone.
"""
from __future__ import annotations

from decimal import Decimal

from . import ui
from .ui import h

D = Decimal

#: EACH METRIC, ITS NAME WITH ITS UNIT AND ITS WINDOW OR UNIT (Vincent, 2026-11-02: units in the titles; Funding as the
#: market shows it, %/h · %/8h · %/yr, on the last rate paid)
METRICS = {
    "oi": {"name": "Open interest $", "window": None},
    "volume_change": {"name": "Volume %", "window": "24h"},
    "oi_change": {"name": "Open interest %", "window": "24h"},
    "funding": {"name": "Funding rate %", "window": "%/yr"},
    "price_change": {"name": "Price %", "window": "24h"},
}
#: THE PRODUCT'S DEFAULT SET (§0quinquies.1): every column without a filter — a filter is the user's choice
DEFAULT = ({"metric": "oi", "order": "highest"}, {"metric": "volume_change", "order": "highest"},
           {"metric": "oi_change", "order": "highest"}, {"metric": "funding", "order": "lowest"})
TOP = 50
#: FUNDING'S UNITS: Hyperliquid's hourly rate, × 8, × a year of hours
FUNDING_HOURS = {"%/h": 1, "%/8h": 8, "%/yr": 24 * 365}
#: A CHANGE'S LEVEL, small and grey under its % (Vincent, 2026-11-02): the open interest, the 24h volume, in dollars
LEVEL = {"oi_change": "oi", "volume_change": "volume"}
SOURCE = "Hyperliquid"
#: A CAPTURE EVERY 5 MINUTES (deploy/openinterests-momentum-capture.timer)
CAPTURE_MS = 5 * 60_000
OI, MARK, FUNDING, DAY_NOTIONAL = 0, 1, 3, 4


def _d(x) -> "Decimal | None":
    return None if x is None else D(str(x))


def _change(now, before) -> "Decimal | None":
    return None if now is None or before is None or before <= 0 else (now / before - 1) * 100


def facts(capture, before=None) -> dict:
    """`{coin: {metric: value or None, "mark": …}}` for every market of `capture` — its open interest in dollars
    (contracts × mark), its 24h volume, its open interest's and volume's change since `before` (`{coin: values}` of
    the capture 24 hours earlier, `capture.ctx_at`), its price's change since Hyperliquid's previous day price, its
    hourly funding. A value not read is None, never zero."""
    ctx = (capture or {}).get("ctx", {})
    prev = (capture or {}).get("prev_day", {})
    out = {}
    for coin, v in ctx.items():
        b = (before or {}).get(coin)
        mark = _d(v[MARK])
        out[coin] = {
            "mark": mark,
            "oi": _d(v[OI]) * mark,
            "volume": _d(v[DAY_NOTIONAL]),
            "oi_change": _change(_d(v[OI]), _d(b[OI]) if b else None),
            "volume_change": _change(_d(v[DAY_NOTIONAL]), _d(b[DAY_NOTIONAL]) if b else None),
            "price_change": _change(mark, _d(prev.get(coin))),
            "funding": _d(v[FUNDING]),
        }
    return out


def status(metric: str, values: dict, conditions=()) -> str:
    """A MARKET AGAINST A COLUMN (§0quinquies.4): « in » (every condition read and held), « failed » (a condition
    read and not held, whatever is unread), « unknown » (none failed, one not read, or the ranking value not read).
    `conditions`: `(metric, test)` pairs, all to hold (AND). UNKNOWN is never FLAT, never shown."""
    held = [None if values.get(m) is None else bool(test(values[m])) for m, test in conditions]
    if False in held:
        return "failed"
    if values.get(metric) is None or None in held:
        return "unknown"
    return "in"


def ranked(table: dict, metric: str, order: str = "highest", conditions=()) -> tuple:
    """`(rows, unknown)`: the markets « in », ranked by `metric` (`order`), then by name; and, apart, the markets left
    undetermined — never shown, never counted on the page."""
    rows, unknown = [], []
    for coin, values in table.items():
        st = status(metric, values, conditions)
        if st == "in":
            rows.append((coin, values))
        elif st == "unknown":
            unknown.append(coin)
    sign = -1 if order == "highest" else 1
    rows.sort(key=lambda x: (sign * x[1][metric], x[0]))
    return rows, sorted(unknown)


def clock(ms_left: int) -> str:
    """« 2:41 »: minutes and seconds left, never negative."""
    sec = max(0, ms_left) // 1000
    return f"{sec // 60}:{sec % 60:02d}"


def pct(x, places="0.1") -> str:
    """« 7.8% », « −13.1% »: the minus spelled, no space before % (Vincent, 2026-11-02)."""
    q = D(str(x)).quantize(D(places))
    return ("−" if q < 0 else "") + f"{abs(q)}%"


def value_text(metric: str, x, *, unit: str = "%/yr") -> str:
    if metric in ("oi", "volume"):
        return ui.money_short(x)
    if metric == "funding":
        return pct(x * FUNDING_HOURS[unit] * 100)
    q = D(str(x)).quantize(D("0.1"))
    arrow = "↑ " if q > 0 else "↓ " if q < 0 else ""
    return arrow + f"{abs(q)}%"


def tone(metric: str, x) -> str:
    if metric in ("oi", "volume") or x is None or x == 0:
        return ""
    return " pos" if x > 0 else " neg"


CHEV = '<svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5"></path></svg>'
FUNNEL = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16l-6 7.5V19l-4-2v-4.5z"></path></svg>'
DOWN = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M6 13l6 6 6-6"></path></svg>'
UP = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 19V5M6 11l6-6 6 6"></path></svg>'


def tag(words: str) -> str:
    """A MARKET'S STATE AS A TAG beside its name (« Manual », « Limit », « Partly filled », « Long », « Short »); a
    short's in red."""
    return f'<span class="stag{" sh" if words == "Short" else ""}">{h(words)}</span>' if words else ""


def row(coin: str, values: dict, *, metric: str, state: str = "", href: "str | None" = None,
        oi_total=None) -> str:
    """A COLUMN'S ROW: logo; the name and its state's tag; the price under them, live; the column's value on the
    right, large, its level small under it — the open interest's share of every market for « Open interest $ »."""
    v = values[metric]
    under = ""
    if metric in LEVEL and values.get(LEVEL[metric]) is not None:
        under = ui.money_short(values[LEVEL[metric]])
    elif metric == "oi" and oi_total:
        under = pct(v / oi_total * 100)
    tag_ = "a" if href else "div"
    return (f'<{tag_} class="row cr"{f" href={chr(34)}{h(href)}{chr(34)}" if href else ""} data-net="main"'
            f' data-coin="{h(coin)}">{ui.logo(coin)}<div class="mid"><div class="name">{ui.name(coin)}{tag(state)}</div>'
            f'<div class="sub cp" data-px>{h(ui.price_text(values["mark"]))}</div></div>'
            f'<div class="end"><div class="px cv{tone(metric, v)}">{h(value_text(metric, v))}</div>'
            + (f'<div class="sub lv">{h(under)}</div>' if under else "") + f'</div></{tag_}>')


def column(table: dict, spec: dict, *, states: dict, hrefs: dict, index: int = 0) -> str:
    """ONE COLUMN: its header — its metric's name and menu, its window or unit, its filter, its order — then its
    first `TOP` rows and its foot (« 24 markets · Hyperliquid », « 50 of 230 · Hyperliquid »)."""
    m, order = spec["metric"], spec.get("order", "highest")
    rows, _unknown = ranked(table, m, order, spec.get("conditions", ()))
    oi_total = sum((v["oi"] for v in table.values() if v.get("oi") is not None), D(0))
    window = METRICS[m]["window"]
    head = (f'<div class="chd"><button type="button" class="ctitle"><span class="ctn">{h(METRICS[m]["name"])}</span>'
            f'{CHEV}</button>'
            + (f'<button type="button" class="dd">{h(window)}{CHEV}</button>' if window else "")
            + '<span class="grow"></span>'
            f'<button type="button" class="cbtn" aria-label="Filter">{FUNNEL}</button>'
            f'<button type="button" class="cbtn srt" aria-label="{"Highest" if order == "highest" else "Lowest"} first">'
            f'{DOWN if order == "highest" else UP}</button></div>')
    body = "".join(row(c, v, metric=m, state=states.get(c, ""), href=hrefs.get(c), oi_total=oi_total)
                   for c, v in rows[:TOP])
    n = len(rows)
    foot = (f"{TOP} of {n}" if n > TOP else f"{n} market{'s' if n != 1 else ''}") + f" · {SOURCE}"
    return f'<section class="rd" data-col="{index}">{head}{body}<div class="rfoot">{h(foot)}</div></section>'


def board(capture, *, before=None, states=None, hrefs=None, specs=DEFAULT, now_ms: "int | None" = None) -> str:
    """MARKETS' BODY: the search, the capture's instant and the next one, then the columns side by side — as many
    as the width holds on a desktop, the first on a phone. Nothing captured yet: the placeholder, never a word."""
    t = (capture or {}).get("t_ms")
    #: « Updated 23:55 · next in 2:41 » (the mock-ups): the capture's instant, Paris, and the next capture's countdown
    nxt = t + CAPTURE_MS if t else None
    when = (f'<span class="cap">Updated {ui.paris(t)} · next in <span id="nextcap" data-at="{nxt}">'
            f'{h(clock(nxt - now_ms) if now_ms is not None else "")}</span></span>' if t else ui.skeleton("span", cls="cap"))
    head = (f'<div class="rhead"><a class="iconbtn" href="search.html" aria-label="Search">{ui.ICON_SEARCH}</a>'
            f'<span class="grow"></span>{when}</div>')
    table = facts(capture, before)
    cols = "".join(column(table, s, states=states or {}, hrefs=hrefs or {}, index=i) for i, s in enumerate(specs))
    return head + f'<div class="board">{cols}</div>'


#: THE COLUMNS' STYLE, the mock-ups' (UX-M1, validated): at 900 px and wider, Markets takes the whole width and shows
#: as many 290-px columns as it holds; under, one column
CSS = """
.page.wide{max-width:none}
.rhead{display:flex;align-items:center;gap:10px;margin:12px 16px 0}.rhead .cap{font-size:13px;color:#9A9A96}
.board{display:grid;grid-template-columns:minmax(0,1fr);margin-top:6px}
.board .rd:not(:first-child){display:none}
.rd{min-width:0;position:relative}
.chd{display:flex;align-items:center;gap:4px;min-width:0;padding:10px 12px 10px 16px;border-bottom:1px solid #1F1F24}
.ctitle{display:inline-flex;align-items:center;gap:6px;min-width:0;max-width:62%;padding:0;border:0;background:none;
 color:#F2F2F0;font:600 15.5px 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer;white-space:nowrap}
.ctn{overflow:hidden;text-overflow:ellipsis;min-width:0}
.chev{width:14px;height:14px;flex:none;stroke:#9A9A96;fill:none;stroke-width:2}
.chd .dd{display:inline-flex;align-items:center;gap:2px;flex:none;margin-left:2px;padding:3px 4px 3px 7px;
 border:1px solid #2A2A30;border-radius:9px;background:#141416;color:#C9C9C5;font:500 12.5px 'IBM Plex Sans',system-ui,sans-serif}
.cbtn{display:inline-flex;align-items:center;justify-content:center;flex:none;width:28px;height:28px;border-radius:10px;
 border:1px solid transparent;background:none}
.cbtn svg{width:19px;height:19px;stroke:#C9C9C5;fill:none;stroke-width:1.8;stroke-linejoin:round}
.cbtn.on{border-color:#4ADE80;background:rgba(74,222,128,.08)}.cbtn.on svg{stroke:#4ADE80}
.row.cr .sub,.row.cr .end{display:block}.row.cr .sub.cp{color:#9A9A96}
.row.cr .px.cv{font-size:16px;font-weight:600}.row.cr .sub.lv{text-align:right;color:#8A8A93;font-size:13px}
.stag{padding:1px 7px;border-radius:6px;background:#1C2A20;color:#4ADE80;font-size:12px;font-weight:600;white-space:nowrap}
.stag.sh{background:#2A1A1E;color:#FB7185}
.rfoot{padding:10px 16px 0;font-size:13px;color:#6E6E6A}
@media(min-width:900px){
 .page.wide{padding:0 12px}
 .board{grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
 .board .rd:not(:first-child){display:block}.board .rd:nth-child(n+4){display:none}
 .row.cr .sub,.row.cr .end{display:block}
}
@media(min-width:1180px){.board{grid-template-columns:repeat(4,minmax(0,1fr))}.board .rd:nth-child(4){display:block}}
"""
