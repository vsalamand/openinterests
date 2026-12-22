"""THE HOME (framing `openinterests-reviews/107-app-pages`: `SYSTEM.md`, `BUILD-NOTES.md`, the mock-ups validated by Vincent
on 2026-12-22). One page, one period, three blocks:

- THE STRIP (`oi_block`): the open interest of Hyperliquid's perp markets, its change over the page's period, and what it
  is made of — BTC, other crypto, TradFi —, from the capture's own files (`market/home_oi.py`); the page's only period.
- THE WATCHLIST (`watch_block`, the account's part): the starred markets in their order, Markets' figures at the page's
  period, the nearest level within 1 %, the event alive on a market (`spotting.live.marks`), the star that takes it out;
  the mini-curve read by the browser. No block for a visitor or an empty list.
- FIVE LISTS (`cards`), a theme each: every list the account kept in Markets behind the theme's title, ranked by Markets'
  own function (`columns.ranked`: its themes, its scope, its filters — never a Home's filter). `All`, Levels' and Movers'
  view of their lists, is the Home's and is never saved. Trend is read on its own units whatever the period
  (`columns.FIXED_VIEWS`). An arrow opens Markets on the list, the period and the account's types.

A COMMON PAGE (plan A3): the same bytes for everybody, rendered each minute (`pages.home`) at the product's setting; the
account's part (`part`, `/api/home/part`) puts its watchlist and its lists in place, blurred until then; a visitor's
period reads the product's setting (`/api/home/markets`). Nothing moves when the part arrives: the watchlist's place and
the lists' number of rows are held by the browser's own count of it (`oi.home.w`, never a figure).

ONE ROW PER MARKET, one markup for a computer and a phone: the style alone lays it out (900 px), and keeps five or eight
rows of the ten sent. A list behind its title travels inert (`<template>`): opening it asks nothing."""
from __future__ import annotations

import json
import re
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlencode

from openinterests.app import columns as cl
from openinterests.app import ui
from openinterests.app.ui import h
from openinterests.market.capture import MARK, OI

D = Decimal
#: THE PAGE'S PERIODS, Markets' own
TIMEFRAMES = cl.TIMEFRAMES
#: THE SHARE OF THE TOTAL A MARKET HELD BY ONE CAPTURE ALONE MAY WEIGH before its change is unknown
UNPAIRED = D("0.005")
#: THE ROWS A LIST SENDS: a phone's without a watchlist, the most any width shows
ROWS = 10
#: BESIDE A WATCHLIST, the most any width shows
FEWER = 7
#: A THEME WITHOUT « ALL » OPENS ON ITS FIRST LIST WITH THIS MANY ROWS, else its fullest
FILL = 5
NONE = "None right now"
NA = '<span class="na">N/A</span>'
#: A FIGURE NOT READ YET, OR LATE: its place, blurred, never a figure
WAIT = '<span class="wt" aria-hidden="true">{}</span>'
#: ONE NAME PER FIGURE (BUILD-NOTES, « Names of figures »); its word on a phone's second line
FIGURES = {"price_change": "Change", "rsi": "RSI", "adx": "ADX", "volatility": "Volatility", "volume_usd": "Volume",
           "volume_x": "Rel. volume", "volume_change": "Volume %", "volume_spot": "Volume spot",
           "spot_volume_change": "Volume spot %", "oi": "Open interest", "oi_change": "OI %", "funding": "Funding APR",
           "spot_cvd": "CVD spot $", "cvd_perps": "CVD perps $", "spot_cvd_pct": "CVD spot %",
           "cvd_perps_pct": "CVD perps %"}
SHORT = {"volume_usd": "Vol", "oi_change": "OI", "funding": "APR", "volume_x": "Rel. vol"}
#: THE FIGURES A PERIOD CHANGES: their head says it
DATED = ("price_change", "oi_change", "volume_usd", "volume_x", "volume_change", "volume_spot", "spot_volume_change",
         "spot_cvd", "cvd_perps", "spot_cvd_pct", "cvd_perps_pct")
#: THE FIGURES WRITTEN IN GREEN AND RED: a change and a flow; the rest is white
TONED = ("price_change", "oi_change", "spot_volume_change", "spot_cvd", "cvd_perps", "spot_cvd_pct", "cvd_perps_pct")
#: THE LISTS' NAMES AS SHOWN: the saved name never changes, a name the user typed is his
SAY = {"Previous day": "Prev day", "Previous week": "Prev week", "Previous month": "Prev month",
       "Quarter · Year": "Quarter, year", "Uptrend · 1D": "Uptrend 1d", "Downtrend · 1D": "Downtrend 1d",
       "Overbought · 4H": "Overbought 4h", "Oversold · 4H": "Oversold 4h", "OI rising as price rises": "New longs",
       "OI rising as price falls": "New shorts", "OI falling as price rises": "Short covering",
       "OI falling as price falls": "Long liquidation"}
#: A LEVEL'S PERIOD; a quarter's and a year's is in the level's own name (`columns.period_words`)
PERIODS = {"day": "Prev day", "week": "Prev week", "month": "Prev month"}
#: THE SAME LEVELS AS SPOTTING NAMES THEM (`spotting.texts.mark`)
EVENT_LEVELS = {"PDH": "Prev day High", "PDL": "Prev day Low", "PWH": "Prev week High", "PWL": "Prev week Low",
                "PMH": "Prev month High", "PML": "Prev month Low"}
#: « ALL », A VIEW OF A THEME'S LISTS
ALL = {"levels": {"metric": "oi_change", "order": "largest"}, "movers": {"metric": "price_change", "order": "largest"}}
#: TREND'S OWN CANDLES, where the list does not say its
FIXED_UNITS = {"rsi": "4h", "adx": "1D"}


def _icon(path: str, cls: str = "") -> str:
    return f'<svg class="hi{cls}" viewBox="0 0 24 24" aria-hidden="true"><path d="{path}"/></svg>'


CHEV, CHEVR, CHECK, ARROW = (_icon("M7 10l5 5 5-5"), _icon("M10 7l5 5-5 5"), _icon("M5 12.5l4.5 4.5L19 7.5"),
                             _icon("M12 5v14M6 13l6 6 6-6", " ar"))
STAR = _icon("M12 3.8l2.5 5.1 5.6.8-4.05 3.95.96 5.6L12 16.6l-5.01 2.65.96-5.6L3.9 9.7l5.6-.8z")


# -- figures -----------------------------------------------------------------------------------------------------------

def _half_up(x, places: str) -> Decimal:
    return D(x).quantize(D(places), rounding=ROUND_HALF_UP)


def usd_b(x) -> str:
    """« $8.84B »: dollars in billions, two decimals."""
    return f"${_half_up(D(x) / 10 ** 9, '0.01')}B"


def _tone(metric: str, x, window=None) -> str:
    return cl.tone(metric, cl.as_shown(metric, x, window)).strip() if metric in TONED else ""


def _figure(f: "dict | None", metric: str, window: "str | None", source: "str | None" = None) -> tuple:
    """`(text, tone)` of a market's figure, Markets' own text (`columns.value_text`); `(None, "")` unread."""
    window = "%/yr" if metric == "funding" else window
    x = cl.value(f, metric, window, source) if f else None
    if x is None:
        return None, ""
    return cl.value_text(metric, x, window), _tone(metric, x, window)


def _na(f: "dict | None", metric: str) -> str:
    """NOT READ: « N/A »; nothing where a market has no spot of its own (a stock, an index)."""
    return "" if "spot" in metric and f and f.get("type") not in (None, "Crypto") else NA


def _name(coin: str) -> str:
    """The market's name, cut with an ellipsis where the row is short, its dex's badge whole."""
    dex = f'<span class="dex">{h(coin.split(":")[0])}</span>' if ":" in coin else ""
    return f'<b class="tk">{h(ui.short(coin))}</b>{dex}'


# -- the levels --------------------------------------------------------------------------------------------------------

def level_period(f: dict, group: str) -> "str | None":
    """THE PERIOD OF A GROUP'S NEAREST LEVEL (`columns.near_level`'s own choice: the longer one on a tie)."""
    best, mark = None, f.get("mark")
    for p in reversed(cl.LEVEL_GROUPS[group]):
        for key in ("period_high", "period_low"):
            edge = (f.get(key) or {}).get(p)
            if edge and mark is not None and (best is None or abs(mark - edge) < best[0]):
                best = (abs(mark - edge), p)
    return best and best[1]


def near(f: dict, groups=cl.LEVEL_GROUPS) -> "str | None":
    """The nearest level within `columns.LEVEL_PCT` among `groups`, the longer period on a tie; None without one."""
    got = [((f.get("lvl") or {})[g]["x"], -i, g) for i, g in enumerate(cl.LEVEL_GROUPS)
           if g in groups and (f.get("lvl") or {}).get(g)]
    got = [x for x in got if x[0] <= D(cl.LEVEL_PCT)]
    return min(got)[2] if got else None


