"""THE HOME (framing `openinterests-reviews/90-home-watchlist/CADRAGE.md`, §4 point 4 and §5 lot 4; mock-ups v9 validated
by Vincent on 2026-12-09: « OK, c'est tout bon pour moi. »). It replaces the Home of lot H1 (Vincent, 2026-12-09: « Tu peux
jeter tout ce qu'on a et remplacer »; Market Outlook and Trade Signals: « Oui, tout retirer »): their bricks and their data
stay (`market/interpretation.py`, `ideas/home_ideas.py`, `docs/BRIQUES.md`), only the Home stops calling them.

« L'objectif, c'est d'avoir une home et une navigation globale qui soient vraiment utiles pour prendre des décisions
rapides et puis repérer les assets intéressants. » Three blocks, in his order:

- OPEN INTEREST (`oi_block`), as Coinglass's « Major Coins Open Interest »: four cards — Total its level, Crypto, TradFi
  and BTC their share of the Total before their level (« les pourcentages avant le montant en dollars ») —, a Lightweight
  Charts chart of the four lines in dollars, its axis in billions, each line's last value written as its card (`usd_b`,
  the same arithmetic as the chart's formatter: card and chart say the same figure at any width); the hover's tooltip
  (date and hour, the Total, then each line's share and dollars); the ⓘ its source and limits; the period in a menu,
  All by default, a period longer than the history greyed (« History since … »), the choice kept in the browser.
  Read from the files the capture keeps (`market/home_oi.py`), Ironflow's and Hydromancer's history before it (lot 5),
  the line broken across the days without data, the All period carried by the page.
- WATCHLIST (`watch_block`, the account's part): the assets starred, in their order, with Markets' figures on the
  watchlist's own period (kept with the list in the account): price, change, open interest $, OI % (contracts), funding
  as the asset page header's APR (spotting, story 7.6), Vol Perps and Vol Spot each with its change against the previous
  period in green or red under it (« — » without a spot market), the mini-curve drawn by the browser as the asset page's
  tiles draw theirs. A phone: one bigger line, logo, name, price, mini-curve, change. No block for a visitor or an empty
  list. A watched market with a spotting event alive: its emoji and close on the row (`spotting.live.marks`).
- MARKETS (`markets_block`): each theme, its columns as cards, the first three rows of each column AS MARKETS RANKS THEM
  FOR THE ACCOUNT (`columns.ranked` with its themes, its scope and its filters: one function, never a Home's filter), the
  period menu Markets' own (`scope.tf`, read and written there); a card's title opens Markets on its theme and column with
  the account's types; « None right now » for an empty column; funding in %/h, the asset page's figure.

A COMMON PAGE (plan A3): the same bytes for everybody, rendered each minute (`pages.home`) at the product's setting; the
account's part (`part`, `/api/home/part`) puts its watchlist and its Markets setting in place, blurred until then; a
visitor's period menu reads the product's setting at another period (`/api/home/markets`). Nothing of the page moves
when the part arrives: the watchlist's place is held by the browser's own count of it (`oi.home.w`, a convenience of the
viewer, never a figure), the cards hold three rows.

The design system unchanged (`docs/DESIGN-SYSTEM.md`): tokens, type scale, radii; the chart's four colours are the
mock-ups' (the Total the text's own)."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from urllib.parse import urlencode

from openinterests.app import columns as cl
from openinterests.app import ui
from openinterests.app.ui import h
from openinterests.market import home_oi

D = Decimal
H = 3_600_000
#: THE FOUR LINES, THEIR ORDER AND THEIR COLOURS (mock-ups v9): the Total in the text's colour
LINES = ("Total", "Crypto", "TradFi", "BTC")
COLOURS = {"Total": "#F2F2F0", "Crypto": "#8AB4FF", "TradFi": "#B794F6", "BTC": "#F7931A"}
#: THE CHART'S PERIODS (`home_oi.WINDOWS`), All the default (Vincent, comment of 2026-12-09)
PERIODS = tuple(home_oi.WINDOWS)
DEFAULT_PERIOD = "All"
#: THE ⓘ OF THE OPEN INTEREST (Vincent: « il faudra qu'elles soient affichées dans le petit i »): its source and limits
INFO = (("Open interest on Hyperliquid", ""),
        ("", "Hyperliquid's perp markets only, all of them, in dollars."),
        ("", "TradFi: every non-crypto market (stocks, indices, commodities, FX, pre-IPO, rates)."),
        ("", "%: share of the Total."))
#: THE TABLES' PERIODS, Markets' own (`columns.TIMEFRAMES`)
TIMEFRAMES = cl.TIMEFRAMES
#: A CARD'S ROWS: the first three of its column (Vincent: « le top 3 de chacune des colonnes »)
TOP = 3
NONE = "None right now"
CHEV = '<svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"></path></svg>'
TICK = '<svg class="tick" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12l5 5 9-10"></path></svg>'
DASH = '<span class="hdash">—</span>'


# -- figures -----------------------------------------------------------------------------------------------------------

def _half_up(x: float, places: str) -> Decimal:
    """`x` AS THE BROWSER'S `toFixed` WRITES IT (the chart's formatter): the double's exact value, a tie upward."""
    return D(x).quantize(D(places), rounding=ROUND_HALF_UP)


def usd_b(x) -> str:
    """« $8.84B »: dollars in billions, two decimals — the card's and the chart's figure (`JS`, `B`), one arithmetic."""
    return f"${_half_up(float(x) / 1e9, '0.01')}B"


def share(x, total) -> str:
    """« 59.8% »: a line's share of the Total, one decimal (`JS`, the tooltip's)."""
    return f"{_half_up(float(x) / float(total) * 100, '0.1')}%" if total else "—"


def money(x) -> str:
    """« $2.21B », « $391.1M », « $950.0K »: the watchlist's dollars (mock-ups v9), billions with two decimals as the
    open interest's cards."""
    x = D(str(x))
    for size, unit, places in ((D(10) ** 9, "B", "0.01"), (D(10) ** 6, "M", "0.1"), (D(10) ** 3, "K", "0.1")):
        if abs(x) >= size:
            return f"${(x / size).quantize(D(places), rounding=ROUND_HALF_UP)}{unit}"
    return f"${x.quantize(D('0.01'), rounding=ROUND_HALF_UP)}"


def funding_h(f: dict, source: "str | None" = None) -> "tuple[str, str] | None":
    """`(text, tone)`: the rate per hour as the asset page's Funding tile writes it (« 0.0013%/h »), at the column's
    venue (`source`, as `columns.row` reads it); None unread."""
    x = cl.value(f, "funding", "%/h", source)
    if x is None:
        return None
    return cl.value_text("funding", x, "%/h") + "/h", cl.tone("funding", cl.as_shown("funding", x, "%/h")).strip()


def _px(f: "dict | None", late: bool = False) -> str:
    """A market's price as Markets writes it; « — » unread, or the capture late (its price no longer current)."""
    return h(ui.price_text(f["mark"])) if f and f.get("mark") is not None and not late else "—"


