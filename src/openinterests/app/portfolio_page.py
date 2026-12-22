"""PORTFOLIO, THE SECOND TAB (Portfolio mandate rev. 3, §1.1 – §1.3): its page — the value, the periods, the curve,
the positions — and the pages its one menu opens (⋯ on a phone, the account chip on a desktop): Risk, Trade journal,
Settings, each with its way back and the bottom bar (the v9 mockups): Positions' body (`trades.positions_body`), the
Journal's (`trades.journal_body`) and Risk's (`profile_page.risk_page`). The Playbook is Strategies › Library's
« Followed » now (Strategies › Ideas mandate §4), its address sent there. The former addresses answer 301
(`scripts/machine/dashboard_server.py`, `former_address`) and keep a page that sends on (`ui.redirect`).
"""
from __future__ import annotations

from . import ui

#: PORTFOLIO AND THE PAGES OF ITS MENU, their words (§1.9) and their addresses
#: SETTINGS LEFT THEM FOR THE ACCOUNT MENU (Vincent, 2026-11-20: « Settings devrait être plutôt dans le menu du profil
#: dans le corner droit, plutôt que dans Portfolio »): its address kept (`profile_page.SETTINGS`)
PAGES = (("Portfolio", "/portfolio/"), ("Risk", "/portfolio/risk/"), ("Trade journal", "/portfolio/journal/"))
HREFS = dict(PAGES)
#: THE FORMER PAGES, each sent on to its page: the page left at the former address
FORMER = {"positions.html": "Portfolio", "journal.html": "Trade journal", "performance.html": "Trade journal",
          "profile/capital/index.html": "Risk"}


def nav(current: str) -> str:
    """PORTFOLIO'S TABS, ALWAYS THERE (Vincent, UX-I2, 2026-11-12: « fais comme sur pump.fun ou Hyperliquid », never a
    way back of its own): Portfolio · Risk · Trade journal, the page's own — or its parent's —
    lit; the asset page's tabs (`asset_page.tabs`, `.btabs`), as links."""
    #: THE GREEN DOT ON RISK while the risk profile is not complete (§1.2) — the menus that carried it are gone
    dot = ui.DOT if ui.risk_incomplete() else ""
    return ('<nav class="btabs pnav" aria-label="Portfolio">'
            + "".join(f'<a href="{href[1:]}"' + (' class="on" aria-current="page"' if n == current else "")
                      + f">{ui.h(n)}{dot if n == 'Risk' else ''}</a>"
                      for n, href in PAGES) + "</nav>")


def file_of(name: str) -> str:
    return ui.file_of(HREFS[name])


def frame(name: str, body: str, numbers=(), *, book=None) -> str:
    """Portfolio's body — its head, then `body` —, or a page of its menu's: its way back to Portfolio and its title,
    then `body` (the v9 mockups: « ‹ Back » on the label's line). The page itself is its renderer's (`ui.shell`, with
    « Portfolio » lit and the bottom bar kept): this module builds no page, the order path's digest unchanged
    (`campaign.RENDERERS`)."""
    if name == "Portfolio":
        rows = balances(book, _s("SPOT"))
        bals = balances_list(rows, (book or {}).get("mode"))
        #: ONE COLUMN, IN READING ORDER (framing 107): the value and its curve, the table, a phone's Balances and Stats — a
        #: computer's beside the curve —, « Your trades »
        return (SHEET_CSS + JOURNAL_CSS + PF_CSS + alert_line() + nav("Portfolio")
                + f'<div class="pfo pfp" data-now="{_s("NOW_MS") or ""}">{_s("HEAD")}{body}{phone_rows(rows)}{_s("YOURS")}'
                f'<aside class="pfside">{bals}<h2 class="pfsh">Stats</h2>{_s("STATS")}</aside></div>'
                + ui.sheet("oistats", "Stats", _s("STATS")) + ui.sheet("oibals", "Balances", bals) + PF_JS)
    #: THE ACCOUNT'S PAGES ON THE PAGE'S WIDTH (framing 61, N2): Risk and Settings under the tabs, on the grid's edge
    #: THE TAB SAYS THE PAGE: no title of its own under it (« une chose, un seul endroit »)
    over = SHEET_CSS + JOURNAL_CSS + alert_line() if name == "Trade journal" else ""
    return over + f'{nav(name)}<div class="pfo{WIDE.get(name, "")}">{body}</div>'


#: RISK AND SETTINGS, THEIR CARDS ON THE PAGE'S WIDTH (`profile_page.RISK_CSS`)
WIDE = {"Risk": " pfr", "Settings": " pfs", "Trade journal": " pfj"}


def former(path: str) -> str:
    """The page left at a former address (`FORMER`), sending on to its page."""
    return ui.redirect(HREFS[FORMER[path]])


# -- the head of Portfolio (§1.2) ----------------------------------------------------------------------------------
from contextlib import contextmanager                                                        # noqa: E402
from contextvars import ContextVar                                                        # noqa: E402
from decimal import Decimal                                                                  # noqa: E402

D = Decimal
#: ITS MONEY, READ AS THE TOP BAR READS IT (`balances`, framing 74): one place
from .balances import balances, free_to_trade, usd as _usd                       # noqa: E402,F401
from .your_trades import BLOCK_CSS                                                          # noqa: E402
#: A READ OLDER THAN THIS IS NOT NOW'S (§1.2): every figure loads, blurred — never a former value that looks current
STALE_MS = 3 * 60_000
#: THE PERIODS (§1.2): their chip, Hyperliquid's period, the Trade journal's word (its address's `per`)
PERIODS = (("24h", "day", "24h"), ("7d", "week", "7d"), ("30d", "month", "30d"), ("All", "allTime", ""))
#: SET MY RISK'S FIRST QUESTION (§1.5, lot C)
SET_MY_RISK = "portfolio/risk/set/"


def _points(history) -> list:
    return [(int(t), D(str(v))) for t, v in history or ()]


def _stamp(ms: int) -> str:
    from datetime import datetime
    from zoneinfo import ZoneInfo
    t = datetime.fromtimestamp(ms / 1000, ZoneInfo("Europe/Paris"))
    return f"{t.day} {t.strftime('%b %H:%M')}"


def _r8() -> bool:
    from openinterests.orders.revision import stop_optional
    return stop_optional()


def paused(state) -> bool:
    """« NEW ORDERS PAUSED » UNLESS THE TRADER SAYS THEM OPEN, NOW (§1.2): its state absent, unreadable or older than
    120 s (`trader.read_state`, None) or `open` false — an unknown state is never shown as authorised."""
    return state is None or state.get("open") is not True


def head(pf, *, now_ms: int) -> str:
    """THE HEAD OF PORTFOLIO (§1.2; framing 107): the account's value — the last point of `accountValueHistory`, perps + spot —
    or its P&L, as Hyperliquid's switch; each period's change (its last `pnlHistory`) with a ⓘ giving its bounds; the
    periods; then the points of their curves, drawn by the page (`PF_JS`). Unread, or read more than 3 minutes ago (« Data
    delayed »): every figure loading — never 0, never a former value. What stops the account is the amber line's (`account_line`)."""
    import json
    periods = (pf or {}).get("periods") or {}
    week = _points((periods.get("week") or {}).get("accountValueHistory"))
    known = _known(pf, now_ms)
    figs, points = "", {}
    for _chip, p, _word in PERIODS if known else ():
        got = periods.get(p) or {}
        pnl = _points(got.get("pnlHistory"))
        #: TO THE CENT, WHAT THE CURVE'S SCALE AND ITS TAG SAY
        points[p] = {k: [[t, float(v.quantize(D("0.01")))] for t, v in _points(got.get(h))]
                     for k, h in (("value", "accountValueHistory"), ("pnl", "pnlHistory"))}
        if not pnl:
            figs += f'<span class="pchg" data-per="{p}"><b class="na">N/A</b></span>'
            continue
        x = pnl[-1][1]
        figs += (f'<span class="pchg" data-per="{p}"><b class="{_tone(x.quantize(D("0.01")))}">{ui.h(_usd(x, sign=True))}</b>'
                 + ui.info(f"P&L of the period\n{_stamp(pnl[0][0])} to {_stamp(pnl[-1][0])}") + "</span>")
    value = f'<b class="pbal">{ui.h(_usd(week[-1][1]))}</b>' if known else ui.skeleton("b", cls="pbal")
    return _shape(f'{value}{figs or ui.skeleton("b", cls="pchg")}', late=bool(week) and not known, curve=(
        f'<div class="pfc" role="img" aria-label="Account value"></div><script type="application/json" id="oipfc">'
        f'{json.dumps(points, separators=(",", ":"))}</script>' if known else '<div class="pfc wt"></div>'))


def _shape(figures: str, *, late: bool = False, curve: str) -> str:
    """The head's own shape: the switch, the figures, the periods, the curve."""
    return ('<div class="pfh"><div class="pfseg" role="group" aria-label="Curve"><button type="button" data-pfm="value" aria-pressed="true">'
            'Account value</button><button type="button" data-pfm="pnl" aria-pressed="false">P&amp;L</button></div>'
            f'<div class="pfv">{figures}</div>'
            + ('<span class="pflate" role="status">Data delayed</span>' if late else "")
            + '<div class="pper" role="group" aria-label="Period">'
            + "".join(f'<button type="button" data-c="{p}">{chip}</button>' for chip, p, _w in PERIODS) + "</div></div>" + curve)


def zero() -> str:
    """PORTFOLIO WITHOUT AN ACCOUNT (framing 107): the page itself, every figure at zero, under the bar's Connect. Shown by
    the page only once nobody is signed in (`ui.connect_page`, `LIVE_JS`): never in the place of a figure not read."""
    none = D(0)
    figs = '<b class="pbal">$0.00</b><span class="pchg"><b>$0.00</b></span>'
    curve = '<div class="pfc" role="img" aria-label="Account value"></div><script type="application/json" id="oipfc" data-zero>{}</script>'
    rows = "".join(f'<div class="pfkv"><span>{ui.h(label)}</span><b>$0.00</b></div>' for label, _k, _s in PARTS)
    from openinterests.app import trades
    book = {"mode": "default", "dexes": {"": {"positions": True, "value": none, "usable": none}}}
    #: NOBODY'S, whoever this render is for: neither its risk profile nor its account
    with ui.account(None), given(**{**_EMPTY, "HEAD": _shape(figs, curve=curve), "STATS": f'<div class="pstat">{rows}</div>', "NOW_MS": 1, "TRADES": [],
                  "FUNDING": [], "SPOT": {"balances": [{"coin": "USDC", "total": "0"}]}}):
        #: A PHONE'S BALANCES AND STATS ROWS have nothing to open
        return frame("Portfolio", trades.positions_body([], marks={}, capture=None, more=history_tabs()), book=book).replace(
            phone_rows(balances(book, _s("SPOT"))), "", 1)


#: THE TRADER'S STATE, READ (`reads`): the minute's account's — a session's account gives its own (`account_page`)
TRADER_STATE = object()


def reads(root, address, *, now_ms: int, read=None, state=TRADER_STATE) -> dict:
    """The account's reads for Portfolio (`account_history`, each at most once a minute) and the trader's state — or
    `state`, the account's own; any failure None — an unknown, never a figure, never an authorisation."""
    from openinterests.account import history as account_history
    from openinterests.execution import network, trader
    net, out = network.current(), {}
    for key, fn in () if not address else (("portfolio", account_history.portfolio), ("fills", account_history.account_fills),
                    ("funding", account_history.funding), ("spot", account_history.spot)):
        try:
            out[key] = fn(root, net, address, now_ms=now_ms, read=read)
        except Exception:                               # noqa: BLE001 — unread: blurred or « — », never 0
            out[key] = None
    for key in ("portfolio", "fills", "funding", "spot"):
        out.setdefault(key, None)
    if state is not TRADER_STATE:
        return dict(out, state=state)
    try:
        out["state"] = trader.read_state(root, now_ms)
    except Exception:                                   # noqa: BLE001 — unknown: paused, never open
        out["state"] = None
    return out


def head_of(root, address, *, now_ms: int, read=None) -> str:
    r = reads(root, address, now_ms=now_ms, read=read)
    return head(r["portfolio"], now_ms=now_ms)


#: WHAT THE RENDER READ FOR PORTFOLIO (`scope`): its head, its Stats, its closed trades, its funding, its spot
#: balances, its instant and THE ACCOUNT'S VALUE NOW, read with the head (the share of the account a max loss is, §1.5;
#: None unread or stale) — none outside a render. CARRIED BY THE RENDER, NEVER BY THE PROCESS (beta Mainnet mandate
#: rev. 3, §4.1; plan A2, lot L1): a context variable, each thread's own; module globals let one request's render read
#: another's account.
#: AND THE HISTORY REPORT'S (S3, `your_trades`): Portfolio's « Your trades » block and the Trade journal's filters, none
#: without the account's record
_EMPTY = {"HEAD": "", "STATS": "", "SPOT": None, "TRADES": None, "FUNDING": None, "NOW_MS": None, "VALUE": None,
          "YOURS": "", "FILTERS": "", "LINE": ""}
_SCOPE: ContextVar = ContextVar("oi_portfolio_scope", default=_EMPTY)


