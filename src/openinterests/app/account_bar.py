"""THE ACCOUNT ON EVERY PAGE (framing 74, the trading screen, lot 1; Vincent, 2026-11-27 « ok » on the decision page v3):
the top bar's Available — the account's free margin, Portfolio's own figure (`balances.free_to_trade`) — and its
positions button — their number and the sum of their P&L —, a click on it listing them; and an asset's Positions tab,
the account's positions under the chart, whatever the asset shown (Hyperliquid's and Bybit's terminals).

Drawn from the reads the browser already makes of its account (`ui.LIVE_JS`, `oiNoStop`; an asset's view, its
`nostop`): its state on each dex, its orders where a position is held — and, for Available, its mode and its spot
state (`orders.relay.Trading.account_read`). ITS GESTURES ON ITS LINE (framing 74, lot 3, « gérer en place »): « Set
stop » — the banner's, which this line replaced (decision of 2026-11-27) —, « Move stop » where the relay permits it,
« Move Target », « Reduce », « Close », each today's gesture and its relay call (`ui.SIGNED_JS`), its price window the
block's own (`price_window.SCRIPT`), opened in place over the line."""
from __future__ import annotations

from decimal import Decimal as D

from . import ui


def figures(positions: list, states: dict, mode, spot, *, net: str = "test") -> dict:
    """THE ACCOUNT'S POSITIONS AND ITS AVAILABLE: `positions` as its read states them (`orders.relay.held_positions`:
    each its stop the active one that protects it, the pause's own rule, its Target the take-profit that would close
    it), `states` each dex's `clearinghouseState` by its name ("" Hyperliquid's own), `mode` its `userAbstraction`,
    `spot` its `spotClearinghouseState` — Available Portfolio's figure on the same reads, None while one is not read
    (never a part said as the whole)."""
    return {"positions": positions, "available": available(states, mode, spot), "net": net}


def available(states: dict, mode, spot) -> "D | None":
    """PORTFOLIO'S AVAILABLE ON THESE READS (`balances.balances`, `free_to_trade`): each dex's value and free margin
    as the account's mode states it (`margin.free_margin`) — the mode not served, a balance unread: None."""
    from openinterests.execution import margin
    from . import balances as pf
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
    from .balances import usd
    return ui.h(usd(x, sign=sign))


def _tone(x) -> str:
    return "pos" if x is not None and x > 0 else "neg" if x is not None and x < 0 else ""


def _pnl(p: dict) -> str:
    if p["pnl"] is None:
        return "—"
    roe = (f'<small class="{_tone(p["roe"])}" data-pct data-tone>{ui.h(ui.signed_pct(p["roe"] * 100))}</small>'
           if p["roe"] is not None else "")
    return f'<b class="{_tone(p["pnl"])}"><span data-pnl>{_usd(p["pnl"], sign=True)}</span></b>{roe}'


def _qty(x: D) -> str:
    return format(x.normalize(), "f")


def _side(p: dict) -> str:
    return '<span class="pill side">Long</span>' if p["long"] else '<span class="pill side short">Short</span>'


#: A PRICE THAT OPENS ITS WINDOW (the mockup of framing 74, `mockup-1280.html`: its value and a pencil)
PEN = '<svg class="lgi" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z"></path></svg>'
#: A LINE'S BUTTONS AS ICONS (Vincent, 2026-11-29, on the built screens: « Utilise des icônes plutôt que du texte literal
#: sur tous les boutons pour gagner de la place »): the word kept for a screen reader and as the tooltip; « Set stop » and
#: « Set Target » keep their amber, the signal of a level missing
ICON = {"stop": "M12 5v14M5 12h14", "target": "M12 5v14M5 12h14", "exit": "M5 12h.01M12 12h.01M19 12h.01"}


def _icon(gesture: str, word: str, cls: str, extra: str = "") -> str:
    return (f'<button type="button" class="{cls} lgk" data-lg="{gesture}"{extra} title="{word}">'
            f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{ICON[gesture]}"></path></svg>'
            f'<span class="lgs">{word}</span></button>')


def _may(p: dict) -> dict:
    """ITS GESTURES AS THE RELAY WOULD TAKE THEM (`orders.relay.line_gestures`, set by `account_read`): « Move stop »
    never unless said — a position opened elsewhere has no risk recorded here (R7 §1.2) —, « Reduce » unless its limit
    still fills, « Set Target » neither (its Target attached to the limit); close, « Set stop » and « Move Target » any
    position's."""
    may = p.get("may") or {}
    return {"move_stop": bool(may.get("move_stop")), "reduce": may.get("reduce", True) is not False,
            "set_target": may.get("set_target", True) is not False, "managed": may.get("managed", True) is not False}


