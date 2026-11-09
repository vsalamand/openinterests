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


def page(view: str, body: str, *, head: "str | None" = None, gear: "str | None" = None) -> str:
    """A view of Portfolio: the header (`head`, the render's own by default — `scope`), the bar of views, then the
    view's body; Portfolio lit in the tabs, its ⚙ after « Testnet »."""
    return ui.shell("Portfolio" if view == "Positions" else view, "Portfolio",
                    f'<div class="pfo">{HEAD if head is None else head}{views(view)}{body}</div>',
                    gear=GEAR if gear is None else gear)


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


# -- the settings (§1.11) -------------------------------------------------------------------------------------------

#: THE ⚙ OF PORTFOLIO, in the top bar after « Testnet »: it opens the settings' sheet (`ui.sheet`, « oiset »)
ICON_GEAR = ('<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"></circle><path d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4'
             'M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7"></path></svg>')
GEAR_BUTTON = (f'<button type="button" class="iconbtn gear" data-sheet="oiset" aria-label="Settings">{ICON_GEAR}'
               '</button>')
GEAR = ""
UNKNOWN = "Unknown"


def settings(account: dict, address, *, network: "str | None") -> str:
    """THE SETTINGS' SHEET (§1.11): the account, shortened; Perps — every perp DEX read, summed —, Spot — its USDC —,
    Usable — what Hyperliquid lets withdraw, each perp DEX's `withdrawable` summed —, from the account's read
    (`profile.account`, every five minutes), « Unknown » when it failed, never 0; the network, a label — none on
    Mainnet —; Notifications, its page."""
    from .profile import short_address
    read = account.get("read") if account.get("ok") else None
    perps = list(((read or {}).get("perps") or {}).values())
    amount = lambda x: UNKNOWN if read is None else ui.h(f"${D(str(x)):,.2f}")         # noqa: E731
    rows = [("Account", ui.h(short_address(address)) if address else UNKNOWN),
            ("Perps", amount(sum((D(b["value"]) for b in perps), D(0)))),
            ("Spot", amount((read or {}).get("spot_usdc", 0))),
            ("Usable", amount(sum((D(b["usable"]) for b in perps), D(0))))]
    rows += [("Network", ui.h(network))] if network else []
    body = "".join(f'<div class="srow"><span>{k}</span><b>{v}</b></div>' for k, v in rows)
    body += '<a class="srow" href="profile/notifications/"><span>Notifications</span><b>›</b></a>'
    return ui.sheet("oiset", "Settings", body)


@contextmanager
def scope(root, address, *, now_ms: int, dexes=(), read=None, post=None):
    """The views rendered within carry the header of `root`'s account and its settings, each read once (the account
    on the same dexes as Risk, `dexes`: one cached read); none after."""
    global HEAD, GEAR
    previous = HEAD, GEAR
    if root:
        from . import network, profile
        try:
            account = profile.account(root, address, dexes=dexes, now_ms=now_ms, post=post)
        except Exception:                               # noqa: BLE001 — unread: « Unknown », never 0
            account = {"ok": False, "read": None}
        HEAD = (head_of(root, address, now_ms=now_ms, read=read)
                + settings(account, address, network=network.shown()))
        GEAR = GEAR_BUTTON
    try:
        yield
    finally:
        HEAD, GEAR = previous


def former(path: str) -> str:
    """The page left at a former address (`FORMER`), sending on to its view."""
    return ui.redirect(HREFS[FORMER[path]])
