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
        return (f'{nav("Portfolio")}<div class="pfo pgrid"><div class="pmain">{_s("HEAD")}{body}{balances_row(rows)}'
                f'{_s("YOURS")}</div>'
                f'{side_cards(numbers, rows, when, latest)}</div>'
                + ui.sheet("oistats", "", _s("STATS")) + ui.sheet("oibals", "Balances", balances_list(rows, when, latest)))
    #: THE ACCOUNT'S PAGES ON THE PAGE'S WIDTH (framing 61, N2): Risk and Settings under the tabs, on the grid's edge
    #: THE TAB SAYS THE PAGE: no title of its own under it (« une chose, un seul endroit »)
    return f'{nav(name)}<div class="pfo{WIDE.get(name, "")}">{body}</div>'


#: RISK AND SETTINGS, THEIR CARDS ON THE PAGE'S WIDTH (`profile_page.RISK_CSS`)
WIDE = {"Risk": " pfr", "Settings": " pfs"}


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
    if (state or {}).get("unread"):
        from .asset_page import ACCOUNT_UNREAD
        out += f'<div class="ppill"><i></i>{ACCOUNT_UNREAD}</div>'
    elif paused(state) or not known and not _r8():
        #: UNDER R8, WHICH HAS NO PAUSE, AN UNREAD HISTORY IS NO PAUSE EITHER (the second adversarial pass on R8's
        #: correction 2) — the trader's own state unread still is (`paused`)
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
          "YOURS": "", "FILTERS": ""}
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
            HEAD=head(r["portfolio"], r["state"], now_ms=now_ms),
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
    by = {(t["coin"], int(t["closed_ms"])): t["r"] for t in kept if t.get("stop") in insights.STATUSES}
    return [dict(t, judged_r=by[k]) if (k := (t["coin"], int(t["closed_ms"]))) in by else t for t in trades]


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
        o = None if card else origin_of(t, numbers)
        rows += (f'<a class="row hold jrow"{" data-origin" if o else ""} href="{ui.h(trade_href(t, numbers))}">'
                 f'{ui.logo(t["coin"])}<div class="mid">'
                 f'<div class="name">{ui.name(t["coin"])}{pill}</div>{mid}</div><div class="end">{end}</div></a>')
    return rows


def journal_body(trades, numbers=()) -> str:
    """The Trade journal's page: every trade closed — a phone's list, a desktop's table (framing 61, N2) —, or « No trade
    closed »; unread, loading — never « none »."""
    if trades is None:
        return ui.skeleton("div", cls="blk") * 3
    #: ONE STRATEGY'S TRADES (« Your trades » on its fiche, review of the journeys): `?origin=<its name>` keeps its rows,
    #: says the filter and clears it — the rows say their origin (`origin_of`)
    rows = journal_rows(trades, numbers)
    if not rows:
        return '<div class="empty">No trade closed</div>'
    #: ALL · STRATEGIES (N2), a desktop's: the list and the table filtered alike; none from a strategy, said
    #: (independent review of lot 3: a header without rows); hidden while `?origin=` names its own filter
    none = ("" if any(origin_of(t, numbers) for t in trades)
            else '<div class="empty jnone">No trade from a strategy</div>')
    bar = ('<div class="jbar"><div class="chips" role="group" aria-label="Trades"><button type="button" class="ch on" '
           'data-jf="">All</button><button type="button" class="ch" data-jf="s">Strategies</button></div>'
           '<span class="grow"></span><span class="sec">Newest first</span></div>')
    #: THE HISTORY REPORT'S FILTERS (S3, `your_trades.filters_html`): `?f=<id>` keeps a profile's, a month's, a market's
    #: trades — none without the account's record
    return f'<div class="jbook">{bar}{rows}{journal_table(trades, numbers)}{none}</div>' + JOURNAL_FILTER_JS + _s("FILTERS")


#: THE ⓘ OF A TRADE'S NET (HR-REQ-106; the validated mock-ups, round 12): the Trade journal's « Net », Trade history's
#: « P&L », the asset page's History's « Net »
NET_TIP = "After fees and funding"
NET_INFO = ui.info(NET_TIP)


def _r_text(x) -> str:
    """« +1.32R », « −0.98R », to the hundredth."""
    q = D(str(x)).quantize(D("0.01"))
    return f'{"+" if q > 0 else "−" if q < 0 else ""}{abs(q)}R'


def journal_table(trades, numbers=()) -> str:
    """A DESKTOP'S TRADE JOURNAL, A TABLE (framing 61, N2, as Trade history): Closed · Asset · Strategy · Size · Entry →
    Exit · Fees · Net · R, newest first; All · Strategies — a trade without a strategy has an empty cell, no word for it
    (Vincent: « manuel, c'est un peu chelou »); R empty without its recorded risk (`r_of`)."""
    head = ('<div class="jh"><span>Closed</span><span>Asset</span><span>Strategy</span><span>Size</span>'
            f'<span>Entry → Exit</span><span>Fees</span><span class="rinfo">Net{NET_INFO}</span><span>R</span></div>')
    out = ""
    for t in trades:
        net = D(str(t["net"])).quantize(D("0.01"))
        tone = "pos" if net > 0 else "neg" if net < 0 else ""
        o, r = origin_of(t, numbers), r_of(t, numbers)
        pill = f'<span class="pill side{" short" if t["side"] == "Short" else ""}">{t["side"]}</span>'
        out += (f'<a class="jr"{" data-origin" if o else ""} href="{ui.h(trade_href(t, numbers))}"><span class="sec">'
                f'{_day(t["closed_ms"])}</span><span class="nm">{ui.logo(t["coin"])}{ui.name(t["coin"])}{pill}</span>'
                f'<span class="by sec">{ui.h(o or "")}</span><span>{ui.h(_qty(t["size"]))} {ui.h(ui.short(t["coin"]))}</span>'
                f'<span>{_px(t["entry"])} → {_px(t["exit"])}</span><span class="sec">{ui.h(_usd(t["fees"]))}</span>'
                f'<b class="{tone}">{ui.h(_usd(t["net"], sign=True))}</b>'
                f'<span class="sec">{ui.h(_r_text(r)) if r is not None else "—"}</span></a>')
    return f'<div class="jt jj">{head}{out}</div>'


JOURNAL_FILTER_JS = """<script>(function(){
//: ALL · STRATEGIES (N2): the table's trades, or those of a strategy
document.addEventListener("click",function(e){var c=e.target.closest&&e.target.closest("[data-jf]");if(!c)return;
  var t=c.closest(".jbook");[].forEach.call(t.querySelectorAll("[data-jf]"),function(b){b.classList.toggle("on",b===c);});
  if(c.dataset.jf)t.dataset.f=c.dataset.jf;else delete t.dataset.f;});
var o=new URLSearchParams(location.search).get("origin");if(!o)return;
var bk=document.querySelector(".jbook");if(bk){bk.setAttribute("data-origin","");delete bk.dataset.f;}
var rows=document.querySelectorAll(".jrow,.jj .jr"),n=0;rows.forEach(function(r){var b=r.querySelector(".by"),k=b&&b.textContent===o;r.hidden=!k;if(k&&r.classList.contains("jrow"))n++;});
var f=document.createElement("div");f.className="jfilter";f.innerHTML='<span class="fchip on"></span><a class="sec" href="portfolio/journal/">Clear</a>';
f.firstChild.textContent=o+" · "+n;var pfo=document.querySelector(".pfo");if(pfo&&rows.length)pfo.insertBefore(f,pfo.firstChild);})();</script>"""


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
