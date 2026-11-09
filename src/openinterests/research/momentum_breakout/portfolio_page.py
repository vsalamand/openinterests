"""PORTFOLIO, THE SECOND TAB (Portfolio mandate §1.1 – §1.3, lot A): one page per view — Positions, the opening view,
History, Risk and Playbook — under one header and one bar of views. The former pages' bodies live here: Positions'
(`trades.positions_body`), the Journal's (`trades.journal_body`), Capital and risk's (`profile_page.capital_body`)
and the Playbook's (`strategies.pages.catalogue_body`); later lots replace them view by view. Their former addresses
answer 301 (`scripts/machine/dashboard_server.py`, `former_address`) and keep a page that sends on (`ui.redirect`).
"""
from __future__ import annotations

from contextlib import contextmanager
from decimal import Decimal

from . import ui

D = Decimal

#: THE FOUR VIEWS, their words (§1.13) and their addresses
VIEWS = (("Positions", "/portfolio/"), ("History", "/portfolio/history/"), ("Risk", "/portfolio/risk/"),
         ("Playbook", "/portfolio/playbook/"))
HREFS = dict(VIEWS)
#: THE FORMER PAGES, each sent on to its view: the page left at the former address
FORMER = {"positions.html": "Positions", "journal.html": "History", "performance.html": "History",
          "profile/capital/index.html": "Risk", "strategies/index.html": "Playbook"}


def file_of(view: str) -> str:
    return ui.file_of(HREFS[view])


def views(active: str) -> str:
    """The bar of views, the active one lit."""
    links = (f'<a class="{"on" if v == active else ""}" href="{href.lstrip("/")}">{v}</a>' for v, href in VIEWS)
    return '<nav class="pviews">' + "".join(links) + "</nav>"


def page(view: str, body: str, *, head: "str | None" = None, gear: str = "") -> str:
    """A view of Portfolio: the header (`head`, the render's own by default — `scope`), the bar of views, then the
    view's body; Portfolio lit in the tabs."""
    return ui.shell("Portfolio" if view == "Positions" else view, "Portfolio",
                    f'<div class="pfo">{HEAD if head is None else head}{views(view)}{body}</div>', gear=gear)


# -- the header (§1.2) ---------------------------------------------------------------------------------------------

#: A READ OLDER THAN THIS IS NOT TODAY'S (§1.2, §1.9): its value said with its hour, in amber, in place of « 24h »
STALE_MS = 3 * 60_000
#: THE RENDER'S HEADER, the same on the four views (`scope`); none outside a render
HEAD = ""


def _points(history) -> list:
    return [(int(t), D(str(v))) for t, v in history or ()]


def spark(history) -> str:
    """THE ACCOUNT'S 7 DAYS, A THIN LINE (§1.2): `accountValueHistory` of `week`, perps + spot, an inline SVG — green
    when the last value is at or above the first, red under it. Fewer than two points: none."""
    pts = _points(history)
    if len(pts) < 2:
        return ""
    t0, t1 = pts[0][0], pts[-1][0]
    lo, hi = min(v for _, v in pts), max(v for _, v in pts)
    xy = " ".join(f"{(t - t0) / (t1 - t0) * 300 if t1 > t0 else 0:.1f},"
                  f"{38 - (v - lo) / (hi - lo) * 36 if hi > lo else 20:.1f}" for t, v in pts)
    tone = "pos" if pts[-1][1] >= pts[0][1] else "neg"
    return (f'<svg class="spark" viewBox="0 0 300 40" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline class="{tone}" points="{xy}"></polyline></svg>')


def paused(state) -> bool:
    """« NEW ORDERS PAUSED » UNLESS THE TRADER SAYS THEM OPEN, NOW (§1.2): its state absent, unreadable or older than
    120 s (`trader.read_state`, None) or `open` false — an unknown state is never shown as authorised."""
    return state is None or state.get("open") is not True


def header(pf, state, *, now_ms: int) -> str:
    """THE HEADER OF THE FOUR VIEWS (§1.2): the account's value — the last point of `accountValueHistory`, perps + spot,
    as Hyperliquid gives it —, its 7 days, the result of the last 24 h (`day`'s last `pnlHistory`); a read older than
    3 minutes, its value and « Last read HH:MM » in amber in place of the curve and of « 24h »; never read, « Unknown »,
    never 0. Then the pill when new orders are paused."""
    from . import market, trades
    periods = (pf or {}).get("periods") or {}
    week = _points((periods.get("week") or {}).get("accountValueHistory"))
    if not week:
        out = '<div class="pbal unk">Unknown</div>'
    else:
        out = f'<div class="pbal">{ui.h(market.money(week[-1][1]).lstrip("+"))}</div>'
        if now_ms - int(pf["at_ms"]) > STALE_MS:
            out += f'<div class="p24 amb">Last read {ui.h(trades._when(int(pf["at_ms"]), now_ms))}</div>'
        else:
            day = _points((periods.get("day") or {}).get("pnlHistory"))
            out += spark(periods["week"].get("accountValueHistory"))
            if day:
                x = day[-1][1]
                out += (f'<div class="p24"><b class="{"pos" if x > 0 else "neg" if x < 0 else ""}">'
                        f'{ui.h(market.money(x))}</b> 24h</div>')
    if paused(state):
        out += '<div class="ppill"><i></i>New orders paused</div>'
    return f'<div class="phead">{out}</div>'


def head_of(root, address, *, now_ms: int, read=None) -> str:
    """The header from the network's `portfolio` (`account_history`, at most one read a minute) and the trader's state;
    any failure an unknown — « Unknown », the pill —, never a figure nor an authorisation."""
    from . import account_history, network, trader
    try:
        pf = account_history.portfolio(root, network.current(), address, now_ms=now_ms, read=read)
    except Exception:                                   # noqa: BLE001 — unread: « Unknown », never 0
        pf = None
    try:
        state = trader.read_state(root, now_ms)
    except Exception:                                   # noqa: BLE001 — unknown: paused, never open
        state = None
    return header(pf, state, now_ms=now_ms)


@contextmanager
def scope(root, address, *, now_ms: int, read=None):
    """The views rendered within carry the header of `root`'s account, read once; none after."""
    global HEAD
    previous, HEAD = HEAD, head_of(root, address, now_ms=now_ms, read=read) if root else ""
    try:
        yield
    finally:
        HEAD = previous


def former(path: str) -> str:
    """The page left at a former address (`FORMER`), sending on to its view."""
    return ui.redirect(HREFS[FORMER[path]])