def level_words(f: dict, group: "str | None", listed: "str | None" = None) -> str:
    """« 0.1% under Prev day High »; in the list that carries the period's name, « 0.1% under High »; a distance written
    0.0 % is « At »."""
    lv = (f.get("lvl") or {}).get(group)
    if not lv:
        return ""
    said = lv["l"] if group not in PERIODS or listed == PERIODS[group] else f'{PERIODS[group]} {lv["l"]}'
    return f'<i class="lab">{h("At" if lv["x"] == 0 else lv["n"])}</i> {h(said)}'


def _pct(x) -> str:
    return f"{float(x) * 100:.1f}".rstrip("0").rstrip(".") + "%"


#: THE RANGE'S DRAWING: the low at 24 % of its width, the high at 76 %; outside, 24 % of the width is 1 % of the price
END = D("0.24")


def range_drawing(f: dict, group: "str | None") -> str:
    """THE PRICE IN ITS LEVEL'S PERIOD: its low and its high, the level's own marked, the stretch between it and the price;
    nothing further out than 1 % — the words say it."""
    lv, p = (f.get("lvl") or {}).get(group), level_period(f, group) if group else None
    lo, hi, m = (f.get("period_low") or {}).get(p), (f.get("period_high") or {}).get(p), f.get("mark")
    if not lv or not lo or not hi or not 0 < lo < hi:
        return ""
    x = (1 - END + (m / hi - 1) * 100 * END if m > hi else END - (1 - m / lo) * 100 * END if m < lo
         else END + (m - lo) / (hi - lo) * (1 - 2 * END))
    #: 1 % JUDGED AS SHOWN, as the lists judge it: « 1.0% over » is drawn, at the end
    if not 0 <= x <= 1:
        if lv["x"] > 1:
            return ""
        x = max(D(0), min(D(1), x))
    high = lv["l"].endswith("High")
    e = 1 - END if high else END
    return (f'<s style="left:{_pct(min(x, e))};width:{_pct(abs(x - e))}"></s><i{"" if high else " class=on"}></i>'
            f'<i class="hg{" on" if high else ""}"></i><b style="left:{_pct(x)}"></b>')


def _drawing(f: dict, view: str, spec: dict, tf: str) -> str:
    """A PHONE'S DRAWING: Trend, the RSI between 0 and 100 and its two extremes; a CVD in percent, its side of zero."""
    if view == "trend":
        x = cl.value(f, "rsi", "4h")
        return "" if x is None else (f'<span class="hrg rs"><i{" class=on" if x <= 30 else ""}></i>'
                                     f'<i class="hg{" on" if x >= 70 else ""}"></i><b style="left:{_pct(x / 100)}"></b></span>')
    if spec["metric"] not in ("spot_cvd_pct", "cvd_perps_pct"):
        return ""
    x = cl.value(f, spec["metric"], tf, spec.get("source"))
    if x is None:
        return ""
    w = max(D("0.015"), min(D("0.48"), abs(x) / 16 * D("0.48")))
    return f'<span class="hfl"><i class="{"neg" if x < 0 else "pos"}" style="width:{_pct(w)}"></i></span>'


# -- open interest -----------------------------------------------------------------------------------------------------

def total_changes(cap: "dict | None", bases: "dict | None") -> dict:
    """`{period: percent or None}`: THE TOTAL AGAINST ITSELF ONE PERIOD AGO, contracts times price over every market of
    two captures — `bases`, the one kept within ten minutes of each period's start (`columns.bases`), each market's own
    change beside it. None without that capture, or when the markets only one of the two holds weigh `UNPAIRED` of the
    total: a dex not read is not a fall."""
    dollars = lambda ctx: {c: D(v[OI]) * D(v[MARK]) for c, v in (ctx or {}).items()}               # noqa: E731
    now, out = dollars((cap or {}).get("ctx")), dict.fromkeys(TIMEFRAMES)
    total = sum(now.values())
    for w in TIMEFRAMES:
        was = dollars((bases or {}).get(w))
        alone = sum((now.get(c) or was.get(c) for c in now.keys() ^ was.keys()), D(0))
        if total and sum(was.values()) and alone < UNPAIRED * total:
            out[w] = (total / sum(was.values()) - 1) * 100
    return out


def periods(tf: str) -> str:
    return '<span class="htf" role="group" aria-label="Period">' + "".join(
        f'<button type="button" data-tf="{t}" aria-pressed="{"true" if t == tf else "false"}">{t}</button>'
        for t in TIMEFRAMES) + "</span>"


INFO = ('<template id="hoinfo" data-label="About open interest"><b>Open interest on Hyperliquid</b>'
        '<p>Its perp markets only, all of them, in dollars.</p>'
        '<p>TradFi: stocks, indices, commodities, FX, pre-IPO, rates.</p></template>')


def _late(late: bool) -> str:
    return f'<span class="hlate" role="status">{"Data delayed" if late else ""}</span>'


def oi_block(win: dict, *, changes: "dict | None" = None, tf: str = "24h", late: bool = False) -> str:
    """THE STRIP: the total, its change over each period (the style shows the page's), its three parts on one bar, the
    page's period. Late: each figure's place blurred; not read: « N/A »."""
    usd = {k: v[-1] for k, v in ((win or {}).get("usd") or {}).items() if v and v[-1] is not None}
    total, crypto, btc = usd.get("Total"), usd.get("Crypto"), usd.get("BTC")
    parts = (("BTC", btc), ("Other crypto", crypto - btc if crypto is not None and btc is not None else None),
             ("TradFi", usd.get("TradFi")))
    said = lambda x, place: WAIT.format(place) if late else x if x is not None else NA           # noqa: E731
    bar = ""
    for k, x in parts:
        share = D(x) / D(total) * 100 if x is not None and total else None
        pct = f"{_half_up(share, '0.1')}%" if share is not None else None
        bar += (f'<div style="flex:{_half_up(share, "0.1") if share is not None else 1} 1 0"><span class="k"><i class="lab">'
                f'{k}</i><span class="usd">{said(usd_b(x) if x is not None else None, "$0.00B")}</span><span>'
                f'{said(pct, "00.0%")}</span></span></div>')
    tone = lambda x: "" if late or not x else _tone("oi_change", x)                               # noqa: E731
    chg = "".join(f'<em data-w="{w}" class="{tone(x)}">'
                  f'{said(cl.value_text("oi_change", x) if x is not None else None, "+0.0%")}</em>'
                  for w, x in (changes or dict.fromkeys(TIMEFRAMES)).items())
    return (f'<section class="hoi{" old" if late else ""}" id="hoi"><h2 class="lab">Open interest</h2><button type="button" class="hii" '
            f'data-sheet="hoinfo" aria-haspopup="dialog" aria-label="About open interest">{ui.ICON_INFO}</button>'
            f'<b class="tot">{said(usd_b(total) if total else None, "$00.00B")}</b>{chg}<div class="split">{bar}</div>'
            f'{_late(late)}{periods(tf)}{INFO}</section>')


# -- the five lists ----------------------------------------------------------------------------------------------------

def _slug(text: str) -> str:
    """A list's name in Markets' address (`columns.SCRIPT`, `colOf`): its saved title's first words, one word."""
    return re.sub(r"[^a-z0-9]+", "-", text.split(" · ")[0].lower()).strip("-")


def markets_href(view: str, col: str, types, tf: str) -> str:
    """WHERE A LIST'S ARROW LEADS: Markets on its theme, its list and the page's period, with the account's types — read
    for the visit, nothing saved."""
    return "/markets/?" + urlencode([("theme", view), ("col", col), ("tf", tf), *(("type", t) for t in types)])


def list_rows(table: dict, spec: dict, *, scope: dict, cats: bool) -> tuple:
    """`(rows, read)`: a list AS MARKETS RANKS IT (`columns.ranked`); `read`, a market of the scope read at all — none
    read is UNKNOWN, never « None right now »."""
    rows, unknown = cl.ranked(table, spec, scope=scope, cats_read=cats)
    if rows:
        return rows, True
    judged = sum(1 for f in table.values() if cl.admit(f, scope, cats_read=cats) != "failed")
    return [], judged > len(unknown)


def all_rows(table: dict, view: str, got: list, *, scope: dict, cats: bool) -> tuple:
    """`(rows, read)` OF « ALL »: Levels', the markets its lists hold; Movers', every one the scope admits. `got`, the
    theme's lists, `[(spec, rows, read)]`."""
    if view == "levels":
        seen, read = {c: f for _s, rows, _r in got for c, f in rows}, any(r for _s, _rows, r in got)
    else:
        seen = {c: f for c, f in table.items() if cl.admit(f, scope, cats_read=cats) == "in"}
        read = bool(seen)
    m, w = ALL[view]["metric"], scope.get("tf") or "24h"
    rows = [(c, f, cl.value(f, m, w)) for c, f in seen.items()]
    rows = sorted((r for r in rows if r[2] is not None), key=lambda r: (-abs(r[2]), r[0]))
    return [(c, f) for c, f, _x in rows], read and (bool(rows) or not seen)


def _window(view: str, metric: str, spec: dict, tf: str) -> "str | None":
    """THE WINDOW A FIGURE IS READ ON: Trend's own candles; else the list's at the page's period."""
    if metric == spec["metric"] and spec.get("window"):
        return spec["window"]
    return FIXED_UNITS[metric] if view == "trend" and metric in FIXED_UNITS else tf


