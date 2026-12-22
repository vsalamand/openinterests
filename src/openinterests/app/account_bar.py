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


def figures(positions: list, states: dict, mode, spot, *, net: str = "test", orders: list = ()) -> dict:
    """THE ACCOUNT'S POSITIONS AND ITS AVAILABLE: `positions` as its read states them (`orders.relay.held_positions`:
    each its stop the active one that protects it, the pause's own rule, its Target the take-profit that would close
    it), `states` each dex's `clearinghouseState` by its name ("" Hyperliquid's own), `mode` its `userAbstraction`,
    `spot` its `spotClearinghouseState` — Available Portfolio's figure on the same reads, None while one is not read
    (never a part said as the whole); `orders` its open orders (`pending`)."""
    return {"positions": positions, "available": available(states, mode, spot), "net": net, "orders": list(orders),
            "used": margin_used(states)}


def margin_used(states: dict) -> "D | None":
    """THE MARGIN ITS POSITIONS HOLD (framing 106, lot 6, the ticket's foot: « Margin used », Hyperliquid's account
    row): each dex's `marginSummary.totalMarginUsed` summed, as Hyperliquid states it; a dex unread or not stating it:
    None, never a part said as the whole."""
    total = D(0)
    for st in states.values():
        try:
            total += D(str(st["marginSummary"]["totalMarginUsed"]))
        except (KeyError, TypeError, ArithmeticError):
            return None
    return total if total.is_finite() else None


def pending(book: list) -> list:
    """ITS OPEN ORDERS (framing 88, C21), Portfolio's « pending orders » (`trades.book`, `entries`): every order resting
    that is not reduce-only — a stop, a Target, a reduce-only limit protect a position, they are not orders of their
    own —, each its market, its side, its kind as Hyperliquid names it and its price (its trigger's for a trigger). A
    spot order (`@…`, `PURR/USDC`, on Hyperliquid's own dex's list) has no asset's page: never a line."""
    out = []
    for o in book:
        if o.get("reduceOnly") or o["coin"].startswith("@") or "/" in o["coin"]:
            continue
        try:
            px = D(str(o["triggerPx"] if o.get("isTrigger") else o["limitPx"]))
        except (KeyError, ArithmeticError):
            continue
        out.append({"coin": o["coin"], "long": o.get("side") == "B", "kind": str(o.get("orderType") or "Limit"),
                    "px": px})
    return out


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


def _fixed(p: dict, key: str) -> bool:
    """ITS STOP OR ITS TARGET OF THE LIMIT KIND (`relay.order_shown`, `limit`): its price no button, never moved; its
    « Remove » in the line's menu (`_unmoved`), no window holding it."""
    return bool((p.get(f"{key}_shown") or {}).get("limit"))


def _unmoved(p: dict) -> str:
    return "".join(f'<button type="button" class="lgb" data-lg="remove_{k}">{w}</button>'
                   for k, w in (("stop", "Remove stop"), ("target", "Remove Target"))
                   if _fixed(p, k) and (p.get("may") or {}).get(f"remove_{k}"))


def _stop(p: dict) -> str:
    """ITS STOP (framing 74, lot 3): « Set stop » without one, its price window opened in place — the banner's gesture
    on the position's line (decision of 2026-11-27) —; its price a button where « Move stop » is permitted, else shown
    without being one (a position opened elsewhere: no risk recorded here, R7 §1.2)."""
    if p["stop"] is None:
        return _icon("stop", "Set stop", "setstp")
    return _price_button("move_stop", "Move stop", p["stop"]) if _may(p)["move_stop"] and not _fixed(p, "stop") \
        else _px(p["stop"])


def _target(p: dict) -> str:
    """ITS TARGET, A BUTTON (« Move Target », its price window); none, « Set Target » in amber as « Set stop » (framing
    74, §4.3, its mockup), the same price window — « — » while its limit still fills (its Target attached to it)."""
    if p["target"] is not None:
        return _px(p["target"]) if _fixed(p, "target") else _price_button("move_target", "Move Target", p["target"])
    return _icon("target", "Set Target", "setstp") if _may(p)["set_target"] else "—"


def _acts(p: dict, levels: bool = False) -> str:
    """« REDUCE » AND « CLOSE », each today's (its part and its review, then Confirm), greyed while the limit still
    fills (`AFTER_ENTRY`, the position's block's own rule). `levels`: its stop's and its Target's gestures first, as
    the table's cells offer them (`_stop`, `_target`) — the right column's row, which has no cells (framing 90, C26)."""
    off = "" if _may(p)["reduce"] else " disabled"
    word = "Manage position" if levels else "Reduce or close"
    #: BEHIND ONE BUTTON, ITS MENU (Vincent, 2026-11-29: « éventuellement un bouton avec un menu déroulant »; the product
    #: design review: a position never closed in one click by a « × » like the windows')
    return (f'<details class="lgm"><summary class="lgk" title="{word}">'
            f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{ICON["exit"]}"></path></svg>'
            f'<span class="lgs">{word}</span></summary><div class="lgmn">{_levels(p) if levels else ""}{_unmoved(p)}'
            f'<button type="button" class="lgb" data-lg="reduce"{off}>Reduce</button>'
            '<button type="button" class="lgb lgc" data-lg="close">Close</button></div></details>')