def _name(coin: str) -> str:
    """The market's name (`ui.name`), its ticker in its own span: cut with an ellipsis where the row is short, its dex's
    badge whole (UX review of 40fbaabd, a long name at 900 to 1 180 px)."""
    t = ui.name(coin)
    i = t.find("<span")
    return f'<span class="tk">{t[:i]}</span>{t[i:]}' if i > 0 else f'<span class="tk">{t}</span>'


def _when(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%-d %b")


# -- open interest -----------------------------------------------------------------------------------------------------

def enabled(win: dict) -> dict:
    """{period: shown}: a period whose start the data do not reach greyed (`home_oi.offered`: longer than the history,
    or starting in a gap), All always."""
    got = (win or {}).get("offered") or {}
    return {p: p == "All" or bool(got.get(p)) for p in PERIODS}


def _item(k: str, *, on: bool, shown: bool = True) -> str:
    """A MENU'S CHOICE: checked when chosen, greyed when not offered."""
    state = ' class="on" aria-checked="true"' if on else ""
    return (f'<button type="button" role="menuitemradio" data-k="{h(k)}"{state}{"" if shown else " disabled"}>'
            f'<span>{h(k)}</span>{TICK}</button>')


def _menu(menu: str, chosen: str, items: str, *, cls: str = "") -> str:
    return (f'<div class="hdd{cls}" data-menu="{menu}"><button type="button" class="dd" aria-haspopup="menu" '
            f'aria-expanded="false"><span>{h(chosen)}</span>{CHEV}</button><div class="hmenu" role="menu" hidden>{items}</div>'
            f'</div>')


def period_menu(win: dict) -> str:
    """THE PERIOD'S MENU, Markets' drop-down: All chosen; a period the data do not reach greyed, and why said once (the
    days without data before the capture, else the history's first day)."""
    on = enabled(win)
    gap = _gap(win)
    why = f"No data {_span(*gap)}" if gap else f"History since {_when(win['first'])}" if win and win.get("first") else ""
    note = f'<div class="hnote">{h(why)}</div>' if why and not all(on.values()) else ""
    return _menu("oi", DEFAULT_PERIOD, "".join(_item(p, on=p == DEFAULT_PERIOD, shown=on[p]) for p in PERIODS) + note)


def oi_cards(win: dict) -> str:
    """THE FOUR CARDS (Coinglass's): the Total its level; Crypto, TradFi, BTC their share of the Total, then their level —
    the last value of each line, the chart's own last point."""
    usd = (win or {}).get("usd") or {}
    last = {k: usd[k][-1] for k in LINES if usd.get(k)}
    total = last.get("Total")
    out = ""
    for k in LINES:
        pct = "" if k == "Total" else f'<em>{share(last[k], total) if k in last and total else "—"}</em>'
        out += (f'<div class="hchip" data-s="{k}"><span>{k}</span>{pct}'
                f'<b>{usd_b(last[k]) if k in last else "—"}</b></div>')
    return out


def _day(ms: int, year: bool = True) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%-d %b %Y" if year else "%-d %b")


def _span(start: int, end: int) -> str:
    """« 1 Aug to 30 Nov 2026 », « 13 Oct 2025 to 29 Apr 2026 », « 18 to 30 Nov 2026 »: the first day's year only when
    it differs, its month only when it differs."""
    first, last = _day(start), _day(end)
    if first.split(" ", 1)[1] == last.split(" ", 1)[1]:
        return f"{first.split(' ', 1)[0]} to {last}"
    return f"{_day(start, year=first[-4:] != last[-4:])} to {last}"


def _gap(win: dict) -> "tuple | None":
    """`(first, last)` day without data between the history and the capture (lot 5); None without one."""
    if not (win and win.get("history")):
        return None
    last, capture = win["history"]
    start, end = last // home_oi.DAY * home_oi.DAY + home_oi.DAY, capture - 1
    return (start, end) if start <= end else None


def info_pop(win: dict) -> str:
    """THE ⓘ: the source and the limits of the four tiles, the last hour's."""
    del win
    #: THE CHART GONE (decision of 2026-12-14: « d'accord pour enlever le chart, mais […] garder […] les vignettes »), the
    #: lines on its history go with it: the tiles say the last hour
    return (f'<button type="button" class="hinfo" aria-label="About open interest" aria-expanded="false">{ui.ICON_INFO}'
            f'</button><div class="hpop" role="note" hidden>'
            + "".join(f"<b>{h(t)}</b>" if t else f"<p>{h(p)}</p>" for t, p in INFO) + "</div>")



def oi_block(win: dict) -> str:
    """THE OPEN INTEREST: its title and ⓘ, its four tiles — THE CHART REMOVED, its period menu and its points with it
    (framing 93-markets-levels, lot 3; Vincent, 2026-12-14: « je suis d'accord pour enlever le chart, mais j'aimerais bien
    garder pour l'instant au moins les vignettes »)."""
    return (f'<section class="hsec hoi" id="hoi"><div class="hhead"><h2>Open interest{info_pop(win)}</h2></div>'
            f'<div class="hchips" id="hoic">{oi_cards(win)}</div></section>')


# -- markets -----------------------------------------------------------------------------------------------------------

def _slug(text: str) -> str:
    """A column's name in Markets' address (`columns.SCRIPT`, `colOf`): its title's first words, one word."""
    return re.sub(r"[^a-z0-9]+", "-", text.split(" · ")[0].lower()).strip("-")


def markets_href(view: str, spec: dict, types) -> str:
    """WHERE A CARD'S TITLE LEADS: Markets on its theme and column, with the account's types (Markets' entry point,
    `?theme=&col=&type=`, read for the visit without saving anything) — its other filters and period its own."""
    return "/markets/?" + urlencode([("theme", view), ("col", _slug(cl.title(spec))), *(("type", t) for t in types)])


def card_rows(table: dict, spec: dict, *, scope: dict, cats: bool) -> tuple:
    """`(first three, read)`: a column's first three AS MARKETS RANKS THEM (`columns.ranked`, the scope first then the
    column); `read`, a market of the scope read at all — none read is UNKNOWN, never « None right now »."""
    rows, unknown = cl.ranked(table, spec, scope=scope, cats_read=cats)
    if rows:
        return rows[:TOP], True
    judged = sum(1 for f in table.values() if cl.admit(f, scope, cats_read=cats) != "failed")
    return [], judged > len(unknown)


def card_row(coin: str, f: dict, spec: dict) -> str:
    """A ROW: logo, name, price, the column's figure — funding per hour at the column's venue, the asset page's unit
    (one unit on the Home)."""
    m, w = spec["metric"], spec.get("window")
    if spec.get("level") in cl.LEVEL_GROUPS:
        #: A LEVELS CARD (framing 93, mock-ups v24): the nearest level, « 1.8% under High », and the column's figure under
        #: it, « OI −20.4% » — no price move, no room for it at a card's width
        lv = (f.get("lvl") or {}).get(spec["level"]) or {}
        v = cl.value(f, m, w, spec.get("source"))
        tone = cl.tone(m, cl.as_shown(m, v, w)).strip()
        return (f'<a class="hcr" href="{h(ui.asset_href(coin))}" data-coin="{h(coin)}" data-lv="{h(spec["level"])}">'
                f'{ui.logo(coin)}<span class="hcm"><b class="name">{_name(coin)}</b><em>{_px(f)}</em></span>'
                f'<span class="hlvl"><b class="hcv"><span class="nw">{h(lv.get("n", ""))}</span> '
                f'<span class="sd">{h(lv.get("l", ""))}</span></b>'
                f'<em class="lvo{" " + tone if tone else ""}">{h(cl.METRICS[m]["short"])} {h(cl.figure_text(m, v, w))}</em>'
                f'</span></a>')
    if m == "funding":
        got = funding_h(f, spec.get("source")) or ("—", "")
        text, tone = got[0], got[1]
    else:
        v = cl.value(f, m, w, spec.get("source"))
        text, tone = cl.figure_text(m, v, w), cl.tone(m, cl.as_shown(m, v, w)).strip()
    return (f'<a class="hcr" href="{h(ui.asset_href(coin))}" data-coin="{h(coin)}">{ui.logo(coin)}'
            f'<span class="hcm"><b class="name">{_name(coin)}</b><em>{_px(f)}</em></span>'
            f'<b class="hcv{" " + tone if tone else ""}">{h(text)}</b></a>')


def cards(table: dict, config: dict, *, cats: bool, read: bool = True) -> str:
    """EVERY THEME'S CARDS AT A SETTING (`config`: Markets' own, `columns.load` or `default`): each theme its columns as
    saved, a column of ideas set aside as Markets does (`board`). `read`: a capture to rank — else each card says « — »."""
    types = ((config or {}).get("scope") or {}).get("types") or []
    out = ""
    for view, name in cl.VIEWS:
        conf = dict(config, view=view)
        scope = cl.scope_of(conf)
        got = ""
        for spec in cl.saved_columns(conf):
            if cl.is_ideas(spec):
                continue
            shown = cl.effective(spec, scope)
            rows, seen = card_rows(table, spec, scope=scope, cats=cats) if read else ([], False)
            body = ("".join(card_row(c, f, shown) for c, f in rows) if rows
                    else f'<div class="hnone">{NONE if seen else "—"}</div>')
            got += (f'<div class="hcard" data-col="{h(_slug(cl.title(spec)))}"><a class="hct" '
                    f'href="{h(markets_href(view, spec, types))}">{h(cl.title(spec))}<span>›</span></a>{body}</div>')
        out += f'<div class="hth" data-view="{view}"><h3>{h(name)}</h3><div class="hcards">{got}</div></div>'
    return out


def tf_menu(menu: str, tf: str) -> str:
    """A TABLE'S PERIOD (Markets' four): `menu` « mtf » (Markets' scope) or « wtf » (the watchlist's own)."""
    return _menu(menu, tf, "".join(_item(t, on=t == tf) for t in TIMEFRAMES), cls=" htf")


def markets_block(table: dict, config: dict, *, cats: bool, late: bool, read: bool) -> str:
    """MARKETS' TOP 3 (no line under a title, no scope line, no « Markets › »: Vincent, 2026-12-09), blurred until the
    account's part puts its setting in place; « Data delayed » beside its period when the capture is late."""
    tf = ((config or {}).get("scope") or {}).get("tf") or "24h"
    wait = ' hwait" aria-busy="true" inert="'
    return (f'<section class="hsec hmk" id="hmk"><div class="hhead"><h2>Markets</h2><span class="grow"></span>'
            f'<span id="hmkd">{cl.DELAYED if late else ""}</span><div class="hmw{wait}">{tf_menu("mtf", tf)}</div></div>'
            f'<div class="hmkc{wait}" id="hmkc">{cards(table, config, cats=cats, read=read)}</div></section>')


# -- the watchlist -----------------------------------------------------------------------------------------------------

def _figure(f: "dict | None", metric: str, tf: str) -> tuple:
    """`(text, tone)` of a watchlist's figure, Markets' own text (`columns.value_text`); unread, « — »."""
    x = cl.value(f, metric, tf) if f else None
    if x is None:
        return None, ""
    return cl.value_text(metric, x, tf), cl.tone(metric, cl.as_shown(metric, x, tf)).strip()


def _cell(text, tone="", under=None) -> str:
    if text is None:
        return f'<span class="hwc">{DASH}</span>'
    sub = "" if under is None else (f'<small class="{under[1]}">{h(under[0])}</small>' if under[0] else "")
    return f'<span class="hwc{" " + tone if tone else ""}">{h(text)}{sub}</span>'


def funding_apr(f: dict) -> "tuple[str, str] | None":
    """`(« 10.5% APR », tone)`: THE WATCHLIST'S FUNDING, THE ASSET PAGE HEADER'S APR (`asset_page.funding_text`) on the
    same rate (SP-REQ-73; Vincent, 2026-12-16: « afficher les fundings en annualized »), its tone the row's as served;
    None unread."""
    from openinterests.app import asset_page
    got = funding_h(f)
    if got is None or f.get("funding") is None:
        return None
    return f"{asset_page.funding_text(f['funding'])[1]} APR", got[1]


def watch_row(coin: str, f: "dict | None", tf: str, *, late: bool = False, mark: "tuple | None" = None) -> str:
    """ONE STARRED ASSET (mock-ups v9): its figures on the watchlist's period; on a phone, logo, name, price, mini-curve
    and change only (Vincent, 2026-12-09: « c'est trop petit, c'est trop chargé »). The capture late: its price « — »,
    as Markets says it (`columns.facts` has already left its figures unread).

    `mark`, `(emoji, close time, name)`: THE EVENT ALIVE ON THIS MARKET (spotting, story 7.6; `home-event-*` validated by
    Vincent on 2026-12-16): the emoji and the close, small and muted, after the name at 1 280; on a phone the emoji on
    the logo's corner and the close under the change. The event named for screen readers; no row grows."""
    chg = _figure(f, "price_change", tf)
    oi = (money(f["oi"]), "") if f and f.get("oi") is not None else (None, "")
    fr = funding_apr(f) if f else None
    perps, spot = cl.value(f, "volume_usd", tf) if f else None, cl.value(f, "volume_spot", tf) if f else None
    emo = when = ""
    if mark:
        #: THE ONE EMOJI THE HOME CARRIES, KEPT BY VINCENT (« Laisse les emojis »): marked so for the presentation check
        emo = (f'<span class="hemo" role="img" aria-label="{h(mark[2])}" data-emoji-kept>{h(mark[0])}</span>'
               f'<span class="hevt">{h(mark[1])}</span>')
        when = f'<span class="hevt2">{h(mark[1])}</span>'
    return (f'<a class="hwr{" hevm" if mark else ""}" href="{h(ui.asset_href(coin))}" data-coin="{h(coin)}">'
            f'{ui.logo(coin)}'
            f'<span class="hwn"><b class="name">{_name(coin)}{emo}</b><em>{_px(f, late)}</em></span>'
            + _cell(*chg) + _cell(*oi) + _cell(*_figure(f, "oi_change", tf))
            + _cell(*(fr or (None, "")))
            + (_cell(money(perps), "", _figure(f, "volume_change", tf)) if perps is not None else _cell(None))
            + (_cell(money(spot), "", _figure(f, "spot_volume_change", tf)) if spot is not None else _cell(None))
            + f'<span class="hwc hwsp"><svg class="hsp" data-coin="{h(coin)}" data-t="{chg[1]}" viewBox="0 0 96 28" '
              f'preserveAspectRatio="none" aria-hidden="true"></svg></span>'
            + f'<span class="hwm{" " + chg[1] if chg[1] else ""}">{h(chg[0]) if chg[0] else DASH}{when}</span>'
            #: ON A PHONE, THE OPEN INTEREST'S CHANGE AND THE FUNDING WHERE THE MINI-CURVE STOOD (Vincent, 2026-12-14:
            #: « mettre l'open interest et le funding dans la watchlist au téléphone »); the computer's columns unchanged
            + (lambda oc, fr_: f'<span class="hwx"><b class="{oc[1]}">OI {h(oc[0]) if oc[0] else "—"}</b>'
               f'<small class="{fr_[1]}"><u>Funding</u> {h(fr_[0]) if fr_[0] else "—"}</small></span>')(
                _figure(f, "oi_change", tf), fr or (None, ""))
            + '</a>')


def watch_block(table: dict, coins: list, tf: str, *, late: bool = False, marks: "dict | None" = None) -> str:
    """THE WATCHLIST: its count, its own period, its table — nothing for an empty list (Vincent: « oui ok »). `marks`:
    `{coin: (emoji, close time, name)}`, the events alive on the account's watched markets (`spotting.live.marks`)."""
    if not coins:
        return ""
    head = (f'<div class="hwh"><span>Asset</span><span>{h(tf)}</span><span>Open interest</span><span>OI % {h(tf)}</span>'
            f'<span>Funding</span><span>Vol Perps {h(tf)}</span><span>Vol Spot {h(tf)}</span><span></span></div>')
    rows = "".join(watch_row(c, table.get(c), tf, late=late, mark=(marks or {}).get(c)) for c in coins)
    return (f'<div class="hhead"><h2>Watchlist<span class="hcount">{len(coins)}</span></h2>{tf_menu("wtf", tf)}</div>'
            f'<div class="hwt">{head}{rows}</div>')


#: THE WATCHLIST'S PLACE HELD BEFORE THE PART (« nothing jumps »): the rows this browser last drew, blurred skeletons;
#: none on a first visit or for a visitor — the count a convenience of the viewer, never a figure shown
HOLD = ('<script>(function(){var n=0;try{n=+localStorage.getItem("oi.home.w")||0;}catch(e){}'
        'var s=document.getElementById("hwl");if(!s||!(n>0))return;n=Math.min(n,100);var r="";'
        'for(var i=0;i<n;i++)r+=\'<div class="hwr hsk"><span class="oi-sk"></span></div>\';'
        's.innerHTML=\'<div class="hhead"><h2>Watchlist</h2></div><div class="hwt"><div class="hwh"></div>\'+r+"</div>";'
        's.hidden=false;s.classList.add("hwait");})();</script>')


# -- the account's part ------------------------------------------------------------------------------------------------

def part(table: dict, config: dict, watch: dict, *, cats: bool, late: bool, read: bool = True,
         marks: "dict | None" = None) -> dict:
    """THE HOME'S ACCOUNT PART (`/api/home/part`): its watchlist on its own period, its Markets cards at its setting, and
    the scope Markets' menu writes back (`/api/markets/scope`, with its version). `marks`: the events alive on its
    watched markets, carried in this one response (AD-21: no request added)."""
    coins = list((watch or {}).get("coins") or [])
    wtf = (watch or {}).get("tf") or "24h"
    scope = (config or {}).get("scope") or {}
    return {"watch": {"tf": wtf, "n": len(coins),
                      "html": watch_block(table, coins, wtf, late=late or not read, marks=marks)},
            "markets": {"tf": scope.get("tf") or "24h", "scope": scope, "scope_v": (config or {}).get("scope_v"),
                        "late": late, "html": cards(table, config, cats=cats, read=read)}}


def visitor_markets(table: dict, tf: str, *, cats: bool, read: bool = True) -> dict:
    """A VISITOR'S MARKETS AT ANOTHER PERIOD (`/api/home/markets`): the product's setting, nothing kept."""
    tf = tf if tf in TIMEFRAMES else "24h"
    conf = cl.default()
    conf["scope"] = dict(conf["scope"], tf=tf)
    return {"tf": tf, "html": cards(table, conf, cats=cats, read=read)}


# -- the page ----------------------------------------------------------------------------------------------------------

def body(win: dict, table: dict, *, config: dict, cats: bool, late: bool, read: bool) -> str:
    return (CSS + '<div class="hm"><main class="hmain">' + oi_block(win)
            + '<section class="hsec hwl" id="hwl" hidden></section>' + HOLD
            + markets_block(table, config, cats=cats, late=late, read=read) + "</main></div>"
            + f'<script>{JS}</script>')


def page(win: dict, table: dict, *, config: "dict | None" = None, cats: bool = True, late: bool = False,
         read: bool = True) -> str:
    """THE HOME, for everybody (`common`): `win`, the open interest's All period (`home_oi.window`); `table`, Markets'
    facts of the capture (`columns.facts`); `config`, the product's setting; `late`, the capture past its time; `read`,
    a capture at all."""
    html = body(win, table, config=config or cl.default(), cats=cats, late=late, read=read)
    return ui.shell("Home", "Home", html, wide=True, common=True)


#: THE PAGE'S SCRIPT: the chart, its tooltip and its period; the menus; the account's part (`/api/home/part`) and the
#: minute's new version drawn in place (`oiInPlace`), the part read again; the watchlist's mini-curves, read by the
#: browser from Hyperliquid at the asset page's units (`market_data.SCRIPT`'s `STEP`). An open menu holds the minute
#: (`data-still`); a part older than the last asked is dropped
JS = r"""(function(){
var COL=@COLOURS@,LINES=["Total","Crypto","TradFi","BTC"],K="oi.home.oi",WK="oi.home.w";
var R=document.getElementById("hoi"),CH=document.getElementById("hoichart"),MK=document.getElementById("hmk"),
  WL=document.getElementById("hwl");
function B(v){return "$"+(v/1e9).toFixed(2)+"B";}
function P(v,t){return t?(v/t*100).toFixed(1)+"%":"—";}
function store(k,v){try{if(v==null)localStorage.removeItem(k);else localStorage.setItem(k,v);}catch(e){}}
function kept(k){try{return localStorage.getItem(k);}catch(e){return null;}}
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#x27;"}[c];});}
//: THE CHART: four lines in dollars, one scale in billions, each line's last value written as its card (`usd_b`); a
//: gap's steps (`home_oi._broken`, null) points without a value, keeping its width; the library drawing a line across
//: them, the segment from the last value before a gap transparent: the line stops there, never drawn across it; the
//: period whole at a phone's width (`minBarSpacing`: All since May 2023 is about 1 300 points); the present readable:
//: each line's last value a point, the time scale's right offset clear of the price tags; Total drawn first and wider,
//: a white band under Crypto wherever they are equal (before HIP-3, and while Ironflow has no HIP-3 row)
var C=null,S={},PT={},TIP=null,DATA=null,WIN="All";
//: THE AXIS'S MARKS, IN UTC: a year, a month, a day with its month (« Sep 11 », never a lone « 11 »), an hour
var MON=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
function TICK(s,k){var d=new Date(s*1000),m=MON[d.getUTCMonth()];return k===0?""+d.getUTCFullYear():k===1?m:k===2?m+" "+d.getUTCDate()
  :("0"+d.getUTCHours()).slice(-2)+":"+("0"+d.getUTCMinutes()).slice(-2);}
function chart(){if(C||!window.LightweightCharts||!CH)return C;var L=window.LightweightCharts;
  C=L.createChart(CH,{autoSize:true,layout:{background:{color:"transparent"},textColor:"#9A9A96",fontSize:11,attributionLogo:false},
    grid:{vertLines:{color:"#17171A"},horzLines:{color:"#17171A"}},rightPriceScale:{borderVisible:false,scaleMargins:{top:.12,bottom:.08}},
    timeScale:{borderVisible:false,timeVisible:true,secondsVisible:false,minBarSpacing:.1,tickMarkFormatter:TICK},crosshair:{mode:0},localization:{priceFormatter:B},handleScroll:false,handleScale:false});
  LINES.forEach(function(k){S[k]=C.addSeries(L.LineSeries,{color:COL[k],lineWidth:k==="Total"?3:1.5,priceLineVisible:false,
    lastValueVisible:true,priceFormat:{type:"custom",formatter:B,minMove:1e7}});
    try{PT[k]=L.createSeriesMarkers(S[k],[]);}catch(e){}});
  TIP=document.createElement("div");TIP.className="htip";CH.appendChild(TIP);
  C.subscribeCrosshairMove(function(e){if(!e.time||!e.point){TIP.hidden=true;return;}
    tip(e.time,e.point.x,e.point.y,function(k){var d=e.seriesData.get(S[k]);return d?d.value:null;});});
  return C;}
//: THE TOOLTIP, AS COINGLASS'S: the date and hour, the Total, then each line's share of it and its dollars; in the chart
function tip(t,px,py,val){var tot=val("Total");if(tot==null&&val("BTC")==null){TIP.hidden=true;return;}
  var d=new Date(t*1000).toISOString(),w=CH.clientWidth,tw=Math.min(250,w-16);
  TIP.innerHTML='<div class="htt"><span>'+d.slice(0,10)+" "+d.slice(11,16)+"</span><b>"+(tot==null?"":B(tot))+"</b></div>"
    +["Crypto","TradFi","BTC"].map(function(k){var v=val(k);return '<div class="htr"><i style="background:'+COL[k]+'"></i><span>'+k
      +"</span><em>"+(v==null?"—":P(v,tot))+"</em><b>"+(v==null?"—":B(v))+"</b></div>";}).join("");
  TIP.hidden=false;TIP.style.width=tw+"px";
  var x=px+18+tw>w-70?px-18-tw:px+18;TIP.style.left=Math.max(8,Math.min(x,w-tw-8))+"px";
  TIP.style.top=Math.max(8,Math.min(py-40,CH.clientHeight-TIP.offsetHeight-8))+"px";}
//: A NEW PERIOD, A NEW CHART: the library keeps the former period's bar spacing when its data are replaced (All's 1 300
//: points, then 1Y's 370 drawn at the same spacing); the same period read again keeps its chart
function draw(doc){if(C&&(DATA&&DATA.w)!==(doc&&doc.w)){C.remove();C=null;S={};PT={};if(TIP)TIP.remove();}
  DATA=doc;if(!chart())return cards(doc);var t=(doc&&doc.t)||[];
  LINES.forEach(function(k){var u=((doc&&doc.usd)||{})[k]||[];S[k].setData(t.map(function(x,i){var s=Math.floor(x/1000);
    return u[i]==null?{time:s}:u[i+1]===null?{time:s,value:u[i],color:"transparent"}:{time:s,value:u[i]};}));
    var j=u.length-1;while(j>=0&&u[j]==null)j--;
    if(PT[k])PT[k].setMarkers(j<0?[]:[{time:Math.floor(t[j]/1000),position:"atPriceMiddle",price:u[j],color:COL[k],shape:"circle",size:1}]);});
  C.timeScale().applyOptions({rightOffset:Math.max(3,Math.round(t.length*.04))});C.timeScale().fitContent();cards(doc);}
//: THE CARDS WRITTEN FROM THE SERIES DRAWN (code review of 40fbaabd): a period read after the page carries a newer open
//: hour — the cards say its last point, with the chart's own formatter, never the render's
function cards(doc){var u=(doc&&doc.usd)||{},tot=(u.Total||[]).slice(-1)[0];if(tot==null)return;
  [].forEach.call(document.querySelectorAll("#hoic .hchip"),function(c){var s=u[c.dataset.s]||[],v=s[s.length-1],b=c.querySelector("b"),
    e=c.querySelector("em");if(v==null)return;if(b)b.textContent=B(v);if(e)e.textContent=P(v,tot);});}
//: WHAT THE CHART'S LABELS SAY, read by the tests (the card's figure, `usd_b`): each line's last value through its formatter
window.oiHomeChart={period:function(){return DATA&&DATA.w;},last:function(){var o={};LINES.forEach(function(k){var u=((DATA||{}).usd||{})[k]||[];
  if(u.length)o[k]=S[k]?S[k].priceFormatter().format(u[u.length-1]):B(u[u.length-1]);});return o;},
  hover:function(i){var t=DATA.t[i];C.setCrosshairPosition(DATA.usd.Total[i],Math.floor(t/1000),S.Total);
    tip(Math.floor(t/1000),C.timeScale().timeToCoordinate(Math.floor(t/1000)),S.Total.priceToCoordinate(DATA.usd.Total[i]),
      function(k){return DATA.usd[k][i];});}};
function embedded(root){var e=(root||document).querySelector("#hoid");try{return JSON.parse(e.textContent)||{};}catch(x){return {};}}
var SEQ=0;
function period(w){var n=++SEQ;WIN=w;if(w==="All")return draw(embedded());
  fetch("/api/home/oi?w="+encodeURIComponent(w),{cache:"no-store"}).then(function(r){if(!r.ok)throw r.status;return r.json();})
    .then(function(j){if(n===SEQ)draw(j);}).catch(function(){});}
function label(dd,k){var b=dd.querySelector(".dd span");if(b)b.textContent=k;
  [].forEach.call(dd.querySelectorAll("[data-k]"),function(x){var on=x.dataset.k===k;x.classList.toggle("on",on);
    if(on)x.setAttribute("aria-checked","true");else x.removeAttribute("aria-checked");});}
function oiMenu(){return R&&R.querySelector('[data-menu="oi"]');}
(function(){var w=kept(K),m=oiMenu(),b=w&&m&&m.querySelector('[data-k="'+w+'"]');
  if(b&&!b.disabled){label(m,w);period(w);}else period("All");})();
//: THE ⓘ: its source and limits, under the title, closed by a tap elsewhere
function pop(open){var b=R&&R.querySelector(".hinfo"),p=R&&R.querySelector(".hpop");if(!b||!p)return;
  p.hidden=!open;b.setAttribute("aria-expanded",open?"true":"false");if(open)p.setAttribute("data-still","");else p.removeAttribute("data-still");}
//: THE MENUS (Markets' drop-down): one open at a time, held through the minute; Escape or a tap elsewhere closes it
function shut(){[].forEach.call(document.querySelectorAll(".hmenu:not([hidden])"),function(m){m.hidden=true;m.removeAttribute("data-still");
  var b=m.previousElementSibling;if(b)b.setAttribute("aria-expanded","false");});}
document.addEventListener("click",function(e){var t=e.target;if(!t.closest)return;
  var i=t.closest(".hinfo");if(i){var p=R.querySelector(".hpop");shut();pop(p.hidden);return;}
  if(!t.closest(".hpop"))pop(false);
  var dd=t.closest(".hdd>.dd");if(dd){var m=dd.nextElementSibling,was=!m.hidden;shut();if(!was){m.hidden=false;m.setAttribute("data-still","");
    dd.setAttribute("aria-expanded","true");}return;}
  var it=t.closest(".hmenu [data-k]");if(it){if(it.disabled)return;var box=it.closest(".hdd");shut();choose(box,box.dataset.menu,it.dataset.k);return;}
  if(!t.closest(".hmenu"))shut();});
document.addEventListener("keydown",function(e){if(e.key==="Escape"){shut();pop(false);}});
//: THE ACCOUNT'S PART: its watchlist and its Markets setting; a visitor's (401) the product's setting, no watchlist
var ME=null,VIS=false,FIRST=true,PSEQ=0,VTF="24h";
function wait(el,on){if(!el)return;el.classList.toggle("hwait",on);if(on){el.setAttribute("aria-busy","true");el.setAttribute("inert","");}
  else{el.removeAttribute("aria-busy");el.removeAttribute("inert");}}
function mkWait(on){[].forEach.call(MK.querySelectorAll(".hmkc,.hmw"),function(e){wait(e,on);});}
function mkMenu(){return MK.querySelector('[data-menu="mtf"]');}
function watch(w){if(!w||!w.n){WL.hidden=true;WL.innerHTML="";store(WK,null);wait(WL,false);return;}
  WL.innerHTML=w.html;WL.hidden=false;wait(WL,false);store(WK,String(w.n));sparks(w.tf);}
function own(j){ME=j;VIS=false;watch(j.watch);document.getElementById("hmkc").innerHTML=j.markets.html;
  label(mkMenu(),j.markets.tf);late(j.markets.late);mkWait(false);FIRST=false;}
function late(on){var d=document.getElementById("hmkd");if(d)d.innerHTML=on?'@DELAYED@':"";}
function visitor(){ME=null;VIS=true;watch(null);mkWait(false);FIRST=false;}
function failed(){if(!FIRST)return;if(!WL.querySelector(".hwr:not(.hsk)"))watch(null);mkWait(false);FIRST=false;}
function part(){var n=++PSEQ,over=false,tm=setTimeout(function(){over=true;if(n===PSEQ)failed();},5000);
  fetch("/api/home/part",{cache:"no-store"}).then(function(r){if(over||n!==PSEQ)return;clearTimeout(tm);
    if(r.status===401||r.status===403)return visitor();if(!r.ok)throw r.status;
    return r.json().then(function(j){if(n===PSEQ)own(j);});}).catch(function(){if(n===PSEQ&&!over){clearTimeout(tm);failed();}});}
function post(u,b){return fetch(u,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify(b)})
  .then(function(r){return r.json().catch(function(){return {};});});}
function choose(box,menu,k){if(menu==="oi"){label(box,k);store(K,k==="All"?null:k);return period(k);}
  if(menu==="wtf"){label(box,k);wait(WL,true);post("/api/watchlist",{tf:k}).then(part,part);return;}
  if(menu==="mtf"){label(box,k);mkWait(true);
    if(ME){var sc=ME.markets.scope||{};post("/api/markets/scope",{tf:k,types:sc.types||[],where:sc.where||[],v:ME.markets.scope_v})
      .then(part,part);return;}
    VTF=k;visitorMarkets(k);}}
function visitorMarkets(k){var n=++PSEQ;fetch("/api/home/markets?tf="+encodeURIComponent(k),{cache:"no-store"})
  .then(function(r){if(!r.ok)throw r.status;return r.json();}).then(function(j){if(n!==PSEQ)return;
    document.getElementById("hmkc").innerHTML=j.html;label(mkMenu(),j.tf);mkWait(false);})
  .catch(function(){if(n===PSEQ){label(mkMenu(),"24h");VTF="24h";mkWait(false);}});}
//: THE MINI-CURVES (the asset page's tiles' units): one read per asset and period, kept a minute; the curve drawn kept
//: through the part's minute (`DRAWN`, UX review of 40fbaabd: never blank between two reads), replaced only by a read
//: that succeeds; a first read that fails leaves its place empty, never a curve invented
var STEP={"1h":["5m",12,300],"4h":["15m",16,900],"24h":["1h",24,3600],"7d":["4h",42,14400]},CS={},DRAWN={};
function closes(c,tf){var s=STEP[tf]||STEP["24h"],k=c+"|"+tf,x=CS[k];if(x&&Date.now()-x.at<60000)return x.p;var now=Date.now();
  var p=fetch("https://api.hyperliquid.xyz/info",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({type:"candleSnapshot",req:{coin:c,interval:s[0],startTime:now-(s[1]+1)*s[2]*1000,endTime:now}})})
    .then(function(r){if(!r.ok)throw r.status;return r.json();}).then(function(cs){if(!Array.isArray(cs)||cs.length<2)throw 0;
      return cs.slice(-s[1]-1).map(function(k){return +k.c;});});
  p.catch(function(){delete CS[k];});CS[k]={at:Date.now(),p:p};return p;}
function sparks(tf){[].forEach.call(WL.querySelectorAll(".hsp[data-coin]"),function(e){var dk=e.dataset.coin+"|"+tf+"|"+e.dataset.t;
  if(DRAWN[dk])e.innerHTML=DRAWN[dk];closes(e.dataset.coin,tf).then(function(xs){
  var lo=Math.min.apply(null,xs),hi=Math.max.apply(null,xs),sp=(hi-lo)||1,W=96,Hh=28;
  var pts=xs.map(function(v,i){return (i*W/(xs.length-1)).toFixed(1)+","+(Hh-2-(v-lo)/sp*(Hh-4)).toFixed(1);}).join(" ");
  var t=e.dataset.t,col=t==="pos"?"var(--oi-up)":t==="neg"?"var(--oi-down)":"var(--oi-sub)";
  e.innerHTML=DRAWN[dk]='<polyline points="'+pts+'" fill="none" stroke="'+col+'" stroke-width="1.5" vector-effect="non-scaling-stroke"/>';},
  function(){});});}
//: THE MINUTE'S NEW VERSION, DRAWN IN PLACE: the cards and the All period's points; Markets' cards the product's for a
//: visitor at its period, the account's part read again otherwise — the chart, the watchlist and the menus kept
window.oiInPlace=function(nw){var c=nw.querySelector("#hoic"),d=nw.querySelector("#hoid"),m=nw.querySelector('[data-menu="oi"] .hmenu');
  if(c)document.getElementById("hoic").innerHTML=c.innerHTML;
  if(d){document.getElementById("hoid").textContent=d.textContent;if(WIN==="All")draw(embedded());else period(WIN);}
  var mm=oiMenu();if(m&&mm){var was=mm.querySelector(".hmenu");m.hidden=was.hidden;if(!was.hidden)m.setAttribute("data-still","");
    was.replaceWith(m);label(mm,WIN);}
  if(VIS){var nd=nw.querySelector("#hmkd");if(nd)document.getElementById("hmkd").innerHTML=nd.innerHTML;
    if(VTF==="24h"){var nc=nw.querySelector("#hmkc");if(nc)document.getElementById("hmkc").innerHTML=nc.innerHTML;}else visitorMarkets(VTF);}
  else part();
  return true;};
part();
//: BACK ON THE PAGE FROM THE BROWSER'S CACHE: read again
window.addEventListener("pageshow",function(e){if(e.persisted&&!VIS)part();});
})();"""
JS = JS.replace("@COLOURS@", json.dumps(COLOURS, separators=(",", ":"))).replace(
    "@DELAYED@", cl.DELAYED.replace("'", "\\'"))

#: MOCK-UPS V9 ON THE DESIGN SYSTEM'S TOKENS: colours var(--oi-*), sizes var(--oi-fs-*), radii 12; the one breakpoint,
#: 900 px. The content 1 024 px wide on a computer, as the mock-ups'
CSS = """<style>
.hm{max-width:1104px;margin:0 auto;padding:16px}
.hmain{display:block;padding:20px 24px 48px}
.hsec{margin:0 0 36px}
.hhead{display:flex;align-items:center;gap:12px;min-height:30px;margin:0 0 12px}
.hhead h2{position:relative;display:flex;align-items:center;gap:4px;margin:0;font-size:var(--oi-fs-lg);font-weight:600;color:var(--oi-text)}
.hhead .hdd{margin-left:auto}.hhead .grow{flex:1}.hhead .grow~.hmw .hdd{margin-left:0}
.hhead .ppill{margin:0}
.hcount{margin-left:6px;padding:2px 6px;border-radius:5px;background:var(--oi-chip);color:var(--oi-soft);font-size:var(--oi-fs-xs);font-weight:500}
.hinfo{display:inline-flex;align-items:center;justify-content:center;width:24px;height:24px;padding:0;border:0;background:none;color:var(--oi-dim);cursor:pointer}
.hinfo svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round}
.hpop{position:absolute;left:0;top:calc(100% + 8px);z-index:40;width:300px;max-width:calc(100vw - 48px);padding:12px 14px;border-radius:12px;background:var(--oi-raise);border:1px solid var(--oi-line2);box-shadow:0 12px 32px rgba(0,0,0,.5);font-size:var(--oi-fs-sm);font-weight:400;line-height:18px;color:var(--oi-sub)}
.hpop b{display:block;color:var(--oi-text);font-weight:600;margin-bottom:6px}.hpop p{margin:0 0 6px}.hpop p:last-child{margin:0}
.hdd{position:relative}
.hdd .dd{display:inline-flex;align-items:center;gap:4px;min-height:30px;padding:4px 8px 4px 11px;border:1px solid var(--oi-line2);border-radius:9px;background:var(--oi-raise);color:var(--oi-soft);font:500 var(--oi-fs-sm) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.hdd .chev{width:14px;height:14px;stroke:var(--oi-sub);fill:none;stroke-width:2}
.hmenu{position:absolute;right:0;top:calc(100% + 6px);z-index:40;width:180px;padding:6px;border-radius:12px;background:var(--oi-raise);border:1px solid var(--oi-line2);box-shadow:0 12px 32px rgba(0,0,0,.5)}
.htf .hmenu{width:120px}
.hmenu button{display:flex;align-items:center;justify-content:space-between;width:100%;min-height:36px;background:none;border:0;border-radius:8px;padding:8px 10px;color:var(--oi-soft);font:inherit;font-size:var(--oi-fs-md);text-align:left;cursor:pointer}
.hmenu button.on{background:var(--oi-chip);color:var(--oi-text)}
.hmenu button[disabled]{color:var(--oi-dim);opacity:.6;cursor:default}
.hmenu .tick{width:16px;height:16px;stroke:var(--oi-text);fill:none;stroke-width:2;visibility:hidden}.hmenu .on .tick{visibility:visible}
.hnote{padding:6px 10px 4px;border-top:1px solid var(--oi-line);margin-top:4px;color:var(--oi-dim);font-size:var(--oi-fs-xs)}
.hchips{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:0 0 10px}
.hchip{display:flex;align-items:baseline;gap:8px;min-width:0;padding:9px 12px;border-radius:12px;background:var(--oi-panel);border:1px solid var(--oi-line);color:var(--oi-sub);white-space:nowrap;font-variant-numeric:tabular-nums}
.hchip i{flex:none;align-self:center;width:10px;height:3px;border-radius:2px}
.hchip span{font-size:var(--oi-fs-sm)}
.hchip em{margin-left:auto;font-style:normal;font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.hchip b{font-size:var(--oi-fs-lg);font-weight:600;color:var(--oi-text)}.hchip span+b{margin-left:auto}
#hoi .hchips{margin-bottom:0}
.hwx{display:none}
.htip{position:absolute;z-index:30;padding:12px 14px;border-radius:12px;background:rgba(20,20,22,.96);border:1px solid var(--oi-line2);box-shadow:0 12px 32px rgba(0,0,0,.5);pointer-events:none;font-variant-numeric:tabular-nums}
.htt{display:flex;justify-content:space-between;align-items:baseline;gap:12px;margin-bottom:8px}.htt span{color:var(--oi-text);font-size:var(--oi-fs-sm);font-weight:600}.htt b{color:var(--oi-text);font-size:var(--oi-fs-md)}
.htr{display:grid;grid-template-columns:10px 1fr 46px auto;align-items:center;gap:8px;margin-top:5px;font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.htr i{width:10px;height:10px;border-radius:2px}.htr b{color:var(--oi-text);font-weight:600}.htr em{font-style:normal;color:var(--oi-sub);text-align:right;font-size:var(--oi-fs-xs)}
.hwait{filter:blur(4px);pointer-events:none;user-select:none}
.pos{color:var(--oi-up)}.neg{color:var(--oi-down)}.hdash{color:var(--oi-dim)}
.hwt{border:1px solid var(--oi-line);border-radius:12px;overflow:hidden}
.hwh,.hwr{display:grid;grid-template-columns:minmax(170px,1.6fr) .7fr 1fr .8fr 1fr 1fr 1fr 110px;align-items:center;gap:8px;padding:0 14px}
.hwh{height:34px;border-bottom:1px solid var(--oi-line);color:var(--oi-dim);font-size:var(--oi-fs-xs)}
.hwh span:not(:first-child){text-align:right}
.hwr{position:relative;min-height:56px;border-bottom:1px solid var(--oi-line);color:var(--oi-text);text-decoration:none}
.hwr:last-child{border-bottom:0}.hwr:hover{background:var(--oi-raise)}
.hwr .logo{position:absolute;left:14px;top:15px;width:26px;height:26px;border-radius:50%}
.hwn{display:flex;flex-direction:column;min-width:0;padding-left:36px}
.hwn .name{font-size:var(--oi-fs-md);font-weight:600;gap:6px}.hwn em{font-style:normal;font-size:var(--oi-fs-xs);color:var(--oi-sub);font-variant-numeric:tabular-nums}
.hwc{text-align:right;font-size:var(--oi-fs-sm);font-variant-numeric:tabular-nums}
.hwc small{display:block;margin-top:1px;font-size:11px;line-height:14px}
.hwsp{display:flex;justify-content:flex-end}.hsp{width:96px;height:28px}
.hwm{display:none}
.hwn .name .hemo{margin-left:6px;font-size:var(--oi-fs-sm);line-height:20px}
.hwn .name .hevt{margin-left:6px;font-size:var(--oi-fs-xs);font-weight:400;color:var(--oi-sub);line-height:20px;font-variant-numeric:tabular-nums}
.hwm .hevt2{display:none}
.hwr.hsk{display:flex}.hwr.hsk .oi-sk{width:100%;height:20px}
.hth{margin:0 0 22px}
.hth h3{margin:0 0 8px;font-size:var(--oi-fs-sm);font-weight:600;color:var(--oi-soft)}
.hcards{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.hcard{display:flex;flex-direction:column;min-width:0;padding:10px 12px 4px;border-radius:12px;background:var(--oi-panel);border:1px solid var(--oi-line)}
.hct{display:flex;justify-content:space-between;gap:8px;min-height:24px;color:var(--oi-text);font-size:var(--oi-fs-sm);font-weight:600;text-decoration:none}
.hct span{color:var(--oi-dim)}
.hcr{display:flex;align-items:center;gap:10px;min-height:53px;padding:8px 0;border-top:1px solid var(--oi-line);color:var(--oi-text);text-decoration:none}
.hcr .logo{width:24px;height:24px;border-radius:50%}
.hcm{display:flex;flex-direction:column;flex:1;min-width:0}.hcm .name{font-size:var(--oi-fs-sm);font-weight:600;gap:6px}
.hcm em{font-style:normal;font-size:var(--oi-fs-xs);color:var(--oi-sub);font-variant-numeric:tabular-nums}
.hcv{flex:none;padding-left:8px;font-size:var(--oi-fs-md);font-weight:600;font-variant-numeric:tabular-nums}
.hcm .name,.hwn .name{min-width:0;flex-wrap:wrap;height:20px;overflow:hidden;white-space:nowrap}
.hcm .tk,.hwn .tk{max-width:100%;overflow:hidden;text-overflow:ellipsis}
.hcm em,.hwn em{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
/* A LEVELS CARD (framing 93, mock-ups v24): the level line and the figure under it, the price never cut */
.hcr .hlvl{display:flex;flex-direction:column;align-items:flex-end;flex:none;text-align:right}
.hcr .hlvl .hcv{padding-left:0;font-size:12.5px;font-weight:600;white-space:nowrap}.hcr .hlvl .nw{color:var(--oi-sub);font-weight:500}
.hcr .hlvl em{font-style:normal;font-size:var(--oi-fs-xs);color:var(--oi-sub);font-variant-numeric:tabular-nums}
.hcr .hlvl em.pos{color:var(--oi-up)}.hcr .hlvl em.neg{color:var(--oi-down)}
.hth[data-view=levels] .hcr{gap:8px}.hth[data-view=levels] .hcm{min-width:54px}.hth[data-view=levels] .hcm em{overflow:visible;text-overflow:clip}
.hnone{display:flex;align-items:center;justify-content:center;min-height:159px;border-top:1px solid var(--oi-line);color:var(--oi-dim);font-size:var(--oi-fs-sm)}
@media (max-width:899px){
 .hm{padding:16px}
 .hmain{padding:12px 16px 24px}
 .hchips{display:flex;overflow-x:auto;gap:8px;margin:0 -16px 10px;padding:0 16px;scrollbar-width:none}.hchips::-webkit-scrollbar{display:none}
 .hchip{flex:0 0 auto;display:grid;grid-template-columns:auto auto;align-items:center;align-content:start;column-gap:6px;row-gap:2px;padding:10px 14px}
 .hchip span{grid-column:1;grid-row:1}
 .hchip em{grid-column:2;grid-row:1;margin:0 0 0 2px}
 .hchip b{grid-column:1/3;grid-row:2;margin:0;font-size:var(--oi-fs-lg)}
 .hwh{display:none}
 .hwr{grid-template-columns:1fr 124px 64px;min-height:64px}
 .hwr .logo{top:17px;width:30px;height:30px}
 .hwn{padding-left:42px}.hwn .name{font-size:var(--oi-fs-lg)}.hwn em{font-size:var(--oi-fs-sm);color:var(--oi-soft)}
 .hwr .hwc{display:none}
 .hwx{display:flex;flex-direction:column;align-items:flex-end;justify-content:center;grid-column:2;grid-row:1;font-variant-numeric:tabular-nums;white-space:nowrap}
 .hwx b{font-size:var(--oi-fs-sm);font-weight:500}.hwx small{font-size:var(--oi-fs-xs);color:var(--oi-sub)}
 .hwx u{text-decoration:none;color:var(--oi-dim)}.hwx .pos{color:var(--oi-up)}.hwx .neg{color:var(--oi-down)}
 .hwx{gap:3px}.hwx u{margin-right:4px}
 .hwm{display:flex;grid-column:3;grid-row:1;justify-content:flex-end;font-size:var(--oi-fs-md);font-weight:500;font-variant-numeric:tabular-nums}
 .hwn .name .hemo{position:absolute;left:30px;top:33px;margin:0;font-size:16px;line-height:18px}
 .hwn .name .hevt{display:none}
 .hwr.hevm .hwm{flex-direction:column;align-items:flex-end;justify-content:center}
 .hwm .hevt2{display:block;font-size:var(--oi-fs-xs);font-weight:400;color:var(--oi-sub)}
 .hcards{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;gap:10px;margin:0 -16px;padding:0 16px;scrollbar-width:none}
 .hcards::-webkit-scrollbar{display:none}
 .hcard{flex:0 0 78%;scroll-snap-align:start}
}
</style>"""