def _second(view: str, metric: str) -> str:
    """THE FIGURE A PHONE NAMES UNDER THE RANKED ONE."""
    return {"trend": "adx" if metric == "rsi" else "rsi", "movers": "volume_x" if metric == "volume_usd" else "volume_usd",
            "positioning": "oi_change" if metric == "funding" else "funding"}.get(
                view, "funding" if metric == "oi_change" else "oi_change")


def card_row(coin: str, f: dict, spec: dict, *, view: str = "movers", tf: str = "24h", listed: "str | None" = None,
             group: "str | None" = None) -> str:
    """A LIST'S ROW, one link: its market, its price — its change beside it on a phone —, a Levels row's level in words
    and in its range, the ranked figure; on a phone, a drawing and a second figure, named."""
    m, group = spec["metric"], group or spec.get("level")
    text, tone = _figure(f, m, _window(view, m, spec, tf), spec.get("source"))
    pc, pt = _figure(f, "price_change", tf)
    chg = f'<em class="{pt}">{h(pc) if pc else ""}</em>' if m != "price_change" and pc else ""
    lv = f' data-lv="{group}"' if group else ""
    fig = f'<span class="fg {tone}">' if tone else '<span class="fg">'
    if group:
        mid = f'<span class="lw">{level_words(f, group, listed)}</span><span class="hrg">{range_drawing(f, group)}</span>'
        end = f'<i class="lab">{h(SHORT.get(m, FIGURES[m]))}</i> {h(text) if text else _na(f, m)}</span>'
    else:
        n = _second(view, m)
        st, so = _figure(f, n, _window(view, n, {"metric": m}, tf))
        mid = f'<span class="md">{_drawing(f, view, spec, tf)}</span>'
        end = (f'{h(text) if text else _na(f, m)}</span><span class="fs{" " + so if so else ""}"><i class="lab">'
               f'{h(SHORT.get(n, FIGURES[n]))}</i> {h(st) if st else _na(f, n)}</span>')
    return (f'<a class="hr" href="{h(ui.asset_href(coin))}" data-coin="{h(coin)}"{lv}>'
            f'{ui.logo(coin)}<span class="nm">{_name(coin)}</span><span class="pc">{h(ui.price_text(f["mark"]))}{chg}</span>'
            f'{mid}{fig}{end}</a>')


def _head_figure(view: str, spec: dict, tf: str) -> str:
    """« OI % 24h ± ↓ »: the ranked figure, its candles or its period; ± where the size alone ranks."""
    m, o = spec["metric"], spec.get("order") or "highest"
    w = _window(view, m, spec, tf) if m in ("rsi", "adx") else tf if m in DATED else None
    return (f'{h(FIGURES[m])}{f" {w.lower()}" if w else ""}{" ±" if o in ("largest", "smallest") else ""}'
            + (ARROW.replace(' ar"', ' ar asc"') if o in ("lowest", "smallest") else ARROW))


_WAIT_ROW = ('<a class="hr"><span class="logo"></span><span class="nm">' + WAIT.format("MARKET") + '</span><span class="pc">'
             + WAIT.format("$000.00") + '</span><span class="fg">' + WAIT.format("+0.0%") + "</span></a>")


def _keys(specs: list) -> list:
    """Each list's key in the page: its saved name as Markets' address writes it, numbered when two are the same."""
    out: list = []
    for s in specs:
        k = _slug(cl.title(s)) or "list"
        k = f"list-{k}" if k == "all" else k
        out.append(k if k not in out else next(f"{k}-{i}" for i in range(2, 99) if f"{k}-{i}" not in out))
    return out


def _theme(table: dict, config: dict, view: str, title: str, *, cats: bool, read: bool, most: int) -> str:
    conf = dict(config, view=view)
    scope, kept = cl.scope_of(conf), [s for s in cl.saved_columns(conf) if not cl.is_ideas(s)]
    tf, types = scope.get("tf") or "24h", scope.get("types") or []
    #: A THEME WITHOUT A PERIOD SAYS ITS CHANGES ON 24 HOURS (`columns.FIXED_VIEWS`)
    own = "24h" if scope.get("fixed") else tf
    got = [(cl.effective(s, scope), *(list_rows(table, s, scope=scope, cats=cats) if read else ([], False))) for s in kept]
    lists = [(k, SAY.get(s.get("name"), s.get("name")) or FIGURES[s["metric"]], _slug(cl.title(s)), *g)
             for k, s, g in zip(_keys(kept), kept, got)]
    if view in ALL:
        lists.insert(0, ("all", "All", "all", ALL[view], *(all_rows(table, view, got, scope=scope, cats=cats) if read
                                                          else ([], False))))
    if not lists:
        return ""
    sizes = [len(x[4]) for x in lists]
    at = 0 if view in ALL else next((i for i, n in enumerate(sizes) if n >= FILL), sizes.index(max(sizes)))
    holds = {g: {c for c, _f in rows} for s, rows, _r in got for g in [s.get("level")] if g}
    out = menu = ""
    for i, (key, name, col, spec, rows, seen) in enumerate(lists):
        group = (lambda c, f: near_of(c, f, holds)) if view == "levels" and key == "all" else (lambda c, f: None)
        body = ("".join(card_row(c, f, spec, view=view, tf=own, listed=name, group=group(c, f)) for c, f in rows[:most])
                if rows else _WAIT_ROW * most if not read else f'<div class="hnone">{NONE if seen else NA}</div>')
        named = f'<span class="cp">{h(title)}</span><span class="ph">All</span>' if key == "all" else h(name)
        inner = (f'<div class="hhd"><button type="button" class="httl" data-sheet="hl-{view}" aria-haspopup="dialog"><h2>'
                 f'{named}</h2>{CHEV}</button><a class="hct" href="{h(markets_href(view, col, types, tf))}" aria-label="'
                 f'{h(title if key == "all" else name)} in Markets">{CHEVR}</a>'
                 + ('<span class="p24">Change 24h</span>' if scope.get("fixed") else "")
                 + f'<span class="fh">{_head_figure(view, spec, own)}</span></div>{body}')
        out += f'<div class="hl" data-l="{key}">{inner}</div>' if i == at else f'<template data-l="{key}">{inner}</template>'
        menu += (f'<button type="button" class="hm-i" role="menuitemradio" data-l="{key}" aria-checked="'
                 f'{"true" if i == at else "false"}"><span>{h(name)}</span>{CHECK}<em>{len(rows) if seen else ""}</em></button>')
    return (f'<section class="hth" data-view="{view}" id="hth-{view}">{out}<template id="hl-{view}" data-title="{h(title)}">'
            f'<div role="menu">{menu}</div></template></section>')


def near_of(coin: str, f: dict, holds: dict) -> "str | None":
    """WHICH LEVEL A ROW OF « ALL » SPEAKS OF: the nearest among the lists that hold the market, the longer period on a
    tie."""
    got = [(f["lvl"][g]["x"], -i, g) for i, g in enumerate(cl.LEVEL_GROUPS) if coin in holds.get(g, ())]
    return min(got)[2] if got else None


def cards(table: dict, config: dict, *, cats: bool, read: bool = True, most: int = ROWS) -> str:
    """THE FIVE THEMES AT A SETTING (`config`: Markets' own, `columns.load` or `default`), a column of ideas set aside as
    Markets does. `read`: a capture to rank — else each list its blurred places."""
    return "".join(_theme(table, config, v, name, cats=cats, read=read, most=most) for v, name in cl.VIEWS)


def markets_block(table: dict, config: dict, *, cats: bool, late: bool, read: bool) -> str:
    """THE LISTS, blurred until the account's part puts its own in place; a phone's tabs, one theme at a time."""
    tf = ((config or {}).get("scope") or {}).get("tf") or "24h"
    tabs = "".join(f'<button type="button" role="tab" data-t="{v}" aria-controls="hth-{v}" aria-selected="'
                   f'{"true" if i == 0 else "false"}">{h(name)}</button>' for i, (v, name) in enumerate(cl.VIEWS))
    return (f'<div class="hper">{_late(late)}{periods(tf)}</div><section class="hmk" id="hmk"><div class="htabs" role="tablist" '
            f'aria-label="Lists">{tabs}</div><div class="hmkc hwait" id="hmkc" data-t="{cl.VIEWS[0][0]}" aria-busy="true" inert>'
            f'{cards(table, config, cats=cats, read=read)}</div></section>')


# -- the watchlist -----------------------------------------------------------------------------------------------------

def _cell(cls: str, metric: str, f: "dict | None", tf: str, *, late: bool, sub: "str | None" = None, lab: str = "") -> str:
    """A FIGURE OF A WATCHED MARKET, `sub` the one beside it; unread, « N/A »."""
    if late:
        return f'<span class="{cls}" role="cell">{WAIT.format("00.0%")}</span>'
    text, tone = _figure(f, metric, tf)
    lab = f'<i class="lab">{lab}</i> ' if lab else ""
    if text is None:
        return f'<span class="{cls}" role="cell">{lab}{_na(f, metric)}{"<u></u>" if sub else ""}</span>'
    more = ""
    if sub:
        st, so = _figure(f, sub, tf)
        more = f'<u class="{so}">{h(st) if st else NA}</u>'
    return f'<span class="{cls}" role="cell">{lab}<b class="{tone}">{h(text)}</b>{more}</span>'


