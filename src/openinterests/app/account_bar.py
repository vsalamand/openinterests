"""THE ACCOUNT ON EVERY PAGE (framing 74, the trading screen, lot 1; Vincent, 2026-11-27 « ok » on the decision page v3):
the top bar's Available — the account's free margin, Portfolio's own figure (`portfolio_page.free_to_trade`) — and its
positions button — their number and the sum of their P&L —, a click on it listing them; and an asset's Positions tab,
the account's positions under the chart, whatever the asset shown (Hyperliquid's and Bybit's terminals).

Drawn from the reads the browser already makes of its account (`ui.LIVE_JS`, `oiNoStop`; an asset's view, its
`nostop`): its state on each dex, its orders where a position is held — and, for Available, its mode and its spot
state (`orders.relay.Trading.account_read`). Read only: the gestures on a position's line come with lot 3; a position
without a stop says « Set stop » on its line, which opens its asset's page on its stop's window (`#stop`), as the
banner it replaces did (decision of 2026-11-27: the banner removed)."""
from __future__ import annotations

from decimal import Decimal as D

from . import ui


def figures(states: dict, book: list, mode, spot) -> dict:
    """THE ACCOUNT'S POSITIONS AND ITS AVAILABLE, from its reads: `states` each dex's `clearinghouseState` by its name
    ("" Hyperliquid's own), `book` its open orders where a position is held, `mode` its `userAbstraction`, `spot` its
    `spotClearinghouseState`. Each position as Hyperliquid states it — its stop the active one that protects it
    (`protections.stops`, the pause's own rule), its Target the take-profit that would close it —; Available Portfolio's
    figure on the same reads, None while one is not read (never a part said as the whole)."""
    from openinterests.orders import protections as P
    from openinterests.orders.relay import _positions, _tp
    out = []
    for dex, st in states.items():
        for r in _positions(st):
            p = r["position"]
            q = D(str(p["szi"]))
            if not q:
                continue
            coin = p["coin"]
            stops = P.stops(coin, q, book)
            tps = [o for o in book if o.get("coin") == coin and _tp(o) and P.state(o, q, book) == P.ACTIVE]
            num = lambda k: D(str(p[k])) if p.get(k) is not None else None              # noqa: E731
            value = num("positionValue")
            out.append({"coin": coin, "long": q > 0, "size": abs(q), "value": value, "entry": num("entryPx"),
                        "mark": value / abs(q) if value is not None else None, "pnl": num("unrealizedPnl"),
                        "roe": num("returnOnEquity"), "liq": num("liquidationPx"),
                        "lev": (p.get("leverage") or {}).get("value"),
                        "stop": D(str(stops[0]["triggerPx"])) if stops else None,
                        "target": D(str(tps[0]["triggerPx"])) if tps else None})
    return {"positions": out, "available": available(states, mode, spot)}


def available(states: dict, mode, spot) -> "D | None":
    """PORTFOLIO'S AVAILABLE ON THESE READS (`portfolio_page.balances`, `free_to_trade`): each dex's value and free margin
    as the account's mode states it (`margin.free_margin`) — the mode not served, a balance unread: None."""
    from openinterests.execution import margin
    from . import portfolio_page as pf
    dexes = {}
    for d, st in states.items():
        try:
            value = D(str(st["marginSummary"]["accountValue"]))
        except (KeyError, TypeError, ArithmeticError):
            value = None
        try:
            usable = margin.free_margin(mode, spot, st)
        except Exception:                               # noqa: BLE001 — not stated: None, never zero
            usable = None
        dexes[d] = {"positions": True, "value": value, "usable": usable}
    book = {"mode": mode if isinstance(mode, str) and mode in margin.SERVED_MODES else None, "dexes": dexes}
    return pf.free_to_trade(pf.balances(book, spot))


# -- what the page draws ---------------------------------------------------------------------------------------------

def _px(x) -> str:
    from .market_page import price_text
    return ui.h(price_text(x)) if x is not None else "—"


def _usd(x, *, sign: bool = False) -> str:
    from .portfolio_page import _usd as usd
    return ui.h(usd(x, sign=sign))


def _tone(x) -> str:
    return "pos" if x is not None and x > 0 else "neg" if x is not None and x < 0 else ""


def _pnl(p: dict) -> str:
    if p["pnl"] is None:
        return "—"
    roe = (f'<small class="{_tone(p["roe"])}">{ui.h(ui.signed_pct(p["roe"] * 100))}</small>'
           if p["roe"] is not None else "")
    return f'<b class="{_tone(p["pnl"])}">{_usd(p["pnl"], sign=True)}</b>{roe}'


def _qty(x: D) -> str:
    return format(x.normalize(), "f")


def _side(p: dict) -> str:
    return '<span class="pill side">Long</span>' if p["long"] else '<span class="pill side short">Short</span>'