def __getattr__(name):
    """`portfolio_page.HEAD`, `.STATS`, `.VALUE`…, read: the current render's, empty outside one."""
    if name in _EMPTY:
        return _SCOPE.get()[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _s(name):
    return _SCOPE.get()[name]


@contextmanager
def given(**values):
    """Portfolio rendered within reads these figures (`VALUE`, `HEAD`…) over the current ones — a scene's, a test's."""
    unknown = set(values) - set(_EMPTY)
    if unknown:
        raise TypeError(f"unknown Portfolio figures {sorted(unknown)}")
    token = _SCOPE.set({**_SCOPE.get(), **values})
    try:
        yield
    finally:
        _SCOPE.reset(token)


def record_of(root, address, net=None) -> "dict | None":
    """THE ACCOUNT'S HISTORY RECORD (`account.insights.record`), read once a render: None for no account named, none
    kept, or a record unreadable — said."""
    from openinterests.account import files as account_files
    if not address or not account_files.named():
        return None
    try:
        from openinterests.account import insights
        from openinterests.execution import network
        return insights.record(root, net or network.current())
    except Exception:                                   # noqa: BLE001 — Portfolio served without it, never broken by it
        import logging
        logging.getLogger(__name__).exception("history record not read for %s", str(address)[:10])
        return None


_UNREAD = object()


def month_ends_of(root, net, *, now_ms: int, due: bool) -> tuple:
    """`(the account's month-end record, its R column loading, the logic hiding a result of another)` (value measure,
    story 2.2; AD-27), read once a render. Absent or unreadable: `(None, False, None)`, the served tiles without the R
    column, never loading. While the record misses the last month end or was made under another logic (story 2.3), and
    a pass is due (`insights.due`, the rule by which the view starts it; adversarial review of 3bb98e7f, finding 2):
    loading only in the signed view's render (`due`), the one that starts the pass — the minute's refresh starts none,
    the column absent until the record is written (a known limit) —; no pass due (the last one failed within its
    minute), the value recorded, never a skeleton for ever. A file of another logic, a pass due: no result of another
    logic than the code's (finding 1); a file of the current logic: each month end as kept, a former logic's included."""
    from openinterests.account import insights, month_ends
    try:
        ends = month_ends.load(root, net)
    except Exception:                                   # noqa: BLE001 — the tiles without their R column, said
        import logging
        logging.getLogger(__name__).exception("month ends not read")
        return None, False, None
    if not ends.get("months"):
        return None, False, None
    through = ends.get("through_ms")
    lg = month_ends.logic()
    other = ends.get("logic") != lg
    stale = not isinstance(through, int) or month_ends.month_start(now_ms) > through or other
    if not stale:
        return ends, False, None
    try:
        pending = insights.due(root, net, now_ms)
    except Exception:                                   # noqa: BLE001 — not due: the value recorded (delta review of 9ba45eb6)
        import logging
        logging.getLogger(__name__).exception("history pass due not read")
        pending = False
    return ends, bool(due and pending), lg if other and pending else None


def yours(root, address, *, now_ms: int, due: bool = False, net=None, rec=_UNREAD,
          closed=None) -> tuple:
    """`(Portfolio's « Your trades », the journal's filters)` FROM THE ACCOUNT'S HISTORY RECORD (history report S3,
    `account.insights.record`, `names`; `rec` when the render read it already): ("", "") for no account named, or no
    record while no pass is to come (`due` False: the trader's minute render, which starts none) — never a block
    loading for ever; a record unreadable, none."""
    from openinterests.account import files as account_files
    if not address or not account_files.named():
        return "", ""
    try:
        from openinterests.account import insights
        from openinterests.app import your_trades
        from openinterests.execution import network
        net = net or network.current()
        rec = insights.record(root, net) if rec is _UNREAD else rec
        if rec is None and not due:
            return "", ""
        names = insights.names(root, net)
        #: THE MONTH'S REVIEW (pre-order review S3.6, AD-83): the person's outcomes register read here, a file; one that
        #: fails never takes « Your trades » with it
        try:
            review = your_trades.review_of(root, net, address, now_ms)
        except Exception:                               # noqa: BLE001 — the block without its review row, said in the log
            import logging
            logging.getLogger(__name__).exception("month's review not read for %s", str(address)[:10])
            review = None
        #: THE WEEK'S QUESTIONS ASKED (S5, AD-109): « Open journal »'s filters; a register unread, none
        try:
            asked = your_trades.asked_of(root, net, address)
        except Exception:                               # noqa: BLE001 — the journal without these filters
            asked = []
        ends, loading, hide = month_ends_of(root, net, now_ms=now_ms, due=due)
        return (your_trades.block(rec, names, now_ms=now_ms, review=review, ends=ends, ends_loading=loading,
                                  hide_logic=hide, closed=closed),
                your_trades.filters_html(rec, names, now_ms=now_ms, asked=asked, ends=ends, hide_logic=hide))
    except Exception:                                   # noqa: BLE001 — Portfolio served without it, never broken by it
        import logging
        logging.getLogger(__name__).exception("history insights not drawn for %s", str(address)[:10])
        return "", ""


@contextmanager
def scope(root, address, *, now_ms: int, read=None, state=TRADER_STATE, history: bool = False, net=None):
    """Portfolio, rendered within, carries the head, the Stats and the trades of `root`'s account, read once; none
    after — in this thread, and in the jobs it starts, only. `history`: the account's history pass started by this
    view on `net` (`pages.account_page`), « Your trades » loading until its record is written."""
    values = dict(_SCOPE.get())
    if root:
        rec = record_of(root, address, net)
        r = reads(root, address, now_ms=now_ms, read=read, state=state)
        known = _known(r["portfolio"], now_ms)
        from openinterests.app import history_figures
        closed = None if r["fills"] is None else judged(history_figures.netted(r["fills"]["rows"], r["funding"]), rec)
        values["YOURS"], values["FILTERS"] = yours(root, address, now_ms=now_ms, due=history, net=net, rec=rec, closed=closed)
        values.update(
            HEAD=head(r["portfolio"], now_ms=now_ms), LINE=account_line(r["state"], known=known),
            STATS=stats(r["portfolio"] if known else None, r["fills"], r["funding"]),
            VALUE=_points(r["portfolio"]["periods"]["week"]["accountValueHistory"])[-1][1] if known else None,
            #: EACH TRADE'S NET AFTER FEES AND FUNDING (history report S4): the funding unread, the trades unread
            #: AND THE R THE HISTORY JUDGED, the one its tiles sum (`judged`, pre-order review PRD rev. 4, slice 0)
            TRADES=closed,
            FUNDING=r["funding"], NOW_MS=now_ms,
            #: SPOT, read with the head: a read older than the head's staleness is not now's
            SPOT=r["spot"] if r["spot"] and now_ms - int(r["spot"].get("at_ms") or 0) <= STALE_MS else None)
    token = _SCOPE.set(values)
    try:
        yield
    finally:
        _SCOPE.reset(token)


def _known(pf, now_ms: int) -> bool:
    week = _points(((pf or {}).get("periods") or {}).get("week", {}).get("accountValueHistory"))
    return bool(week) and now_ms - int(pf.get("at_ms") or 0) <= STALE_MS


# -- Stats (§1.4) --------------------------------------------------------------------------------------------------
PARTS = (("Trades", "trades", 1), ("Fees", "fees", -1), ("Funding", "funding", 1), ("Open P&L change", "open_change", 1))


def stats(pf, fills, funding) -> str:
    """STATS, EACH PERIOD'S (§1.4): Trades · Fees · Funding · Open P&L change, the parts shown adding up to the result
    shown (`history_figures.shown`); a part not read « N/A », never 0. The portfolio unread or stale: loading."""
    from openinterests.app import history_figures as hf
    out = ""
    for _chip, p, _w in PERIODS:
        figs = hf.period_figures(pf, p, fills, funding, None) if pf else None
        shown = hf.shown(figs) if figs else None
        rows = ""
        for label, key, sign in PARTS:
            if shown is None:
                v = ui.skeleton("b")
            elif shown[key] is None:
                v = '<b class="na">N/A</b>'
            else:
                x = shown[key] * sign
                #: A RESULT IS TONED, A COST IS NOT (framing 107)
                tone = _tone(D(str(x)).quantize(D("0.01"))) if key in ("trades", "open_change") else ""
                v = f'<b class="{tone}">{ui.h(_usd(x, sign=True))}</b>'
            rows += f'<div class="pfkv"><span>{ui.h(label)}</span>{v}</div>'
        out += f'<div class="pstat" data-per="{p}">{rows}</div>'
    return out


# -- the Trade journal (§1.4) ----------------------------------------------------------------------------------------
def _px(x) -> str:
    from openinterests.app.market_page import price_text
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


def judged(trades, rec) -> "list | None":
    """THE TRADES WITH THE R THE HISTORY JUDGED (pre-order review PRD, revision 4, slice 0; coherence audit point 2):
    each trade the account's record judged (`insights.kept_trades`, read as « Your trades » reads it) carries its R
    (`judged_r`, None when judged without one: stop not known, without a stop) — the R its tile sums. A trade the
    record does not hold yet, or whose stops its pass could not read (« not read »: not judged), or no record: as
    given."""
    from openinterests.account import insights
    from openinterests.app import your_trades
    kept = your_trades.trades(rec) if rec else None
    if trades is None or not isinstance(kept, list):
        return trades
    by = {(t["coin"], int(t["closed_ms"])): (t["r"], t["stop"]) for t in kept if t.get("stop") in insights.STATUSES}
    return [dict(t, judged_r=by[k][0], stop=by[k][1]) if (k := (t["coin"], int(t["closed_ms"]))) in by else t for t in trades]


def r_of(t, numbers) -> "D | None":
    """ITS R: the R the history judged (`judged`, `insights.judge`), the one « Your <coin> trades » sums; a trade the
    history has not judged yet, its net ÷ the initial risk the app's record keeps (`numbers`' fifth item, D2) until it
    is; none recorded, none — never an R invented."""
    if t.get("net") is None:
        return None                                     # its funding not read: no net, no R (history report S4)
    if "judged_r" in t:
        return t["judged_r"]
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


def account_line(state, *, known: bool = True) -> str:
    """THE ACCOUNT'S STATE UNDER THE MARKET BANNER (framing 107), the words of Portfolio's head (`head`): new orders
    paused, or the account not read; nothing while they are open."""
    if (state or {}).get("unread"):
        from .asset_page import ACCOUNT_UNREAD
        return ACCOUNT_UNREAD
    return "New orders paused" if paused(state) or not known and not _r8() else ""


def alert_line() -> str:
    """THE ONE AMBER LINE: the account's state (`LINE`), the risk profile still to set beside it — reachable whatever the
    state; on a phone the state and « Set my risk »."""
    said = _s("LINE")
    if not ui.risk_incomplete():
        return f'<div class="rkal jnal" role="status"><span>{ui.h(said)}</span></div>' if said else ""
    both = f'<span role="status">{ui.h(said)}</span>' if said else ""
    return (f'<a class="rkal jnal" href="{SET_MY_RISK}">{both}<span{" class=rkn" if said else ""}>Risk profile<i>{ui.RISK_STEPS} of 3</i></span>'
            '<b>Set my risk<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 7l5 5-5 5"></path></svg></b></a>')


# -- the Trade journal (§1.4; drawn by framing 107) ---------------------------------------------------------------------
#: THE COLUMNS: the sort's key (None: not sorted by), the head, the cell's class
COLUMNS = (("closed", "Closed", "dy"), ("market", "Market", "mk"), (None, "Strategy", "st"), ("held", "Duration", "n10"),
           (None, "Size", "n10"), (None, "Entry", "en"), (None, "Exit", "ex"), ("fees", "Fees", "fe"), ("net", "Net", "net"),
           ("r", "R", "rr"))
R_TIP = ("R\nNet ÷ the risk at entry: size × the distance from the average entry to the first stop.\n"
         "Trades with a known stop only.")
NOT_READ = '<span role="cell" class="{} na">N/A</span>'


def _lasted(t) -> str:
    """« 1d 3h », « 2h 05m », « 12m », « 40s »: from the first fill to the close."""
    if t.get("opened_ms") is None:
        return "N/A"
    s = round((int(t["closed_ms"]) - int(t["opened_ms"])) / 1000)
    m = s // 60
    h = m // 60
    return f"{h // 24}d {h % 24}h" if h >= 24 else f"{h}h {m % 60:02d}m" if h else f"{m}m" if m else f"{s}s"


def _exact(x) -> str:
    """An amount as the page sums it: every decimal it has, to the twelfth; « - » when it was not read."""
    return "-" if x is None else f"{D(str(x)).quantize(D('1e-12')).normalize():f}"


def _tone(q) -> str:
    return "pos" if q > 0 else "neg" if q < 0 else ""


def journal_row(t, numbers=(), *, strategies: bool = False) -> str:
    """ONE TRADE CLOSED, one line of a computer's table and one two-line row of a phone. `data-v`: what the page sorts and
    sums, exact — its close, its first fill, its net, its fees, its R. A stop the history judged absent says « No stop »;
    a net, a fee, a stop or an R not read says « N/A », never a zero."""
    net, fees, r, o = t.get("net"), t.get("fees"), r_of(t, numbers), origin_of(t, numbers)
    from openinterests.account import insights
    cell = '<span role="cell" class="{}">{}</span>'
    if net is None:
        nets = NOT_READ.format("net")
    else:
        q = D(str(net)).quantize(D("0.01"))             # by the cents shown: $0.00 is no gain
        nets = cell.format(f"net {_tone(q)}".strip(), ui.h(_usd(net, sign=True)))
    if r is not None:
        rr = cell.format(f"rr {_tone(D(str(r)).quantize(D('0.01')))}".strip(), ui.h(_r_text(r)))
    elif t.get("stop") == insights.WITHOUT_STOP:
        rr = cell.format("rr no", "No stop")
    else:
        rr = NOT_READ.format("rr")
    dex, _, _name = t["coin"].rpartition(":")
    short = t["side"] == "Short"
    v = " ".join(str(x) for x in (int(t["closed_ms"]), t.get("opened_ms", "-"), _exact(net), _exact(fees), _exact(r)))
    return (f'<div class="jnr" role="row" data-v="{v}" data-m="{ui.h(ui.slug(t["coin"]))}" data-s="{"short" if short else "long"}"'
            + (f' data-w="{ui.h(o)}"' if o else "") + f'><span role="cell" class="dy">{_day(t["closed_ms"])}</span>'
            f'<span role="cell" class="mk"><a class="jna" href="{ui.h(trade_href(t))}">{ui.logo(t["coin"])}'
            f'<span class="jnk">{ui.h(ui.short(t["coin"]))}</span>' + (f' <span class="dex">{ui.h(dex)}</span>' if dex else "")
            + f'</a> <span class="{"neg" if short else "pos"}">{ui.h(t["side"])}</span></span>'
            + (cell.format("st", ui.h(o or "")) if strategies else "")
            + cell.format("n10", _lasted(t)) + cell.format("n10", ui.h(_qty(t["size"])))
            + cell.format("en", _px(t["entry"])) + cell.format("ex", _px(t["exit"]))
            + (NOT_READ.format("fe") if fees is None else cell.format("fe", ui.h(_usd(fees)))) + nets + rr + "</div>")


def journal_body(trades, numbers=()) -> str:
    """THE TRADE JOURNAL (framing 107): every trade closed, newest first — the bar, the heads and the total of what is shown
    drawn by the page's own script (`JOURNAL_JS`), which filters and sorts these rows —; « No trades yet »; unread, a row
    loading — never « none »."""
    strategies = any(origin_of(t, numbers) for t in trades or ())
    head = ""
    for key, name, cls in COLUMNS:
        if name == "Strategy" and not strategies:
            continue
        tip = {"net": ui.info(f"Net\n{NET_TIP}."), "r": ui.info(R_TIP)}.get(key, "")
        head += (f'<span role="columnheader" class="{cls}">' + (f'<button type="button" data-k="s-{key}" data-sort="{key}">{name}'
                 '</button>' if key else name) + tip + "</span>")
    if trades is None:
        rows = ('<div class="jnr" role="row" aria-busy="true">'
                + "".join(f'<span role="cell" class="{cls}"><b class="oi-sk"></b></span>' for _k, name, cls in COLUMNS
                          if name != "Strategy") + "</div>")
    else:
        rows = "".join(journal_row(t, numbers, strategies=strategies) for t in trades)
    none = '<div class="jnone">No trades yet</div>' if trades is not None and not rows else '<div class="jnone" hidden></div>'
    return (f'<div class="jn{" jnw" if strategies else ""}" data-now="{_s("NOW_MS") or ""}"><div class="jnbar"></div>'
            f'<div class="jnt" role="table" aria-label="Trade journal"><div class="jnh" role="row">{head}</div>'
            f'<div class="jnsum" role="row" hidden></div><div class="jnb" role="rowgroup">{rows}</div></div>{none}'
            f'<div class="jnmenus"></div></div>{_s("FILTERS")}{JOURNAL_JS}')


#: THE ⓘ OF A TRADE'S NET (HR-REQ-106; the validated mock-ups, round 12): the Trade journal's « Net », Trade history's
#: « P&L », the asset page's History's « Net »
NET_TIP = "After fees and funding"
NET_INFO = ui.info(NET_TIP)


def _r_text(x) -> str:
    """« +1.32R », « −0.98R », to the hundredth."""
    q = D(str(x)).quantize(D("0.01"))
    return f'{"+" if q > 0 else "−" if q < 0 else ""}{abs(q)}R'


#: THE JOURNAL'S SCRIPT (framing 107). ITS STATE IS THE ADDRESS (`per`, `f`, `market`, `side`, `result`, `origin`,
#: `strategies`, `sort`), read against the values the page knows, the others dropped; written at each choice, so that a
#: reload, the way back and a link give the same trades. THE TOTAL: the exact amounts of the trades shown (`data-v`), summed
#: in whole twelfths of a decimal and rounded once, half to even as the server prints a row; a net or a fee not read makes
#: its total « N/A », an R not known is left out and its count says so. THE MINUTE'S REFRESH (`oiInPlace`, `ui.LIVE_JS`):
#: the new page's rows drawn in place under the same choices
JOURNAL_JS = r"""<script>(function(){var PER={"24h":864e5,"7d":6048e5,"30d":2592e6},SIDE={long:"Long",short:"Short"},RES={wins:"Wins",losses:"Losses"},
SORT=[["closed","Closed",-1],["held","Duration",-1],["market","Market",1],["fees","Fees",-1],["net","Net",1],["r","R",1]],FIRST={},
MON="January February March April May June July August September October November December".split(" "),
ONE=BigInt(10)**BigInt(12),CENT=BigInt(10)**BigInt(10),NIL=BigInt(0),TWO=BigInt(2),S,ROOT,ROWS,SETS,SRC,UNREAD,NOSETS,M=null;
SORT.forEach(function(x){FIRST[x[0]]=x[2];});
function svg(d){return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+d+'"></path></svg>';}
var DOWN=svg("M7 10l5 5 5-5"),X=svg("M6.5 6.5l11 11M17.5 6.5l-11 11"),CHECK=svg("M5 12.5l4.5 4.5L19 7.5"),ARROW=svg("M12 5v14M6 13l6 6 6-6"),
FUNNEL=svg("M4 7h16M7 12h10M10 17h4"),INFO='<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"></circle><path d="M12 11v5.5M12 7.6v.1"></path></svg>';
function esc(t){return String(t).replace(/[&<>"']/g,function(c){return "&#"+c.charCodeAt(0)+";";});}
function all(q,r){return [].slice.call((r||ROOT).querySelectorAll(q));}
//: AN EXACT AMOUNT, IN TWELFTHS OF A DECIMAL; null: not read
function big(t){if(t==="-")return null;var n=t.charAt(0)==="-",p=(n?t.slice(1):t).split("."),x=BigInt(p[0]+((p[1]||"")+"000000000000").slice(0,12));return n?-x:x;}
function cents(x){var n=x<NIL,a=n?-x:x,q=a/CENT,r=TWO*(a%CENT);if(r>CENT||(r===CENT&&q%TWO))q+=BigInt(1);return n?-q:q;}
function money(x,sign){var c=cents(x),n=c<NIL,a=(n?-c:c).toString().padStart(3,"0");
  return (n?"−":sign&&c>NIL?"+":"")+"$"+a.slice(0,-2).replace(/\B(?=(\d{3})+$)/g,",")+"."+a.slice(-2);}
function ratio(x){var c=cents(x),n=c<NIL,a=(n?-c:c).toString().padStart(3,"0");return (n?"−":c>NIL?"+":"")+a.slice(0,-2)+"."+a.slice(-2)+"R";}
function tone(x){var c=cents(x);return c>NIL?"pos":c<NIL?"neg":"";}
function many(n,w){return n.toLocaleString("en-US")+" "+w+(n===1?"":"s");}
function sum(l,k){return l.reduce(function(a,t){return a===null||t[k]===null?null:a+t[k];},NIL);}
//: BY THE NET SHOWN, to the cent, as the month's tile, « From alerts » and Trade history count it: $0.00 is neither.
//: KNOWN GAP: « All trades » and the profiles count the exact net (`insights`), so a trade under half a cent may differ
function win(t){return t.net!==null&&cents(t.net)>NIL;}
function lost(t){return t.net!==null&&cents(t.net)<NIL;}
function load(){ROOT=document.querySelector(".jn");SETS={};UNREAD=!!ROOT.querySelector(".jnb [aria-busy]");
  ROWS=all(".jnr[data-v]").map(function(e){var v=e.dataset.v.split(" "),d=new Date(+v[0]);
    return {e:e,closed:+v[0],held:v[1]==="-"?-1:v[0]-v[1],net:big(v[2]),fees:big(v[3]),r:big(v[4]),slug:e.dataset.m,side:e.dataset.s,by:e.dataset.w||"",
      month:"m-"+d.getUTCFullYear()+"-"+("0"+(d.getUTCMonth()+1)).slice(-2),market:e.querySelector(".jnk").textContent};});
  //: A MONTH IS UTC'S, as Portfolio's tiles; a row's day is Paris' (`_day`)
  var now=new Date(+ROOT.dataset.now||Date.now()),here=now.getUTCFullYear()*12+now.getUTCMonth();
  ROWS.slice().sort(function(a,b){return b.closed-a.closed;}).forEach(function(t){var f=SETS[t.month];
    if(!f){var y=+t.month.slice(2,6),m=+t.month.slice(7)-1,n=MON[m]+(here-y*12-m>11?" "+y:"");f=SETS[t.month]={g:"Month",n:n,why:["Closed in "+n+", UTC."],on:[]};}
    f.on.push(t);});
  var d=document.getElementById("oiyf"),by={},got={t:[],f:{}};ROWS.forEach(function(t){by[t.e.querySelector(".jna").getAttribute("href")]=t;});
  NOSETS=!d;if(d)try{got=JSON.parse(d.textContent);}catch(e){}
  Object.keys(got.f).forEach(function(k){var f=got.f[k];f.on=f.i.map(function(i){return by[got.t[i]];}).filter(Boolean);SETS[k]=f;});}
function has(o,k){return !!k&&Object.prototype.hasOwnProperty.call(o,k);}
function read(){var q=new URLSearchParams(location.search),f=q.get("f")||"",m=(q.get("market")||(f.indexOf("c-")===0?f.slice(2):"")).toLowerCase(),
    s=(q.get("sort")||"").split("."),o=q.get("origin")||"";
  S={per:has(PER,q.get("per"))?q.get("per"):"",f:f.indexOf("c-")===0?"":f,market:m,
    side:has(SIDE,q.get("side"))?q.get("side"):"",result:has(RES,q.get("result"))?q.get("result"):"",
    origin:o,strategies:q.get("strategies")==="1"?"1":"",
    sort:has(FIRST,s[0])&&(s[1]==="asc"||s[1]==="desc")?s[0]:"closed",way:-1};
  if(has(FIRST,s[0])&&S.sort===s[0]&&(s[1]==="asc"||s[1]==="desc"))S.way=s[1]==="asc"?1:-1;settle();}
//: A VALUE IS DROPPED ONLY AGAINST A LIST REALLY READ: the trades or the history unread (one read of the account failed), the
//: filter waits, its place loading and its address kept — a month is known by the trades alone
function waits(k){return !!S[k]&&(k==="f"?!has(SETS,S.f)&&(UNREAD||NOSETS&&!!ROWS.length&&S.f.indexOf("m-")!==0):UNREAD&&(k==="market"||k==="origin"||k==="strategies"));}
function settle(){if(S.f&&!has(SETS,S.f)&&!waits("f"))S.f="";if(UNREAD)return;
  if(!ROWS.some(function(t){return t.slug===S.market;}))S.market="";if(!ROWS.some(function(t){return t.by===S.origin;}))S.origin="";
  if(S.origin||!ROWS.some(function(t){return t.by;}))S.strategies="";}
function write(){var q=new URLSearchParams();["per","f","market","side","result","origin","strategies"].forEach(function(k){if(S[k])q.set(k,S[k]);});
  if(S.sort!=="closed"||S.way!==-1)q.set("sort",S.sort+"."+(S.way>0?"asc":"desc"));q=q.toString();
  if(location.search!==(q?"?"+q:""))history.replaceState(history.state,"",location.pathname+(q?"?"+q:"")+location.hash);}
function shown(){var from=S.per?(+ROOT.dataset.now||Date.now())-PER[S.per]:-1,f=S.f&&!waits("f")?SETS[S.f].on:null,k=S.sort;
  if(waits("f"))return [];
  function gone(t){return t[k]===null;}
  return ROWS.filter(function(t){return t.closed>from&&(!f||f.indexOf(t)>=0)&&(!S.market||t.slug===S.market)&&(!S.side||t.side===S.side)
      &&(!S.result||(S.result==="wins"?win:lost)(t))&&(!S.origin||t.by===S.origin)&&(!S.strategies||t.by);})
    //: NOT READ, OR WITHOUT AN R: last, whichever way it is sorted
    .sort(function(a,b){if(gone(a)!==gone(b))return gone(a)?1:-1;var x=a[k],y=b[k],c=k==="market"?x.localeCompare(y):x<y?-1:x>y?1:0;
      return c*S.way||b.closed-a.closed;});}
function label(k){return k==="f"?SETS[S.f].n:k==="market"?ROWS.filter(function(t){return t.slug===S.market;})[0].market:k==="side"?SIDE[S.side]:k==="result"?RES[S.result]
  :k==="origin"?S.origin:"Strategies";}
function waiting(k){return '<span class="jnp set"><b class="oi-sk" aria-busy="true">Loading</b><button type="button" class="cx" data-clear="'+k+'" aria-label="Remove filter">'+X+"</button></span>";}
function pill(k,name,menu,plain){var on=S[k];
  return waits(k)?waiting(k):on?'<span class="jnp set"><button type="button" data-k="'+menu+'"'+(menu?' data-sheet="jm-'+menu+'" aria-haspopup="menu"':' data-toggle')+'>'+esc(label(k))
      +'</button><button type="button" class="cx" data-clear="'+k+'" aria-label="Remove '+esc(label(k))+'">'+X+"</button></span>"
    :'<button type="button" class="jnp" data-k="'+menu+'"'+(plain?" data-toggle":' data-sheet="jm-'+menu+'" aria-haspopup="menu"')+(ROWS.length?"":" disabled")+">"+name+(plain?"":DOWN)+"</button>";}
function why(){return S.f&&SETS[S.f]?'<button type="button" class="oii" aria-label="About '+esc(SETS[S.f].n)+'" data-tip="'+esc([SETS[S.f].n].concat(SETS[S.f].why).join("\n"))+'">'+INFO+"</button>":"";}
function rename(){return S.f&&SETS[S.f]&&SETS[S.f].key?'<button type="button" class="jnrn" data-k="rename" data-rename>Rename</button>':"";}
function bar(){var f=S.f&&SETS[S.f],set=["f","market","side","result","origin","strategies"].filter(function(k){return S[k];});
  return '<div class="jnper" role="group" aria-label="Period">'+["24h","7d","30d","All"].map(function(p){var v=p==="All"?"":p;
      return '<button type="button" data-k="p-'+p+'" data-span="'+v+'" aria-pressed="'+(S.per===v)+'">'+p+"</button>";}).join("")+"</div>"
    +'<div class="jnf">'+(S.f?pill("f","","more")+why()+(f&&f.c&&f.c!==f.n?'<span class="jnc">'+esc(f.c)+"</span>":"")+rename():"")
    +(S.origin||S.strategies||ROWS.some(function(t){return t.by;})?S.origin?pill("origin","",""):pill("strategies","Strategies","",1):"")
    +pill("market","Market","market")+pill("side","Side","side")+pill("result","Result","result")
    +'<button type="button" class="jnp" data-k="more" data-sheet="jm-more" aria-haspopup="menu"'+(ROWS.length?"":" disabled")+">More"+DOWN+"</button></div>"
    +'<div class="jni"><button type="button" data-k="filters" data-sheet="jm-filters" aria-label="Filters"'+(ROWS.length?"":" disabled")+">"+FUNNEL
    +'</button><button type="button" data-k="sort" data-sheet="jm-sort" aria-label="Sort"'+(ROWS.length?"":" disabled")+">"+ARROW+"</button></div>"
    +(set.length?'<div class="jns">'+set.map(function(k){return waits(k)?waiting(k):'<span class="jnp set"><button type="button" data-sheet="jm-filters">'+esc(label(k))
      +'</button><button type="button" class="cx" data-clear="'+k+'" aria-label="Remove '+esc(label(k))+'">'+X+"</button></span>"+(k==="f"?why()+rename():"");}).join("")+"</div>":"");}
function item(k,v,name,n,img){var on=S[k]===v;return '<button type="button" class="jnm" role="menuitemradio" aria-checked="'+on+'" data-set="'+k+'" data-v="'+esc(v)+'">'+(img||"")
  +"<span>"+esc(name)+"</span> <i>"+(on?CHECK:"")+n+"</i></button>";}
function count(f){return ROWS.filter(f).length;}
function sides(){return ["long","short"].map(function(k){return item("side",k,SIDE[k],count(function(t){return t.side===k;}));}).join("");}
function results(){return ["wins","losses"].map(function(k){return item("result",k,RES[k],count(function(t){return (k==="wins"?win:lost)(t);}));}).join("");}
function markets(){var seen={};ROWS.forEach(function(t){(seen[t.slug]=seen[t.slug]||[]).push(t);});
  return Object.keys(seen).sort(function(a,b){return seen[a][0].market.localeCompare(seen[b][0].market);}).map(function(k){var t=seen[k][0],i=t.e.querySelector("img");
    return item("market",k,t.market,seen[k].length,i?i.outerHTML:"");}).join("");}
function kinds(){return ["Month","Stops and exits","Review","What costs","What pays"].map(function(g){var l=Object.keys(SETS).filter(function(k){return SETS[k].g===g&&SETS[k].on.length;});
  return l.length?'<div class="jnmh">'+g+"</div>"+l.map(function(k){return item("f",k,SETS[k].n,SETS[k].on.length);}).join(""):"";}).filter(Boolean).join("<hr>");}
function sorts(){return SORT.map(function(x){return '<button type="button" class="jnm" data-sort="'+x[0]+'"><span>'+x[1]+"</span> <i"+(S.sort===x[0]&&S.way>0?' class="up"':"")+">"
  +(S.sort===x[0]?ARROW:"")+"</i></button>";}).join("");}
function menus(){function t(k,name,body){return '<template id="jm-'+k+'" data-title="'+name+'">'+body+"</template>";}
  return t("market","Market",markets())+t("side","Side",sides())+t("result","Result",results())+t("more","More",kinds())+t("sort","Sort",sorts())
    +t("filters","Filters",'<div class="jnmh">Side</div>'+sides()+'<hr><div class="jnmh">Result</div>'+results()+"<hr>"+kinds()+'<hr><div class="jnmh">Market</div>'+markets());}
function total(l){var e=ROOT.querySelector(".jnsum"),k=l.filter(function(t){return t.r!==null;}),n=sum(l,"net"),f=sum(l,"fees"),r=sum(k,"r");e.hidden=!l.length;
  function fig(c,x,t){return '<span role="cell" class="'+c+(x===null?" na":t?" "+tone(x):"")+'">'+(x===null?"N/A":c==="rr"?ratio(x):money(x,t))+"</span>";}
  e.innerHTML='<span role="cell" class="jnl"><b>'+many(l.length,"trade")+'</b> <span class="jnls">'+(n===null?"":"<i>"+many(l.filter(win).length,"win")+"</i> ")
    +(k.length?"<i>"+k.length.toLocaleString("en-US")+" with stop</i>":"")+"</span></span> "+fig("fe",f)+" "+fig("net",n,1)+" "+(k.length?fig("rr",r,1):'<span role="cell" class="rr"></span>');
  //: ON A PHONE R'S ⓘ SITS BESIDE ITS COUNT, the heads being a computer's
  var i=ROOT.querySelector(".jnh .rr .oii");if(k.length&&i)e.querySelector(".jnls").appendChild(i.cloneNode(true));}
function draw(){var l=shown(),b=ROOT.querySelector(".jnb"),none=ROOT.querySelector(".jnone"),a=document.activeElement,k=a&&ROOT.contains(a)?a.dataset.k||a.dataset.clear||"":"";
  ROOT.querySelector(".jnbar").innerHTML=bar();ROOT.querySelector(".jnmenus").innerHTML=menus();
  all(".jnh [data-sort]").forEach(function(x){var on=x.dataset.sort===S.sort,h=x.parentNode;x.innerHTML=x.textContent+(on?ARROW:"");
    if(on)h.setAttribute("aria-sort",S.way>0?"ascending":"descending");else h.removeAttribute("aria-sort");});
  if(ROWS.length){ROWS.forEach(function(t){t.e.hidden=true;});
    l.forEach(function(t,i){t.e.hidden=false;if(b.children[i]!==t.e)b.insertBefore(t.e,b.children[i]||null);});
    total(l);none.hidden=!!l.length;none.innerHTML=l.length?"":waits("f")?'<b class="oi-sk" aria-busy="true">Loading the trades</b>':'No trade matches<button type="button" data-clear="all">Clear filters</button>';}
  write();if(k&&!document.contains(a)){k={f:"more",origin:"p-All",strategies:"",all:"p-All"}[k]||k;
    var to=all('[data-k="'+k+'"]').filter(function(x){return x.offsetParent;})[0];if(to)to.focus({preventScroll:true});}}
function sortBy(k){S.way=S.sort===k?-S.way:FIRST[k];S.sort=k;}
//: RENAME (HR-REQ-59): the dialog every Portfolio page shares; an empty name gives the computed one back; the page read
//: again under the same address once saved
function dialog(){var f=SETS[S.f],busy=false;M=document.createElement("div");M.className="rkdlg";M.setAttribute("data-still","");
  M.innerHTML='<div class="rkscrim"></div><div class="rkbox jnbox" role="dialog" aria-modal="true" aria-label="Rename"><div class="rkbh"><h2>Rename</h2>'
   +'<button type="button" data-x aria-label="Close">'+X+'</button></div><div class="rkbb"><label class="rkfield"><input maxlength="40" autocomplete="off" aria-label="Name"></label></div>'
   +'<div class="rkbf"><span class="rksay" role="status"></span><button type="button" data-x>Cancel</button><button type="button" data-go>Save</button></div></div>';
  var i=M.querySelector("input"),say=M.querySelector(".rksay"),go=M.querySelector("[data-go]"),me=M;i.value=f.n===f.c?"":f.n;i.placeholder=f.c;
  document.body.appendChild(M);i.focus();i.addEventListener("input",function(){say.textContent="";});
  function send(){if(busy)return;busy=i.disabled=go.disabled=true;say.textContent="";
    fetch("/api/history/name",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify({key:f.key,name:i.value})})
    .then(function(r){return r.json().then(function(j){if(!r.ok)throw j;location.reload();});})
    .catch(function(j){busy=i.disabled=go.disabled=false;say.textContent=(j&&j.say)||"Not saved";if(M===me)i.focus();});}
  M.addEventListener("click",function(e){if(e.target.classList.contains("rkscrim")||e.target.closest("[data-x]"))return shut();if(e.target.closest("[data-go]"))send();});
  i.addEventListener("keydown",function(e){if(e.key==="Enter")send();});}
function shut(){if(!M)return;M.remove();M=null;var b=all("[data-rename]").filter(function(x){return x.offsetParent;})[0];if(b)b.focus();}
document.addEventListener("keydown",function(e){if(e.key==="Escape")shut();if(e.key!=="Tab"||!M)return;
  var l=[].filter.call(M.querySelectorAll("button,input"),function(x){return !x.disabled&&x.offsetParent;}),a=l[0],z=l[l.length-1],on=document.activeElement;
  if(e.shiftKey?on===a:on===z){e.preventDefault();(e.shiftKey?z:a).focus();}});
document.addEventListener("click",function(e){var t=e.target.closest&&e.target.closest(".jn button,.cpop [data-set],.cpop .jnm[data-sort]"),d=t&&t.dataset,k;if(!t)return;
  //: A HEAD'S OR A FILTER'S ⓘ OPENS ABOVE IT, never over the figures it explains
  if(t.classList.contains("oii")&&innerWidth>=900)return requestAnimationFrame(function(){var T=document.querySelector(".oitip");
    if(T)T.style.top=Math.max(scrollY+4,scrollY+t.getBoundingClientRect().top-6-T.offsetHeight)+"px";});
  if("rename" in d)return dialog();
  if("span" in d)S.per=d.span;else if(d.sort){k=t.closest(".cpop");sortBy(d.sort);}
  else if(d.set){k=1;S[d.set]=S[d.set]===d.v?"":d.v;}
  else if(d.clear==="all")["per","f","market","side","result","origin","strategies"].forEach(function(x){S[x]="";});
  else if(d.clear)S[d.clear]="";else if("toggle" in d){S.strategies=S.strategies||S.origin?"":"1";S.origin="";}else return;
  if(k&&window.oiUI)window.oiUI.close();draw();});
function plain(p){return p.innerHTML.replace(/ data-now="\d*"/g,"");}
function code(p){return all("script:not([type]),style",p).map(function(x){return x.textContent;}).join();}
//: ANOTHER ACCOUNT'S PAGE (a session changed in another tab) IS NEVER DRAWN IN PLACE: the page reloads whole
function owner(d){var t=d.getElementById("oiacct"),o=t&&t.content&&t.content.querySelector("[data-copy]");
  return o?o.getAttribute("data-copy").toLowerCase():"";}
window.oiInPlace=function(n){if(owner(n.ownerDocument)!==owner(document))return false;var now=n.querySelector(".jn"),page=document.querySelector(".page"),t=plain(n);if(!now||code(n)!==code(page))return false;
  if(t===SRC)ROOT.dataset.now=now.dataset.now;else{SRC=t;page.innerHTML=n.innerHTML;load();settle();}
  draw();return true;};
SRC=plain(document.querySelector(".page"));load();read();draw();
})();</script>"""


#: THE TABS AS DRAWN (framing 107), the same on Portfolio, Risk and the Trade journal: they never move from one to another
TABS_CSS = """
.btabs.pnav{height:40px;margin:0;padding:0 16px;gap:20px;border-bottom:1px solid var(--oi-line);align-items:stretch}
.btabs.pnav a{position:relative;display:flex;align-items:center;padding:0;border:0;font-size:var(--oi-fs-phsm)}
.btabs.pnav a.on::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:var(--oi-text)}
.btabs.pnav a .odot{position:static;width:6px;height:6px;margin-left:7px}
@media(min-width:900px){.btabs.pnav{padding:0 12px 0 20px}.btabs.pnav a{font-size:var(--oi-fs-xs)}}
"""

#: WHAT PORTFOLIO'S PAGES SHARE (framing 107: SYSTEM.md's tokens, portfolio.css's measures): the tabs, the amber line,
#: the ⓘ, one dialog — a sheet on a phone
SHEET_CSS = "<style>" + TABS_CSS + """.rkal{display:flex;align-items:center;gap:12px;min-height:44px;padding:6px 16px;border-bottom:1px solid var(--oi-line);
 color:var(--oi-amber);font-size:var(--oi-fs-phsm);white-space:nowrap}
.rkal>span{display:flex;flex-wrap:wrap;gap:2px 12px}.rkal i{font-style:normal;color:var(--oi-sub)}.rkal svg{width:14px;height:14px;margin-left:auto;flex:none;fill:none;stroke:var(--oi-text);stroke-width:1.5}
.oitip{max-width:300px;white-space:pre-line;line-height:18px}.oitip::first-line{font-weight:600}
.rkfield{display:flex;align-items:center;gap:8px;height:48px;padding:0 12px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-md)}
.rkfield:focus-within{border-color:var(--oi-text)}.rkfield span{color:var(--oi-sub);font-size:var(--oi-fs-phsm)}
.rkfield input{flex:1;min-width:0;padding:0;border:0;outline:0;background:none;color:var(--oi-text);text-align:right;font:500 var(--oi-fs-ph) var(--oi-font)}
.rksay{color:var(--oi-down);font-size:var(--oi-fs-phsm)}
/* the dialog, a phone's sheet */
.rkdlg .rkscrim{position:fixed;inset:0;z-index:50;background:var(--oi-scrim)}
.rkbox{position:fixed;z-index:51;left:0;right:0;bottom:0;padding-bottom:calc(12px + env(safe-area-inset-bottom,0px));
 border:1px solid var(--oi-line2);border-width:1px 0 0;border-radius:var(--oi-r-xl) var(--oi-r-xl) 0 0;background:var(--oi-panel);box-shadow:var(--oi-shadow)}
.rkbox::before{content:"";display:block;width:36px;height:4px;margin:6px auto 2px;border-radius:2px;background:var(--oi-field)}
.rkbh{display:flex;align-items:center;height:48px;padding:0 16px}.rkbh h2{flex:1;margin:0;font-size:var(--oi-fs-ph);font-weight:600}.rkbh button{display:none}
.rkbh svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.rkbb{padding:4px 16px 12px}.rkbf{position:relative;display:flex;gap:8px;padding:0 16px}
/* a refusal in the room left over the buttons: it moves nothing */
.rkbf .rksay{position:absolute;left:16px;top:-20px;line-height:16px}
.rkbf button{flex:1;height:48px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-sm);background:none;color:var(--oi-text);
 font:500 var(--oi-fs-ph) var(--oi-font);cursor:pointer}
.rkbf [data-go]:enabled{border-color:var(--oi-text);background:var(--oi-text);color:var(--oi-bg)}.rkbf button:disabled{color:var(--oi-dim);cursor:default}
@media(max-width:899px){.oitoast{top:auto;bottom:calc(76px + env(safe-area-inset-bottom,0px))}}
@media(min-width:900px){
 .rkal{min-height:0;height:36px;padding:0 20px;font-size:var(--oi-fs-xs)}
 .rkfield{height:40px}.rkfield input{font-size:var(--oi-fs-sm)}.rkfield span,.rksay{font-size:var(--oi-fs-xs)}
 .rkbox{left:50%;right:auto;top:22vh;bottom:auto;width:400px;margin-left:-200px;padding:0;border-width:1px;border-radius:var(--oi-r-lg)}
 .rkbox::before{display:none}.rkbh{height:52px;padding:0 16px 0 20px}.rkbh h2{font-size:var(--oi-fs-md)}
 .rkbh button{display:flex;align-items:center;justify-content:center;width:28px;height:28px;padding:0;border:0;border-radius:var(--oi-r-sm);
  background:none;color:var(--oi-sub);cursor:pointer}
 .rkbb{padding:4px 20px 16px}.rkbf{align-items:center;height:60px;padding:0 20px;border-top:1px solid var(--oi-line2)}
 .rkbf .rksay{position:static;flex:1}.rkbf button{flex:none;height:32px;padding:0 14px;font-size:var(--oi-fs-xs)}}
@media(prefers-reduced-motion:no-preference){.rkbox{animation:oislide .12s ease-out}@media(min-width:900px){.rkbox{animation-name:oirise}}}
</style>"""

#: THE JOURNAL'S OWN: the bar, the menus, one row a trade — a line of a computer's table, two lines on a phone
JOURNAL_CSS = """<style>
.page:has(>.pfj){max-width:1440px;margin:0 auto;padding:0 0 32px}
.jnal b{display:inline-flex;align-items:center;gap:4px;margin-left:auto;font-weight:500;color:var(--oi-text)}.jnal>span{gap:12px}
.jn button{font:500 var(--oi-fs-phsm) var(--oi-font)}.jn [hidden]{display:none!important}
.jn svg,.cpop .jnm svg{width:14px;height:14px;flex:none;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.jnbar{display:flex;flex-wrap:wrap;align-items:center;min-height:44px;border-bottom:1px solid var(--oi-line)}
.jnper{display:flex;gap:2px;padding:0 0 0 6px}.jnper button{position:relative;z-index:0;height:43px;padding:0 10px;border:0;border-radius:var(--oi-r-sm);background:none;color:var(--oi-sub);cursor:pointer}
.jnper [aria-pressed=true]{color:var(--oi-text)}.jnper [aria-pressed=true]::before{content:"";position:absolute;z-index:-1;inset:6px 0;border-radius:var(--oi-r-sm);background:var(--oi-chip)}
.jnf{display:none}.jni{display:flex;margin-left:auto;padding-right:8px}
.jni button{display:flex;align-items:center;justify-content:center;width:40px;height:43px;padding:0;border:0;background:none;color:var(--oi-text);cursor:pointer}
.jni svg{width:18px;height:18px}.jni button:disabled{color:var(--oi-dim)}
.jns{display:flex;flex-wrap:wrap;align-items:center;gap:8px;width:100%;padding:8px 16px;border-top:1px solid var(--oi-line)}
.jnp{display:inline-flex;align-items:center;gap:4px;height:36px;padding:0 8px 0 10px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-sm);background:none;
 color:var(--oi-sub);white-space:nowrap;cursor:pointer}
.jnp:hover:enabled{color:var(--oi-text);background:var(--oi-raise)}.jnp:disabled{cursor:default}
.jnp.set{gap:2px;max-width:100%;padding:0 3px 0 0;border-color:var(--oi-chip);background:var(--oi-chip);color:var(--oi-text)}
.jnp.set button{height:100%;min-width:0;overflow:hidden;text-overflow:ellipsis;padding:0 0 0 10px;border:0;background:none;color:var(--oi-text);cursor:pointer}
.jnp.set .cx{display:inline-flex;flex:none;align-items:center;justify-content:center;width:28px;padding:0;color:var(--oi-sub)}.jnp.set .cx:hover{color:var(--oi-text)}
.jn .oii{width:20px;height:20px;margin:0 0 0 -4px;color:var(--oi-dim)}.jn .oii svg{width:12px;height:12px;stroke-width:1.8}.jn .oii:hover{color:var(--oi-text)}
.jnrn{height:36px;padding:0 6px;border:0;border-radius:var(--oi-r-sm);background:none;color:var(--oi-sub);cursor:pointer}.jnrn:hover{color:var(--oi-text);background:var(--oi-raise)}
.jnc{color:var(--oi-sub);font-size:var(--oi-fs-xs);white-space:nowrap}
.jnh{display:none}.jnt .pos{color:var(--oi-up)}.jnt .neg{color:var(--oi-down)}.jnt .no{color:var(--oi-sub)}.jnt .na{color:var(--oi-dim)}
.jnt{font-variant-numeric:tabular-nums;white-space:nowrap}
.jnr{position:relative;display:grid;grid-template:20px 17px/auto auto minmax(0,1fr) auto;gap:3px 0;align-content:center;height:60px;padding:0 16px 0 52px;
 border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-phsm);line-height:17px}
.jnr:hover{background:var(--oi-raise)}.jnr>.dy,.jnr>.en,.jnr>.ex{grid-row:2;color:var(--oi-sub)}.jnr>.en{margin-left:10px}.jnr>.ex::before{content:"→";margin:0 4px}
.jnr>.mk{display:flex;align-items:center;gap:6px;grid-area:1/1/2/4;min-width:0;font-size:var(--oi-fs-ph);line-height:20px}
.jna{display:flex;align-items:center;gap:6px;min-width:0;color:var(--oi-text);text-decoration:none}.jna::after{content:"";position:absolute;inset:0}
.mk>.pos,.mk>.neg{font-size:var(--oi-fs-phsm)}.jnk{overflow:hidden;text-overflow:ellipsis}.jnr .logo{position:absolute;left:16px;top:18px;width:24px;height:24px;border-radius:50%}
.jnr .dex{margin:0}.jnr>.net{grid-area:1/4;text-align:right;font-size:var(--oi-fs-ph);line-height:20px}.jnr>.rr{grid-area:2/4;text-align:right}
.jnr>.st,.jnr>.n10,.jnr>.fe,.jnsum>.fe{display:none}.jnr .oi-sk{min-width:4em;height:12px}
.jnsum{display:grid;grid-template:20px 17px/minmax(0,1fr) auto;gap:3px 12px;align-content:center;height:60px;padding:0 16px;border-bottom:1px solid var(--oi-line);
 font-size:var(--oi-fs-phsm);line-height:17px}
.jnl{display:contents}.jnl>b{grid-area:1/1;font-size:var(--oi-fs-ph);font-weight:600;line-height:20px}.jnls{display:flex;align-items:center;gap:10px;grid-area:2/1;color:var(--oi-sub)}
.jnls i{font-style:normal}.jnsum>.net{grid-area:1/2;font-size:var(--oi-fs-ph);line-height:20px;text-align:right}.jnsum>.rr{grid-area:2/2;text-align:right}
.jnone{display:flex;align-items:center;gap:12px;min-height:48px;padding:0 16px;color:var(--oi-sub);font-size:var(--oi-fs-phsm)}
.jnone button{height:36px;padding:0 14px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-sm);background:none;color:var(--oi-text);cursor:pointer}.jnone button:hover{background:var(--oi-raise)}
.jnbox .rkfield input{text-align:left}
.cpop[data-of^=jm-]{padding:4px 0;border:1px solid var(--oi-line2);background:var(--oi-panel);box-shadow:var(--oi-shadow)}
.cpop[data-of^=jm-] hr{height:1px;margin:4px 0;border:0;background:var(--oi-line2)}
.jnm{display:flex;align-items:center;gap:10px;width:100%;height:32px;padding:0 12px;border:0;background:none;color:var(--oi-text);font:500 var(--oi-fs-xs) var(--oi-font);
 text-align:left;white-space:nowrap;cursor:pointer}.jnm:hover{background:var(--oi-hover)}
.jnm .logo{width:16px;height:16px;border-radius:50%}.jnm .logo.lt{font-size:var(--oi-fs-xxs)}.jnm span{overflow:hidden;text-overflow:ellipsis}
.jnm i{display:inline-flex;align-items:center;gap:6px;margin-left:auto;padding-left:16px;font-style:normal;color:var(--oi-sub);font-variant-numeric:tabular-nums}.jnm .up svg{transform:rotate(180deg)}
.jnmh{padding:8px 12px 6px;color:var(--oi-sub);font-size:var(--oi-fs-xxs)}
.cpop.sheet[data-of^=jm-]{max-height:92vh;padding:0 0 calc(12px + env(safe-area-inset-bottom,0px));border-width:1px 0 0;border-radius:var(--oi-r-xl) var(--oi-r-xl) 0 0}
.cpop.sheet[data-of^=jm-]::before{content:"";display:block;width:36px;height:4px;margin:6px auto 2px;border-radius:2px;background:var(--oi-field)}
.cpop.sheet[data-of^=jm-] .ph3{margin:0;padding:0 16px;border:0;font-size:var(--oi-fs-ph);line-height:48px}
.cpop.sheet[data-of^=jm-] hr{display:none}.sheet .jnm{height:48px;padding:0 16px;font-size:var(--oi-fs-ph)}.sheet .jnm .logo{width:24px;height:24px}.sheet .jnmh{padding:14px 16px 6px;font-size:var(--oi-fs-sm)}
@media(min-width:900px){.page:has(>.pfj){padding:16px 12px 80px}
 .jnal{margin:-16px -12px 16px}.jn button{font-size:var(--oi-fs-xs)}
 .jnbar{flex-wrap:nowrap;gap:16px;min-height:44px;margin:16px 0 24px;padding:0 12px;border:0}.jnper{padding:0}.jnper button{height:24px;padding:0 7px}
 .jnper [aria-pressed=true]::before{inset:0}.jnper button:hover:not([aria-pressed=true]){color:var(--oi-text);background:var(--oi-raise)}
 .jni,.jns{display:none}.jnf{display:flex;flex-wrap:wrap;align-items:center;justify-content:flex-end;gap:6px;min-width:0;margin-left:auto}
 .jnp{height:28px}.jnp.set .cx{width:20px}.jnrn{height:28px}
 .jnh,.jnr,.jnsum{display:grid;grid-template:none/88px minmax(196px,2.1fr) repeat(2,1.2fr) .9fr 1fr .95fr;gap:0;align-items:center;align-content:stretch;height:36px;padding:0 20px;
  font-size:var(--oi-fs-xs);line-height:normal;text-align:right}
 .jnw>.jnt>:is(.jnh,.jnsum),.jnw .jnr{grid-template-columns:88px minmax(196px,2.1fr) repeat(2,1.2fr) .9fr 1fr .95fr}
 .jnh{position:sticky;top:var(--oi-nav);z-index:3;height:28px;border-bottom:1px solid var(--oi-line);background:var(--oi-bg);color:var(--oi-sub);font-size:var(--oi-fs-xxs)}
 .jnh button{display:inline-flex;align-items:center;gap:3px;height:28px;padding:0;border:0;background:none;color:inherit;font-size:var(--oi-fs-xxs);cursor:pointer}
 .jnh button:hover,.jnh [aria-sort]{color:var(--oi-text)}.jnh button svg{width:10px;height:10px}.jnh [aria-sort=ascending] button svg{transform:rotate(180deg)}
 .jnh .oii{width:16px;height:12px;margin:0 0 0 2px;vertical-align:-2px}.jnh>.dy,.jnh>.mk,.jnr>.dy,.jnr>.mk,.jnsum>.jnl{text-align:left}
 .jnh>.st,.jnh>.n10{display:none}
 .jnr>:is(.dy,.mk,.st,.n10,.en,.ex,.fe,.net,.rr){grid-area:auto;margin:0;font-size:inherit;line-height:inherit;min-width:0}.jnr>:is(.n10,.en,.ex,.fe){color:var(--oi-text)}
 .jnr>.dy,.jnr>.st,.jnr>.no{color:var(--oi-sub)}.jnr>.pos{color:var(--oi-up)}.jnr>.neg{color:var(--oi-down)}.jnr>.na{color:var(--oi-dim)}
 .jnr>.ex::before{content:none}.jnr>.st{overflow:hidden;text-overflow:ellipsis;padding-left:12px}.jnr>.fe,.jnsum>.fe{display:block}
 .mk>.pos,.mk>.neg{font-size:inherit}.jnr>.mk,.jna{gap:8px}.jnr .logo{position:static;width:18px;height:18px}.jnr .logo.lt{font-size:var(--oi-fs-xxs)}.jnr .dex{font-size:var(--oi-fs-xxs)}
 .jnsum{font-weight:600}.jnsum>.jnl{display:flex;align-items:baseline;gap:12px;grid-area:1/1/2/-4}.jnl>b{font-size:inherit;line-height:inherit}.jnls{gap:12px;font-weight:500}.jnls .oii{display:none}
 .jnsum>.fe,.jnsum>.net,.jnsum>.rr{grid-area:auto;font-size:inherit;line-height:inherit}
 .jnone{min-height:40px;padding:0 20px;font-size:var(--oi-fs-xs)}.jnone button{height:32px}
 .cpop[data-of^=jm-]{width:max-content;min-width:200px;max-height:420px;overflow-y:auto;border-radius:var(--oi-r-md)}.cpop[data-of^=jm-] .ph3{display:none}
 .cpop[data-of=jm-more]{min-width:270px}}
@media(min-width:1024px){.jnh>.st,.jnh>.n10,.jnr>.st,.jnr>.n10{display:block}
 .jnh,.jnr,.jnsum{grid-template-columns:88px minmax(220px,2.84fr) 1fr 1.18fr 1.43fr 1.44fr 1.05fr 1.19fr 1.15fr}
 .jnw>.jnt>:is(.jnh,.jnsum),.jnw .jnr{grid-template-columns:88px minmax(200px,2.5fr) 1.55fr 1.02fr .89fr 1.16fr 1.19fr .91fr 1.04fr 1.01fr}}
</style>"""


#: PORTFOLIO'S OWN (framing 107, portfolio.css): the head, the curve, the figures beside it, the table; a phone first
PF_CSS = """<style>
.page:has(>.pfp){max-width:1440px;margin:0 auto;padding:0 0 32px}
.pfp{font-size:var(--oi-fs-phsm);font-variant-numeric:tabular-nums}.pfp [hidden]{display:none!important}.pfp button{font:500 var(--oi-fs-phsm) var(--oi-font);color:inherit}
.pfp svg,.pfscrim svg{fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.pfp .pos{color:var(--oi-up)}.pfp .neg{color:var(--oi-down)}.pfp .na{color:var(--oi-dim)}.pfp b{font-weight:500}.pfp i{font-style:normal}
.pfp .oii{width:20px;height:20px;margin:0;color:var(--oi-dim)}.pfp .oii svg{width:12px;height:12px;stroke-width:1.8}.pfp .oii:hover{color:var(--oi-text)}
.pfh{display:flex;flex-wrap:wrap;align-items:center;margin-top:20px;padding:0 16px}
.pfseg{display:flex;width:100%;padding:2px;border-radius:var(--oi-r-sm);background:var(--oi-raise)}
.pfseg button{flex:1;height:36px;padding:0 14px;border:0;border-radius:4px;background:none;color:var(--oi-sub);cursor:pointer}
.pfseg [aria-pressed=true]{background:var(--oi-chip);color:var(--oi-text)}
.pfv{display:flex;align-items:baseline;width:100%;min-height:35px;margin-top:16px;line-height:27px}.pfp .pbal{font-size:22px;font-weight:600;letter-spacing:0;line-height:27px}
.pchg{margin:0 0 0 10px;color:var(--oi-text);font-size:var(--oi-fs-phsm)}.pchg b{font-weight:500}.pfv .oi-sk{min-height:20px}
html[data-pfm=pnl] .pbal{display:none}html[data-pfm=pnl] .pchg{margin-left:0}html[data-pfm=pnl] .pchg b{font-size:22px;font-weight:600}
.pflate{color:var(--oi-amber)}.pper{margin:-3px -8px 0 auto;gap:2px}
.pfp .pper button{position:relative;z-index:0;height:44px;padding:0 10px;border:0;border-radius:var(--oi-r-sm);background:none!important;color:var(--oi-sub);cursor:pointer}
.pfp .pper [aria-pressed=true]{color:var(--oi-text)}.pfp .pper [aria-pressed=true]::before{content:"";position:absolute;z-index:-1;inset:6px 0;border-radius:var(--oi-r-sm);background:var(--oi-chip)}
.pfc{height:168px;margin:4px 8px 0 16px;min-width:0;overflow:hidden}.pfc.wt{border-radius:var(--oi-r-sm)}
.pfc text{fill:var(--oi-sub);stroke:none;font:500 11px var(--oi-font)}.pfc .gr{stroke:rgba(255,255,255,.04)}.pfc .up{stroke:var(--oi-up)}.pfc .down{stroke:var(--oi-down)}
.pfc .flat{stroke:var(--oi-sub)}.pfc rect{stroke:none;fill:var(--oi-sub)}.pfc rect.up{fill:var(--oi-up)}.pfc rect.down{fill:var(--oi-down)}.pfc text.tg{fill:var(--oi-bg)}
.pfc.wt{display:flex;align-items:center;filter:blur(4px);opacity:.5}.pfc.wt::before{content:"";width:100%;height:2px;background:var(--oi-sub)}
/* the figures beside the curve, a phone's sheets */
.pfside{display:none}.pfbr{display:grid;grid-template-columns:minmax(0,1fr) 96px 96px;align-items:center;height:44px;padding:0 16px;font-size:var(--oi-fs-md);white-space:nowrap}
.pfbr>*{text-align:right;font-weight:500}.pfbr>:first-child{overflow:hidden;text-overflow:ellipsis;text-align:left;color:var(--oi-sub)}
.pfbr.h{height:28px;color:var(--oi-sub);font-size:var(--oi-fs-xs)}.pfbr.h h2{margin:0;font-size:var(--oi-fs-xs);font-weight:600;color:var(--oi-text)}.cpop .pfbr.h h2{visibility:hidden}
.pfkv{display:flex;align-items:center;justify-content:space-between;height:40px;padding:0 16px;font-size:var(--oi-fs-ph)}.pfkv span{color:var(--oi-sub)}.pfkv b{font-weight:500}
.pfbr .oi-sk,.pfkv .oi-sk{justify-self:end;min-width:4em;height:12px;min-height:0}
.cpop .pos{color:var(--oi-up)}.cpop .neg{color:var(--oi-down)}.cpop .na{color:var(--oi-dim)}
.cpop.sheet:is([data-of=oibals],[data-of=oistats]){padding:0 0 calc(12px + env(safe-area-inset-bottom,0px));border:1px solid var(--oi-line2);border-width:1px 0 0;border-radius:var(--oi-r-xl) var(--oi-r-xl) 0 0;
 background:var(--oi-panel);box-shadow:var(--oi-shadow);font-variant-numeric:tabular-nums}
.cpop.sheet:is([data-of=oibals],[data-of=oistats])::before{content:"";display:block;width:36px;height:4px;margin:6px auto 2px;border-radius:2px;background:var(--oi-field)}
.cpop.sheet:is([data-of=oibals],[data-of=oistats]) .ph3{margin:0;padding:0 16px;border:0;font-size:var(--oi-fs-ph);line-height:48px}
.pfm{margin-top:40px}.pfp .pbrow{display:flex;align-items:center;gap:6px;width:100%;height:52px;margin:0;padding:0 16px;border:0;border-bottom:1px solid var(--oi-line);border-radius:0;background:none;color:var(--oi-text)}
.pbrow span{flex:1;font-size:var(--oi-fs-ph);color:var(--oi-text);text-align:left}.pbrow i{color:var(--oi-sub)}.pbrow b{font-weight:500}.pbrow svg{width:14px;height:14px;flex:none;color:var(--oi-sub)}
/* the table */
.posx{margin-top:40px}.posx>.otabs{display:flex;gap:24px;height:40px;margin:0;padding:0 16px;border-bottom:1px solid var(--oi-line);overflow-x:auto;scrollbar-width:none}
.posx>.otabs::-webkit-scrollbar{display:none}.posx>.otabs button{display:flex;flex:none;align-items:center;gap:5px;padding:0;font-size:var(--oi-fs-phsm);white-space:nowrap;color:var(--oi-sub)}
.posx>.otabs button[aria-selected=true]{color:var(--oi-text)}.posx>.otabs button[aria-selected=true]::after{bottom:0;background:var(--oi-text)}
.posx>.otabs em{margin:0;padding:0;border-radius:0;background:none;color:var(--oi-sub);font-size:inherit}.posx>[data-ptab]{display:none}.posx>[data-ptab].on{display:block}
.pfnone{display:flex;align-items:center;min-height:48px;padding:0 16px;color:var(--oi-sub)}.pftag{padding:1px 5px;border-radius:var(--oi-r-tag);background:var(--oi-chip);color:var(--oi-sub);font-size:var(--oi-fs-xs);white-space:nowrap}
.pfmore{display:flex;align-items:center;justify-content:center;width:100%;height:44px;border:0;border-bottom:1px solid var(--oi-line);background:none;color:var(--oi-text);font-weight:500;text-decoration:none;cursor:pointer}
.pfmore:hover{background:var(--oi-raise)}.pfmore .co{display:none}
.pfth,.pfrow>.pfd,.pfrow .lgm{display:none}.pfrow>.sn{padding:0 16px 10px 52px;margin-top:-6px;color:var(--oi-amber);font-size:var(--oi-fs-sm)}.pfrow .sn:empty{display:none}.pfrow .sn span+span{margin-left:12px}
.pfrow{border-bottom:1px solid var(--oi-line)}
.pf1{display:flex;align-items:center;gap:12px;width:100%;height:60px;padding:0 16px;border:0;background:none;text-align:left;cursor:pointer}.pf1 .logo{width:24px;height:24px;flex:none;border-radius:50%}
.pf1 .l{flex:1;min-width:0;overflow:hidden}.pf1 .a,.pf1 .b{display:flex;align-items:center;gap:6px;white-space:nowrap}.pf1 .a{font-size:var(--oi-fs-phsm);line-height:20px}.pf1 .a b{font-size:var(--oi-fs-ph)}
.pf1 .b{gap:10px;margin-top:3px;line-height:17px;color:var(--oi-sub)}.pf1 .r{display:flex;flex-direction:column;gap:3px;text-align:right;line-height:17px}.pf1 .r [data-pnl]{font-size:var(--oi-fs-ph);line-height:20px}
.pf1 .by,.mk .by{overflow:hidden;text-overflow:ellipsis}.pf1 .by:empty,.mk .by:empty{display:none}
.pfscrim{position:fixed;inset:0;z-index:50;background:var(--oi-scrim)}.pfscrim.calm{background:none}
.pfrow.open>.pfd{position:fixed;z-index:51;left:0;right:0;bottom:0;display:flex;flex-direction:column;max-height:92vh;overflow-y:auto;padding:0 16px calc(16px + env(safe-area-inset-bottom,0px));
 border-top:1px solid var(--oi-line2);border-radius:var(--oi-r-xl) var(--oi-r-xl) 0 0;background:var(--oi-panel);box-shadow:var(--oi-shadow);font-size:var(--oi-fs-ph)}
.pfd::before{content:"";flex:none;width:36px;height:4px;margin:6px auto 2px;border-radius:2px;background:var(--oi-field)}.pfd h2,.pfw h3,.wz.pf h3{display:flex;align-items:center;gap:5px}.cvr{color:var(--oi-sub)}.pfd>.c:has(.lvs){height:auto;padding-top:4px;padding-bottom:4px}.lvs{display:flex;flex-direction:column;align-items:flex-end}.lvo{display:flex;align-items:center;gap:12px;min-height:36px}.pfw.fix :is(.pfield,.pgo,.plv,.plb){display:none!important}.pfd h2{flex:none;margin:0;font-size:var(--oi-fs-ph);font-weight:600;line-height:48px}
.pfd>.c{display:flex;flex:none;align-items:center;gap:12px;height:44px;border-bottom:1px solid var(--oi-line)}.pfd>.c::before{content:attr(data-l);margin-right:auto;color:var(--oi-sub)}
.pfd>.mk,.pfd>.cp,.pfd>.mn{display:none}.pfd>.sn{color:var(--oi-amber)}.pfd>.sn::before{content:none}.pfd>.sn span+span{margin-left:auto}
.pfd>.o1{order:1;font-size:18px;font-weight:600}.pfd>.o1::before{font-size:var(--oi-fs-ph);font-weight:500}.pfd>.o2{order:2}.pfd>.o3{order:3}.pfd>.o4{order:4}.pfd>.o5{order:5}.pfd>.o6{order:6}.pfd>.o7{order:7}
.hat{font-size:var(--oi-fs-phsm)}.pfpk{display:inline-flex;align-items:center;gap:8px;height:36px;padding:0 10px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-sm);background:none;font-size:var(--oi-fs-ph)!important;cursor:pointer}
.pfp .pfpk svg{width:14px;height:14px;color:var(--oi-sub)}.pfp .pfpk.set{padding:0 10px;border-color:var(--oi-amber);color:var(--oi-amber)}.pfpk.set svg{display:none}
.pfp .pfb{display:flex;flex:none;order:8;align-items:center;justify-content:center;height:44px;margin-top:12px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-md);background:none;color:var(--oi-text);
 font-size:var(--oi-fs-ph);font-weight:500;text-decoration:none;cursor:pointer}.pfp .pfb:disabled{color:var(--oi-dim);cursor:default}.pfp .pfb.cl{order:9;height:48px;margin-top:8px;border:0;background:var(--oi-chip);font-weight:600}
.pfp .pfb.op{order:10;margin-top:4px;border:0}.pfpt:not(.act) .pfb.op{margin-top:12px;border:1px solid var(--oi-line2)}
/* a gesture under way: its row says it, whatever hides its button */
.pfrow:has(.oiwait) .pf1 .r{position:relative}.pfrow:has(.oiwait) .pf1 .r>*{visibility:hidden}
.pfrow:has(.oiwait) .pf1 .r::after,.pfrow:has(.lgmn .oiwait,.pfb.oiwait) .lgm>summary::after{content:"";position:absolute;right:0;top:50%;width:14px;height:14px;margin-top:-9px;border:2px solid var(--oi-text);
 border-right-color:transparent;border-radius:50%;animation:oirot .8s linear infinite}
/* the orders, the last trades, the funding: the Trade journal's lines */
.pfht [data-in],[data-fd]:not(.on){display:none!important}
html:not([data-period]) .pfht [data-ph~=week],html[data-period=day] .pfht [data-ph~=day],html[data-period=week] .pfht [data-ph~=week],html[data-period=month] .pfht [data-ph~=month],html[data-period=allTime] .pfht [data-ph~=allTime]{display:grid!important}
.pfo8 .kd{color:var(--oi-sub)}.jnr.pfo8>.kd{display:none}.pfo8 .mk .kd{display:none}.pfo8>.sz{grid-area:1/4;text-align:right;font-size:var(--oi-fs-ph);line-height:20px}.pfo8>.va{display:block;grid-area:2/4;text-align:right;color:var(--oi-sub)}
.jnr.pfo8>.en{margin:0}.pfo8>.sa{grid-row:2;margin-left:10px;color:var(--oi-sub)}.jnr.pfo8>:is(.sl,.tg,.rk){display:none}
.pff>.sz{display:none}.jnr.pff>.net{color:var(--oi-text)}.jnsum.pff{display:flex;align-items:center;justify-content:space-between;height:44px}.jnsum.pff b{font-weight:600;font-size:var(--oi-fs-phsm)}
@media(max-width:899px){.pfp .jnh,.rkn{display:none!important}}
@media(min-width:900px){
 .page:has(>.pfp){padding:16px 12px 80px}.page:has(>.pfp)>.jnal{margin:-16px -12px 16px}
 .pfp{display:grid;grid-template-columns:minmax(0,1fr) 381px;column-gap:56px;font-size:var(--oi-fs-xs)}.pfp>*{grid-column:1/-1;min-width:0}.pfp button{font-size:var(--oi-fs-xs)}
 .pfh{flex-wrap:nowrap;margin-top:36px;padding:0 12px 0 20px}.pfseg{width:auto;margin-right:20px}.pfseg button{flex:none;height:26px}
 .pfv{width:auto;min-height:0;margin:0}.pfp .pbal,html[data-pfm=pnl] .pchg b{font-size:var(--oi-fs-xl)}.pchg{font-size:var(--oi-fs-xs)}
 .pfh .pper{margin:0 0 0 auto}.pflate{margin:0 12px 0 auto}.pflate+.pper{margin:0}.pfp .pper button{height:24px;padding:0 7px}.pfp .pper [aria-pressed=true]::before{inset:0}
 .pfp .pper button:hover:not([aria-pressed=true]){background:var(--oi-raise)!important;color:var(--oi-text)}
 .pfp>.pfc{grid-column:1;grid-row:2;height:296px;margin:28px 0 0 20px}
 .pfp>.pfside{display:block;grid-column:2;grid-row:2;margin-top:28px}.pfbr{grid-template-columns:minmax(0,1fr) 84px 84px;height:28px;padding:0 20px;font-size:var(--oi-fs-xs)}
 .pfbr.h{border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-xxs)}.pfsh{height:28px;margin:24px 0 0;padding:0 20px;border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-xs);font-weight:600;line-height:28px}
 .pfkv{height:28px;padding:0 20px;font-size:var(--oi-fs-xs)}.pfm{display:none}
 .posx{margin-top:64px}.posx>.otabs{gap:20px;height:36px;padding:0 20px}.posx>.otabs button{font-size:var(--oi-fs-xs)}
 .pfnone{grid-column:1/-1;min-height:40px;padding:0 20px}.pftag{font-size:var(--oi-fs-xxs)}.pfmore .co{display:inline}.pfmore .ph{display:none}
 .pfpt{display:grid;grid-template-columns:minmax(max-content,1.6fr) repeat(4,minmax(max-content,1fr)) minmax(max-content,1.7fr) repeat(3,minmax(max-content,1.1fr))}
 .pfpt.act{grid-template-columns:minmax(max-content,1.6fr) repeat(4,minmax(max-content,1fr)) minmax(max-content,1.7fr) repeat(3,minmax(max-content,1.1fr)) 44px}
 .pfth,.pfrow{display:grid;grid-template-columns:subgrid;grid-column:1/-1;align-items:center;height:28px;padding:0 20px;border-bottom:1px solid var(--oi-line);color:var(--oi-sub);font-size:var(--oi-fs-xxs);white-space:nowrap}
 .pfrow{height:auto;min-height:36px;color:var(--oi-text);font-size:var(--oi-fs-xs)}.act>:is(.pfth,.pfrow){padding-right:0}.pfrow:hover{background:var(--oi-raise)}
 .pfth .oii{width:16px;height:12px;margin:0 0 0 2px;vertical-align:-2px}
 .pfth>.c,.pfrow>.pfd>.c{display:block;height:auto;padding-left:16px;border:0;text-align:right;order:0;font-size:inherit;font-weight:500}.pfth>.c:first-child,.pfrow>.pfd>.mk{padding-left:0;text-align:left}
 .pfrow>.pfd,.pfrow.open>.pfd{display:contents}.pfd::before,.pfd>.c::before,.pfd h2,.pfd .ph,.pfd .hat,.pf1,.pfp .pfb,.pfrow>.pfd>.sn{display:none}
 .pfrow>.pfd>.mk{display:flex;align-items:center;gap:8px}.mk>a{display:inline-flex;align-items:center;gap:8px;color:inherit;text-decoration:none}.mk .logo{width:18px;height:18px;border-radius:50%}.mk .lv,.mk .by{color:var(--oi-sub)}
 .pfrow .cvr{margin-right:8px}.lvo{gap:0;min-height:32px}.pfrow .o1>span+span{margin-left:12px}.pfrow>.sn{grid-column:1/-1;margin:0;padding:0;height:28px;font-size:var(--oi-fs-xs);line-height:28px}
 .pfrow .pfpk{height:28px;font-size:var(--oi-fs-sm)!important;vertical-align:middle}.pfrow .pfpk:hover,.pfrow .lgm>summary:hover{background:var(--oi-hover)}
 .pfrow .pfpk.set{width:30px;padding:0;justify-content:center}.pfrow .pfpk.set svg{display:block;color:inherit}.pfrow .pfpk.set span{display:none}
 .pfrow>.pfd>.mn,.pfth>.mn{padding:0;text-align:center}.pfrow .lgm{display:inline-block;vertical-align:middle}.pfrow .lgm>summary{position:relative;display:flex;align-items:center;justify-content:center;width:28px;min-width:0;height:28px;min-height:0;border:0;color:var(--oi-sub)}
 .pfrow .lgm>summary svg{width:16px;height:16px;stroke-width:3}.pfrow .lgm[open]>summary{background:var(--oi-chip);color:var(--oi-text)}.pfrow .lgm:has(.oiwait)>summary svg{visibility:hidden}.pfrow .lgm>summary::after{right:7px!important}
 .lgmn:has(>button:not(.lgb)){gap:0;min-width:180px;padding:4px 0;border-radius:var(--oi-r-md);background:var(--oi-panel);box-shadow:var(--oi-shadow)}
 .pfrow .lgmn button{height:32px;padding:0 12px;border:0;background:none;color:var(--oi-text);text-align:left;cursor:pointer}.pfrow .lgmn button:hover:enabled{background:var(--oi-hover)}.pfrow .lgmn button:disabled{color:var(--oi-dim)}
 html:not([data-period]) .pfht [data-in~=week],html[data-period=day] .pfht [data-in~=day],html[data-period=week] .pfht [data-in~=week],html[data-period=month] .pfht [data-in~=month],html[data-period=allTime] .pfht [data-in~=allTime]{display:grid!important}
 .pfp .jnh{position:static}.pfht .jnl .oii{display:none}
 .pfp :is(.jnh,.jnr).pfo8{grid-template-columns:minmax(230px,2.6fr) repeat(7,1fr)}.pfp .jnr.pfo8>*{display:block;grid-area:auto;margin:0;font-size:inherit;line-height:inherit;color:var(--oi-text);text-align:right}
 .pfp .jnr.pfo8>.mk{display:flex;gap:8px}.pfo8 .mk .kd{display:inline}.pfo8 .en i{display:none}.pfp .jnr.pfo8>.sl{color:var(--oi-down)}.pfp .jnr.pfo8>.tg{color:var(--oi-up)}.pfp .jnr.pfo8>.sa{color:var(--oi-sub)}
 .pfp :is(.jnh,.jnr).pff{grid-template-columns:140px minmax(0,2.2fr) 1.7fr 1fr 1.1fr}.pfp .jnr.pff>*{color:var(--oi-text)}.pfp .jnr.pff>.dy{color:var(--oi-sub)}.pfp .jnr.pff>.sz{display:block}.pfp .jnr.pff .mk{gap:8px}.jnsum.pff{height:36px}.jnsum.pff b{font-size:inherit}
}
@media(min-width:900px) and (max-width:1199px){.pfp{grid-template-columns:minmax(0,1fr) 300px;column-gap:40px}.pfbr{grid-template-columns:minmax(0,1fr) 76px 76px}}
@media(min-width:900px) and (max-width:1023px){.pfp .n10{display:none!important}.pfp .pfpt{grid-template-columns:minmax(max-content,1.6fr) repeat(3,minmax(max-content,1fr)) minmax(max-content,1.4fr) repeat(2,minmax(max-content,1fr))}
 .pfp .pfpt.act{grid-template-columns:minmax(max-content,1.6fr) repeat(3,minmax(max-content,1fr)) minmax(max-content,1.4fr) repeat(2,minmax(max-content,1fr)) 40px}.pfp :is(.jnh,.jnr).pfo8{grid-template-columns:minmax(210px,2.6fr) repeat(6,1fr)}}
/* the price window, Reduce and Close, a dialog on a computer, a sheet on a phone */
.em.pm.pfw,.wz.pf .wzbox{position:fixed;inset:auto 0 0;z-index:60;box-sizing:border-box;width:auto;min-width:0;max-width:none;max-height:92vh;margin:0;padding:0 16px calc(12px + env(safe-area-inset-bottom,0px));overflow-y:auto;transform:none;
 border:1px solid var(--oi-line2);border-width:1px 0 0;border-radius:var(--oi-r-xl) var(--oi-r-xl) 0 0;background:var(--oi-panel);box-shadow:var(--oi-shadow);font:500 var(--oi-fs-ph) var(--oi-font);font-variant-numeric:tabular-nums;color:var(--oi-text)}
.pfw :is(i,s),.wz.pf i{font-style:normal}.pfw :is(.pos,.hat.pos),.wz.pf .pos{color:var(--oi-up)}.pfw :is(.neg,.hat.neg),.wz.pf .neg{color:var(--oi-down)}.pfw .na,.pfw s,.pfw s .hat{color:var(--oi-dim)!important}
.pfw::before,.wz.pf .wzbox::before{content:"";display:block;width:36px;height:4px;margin:8px auto 0;border-radius:2px;background:var(--oi-field)}.pfw .x,.wz.pf .wzh .x{display:none}.pfd:focus{outline:0}.pfw .pmtop{position:sticky;top:0;z-index:2;background:var(--oi-panel)}.pfw .pmh,.wz.pf .wzh{display:flex;align-items:center;justify-content:space-between;height:52px;margin:0;padding:0;border:0}
.pfw .pmh h3,.wz.pf .wzh h3{margin:0;font-size:var(--oi-fs-ph);font-weight:600}.pfw .pmh .x,.wz.pf .wzh .x{width:44px;height:44px;margin-right:-12px;padding:0;border:0;background:none;color:var(--oi-sub);font-size:20px;cursor:pointer}
.pwr,.wz.pf .wzc .hr{display:flex;align-items:center;gap:8px;height:52px;padding:0;border:0;border-bottom:1px solid var(--oi-line2);font-size:inherit}.pwr[hidden]{display:none}.pwr .k,.wz.pf .hr>span{margin-right:auto;color:var(--oi-sub)}.pwr .fg{display:flex;gap:8px}
.pfw .hat{font-size:var(--oi-fs-phsm)}.pfw .pfield{display:flex;flex:0 1 142px;align-items:center;justify-content:flex-end;box-sizing:border-box;min-width:96px;height:36px;padding:0 10px;border:1px solid var(--oi-text);border-radius:var(--oi-r-sm);overflow:hidden;cursor:text}.pwr>:not(.pfield){flex:none}
.pfw .pin{box-sizing:content-box;flex:1 1 auto;width:100%;min-width:0;height:34px;min-height:0;margin:0;padding:0;border:0;border-radius:0;background:none;color:var(--oi-text);font:500 var(--oi-fs-ph) var(--oi-font);text-align:right;outline:0}.pfield>i{display:none}.pfield.cur>i{display:inline}.pfield.cur .pin{flex:0 1 auto;width:var(--w)}
@supports(field-sizing:content){.pfield.cur .pin{width:auto;field-sizing:content}}
.pwsay{display:flex;align-items:center;min-height:52px;padding:4px 0 12px;box-sizing:border-box}.pwsay.for{align-items:flex-start;min-height:104px;padding-top:16px}.pfw .psay{margin:0;color:var(--oi-down);font-size:var(--oi-fs-phsm)}.pfw .psay:empty{display:none}.pfw .phold{display:flex;flex:1;align-items:center;justify-content:space-between;color:var(--oi-text);font-size:inherit}.pfw .phold[hidden]{display:none}
.pfw .pag{height:36px;padding:0 14px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-sm);background:none;color:var(--oi-text);font:500 var(--oi-fs-phsm) var(--oi-font);cursor:pointer}
.pfw .pmt{display:flex;flex-direction:column;gap:6px;margin:0}.pfw :is(.pgo,.pno,.prm){width:100%;height:44px;min-height:0;margin:0;padding:0;border:0;border-radius:var(--oi-r-md);background:none;color:var(--oi-text);font:500 var(--oi-fs-ph) var(--oi-font);cursor:pointer}
.pfw .pgo{height:48px;background:var(--oi-up);color:var(--oi-bg);font-weight:600}.pfw .pgo:disabled{background:var(--oi-chip);color:var(--oi-sub);opacity:1;cursor:default}.pfw .prm{display:block;text-decoration:none;color:var(--oi-sub);text-align:center}
.pfw .plv{display:flex;align-items:center;justify-content:space-between;width:100%;height:48px;margin-top:8px;padding:0;border:0;border-top:1px solid var(--oi-line);background:none;color:var(--oi-text);font:500 var(--oi-fs-ph) var(--oi-font);cursor:pointer}.pfw :is(.plv,.os) i{color:var(--oi-sub)}
.pfw .plb[hidden]{display:none}.pfw .seg.lvu,.wz.pf .seg{display:flex;gap:0;margin:0 0 4px;padding:2px;border:0;border-radius:var(--oi-r-sm);background:var(--oi-raise)}.pfw .seg.lvu button,.wz.pf .seg button{flex:1;height:36px;min-height:0;padding:0;border:0;border-radius:4px;background:none;color:var(--oi-sub);font:500 var(--oi-fs-ph) var(--oi-font);cursor:pointer}
.pfw .seg.lvu .on,.wz.pf .seg .on{background:var(--oi-chip);color:var(--oi-text)}.em.pm.pfw :is(.o,.os){display:flex;align-items:center;gap:10px;height:44px;margin:0;padding:0;border-top:1px solid var(--oi-line);border-radius:0;background:none!important;box-shadow:none!important;color:var(--oi-text);font-size:var(--oi-fs-md);white-space:nowrap;cursor:pointer}
.em.pm.pfw .o span{display:block;flex:1;min-width:0;overflow:hidden;color:inherit!important;text-overflow:ellipsis}.pfw .o.on span{font-weight:600}.em.pm.pfw .o b{margin:0;color:inherit;font-weight:500}.pfw .o .dz{flex:none;width:80px;color:var(--oi-sub);text-align:right}.pfw .o .hat{display:none}
.pfw .o.off,.pfw .o.off .dz{color:var(--oi-dim);cursor:default}.pfw .os i:last-child{margin-left:auto}.pfw .g{height:120px;margin:6px 0;padding:0}
.wz.pf .wzc{margin:0;padding:0}.wz.pf .wzc .hr{height:44px}.wz.pf .hr b{display:flex;gap:12px;font-weight:500;color:var(--oi-text)}.wz.pf .hr .sub{color:var(--oi-sub);font-size:inherit}.wz.pf .wzf{display:flex;flex-direction:row;gap:8px;margin:12px 0 0;padding:0;border:0}
.wz.pf .wzf button{flex:1;height:48px;min-height:0;margin:0;padding:0 12px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-sm);background:none;color:var(--oi-text);font:500 var(--oi-fs-ph) var(--oi-font);white-space:nowrap;cursor:pointer}.wz.pf .wzf :is(.go,.cl){border-color:var(--oi-text);background:var(--oi-text);color:var(--oi-bg)}
@media(min-width:900px){
 .em.pm.pfw{inset:9vh auto auto 50%;width:440px;max-height:calc(91vh - 24px);margin-left:-220px}.wz.pf .wzbox{inset:22vh auto auto 50%;width:400px;margin-left:-200px}.em.pm.pfw,.wz.pf .wzbox{padding:0 20px 12px;border-width:1px;border-radius:var(--oi-r-lg);font-size:var(--oi-fs-sm)}
 .pfw::before,.wz.pf .wzbox::before{display:none}.pfw .pmh .x,.wz.pf .wzh .x{display:block}.pwr{height:44px}.pfw .pmh h3,.wz.pf .wzh h3{font-size:var(--oi-fs-phsm)}.pfw .hat{font-size:var(--oi-fs-xs)}.pfw .pfield{flex-basis:118px;height:28px}.pfw .pin{height:26px;font-size:var(--oi-fs-sm)}.pwsay{min-height:40px;padding-bottom:8px}.pwsay.for{min-height:84px;padding-top:12px}.pfw .psay{font-size:inherit}.pfw .pag{height:28px;font-size:var(--oi-fs-xs)}
 .pfw .pgo{height:44px;font-size:var(--oi-fs-md)}.pfw :is(.pno,.prm){height:40px;font-size:inherit}.pfw .plv{height:44px;font-size:inherit}.pfw .seg.lvu button,.wz.pf .seg button{height:26px;font-size:var(--oi-fs-xs)}.em.pm.pfw :is(.o,.os){height:36px;font-size:inherit}.pfw .o:not(.off):hover{background:var(--oi-raise)!important}
 .em.pm.pfw .o b{flex:none;width:76px;text-align:right}.pfw .o .hat{display:block;flex:none;width:70px;text-align:right}.pfw .o .dz{width:68px}.wz.pf .wzc .hr{height:40px;font-size:var(--oi-fs-xs)}.wz.pf .wzf{justify-content:flex-end;margin:12px -20px -12px;padding:14px 20px;border-top:1px solid var(--oi-line)}
 .wz.pf .wzf button{flex:none;height:32px;padding:0 14px;font-size:var(--oi-fs-xs)}.wz.pf .seg button{height:32px;font-size:var(--oi-fs-sm)}
}
@media(prefers-reduced-motion:no-preference){@media(max-width:899px){.pfrow.open:not(.again)>.pfd{animation:oislide .12s ease-out}}}
""" + BLOCK_CSS + "</style>"

#: PORTFOLIO'S SCRIPT (framing 107). THE PERIOD AND THE CURVE SHOWN ARE THE ADDRESS'S (`per`, `curve`), written at each choice.
#: THE CURVE: the points the page was served, no read; an account that did not move, a grey line and its value, no scale.
#: A PHONE'S POSITION OPENS ITS OWN CELLS AS A SHEET, open again on its line drawn again (`oiPfRows`, `ui.LIVE_JS`), closed
#: by the window of a gesture. THE MINUTE'S REFRESH (`oiInPlace`): the new page in place under the same choices
PF_JS = r"""<script>(function(){var HT=document.documentElement,PER={"24h":"day","7d":"week","30d":"month",all:"allTime"},FUND=10,ALL={},SRC,OPEN=null,SC=null,
MON=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"],DAY=864e5;
function all(q,r){return [].slice.call((r||document).querySelectorAll(q));}
function usd(v,d){return (v<0?"−":"")+"$"+Math.abs(v).toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});}
function days(t0,t1,W,H,pw){var n=Math.max(1,Math.ceil((t1-t0)/DAY/(W>600?8:4))),s="",t,x,d;for(t=Math.ceil(t0/DAY)*DAY;t<t1;t+=n*DAY){x=(t-t0)/(t1-t0)*pw;d=new Date(t);
  if(x>14&&x<pw-14)s+='<text x="'+x.toFixed(1)+'" y="'+(H-9)+'" text-anchor="middle">'+d.getUTCDate()+" "+MON[d.getUTCMonth()]+"</text>";}return s;}
function tag(pw,y,v,c){return '<rect class="'+c+'" x="'+pw+'" y="'+(y-9)+'" width="64" height="18" rx="2"></rect><text class="tg" x="'+(pw+4)+'" y="'+(y+4)+'">'+usd(v,2)+"</text>";}
function curve(pts,W,H){var pw=W-64,ph=H-36,vs=pts.map(function(p){return p[1];}),lo=Math.min.apply(null,vs),hi=Math.max.apply(null,vs),t0=pts[0][0],t1=pts[pts.length-1][0],v1=vs[vs.length-1];
  if(t1<=t0){t0=t1-DAY;pts=[[t0,v1],[t1,v1]];}
  if(lo===hi){var m=Math.round(8+ph/2);return '<path class="flat" d="M0 '+(m+.5)+"H"+pw+'"></path>'+days(t0,t1,W,H,pw)+tag(pw,m,v1,"");}
  var pad=(hi-lo)*.08,c=v1>=vs[0]?"up":"down",raw,mag,step,s="",n,v,y,ly,line;lo-=pad;hi+=pad;
  function X(t){return (t-t0)/(t1-t0)*pw;}function Y(v){return 8+(hi-v)/(hi-lo)*ph;}
  //: EACH LINE'S PRICE FROM ITS RANK, its cents written when its step has some
  raw=(hi-lo)/4;mag=Math.pow(10,Math.floor(Math.log10(raw)));step=[1,2,2.5,5,10].map(function(k){return k*mag;}).filter(function(x){return x>=raw*.8&&Math.abs(x*100-Math.round(x*100))<1e-6;})[0]||10*mag;
  for(n=Math.ceil(lo/step);n*step<hi;n++){v=n*step;y=Math.round(Y(v))+.5;s+='<path class="gr" d="M0 '+y+"H"+pw+'"></path>';
    if(Math.abs(Y(v)-Y(v1))>18)s+='<text x="'+(pw+10)+'" y="'+(y+3.5)+'">'+usd(v,Math.abs(step-Math.round(step))>1e-6?2:0)+"</text>";}
  line=pts.map(function(p,i){return (i?"L":"M")+X(p[0]).toFixed(1)+" "+Y(p[1]).toFixed(1);}).join("");ly=Math.round(Y(v1));
  return '<defs><linearGradient id="oipfg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="var(--oi-'+c+')" stop-opacity=".16"></stop><stop offset="1" stop-color="var(--oi-'+c+')" stop-opacity="0"></stop></linearGradient></defs>'
    +s+'<path d="'+line+"L"+pw+" "+(8+ph)+"L0 "+(8+ph)+'Z" fill="url(#oipfg)" stroke="none"></path><path class="'+c+'" d="'+line+'"></path>'+days(t0,t1,W,H,pw)+tag(pw,ly,v1,c);}
function chart(){var e=document.querySelector(".pfc"),d=document.getElementById("oipfc"),W,H,p,k=HT.dataset.pfm==="pnl"?"pnl":"value";if(!e||!d)return;
  //: NOBODY SIGNED IN (`zero`): a line at zero over the period
  var z=Date.now(),n={day:1,week:7}[HT.dataset.period]||30;p=d.hasAttribute("data-zero")?[[z-n*DAY,0],[z,0]]:(JSON.parse(d.textContent)[HT.dataset.period]||{})[k]||[];W=e.clientWidth;H=e.clientHeight;e.setAttribute("aria-label",k==="pnl"?"P&L":"Account value");
  e.innerHTML=p.length&&W?'<svg width="'+W+'" height="'+H+'" aria-hidden="true">'+curve(p,W,H)+"</svg>":"";}
function fund(){var l=all('[data-fd~="'+HT.dataset.period+'"]'),b=document.querySelector("[data-fund]"),left=l.length-FUND;all("[data-fd].on").forEach(function(x){x.classList.remove("on");});
  l.slice(0,FUND).forEach(function(x){x.classList.add("on");});if(b){b.hidden=left<=0;b.textContent="Show "+Math.min(50,left)+" more";}}
function lists(){all("[data-all]").forEach(function(b){var on=!!ALL[b.dataset.all],s=b.closest("section");s.classList.toggle("all",on);b.setAttribute("aria-expanded",on);b.textContent=on?"Show 5":"Show all "+b.dataset.n;});}
function draw(){all(".pper [data-c]").forEach(function(b){b.setAttribute("aria-pressed",b.dataset.c===HT.dataset.period);});
  all("[data-pfm]",document.querySelector(".pfseg")||document).forEach(function(b){b.setAttribute("aria-pressed",b.dataset.pfm===(HT.dataset.pfm||"value"));});chart();fund();lists();}
function write(){var q=new URLSearchParams(location.search),k=Object.keys(PER).filter(function(x){return PER[x]===HT.dataset.period;})[0];
  if(k&&k!=="7d")q.set("per",k);else q.delete("per");if(HT.dataset.pfm==="pnl")q.set("curve","pnl");else q.delete("curve");q=q.toString();
  if(location.search!==(q?"?"+q:""))history.replaceState(history.state,"",location.pathname+(q?"?"+q:"")+location.hash);}
function sheet(L,again){OPEN=L.dataset.coin;L.classList.add("open");L.classList.toggle("again",!!again);hold();var d=L.querySelector(".pfd");d.setAttribute("role","dialog");d.setAttribute("aria-modal","true");d.setAttribute("aria-label",d.querySelector("h2").textContent);
  if(!SC){SC=document.createElement("div");SC.className="pfscrim";SC.setAttribute("data-still","");document.body.appendChild(SC);
    //: A TAP ON THE SHEET WHILE ITS GESTURES ARE HELD (`inert`) falls through to this: it closes nothing
    SC.oiAt=Date.now();SC.addEventListener("click",function(e){if(Date.now()-this.oiAt<350)return;var o=document.querySelector(".pfrow.open>.pfd");if(!o||e.clientY<o.getBoundingClientRect().top)shut(true);});}
  //: THE SHEET RISES UNDER THE PRESS THAT OPENED IT: its gestures take none before 350 ms
  if(!again){d.style.pointerEvents="none";setTimeout(function(){d.style.pointerEvents="";},350);}
  if(!again){d.tabIndex=-1;d.focus({preventScroll:true});}}
function shut(back){var L=document.querySelector(".pfrow.open");OPEN=null;if(SC){SC.remove();SC=null;}if(!L)return;L.classList.remove("open","again");hold();
  var d=L.querySelector(".pfd"),b=L.querySelector(".pf1");["role","aria-modal","aria-label","tabindex"].forEach(function(k){d.removeAttribute(k);});if(back&&b)b.focus({preventScroll:true});}
//: A WINDOW GONE UNDER THE FINGER: what lay under it (the bottom bar, a row) takes no second press of it before 450 ms
window.oiPfCalm=function(){var c=document.createElement("div");c.className="pfscrim calm";document.body.appendChild(c);setTimeout(function(){c.remove();},450);};
//: WHILE A GESTURE IS UNDER WAY, A SHEET IS STILL READ: only its orders are held, given back at the gesture's end (one the
//: server drew disabled, or the one pressed, is not this one's to give back)
function hold(){var on=HT.hasAttribute("data-oi-gesture");all(".pfd [data-lg]").forEach(function(b){
  if(on&&b.closest(".pfrow.open")){if(!b.disabled){b.disabled=true;b.setAttribute("data-held","");}}else if(b.hasAttribute("data-held")){b.disabled=false;b.removeAttribute("data-held");}});}
new MutationObserver(hold).observe(HT,{attributes:true,attributeFilter:["data-oi-gesture"]});
//: THE LINES DRAWN AGAIN (`pfTab`): the open one open again, its focus kept; gone, its sheet with it
window.oiPfRows=function(){hold();if(OPEN===null)return;var L=all(".pfrow[data-coin]").filter(function(x){return x.dataset.coin===OPEN;})[0];if(L)sheet(L,true);else{shut();oiPfCalm();}};
document.addEventListener("click",function(e){var t=e.target.closest&&e.target.closest("[data-pfm],.pper [data-c],[data-fund],[data-all],.pf1");if(!t||!t.closest(".pfp"))return;
  if(t.classList.contains("pf1")){if(innerWidth<900)sheet(t.closest(".pfrow"));return;}
  if("fund" in t.dataset)FUND+=50;else if(t.dataset.all){ALL[t.dataset.all]=!ALL[t.dataset.all];}
  else{if(t.dataset.pfm){if(t.dataset.pfm==="pnl")HT.dataset.pfm="pnl";else delete HT.dataset.pfm;}else{HT.dataset.period=t.dataset.c;FUND=10;}write();}
  draw();});
//: A GESTURE'S WINDOW TAKES THE SHEET'S PLACE, once its own click is handled (`ui.SIGNED_JS`) — a press that opened none
//: (its line not read, a gesture under way) leaves the sheet
document.addEventListener("click",function(e){if(e.target.closest&&e.target.closest(".pfrow.open [data-lg]:not([disabled])"))
  setTimeout(function(){if(document.querySelector(".pfw,.wz.pf"))shut();},0);},true);
document.addEventListener("keydown",function(e){if(OPEN===null)return;if(e.key==="Escape")return shut(true);if(e.key!=="Tab")return;
  var d=document.querySelector(".pfrow.open>.pfd"),l=d?all("button,a[href]",d).filter(function(x){return !x.disabled&&x.offsetParent;}):[],a=l[0],z=l[l.length-1],on=document.activeElement;if(!a)return;
  if(e.shiftKey?on===a||on===d:on===z){e.preventDefault();(e.shiftKey?z:a).focus();}});
//: THE PRICE AS IT STREAMS (`ui.LIVE_JS`), else the one the line was read at
var MID={},MAT={},LATE=20000;document.addEventListener("oi-mid",function(e){for(var c in e.detail.mids)MAT[e.detail.net+c]=Date.now();Object.assign(MID[e.detail.net]=MID[e.detail.net]||{},e.detail.mids);if(SK)SK();});
setInterval(function(){if(SK)SK();},5000);
//: THE PRICE WINDOW'S DRAWING (`price_window`, `skin`): the position's prices, what the price typed gives it beside what its
//: stop or its target gives now, how far it lies from the mark, the RR; a price on the wrong side of the mark or past the
//: liquidation price says so at a place kept for it: a word, never a lock — the server judges what is sent. Every word sent, every wait and every hold are the window's
var SK=null;
window.oiPfSkin=function(L,lg,cx){var W=window.oiPriceWindow,k=/stop$/.test(lg)?"stop":"target",sh=L.dataset.dir==="short",has=L.dataset[k]||"",E=W.esc,
    N={stop:["Stop","Set stop","Move stop"],target:["Target","Set Target","Move Target"]}[k],below=(k==="stop")!==sh,liq=+L.dataset.liq||0,
    other=L.dataset[k==="stop"?"target":"stop"],size=Math.abs(+L.dataset.size),cov=L.dataset[k==="stop"?"coverStop":"coverTarget"],part=has&&+cov||0,nm=L.dataset.coin.split(":").pop(),
    //: AN ORDER THE RELAY WOULD NOT MOVE (`data-fix`, `account_bar.levels`): read, removed, never moved from here
    fix=(" "+(L.dataset.fix||"")+" ").indexOf(" "+k+" ")>=0;
  //: THE MARK IS THE LAST KNOWN, the stream's or the one its line carries as last read, WITH ITS OWN AGE: the line read
  //: again without one, or gone, leaves the mark of the opening as old as it is; past LATE ms, it says so
  function read(){var pp=document.querySelector('.posx>[data-ptab="pos"]');return pp&&pp.oiAt||0;}
  var T0=read();
  function known(){var n=all(".posx .pfrow[data-mark]").filter(function(x){return x.dataset.coin===L.dataset.coin;})[0],c=L.dataset.net+L.dataset.coin,at=MAT[c]||0,
      r=n?{m:+n.dataset.mark,t:read()}:{m:+L.dataset.mark||0,t:T0};return at>=r.t&&+(MID[L.dataset.net]||{})[L.dataset.coin]?{m:+MID[L.dataset.net][L.dataset.coin],t:at}:r;}
  function late(){return Date.now()-known().t>LATE;}
  function num(x){return x.toLocaleString("en-US",{maximumFractionDigits:8});}
  function mark(){return known().m||null;}
  //: WHAT ITS ORDER GIVES, for the size it covers
  function hat(v){if(cov==="N/A")return '<i class="hat na">N/A</i>';var x=cx.pnl(+v,k);if(x!==null&&part)x*=part/size;return x===null?"":'<i class="hat '+(x>0?"pos":x<0?"neg":"")+'">'+E(W.money(x))+"</i>";}
  function rr(v){return k==="stop"?W.rr(L.dataset.entry,v,other):W.rr(L.dataset.entry,other,v);}
  function line(n,b,c){return '<div class="pwr '+(c||"")+'"><span class="k">'+n+"</span>"+b+"</div>";}
  //: BEHIND IT, THE PAGE DIMMED AND OUT OF REACH: a press there closes the window (`price_window`, `outside`), nothing else
  var dim=document.createElement("div");dim.className="pfscrim";cx.closed=function(){dim.remove();oiPfCalm();};
  return {cls:"pfw"+(fix?" fix":""),unit:"1d",
    html:function(o){document.body.appendChild(dim);return '<div class="pmtop"><div class="pmh"><h3>'+L.querySelector("h2").innerHTML+'</h3><button type="button" class="x" aria-label="Close">×</button></div></div>'
      +line("Entry","<span>"+E(W.price(L.dataset.entry))+"</span>")+line("Mark",'<span class="na lt"></span><span class="mkp"></span>')
      +(part?line("Size","<span>"+num(part)+" of "+num(size)+" "+E(nm)+"</span>"):"")
      +line(N[0],'<span class="fg"></span><label class="pfield"><i>$</i><input class="pin" inputmode="decimal" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="done" placeholder="Price" aria-label="'+N[0]+' price"></label>'+(fix?"<span>"+E(W.price(has))+"</span>":""),"lv")
      +line("From mark",'<i class="tz"></i>')+(other?line("RR",'<span class="fg rr"></span>',"rw"):"")
      +'<div class="pwsay"><div class="psay" aria-live="polite"></div><div class="phold" role="status" hidden><span></span><button type="button" class="pag" hidden>Check again</button></div></div>'
      +'<div class="pmt"><button type="button" class="pgo">'+N[has?2:1]+'</button><button type="button" class="pno">'+(has?"Keep "+E(W.price(has)):"Cancel")+"</button></div>"
      +(cx.remove?'<button type="button" class="prm">'+E(cx.remove.word)+"</button>":"")
      +'<button type="button" class="plv" aria-expanded="false"><span>Levels</span><i>Show</i></button><div class="plb" hidden>'+o.chips+'<div class="lvl"></div></div>';},
    tag:function(o){var me=o.win,m=mark(),v=+o.v,same=!!has&&!me.oiDraft(),bad=!o.ok||same?"":m&&(below?v>=m:v<=m)?N[0]+(below?" above":" under")+" the mark"
        :k==="stop"&&liq&&(sh?v>=liq:v<=liq)?"Stop past the liq. price":"",on=o.ok&&!same,a=has&&rr(has),b=o.ok&&!same?rr(o.v):a,r=me.querySelector(".rr");
      me.querySelector(".mkp").textContent=m?W.price(m):"N/A";me.querySelector(".lt").textContent=m&&late()?"Data delayed":"";me.querySelector(".psay").textContent=o.held?"":bad;
      me.querySelector(".lv .fg").innerHTML=(has?(on?"<s>"+hat(has)+"</s> ":hat(has)):"")+(on?hat(v):"");
      me.querySelector(".tz").textContent=o.ok&&m?W.pct(v,m):"";
      if(r)r.innerHTML=!has&&!on?"":(on&&a&&a!==b?"<s>"+a+"</s> ":"")+(b||'<span class="na">N/A</span>');
      //: THE FIELD'S $ IS DRAWN, never part of what is typed nor sent; A PRICE REFUSED HAS NO RR: its word in that row's place, nothing moves
      var i=me.querySelector(".pin"),f=i.value,w=me.querySelector(".rw"),no=!!bad&&!o.held&&!!w;i.style.setProperty("--w",Math.max(1,f.length-(f.match(/[.,]/g)||[]).length*.6)+"ch");
      me.querySelector(".pfield").classList.toggle("cur",!!f&&f.trim().charAt(0)!=="$");if(w)w.hidden=no;me.querySelector(".pwsay").classList.toggle("for",no);
      me.querySelector(".pgo").disabled=!on||o.held;SK=function(){if(me.isConnected)me.oiTag();else SK=null;};},
    rows:function(st,o){var m=mark(),why=(st.j.unknown||{})["*"],s=why?'<div class="o off"><span>'+E(why)+"</span></div>":"",whys=[];
      function far(x){return k==="stop"&&liq&&(sh?+x.o.price>=liq:+x.o.price<=liq);}
      function row(x){return '<div class="o lv'+(x.o.why?" off":"")+(o.chosen(x)?" on":"")+'" role="option" data-i="'+st.rows.indexOf(x)+'"><span>'+E(x.names.join(", "))+"</span>"
        +(x.o.why?"":hat(x.o.price))+"<b>"+E(W.price(x.o.price))+'</b><i class="dz">'+(m?E(W.pct(x.o.price,m)):"")+"</i></div>";}
      //: NO STOP PAST THE LIQUIDATION PRICE IS PROPOSED
      o.ok.filter(function(x){return !far(x);}).forEach(function(x){s+=row(x);});var off=o.off.filter(function(x){return !far(x);});
      off.forEach(function(x){if(whys.indexOf(x.o.why)<0)whys.push(x.o.why);});
      whys.forEach(function(w){var l=off.filter(function(x){return x.o.why===w;}),open=!!st.folds[w];
        s+='<div class="os" data-why="'+E(w)+'"><span>'+E(w.charAt(0).toUpperCase()+w.slice(1))+"</span><i>"+l.length+"</i><i>"+(open?"Hide":"Show")+"</i></div>"+(open?l.map(row).join(""):"");});
      return s;}};};
var RZ=null;addEventListener("resize",function(){if(innerWidth>=900&&OPEN!==null)shut();cancelAnimationFrame(RZ);RZ=requestAnimationFrame(chart);});
function plain(p){return p.innerHTML.replace(/ data-now="\d*"/g,"");}
function code(p){return all("script:not([type]),style",p).map(function(x){return x.textContent;}).join();}
//: ANOTHER ACCOUNT'S PAGE (a session changed in another tab) IS NEVER DRAWN IN PLACE: the page reloads whole
function owner(d){var t=d.getElementById("oiacct"),o=t&&t.content&&t.content.querySelector("[data-copy]");return o?o.getAttribute("data-copy").toLowerCase():"";}
window.oiInPlace=function(n){var page=document.querySelector(".page"),t=plain(n);if(owner(n.ownerDocument)!==owner(document)||!n.querySelector(".pfp")||code(n)!==code(page))return false;
  if(t!==SRC){SRC=t;page.innerHTML=n.innerHTML;draw();}return true;};
var Q=new URLSearchParams(location.search);SRC=plain(document.querySelector(".page"));HT.dataset.period=Object.prototype.hasOwnProperty.call(PER,Q.get("per"))?PER[Q.get("per")]:"week";
if(Q.get("curve")==="pnl")HT.dataset.pfm="pnl";draw();
})();</script>"""


# -- Balances (framing 61, « Où est l'argent ») ----------------------------------------------------------------------
def balances_list(rows, mode=None) -> str:
    """WHERE THE MONEY IS: each platform's free margin and value, a line each; not read, « N/A »; a platform without a
    margin of its own says none available, `mode` the account's; loading without a book."""
    out = ('<div class="pfbr h"><h2>Balances</h2><span>Available</span><span>Value</span></div>')
    if rows is None:
        return out + f'<div class="pfbr"><span>{ui.skeleton("i")}</span>{ui.skeleton("b")}{ui.skeleton("b")}</div>' * 2
    from openinterests.execution import margin
    na = '<b class="na">N/A</b>'
    for label, value, free in rows:
        #: SPOT HAS NO MARGIN OF ITS OWN, but a unified account's one balance — and a mode not read says neither
        own = label.endswith(" perps") or label == "Spot USDC" and (mode == margin.UNIFIED or mode not in margin.SERVED_MODES)
        avail = f"<b>{ui.h(_usd(free))}</b>" if free is not None else na if own else "<b></b>"
        out += (f'<div class="pfbr"><span>{ui.h(label)}</span>{avail}'
                f'{na if value is None else f"<b>{ui.h(_usd(value))}</b>"}</div>')
    return out


def phone_rows(rows) -> str:
    """A PHONE'S TWO ROWS UNDER THE TABLE: Balances, what is free to trade, and Stats, each its sheet."""
    free = free_to_trade(rows)
    fig = ui.skeleton("b") if rows is None else '<b class="na">N/A</b>' if free is None else f"<b>{ui.h(_usd(free))}</b>"
    go = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 7l5 5-5 5"></path></svg>'
    return (f'<div class="pfm"><button type="button" class="pbrow" data-sheet="oibals"><span>Balances</span><i>Available</i>{fig}{go}</button>'
            f'<button type="button" class="pbrow" data-sheet="oistats"><span>Stats</span>{go}</button></div>')


# -- Trade history and Funding, the table's last two tabs (framing 107) ---------------------------------------------------
#: A PERIOD'S START, its chip's (`PERIODS`): 24 hours, 7 days, 30 days, all
SPANS = (("day", 86_400_000), ("week", 7 * 86_400_000), ("month", 30 * 86_400_000), ("allTime", None))
#: THE FUNDING ROWS SENT, the newest; each period's total counts them all
FUNDING_ROWS = 200
#: THE TRADES LISTED, a period's newest: a computer's, a phone's; the Trade journal has them all
HISTORY_ROWS, HISTORY_PHONE = 8, 5


def _periods(ms: int, now_ms: int) -> str:
    """The periods an instant is in, `data-in`'s words: « week month allTime »."""
    return " ".join(p for p, span in SPANS if span is None or ms >= now_ms - span)


def history_tabs(numbers=()) -> tuple:
    """Trade history and Funding `(key, label, html)`, each period's total first; unread, loading — never « none »."""
    return (("hist", "Trade history", trade_table(_s("TRADES"), numbers, _s("NOW_MS"))),
            ("fund", "Funding", funding_table(_s("FUNDING"), _s("NOW_MS"))))


def _heads(names, cls="") -> str:
    return (f'<div class="jnh{cls}" role="row">' + "".join(f'<span role="columnheader" class="{c}">{n}</span>' for n, c in names) + "</div>")


def trade_table(trades, numbers, now_ms) -> str:
    """THE PERIOD'S LAST TRADES CLOSED, the Trade journal's rows and total (`journal_row`), then the way to them all. `data-in`,
    `data-ph`: the periods a computer and a phone list it in; a trade in no list is not sent."""
    strategies = any(origin_of(t, numbers) for t in trades or ())
    head = _heads([(n + {"net": ui.info(f"Net\n{NET_TIP}."), "r": ui.info(R_TIP)}.get(k, ""), c) for k, n, c in COLUMNS
                   if strategies or n != "Strategy"])
    wide = " jnw" if strategies else ""
    if trades is None or now_ms is None:
        row = "".join(f'<span role="cell" class="{c}"><b class="oi-sk"></b></span>' for _k, n, c in COLUMNS if n != "Strategy")
        return f'<div class="pfht"><div class="jnt">{head}<div class="jnr" role="row" aria-busy="true">{row}</div></div></div>'
    if not trades:
        return f'<div class="pfht"><div class="jnt">{head}</div><div class="jnone">No trades yet</div></div>'
    rows = sorted(trades, key=lambda t: -int(t["closed_ms"]))
    sums, foot, wide_in, phone_in = "", "", {}, {}
    for _chip, p, word in PERIODS:
        mine = [(i, t) for i, t in enumerate(rows) if p in _periods(int(t["closed_ms"]), now_ms).split()]
        for listed, n in ((wide_in, HISTORY_ROWS), (phone_in, HISTORY_PHONE)):
            for i, _t in mine[:n]:
                listed.setdefault(i, []).append(p)
        if not mine:
            sums += f'<div data-per="{p}"><div class="jnone">No trades</div></div>'
            continue
        sums += f'<div data-per="{p}">{_trades_sum([t for _i, t in mine], numbers)}</div>'
        say = lambda n: f"All {len(mine)} trades" if len(mine) > n else "Trade journal"        # noqa: E731
        foot += (f'<div data-per="{p}"><a class="pfmore" href="{HREFS["Trade journal"][1:]}{f"?per={word}" if word else ""}">'
                 f'<span class="co">{say(HISTORY_ROWS)}</span><span class="ph">{say(HISTORY_PHONE)}</span></a></div>')
    body = "".join(journal_row(rows[i], numbers, strategies=strategies).replace(
        ' role="row"', f' role="row" data-in="{" ".join(wide_in[i])}" data-ph="{" ".join(phone_in.get(i, ()))}"', 1) for i in sorted(wide_in))
    return (f'<div class="pfht{wide}"><div class="jnt" role="table" aria-label="Trade history">{head}{sums}{body}</div>{foot}</div>')


def _trades_sum(ts, numbers) -> str:
    """THE PERIOD'S TOTAL, as the journal's: THE SUM OF THE EXACT NETS, ROUNDED ONCE (Testnet, 2026-11-10: the rounded nets
    summed said −$26.22 where Stats said −$26.21); a win is a net shown above zero; a net or a fee not read, its total
    « N/A »; an R not known, left out and its count said."""
    nets, fees = [t.get("net") for t in ts], [t.get("fees") for t in ts]
    rs = [D(str(r)) for r in (r_of(t, numbers) for t in ts) if r is not None]
    n = len(ts)

    def fig(cls, xs, fn, toned=True):
        if any(x is None for x in xs):
            return NOT_READ.format(cls)
        x = sum((D(str(v)) for v in xs), D(0))
        return f'<span role="cell" class="{f"{cls} {_tone(x.quantize(D("0.01"))) if toned else ""}".strip()}">{ui.h(fn(x))}</span>'
    wins = sum(1 for x in nets if x is not None and D(str(x)).quantize(D("0.01")) > 0)
    said = ("" if any(x is None for x in nets) else f'<i>{wins} win{"" if wins == 1 else "s"}</i> ') + (
        f"<i>{len(rs)} with stop</i>{ui.info(R_TIP)}" if rs else "")
    return (f'<div class="jnsum" role="row"><span role="cell" class="jnl"><b>{n:,} trade{"" if n == 1 else "s"}</b> <span class="jnls">{said}</span></span>'
            + fig("fe", fees, _usd, False) + fig("net", nets, lambda x: _usd(x, sign=True))
            + (fig("rr", rs, _r_text) if rs else '<span role="cell" class="rr"></span>') + "</div>")


def _pay(x) -> str:
    """A funding payment, signed: « −$0.0042 » under a dollar, as Hyperliquid's history, « +$1.15 » above."""
    q = D(str(x))
    body = f"${abs(q):,.4f}" if abs(q) < 1 else f"${abs(q):,.2f}"
    return ("+" if q > 0 else "−" if q < 0 else "") + body


def funding_table(rows, now_ms) -> str:
    """EACH FUNDING PAYMENT (`userFunding`), newest first: Time, Market, Position, Rate, Payment; the period's count and sum
    first, every payment counted, the newest `FUNDING_ROWS` sent, ten shown until more are asked (`PF_JS`)."""
    head = _heads((("Time", "dy"), ("Market", "mk"), ("Position", ""), ("Rate", ""), ("Payment", "")), " pff")
    if rows is None or now_ms is None:
        cells = "".join(f'<span role="cell" class="{c}"><b class="oi-sk"></b></span>' for c in ("dy", "mk", "sz", "rr", "net"))
        return f'<div class="jnt">{head}<div class="jnr pff on" role="row" aria-busy="true">{cells}</div></div>'
    xs = sorted(((int(r["time"]), r["delta"]) for r in rows), key=lambda x: -x[0])
    sums = out = ""
    for _chip, p, _w in PERIODS:
        mine = [D(str(d["usdc"])) for t, d in xs if p in _periods(t, now_ms).split()]
        sums += f'<div data-per="{p}">' + (
            f'<div class="jnsum pff" role="row"><b>{len(mine):,} payment{"" if len(mine) == 1 else "s"}</b>'
            f'<b class="net">{ui.h(_usd(sum(mine, D(0)), sign=True))}</b></div>' if mine else '<div class="jnone">No funding</div>') + "</div>"
    for t, d in xs[:FUNDING_ROWS]:
        szi, rate = D(str(d.get("szi") or 0)), d.get("fundingRate")
        dex = f' <span class="dex">{ui.h(d["coin"].split(":")[0])}</span>' if ":" in d["coin"] else ""
        out += (f'<div class="jnr pff" role="row" data-fd="{_periods(t, now_ms)}"><span role="cell" class="dy">{_day(t)} {ui.h(ui.paris(t))}</span>'
                f'<span role="cell" class="mk">{ui.logo(d["coin"])}<span class="jnk">{ui.h(ui.short(d["coin"]))}</span>{dex}'
                f'<span class="{"neg" if szi < 0 else "pos"}">{"Short" if szi < 0 else "Long"}</span></span>'
                f'<span role="cell" class="sz">{ui.h(_qty(abs(szi)))}</span>'
                + (f'<span role="cell" class="rr">{"−" if D(str(rate)) < 0 else ""}{abs(D(str(rate)) * 100):.4f}%</span>' if rate is not None
                   else NOT_READ.format("rr"))
                + f'<span role="cell" class="net">{ui.h(_pay(d["usdc"]))}</span></div>')
    return (f'<div class="jnt" role="table" aria-label="Funding">{head}{sums}{out}</div>'
            '<button type="button" class="pfmore" data-fund hidden></button>')


# -- a session's account's Portfolio and Journal: their records (Testnet switch, lot P2; `pages.account_page`) -----
def history_owner(root) -> "str | None":
    """THE ACCOUNT THE TRADER'S FILES ARE ABOUT, its state's (`pages.trader_account`), lower-cased: the one account whose
    Portfolio and Journal carry the trader's records (Testnet switch §3, point 5: « lus par P2 pour l'historique de son
    adresse ») — Vincent's, before and after his switch; never another."""
    from .pages import trader_account
    got = trader_account(root)
    return got.lower() if isinstance(got, str) and got else None


def kept_numbers(root, coin=None) -> list:
    """THE TRADER'S CLOSED TRADES, `(coin, last exit fill ms, number, origin, initial risk)`, as the minute's render wrote
    them (`trades.NETS_FILE`) — `coin`'s only when given. Unread: none, never a guess."""
    import json
    from pathlib import Path
    from .trades import NETS_FILE
    try:
        nets = json.loads((Path(root) / NETS_FILE).read_text())
    except (OSError, ValueError):
        nets = {}
    return [(n["coin"], int(n["exit_ms"]), int(n["number"]), n.get("origin"),
             D(n["risk_usd"]) if n.get("risk_usd") is not None else None)
            for n in nets.values()
            if (coin is None or n.get("coin") == coin) and n.get("exit_ms") is not None and n.get("number") is not None]


def signed_trades(root, address, net) -> dict:
    """The account's signed trades as its journal keeps them (`orders.journal.trades`); no account, none; unreadable,
    none — said, their R « — », never a figure."""
    from openinterests.orders import journal
    if not address:
        return {}
    try:
        return journal.trades(root, address, net)
    except (OSError, ValueError):
        import logging
        logging.getLogger(__name__).exception("journal unread for %s", str(address)[:10])
        return {}


def signed_numbers(signed: dict) -> list:
    """A SIGNED ACCOUNT'S TRADES THE JOURNAL RECONCILED (lot L8, `orders.journal.trades`), as `kept_numbers` says the
    trader's: no number, no origin (its record keeps none), its R its recorded risk's — one still to reconcile, none."""
    from openinterests.orders import journal
    return [(t["coin"], int(t["exit_ms"]), None, None, D(str(t["risk"])) if t.get("risk") else None)
            for t in signed.values() if t.get("status") == journal.RECONCILED and t.get("exit_ms") is not None]


def signed_book(root, address, net, book) -> tuple:
    """`(positions, orders)` OF A SIGNED ACCOUNT for `trades.positions_body`: each entry our relay placed and still keeps
    (`orders.state`) — its position as Hyperliquid holds it, the app's, never « Not managed »; its limit resting (the
    book's `entries`, by the cloid its entry recorded), « On the book », or « Partly filled » beside its position; then every
    other order resting there, « Not managed ». A DEX the book did not read: its position loading, never none."""
    from openinterests.orders import state
    from openinterests.orders import prepared
    entries, live = state.State(root, address, net).journaled()
    held, orders, ours = [], [], set()
    for rec in sorted((entries[k] for k in live), key=lambda r: int(r["at"])):
        coin = rec["coin"]
        dex = ((book or {}).get("dexes") or {}).get(coin.split(":")[0] if ":" in coin else "", {})
        pos = ((book or {}).get("positions") or {}).get(coin)
        f = {"instrument": coin, "direction": "long" if rec["long"] else "short", "origin": "manual",
             "href": ui.asset_href(coin), "status": "active", "initial_stop": rec["stop"],
             #: NO TARGET, NONE (framing 74, lot 4A): never a price `None` read as one
             "target": {"price": rec["target"]} if rec.get("target") else None, "limit_order": bool(rec.get("gtc")),
             "execution": {"state": "declared", "declared": {"at": int(rec["at"])}}}
        if (pos is not None and pos["size"]) or not dex.get("positions"):
            held.append(f)
        rest = next((o for o in (book or {}).get("entries") or () if rec.get("gtc")
                     and o.get("cloid") == (rec.get("cloids") or {}).get("entry")), None)
        if rest is not None:
            ours.add(id(rest))
            qty = D(str(rec["qty"]))
            orders.append({"fiche": f, "qty": qty, "filled": qty - D(str(rest["sz"])), "px": D(str(rest["limitPx"])),
                           "state": prepared.PARTLY if pos is not None and pos["size"] else prepared.RESTING})
    #: EVERY OTHER ORDER HYPERLIQUID STATES FOR THE ACCOUNT (Vincent, 2026-11-19: « y compris ceux passés sur
    #: Hyperliquid »): « Not managed », oldest first — a protection (reduce-only) stays its position's Stop · Target
    orders += [{"elsewhere": o, "state": prepared.RESTING}
               for o in sorted((book or {}).get("entries") or (), key=lambda o: int(o.get("timestamp") or 0))
               if id(o) not in ours]
    if book is not None and any(not d.get("read") for d in book["dexes"].values()):
        #: AN ORDERS' READ FAILED (Codex adversarial reviews of f647c6a1 and 7ae23e3c): the account's orders unknown,
        #: with a record of ours or without — loading, never « No open order »
        orders.append({"state": None})
    return held, orders


def entries_state(trading, address) -> "dict | None":
    """« NEW ORDERS PAUSED » FOR A SIGNED ACCOUNT (mandate §6.6): its own entries paused — a position no stop protects,
    read now (`orders.relay.Trading.paused`) — or unknown (unread; no signed trading here); never the trader's state. An
    account whose trading is not enabled has nothing paused: « Enable trading » is its asset page's word."""
    if trading is None:
        return None
    from openinterests.orders.revision import stop_optional
    if stop_optional():
        #: UNDER R8, WHICH HAS NO PAUSE: unread, not open — its cause the account unread, never « New orders paused »
        #: (adversarial review of R8's final text, finding 2)
        try:
            return {"open": True} if not trading.enabled(address) or not trading.paused(address) else None
        except Exception:                               # noqa: BLE001 — unread is never « not paused »
            return {"open": False, "unread": True}
    try:
        return {"open": True} if not trading.enabled(address) or not trading.paused(address) else None
    except Exception:                                   # noqa: BLE001 — unread is never « not paused »
        return None