def event_name(name: str) -> str:
    """An event's name with its levels in the page's words: « Swept Prev day Low »."""
    return re.sub(r"\bP[DWM][HL]\b", lambda m: EVENT_LEVELS[m.group(0)], name).replace(" · ", ", ")


def watch_row(coin: str, f: "dict | None", tf: str, *, late: bool = False, mark: "tuple | None" = None) -> str:
    """A STARRED MARKET, one link under its star and its event. `mark`, `(emoji, close time, name)`: THE EVENT ALIVE ON IT
    (spotting, story 7.6), after its name; its words under the pointer, on focus or at a tap. The capture late: its name
    and its event stay, every figure's place blurred."""
    label, ev = h(ui.short(coin)), ""
    if mark:
        #: THE ONE EMOJI THE HOME CARRIES, KEPT BY VINCENT (« Laisse les emojis »): marked so for the presentation check
        name = h(event_name(mark[2]))
        ev = (f'<button type="button" class="hev" data-say="{name}" aria-label="{name}, {h(mark[1])}">'
              f'<span data-emoji-kept>{h(mark[0])}</span>{h(mark[1])}</button>')
    px = WAIT.format("$000.00") if late else h(ui.price_text(f["mark"])) if f and f.get("mark") is not None else NA
    group, levels = near(f) if f else None, (f or {}).get("lvl") or {}
    lv = (WAIT.format("0.0% under Prev day") if late else level_words(f, group) if group else
          "" if all(levels.get(g) for g in cl.LEVEL_GROUPS) else NA)
    curve = "" if late else (f'<svg class="hsp" data-t="{_figure(f, "price_change", tf)[1]}" viewBox="0 0 120 22" '
                              f'preserveAspectRatio="none" aria-hidden="true"></svg>')
    return (f'<div class="hwr" role="row" data-coin="{h(coin)}"><span class="st" role="cell"><button type="button" class="hst" '
            f'data-star="{h(coin)}" aria-pressed="true" aria-label="Remove {label} from watchlist">{STAR}</button></span>'
            f'<span class="mk" role="cell"><a class="lk" href="{h(ui.asset_href(coin))}">{ui.logo(coin)}{_name(coin)}</a>{ev}'
            f'</span><span class="wp" role="cell">{px}</span>{_cell("wc", "price_change", f, tf, late=late)}'
            f'<span class="wv" role="cell">{curve}</span><span class="wlv" role="cell">{lv}</span>'
            + _cell("wo", "volume_usd", f, tf, late=late, sub="volume_x")
            + _cell("ws", "volume_spot", f, tf, late=late, sub="spot_volume_change")
            + _cell("wi", "oi", f, tf, late=late) + _cell("wd", "oi_change", f, tf, late=late, lab="OI")
            + _cell("wf", "funding", f, tf, late=late, lab="APR") + "</div>")


#: THE TABLE'S HEADS, the Watchlist's name in the place of the first
HEADS = (("wp", "Price"), ("wc", "Change"), ("wv", ""), ("wlv", "Level"), ("wo", "Volume"), ("ws", "Volume spot"),
         ("wi", "Open interest"), ("wd", "OI %"), ("wf", "Funding APR"))


def watch_block(table: dict, coins: list, tf: str, *, late: bool = False, marks: "dict | None" = None) -> str:
    """THE WATCHLIST: its count and its table — nothing for an empty list. `marks`: `{coin: (emoji, close time, name)}`,
    the events alive on the account's watched markets (`spotting.live.marks`)."""
    if not coins:
        return ""
    heads = "".join(f'<span class="{c}" role="columnheader">{t}</span>' for c, t in HEADS)
    return (f'<div class="hwt" role="table" aria-label="Watchlist"><div class="hwh" role="row"><h2 role="columnheader">'
            f'Watchlist <span class="n">{len(coins)}</span></h2>{heads}{_late(late)}{periods(tf)}</div>'
            + "".join(watch_row(c, table.get(c), tf, late=late, mark=(marks or {}).get(c)) for c in coins) + "</div>")


#: THE WATCHLIST'S PLACE HELD BEFORE THE PART (« nothing jumps »): the rows this browser last drew, blurred, and the lists'
#: five rows with them; none on a first visit or for a visitor — a count, a convenience of the viewer, never a figure
HOLD = ('<script>(function(){var n=0;try{n=+localStorage.getItem("oi.home.w")||0;}catch(e){}'
        'var s=document.getElementById("hwl");if(!s||!(n>0))return;n=Math.min(Math.floor(n),100);var r="";'
        'for(var i=0;i<n;i++)r+=\'<div class="hwr hsk"><span class="oi-sk"></span></div>\';'
        's.innerHTML=\'<div class="hwt"><div class="hwh"><h2>Watchlist</h2></div>\'+r+"</div>";'
        's.hidden=false;s.classList.add("hwait");document.getElementById("hm").classList.add("w");})();</script>')


# -- the account's part ------------------------------------------------------------------------------------------------

def part(table: dict, config: dict, watch: dict, *, cats: bool, late: bool, read: bool = True,
         marks: "dict | None" = None) -> dict:
    """THE HOME'S ACCOUNT PART (`/api/home/part`): its watchlist and its lists at one period, Markets' own (`scope.tf`; the
    watchlist's former one is no longer read), the watchlist's version (`v`, the star's POST) and the scope the period
    writes back (`/api/markets/scope`, with its version). `marks`: the events alive on its watched markets, in this one
    response (AD-21: no request added)."""
    coins, scope = list((watch or {}).get("coins") or []), (config or {}).get("scope") or {}
    tf = scope.get("tf") or "24h"
    return {"watch": {"tf": tf, "n": len(coins), "v": (watch or {}).get("v"),
                      "html": watch_block(table, coins, tf, late=late or not read, marks=marks)},
            "markets": {"tf": tf, "scope": scope, "scope_v": (config or {}).get("scope_v"), "late": late,
                        "html": cards(table, config, cats=cats, read=read and not late, most=FEWER if coins else ROWS)}}


def visitor_markets(table: dict, tf: str, *, cats: bool, read: bool = True) -> dict:
    """A VISITOR'S LISTS AT ANOTHER PERIOD (`/api/home/markets`): the product's setting, nothing kept."""
    tf = tf if tf in TIMEFRAMES else "24h"
    conf = cl.default()
    conf["scope"] = dict(conf["scope"], tf=tf)
    return {"tf": tf, "html": cards(table, conf, cats=cats, read=read)}


# -- the page ----------------------------------------------------------------------------------------------------------

def body(win: dict, table: dict, *, config: dict, cats: bool, late: bool, read: bool, changes: "dict | None" = None,
         oi_late: bool = False) -> str:
    tf = ((config or {}).get("scope") or {}).get("tf") or "24h"
    return (CSS + f'<main class="hm{" late" if late else ""}" id="hm" data-tf="{tf}">' + oi_block(win, changes=changes, tf=tf, late=late or oi_late)
            + '<section class="hwl" id="hwl" hidden></section>' + HOLD
            + markets_block(table, config, cats=cats, late=late, read=read) + f"</main><script>{JS}</script>")


def page(win: dict, table: dict, *, config: "dict | None" = None, cats: bool = True, late: bool = False,
         read: bool = True, changes: "dict | None" = None, oi_late: bool = False) -> str:
    """THE HOME, for everybody (`common`): `win`, the open interest's hours (`home_oi.window`); `table`, Markets' facts of
    the capture (`columns.facts`); `config`, the product's setting; `late`, the capture past its time; `read`, a capture
    at all; `changes`, the total's (`total_changes`); `oi_late`, the open interest's own sums past their time."""
    html = body(win, table, config=config or cl.default(), cats=cats, late=late, read=read, changes=changes, oi_late=oi_late)
    return ui.shell("Home", "Home", html, wide=True, common=True)


