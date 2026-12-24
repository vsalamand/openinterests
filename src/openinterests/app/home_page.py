"""THE HOME (framings `openinterests-reviews/107-app-pages` and `109-spotting`, the mock-ups of `mock4/final` validated by
Vincent on 2026-12-23). One page, three blocks:

- THE STRIP (`oi_block`): the open interest of Hyperliquid's perp markets, its change over 24 hours, and what it is made of
  — BTC, other crypto, TradFi —, from the capture's own files (`market/home_oi.py`).
- TRENDING (`trend_block`): the markets that moved in the last hours, Crypto then TradFi, five cards each and « Show more ».
  Which markets, their order and the hour's five readings are the scan's record (`trending`, `TRENDING`), read and never
  judged here: an old record is shown with its age, no record is no block. The name, the logo, the price, the 24h change and
  the 24h curve are the page's own, of the minute.
- THE WATCHLIST (`watch_block`, the account's part): the starred markets in their order, Markets' figures at the page's
  period, the nearest level within 1 %, the event alive on a market (`spotting.live.marks`), the star that takes it out;
  the mini-curve read by the browser. No block for a visitor or an empty list.

The lists by theme live in Markets alone (109-spotting, `SOLUTION.md`).

A COMMON PAGE (plan A3): the same bytes for everybody, rendered each minute (`pages.home`); the account's part (`part`,
`/api/home/part`) puts its watchlist in place, its rows held by the browser's own count of it (`oi.home.w`, never a figure).

ONE MARKUP FOR A COMPUTER AND A PHONE: the style alone lays it out (900 px)."""
from __future__ import annotations

import hashlib
import json
import logging
import re
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from openinterests.app import columns as cl
from openinterests.app import ui
from openinterests.app.ui import h
from openinterests.market.capture import MARK, OI

D = Decimal
#: THE PAGE'S PERIODS, Markets' own
TIMEFRAMES = cl.TIMEFRAMES
#: THE SHARE OF THE TOTAL A MARKET HELD BY ONE CAPTURE ALONE MAY WEIGH before its change is unknown
UNPAIRED = D("0.005")
#: THE SCAN'S RECORD under the Momentum root, replaced whole after each closed hour (109-spotting, `build/LOT-1.md`)
TRENDING = Path("spotting") / "trending.json"
#: A CARD'S Z-SCORE ON A GROUND OF ITS COLOUR, extreme, in standard deviations; the unusual, from 2, is the scan's `strong`
EXTREME = 3
CLASSES = ("Crypto", "TradFi")
#: THE LOGOS DRAWN DARK ON NOTHING: a light ground under them, as the mock-up draws them
LIT = ("ETH", "NEAR", "ONDO", "WLD", "XRP", "io:ANTH")
#: THE CARDS SHOWN BEFORE « SHOW MORE »
FIRST = 5
#: A CARD'S CURVE: its height, the room kept above and below, and a day in minutes, its drawing's width
CURVE_H, CURVE_PAD, DAY_MIN = 44, 3, 1440
_MIN = 60_000
NA = cl.NA
TONED = cl.TONED
#: A FIGURE NOT READ YET, OR LATE: its place, blurred, never a figure
WAIT = '<span class="wt" aria-hidden="true">{}</span>'
#: THE SAME LEVELS AS SPOTTING NAMES THEM (`spotting.texts.mark`)
EVENT_LEVELS = {"PDH": "Prev day High", "PDL": "Prev day Low", "PWH": "Prev week High", "PWL": "Prev week Low",
                "PMH": "Prev month High", "PML": "Prev month Low"}


STAR = ('<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.8l2.5 5.1 5.6.8-4.05 3.95.96 5.6L12 '
        '16.6l-5.01 2.65.96-5.6L3.9 9.7l5.6-.8z"/></svg>')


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


def _logo(coin: str) -> str:
    return ui.logo(coin).replace('class="logo', 'class="logo lit', 1) if coin in LIT else ui.logo(coin)


# -- the levels --------------------------------------------------------------------------------------------------------

def near(f: dict, groups=cl.LEVEL_GROUPS) -> "str | None":
    """The nearest level within `columns.LEVEL_PCT` among `groups`, the longer period on a tie; None without one."""
    got = [((f.get("lvl") or {})[g]["x"], -i, g) for i, g in enumerate(cl.LEVEL_GROUPS)
           if g in groups and (f.get("lvl") or {}).get(g)]
    got = [x for x in got if x[0] <= D(cl.LEVEL_PCT)]
    return min(got)[2] if got else None


def level_words(f: dict, group: "str | None", listed: str = "") -> str:
    """A market's level in Markets' words (`columns.level_words`), the period left to the list that carries its name."""
    return cl.level_words((f.get("lvl") or {}).get(group), group, listed)


# -- open interest -----------------------------------------------------------------------------------------------------

def total_change(cap: "dict | None", base: "dict | None"):
    """THE TOTAL AGAINST ITSELF ONE PERIOD AGO, in percent, contracts times price, on the markets two captures both hold —
    `base`, the one kept within ten minutes of the period's start (`columns.bases`), each market's own change beside it.
    None without that capture, or when the markets only one of the two holds weigh `UNPAIRED` of the total: a dex not read
    is not a fall."""
    dollars = lambda ctx: {c: D(v[OI]) * D(v[MARK]) for c, v in (ctx or {}).items()}               # noqa: E731
    now, was = dollars((cap or {}).get("ctx")), dollars(base)
    both = now.keys() & was.keys()
    then, alone = sum(was[c] for c in both), sum(now[c] if c in now else was[c] for c in now.keys() ^ was.keys())
    if not then or alone >= UNPAIRED * sum(now.values()):
        return None
    return (sum(now[c] for c in both) / then - 1) * 100


def _block(name: str, draw, missing):
    """ONE BLOCK OF THE PAGE; failed, logged and drawn as not read (`missing`): the others and Markets, rendered in the same
    pass, never stop with it."""
    try:
        return draw()
    except Exception:                                   # noqa: BLE001
        logging.getLogger(__name__).exception("home block not drawn: %s", name)
        return missing()


def periods(tf: str) -> str:
    return '<span class="htf" role="group" aria-label="Period">' + "".join(
        f'<button type="button" data-tf="{t}" aria-pressed="{"true" if t == tf else "false"}">{t}</button>'
        for t in TIMEFRAMES) + "</span>"


INFO = ('<template id="hoinfo" data-label="About open interest"><b>Open interest on Hyperliquid</b>'
        '<p>Its perp markets only, all of them, in dollars.</p>'
        '<p>TradFi: stocks, indices, commodities, FX, pre-IPO, rates.</p></template>')


#: A TAB OPENED BEFORE TRENDING, its script the five lists': it pairs the strip's children by rank and copies this one's
#: content where it kept its bar; `ui.LIVE_JS`'s `tabs` stops on a row of tabs without a tab, and the tab reads itself anew.
#: Inert on this page (a template). To remove once served a week
MOVED = "<template><i data-tabs></i></template>"


def _late(late: bool) -> str:
    return f'<span class="hlate" role="status">{"Data delayed" if late else ""}</span>'


