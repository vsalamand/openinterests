"""PORTFOLIO, THE SECOND TAB (Portfolio mandate rev. 3, §1.1 – §1.3): its page — the value, the periods, the curve,
the positions — and the pages its one menu opens (⋯ on a phone, the account chip on a desktop): Risk, Trade journal,
Playbook, Settings, each with its way back and the bottom bar (the v9 mockups): Positions' body
(`trades.positions_body`), the Journal's (`trades.journal_body`), Risk's (`profile_page.risk_page`) and the Playbook's
(`strategies.pages.catalogue_body`). The former addresses answer 301
(`scripts/machine/dashboard_server.py`, `former_address`) and keep a page that sends on (`ui.redirect`).
"""
from __future__ import annotations

from . import ui

#: PORTFOLIO AND THE PAGES OF ITS MENU, their words (§1.9) and their addresses
PAGES = (("Portfolio", "/portfolio/"), ("Risk", "/portfolio/risk/"), ("Trade journal", "/portfolio/journal/"),
         ("Playbook", "/portfolio/playbook/"), ("Settings", "/portfolio/settings/"))
HREFS = dict(PAGES)
#: THE FORMER PAGES, each sent on to its page: the page left at the former address
FORMER = {"positions.html": "Portfolio", "journal.html": "Trade journal", "performance.html": "Trade journal",
          "profile/capital/index.html": "Risk", "strategies/index.html": "Playbook"}


def nav(current: str) -> str:
    """PORTFOLIO'S TABS, ALWAYS THERE (Vincent, UX-I2, 2026-11-12: « fais comme sur pump.fun ou Hyperliquid », never a
    way back of its own): Portfolio · Risk · Trade journal · Playbook · Settings, the page's own — or its parent's —
    lit; the asset page's tabs (`asset_page.tabs`, `.btabs`), as links."""
    #: THE GREEN DOT ON RISK while the risk profile is not complete (§1.2) — the menus that carried it are gone
    dot = ui.DOT if ui.risk_incomplete() else ""
    return ('<nav class="btabs pnav" aria-label="Portfolio">'
            + "".join(f'<a href="{href[1:]}"' + (' class="on" aria-current="page"' if n == current else "")
                      + f">{ui.h(n)}{dot if n == 'Risk' else ''}</a>" for n, href in PAGES) + "</nav>")


def file_of(name: str) -> str:
    return ui.file_of(HREFS[name])


def frame(name: str, body: str, numbers=()) -> str:
    """Portfolio's body — its head, then `body` —, or a page of its menu's: its way back to Portfolio and its title,
    then `body` (the v9 mockups: « ‹ Back » on the label's line). The page itself is its renderer's (`ui.shell`, with
    « Portfolio » lit and the bottom bar kept): this module builds no page, the order path's digest unchanged
    (`campaign.RENDERERS`)."""
    if name == "Portfolio":
        return (f'{nav("Portfolio")}<div class="pfo pgrid"><div class="pmain">{HEAD}{body}</div>'
                f'{side_cards(numbers)}</div>'
                + ui.sheet("oistats", "", STATS))
    #: THE ACCOUNT'S PAGES, ONE COLUMN ON A DESKTOP (Vincent, 2026-11-10: pages drawn for a desktop, never a window
    #: over another): Risk and Settings centred, as Notifications and Set my risk
    acct = " oacct" if name in ("Risk", "Settings") else ""
    #: THE TAB SAYS THE PAGE: no title of its own under it (« une chose, un seul endroit »)
    return f'{nav(name)}<div class="pfo{acct}">{body}</div>'


def former(path: str) -> str:
    """The page left at a former address (`FORMER`), sending on to its page."""
    return ui.redirect(HREFS[FORMER[path]])


# -- the head of Portfolio (§1.2) ----------------------------------------------------------------------------------
from contextlib import contextmanager                                                        # noqa: E402
from decimal import Decimal                                                                  # noqa: E402

D = Decimal
#: A READ OLDER THAN THIS IS NOT NOW'S (§1.2): every figure loads, blurred — never a former value that looks current
STALE_MS = 3 * 60_000
#: THE PERIODS (§1.2): their chip, Hyperliquid's period, the word after the change
PERIODS = (("24H", "day", "24h"), ("7D", "week", "7d"), ("30D", "month", "30d"), ("ALL", "allTime", "all"))
#: THE MENU OF PORTFOLIO, A PHONE'S (§1.1): ⋯ on the value's line; Stats is a sheet of this page (lot B)
MENU = (("Risk", "portfolio/risk/"), ("Stats", "#oistats"), ("Trade journal", "portfolio/journal/"),
        ("Playbook", "portfolio/playbook/"), ("Settings", "portfolio/settings/"))