#: THE PAGE'S SCRIPT: the period, one for the page; the account's part (`/api/home/part`) and the minute's new version
#: drawn in place (`oiInPlace`); the list open in each theme, kept on the device; the star that takes a market out; the
#: event's words; the watchlist's mini-curves, read by the browser from Hyperliquid at the asset page's units
#: (`market_data.SCRIPT`'s `STEP`). A part older than the last asked is dropped
JS = r"""(function(){
var TFS=@TFS@,VIEWS=@VIEWS@,WK="oi.home.w",LK="oi.home.l",TK="oi.home.t";
function el(i){return document.getElementById(i);}
var R=el("hm"),WL=el("hwl"),L=el("hmkc");
function all(r,s){return [].slice.call(r.querySelectorAll(s));}
function store(k,v){try{if(v==null)localStorage.removeItem(k);else localStorage.setItem(k,v);}catch(e){}}
function get(s,k){try{return window[s].getItem(k);}catch(e){return null;}}
//: ONE PERIOD, wherever its buttons stand
function press(tf){R.dataset.tf=tf;all(R,"button[data-tf]").forEach(function(b){b.setAttribute("aria-pressed",b.dataset.tf===tf?"true":"false");});}
//: LATE, the strip on its own data's age too (`old`)
function late(on){R.classList.toggle("late",!!on);all(R,".hlate").forEach(function(e){e.textContent=on||e.closest(".hoi.old")?"Data delayed":"";});}
function wait(e,on){e.classList.toggle("hwait",on);if(on)e.setAttribute("aria-busy","true");else e.removeAttribute("aria-busy");
  if(e===L)e.toggleAttribute("inert",on);}
//: A BLOCK REDRAWN KEEPS THE KEYBOARD WHERE IT WAS
function keep(f){var a=document.activeElement,w=a&&a.closest&&a.closest("#hwl,.hth"),s=null;
  if(w){var c=a.closest("[data-coin]"),k=w.id==="hwl"?"#hwl":'.hth[data-view="'+w.dataset.view+'"]';
    s=a.dataset.tf?k+' [data-tf="'+a.dataset.tf+'"]':k+(c?' [data-coin="'+CSS.escape(c.dataset.coin)+'"]':"")+(c===a?"":" ."+a.classList[0]);}
  f();var b=s&&document.querySelector(s);if(b&&b!==document.activeElement)b.focus({preventScroll:true});}
//: THE LIST OPEN IN EACH THEME, KEPT ON THE DEVICE with the session it was chosen in (`oi.gen`): never another account's.
//: Only a theme of the page and a list it holds are ever taken
var CH={};(function(){var j=null;try{j=JSON.parse(get("localStorage",LK));}catch(e){}
  if(j&&j.g===(get("localStorage","oi.gen")||"v")&&j.l&&typeof j.l==="object")VIEWS.forEach(function(v){if(typeof j.l[v]==="string")CH[v]=j.l[v];});})();
function theme(r,v){return r.querySelector('.hth[data-view="'+v+'"]');}
function open(th,key){var d=th.querySelector(".hl"),t=all(th,"template[data-l]").filter(function(x){return x.dataset.l===key;})[0];
  if(!t||!d)return;var o=document.createElement("template");o.dataset.l=d.dataset.l;while(d.firstChild)o.content.appendChild(d.firstChild);
  d.appendChild(t.content);d.dataset.l=key;t.replaceWith(o);
  all(th.querySelector('template[id^="hl-"]').content,"[data-l]").forEach(function(b){b.setAttribute("aria-checked",b.dataset.l===key?"true":"false");});}
//: THE MINUTE'S FIGURES UNDER A RESTING POINTER: written in place at once, cell by cell; a market no longer there loses its
//: figures; what waits for the pointer to leave is the order alone (`HELD`), the rest of the new version with it
var HOV=window.matchMedia("(hover:hover)"),HELD={};
function on(k){return HOV.matches&&!!document.querySelector((k==="w"?"#hwl .hwr":"#hmkc .hr")+":hover");}
function cells(o,n){var a=[].slice.call(o.children),b=[].slice.call(n.children);if(a.length!==b.length){o.innerHTML=n.innerHTML;return;}
  a.forEach(function(x,i){var y=b[i],s=x.querySelector(".hsp"),t=y.querySelector(".hsp");if(s&&t)s.setAttribute("data-t",t.dataset.t);else if(x.outerHTML!==y.outerHTML)x.replaceWith(y);});}
function fresh(os,ns){var by={};ns.forEach(function(n){by[n.dataset.coin]=n;});os.forEach(function(o){var n=by[o.dataset.coin];if(n)return cells(o,n);
  all(o,".pc,.lw,.hrg,.md,.fg,.fs,.wp,.wc,.wv,.wlv,.wo,.ws,.wi,.wd,.wf").forEach(function(e){e.innerHTML='<span class="wt" aria-hidden="true">00.0%</span>';});});}
function draw(k,html,put,soft){delete HELD[k];if(!soft||!on(k)||R.classList.contains("late"))return put();HELD[k]=put;
  var t=document.createElement("template");t.innerHTML=html;if(k==="w")return fresh(all(WL,".hwr"),all(t.content,".hwr"));
  VIEWS.forEach(function(v){var o=theme(L,v),n=theme(t.content,v);if(!o||!n)return;open(n,o.querySelector(".hl").dataset.l);
    var l=n.querySelector(".hl");fresh(all(o,".hl .hr"),l.dataset.l===o.querySelector(".hl").dataset.l?all(l,".hr"):[]);});}
function flush(){["w","l"].forEach(function(k){if(HELD[k]&&!on(k))HELD[k]();});}
document.addEventListener("mouseover",flush);document.documentElement.addEventListener("mouseleave",function(){setTimeout(flush,0);});
//: NEW LISTS, the ones open staying open (a period's, the minute's); the account's first ones, as chosen
function lists(html,first,soft){draw("l",html,function(){put(html,first);},soft);}
function put(html,first){delete HELD.l;var t=document.createElement("template");t.innerHTML=html;VIEWS.forEach(function(v){var n=theme(t.content,v),o=theme(L,v);
    if(n)open(n,CH[v]||(!first&&o?o.querySelector(".hl").dataset.l:""));});
  keep(function(){L.textContent="";L.appendChild(t.content);});}
VIEWS.forEach(function(v){var n=CH[v]&&theme(L,v);if(n)open(n,CH[v]);});
//: A PHONE'S TAB, for the visit
function tab(v){if(VIEWS.indexOf(v)<0)return;L.dataset.t=v;all(R,".htabs [data-t]").forEach(function(b){b.setAttribute("aria-selected",b.dataset.t===v?"true":"false");});}
tab(get("sessionStorage",TK));
//: THE ACCOUNT'S PART: its watchlist and its lists; a visitor's (401), the product's lists, no watchlist
var ME=null,VIS=false,FIRST=true,SEQ=0,VTF="24h",Q=[],BUSY=false,V=null,PEND=null,TF0=R.dataset.tf;
function has(n){R.classList.toggle("w",n>0);}
function watch(w,soft){if(!w||!w.n){delete HELD.w;WL.hidden=true;WL.textContent="";has(0);store(WK,null);wait(WL,false);return;}
  V=w.v;store(WK,String(w.n));draw("w",w.html,function(){delete HELD.w;keep(function(){WL.innerHTML=w.html;WL.hidden=false;has(w.n);});wait(WL,false);sparks(w.tf);},soft);sparks(w.tf);}
function own(j,soft){ME=j;VIS=false;late(j.markets.late);watch(j.watch,soft);lists(j.markets.html,FIRST,soft);press(j.markets.tf);wait(L,false);FIRST=false;
  if(PEND){var tf=PEND;PEND=null;period(tf);}}
function visitor(soft){var was=ME,tf=PEND;ME=PEND=null;VIS=true;Q=[];watch(null);if(tf&&tf!==VTF){FIRST=false;return asked(tf,VTF);}if(was)return asked(VTF);wait(L,false);FIRST=false;}
function failed(){PEND=null;press(ME?ME.markets.tf:VIS?VTF:TF0);if(WL.querySelector(".hsk"))watch(null);wait(WL,false);wait(L,false);FIRST=false;}
function part(soft){if(BUSY||Q.length)return;var n=++SEQ,over=false,tm=setTimeout(function(){over=true;if(n===SEQ)failed();},5000);
  fetch("/api/home/part",{cache:"no-store"}).then(function(r){if(over||n!==SEQ)return;clearTimeout(tm);
    if(r.status===401||r.status===403)return visitor();if(!r.ok)throw r.status;
    return r.json().then(function(j){if(n===SEQ)own(j,soft);});}).catch(function(){if(n===SEQ&&!over){clearTimeout(tm);failed();}});}
function post(u,b){return fetch(u,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify(b)})
  .then(function(r){return r.json();}).catch(function(){return {};});}
function no(){if(window.oiUI)window.oiUI.toast(false,"Not saved","");}
//: THE PERIOD: an account's is Markets' own, saved; a visitor's, the visit's
function period(tf){if(TFS.indexOf(tf)<0||tf===R.dataset.tf)return;var was=R.dataset.tf;press(tf);wait(L,true);if(!WL.hidden)wait(WL,true);
  //: NOBODY KNOWN YET (the part on its way): the choice held, applied and saved once it says whose page this is
  if(!ME&&!VIS){PEND=tf;return;}
  if(!ME)return asked(tf,was);var sc=ME.markets.scope||{};SEQ++;
  post("/api/markets/scope",{tf:tf,types:sc.types||[],where:sc.where||[],v:ME.markets.scope_v}).then(function(j){if(!j.ok)no();part();});}
function asked(tf,was,soft){var n=++SEQ;fetch("/api/home/markets?tf="+encodeURIComponent(tf),{cache:"no-store"})
  .then(function(r){if(!r.ok)throw r.status;return r.json();}).then(function(j){if(n!==SEQ)return;VTF=j.tf;lists(j.html,false,soft);press(j.tf);wait(L,false);})
  .catch(function(){if(n===SEQ){if(was)press(was);wait(L,false);}});}
//: A STAR TAKES ITS MARKET OUT AT ONCE, the keyboard on the next one's; saved one after another, each on the version the
//: last returned; refused, the list as kept comes back and it is said
function unstar(b){var c=b.dataset.star,rs=all(WL,".hwr"),r=b.closest(".hwr"),i=rs.indexOf(r),n=rs.length-1;SEQ++;delete HELD.w;r.remove();
  var k=WL.querySelector(".n");if(k)k.textContent=String(n);var s=all(WL,".hst");if(s.length)s[Math.min(i,s.length-1)].focus({preventScroll:true});else watch(null);
  Q.push(c);save();}
function save(again){if(BUSY)return;if(!Q.length)return part();BUSY=true;var c=Q[0];post("/api/watchlist",{coin:c,on:false,v:V}).then(function(j){BUSY=false;
  if(j.v!==undefined)V=j.v;if(j.stale&&!again&&j.coins&&j.coins.indexOf(c)>=0)return save(true);
  if(j.ok||j.stale&&j.coins&&j.coins.indexOf(c)<0){Q.shift();return save();}Q=[];no();part();});}
document.addEventListener("click",function(e){var t=e.target.closest&&e.target.closest("[data-tf],[data-star],[data-t],[data-l],.hev");if(!t)return;
  if(t.closest('.cpop[data-of^="hl-"]')){var v=t.closest(".cpop").dataset.of.slice(3),th=theme(L,v);if(!t.dataset.l||!th)return;
    CH[v]=t.dataset.l;store(LK,JSON.stringify({g:get("localStorage","oi.gen")||"v",l:CH}));open(th,t.dataset.l);
    if(window.oiUI)window.oiUI.close();var b=th.querySelector(".httl");if(b)b.focus({preventScroll:true});return;}
  if(!R.contains(t))return;if(t.classList.contains("hev"))return say(t);
  if(t.matches("button[data-tf]"))period(t.dataset.tf);else if(t.dataset.star)unstar(t);
  else if(t.matches(".htabs [data-t]")){tab(t.dataset.t);try{sessionStorage.setItem(TK,t.dataset.t);}catch(x){}}});
//: A LIST'S MENU UNDER ITS TITLE, its left edge on the title's; above it without room (`oiUI` opens it, before this)
window.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest('.hm [data-sheet^="h"]'),p=b&&document.querySelector('.cpop[data-of^="h"]:not(.sheet)');
  if(!p)return;var r=b.getBoundingClientRect(),y=p.offsetHeight;p.style.left=Math.max(8,Math.min(r.left,innerWidth-p.offsetWidth-8))+scrollX+"px";
  if(r.bottom+4+y>innerHeight-8&&r.top-4-y>8)p.style.top=scrollY+r.top-4-y+"px";
  var on=p.querySelector('[aria-checked="true"]');if(on)on.focus({preventScroll:true});});
document.addEventListener("keydown",function(e){var d=e.key==="ArrowDown"||e.key==="ArrowRight"?1:e.key==="ArrowUp"||e.key==="ArrowLeft"?-1:0,
  g=d&&e.target.closest&&e.target.closest('.cpop[data-of^="hl-"],.htabs');if(!g)return;var bs=all(g,"button"),b=bs[(bs.indexOf(e.target)+d+bs.length)%bs.length];
  e.preventDefault();b.focus();if(g.classList.contains("htabs"))b.click();});
//: AN EVENT'S WORDS: under the pointer, on focus, at a tap
var TIP=null;function hush(){if(TIP){TIP.remove();TIP=null;}}
function say(b){hush();TIP=document.createElement("span");TIP.className="htip";TIP.setAttribute("role","tooltip");TIP.textContent=b.dataset.say;
  document.body.appendChild(TIP);var r=b.getBoundingClientRect();TIP.style.left=Math.max(8,Math.min(r.left,innerWidth-TIP.offsetWidth-8))+scrollX+"px";
  TIP.style.top=r.top-TIP.offsetHeight-2+scrollY+"px";}
["mouseover","focusin"].forEach(function(k){document.addEventListener(k,function(e){var b=e.target.closest&&e.target.closest(".hev");if(b)say(b);else if(k==="mouseover")hush();});});
document.addEventListener("focusout",hush);document.addEventListener("keydown",function(e){if(e.key==="Escape")hush();});
//: THE MINI-CURVES: one read per market and period, kept a minute; the curve drawn stays between two reads; none asked
//: where the page is too narrow to draw it; a first read that fails leaves its place empty, never a curve invented
var STEP={"1h":["5m",12,300],"4h":["15m",16,900],"24h":["1h",24,3600],"7d":["4h",42,14400]},CS={},DRAWN={};
function closes(c,tf){var s=STEP[tf]||STEP["24h"],k=c+"|"+tf,x=CS[k];if(x&&Date.now()-x.at<60000)return x.p;var now=Date.now();
  var p=fetch("https://api.hyperliquid.xyz/info",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({type:"candleSnapshot",req:{coin:c,interval:s[0],startTime:now-(s[1]+1)*s[2]*1000,endTime:now}})})
    .then(function(r){if(!r.ok)throw r.status;return r.json();}).then(function(cs){if(!Array.isArray(cs)||cs.length<2)throw 0;
      return cs.slice(-s[1]-1).map(function(k){return +k.c;});});
  p.catch(function(){delete CS[k];});CS[k]={at:Date.now(),p:p};return p;}
var WIDE=window.matchMedia("(min-width:1100px)");
function sparks(tf){if(!WIDE.matches)return;all(WL,".hsp").forEach(function(e){var c=e.closest("[data-coin]").dataset.coin,k=c+"|"+tf+"|"+e.dataset.t;
  if(DRAWN[k])e.innerHTML=DRAWN[k];closes(c,tf).then(function(xs){var lo=Math.min.apply(null,xs),hi=Math.max.apply(null,xs),sp=(hi-lo)||1;
    e.innerHTML=DRAWN[k]='<polyline points="'+xs.map(function(v,i){return (i*120/(xs.length-1)).toFixed(1)+","+(21-(v-lo)/sp*20).toFixed(1);}).join(" ")+'"/>';},
  function(){});});}
WIDE.addEventListener("change",function(){if(ME&&ME.watch.n)sparks(ME.watch.tf);});
//: THE MINUTE'S NEW VERSION, DRAWN IN PLACE AT ONCE: the strip; « Data delayed »; the lists, the product's for a visitor at
//: its period, the account's part read again otherwise
window.oiInPlace=function(nw){var o=nw.querySelector("#hoi"),l=nw.querySelector("#hmkc"),tf=R.dataset.tf,s=el("hoi");
  if(o){s.className=o.className;[].slice.call(s.children).forEach(function(x,i){var y=o.querySelector(":scope>:nth-child("+(i+1)+")");
    if(y&&!x.matches(".htf,button,template"))x.innerHTML=y.innerHTML,x.className=y.className;});}
  late(nw.querySelector("#hm.late"));press(tf);if(!VIS)part(!PEND);else if(VTF==="24h"){if(l)lists(l.innerHTML,false,true);}else asked(VTF,null,true);return true;};
part();
//: BACK ON THE PAGE FROM THE BROWSER'S CACHE: read again
window.addEventListener("pageshow",function(e){if(e.persisted&&!VIS)part();});
})();"""
JS = JS.replace("@TFS@", json.dumps(TIMEFRAMES)).replace("@VIEWS@", json.dumps(cl.VIEW_IDS))

