"""PORTFOLIO, THE SECOND TAB (Portfolio mandate rev. 3, §1.1 – §1.3): its page — the value, the periods, the curve,
the positions — and the pages its one menu opens (⋯ on a phone, the account chip on a desktop): Risk, Trade journal,
Playbook, Settings, each with its way back and the bottom bar (the v9 mockups). The former pages' bodies live here until
their lots replace them: Positions' (`trades.positions_body`), the Journal's (`trades.journal_body`), Capital and risk's
(`profile_page.capital_body`) and the Playbook's (`strategies.pages.catalogue_body`). Their former addresses answer 301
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


def file_of(name: str) -> str:
    return ui.file_of(HREFS[name])


def frame(name: str, body: str) -> str:
    """Portfolio's body — its head, then `body` —, or a page of its menu's: its way back to Portfolio and its title,
    then `body` (the v9 mockups: « ‹ Back » on the label's line). The page itself is its renderer's (`ui.shell`, with
    « Portfolio » lit and the bottom bar kept): this module builds no page, the order path's digest unchanged
    (`campaign.RENDERERS`)."""
    if name == "Portfolio":
        return f'<div class="pfo">{HEAD}{body}</div>'
    return (f'<div class="pfo"><a class="back sec" href="portfolio/">‹ Back</a>'
            f'<div class="ptitle">{ui.h(name)}</div>{body}</div>')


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
        return f'<div class="pcurve" data-p="{period}"></div>'
    t0, t1 = pts[0][0], pts[-1][0]
    lo, hi = min(v for _, v in pts), max(v for _, v in pts)
    xy = " ".join(f"{(t - t0) / (t1 - t0) * 300 if t1 > t0 else 0:.1f},"
                  f"{116 - (v - lo) / (hi - lo) * 112 if hi > lo else 60:.1f}" for t, v in pts)
    tone = "pos" if pts[-1][1] > pts[0][1] else "neg" if pts[-1][1] < pts[0][1] else "flat"
    return (f'<svg class="pcurve" data-p="{period}" viewBox="0 0 300 120" preserveAspectRatio="none" aria-hidden="true">'
            f'<polyline class="{tone}" points="{xy}"></polyline></svg>')


def paused(state) -> bool:
    """« NEW ORDERS PAUSED » UNLESS THE TRADER SAYS THEM OPEN, NOW (§1.2): its state absent, unreadable or older than
    120 s (`trader.read_state`, None) or `open` false — an unknown state is never shown as authorised."""
    return state is None or state.get("open") is not True


def menu() -> str:
    """⋯ AND ITS MENU (§1.1), a phone's: Risk · Stats · Trade journal · Playbook · Settings; the green dot on ⋯ and on
    Risk while the risk profile is not complete. Hidden on a desktop, where the account chip opens the same pages."""
    dot = ui.DOT if ui.risk_incomplete() else ""
    rows = "".join(
        (f'<button type="button" class="mrow" data-sheet="oistats" data-anchor>{ui.h(t)}</button>' if href[0] == "#"
         else f'<a class="mrow" href="{href}">{ui.h(t)}{dot if t == "Risk" else ""}</a>') for t, href in MENU)
    return (f'<button type="button" class="pmenu" aria-label="Menu" data-sheet="oimenu" data-anchor>⋯{dot}</button>'
            + ui.sheet("oimenu", "", rows))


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
                out += f'<div class="pchg" data-p="{p}">— {word}</div>'
                continue
            x = pnl[-1][1]
            tone = "pos" if x > 0 else "neg" if x < 0 else ""
            out += (f'<div class="pchg" data-p="{p}"><b class="{tone}">{ui.h(_usd(x, sign=True))}</b> {word}'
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


def head_of(root, address, *, now_ms: int, read=None) -> str:
    """The head from the network's `portfolio` (`account_history`, at most one read a minute) and the trader's state;
    any failure an unknown — blurred figures, the pill —, never a figure nor an authorisation."""
    from . import account_history, network, trader
    try:
        pf = account_history.portfolio(root, network.current(), address, now_ms=now_ms, read=read)
    except Exception:                                   # noqa: BLE001 — unread: blurred, never 0
        pf = None
    try:
        state = trader.read_state(root, now_ms)
    except Exception:                                   # noqa: BLE001 — unknown: paused, never open
        state = None
    return head(pf, state, now_ms=now_ms)


@contextmanager
def scope(root, address, *, now_ms: int, read=None):
    """Portfolio, rendered within, carries the head of `root`'s account, read once; none after."""
    global HEAD
    previous, HEAD = HEAD, head_of(root, address, now_ms=now_ms, read=read) if root else ""
    try:
        yield
    finally:
        HEAD = previous