def _levels(p: dict) -> str:
    """ITS STOP'S AND ITS TARGET'S GESTURES AS MENU ITEMS, BY THE SAME RULES AS THE TABLE'S CELLS (`_stop`, `_target`):
    « Set stop » without one, « Move stop » where the relay permits it; « Move Target » on one, « Set Target » where
    permitted — each its window, its « Remove » there (`data-rm`)."""
    may, out = _may(p), ""
    if p["stop"] is None:
        out += '<button type="button" class="lgb setstp" data-lg="stop">Set stop</button>'
    elif may["move_stop"] and not _fixed(p, "stop"):
        out += f'<button type="button" class="lgb" data-lg="move_stop" data-v="{ui.h(p["stop"])}">Move stop</button>'
    if p["target"] is not None:
        out += "" if _fixed(p, "target") else f'<button type="button" class="lgb" data-lg="move_target" data-v="{ui.h(p["target"])}">Move Target</button>'
    elif may["set_target"]:
        out += '<button type="button" class="lgb setstp" data-lg="target">Set Target</button>'
    return out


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
    #: THE ORDERS WHOSE PRICES IT SHOWS (`relay.order_shown`): what its « Move stop » and « Move Target » name
    gest += "".join(f' data-{k}-shown="{ui.h(json.dumps(p[f"{k}_shown"]))}"' for k in ("stop", "target")
                    if p.get(f"{k}_shown"))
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
    return f'<div class="apos"><div class="aph">{head}</div>{cells}</div>' + compact(fig)


def _risk(p: dict) -> "D | None":
    """The trade's risk as recorded here, its R's unit as the ticket's (`relay.account_read`, `asset_page._live_risk`),
    never its current stop's (second review of 7f424033: +21.5R after « Move stop » beside the ticket's +1.0R); None
    for a position opened elsewhere, which has none recorded."""
    try:
        r = D(str(p.get("risk"))) if p.get("risk") is not None else None
    except ArithmeticError:
        return None
    return r if r is not None and r.is_finite() and r > 0 else None


def compact(fig: dict) -> str:
    """THE ACCOUNT'S POSITIONS IN THE RIGHT COLUMN (framing 90, C26, mock-ups `asset-*-after.png`): two lines each, a link
    to its asset — the asset, its side and size, its P&L and R (its ROE without a stop) right; its entry → the price, its
    liquidation price right —, following the price as the table's (`_live`); ITS GESTURES IN PLACE BEHIND ITS « ⋯ » (framing
    74, lot 3, « gérer en place », kept by C26, which moves the tabs and never removes them): the line's own (`_acts`)."""
    from .asset_page import compact as box
    net, rows = fig.get("net", "test"), ""
    for p in fig.get("positions") or []:
        k = _risk(p)
        live = _live(p, net) + (f' data-risk="{ui.h(k)}"' if k is not None else "") + f' data-coin="{ui.h(p["coin"])}"'
        if p["pnl"] is None:
            figure, tone = "—", ""
        else:
            tail = (f'<span data-r>{ui.h(_r_text(p["pnl"] / k))}</span>' if k is not None else
                    f' · <span data-pct>{ui.h(ui.signed_pct(p["roe"] * 100))}</span>'
                    if p["roe"] is not None else "")
            figure, tone = f'<span data-pnl>{_usd(p["pnl"], sign=True)}</span>{tail}', _tone(p["pnl"])
        #: THE ROW A LINE (`ui.SIGNED_JS`, `lineOf`: `.cpl[data-coin]`), ITS TWO LINES THE LINK TO ITS ASSET
        rows += (f'<div class="crow cpl"{live}><a class="crl" href="{ui.h(ui.asset_href(p["coin"]))}">'
                 f'<span class="c1"><span>{ui.name(p["coin"])} · {"Long" if p["long"] else "Short"} '
                 f'{ui.h(_qty(abs(D(str(p["size"])))))}</span><b class="{tone}">{figure}</b></span>'
                 f'<span class="c2"><span>{_px(p["entry"])} → <span data-px>{_px(p["mark"])}</span></span>'
                 f'<span>Liq. {_px(p["liq"])}</span></span></a>{_acts(p, levels=True)}</div>')
    return box(rows)