#: SET MY RISK'S FIRST QUESTION (§1.5, lot C)
SET_MY_RISK = "portfolio/risk/set/"
#: THE RENDER'S HEAD (`scope`); none outside a render
HEAD = ""


def _points(history) -> list:
    return [(int(t), D(str(v))) for t, v in history or ()]


def _stamp(ms: int) -> str:
    from datetime import datetime
    from zoneinfo import ZoneInfo
    t = datetime.fromtimestamp(ms / 1000, ZoneInfo("Europe/Paris"))
    return f"{t.day} {t.strftime('%b %H:%M')}"


def curve(history, period: str) -> str:
    """THE ACCOUNT'S VALUE OVER THE PERIOD (§1.2): `accountValueHistory`, perps + spot, an inline SVG — green when the
    last value is at or above the first, red under it, flat when it does not move. Fewer than two points: none."""
    pts = _points(history)
    if len(pts) < 2:
        return f'<div class="pcurve" data-per="{period}"></div>'
    t0, t1 = pts[0][0], pts[-1][0]
    lo, hi = min(v for _, v in pts), max(v for _, v in pts)
    xy = " ".join(f"{(t - t0) / (t1 - t0) * 300 if t1 > t0 else 0:.1f},"
                  f"{116 - (v - lo) / (hi - lo) * 112 if hi > lo else 60:.1f}" for t, v in pts)
    tone = "pos" if pts[-1][1] > pts[0][1] else "neg" if pts[-1][1] < pts[0][1] else "flat"
    return (f'<svg class="pcurve" data-per="{period}" viewBox="0 0 300 120" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline class="{tone}" points="{xy}"></polyline></svg>')


def paused(state) -> bool:
    """« NEW ORDERS PAUSED » UNLESS THE TRADER SAYS THEM OPEN, NOW (§1.2): its state absent, unreadable or older than
    120 s (`trader.read_state`, None) or `open` false — an unknown state is never shown as authorised."""
    return state is None or state.get("open") is not True


def menu() -> str:
    """STATS, ON A PHONE (§1.1; review of the journeys, 2026-11-12): Portfolio's tabs reach Risk, the Trade journal, the
    Playbook and Settings — ⋯ repeated them; what it alone opened, the Stats, is its button. Hidden on a desktop, where
    the Stats are a card beside the curve."""
    return '<button type="button" class="pfmenu pfstats" data-sheet="oistats">Stats</button>'


def head(pf, state, *, now_ms: int) -> str:
    """THE HEAD OF PORTFOLIO (§1.2): the account's value — the last point of `accountValueHistory`, perps + spot — and
    ⋯ on its line; each period's change (its last `pnlHistory`) with a ⓘ giving its bounds; the pill while new orders
    are paused; the risk profile's card while it is not complete; the periods; each period's curve. Unread, or read
    more than 3 minutes ago: every figure loading, blurred, and the pill — never 0, never a former value."""
    periods = (pf or {}).get("periods") or {}
    week = _points((periods.get("week") or {}).get("accountValueHistory"))
    known = bool(week) and now_ms - int(pf.get("at_ms") or 0) <= STALE_MS
    value = (f'<div class="pbal">{ui.h(_usd(week[-1][1]))}</div>' if known
             else ui.skeleton("div", cls="pbal"))
    out = f'<div class="pval">{value}{menu()}</div>'
    if known:
        for _chip, p, word in PERIODS:
            pnl = _points((periods.get(p) or {}).get("pnlHistory"))
            if not pnl:
                out += f'<div class="pchg" data-per="{p}">— {word}</div>'
                continue
            x = pnl[-1][1]
            tone = "pos" if x > 0 else "neg" if x < 0 else ""
            out += (f'<div class="pchg" data-per="{p}"><b class="{tone}">{ui.h(_usd(x, sign=True))}</b> {word}'
                    f'{ui.info(f"from {_stamp(pnl[0][0])} to {_stamp(pnl[-1][0])}")}</div>')
    else:
        out += ui.skeleton("div", cls="pchg")
    if not known or paused(state):
        out += '<div class="ppill"><i></i>New orders paused</div>'
    if ui.risk_incomplete():
        out += (f'<div class="prisk"><div><b>Risk profile</b><span>{ui.RISK_STEPS} of 3</span></div>'
                f'<a class="btn go" href="{SET_MY_RISK}">Set my risk</a></div>')
    out += ('<div class="pper" role="group" aria-label="Period">'
            + "".join(f'<button type="button" data-c="{p}">{chip}</button>' for chip, p, _w in PERIODS) + "</div>")
    if known:
        out += "".join(curve((periods.get(p) or {}).get("accountValueHistory"), p) for _c, p, _w in PERIODS)
    else:
        out += ui.skeleton("div", cls="pcurve blk")
    return f'<div class="phead">{out}</div>'