#: THE VALIDATED MOCK-UPS' STYLE (framing 107, `mockup/css`) on the design system's tokens: hairlines, no card; one
#: breakpoint, 900 px, and the widths where a column of the watchlist leaves (1 260, 1 100, 960)
CSS = """<style>
.page:has(>.hm){max-width:none;padding:0}
.hm{--g:176fr 78fr 74fr 142fr 188fr 116fr 140fr 98fr 72fr 106fr;--mp:.213445;container-type:inline-size;max-width:1440px;margin:0 auto;padding:24px 12px 40px;font-size:var(--oi-fs-xs);line-height:1.4}
.hm h2{margin:0;font-size:inherit;font-weight:600}.hm button{font:inherit;color:inherit;background:none;border:0;padding:0;cursor:pointer}
.hm em,.hm i{font-style:normal}.hm b,.hm u{font-weight:inherit;text-decoration:none}
.hm .lab{color:var(--oi-sub);font-weight:500}.hm .na{color:var(--oi-dim)}
.hm .wt,.hwait .hr,.hwait .hwr,.hwait .hnone{filter:blur(4px);opacity:.5;user-select:none;pointer-events:none}
.hm .pos,.cpop .pos{color:var(--oi-up)}.hm .neg{color:var(--oi-down)}
.hi{flex:none;width:14px;height:14px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.hm .hlate{color:var(--oi-amber);white-space:nowrap}
.wrap:has(.hm.late) .tape .tpx,.wrap:has(.hm.late) .tape em{filter:blur(4px);opacity:.5;color:var(--oi-sub)}
.hm.late .hoi :is(.tot,em,.lab~span):not(:has(.wt)){filter:blur(4px);opacity:.5}
.htf{display:inline-flex;gap:2px}.hm .htf button{height:24px;padding:0 7px;border-radius:var(--oi-r-sm);color:var(--oi-sub)}
.hm .htf button:hover{background:var(--oi-raise);color:var(--oi-text)}.hm .htf [aria-pressed=true]{background:var(--oi-chip);color:var(--oi-text)}
/* the strip */
.hoi{display:flex;align-items:center;height:52px;padding:0 12px 0 20px;white-space:nowrap}
.hm .hii{display:inline-flex;margin:0 8px 0 0;padding:4px;color:var(--oi-dim)}.hm .hii:hover{color:var(--oi-text)}.hii svg{width:12px;height:12px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round}
.hm .tot{font-size:var(--oi-fs-xl);font-weight:600}.hoi>em{display:none;margin-left:8px}
.hm[data-tf="1h"] [data-w="1h"],.hm[data-tf="4h"] [data-w="4h"],.hm[data-tf="24h"] [data-w="24h"],.hm[data-tf="7d"] [data-w="7d"]{display:block}
.split{display:flex;flex:1;gap:2px;min-width:0;max-width:760px;margin:0 28px 0 40px}.split>div{min-width:0}
.split>div::after{content:"";display:block;height:4px;margin-top:5px;background:var(--oi-sub)}.split>div:nth-child(2)::after{background:var(--oi-dim)}.split>div:nth-child(3)::after{background:var(--oi-field)}
.split>div:first-child::after{border-radius:2px 0 0 2px}.split>div:last-child::after{border-radius:0 2px 2px 0}
.split .k{display:flex;gap:6px;line-height:16px}.hoi>.hlate{margin:0 12px 0 auto}
/* the watchlist */
.hwl{margin-top:40px}.hwh,.hwr{display:grid;grid-template-columns:48px var(--g);align-items:center;white-space:nowrap}
.hwh{height:36px}.hwh>*{padding-right:12px;text-align:right;font-size:var(--oi-fs-xxs);color:var(--oi-sub)}
.hm .hwh h2{grid-column:span 2;padding-left:20px;text-align:left;font-size:var(--oi-fs-xs);color:var(--oi-text)}.hwh .n{margin-left:4px;font-weight:500;color:var(--oi-sub)}
.hwh .hlate,.hwh .htf{display:none}
.hwr{position:relative;height:36px;border-top:1px solid var(--oi-line)}.hwr:hover{background:var(--oi-raise)}.hwr>*{min-width:0;padding-right:12px;text-align:right}
.hwr>.st{padding:0 0 0 12px;text-align:left}.hm .hst{position:relative;z-index:1;display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:var(--oi-r-sm);color:var(--oi-sub);vertical-align:middle}
.hst .hi{width:16px;height:16px;fill:currentColor;stroke:none}.hm .hst:hover,.hwr:hover .hst{color:var(--oi-text)}
.hwr>.mk{display:flex;align-items:center;gap:10px}.lk{display:flex;align-items:center;gap:6px;min-width:0}.lk::after{content:"";position:absolute;inset:0}
.lk:focus-visible{outline:0}.lk:focus-visible::after,.hr:focus-visible{outline:1px solid var(--oi-text);outline-offset:-1px}
.hm .logo{flex:none;width:18px;height:18px;margin-right:2px;border-radius:50%;font-size:var(--oi-fs-xxs)}.hm .tk{overflow:hidden;text-overflow:ellipsis}.hm .dex{flex:none}
.hm .hev{position:relative;z-index:1;display:inline-flex;flex:none;align-items:center;gap:5px;height:24px;border-radius:var(--oi-r-tag);color:var(--oi-sub)}.hev span{font-size:var(--oi-fs-sm)}.hm .hev:hover,.hm .hev:focus-visible{color:var(--oi-text)}
.htip{position:absolute;z-index:60;height:20px;padding:0 7px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-tag);background:var(--oi-panel);color:var(--oi-text);font-size:var(--oi-fs-xxs);line-height:18px;white-space:nowrap}
.hwt .wlv{padding-left:20px;text-align:left}.hwt .wv{padding-left:12px;text-align:left}.hwr .lab{display:none}.hwr .wlv .lab{display:inline}.hwt>div>.wf{padding-right:20px}
.hsp{display:block;width:120px;max-width:100%;height:22px;fill:none;stroke:var(--oi-sub);stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}.hsp[data-t=pos]{stroke:var(--oi-up)}.hsp[data-t=neg]{stroke:var(--oi-down)}.hsp polyline{vector-effect:non-scaling-stroke}
.hwr u{display:inline-block;width:60px}.hwr .wo u{width:42px}
.hwr.hsk{display:flex;padding:0 20px}.hwr.hsk .oi-sk{width:100%;padding:0}
/* the five lists */
.hper,.htabs{display:none}.hmkc{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:64px 56px;margin-top:64px}
.hth{grid-column:span 2;min-width:0}.hth[data-view=levels]{grid-column:span 4}
.hhd{display:flex;align-items:center;gap:2px;height:36px;padding:0 20px}
.hm .httl{display:inline-flex;align-items:center;gap:4px;min-width:0;height:28px;margin-left:-6px;padding:0 6px;border-radius:var(--oi-r-sm)}.httl h2{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.httl .hi{color:var(--oi-sub)}
.hm .httl:hover,.hct:hover{background:var(--oi-raise)}.httl .ph,.p24{display:none}
.hct{display:inline-flex;flex:none;align-items:center;justify-content:center;width:24px;height:28px;border-radius:var(--oi-r-sm);color:var(--oi-sub)}.hct .hi{width:16px;height:16px}.hct:hover{color:var(--oi-text)}
.fh{margin-left:auto;font-size:var(--oi-fs-xxs);color:var(--oi-sub);white-space:nowrap}.fh .ar{width:11px;height:11px;margin-left:2px;vertical-align:-1px}.ar.asc{transform:rotate(180deg)}
.hr{position:relative;display:grid;grid-template-columns:minmax(0,1fr) 76px 84px;align-items:center;height:36px;padding:0 20px 0 48px;border-top:1px solid var(--oi-line);text-align:right;white-space:nowrap}
.hr:hover{background:var(--oi-raise)}.hr .logo{position:absolute;left:48px;top:8px}.nm{display:flex;align-items:center;gap:6px;min-width:0;padding-left:26px}
.pc em,.hr .fg .lab,.md,.fs{display:none}
.hth[data-view=levels] .hr:has(.lw){grid-template-columns:calc((100cqw - 48px)*var(--mp) - 92px) 80px 186px minmax(0,1fr) 84px}
.lw{padding-left:20px;text-align:left}.hrg{position:relative;display:block;width:calc(100% - 20px);max-width:260px;height:12px;margin-left:8px}
.hrg:has(b)::before{content:"";position:absolute;left:24%;right:24%;top:5px;height:2px;background:var(--oi-field)}
.hrg s{position:absolute;top:5px;height:2px;background:var(--oi-sub)}.hrg i{position:absolute;left:24%;top:0;width:2px;height:12px;margin-left:-1px;border-radius:1px;background:var(--oi-dim)}.hrg i.hg{left:76%}.hrg i.on{background:var(--oi-text)}
.hrg b{position:absolute;top:2px;width:8px;height:8px;margin-left:-4px;border-radius:50%;background:var(--oi-text);box-shadow:0 0 0 2px var(--oi-bg)}.hr:hover .hrg s{background:var(--oi-text)}.hr:hover .hrg b{box-shadow:0 0 0 2px var(--oi-raise)}
.hrg.rs::before{left:0;right:0}.hrg.rs i{left:30%}.hrg.rs i.hg{left:70%}
.hfl{position:relative;display:block;width:60px;height:12px}.hfl::before{content:"";position:absolute;left:50%;top:1px;width:1px;height:10px;background:var(--oi-check)}.hfl i{position:absolute;top:4px;height:4px;border-radius:1px}.hfl i.pos{left:calc(50% + 2px);background:var(--oi-up)}.hfl i.neg{right:calc(50% + 1px);background:var(--oi-down)}
.hnone{display:flex;align-items:center;height:40px;padding:0 20px;border-top:1px solid var(--oi-line);color:var(--oi-sub)}
/* a list's rows: eight without a watchlist, five with one and in the lower three */
.hr:nth-of-type(n+6){display:none}
/* the upper two keep their rows' place, so that a shorter list, the account's or another behind the title, moves nothing */
@media (min-width:900px){.hm{--r:8}.hm.w{--r:5}.hl{min-height:calc(36px*(var(--r) + 1))}:is([data-view=trend],[data-view=positioning],[data-view=flows]) .hl{min-height:0}
.hm:not(.w) :is([data-view=levels],[data-view=movers]) .hr:nth-of-type(-n+8){display:grid}
@media (min-height:1050px){.hm{--r:10}.hm.w{--r:7}.hm.w :is([data-view=levels],[data-view=movers]) .hr:nth-of-type(-n+7){display:grid}.hm:not(.w) :is([data-view=levels],[data-view=movers]) .hr:nth-of-type(-n+10){display:grid}
.hmkc:has([data-view=trend] .hr:nth-of-type(7)):has([data-view=positioning] .hr:nth-of-type(7)):has([data-view=flows] .hr:nth-of-type(7)) .hr:nth-of-type(-n+7){display:grid}}}
/* the menus */
.cpop[data-of^=hl-],.cpop[data-of=hoinfo]{min-width:180px;width:max-content;padding:4px 0;border:1px solid var(--oi-line2);border-radius:var(--oi-r-md);background:var(--oi-panel);box-shadow:var(--oi-shadow)}
.cpop[data-of^=hl-]:not(.sheet) .ph3{display:none}.hm-i{display:flex;align-items:center;gap:6px;width:100%;height:32px;padding:0 12px;border:0;background:none;color:var(--oi-text);font:500 var(--oi-fs-xs) var(--oi-font);white-space:nowrap;cursor:pointer}
.hm-i:hover,.hm-i:focus-visible{background:var(--oi-hover)}.hm-i .hi{width:16px;height:16px;margin-left:auto;visibility:hidden}.hm-i[aria-checked=true] .hi{visibility:visible}.hm-i em{min-width:16px;font-style:normal;text-align:right;color:var(--oi-sub)}.hm-i span{margin-right:12px}
.cpop[data-of=hoinfo]{width:300px;padding:12px;font-size:var(--oi-fs-xs);line-height:18px}.cpop[data-of=hoinfo] b{font-weight:600}.cpop[data-of=hoinfo] p{margin:4px 0 0}
@media (max-width:1259px){.hm{--g:176fr 78fr 74fr 142fr 188fr 116fr 98fr 72fr 106fr;--mp:.241905}.hwt .ws{display:none}}
@media (max-width:1239px){.split .usd{display:none}.split{margin:0 20px 0 28px}}
@media (max-width:1199px){.hth{grid-column:span 3}.hth[data-view=levels]{grid-column:1/-1}}
@media (max-width:1099px){.hm{--g:176fr 78fr 74fr 188fr 116fr 98fr 72fr 106fr;--mp:.279736}.hwt .wv{display:none}}
@media (max-width:1023px){.hm{--g:158fr 78fr 74fr 188fr 116fr 98fr 72fr 106fr;--mp:.265169}}
@media (max-width:959px){.hm{--g:158fr 78fr 74fr 188fr 98fr 72fr 106fr;--mp:.304910}.hwt .wo{display:none}}
@media (max-width:899px){
.hm{padding:24px 0 12px;font-size:var(--oi-fs-phsm)}
.hoi{flex-wrap:wrap;height:auto;padding:0 16px}.hoi>.htf,.hm.late .hoi>.hlate{display:none}.hoi>.hlate{order:1;margin-right:0}.hm .hoi.old>em{display:none}.split{order:2}.hm .hii{margin-right:4px;padding:8px 4px}.hm .tot{font-size:18px}
.split{flex:0 0 100%;max-width:none;margin:0;font-size:var(--oi-fs-xs)}.split .k{gap:4px}
.hm .htf button{position:relative;height:44px;padding:0 10px}.hm .htf [aria-pressed=true]{background:none;isolation:isolate}.hm .htf [aria-pressed=true]::before{content:"";position:absolute;inset:6px 0;z-index:-1;border-radius:var(--oi-r-sm);background:var(--oi-chip)}
.hper{display:flex;align-items:center;justify-content:flex-end;gap:4px;height:44px;margin-top:16px;padding:0 8px 0 16px}.hm.w .hper{display:none}
.hwl{margin-top:32px}.hwh{display:flex;gap:4px;height:44px;padding:0 8px 0 16px}.hwh>span[role=columnheader]{display:none}.hm .hwh h2{flex:1;padding:0;font-size:var(--oi-fs-phsm)}.hwh .hlate,.hwh .htf{display:inline-flex;padding:0;font-size:var(--oi-fs-phsm)}
.hwr{display:flex;flex-wrap:wrap;align-content:center;height:60px;padding:0 16px 0 52px}.hwt>.hwr:last-child{border-bottom:1px solid var(--oi-line)}
.hwr>*,.hwt>div>.wf{padding:0}.hm .hwr>.st,.hm .hwr>.wv,.hm .hwr>.wo,.hm .hwr>.ws,.hm .hwr>.wi{display:none}.hwr .lab{display:inline}
.hm .logo{position:absolute;left:16px;top:17px;width:24px;height:24px;margin:0}
.hwr>.mk{order:1;flex:1 1 0;gap:8px;font-size:var(--oi-fs-ph);line-height:20px}.hm .hev{gap:4px;height:20px;font-size:var(--oi-fs-sm)}
.hwr>.wd{order:2;margin-right:6px}.hwr>.wc{order:3;min-width:48px;font-size:var(--oi-fs-ph);line-height:20px}.hwr::after{content:"";order:4;flex:0 0 100%;height:3px}
.hwr>.wp{order:5;font-size:var(--oi-fs-sm);line-height:17px}.hwr>.wlv{order:6;flex:1 1 0;padding:0 8px;overflow:hidden;text-overflow:ellipsis;text-align:right;font-size:var(--oi-fs-sm)}.hwr>.wf{order:7;min-width:70px;font-size:var(--oi-fs-sm)}
.hwr.hsk{padding:0 16px}
.htabs{display:flex;gap:20px;height:44px;margin-top:48px;padding:0 16px;border-bottom:1px solid var(--oi-line);overflow-x:auto;scrollbar-width:none}
.hm .htabs button{position:relative;flex:none;color:var(--oi-sub)}.hm .htabs [aria-selected=true]{color:var(--oi-text)}.htabs [aria-selected=true]::after{content:"";position:absolute;left:0;right:0;bottom:0;height:2px;background:var(--oi-text)}
.hmkc{display:block;margin:0}.hth{display:none}.hmkc[data-t=levels] [data-view=levels],.hmkc[data-t=movers] [data-view=movers],.hmkc[data-t=trend] [data-view=trend],.hmkc[data-t=positioning] [data-view=positioning],.hmkc[data-t=flows] [data-view=flows]{display:block}
.hhd{height:44px;padding:0 8px 0 16px}.hm .httl{height:44px}.httl .cp{display:none}.httl .ph{display:inline}.hct{order:9;width:32px;height:44px}
.p24{display:block;margin-left:auto;padding-right:10px;font-size:var(--oi-fs-xs);color:var(--oi-sub)}.fh{font-size:var(--oi-fs-xs);color:var(--oi-text)}.p24+.fh{margin-left:0}
.hr,.hth[data-view=levels] .hr:has(.lw){grid-template-columns:minmax(0,1fr) 60px 108px;grid-template-rows:20px 17px;row-gap:3px;align-content:center;height:60px;padding:0 16px 0 52px}.hl .hr:last-child{border-bottom:1px solid var(--oi-line)}
.hm:not(.w) .hr:nth-of-type(-n+10){display:grid}
.nm{grid-area:1/1;padding:0;font-size:var(--oi-fs-ph)}.pc{grid-area:2/1;text-align:left}.pc em{display:inline;margin-left:5px}
.md{display:block;grid-area:1/2/3/3}.hr .fg{grid-area:1/3;font-size:var(--oi-fs-ph)}.fs{display:block;grid-area:2/3}
.hth[data-view=levels] .hr:has(.lw){grid-template-columns:auto minmax(0,1fr) 76px 90px}.hth[data-view=levels] .nm{grid-area:1/1/2/3}.lw{grid-area:1/3/2/5;justify-self:end;padding:0}.hth[data-view=levels] .pc{grid-area:2/1/3/3}
.lw+.hrg{grid-area:2/3;width:76px;margin:0}.lw~.fg{grid-area:2/4;font-size:var(--oi-fs-phsm)}.hr .lw~.fg .lab{display:inline}
.hnone{height:48px;padding:0 16px}
.cpop.sheet[data-of^=hl-],.cpop.sheet[data-of=hoinfo]{width:auto;padding:0 0 calc(12px + env(safe-area-inset-bottom,0px));border-radius:var(--oi-r-xl) var(--oi-r-xl) 0 0}
.cpop.sheet[data-of^=hl-]::before,.cpop.sheet[data-of=hoinfo]::before{content:"";display:block;width:36px;height:4px;margin:8px auto 4px;border-radius:2px;background:var(--oi-field)}
.cpop.sheet[data-of^=hl-] .ph3{height:48px;margin:0;padding:0 16px;border:0;font-size:var(--oi-fs-ph);line-height:48px}.sheet .hm-i{height:48px;padding:0 16px;font-size:var(--oi-fs-ph)}
.cpop.sheet[data-of=hoinfo]{padding:0 16px 20px;font-size:var(--oi-fs-phsm);line-height:21px}}
@media (prefers-reduced-motion:no-preference){.cpop[data-of^=h]{animation:oirise .12s ease-out}.cpop.sheet[data-of^=h]{animation:oislide .12s ease-out}}
</style>"""