def oi_block(win: dict, *, change=None, late: bool = False) -> str:
    """THE STRIP: the total, its change over 24 hours, its three parts on one bar. Late: each figure's place blurred; not
    read: « N/A »."""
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
    tone = "" if late or not change else _tone("oi_change", change)
    chg = said(cl.value_text("oi_change", change) if change is not None else None, "+0.0%")
    return (f'<section class="hoi{" old" if late else ""}" id="hoi"><h2 class="lab">Open interest</h2><button type="button" class="hii" '
            f'data-sheet="hoinfo" aria-haspopup="dialog" aria-label="About open interest">{ui.ICON_INFO}</button>'
            f'<b class="tot">{said(usd_b(total) if total else None, "$00.00B")}</b><em class="{tone}">{chg}</em>'
            f'<i class="lab per">24h</i><div class="split">{bar}</div>{_late(late)}{MOVED}{INFO}</section>')


# -- trending ----------------------------------------------------------------------------------------------------------

def trending(root) -> "dict | None":
    """THE SCAN'S RECORD (`TRENDING`), `{"v": 1, "close_ms", "written_ms", "lists": {"Crypto": [row, …], "TradFi": […]}}`,
    at any age; None without one, or when it does not read as one (logged): no block, never a guessed row."""
    try:
        doc = json.loads((Path(root) / TRENDING).read_text())
        if doc["v"] != 1 or not all(isinstance(doc["lists"].get(c, []), list) for c in CLASSES):
            raise ValueError("not a trending record")
        return doc
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        logging.getLogger(__name__).exception("trending record not read")
        return None


def trend_lines(rec: dict, cap: dict, kept: dict) -> dict:
    """THE CARDS' 24 HOURS OF PRICE, `{coin: [(t_ms, price), …]}`: the 24h change's own base, the marks this app kept
    (`kept_series.kept_marks`), the price shown — a curve and its figure cannot disagree. Whatever a market trades a day:
    Markets draws none under `columns.CURVE_VOLUME`; never a read of Hyperliquid."""
    t, prev, out = int(cap["t_ms"]), cap.get("prev_day") or {}, {}
    since = t - DAY_MIN * _MIN
    for coin in {r.get("coin") for c in CLASSES for r in rec["lists"].get(c, []) if isinstance(r, dict)}:
        now = cap["ctx"].get(coin)
        if now:
            out[coin] = ([(since, float(prev[coin]))] if prev.get(coin) else []) + [
                (at, m[coin]) for at, m in sorted(kept.items()) if since + 5 * _MIN < at < t and coin in m] + [(t, float(now[MARK]))]
    return out


def _path(points: list, x, y) -> str:
    return "".join(f'{"L" if i else "M"}{x(at):g} {y(px):.1f}' for i, (at, px) in enumerate(points))


