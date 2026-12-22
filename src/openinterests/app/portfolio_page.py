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
        rows, when = balances(book, _s("SPOT")), read_at(book, _s("SPOT"))
        latest = max((x for x in ((book or {}).get("now_ms"), (_s("SPOT") or {}).get("at_ms")) if x is not None), default=None)
        #: WHERE THE MONEY IS (framing 61): a desktop's card beside the positions; a phone's one folded row UNDER them
        #: (Vincent, 2026-11-13: « je préférerais voir les positions »), its platforms in a sheet
        #: « YOUR TRADES » AFTER POSITIONS, ON A PHONE AFTER BALANCES (history report S3, HR-REQ-109): after the phone's
        #: Balances row, which a desktop hides
        return (f'{OWN_CSS}{nav("Portfolio")}<div class="pfo pgrid"><div class="pmain">{_s("HEAD")}{body}{balances_row(rows)}'
                f'{_s("YOURS")}</div>'
                f'{side_cards(numbers, rows, when, latest)}</div>'
                + ui.sheet("oistats", "", _s("STATS")) + ui.sheet("oibals", "Balances", balances_list(rows, when, latest)))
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
#: A READ OLDER THAN THIS IS NOT NOW'S (§1.2): every figure loads, blurred — never a former value that looks current
STALE_MS = 3 * 60_000
#: THE PERIODS (§1.2): their chip, Hyperliquid's period, the word after the change
PERIODS = (("24H", "day", "24h"), ("7D", "week", "7d"), ("30D", "month", "30d"), ("ALL", "allTime", "all"))
#: THE MENU OF PORTFOLIO, A PHONE'S (§1.1): ⋯ on the value's line; Stats is a sheet of this page (lot B)
MENU = (("Risk", "portfolio/risk/"), ("Stats", "#oistats"), ("Trade journal", "portfolio/journal/"))
#: SET MY RISK'S FIRST QUESTION (§1.5, lot C)
SET_MY_RISK = "portfolio/risk/set/"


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


def _r8() -> bool:
    from openinterests.orders.revision import stop_optional
    return stop_optional()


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
    #: UNDER R8, WHICH HAS NO PAUSE, AN UNREAD HISTORY IS NO PAUSE EITHER (the second adversarial pass on R8's
    #: correction 2) — the trader's own state unread still is (`paused`)
    if said := account_line(state, known=known):
        out += f'<div class="ppill"><i></i>{said}</div>'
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
    return head(r["portfolio"], r["state"], now_ms=now_ms)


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