def _usd(x, *, sign: bool = False) -> str:
    """$1,234.56, its sign when asked (« +$13.22 », « −$6.16 »)."""
    q = D(str(x)).quantize(D("0.01"))
    s = f"${abs(q):,.2f}"
    return ("+" if q > 0 else "−" if q < 0 else "") + s if sign else ("−" if q < 0 else "") + s


def reads(root, address, *, now_ms: int, read=None) -> dict:
    """The account's reads for Portfolio (`account_history`, each at most once a minute) and the trader's state; any
    failure None — an unknown, never a figure, never an authorisation."""
    from . import account_history, network, trader
    net, out = network.current(), {}
    for key, fn in () if not address else (("portfolio", account_history.portfolio), ("fills", account_history.account_fills),
                    ("funding", account_history.funding)):
        try:
            out[key] = fn(root, net, address, now_ms=now_ms, read=read)
        except Exception:                               # noqa: BLE001 — unread: blurred or « — », never 0
            out[key] = None
    for key in ("portfolio", "fills", "funding"):
        out.setdefault(key, None)
    try:
        out["state"] = trader.read_state(root, now_ms)
    except Exception:                                   # noqa: BLE001 — unknown: paused, never open
        out["state"] = None
    return out


def head_of(root, address, *, now_ms: int, read=None) -> str:
    r = reads(root, address, now_ms=now_ms, read=read)
    return head(r["portfolio"], r["state"], now_ms=now_ms)


#: WHAT THE RENDER READ FOR PORTFOLIO (`scope`): its head, its Stats, its closed trades, its funding, its risk and its
#: instant; none outside a render
STATS = ""
TRADES = None
FUNDING = None
RISK = None
NOW_MS = None
#: THE ACCOUNT'S VALUE NOW, read with the head (the share of the account a max loss is, §1.5); None unread or stale
VALUE = None


@contextmanager
def scope(root, address, *, now_ms: int, read=None):
    """Portfolio, rendered within, carries the head, the Stats and the trades of `root`'s account, read once; none
    after."""
    global HEAD, STATS, TRADES, VALUE, FUNDING, RISK, NOW_MS
    previous = HEAD, STATS, TRADES, VALUE, FUNDING, RISK, NOW_MS
    if root:
        r = reads(root, address, now_ms=now_ms, read=read)
        known = _known(r["portfolio"], now_ms)
        HEAD = head(r["portfolio"], r["state"], now_ms=now_ms)
        STATS = stats(r["portfolio"] if known else None, r["fills"], r["funding"])
        VALUE = _points(r["portfolio"]["periods"]["week"]["accountValueHistory"])[-1][1] if known else None
        from . import history_figures
        TRADES = None if r["fills"] is None else history_figures.round_trips(r["fills"]["rows"])
        FUNDING, NOW_MS = r["funding"], now_ms
        from . import profile
        p = profile.read_profile(root)
        RISK = dict(alloc=D(str(p["allocated_usd"])) if p else None, dd=profile.read_max_drawdown(root),
                    risk=profile.read_risk(root), account=VALUE)
    try:
        yield
    finally:
        HEAD, STATS, TRADES, VALUE, FUNDING, RISK, NOW_MS = previous


def _known(pf, now_ms: int) -> bool:
    week = _points(((pf or {}).get("periods") or {}).get("week", {}).get("accountValueHistory"))
    return bool(week) and now_ms - int(pf.get("at_ms") or 0) <= STALE_MS


# -- Stats (§1.4) --------------------------------------------------------------------------------------------------
PARTS = (("Trades", "trades", 1), ("Fees", "fees", -1), ("Funding", "funding", 1), ("Open P&L change", "open_change", 1))