def _stop(p: dict) -> str:
    """ITS STOP, OR « SET STOP » — the banner's gesture on the position's line (decision of 2026-11-27): its asset's
    page opened on the stop's window (`#stop`)."""
    if p["stop"] is not None:
        return _px(p["stop"])
    return f'<a class="pset" href="{ui.h(ui.asset_href(p["coin"]))}#stop" data-coin="{ui.h(p["coin"])}">Set stop</a>'


def _asset(p: dict) -> str:
    lev = f'<em>{ui.h(p["lev"])}×</em>' if p.get("lev") else ""
    return (f'<a class="pnm" href="{ui.h(ui.asset_href(p["coin"]))}">{ui.logo(p["coin"])}'
            f'<b>{ui.name(p["coin"])}</b></a>{_side(p)}{lev}')


#: THE TAB'S COLUMNS (the inventory of framing 74, §4.6: the Position tab's, for every position of the account)
COLS = ("Asset", "Size", "Entry · Mark", "P&amp;L", "Liq. price", "Stop", "Target")


def tab(fig: dict) -> str:
    """AN ASSET'S POSITIONS TAB: one line per position of the account — the asset, its side and leverage; its size and
    value; its entry and the mark; its P&L and ROE; its liquidation price; its stop (« Set stop » without one) and its
    Target —; none, nothing written (the tabs' rule). A table on a desktop, a card per position on a phone."""
    rows = fig.get("positions") or []
    if not rows:
        return ""
    head = "".join(f'<span class="th">{c}</span>' for c in COLS)
    cells = ""
    for p in rows:
        cells += (f'<div class="apr" data-coin="{ui.h(p["coin"])}"><span class="td an">{_asset(p)}</span>'
                  f'<span class="td" data-l="Size">{ui.h(_qty(p["size"]))} {ui.h(ui.short(p["coin"]))}'
                  f'<small>{_usd(p["value"]) if p["value"] is not None else "—"}</small></span>'
                  f'<span class="td" data-l="Entry · Mark">{_px(p["entry"])}<small>{_px(p["mark"])}</small></span>'
                  f'<span class="td" data-l="P&amp;L">{_pnl(p)}</span>'
                  f'<span class="td" data-l="Liq. price">{_px(p["liq"])}</span>'
                  f'<span class="td" data-l="Stop">{_stop(p)}</span>'
                  f'<span class="td" data-l="Target">{_px(p["target"])}</span></div>')
    return f'<div class="apos"><div class="aph">{head}</div>{cells}</div>'


def listing(fig: dict) -> str:
    """THE POSITIONS BUTTON'S LIST (Hyperliquid's and Bybit's « all markets »): one card per position — the asset, its
    side and leverage, its P&L and ROE; its size and value, its entry → the mark; its stop and its Target."""
    out = ""
    for p in fig.get("positions") or []:
        out += (f'<div class="apc" data-coin="{ui.h(p["coin"])}"><div class="apc1">{_asset(p)}<span class="grow"></span>'
                f'{_pnl(p)}</div><div class="apc2"><span>{ui.h(_qty(p["size"]))} {ui.h(ui.short(p["coin"]))} · '
                f'{_usd(p["value"]) if p["value"] is not None else "—"}</span>'
                f'<span>{_px(p["entry"])} → {_px(p["mark"])}</span></div>'
                f'<div class="apc3"><span>Stop <b>{_stop(p)}</b></span><span>Target <b>{_px(p["target"])}</b></span>'
                f'</div></div>')
    return out


def bar(fig: dict) -> str:
    """THE TOP BAR'S PART (framing 74, §4.1; Vincent's decision of 2026-11-27: the button its count and P&L only):
    Available, then the positions button — none without a position."""
    rows = fig.get("positions") or []
    free = fig.get("available")
    out = f'<span class="avl"><i>Available</i><b>{_usd(free) if free is not None else "—"}</b></span>'
    if rows:
        pnls = [p["pnl"] for p in rows]
        total = None if any(x is None for x in pnls) else sum(pnls, D(0))
        out += (f'<button type="button" class="pbtn" data-sheet="oipos" aria-haspopup="dialog">'
                f'<b>{len(rows)}</b><i>{"position" if len(rows) == 1 else "positions"}</i>'
                f'<span class="{_tone(total)}">{_usd(total, sign=True) if total is not None else "—"}</span>'
                f'{ui.ICON_DOWN}</button>')
    return out


def payload(fig: dict) -> dict:
    """WHAT THE PAGE PUTS IN PLACE (`ui.LIVE_JS`, `oiAccountDraw`): the bar's part, the button's list, the tab and its
    count."""
    return {"n": len(fig.get("positions") or []), "bar": bar(fig), "list": listing(fig), "tab": tab(fig)}