def yours(root, address, *, now_ms: int, due: bool = False, net=None, rec=_UNREAD) -> tuple:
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
                                  hide_logic=hide),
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
        values["YOURS"], values["FILTERS"] = yours(root, address, now_ms=now_ms, due=history, net=net, rec=rec)
        r = reads(root, address, now_ms=now_ms, read=read, state=state)
        known = _known(r["portfolio"], now_ms)
        from openinterests.app import history_figures
        values.update(
            HEAD=head(r["portfolio"], r["state"], now_ms=now_ms), LINE=account_line(r["state"], known=known),
            STATS=stats(r["portfolio"] if known else None, r["fills"], r["funding"]),
            VALUE=_points(r["portfolio"]["periods"]["week"]["accountValueHistory"])[-1][1] if known else None,
            #: EACH TRADE'S NET AFTER FEES AND FUNDING (history report S4): the funding unread, the trades unread
            #: AND THE R THE HISTORY JUDGED, the one its tiles sum (`judged`, pre-order review PRD rev. 4, slice 0)
            TRADES=None if r["fills"] is None else judged(history_figures.netted(r["fills"]["rows"], r["funding"]), rec),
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
    shown (`history_figures.shown`); a part not read « — », never 0. The portfolio unread or stale: loading."""
    from openinterests.app import history_figures as hf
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
    """THE ONE AMBER LINE OF THE JOURNAL: the account's state (`LINE`), else the risk profile still to set."""
    if said := _s("LINE"):
        return f'<div class="rkal jnal" role="status"><span>{ui.h(said)}</span></div>'
    if not ui.risk_incomplete():
        return ""
    return (f'<a class="rkal jnal" href="{SET_MY_RISK}"><span>Risk profile<i>{ui.RISK_STEPS} of 3</i></span>'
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

#: PORTFOLIO'S OWN PAGE UNTIL ITS LOT: its former sheet under those tabs, on the others' width and edges
OWN_CSS = f"""<style>{TABS_CSS}@media(min-width:900px){{.page:has(>.pgrid){{max-width:1440px;margin:0 auto;padding-top:16px}}
 .page:has(>.pgrid)>.pnav{{margin:0 -12px}}}}</style>"""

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
.rkbox::before{content:"";display:block;width:36px;height:4px;margin:8px auto 4px;border-radius:2px;background:var(--oi-field)}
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
.cpop.sheet[data-of^=jm-]::before{content:"";display:block;width:36px;height:4px;margin:8px auto 4px;border-radius:2px;background:var(--oi-field)}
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


def side_cards(numbers=(), rows=None, when=None, latest=None) -> str:
    """A DESKTOP'S RIGHT COLUMN (framing 61, N1 mockup): Balances — where the money is —, then Stats of the period; the
    trades are the Trade history tab, the risk settings Risk's, one place each."""
    return (f'<div class="pcards"><section class="pcard2 pbals"><div class="pch"><h5>Balances</h5></div>'
            f'{balances_list(rows, when, latest)}</section><section class="pcard2">{_s("STATS")}</section></div>')


# -- Balances (framing 61, « Où est l'argent ») ----------------------------------------------------------------------




#: TWO READS THIS FAR APART ARE NOT ONE INSTANT: the card says when it was read
APART_MS = 60_000


def read_at(book, spot) -> "int | None":
    """THE INSTANT THE BALANCES WERE READ, said when their reads' ages differ (independent review of lot 3) — the oldest
    of the book's and the spot's; None when they are one instant or a read is missing."""
    times = [x for x in ((book or {}).get("now_ms"), (spot or {}).get("at_ms")) if x is not None]
    return min(times) if len(times) == 2 and max(times) - min(times) >= APART_MS else None


def when_words(at_ms: int, now_ms: "int | None" = None) -> str:
    """« 09:40 » for a read of today, « Fri 23:58 » for one of another day (the product's `ui.at`, hm or dhm)."""
    from datetime import datetime, timezone
    day = lambda ms: datetime.fromtimestamp(ms / 1000, timezone.utc).astimezone(ui.PARIS).date()   # noqa: E731
    return ui.at(at_ms, "hm" if now_ms is None or day(at_ms) == day(now_ms) else "dhm")




def balances_list(rows, at_ms=None, now_ms=None) -> str:
    """Each platform's line: its value, the free margin after it when some is used; not read, « — »; loading
    without a book; « Updated HH:MM » first when the reads' ages differ (`read_at`)."""
    if rows is None:
        return ui.skeleton("div", cls="blk") * 3
    #: NO « UPDATED » TIME (framing 88, C12, Vincent 2026-12-08: « supprimer toutes les mentions qui mettent quand c'est
    #: été updaté »)
    out = ""
    for label, value, free in rows:
        if value is None:
            fig = "<b>—</b>"
        else:
            more = (f'<small> · {ui.h(_usd(free))} available</small>' if free is not None and value and free != value else "")
            fig = f'<b>{ui.h(_usd(value))}{more}</b>'
        out += f'<div class="srow bal"><span>{ui.h(label)}</span>{fig}</div>'
    return f'<div class="bals">{out}</div>'


def balances_row(rows) -> str:
    """A PHONE'S ONE ROW UNDER THE POSITIONS: « Balances · $54.39 available to trade › » (Risk's name, scene S-A 2026-11-19), the platforms in its sheet."""
    free = free_to_trade(rows)
    fig = (ui.skeleton("b") if rows is None else "<b>—</b>" if free is None
           else f"<b>{ui.h(_usd(free))} available to trade</b>")
    return (f'<button type="button" class="pbrow" data-sheet="oibals"><span>Balances</span>{fig}'
            f'<i aria-hidden="true">›</i></button>')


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
    return (("hist", "Trade history", trade_table(_s("TRADES"), numbers, _s("NOW_MS"))), ("fund", "Funding", funding_table(_s("FUNDING"), _s("NOW_MS"))))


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
            f'<span>Fees</span><span class="rinfo">P&amp;L{NET_INFO}</span></div>')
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