def stats(pf, fills, funding) -> str:
    """STATS, EACH PERIOD'S (§1.4): Trades · Fees · Funding · Open P&L change, the parts shown adding up to the result
    shown (`history_figures.shown`); a part not read « — », never 0. The portfolio unread or stale: loading."""
    from . import history_figures as hf
    out = ""
    for chip, p, _w in PERIODS:
        figs = hf.period_figures(pf, p, fills, funding, None) if pf else None
        shown = hf.shown(figs) if figs else None
        tiles = ""
        for label, key, sign in PARTS:
            if shown is None:
                v = ui.skeleton("b")
            elif shown[key] is None:
                v = "<b>—</b>"
            else:
                x = shown[key] * sign
                v = f'<b class="{"pos" if x > 0 else "neg" if x < 0 else ""}">{ui.h(_usd(x, sign=True))}</b>'
            tiles += f'<div class="ptile"><i>{ui.h(label)}</i>{v}</div>'
        out += f'<div class="pstat" data-per="{p}"><h5>Stats · {chip}</h5><div class="ptiles">{tiles}</div></div>'
    return out


# -- the Trade journal (§1.4) ----------------------------------------------------------------------------------------
def _px(x) -> str:
    from .market import price_text
    return ui.h(price_text(x)) if x is not None else "—"


def _day(ms: int) -> str:
    from datetime import datetime
    from zoneinfo import ZoneInfo
    t = datetime.fromtimestamp(ms / 1000, ZoneInfo("Europe/Paris"))
    return f"{t.day} {t.strftime('%b')}"


def _qty(x) -> str:
    q = D(str(x)).normalize()
    return f"{q:,f}" if q >= 1000 else f"{q:f}"


def trade_href(t, numbers=()) -> str:
    """EVERY LINE OPENS ITS OWN CLOSED TRADE (Vincent, 2026-11-13, an IMPORTANT objection: a line led to the asset's
    page without its trade, a trade made outside the app to nothing): the asset's page, its History on this trade —
    `?closed=<its close ms>`, the key both read from the same fills (`history_figures.round_trips`)."""
    return ui.asset_href(t["coin"]) + f"?closed={int(t['closed_ms'])}"


def r_of(t, numbers) -> "D | None":
    """ITS R (D2, Vincent, 2026-11-13): its net ÷ the initial risk its record keeps (`numbers`' fifth item); a trade no
    record identifies, or whose risk is not recorded, has none — never an R invented."""
    m = _matched(t, numbers)
    risk = D(str(m[4])) if m is not None and len(m) > 4 and m[4] is not None else None
    return D(str(t["net"])) / risk if risk is not None and risk > 0 else None


def _matched(t, numbers):
    """The app's trade a closed round trip is — its market, and its close the app's own last exit fill (independent
    review of 989672ec: a two minutes' window gave an outside trade an app trade's origin and R) —, or None. `numbers`:
    `(coin, last exit fill ms, number, origin, initial risk $)`, the last two optional."""
    return next((m for m in numbers or () if m[0] == t["coin"] and int(m[1]) == int(t["closed_ms"])), None)


def origin_of(t, numbers) -> "str | None":
    """ITS ORIGIN (Trade Ideas mandate §7): the strategy's or the idea's name its record carries; None for a free trade."""
    m = _matched(t, numbers)
    return m[3] if m is not None and len(m) > 3 else None


def journal_rows(trades, numbers=(), *, limit=None, card=False) -> str:
    """ONE LINE PER TRADE CLOSED (§1.4), newest first: the asset and its side, entry → exit, its size and its day; its
    net and its fees. A desktop's card: entry → exit · day, and its net."""
    rows = ""
    for t in list(trades)[:limit]:
        net = D(str(t["net"])).quantize(D("0.01"))
        tone = "pos" if net > 0 else "neg" if net < 0 else ""          # by the cents shown: $0.00 is no gain
        pill = (f'<span class="pill side{" short" if t["side"] == "Short" else ""}">{t["side"]}</span>')
        path = f'{_px(t["entry"])} → {_px(t["exit"])}'
        if card:
            mid = f'<div class="sub">{path} · {_day(t["closed_ms"])}</div>'
            end = f'<div class="fig {tone}">{ui.h(_usd(t["net"], sign=True))}</div>'
        else:
            o = origin_of(t, numbers)
            mid = (f'<div class="sub">{path}</div>'
                   f'<div class="sub">{ui.h(_qty(t["size"]))} {ui.h(ui.short(t["coin"]))} · {_day(t["closed_ms"])}'
                   + (f' · <span class="by">{ui.h(o)}</span>' if o else "") + '</div>')
            end = (f'<div class="fig {tone}">{ui.h(_usd(t["net"], sign=True))}</div>'
                   f'<div class="sub">fee {ui.h(_usd(t["fees"]))}</div>')
        rows += (f'<a class="row hold jrow" href="{ui.h(trade_href(t, numbers))}">{ui.logo(t["coin"])}<div class="mid">'
                 f'<div class="name">{ui.name(t["coin"])}{pill}</div>{mid}</div><div class="end">{end}</div></a>')
    return rows