def _price_button(gesture: str, word: str, x) -> str:
    return (f'<button type="button" class="lgv" data-lg="{gesture}" data-v="{ui.h(x)}" aria-label="{word}">'
            f'{_px(x)}{PEN}</button>')


def _stop(p: dict) -> str:
    """ITS STOP (framing 74, lot 3): « Set stop » without one, its price window opened in place — the banner's gesture
    on the position's line (decision of 2026-11-27) —; its price a button where « Move stop » is permitted, else shown
    without being one (a position opened elsewhere: no risk recorded here, R7 §1.2)."""
    if p["stop"] is None:
        return _icon("stop", "Set stop", "setstp")
    return _price_button("move_stop", "Move stop", p["stop"]) if _may(p)["move_stop"] else _px(p["stop"])


def _target(p: dict) -> str:
    """ITS TARGET, A BUTTON (« Move Target », its price window); none, « Set Target » in amber as « Set stop » (framing
    74, §4.3, its mockup), the same price window — « — » while its limit still fills (its Target attached to it)."""
    if p["target"] is not None:
        return _price_button("move_target", "Move Target", p["target"])
    return _icon("target", "Set Target", "setstp") if _may(p)["set_target"] else "—"


def _acts(p: dict) -> str:
    """« REDUCE » AND « CLOSE », each today's (its part and its review, then Confirm), greyed while the limit still
    fills (`AFTER_ENTRY`, the position's block's own rule)."""
    off = "" if _may(p)["reduce"] else " disabled"
    #: BEHIND ONE BUTTON, ITS MENU (Vincent, 2026-11-29: « éventuellement un bouton avec un menu déroulant »; the product
    #: design review: a position never closed in one click by a « × » like the windows')
    return ('<details class="lgm"><summary class="lgk" title="Reduce or close">'
            f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{ICON["exit"]}"></path></svg>'
            '<span class="lgs">Reduce or close</span></summary><div class="lgmn">'
            f'<button type="button" class="lgb" data-lg="reduce"{off}>Reduce</button>'
            '<button type="button" class="lgb lgc" data-lg="close">Close</button></div></details>')


def _close_review(p: dict) -> list:
    """ITS CLOSE'S REVIEW, the position's block's (`balances.close_review`), at the mark its read states."""
    from .balances import close_review
    facts = {"qty": p["size"] if p["long"] else -p["size"], "coin": p["coin"], "short": not p["long"],
             "mark": p["mark"], "entry": p["entry"]}
    return close_review(ui.short(p["coin"]), p["size"], not p["long"], facts)


def _live(p: dict, net: str) -> str:
    """ITS FIGURES FOLLOW THE PRICE, as the position's own panel (`ui.LIVE_JS`, `held`): its mark, P&L and ROE at each
    tick of its network — never two P&L for one position on one screen. AND WHAT ITS GESTURES ARE MADE OF (framing 74,
    lot 3, `ui.SIGNED_JS`): its side, its stop and Target as read — its windows' distance and RR —, its close's review."""
    import json
    gest = (f' data-dir="{"long" if p["long"] else "short"}"'
            f' data-stop="{ui.h(p["stop"] if p["stop"] is not None else "")}"'
            f' data-target="{ui.h(p["target"] if p["target"] is not None else "")}"'
            f' data-review="{ui.h(json.dumps(_close_review(p)))}"')
    #: ITS LEVELS REMOVED FROM THEIR WINDOWS WHERE THE RELAY TAKES IT (Vincent, 2026-11-29; `relay.line_gestures`)
    may = p.get("may") or {}
    rm = [k for k in ("stop", "target") if may.get(f"remove_{k}") and p[k] is not None]
    gest += f' data-rm="{" ".join(rm)}"' if rm else ""
    if p["entry"] is None:
        return gest
    lev = f' data-lev="{ui.h(p["lev"])}"' if p.get("lev") else ""
    return (f' data-net="{net}" data-kind="held" data-entry="{ui.h(p["entry"])}"'
            f' data-size="{ui.h(p["size"] if p["long"] else -p["size"])}"{lev}{gest}')