def _r_text(x: D) -> str:
    """« +0.9R », « −0.3R », as the live script writes it (`ui.LIVE_JS`, `held`)."""
    return ("+" if x > 0 else "−" if x < 0 else "") + f"{abs(x):.1f}R"


def _line(coin: str, side: str, up: bool, net: str, live: str, figure: str, mark: str) -> str:
    """ONE LINE OF THE BUTTON'S LIST (framing 88, C21, mock-up `c21-panneau-v3`), a link to its asset's page whole: its
    logo, its name and dex, its side, its mark small — following the price (`ui.LIVE_JS`, `[data-px]`) —, then its
    figure."""
    said = f'<span class="{"pos" if up else "neg"}">{side}</span>'
    return (f'<a class="apl" href="{ui.h(ui.asset_href(coin))}" data-coin="{ui.h(coin)}" data-net="{net}"{live}>'
            f'<span class="apln">{ui.logo(coin)}<b>{ui.name(coin)}</b>{said}{mark}</span>'
            f'<span class="aplf">{figure}</span></a>')


def listing(fig: dict) -> str:
    """THE BUTTON'S LIST (framing 88, C21; Vincent, 2026-12-08: « Je veux juste voir quelle est l'asset, quelle est la
    direction, quel est le PNL et le pourcentage, c'est tout » ; « juste ajouter le mark price en petit »): « Positions »,
    one line each — its P&L and ROE, following the price —, then « Open orders », one line each — its kind and price —;
    no gesture here, each line its asset's page, where they are."""
    net = fig.get("net", "test")
    pos = "".join(_line(p["coin"], "Long" if p["long"] else "Short", p["long"], net, (
        f' data-kind="held" data-entry="{ui.h(p["entry"])}" data-size="{ui.h(p["size"] if p["long"] else -p["size"])}"'
        + (f' data-lev="{ui.h(p["lev"])}"' if p.get("lev") else "")) if p["entry"] is not None else "",
        _pnl(p), f'<em data-px>{_px(p["mark"])}</em>') for p in fig.get("positions") or [])
    ords = "".join(_line(o["coin"], "Buy" if o["long"] else "Sell", o["long"], net, "",
                         f'<i>{ui.h(o["kind"])}</i><b>{_px(o["px"])}</b>',
                         ui.skeleton("em", attrs=" data-px")) for o in fig.get("orders") or [])
    return ((f'<div class="apk"><div class="aplh aplp">Positions</div>{pos}</div>' if pos else "")
            + (f'<div class="apk"><div class="aplh">Open orders</div>{ords}</div>' if ords else ""))


def bar(fig: dict) -> str:
    """THE TOP BAR'S PART (framing 74, §4.1; framing 88, C21): the button — its positions' count and P&L, then its
    orders' count, none without either — LEFT OF Available, which never moves (on a phone, after it: `ui.CSS`)."""
    rows, ords = fig.get("positions") or [], fig.get("orders") or []
    free = fig.get("available")
    out = ""
    if rows or ords:
        out += '<button type="button" class="posb" data-sheet="oipos" aria-haspopup="dialog">'
        if rows:
            pnls = [p["pnl"] for p in rows]
            total = None if any(x is None for x in pnls) else sum(pnls, D(0))
            out += (f'<b>{len(rows)}</b><i>{"position" if len(rows) == 1 else "positions"}</i>'
                    f'<span class="{_tone(total)}">{_usd(total, sign=True) if total is not None else "N/A"}</span>')
        #: ITS ORDERS' COUNT WHERE THERE IS NO POSITION (framing 107's drawing: the positions alone, the orders in the list)
        else:
            out += f'<b>{len(ords)}</b><i class="pbo">{"order" if len(ords) == 1 else "orders"}</i>'
        out += f'{ui.ICON_DOWN}</button>'
    return out + f'<span class="avl"><i>Available</i><b>{_usd(free) if free is not None else "N/A"}</b></span>'


def payload(fig: dict) -> dict:
    """WHAT THE PAGE PUTS IN PLACE (`ui.LIVE_JS`, `oiAccountDraw`): the bar's part, the button's list and its lines'
    count (`k`), the tab and its count (`n`)."""
    free, used = fig.get("available"), fig.get("used")
    return {"n": len(fig.get("positions") or []), "k": len(fig.get("positions") or []) + len(fig.get("orders") or []),
            "bar": bar(fig), "list": listing(fig), "tab": tab(fig),
            #: THE ASSET PAGE'S TICKET FOOT (framing 106, lot 6): Available and Margin used, to the cent; unread, None
            "foot": {"available": _usd(free) if free is not None else None,
                     "used": _usd(used) if used is not None else None}}