def journal_body(trades, numbers=()) -> str:
    """The Trade journal's page: every trade closed, or « No trade closed »; unread, loading — never « none »."""
    if trades is None:
        return ui.skeleton("div", cls="blk") * 3
    #: ONE STRATEGY'S TRADES (« Your trades » on its fiche, review of the journeys): `?origin=<its name>` keeps its rows,
    #: says the filter and clears it — the rows say their origin (`origin_of`)
    rows = journal_rows(trades, numbers)
    return rows + JOURNAL_FILTER_JS if rows else '<div class="empty">No trade closed</div>'


JOURNAL_FILTER_JS = """<script>(function(){var o=new URLSearchParams(location.search).get("origin");if(!o)return;
var rows=document.querySelectorAll(".jrow"),n=0;rows.forEach(function(r){var b=r.querySelector(".by"),k=b&&b.textContent===o;r.hidden=!k;if(k)n++;});
var f=document.createElement("div");f.className="jfilter";f.innerHTML='<span class="fchip on"></span><a class="sec" href="portfolio/journal/">Clear</a>';
f.firstChild.textContent=o+" · "+n;var first=rows[0];if(first)first.parentNode.insertBefore(f,first);})();</script>"""


def side_cards(numbers=()) -> str:
    """A DESKTOP'S RIGHT COLUMN (the mockups validated by Vincent, 2026-11-10, § 1): Stats of the period, then Risk —
    its three settings, Edit; the trades are the Trade history tab, one place."""
    from . import profile_page
    risk = (profile_page.risk_rows(**RISK, back="/portfolio/") if RISK is not None
            else ui.skeleton("div", cls="blk"))
    return (f'<div class="pcards"><section class="pcard2">{STATS}</section><section class="pcard2 prk"><div class="pch">'
            f'<h5>Risk</h5><a href="portfolio/risk/">Edit</a></div><div class="psets">{risk}</div></section></div>')


# -- a desktop's Trade history and Funding (the mockups validated by Vincent, 2026-11-10, § 5 and § 6) --------------
#: A PERIOD'S START, its chip's (`PERIODS`): 24 hours, 7 days, 30 days, all
SPANS = (("day", 86_400_000), ("week", 7 * 86_400_000), ("month", 30 * 86_400_000), ("allTime", None))
#: THE FUNDING ROWS LISTED, the newest; each period's total counts them all
FUNDING_ROWS = 200


def _periods(ms: int, now_ms: int) -> str:
    """The periods an instant is in, `data-in`'s words: « week month allTime »."""
    return " ".join(p for p, span in SPANS if span is None or ms >= now_ms - span)


def _total(rows, now_ms, fn) -> str:
    """Each period's total line (`data-per`, the chip's): `fn(rows of the period)`."""
    return "".join(f'<div class="jtot" data-per="{p}">{fn([r for r in rows if p in _periods(r[0], now_ms).split()])}</div>'
                   for p, _s in SPANS)


def history_tabs(numbers=()) -> tuple:
    """A desktop's Trade history and Funding tabs `(key, label, html)`, each period's total first; unread, loading —
    never « none »."""
    return (("hist", "Trade history", trade_table(TRADES, numbers, NOW_MS)), ("fund", "Funding", funding_table(FUNDING, NOW_MS)))