def _asset(p: dict) -> str:
    """ITS NAME (its page's link), ITS SIDE, ITS LEVERAGE — AND « NOT MANAGED » when no trade of it is recorded here
    (Portfolio's label, Vincent 2026-11-10: « quitte à mettre un petit label »; parity of Portfolio's rows)."""
    lev = f'<em>{ui.h(p["lev"])}×</em>' if p.get("lev") else ""
    nm = "" if _may(p)["managed"] else '<span class="pill tag opill nm">Not managed</span>'
    return (f'<a class="pnm" href="{ui.h(ui.asset_href(p["coin"]))}">{ui.logo(p["coin"])}'
            f'<b>{ui.name(p["coin"])}</b></a>{_side(p)}{nm}{lev}')


#: THE TAB'S COLUMNS (the inventory of framing 74, §4.6: the Position tab's, for every position of the account), then
#: its gestures (lot 3, the mockup's last column, untitled)
COLS = ("Asset", "Size", "Entry · Mark", "P&amp;L", "Liq. price", "Stop", "Target", "")


def tab(fig: dict) -> str:
    """AN ASSET'S POSITIONS TAB: one line per position of the account — the asset, its side and leverage; its size and
    value; its entry and the mark; its P&L and ROE; its liquidation price; its stop (« Set stop » without one) and its
    Target, each a button where its gesture is permitted; « Reduce » and « Close » (framing 74, lot 3) —; none, nothing
    written (the tabs' rule). A table on a desktop, a card per position on a phone."""
    rows = fig.get("positions") or []
    if not rows:
        return ""
    head = "".join(f'<span class="th">{c}</span>' for c in COLS)
    cells = ""
    for p in rows:
        cells += (f'<div class="apr" data-coin="{ui.h(p["coin"])}"{_live(p, fig.get("net", "test"))}>'
                  f'<span class="td an">{_asset(p)}</span>'
                  f'<span class="td" data-l="Size">{ui.h(_qty(p["size"]))} {ui.h(ui.short(p["coin"]))}'
                  f'<small data-val>{_usd(p["value"]) if p["value"] is not None else "—"}</small></span>'
                  f'<span class="td" data-l="Entry · Mark">{_px(p["entry"])}<small data-px>{_px(p["mark"])}</small></span>'
                  f'<span class="td" data-l="P&amp;L">{_pnl(p)}</span>'
                  f'<span class="td" data-l="Liq. price">{_px(p["liq"])}</span>'
                  f'<span class="td" data-l="Stop">{_stop(p)}</span>'
                  f'<span class="td" data-l="Target">{_target(p)}</span>'
                  f'<span class="td lga">{_acts(p)}</span></div>')
    return f'<div class="apos"><div class="aph">{head}</div>{cells}</div>'


def listing(fig: dict) -> str:
    """THE POSITIONS BUTTON'S LIST (Hyperliquid's and Bybit's « all markets »): one card per position — the asset, its
    side and leverage, its P&L and ROE; its size and value, its entry → the mark; its stop and its Target, each a button
    where its gesture is permitted; « Reduce » and « Close » (framing 74, lot 3)."""
    out = ""
    for p in fig.get("positions") or []:
        out += (f'<div class="apc" data-coin="{ui.h(p["coin"])}"{_live(p, fig.get("net", "test"))}><div class="apc1">'
                f'{_asset(p)}<span class="grow"></span>'
                f'{_pnl(p)}</div><div class="apc2"><span>{ui.h(_qty(p["size"]))} {ui.h(ui.short(p["coin"]))} · '
                f'<span data-val>{_usd(p["value"]) if p["value"] is not None else "—"}</span></span>'
                f'<span>{_px(p["entry"])} → <span data-px>{_px(p["mark"])}</span></span></div>'
                f'<div class="apc3"><span>Stop <b>{_stop(p)}</b></span><span>Target <b>{_target(p)}</b></span>'
                f'</div><div class="apc4">{_acts(p)}</div></div>')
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
        out += (f'<button type="button" class="posb" data-sheet="oipos" aria-haspopup="dialog">'
                f'<b>{len(rows)}</b><i>{"position" if len(rows) == 1 else "positions"}</i>'
                f'<span class="{_tone(total)}">{_usd(total, sign=True) if total is not None else "—"}</span>'
                f'{ui.ICON_DOWN}</button>')
    return out


def payload(fig: dict) -> dict:
    """WHAT THE PAGE PUTS IN PLACE (`ui.LIVE_JS`, `oiAccountDraw`): the bar's part, the button's list, the tab and its
    count."""
    return {"n": len(fig.get("positions") or []), "bar": bar(fig), "list": listing(fig), "tab": tab(fig)}