def trend_curve(line: list, hour: tuple, level, strong: bool, tone: str = "") -> str:
    """A CARD'S CURVE: 24 hours in the 24h change's colour, as Markets' curves (`tone`, « pos » or « neg », grey without),
    a point a quarter of an hour; the spotted hour in white, every point kept; the level dashed, white when it is crossed, still true and counts. Its height is never less than 2 % of the price: a quiet
    day is drawn quiet. Its place kept without one."""
    if len(line) < 2:
        return '<span class="tcv"></span>'
    end, ys = line[-1][0], [px for _at, px in line] + ([float(level)] if level is not None else [])
    lo, hi = min(ys), max(ys)
    if hi - lo < (hi + lo) / 2 * 0.02:
        lo, hi = (hi + lo) / 2 * 0.99, (hi + lo) / 2 * 1.01
    x = lambda at: round(DAY_MIN - (end - at) / _MIN)                                             # noqa: E731
    y = lambda px: CURVE_PAD + (hi - px) / (hi - lo) * (CURVE_H - 2 * CURVE_PAD)                  # noqa: E731
    hot = [p for p in line if hour[0] <= p[0] <= hour[1]]
    quarters = {p[0] // (15 * _MIN): p for p in reversed(line)}
    day = sorted({*quarters.values(), *hot, line[0], line[-1]})
    dash = f'<i{" class=on" if strong else ""} style="top:{y(float(level)) - 0.5:.1f}px"></i>' if level is not None else ""
    return (f'<span class="tcv{f" {tone}" if tone else ""}">{dash}<svg viewBox="0 0 {DAY_MIN} {CURVE_H}" preserveAspectRatio="none" aria-hidden="true">'
            f'<path d="{_path(day, x, y)}"/>' + (f'<path class="on" d="{_path(hot, x, y)}"/>' if len(hot) > 1 else "") + "</svg></span>")


def ago(ms: int) -> str:
    """« 8m ago », « 3h ago »: whole minutes, then whole hours, at any age."""
    m = max(0, ms // _MIN)
    return f"{m}m ago" if m < 60 else f"{m // 60}h ago"


def _reading(r: dict) -> str:
    """ONE OF THE FIVE LINES: its name, the hour's value, its z-score. Strong, the value is white and the z-score takes the
    colour of its side, on a ground from `EXTREME`: the side of the reading, never a call. A value not read keeps its place,
    a small dash; a value known without its z-score is written, the z-score's place empty."""
    v, z, none = r.get("value"), r.get("z"), "<s></s>"
    z = None if z is None else f"{abs(float(z)):.1f}" if float(z) > -0.05 else f"−{abs(float(z)):.1f}"
    on = bool(r.get("strong")) and z is not None
    side = f' class="{"neg" if float(r["z"]) < 0 else "pos"}{" x" if round(abs(float(r["z"])), 1) >= EXTREME else ""}"' if on else ""
    return (f'<span class="trd{" on" if on else ""}"><i>{h(r["label"])}</i>'
            f'<b>{none if v is None else h(v)}</b><em{side}>{none if v is None else "" if z is None else z}</em></span>')


def trend_card(r: dict, f: "dict | None", line: list, *, at_ms: int, late: bool) -> str:
    """A CARD, one link to the asset: the logo, the name over the price, the live 24h change; the curve; the hour's age and
    its five readings. What it does not show — the level's name and price, the hour, the RSI divergence — travels in its
    attributes, for the pointer or a finger held (`JS`), with the price a phone's sheet repeats at its head. `late`, the
    capture past its time, absent or its facts not read: the price's and the 24h change's places blurred, no curve without its marks; what was spotted stays legible, it is dated. The
    age is said as of `at_ms`, the capture's instant, so that the same data are the same bytes; the browser says it now."""
    coin, since, to = r["coin"], int(r["hour_from_ms"]), int(r["hour_to_ms"])
    chg, tone = _figure(f, "price_change", "24h")
    px = ui.price_text(f["mark"]) if f and f.get("mark") is not None else NA
    if late:
        px, chg, tone = "", WAIT.format("+0.0%"), ""
    usd = "" if coin in ui.TAPE_FX else "$"                             # a rate is not dollars
    px = px if usd else px.replace("$", "")
    lv, extra = r.get("level") or None, ""
    if lv:
        extra += f' data-lw="{h(lv["words"])}" data-lp="{usd}{D(str(lv["price"])):,f}"'
    if r.get("rsi"):
        extra += f' data-rsi="{h(r["rsi"])}"'
    drawn = trend_curve(line if chg else [], (since, to), lv and D(str(lv["price"])), bool(r.get("level_strong")), tone)
    age = ago(at_ms - to)
    return (f'<a class="tcd" href="{h(ui.asset_href(coin))}" data-coin="{h(coin)}" data-px="{h(px)}" '
            f'data-from="{since}" data-to="{to}"{extra}><span class="tct">{_logo(coin)}<span class="tnp"><b class="tk">{h(ui.short(coin))}</b>'
            f'<span class="tcx">{WAIT.format("$000.00") if late else h(px)}</span></span><span class="tpc"><b class="{tone}">{chg or NA}</b><i>24h</i></span></span>{drawn}<span class="tln">'
            f'<span class="trd thd"><i class="tag">{age}</i><b>1h</b><em>z</em></span>'
            + "".join(_reading(x) for x in r["strip"]) + "</span></a>")


TREND_INFO = ('<template id="hotrend" data-title="Trending"><p>The hour\'s value, then its z-score. 2 or more is unusual.</p>'
              '</template><template id="hoday" data-label="Trending"></template>')


def trend_block(rec: "dict | None", table: dict, lines: dict, *, at_ms: int, late: bool = False) -> str:
    """TRENDING: the record's two lists, in its order, whatever its age; nothing without a record. A row that cannot be
    drawn leaves its place to the next (logged), never the block."""
    if not rec:
        return ""
    halves, any_ = "", False
    for c in CLASSES:
        cards = []
        for r in rec["lists"].get(c, []):
            try:
                cards.append(trend_card(r, table.get(r["coin"]), lines.get(r["coin"]) or [], at_ms=at_ms, late=late or not table))
            except (KeyError, ValueError, TypeError, AttributeError, ArithmeticError):
                logging.getLogger(__name__).exception("trending row not drawn")
        any_ = any_ or bool(cards)
        halves += (f'<div class="thf" data-c="{c}"{"" if cards else " hidden"}><div class="tch"><h3>{c}</h3><button type="button" '
                   f'data-more aria-expanded="false"{"" if len(cards) > FIRST else " hidden"}>Show more</button></div>'
                   f'<div class="tcs">{"".join(cards)}</div></div>')
    return (f'<section class="htr{"" if table else " old"}" id="htr"><div class="hbh"><h2>Trending</h2><button type="button" class="hii" data-sheet="hotrend" '
            f'aria-haspopup="dialog" aria-label="About trending">{ui.ICON_INFO}</button>{_late(late or not table)}</div>{halves}{TREND_INFO}'
            f"</section>") if any_ else ""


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
    group = near(f) if f else None
    lv = (WAIT.format("0.0% under Prev day") if late else level_words(f, group) if group else
          "" if (f or {}).get("lvl") and not f.get("lvl_unread") else f'<i class="lab lvn">Level</i> {NA}')
    curve = "" if late else (f'<svg class="hsp" data-t="{_figure(f, "price_change", tf)[1]}" viewBox="0 0 120 22" '
                              f'preserveAspectRatio="none" aria-hidden="true"></svg>')
    return (f'<div class="hwr" role="row" data-coin="{h(coin)}"><span class="st" role="cell"><button type="button" class="hst" '
            f'data-star="{h(coin)}" aria-pressed="true" aria-label="Remove {label} from watchlist">{STAR}</button></span>'
            f'<span class="wmk" role="cell"><a class="lk" href="{h(ui.asset_href(coin))}">{_logo(coin)}{_name(coin)}</a>{ev}'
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
    """THE WATCHLIST: its count, the page's period, its table — nothing for an empty list. `marks`: `{coin: (emoji, close
    time, name)}`, the events alive on the account's watched markets (`spotting.live.marks`)."""
    if not coins:
        return ""
    heads = "".join(f'<span class="{c}" role="columnheader">{t}</span>' for c, t in HEADS)
    return (f'<div class="hbh"><h2>Watchlist <span class="n">{len(coins)}</span></h2>{periods(tf)}</div>'
            f'<div class="hwt" role="table" aria-label="Watchlist"><div class="hwh" role="row">{heads}</div>'
            + "".join(watch_row(c, table.get(c), tf, late=late, mark=(marks or {}).get(c)) for c in coins) + "</div>")


#: THE WATCHLIST'S PLACE HELD BEFORE THE PART (« nothing jumps »): the rows this browser last drew, blurred; none on a first
#: visit or for a visitor — a count, a convenience of the viewer, never a figure
HOLD = ('<script>(function(){var n=0;try{n=+localStorage.getItem("oi.home.w")||0;}catch(e){}'
        'var s=document.getElementById("hwl");if(!s||!(n>0))return;n=Math.min(Math.floor(n),100);var r="";'
        'for(var i=0;i<n;i++)r+=\'<div class="hwr hsk"><span class="oi-sk"></span></div>\';'
        's.innerHTML=\'<div class="hbh"><h2>Watchlist</h2></div><div class="hwt"><div class="hwh"></div>\'+r+"</div>";'
        's.hidden=false;s.classList.add("hwait");})();</script>')


# -- the account's part ------------------------------------------------------------------------------------------------

def part(table: dict, config: dict, watch: dict, *, cats: bool, late: bool, read: bool = True,
         marks: "dict | None" = None) -> dict:
    """THE HOME'S ACCOUNT PART (`/api/home/part`): its watchlist at one period, Markets' own (`scope.tf`; the watchlist's
    former one is no longer read), the watchlist's version (`v`, the star's POST) and the scope the period writes back
    (`/api/markets/scope`, with its version). `marks`: the events alive on its watched markets, in this one response
    (AD-21: no request added). « html » stays empty for a page opened before the lists left the Home, which draws it."""
    coins, scope = list((watch or {}).get("coins") or []), (config or {}).get("scope") or {}
    tf = scope.get("tf") or "24h"
    return {"watch": {"tf": tf, "n": len(coins), "v": (watch or {}).get("v"),
                      "html": watch_block(table, coins, tf, late=late or not read, marks=marks)},
            "markets": {"tf": tf, "scope": scope, "scope_v": (config or {}).get("scope_v"), "late": late, "html": ""}}


def visitor_markets(table: dict, tf: str, *, cats: bool, read: bool = True) -> dict:
    """`/api/home/markets`, asked only by a page opened before the lists left the Home (109-spotting): its period, no list."""
    return {"tf": tf if tf in TIMEFRAMES else "24h", "html": ""}


# -- the page ----------------------------------------------------------------------------------------------------------

def page(win: dict, table: dict, *, late: bool = False, change=None, oi_late: bool = False, trend: "dict | None" = None,
         lines: "dict | None" = None, at_ms: int = 0) -> str:
    """THE HOME, for everybody (`common`): `win`, the open interest's hours (`home_oi.window`); `table`, Markets' facts of
    the capture (`columns.facts`), empty when none could be read; `late`, the capture past its time or absent; `change`, the
    total's over 24 hours (`total_change`); `oi_late`, the open interest's own sums past their time; `trend`, the scan's
    record (`trending`), `lines` its markets' curves (`trend_lines`), `at_ms` the instant its ages are said at, the
    capture's. `data-served` names the page as sent: the minute's read draws nothing while it is the same (`ui.LIVE_JS`)."""
    html = (CSS + f'<main class="hm{" late" if late else ""}" id="hm" data-tf="24h">'
            + _block("open interest", lambda: oi_block(win, change=change, late=late or oi_late), lambda: oi_block({}, late=True))
            + _block("trending", lambda: trend_block(trend, table, lines or {}, at_ms=at_ms, late=late), str)
            + '<section class="hwl" id="hwl" hidden></section>' + HOLD + f"</main><script>{JS}</script>")
    served = hashlib.sha256(html.encode()).hexdigest()[:16]
    return ui.shell("Home", "Home", html.replace(' id="hm"', f' id="hm" data-served="{served}"', 1), wide=True, common=True)


#: THE PAGE'S SCRIPT: Trending's ages, « Show more », the detail under the pointer or a finger held, each opening counted
#: (`app/usage.py`); the account's part (`/api/home/part`) and the minute's new version drawn in place (`oiInPlace`); the
#: watchlist's period; the star that takes a market out; the event's words; the watchlist's mini-curves, read by the browser
#: from Hyperliquid at the asset page's units (`market_data.SCRIPT`'s `STEP`). A part older than the last asked is dropped
JS = r"""(function(){
var TFS=@TFS@,WK="oi.home.w";
function el(i){return document.getElementById(i);}
var R=el("hm"),WL=el("hwl");
function all(r,s){return [].slice.call(r.querySelectorAll(s));}
function store(k,v){try{if(v==null)localStorage.removeItem(k);else localStorage.setItem(k,v);}catch(e){}}
function press(tf){R.dataset.tf=tf;all(R,"button[data-tf]").forEach(function(b){b.setAttribute("aria-pressed",b.dataset.tf===tf?"true":"false");});}
//: LATE, each block on its own data's age too (`old`); a detail open says no price then
function late(on){R.classList.toggle("late",!!on);all(R,".hlate").forEach(function(e){e.textContent=on||e.closest(".old")?"Data delayed":"";});
  if(DAY)show(DAY.at);if(on)all(document,".cpop .tdh em").forEach(blur);}
function wait(e,on){e.classList.toggle("hwait",on);if(on)e.setAttribute("aria-busy","true");else e.removeAttribute("aria-busy");}
//: A BLOCK REDRAWN KEEPS THE KEYBOARD WHERE IT WAS
function keep(f){var a=document.activeElement,w=a&&a.closest&&a.closest("#hwl,#htr"),s=null;
  if(w){var c=a.closest("[data-coin]"),k="#"+w.id;
    s=a.dataset.tf?k+' [data-tf="'+a.dataset.tf+'"]':c?k+' [data-coin="'+CSS.escape(c.dataset.coin)+'"]'+(c===a?"":" ."+a.classList[0]):null;}
  f();var b=s&&document.querySelector(s);if(b&&b!==document.activeElement)b.focus({preventScroll:true});}
//: THE MINUTE'S FIGURES UNDER A RESTING POINTER: written in place at once; a market no longer there loses its live figures;
//: what waits for the pointer to leave is the order alone (`HELD`)
var HOV=window.matchMedia("(hover:hover)"),SMALL=window.matchMedia("(max-width:899px)"),HELD={};
function on(k){return HOV.matches&&!!document.querySelector((k==="w"?"#hwl .hwr":"#htr .tcd")+":hover");}
function blur(e){e.innerHTML='<span class="wt" aria-hidden="true">00.0%</span>';}
function cells(o,n){var a=[].slice.call(o.children),b=[].slice.call(n.children);if(a.length!==b.length){o.innerHTML=n.innerHTML;return;}
  a.forEach(function(x,i){var y=b[i],s=x.querySelector(".hsp"),t=y.querySelector(".hsp");if(s&&t)s.setAttribute("data-t",t.dataset.t);else if(x.outerHTML!==y.outerHTML)x.replaceWith(y);});}
function fresh(os,ns){var by={};ns.forEach(function(n){by[n.dataset.coin]=n;});os.forEach(function(o){var n=by[o.dataset.coin];if(n)return cells(o,n);
  all(o,".wp,.wc,.wv,.wlv,.wo,.ws,.wi,.wd,.wf").forEach(blur);});}
function draw(k,put,now){delete HELD[k];if(!now)return put();HELD[k]=put;now();}
function flush(){["w","t"].forEach(function(k){if(HELD[k]&&!on(k))HELD[k]();});}
document.addEventListener("mouseover",flush);document.documentElement.addEventListener("mouseleave",function(){setTimeout(flush,0);});
//: TRENDING: AN AGE COUNTS FROM ITS HOUR'S CLOSE, on this device's clock
function ages(){all(R,".tcd").forEach(function(a){var t=a.querySelector(".tag"),m=Math.max(0,Math.floor((Date.now()-a.dataset.to)/60000));
  t.textContent=(m<60?m+"m":Math.floor(m/60)+"h")+" ago";});}
ages();setInterval(ages,30000);
function esc(x){var d=document.createElement("i");d.textContent=x;return d.innerHTML.replace(/"/g,"&quot;");}
function clock(t){return new Date(+t).toLocaleTimeString("en-GB",{hour:"2-digit",minute:"2-digit"});}
//: WHAT A CARD DOES NOT SHOW: the price, the level's name and its price, the hour in the device's time, the RSI divergence
function detail(a,sheet){var d=a.dataset,kv=function(k,v){return '<div class="tkv"><span>'+k+"</span><b>"+v+"</b></div>";},
  px=d.px&&!R.classList.contains("late")?esc(d.px):'<span class="wt" aria-hidden="true">$000.00</span>',n=esc(a.querySelector(".tk").textContent),dex=d.coin.split(":");
  return (sheet?'<div class="tdh">'+a.querySelector(".logo").outerHTML+"<b>"+n+"</b>"+(dex[1]?'<span class="dex">'+esc(dex[0])+"</span>":"")+"<em>"+px+"</em></div>":kv("Price",px))+
    (d.lw?kv(esc(d.lw),esc(d.lp)):"")+kv("Hour",clock(d.from)+" to "+clock(d.to))+(d.rsi?kv("RSI",esc(d.rsi)):"")+
    (sheet?'<a class="tgo" href="'+esc(a.getAttribute("href"))+'" data-opens="'+esc(d.coin)+'">View '+n+"</a>":"");}
//: A COMPUTER: over the neighbour, never on the card itself; it ends in the gap above a card of another row and never leaves the block
var DAY=null;
function hide(){if(DAY){DAY.el.remove();DAY.at.classList.remove("open");DAY=null;}}
function show(a){hide();var e=document.createElement("div"),b=a.getBoundingClientRect(),cs=all(a.parentNode,".tcd").filter(function(c){return c.offsetWidth;}),
    i=cs.indexOf(a),near=i%5<3&&cs[i+1]||cs[i-1],n=near?near.getBoundingClientRect():{left:b.right+10,right:b.right+10+b.width,width:b.width};
  e.className="tday";e.setAttribute("role","tooltip");e.innerHTML=detail(a);e.style.width=n.width+"px";e.style.left=n.left+scrollX+"px";document.body.appendChild(e);
  var x=e.offsetHeight,top=b.top,end=el("htr").getBoundingClientRect().bottom;
  all(R,".tcd").forEach(function(c){var q=c.getBoundingClientRect();if(q.width&&q.top>b.top+1&&top+x>q.top-6&&top+x<q.bottom+6&&q.left<n.right&&q.right>n.left)top=q.top-6-x;});
  e.style.top=Math.max(8,Math.min(top,end-x))+scrollY+"px";a.classList.add("open");DAY={el:e,at:a};}
function card(e){return e.target.closest&&e.target.closest(".tcd");}
document.addEventListener("mouseover",function(e){if(!HOV.matches||SMALL.matches)return;var a=card(e);if(!a)hide();else if(!DAY||DAY.at!==a)show(a);});
document.documentElement.addEventListener("mouseleave",hide);
document.addEventListener("focusin",function(e){var a=card(e);if(a&&!SMALL.matches&&a.matches(":focus-visible"))show(a);});
document.addEventListener("focusout",function(e){if(card(e))hide();});
document.addEventListener("keydown",function(e){if(e.key==="Escape")hide();});
//: A FINGER HELD ON A CARD OPENS THE SAME, a sheet on a phone (`oiUI`'s); a tap opens the market
var HOLD=null,TOOK=false,BT=document.createElement("button");BT.hidden=true;BT.dataset.sheet="hoday";
function drop(){if(HOLD)clearTimeout(HOLD.t);HOLD=null;}
document.addEventListener("pointerdown",function(e){drop();TOOK=false;if(e.pointerType!=="mouse")hide();var a=card(e);if(!a||e.pointerType==="mouse"&&!SMALL.matches||e.button)return;
  HOLD={x:e.clientX,y:e.clientY,t:setTimeout(function(){HOLD=null;TOOK=true;if(!SMALL.matches)return show(a);
    el("hoday").innerHTML=detail(a,true);el("htr").appendChild(BT);BT.click();},450)};});
document.addEventListener("pointermove",function(e){if(HOLD&&Math.abs(e.clientX-HOLD.x)+Math.abs(e.clientY-HOLD.y)>8)drop();});
["pointerup","pointercancel"].forEach(function(k){document.addEventListener(k,drop);});
document.addEventListener("contextmenu",function(e){if((HOLD||TOOK)&&card(e))e.preventDefault();});
window.addEventListener("click",function(e){if(TOOK&&e.isTrusted){TOOK=false;e.preventDefault();e.stopPropagation();}},true);
//: EACH CARD OPENED IS KEPT WITH ITS MARKET AND TIME, a signed-in account's own (`usage.opened`); never waited for
function opened(e){var a=e.target.closest&&e.target.closest(".tcd,[data-opens]");if(!a||VIS||e.defaultPrevented||e.button>1)return;
  try{fetch("/api/usage",{method:"POST",keepalive:true,headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify({what:"trending",v:a.dataset.opens||a.dataset.coin,where:"home"})}).catch(function(){});}catch(x){}}
document.addEventListener("click",opened);document.addEventListener("auxclick",opened);
//: THE MINUTE'S CARDS: the lists' new state in the page's own places, so that a phone's row stays where it was swiped to
function trend(nw){var o=el("htr"),n=nw.querySelector("#htr");if(!o||!n){hide();delete HELD.t;if(o)o.remove();if(n)el("hoi").after(n);return ages();}
  var coins=function(r){return all(r,".tcd").map(function(a){return a.dataset.coin;}).join();},same=coins(o)===coins(n);
  o.className=n.className;
  draw("t",function(){delete HELD.t;var was=DAY&&DAY.at.dataset.coin;hide();keep(function(){all(n,".thf").forEach(function(x){var y=o.querySelector('.thf[data-c="'+x.dataset.c+'"]');
      y.hidden=x.hidden;y.querySelector("[data-more]").hidden=x.querySelector("[data-more]").hidden;
      var c=y.querySelector(".tcs");c.replaceChildren.apply(c,[].slice.call(x.querySelector(".tcs").children));});});ages();
      var a=was&&same&&o.querySelector('.tcd[data-coin="'+CSS.escape(was)+'"]');if(a&&a.offsetWidth)show(a);},
    !same&&on("t")&&function(){var by={},at=DAY&&DAY.at;all(n,".tcd").forEach(function(x){by[x.dataset.coin]=x.cloneNode(true);});
      all(o,".tcd").forEach(function(x){var y=by[x.dataset.coin];if(!y){blur(x.querySelector(".tpc b"));x.dataset.px="";return;}
        x.innerHTML=y.innerHTML;Object.keys(x.dataset).forEach(function(k){delete x.dataset[k];});Object.assign(x.dataset,y.dataset);});
      ages();if(at)show(at);});}
//: THE ACCOUNT'S PART: its watchlist; a visitor's (401), none
var ME=null,VIS=false,SEQ=0,Q=[],BUSY=false,V=null;
function watch(w,soft){if(!w||!w.n){delete HELD.w;WL.hidden=true;WL.textContent="";store(WK,null);wait(WL,false);return;}
  V=w.v;store(WK,String(w.n));draw("w",function(){delete HELD.w;keep(function(){WL.innerHTML=w.html;WL.hidden=false;});wait(WL,false);sparks(w.tf);},
    soft&&on("w")&&!R.classList.contains("late")&&function(){var t=document.createElement("template");t.innerHTML=w.html;fresh(all(WL,".hwr"),all(t.content,".hwr"));sparks(w.tf);});}
function own(j,soft){ME=j;VIS=false;late(j.markets.late);watch(j.watch,soft);press(j.watch.tf);}
function visitor(){ME=null;VIS=true;Q=[];watch(null);}
function failed(){if(ME)press(ME.watch.tf);if(WL.querySelector(".hsk"))watch(null);wait(WL,false);}
function part(soft){if(BUSY||Q.length)return;var n=++SEQ,over=false,tm=setTimeout(function(){over=true;if(n===SEQ)failed();},5000);
  fetch("/api/home/part",{cache:"no-store"}).then(function(r){if(over||n!==SEQ)return;clearTimeout(tm);
    if(r.status===401||r.status===403)return visitor();if(!r.ok)throw r.status;
    return r.json().then(function(j){if(n===SEQ)own(j,soft);});}).catch(function(){if(n===SEQ&&!over){clearTimeout(tm);failed();}});}
function post(u,b){return fetch(u,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify(b)})
  .then(function(r){return r.json();}).catch(function(){return {};});}
function no(){if(window.oiUI)window.oiUI.toast(false,"Not saved","");}
//: THE WATCHLIST'S PERIOD is Markets' own, saved
function period(tf){if(!ME||TFS.indexOf(tf)<0||tf===R.dataset.tf)return;press(tf);wait(WL,true);var sc=ME.markets.scope||{};SEQ++;
  post("/api/markets/scope",{tf:tf,types:sc.types||[],where:sc.where||[],v:ME.markets.scope_v}).then(function(j){if(!j.ok)no();part();});}
//: A STAR TAKES ITS MARKET OUT AT ONCE, the keyboard on the next one's; saved one after another, each on the version the
//: last returned; refused, the list as kept comes back and it is said
function unstar(b){var c=b.dataset.star,rs=all(WL,".hwr"),r=b.closest(".hwr"),i=rs.indexOf(r),n=rs.length-1;SEQ++;delete HELD.w;r.remove();
  var k=WL.querySelector(".n");if(k)k.textContent=String(n);var s=all(WL,".hst");if(s.length)s[Math.min(i,s.length-1)].focus({preventScroll:true});else watch(null);
  Q.push(c);save();}
function save(again){if(BUSY)return;if(!Q.length)return part();BUSY=true;var c=Q[0];post("/api/watchlist",{coin:c,on:false,v:V}).then(function(j){BUSY=false;
  if(j.v!==undefined)V=j.v;if(j.stale&&!again&&j.coins&&j.coins.indexOf(c)>=0)return save(true);
  if(j.ok||j.stale&&j.coins&&j.coins.indexOf(c)<0){Q.shift();return save();}Q=[];no();part();});}
document.addEventListener("click",function(e){var t=e.target.closest&&e.target.closest("[data-tf],[data-star],[data-more],.hev");if(!t||!R.contains(t))return;
  if(t.classList.contains("hev"))return say(t);
  if(t.matches("[data-more]")){var x=t.closest(".thf").classList.toggle("all");hide();t.textContent=x?"Show less":"Show more";t.setAttribute("aria-expanded",x);}
  else if(t.matches("button[data-tf]"))period(t.dataset.tf);else if(t.dataset.star)unstar(t);});
//: AN ⓘ'S WORDS UNDER IT, their left edge on its own (`oiUI` opens them, before this)
window.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest('.hm [data-sheet^="ho"]'),p=b&&document.querySelector('.cpop[data-of^="ho"]:not(.sheet)');
  if(p)p.style.left=Math.max(8,Math.min(b.getBoundingClientRect().left,innerWidth-p.offsetWidth-8))+scrollX+"px";});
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
//: THE MINUTE'S NEW VERSION, DRAWN IN PLACE AT ONCE: the strip, Trending, « Data delayed »; an account's part read again
window.oiInPlace=function(nw){var o=nw.querySelector("#hoi"),s=el("hoi");
  if(o){s.className=o.className;[].slice.call(s.children).forEach(function(x,i){var y=o.querySelector(":scope>:nth-child("+(i+1)+")");
    if(y&&!x.matches("button,template"))x.innerHTML=y.innerHTML,x.className=y.className;});}
  trend(nw);late(nw.querySelector("#hm.late"));if(!VIS)part(true);return true;};
part();
//: BACK ON THE PAGE FROM THE BROWSER'S CACHE: the page itself read again
window.addEventListener("pageshow",function(e){if(!e.persisted)return;fetch("/home/",{cache:"no-store"}).then(function(r){if(!r.ok)throw r.status;return r.text();})
  .then(function(t){var d=new DOMParser().parseFromString(t,"text/html");if(!d.querySelector("#hm"))throw 0;window.oiInPlace(d);}).catch(function(){if(!VIS)part();});});
})();"""
JS = JS.replace("@TFS@", json.dumps(TIMEFRAMES))

#: THE VALIDATED MOCK-UPS' STYLE (framings 107, `mockup/css`, and 109, `mock4/final/css`) on the design system's tokens; one
#: breakpoint, 900 px, and the widths where a column of the watchlist leaves (1 260, 1 100, 960)
CSS = """<style>
.page:has(>.hm){max-width:none;padding:0}
.hm{--g:190fr 78fr 74fr 142fr 188fr 116fr 140fr 98fr 72fr 106fr;max-width:1440px;margin:0 auto;padding:16px 12px 40px;font-size:var(--oi-fs-xs);line-height:1.4}
.hm h2,.hm h3{margin:0;font-size:inherit;font-weight:600}.hm button{font:inherit;color:inherit;background:none;border:0;padding:0;cursor:pointer}
.hm em,.hm i{font-style:normal}.hm b,.hm u{font-weight:inherit;text-decoration:none}
.hm .lab{color:var(--oi-sub);font-weight:500}.hm .na{color:var(--oi-dim)}
.hm .wt,.tday .wt,.cpop .wt,.hwait .hwr{filter:blur(4px);opacity:.5;user-select:none;pointer-events:none}
.hm .pos{color:var(--oi-up)}.hm .neg{color:var(--oi-down)}
.hst .ic{flex:none;stroke-linecap:round;stroke-linejoin:round}
.hm .hlate{color:var(--oi-amber);white-space:nowrap}
.wrap:has(.hm.late) .tape .tpx,.wrap:has(.hm.late) .tape em{filter:blur(4px);opacity:.5;color:var(--oi-sub)}
.hm.late :is(.tot,.hoi>em,.split .lab~span,.tpc b,.tcx):not(:has(.wt)),.tcd[data-px=""] .tcx:not(:has(.wt)){filter:blur(4px);opacity:.5;color:var(--oi-text)}
.hbh{display:flex;align-items:center;height:40px;padding:0 20px}.hm .hbh h2{font-size:var(--oi-fs-md)}.hbh .n{margin-left:4px;font-weight:500;color:var(--oi-sub)}
.htf{display:inline-flex;gap:2px;margin-left:auto}.hm .htf button{height:24px;padding:0 7px;border-radius:var(--oi-r-sm);color:var(--oi-sub)}
.hm .htf button:hover{background:var(--oi-raise);color:var(--oi-text)}.hm .htf [aria-pressed=true]{background:var(--oi-chip);color:var(--oi-text)}
/* the strip */
.hoi{display:flex;align-items:center;height:52px;padding:0 12px 0 20px;white-space:nowrap}
.hm .hii{display:inline-flex;margin:0 8px 0 0;padding:4px;color:var(--oi-dim)}.hm .hii:hover{color:var(--oi-text)}.hii svg{width:12px;height:12px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round}
.hm .tot{font-size:var(--oi-fs-xl);font-weight:600}.hoi>em{margin-left:8px}.hoi>.per{margin-left:6px}
.split{display:flex;flex:1;gap:2px;min-width:0;max-width:760px;margin:0 28px 0 40px}.split>div{min-width:0}
.split>div::after{content:"";display:block;height:4px;margin-top:5px;background:var(--oi-sub)}.split>div:nth-child(2)::after{background:var(--oi-dim)}.split>div:nth-child(3)::after{background:var(--oi-field)}
.split>div:first-child::after{border-radius:2px 0 0 2px}.split>div:last-child::after{border-radius:0 2px 2px 0}
.split .k{display:flex;gap:6px;line-height:16px}.hoi>.hlate{margin:0 12px 0 auto}.hm.late:has(.htr) .hoi>.hlate{display:none}
/* trending: five cards a list; the curve, then the hour's five readings, white when they count */
.htr{margin-top:12px}.htr .hbh{height:32px}.hm .htr .hii{margin:0 8px 0 2px}
.tch{display:flex;align-items:center;height:32px;padding:0 20px}.hm .tch h3{flex:1;font-size:var(--oi-fs-sm)}.thf+.thf{margin-top:8px}
.hm .tch button{height:28px;margin-right:-8px;padding:0 8px;border-radius:var(--oi-r-sm)}.hm .tch button:hover{background:var(--oi-raise)}.thf[hidden],.hm .tch button[hidden]{display:none}
.tcs{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px;padding:0 20px}.thf:not(.all) .tcd:nth-child(n+6){display:none}
.tcd{display:block;min-width:0;padding:10px 14px 8px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-md);color:var(--oi-text);white-space:nowrap}
.tcd.open{background:var(--oi-raise)}@media (hover:hover){.tcd:hover{background:var(--oi-raise)}}.tcd:focus-visible{outline:1px solid var(--oi-text);outline-offset:1px}
.tct{display:flex;align-items:center;gap:10px;height:36px}.tct .logo{width:32px;height:32px;border-radius:50%}.logo.lit{background:var(--oi-text)}
.tnp{display:flex;flex:1;flex-direction:column;min-width:0}.hm .tct .tk{overflow:visible;font-size:var(--oi-fs-md);line-height:20px;font-weight:600}.tcx{font-size:var(--oi-fs-sm);line-height:16px;font-variant-numeric:tabular-nums}
.tpc{display:flex;flex-direction:column;align-items:flex-end}.hm .tpc b{font-size:var(--oi-fs-xl);line-height:22px;font-weight:600;letter-spacing:-.01em}.tpc i{font-size:var(--oi-fs-xxs);line-height:13px;color:var(--oi-sub)}
.tcv{position:relative;display:block;height:44px;margin:6px 0}.tcv svg{position:relative;display:block;width:calc(100% - 1.5px);height:44px;overflow:visible;fill:none;stroke:var(--oi-trace);stroke-width:1.25;stroke-linejoin:round}
.hm:not(.late) .tcv.pos svg{stroke:var(--oi-up)}.hm:not(.late) .tcv.neg svg{stroke:var(--oi-down)}
.tcv path{vector-effect:non-scaling-stroke}.tcv path.on{stroke:var(--oi-text);stroke-width:2.5;stroke-linecap:round}
.tcv i{position:absolute;left:0;right:0;height:1px;background:repeating-linear-gradient(90deg,var(--oi-trace) 0 3px,transparent 3px 6px)}.tcv i.on{background:repeating-linear-gradient(90deg,var(--oi-text) 0 3px,transparent 3px 6px)}
.tln{display:block;font-size:var(--oi-fs-sm);line-height:20px;font-variant-numeric:tabular-nums}
.trd{display:grid;grid-template-columns:minmax(0,1fr) auto 36px;align-items:baseline;height:20px;color:var(--oi-quiet)}.trd>*{text-align:right}.trd i{text-align:left}.trd em{font-size:var(--oi-fs-xs)}
.hm .trd.on b{color:var(--oi-text);font-weight:600}.trd em.x{justify-self:end;margin-right:-5px;padding:0 5px;border-radius:var(--oi-r-tag);line-height:16px;font-weight:600}
.trd em.x.pos{background:color-mix(in srgb,var(--oi-up) 18%,transparent)}.trd em.x.neg{background:color-mix(in srgb,var(--oi-down) 20%,transparent)}.trd s{display:inline-block;width:6px;height:1px;background:var(--oi-quiet);vertical-align:4px}
.trd.thd{height:14px;line-height:14px}.trd.thd>*{font-size:10.5px}

.tday{position:absolute;z-index:50;padding:6px 14px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-md);background:var(--oi-panel);box-shadow:var(--oi-shadow);font-size:var(--oi-fs-xs);white-space:nowrap;pointer-events:none}
.tkv{display:flex;align-items:center;justify-content:space-between;height:24px}.tkv span{color:var(--oi-sub)}.tkv b{font-weight:500}.tkv b .wt{color:inherit}
/* the detail's first line, the price, is on the card beside it (Vincent, 2026-12-24) */
.tday .tkv:first-child{display:none}
/* the watchlist */
.hwl{margin-top:20px}.hwh,.hwr{display:grid;grid-template-columns:48px var(--g);align-items:center;white-space:nowrap}
.hwh{height:28px}.hwh>*{padding-right:12px;text-align:right;font-size:var(--oi-fs-xxs);color:var(--oi-sub)}.hwh>.wp{grid-column:3}
.hwr{position:relative;height:36px;border-top:1px solid var(--oi-line)}.hwr:hover{background:var(--oi-raise)}.hwr>*{min-width:0;padding-right:12px;text-align:right}
.hwr>.st{padding:0 0 0 12px;text-align:left}.hm .hst{position:relative;z-index:1;display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:var(--oi-r-sm);color:var(--oi-sub);vertical-align:middle}
.hst .ic{width:16px;height:16px;fill:currentColor;stroke:none}.hm .hst:hover,.hwr:hover .hst{color:var(--oi-text)}
.hwr>.wmk{display:flex;align-items:center;gap:10px;padding-right:4px}.lk{display:flex;align-items:center;gap:6px;min-width:0}.lk::after{content:"";position:absolute;inset:0}
.lk:focus-visible{outline:0}.lk:focus-visible::after{outline:1px solid var(--oi-text);outline-offset:-1px}
.hwr .logo{flex:none;width:18px;height:18px;margin-right:2px;border-radius:50%;font-size:var(--oi-fs-xxs)}.hwr .tk{overflow:hidden;text-overflow:ellipsis}.hwr .dex{flex:none}
.hm .hev{position:relative;z-index:1;display:inline-flex;flex:none;align-items:center;gap:5px;height:24px;border-radius:var(--oi-r-tag);color:var(--oi-sub)}.hev span{font-size:var(--oi-fs-sm)}.hm .hev:hover,.hm .hev:focus-visible{color:var(--oi-text)}
.htip{position:absolute;z-index:60;height:20px;padding:0 7px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-tag);background:var(--oi-panel);color:var(--oi-text);font-size:var(--oi-fs-xxs);line-height:18px;white-space:nowrap}
.hwt .wlv{padding-left:20px;text-align:left}.hwt .wv{padding-left:12px;text-align:left}.hwr .lab{display:none}.hwr .wlv .lab:not(.lvn){display:inline}.hwt>div>.wf{padding-right:20px}
.hsp{display:block;width:120px;max-width:100%;height:22px;fill:none;stroke:var(--oi-sub);stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}.hsp[data-t=pos]{stroke:var(--oi-up)}.hsp[data-t=neg]{stroke:var(--oi-down)}.hsp polyline{vector-effect:non-scaling-stroke}
.hwr u{display:inline-block;width:60px}.hwr .wo u{width:42px}
.hwr.hsk{display:flex;padding:0 20px}.hwr.hsk .oi-sk{width:100%;padding:0}
/* the words behind an ⓘ, a card held */
.cpop[data-of^=ho]{width:300px;padding:12px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-md);background:var(--oi-panel);box-shadow:var(--oi-shadow);font-size:var(--oi-fs-xs);line-height:18px}.cpop[data-of^=ho] b{font-weight:600}.cpop[data-of^=ho] p{margin:4px 0 0}
.cpop[data-of^=ho]:not(.sheet) .ph3{display:none}
@media (max-width:1259px){.hm{--g:190fr 78fr 74fr 142fr 188fr 116fr 98fr 72fr 106fr}.hwt .ws{display:none}}
@media (max-width:1239px){.split .usd{display:none}.split{margin:0 20px 0 28px}}
@media (max-width:1099px){.hm{--g:190fr 78fr 74fr 188fr 116fr 98fr 72fr 106fr}.hwt .wv{display:none}.tcs{grid-template-columns:repeat(5,minmax(200px,1fr));overflow-x:auto;scrollbar-width:thin}}
@media (max-width:1023px){.hm{--g:172fr 78fr 74fr 188fr 116fr 98fr 72fr 106fr}}
@media (max-width:959px){.hm{--g:172fr 78fr 74fr 188fr 98fr 72fr 106fr}.hwt .wo{display:none}}
@media (max-width:899px){
.hm{padding:16px 0 12px;font-size:var(--oi-fs-phsm)}
.hoi{flex-wrap:wrap;height:auto;padding:0 16px}.hoi>.hlate{order:1;margin-right:0}.hm:not(.late:has(.htr)) .hoi.old>:is(em,.per),.hm.late:not(:has(.htr)) .hoi>:is(em,.per){display:none}.split{order:2}.hm .hii{margin:-8px 8px -8px 0;padding:8px 4px}.hm .htr .hii{margin-left:2px}.hm .tot{font-size:18px;line-height:21px}
.split{flex:0 0 100%;max-width:none;margin:8px 0 0;font-size:var(--oi-fs-xs)}.split .k{gap:4px}.hoi>.per{font-size:var(--oi-fs-xs)}
.hbh,.htr .hbh{height:44px;padding:0 8px 0 16px}.hm .hbh h2{font-size:var(--oi-fs-ph)}
.hm .htf button{position:relative;height:44px;padding:0 10px}.hm .htf [aria-pressed=true]{background:none;isolation:isolate}.hm .htf [aria-pressed=true]::before{content:"";position:absolute;inset:6px 0;z-index:-1;border-radius:var(--oi-r-sm);background:var(--oi-chip)}
.tch{height:36px;padding:0 16px}.hm .tch h3{font-size:var(--oi-fs-phsm)}.hm .tch button{height:36px}
/* a phone's list is one row of the same cards, swiped sideways */
.tcs{display:flex;gap:8px;padding:0 16px;overflow-x:auto;scroll-snap-type:x proximity;scroll-padding-left:16px;scrollbar-width:none}.tcs::-webkit-scrollbar{display:none}
.tcd{flex:none;width:250px;padding:10px 10px 8px;scroll-snap-align:start;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none}
.tct{gap:8px;height:40px}.tct .logo{width:26px;height:26px}.hm .tpc b{font-size:var(--oi-fs-lg)}.tcx{font-size:var(--oi-fs-phsm);line-height:18px}
.tln{font-size:var(--oi-fs-phsm);line-height:22px}.trd{grid-template-columns:minmax(0,1fr) auto 40px;height:22px}.trd em{font-size:var(--oi-fs-sm)}.trd.thd>*{font-size:var(--oi-fs-xxs)}
.hwl{margin-top:12px}.hwh{display:none}
.hwr{display:flex;flex-wrap:wrap;align-content:center;height:60px;padding:0 16px 0 52px}.hwh+.hwr{border-top:0}.hwt>.hwr:last-child{border-bottom:1px solid var(--oi-line)}
.hwr>*,.hwt>div>.wf{padding:0}.hm .hwr>.st,.hm .hwr>.wv,.hm .hwr>.wo,.hm .hwr>.ws,.hm .hwr>.wi{display:none}.hwr .lab{display:inline}
.hwr .logo{position:absolute;left:16px;top:17px;width:24px;height:24px;margin:0}
.hwr>.wmk{order:1;flex:1 1 0;gap:8px;font-size:var(--oi-fs-ph);line-height:20px}.hm .hev{gap:4px;height:20px;font-size:var(--oi-fs-sm)}
.hwr>.wd{order:2;margin-right:12px}.hwr>.wc{order:3;min-width:48px;font-size:var(--oi-fs-ph);line-height:20px}.hwr::after{content:"";order:4;flex:0 0 100%;height:3px}
.hwr>.wp{order:5;font-size:var(--oi-fs-sm);line-height:17px}.hwr>.wlv{order:6;flex:1 1 0;padding:0 8px;overflow:hidden;text-overflow:ellipsis;text-align:right;font-size:var(--oi-fs-sm)}.hwr>.wf{order:7;min-width:70px;font-size:var(--oi-fs-sm)}
.hwr.hsk{padding:0 16px}
.cpop.sheet[data-of^=ho]{width:auto;padding:0 16px calc(20px + env(safe-area-inset-bottom,0px));border-radius:var(--oi-r-xl) var(--oi-r-xl) 0 0;font-size:var(--oi-fs-phsm);line-height:21px}
.cpop.sheet[data-of^=ho]::before{content:"";display:block;width:36px;height:4px;margin:8px auto 4px;border-radius:2px;background:var(--oi-field)}
.cpop.sheet[data-of^=ho] .ph3{height:48px;margin:0;padding:0;border:0;font-size:var(--oi-fs-ph);line-height:48px}.cpop.sheet[data-of=hotrend] p{margin-top:8px}
.cpop.sheet[data-of=hoday]{padding-bottom:calc(16px + env(safe-area-inset-bottom,0px))}.tdh{display:flex;align-items:center;gap:8px;height:48px;margin-bottom:4px;border-bottom:1px solid var(--oi-line2);font-size:var(--oi-fs-ph)}
.tdh .logo{width:28px;height:28px;border-radius:50%}.cpop .tdh b{font-size:var(--oi-fs-lg)}.tdh em{margin-left:auto;font-style:normal;font-weight:600}
.cpop .tkv{height:32px}.cpop .tkv b{font-weight:500}.tgo{display:flex;align-items:center;justify-content:center;height:48px;margin-top:14px;border-radius:var(--oi-r-md);background:var(--oi-chip);color:var(--oi-text);font-size:var(--oi-fs-ph);font-weight:600}}
@media (max-width:380px){.tcd{width:224px;padding-left:8px}.tct .logo{width:22px;height:22px}.hm .tct .tk{font-size:var(--oi-fs-phsm)}.tpc i{font-size:10.5px}.tln{font-size:var(--oi-fs-sm)}.trd{grid-template-columns:minmax(0,1fr) auto 36px}.trd em{font-size:var(--oi-fs-xs)}}
@media (prefers-reduced-motion:no-preference){.tday,.cpop[data-of^=ho]{animation:oirise .12s ease-out}.cpop.sheet[data-of^=ho]{animation:oislide .12s ease-out}}
</style>"""