def trade_table(trades, numbers, now_ms) -> str:
    """ONE LINE PER TRADE CLOSED, newest first: Closed · Asset · Size · Entry → Exit · Fees · P&L; the period's count,
    won, flat and lost, its fees and its net first."""
    if trades is None or now_ms is None:
        return ui.skeleton("div", cls="blk") * 3
    if not trades:
        return '<div class="empty">No trade closed</div>'
    rows = [(int(t["closed_ms"]), t) for t in trades]

    def total(xs):
        nets = [D(str(t["net"])).quantize(D("0.01")) for _ms, t in xs]
        won, lost = sum(1 for x in nets if x > 0), sum(1 for x in nets if x < 0)
        #: THE SUM OF THE EXACT NETS, ROUNDED ONCE (Testnet, 2026-11-10: the rounded nets summed said −$26.22 where
        #: Stats said −$24.60 − $1.61 = −$26.21) — each line's own cent is its display only
        net, fees = sum((D(str(t["net"])) for _ms, t in xs), D(0)), sum((D(str(t["fees"])) for _ms, t in xs), D(0))
        tone = "pos" if net > 0 else "neg" if net < 0 else ""
        return (f'<div class="jtl"><span>{len(xs)} trade{"s" if len(xs) != 1 else ""}</span><span class="sec">{won} won · '
                f'{len(xs) - won - lost} flat · {lost} lost</span><span class="grow"></span><span class="sec">Fees '
                f'{ui.h(_usd(fees))}</span><b class="{tone}">{ui.h(_usd(net, sign=True))}</b></div>')
    head = ('<div class="jh"><span>Closed</span><span>Asset</span><span>Size</span><span>Entry → Exit</span>'
            '<span>Fees</span><span>P&amp;L</span></div>')
    out = ""
    for ms, t in rows:
        net = D(str(t["net"])).quantize(D("0.01"))
        tone = "pos" if net > 0 else "neg" if net < 0 else ""
        pill = f'<span class="pill side{" short" if t["side"] == "Short" else ""}">{t["side"]}</span>'
        out += (f'<a class="jr" data-in="{_periods(ms, now_ms)}" href="{ui.h(trade_href(t, numbers))}"><span class="sec">'
                f'{_day(ms)}</span><span class="nm">{ui.name(t["coin"])}{pill}'
                + (f'<small class="by">{ui.h(origin_of(t, numbers))}</small>' if origin_of(t, numbers) else "")
                + f'</span><span>{ui.h(_qty(t["size"]))} '
                f'{ui.h(ui.short(t["coin"]))}</span><span>{_px(t["entry"])} → {_px(t["exit"])}</span><span class="sec">'
                f'{ui.h(_usd(t["fees"]))}</span><b class="{tone}">{ui.h(_usd(t["net"], sign=True))}</b></a>')
    return f'<div class="jt">{_total(rows, now_ms, total)}{head}{out}</div>'


def _pay(x) -> str:
    """A funding payment, signed: « −$0.0042 » under a dollar, as Hyperliquid's history, « +$1.15 » above."""
    q = D(str(x))
    body = f"${abs(q):,.4f}" if abs(q) < 1 else f"${abs(q):,.2f}"
    return ("+" if q > 0 else "−" if q < 0 else "") + body


def funding_table(rows, now_ms) -> str:
    """EACH FUNDING PAYMENT (`userFunding`), newest first: Time · Asset · Position · Rate · Payment; the period's count
    and sum first, every payment counted, the newest `FUNDING_ROWS` listed."""
    if rows is None or now_ms is None:
        return ui.skeleton("div", cls="blk") * 3
    if not rows:
        return '<div class="empty">No funding</div>'
    xs = sorted(((int(r["time"]), r["delta"]) for r in rows), key=lambda x: -x[0])

    def total(ys):
        paid = sum((D(str(d["usdc"])) for _t, d in ys), D(0))
        tone = "pos" if paid > 0 else "neg" if paid < 0 else ""
        return (f'<div class="jtl"><span>{len(ys)} payment{"s" if len(ys) != 1 else ""}</span><span class="grow"></span>'
                f'<b class="{tone}">{ui.h(_usd(paid, sign=True))}</b></div>')
    head = '<div class="jh fh"><span>Time</span><span>Asset</span><span>Position</span><span>Rate</span><span>Payment</span></div>'
    out = ""
    for t, d in xs[:FUNDING_ROWS]:
        szi, paid = D(str(d.get("szi") or 0)), D(str(d["usdc"]))
        side = '<span class="pill side short">Short</span>' if szi < 0 else '<span class="pill side">Long</span>'
        rate = d.get("fundingRate")
        tone = "pos" if paid > 0 else "neg" if paid < 0 else ""
        out += (f'<div class="jr fh" data-in="{_periods(t, now_ms)}"><span class="sec">{_day(t)} {ui.h(ui.paris(t))}</span>'
                f'<span class="nm">{ui.name(d["coin"])}{side}</span><span>{ui.h(_qty(szi))} {ui.h(ui.short(d["coin"]))}</span>'
                f'<span>{ui.h(ui.signed_pct(D(str(rate)) * 100, "0.0001")) if rate is not None else "—"}</span>'
                f'<b class="{tone}">{ui.h(_pay(paid))}</b></div>')
    return f'<div class="jt">{_total(xs, now_ms, total)}{head}{out}</div>' 
