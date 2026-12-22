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
    kinds = {}
    for st in states.values():
        for r in (st or {}).get("assetPositions") or ():
            at = r.get("position") or {}
            kinds[at.get("coin")] = (at.get("leverage") or {}).get("type")
    return {"positions": positions, "available": available(states, mode, spot), "net": net, "orders": list(orders),
            #: AS LISTED, for each stop and Target of Portfolio's rows (`levels`)
            "book": getattr(orders, "book", []),
            #: EACH POSITION'S MARGIN MODE, as its dex's state says it (Portfolio's row, « 3× cross »); unread, not said
            "modes": {c: k for c, k in kinds.items() if k in ("cross", "isolated")},
            "used": margin_used(states)}


class Orders(list):
    """The open orders' lines (`pending`), with every order as listed (`book`), the protecting ones too."""

    def __init__(self, *a):
        super().__init__(*a)
        self.book = []


def levels(p: dict, book: list) -> dict:
    """THE ORDERS A POSITION'S STOP AND ITS TARGET ARE, `{"stop": {"orders": [(price, size, shown)]}}`: each its own line, never
    a sum; `size` None for an order of the position itself, which covers it whole; `shown` what its button names
    (`relay.order_shown`). First the one the relay would move, BY ITS OWN CHOICE ON THE SAME LISTING (`sequences.find`), never
    a copy of its rule, else the oldest; `unread` where it cannot be known (an order without its id): no size said then."""
    from openinterests.orders import protections as P, relay, sequences
    q, coin, out = p["size"] if p["long"] else -p["size"], p["coin"], {}
    rests = {"stop": P.stops(coin, q, book), "target": [o for o in book if o.get("coin") == coin and relay._tp(o)
                                                       and P.state(o, q, book) == P.ACTIVE]}
    for k, xs in rests.items():
        if p.get(k) in (None, WAIT) or not xs:
            continue
        try:
            at = {int(o["oid"]): (D(str(o["triggerPx"])), None if o.get("isPositionTpsl") else D(str(o["sz"])) or None,
                                  relay.order_shown(o)) for o in xs}
            got = sequences.find({"listed": relay.Trading._listed(book, coin)}, k)
        except (TypeError, KeyError, ValueError, ArithmeticError):
            out[k] = {"orders": [(p[k], None, None)], "unread": True}
            continue
        first = got[0] if got is not None and got[0] in at else min(at)
        out[k] = {"orders": [at[i] for i in [first, *sorted(set(at) - {first})]]}
    return out


def leveled(p: dict, got: dict) -> dict:
    """`p` with its levels (`levels`), its stop and its Target — price and order named — the first of each."""
    return dict(p, levels=got, **{k: x["orders"][0][0] for k, x in got.items()},
                **{f"{k}_shown": x["orders"][0][2] for k, x in got.items()})


def _said(p: dict, k: str, i: int = 0) -> "D | None":
    """THE SIZE SAID BESIDE ORDER `i` OF A LEVEL: a fixed stop's always, a Target's when it covers less than the position,
    each one's when they are several; None: the position, whole. AT MOST WHAT IS OPEN, as a reduce-only order closes."""
    xs = ((p.get("levels") or {}).get(k) or {}).get("orders") or [(None, None, None)]
    if p.get("size") in (None, WAIT):
        return None
    sz = xs[i][1] if xs[i][1] is None else min(xs[i][1], p["size"])
    return sz if sz is not None and (len(xs) > 1 or k == "stop" or sz < p["size"]) else p["size"] if len(xs) > 1 else None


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
    out = Orders()
    out.book = list(book)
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


def _read_only(p: dict, key: str) -> bool:
    """ITS STOP OR ITS TARGET OF THE LIMIT KIND (`relay.order_shown`, `limit`), never moved: its price opens the window that
    reads it and removes it (`price_window`, `fix`), where the relay takes « Remove »."""
    return bool((p.get(f"{key}_shown") or {}).get("limit"))


def _opens(p: dict, key: str) -> bool:
    """WHETHER ITS PRICE IS A BUTTON: « Move » permitted; one never moved, its « Remove »."""
    if _read_only(p, key):
        return bool((p.get("may") or {}).get(f"remove_{key}"))
    return key == "target" or _may(p)["move_stop"]


def _word(p: dict, key: str) -> str:
    name = {"stop": "stop", "target": "Target"}[key]
    return name.capitalize() if _read_only(p, key) else f"Move {name}"


def _stop(p: dict) -> str:
    """ITS STOP (framing 74, lot 3): « Set stop » without one, its price window opened in place — the banner's gesture
    on the position's line (decision of 2026-11-27) —; its price a button where « Move stop » is permitted, else shown
    without being one (a position opened elsewhere: no risk recorded here, R7 §1.2)."""
    if p["stop"] is None:
        return _icon("stop", "Set stop", "setstp")
    return _price_button("move_stop", _word(p, "stop"), p["stop"]) if _opens(p, "stop") else _px(p["stop"])


def _target(p: dict) -> str:
    """ITS TARGET, A BUTTON (« Move Target », its price window); none, « Set Target » in amber as « Set stop » (framing
    74, §4.3, its mockup), the same price window — « — » while its limit still fills (its Target attached to it)."""
    if p["target"] is not None:
        return _price_button("move_target", _word(p, "target"), p["target"]) if _opens(p, "target") else _px(p["target"])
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
            f'<span class="lgs">{word}</span></summary><div class="lgmn">{_levels(p) if levels else ""}'
            f'<button type="button" class="lgb" data-lg="reduce"{off}>Reduce</button>'
            '<button type="button" class="lgb lgc" data-lg="close">Close</button></div></details>')


def _levels(p: dict) -> str:
    """ITS STOP'S AND ITS TARGET'S GESTURES AS MENU ITEMS, BY THE SAME RULES AS THE TABLE'S CELLS (`_stop`, `_target`):
    « Set stop » without one, « Move stop » where the relay permits it; « Move Target » on one, « Set Target » where
    permitted — each its window, its « Remove » there (`data-rm`)."""
    may, out = _may(p), ""
    if p["stop"] is None:
        out += '<button type="button" class="lgb setstp" data-lg="stop">Set stop</button>'
    elif _opens(p, "stop"):
        out += f'<button type="button" class="lgb" data-lg="move_stop" data-v="{ui.h(p["stop"])}">{_word(p, "stop")}</button>'
    if p["target"] is not None:
        out += f'<button type="button" class="lgb" data-lg="move_target" data-v="{ui.h(p["target"])}">{_word(p, "target")}</button>' \
            if _opens(p, "target") else ""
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


# -- Portfolio's own table (framing 107) -------------------------------------------------------------------------------
#: A FIGURE STILL LOADING, never « N/A » nor zero
WAIT = ...
#: THE PERCENT OF A P&L, ONE MEANING IN THE APP (Vincent, 2026-11-10): Hyperliquid's ROE
ROE_WORDS = "Unrealized P&L at the mark price ÷ the position's margin, as Hyperliquid computes it."


def pf_head(acts: bool) -> str:
    """The heads of Portfolio's positions, a computer's; the last one, of the row's menu, only where it has one."""
    heads = (("Market", ""), ("Size", ""), ("Value", " n10"), ("Entry", ""), ("Mark", ""),
             ("P&amp;L (ROE %)" + ui.info(f"ROE\n{ROE_WORDS}"), ""), ("Liq. price", " n10"), ("Stop", ""), ("Target", ""))
    return ('<div class="pfth" role="row">' + "".join(f'<span role="columnheader" class="c{c}">{t}</span>' for t, c in heads)
            + ('<span class="c mn"></span>' if acts else "") + "</div>")


def pf_table(rows: str, acts: bool) -> str:
    """Portfolio's positions, `rows` (`pf_row`) under their heads; none, said."""
    return (f'<div class="pfpt{" act" if acts else ""}" role="table" aria-label="Positions">{pf_head(acts)}'
            f'{rows or NO_POSITIONS}</div>')


NO_POSITIONS = '<div class="pfnone">No open positions</div>'
CHEV = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5"></path></svg>'
PLUS = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"></path></svg>'


def _fig(x, fn, attrs: str = "", tag: str = "span") -> str:
    """A figure of the row: loading while its read is not here, « N/A » when the read did not give it."""
    if x is WAIT:
        return ui.skeleton(tag)
    return f'<{tag} class="na">N/A</{tag}>' if x is None else f"<{tag}{attrs}>{fn(x)}</{tag}>"


def _level(p: dict, k: str, acts: bool) -> str:
    """ITS STOP'S OR ITS TARGET'S CELL: one order, or each of several on its own line, its size and what that size gives."""
    xs = ((p.get("levels") or {}).get(k) or {}).get("orders") or []
    if len(xs) < 2:
        return _level_at(p, k) + _pf_level(p, k, acts)
    rows = [_level_at(p, k, i) + _pf_level(p, k, acts, i) for i in range(len(xs))]
    return '<span class="lvs">' + "".join(f'<span class="lvo">{x}</span>' for x in rows) + "</span>"


def _level_at(p: dict, k: str, i: int = 0) -> str:
    """What the stop or the target gives the position, gross, at its average entry: beside its price in a phone's sheet; an
    order that covers less than the position, what it gives on that size, the size said (`_said`)."""
    if p[k] in (None, WAIT) or p["entry"] in (None, WAIT) or p["size"] in (None, WAIT):
        return ""
    if _unread(p, k):
        return '<i class="hat na">N/A</i>'
    part, px = _said(p, k, i), p["levels"][k]["orders"][i][0] if i else p[k]
    x = (D(str(px)) - p["entry"]) * (part or p["size"]) * (1 if p["long"] else -1)
    return (f'<span class="cvr">{ui.h(_size(part))} {ui.h(ui.short(p["coin"]))}</span>' if part else "") + f'<i class="hat {_tone(x)}">{_usd(x, sign=True)}</i>'


def _unread(p: dict, k: str) -> bool:
    """ITS SIZE NOT KNOWN (an order without a readable id, `levels`): no dollars said for it."""
    return bool(((p.get("levels") or {}).get(k) or {}).get("unread"))


def _pf_level(p: dict, k: str, acts: bool, i: int = 0) -> str:
    """ITS STOP OR ITS TARGET, by the rules of the table's cells (`_stop`, `_target`): its price, a button where its gesture is
    permitted; none, the amber button that sets it — a « + » on a computer, its words on a phone — where it is. ORDER `i` OF
    SEVERAL: each its own button, which names it (`relay.order_shown`) and says the size it covers."""
    name = {"stop": "stop", "target": "Target"}[k]
    if p[k] is WAIT:
        return ui.skeleton("span")
    if p[k] is None:
        if not acts or k == "target" and not _may(p)["set_target"]:
            return ""
        return (f'<button type="button" class="pfpk set" data-lg="{k}" title="Set {name}" aria-label="Set {name}">{PLUS}'
                f'<span>Set {name}</span></button>')
    px, own, order = (((p.get("levels") or {}).get(k) or {}).get("orders") or [(p[k], None, None)])[i]
    one = dict(p, **{f"{k}_shown": order})
    #: WHICH ORDER IT IS NOT KNOWN (`levels`, `unread`): its window without « Move », as one's of the limit kind
    blind = _unread(p, k)
    if not acts or not (_opens(one, k) if not blind else (p.get("may") or {}).get(f"remove_{k}")):
        return f"<span>{_px(px)}</span>"
    import json
    said = _said(p, k, i)
    cover = "N/A" if blind else said if said is not None and (said != p["size"] or k == "stop" and own is not None) else None
    return (f'<button type="button" class="pfpk" data-lg="move_{k}" data-v="{ui.h(px)}"'
            + (f' data-shown="{ui.h(json.dumps(order))}"' if order else "") + (f' data-cover="{ui.h(cover)}"' if cover is not None else "")
            + (" data-fix" if blind else "") + f' aria-label="{name.capitalize() if blind else _word(one, k)}">{_px(px)}{CHEV}</button>')


def _estimates(p: dict) -> str:
    """`data-est`: what each part of « Reduce » would give, the close's own estimate (`balances.close_estimates`)."""
    import json
    from .balances import close_estimates
    facts = {"qty": p["size"] if p["long"] else -p["size"], "coin": p["coin"], "short": not p["long"],
             "mark": p["mark"], "entry": p["entry"]}
    return f' data-est="{ui.h(json.dumps({x: close_estimates(facts, D(x))[0] for x in ("0.25", "0.5", "0.75")}))}"'


def pf_row(p: dict, *, net: str, acts: bool, by: str = "", seen: str = "") -> str:
    """ONE POSITION OF PORTFOLIO (framing 107): a line of a computer's table; on a phone two lines, a button that opens the
    same figures as a sheet — its cells, never written twice but its P&L. `acts`: its gestures, for an account that trades
    here (`payload`) — each the served one, by its `data-lg`. `by`: the idea's or the strategy's name; `seen`: its last
    anomaly, dated. A figure `WAIT` loads, None is « N/A »."""
    coin, short = p["coin"], ui.h(ui.short(p["coin"]))
    side = f'<span class="{"pos" if p["long"] else "neg"}">{"Long" if p["long"] else "Short"}</span>'
    tag = "" if _may(p)["managed"] else '<span class="pftag">Not managed</span>'
    lev = f'<span class="lv">{ui.h(p["lev"])}× {p["mode"]}</span>' if p.get("lev") and p.get("mode") else (
        f'<span class="lv">{ui.h(p["lev"])}×</span>' if p.get("lev") else "")
    dex = f'<span class="dex">{ui.h(coin.split(":")[0])}</span>' if ":" in coin else ""
    known = all(p[k] is not WAIT for k in ("size", "entry", "mark"))
    #: ITS P&L FOLLOWS THE PRICE even while its orders are not read: no level then, and no gesture made of one
    live = _live({**p, **{k: None for k in ("stop", "target", "liq") if p[k] is WAIT}}, net) if known else ""
    if acts and known:
        live += _estimates(p)
    pnl = _fig(p["pnl"], lambda x: _usd(x, sign=True), f' class="{_tone(p["pnl"]) if p["pnl"] is not WAIT else ""}" data-pnl data-tone')
    roe = "" if p["roe"] is None or p["pnl"] is None else _fig(
        p["roe"], lambda x: ui.h(ui.signed_pct(x * 100)), f' class="{_tone(p["roe"]) if p["roe"] is not WAIT else ""}" data-pct data-tone')
    size = _fig(p["size"], lambda x: ui.h(_size(x)))
    cell = lambda name, body, cls="": f'<span role="cell" class="c {cls}" data-l="{name}">{body}</span>'     # noqa: E731
    menu = foot = ""
    if acts:
        off = "" if _may(p)["reduce"] else " disabled"
        menu = ('<span role="cell" class="c mn"><details class="lgm"><summary aria-label="Reduce or close" title="Reduce or close">'
                f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{ICON["exit"]}"></path></svg></summary><div class="lgmn">'
                f'<button type="button" data-lg="reduce"{off}>Reduce</button><button type="button" data-lg="close">Close</button>'
                "</div></details></span>")
        foot = (f'<button type="button" class="pfb" data-lg="reduce"{off}>Reduce</button>'
                '<button type="button" class="pfb cl" data-lg="close">Close position</button>')
    href = ui.h(p.get("href") or ui.asset_href(coin))
    word = "Long" if p["long"] else "Short"
    return (f'<div class="apr pfrow" role="row" data-coin="{ui.h(coin)}"'
            + (f' data-mark="{ui.h(p["mark"])}"' if p["mark"] not in (None, WAIT) else "")
            + (f' data-liq="{ui.h(p["liq"])}"' if p["liq"] not in (None, WAIT) else "") + f'{live}>'
            f'<button type="button" class="pf1" data-pos aria-haspopup="dialog">{ui.logo(coin)}<span class="l"><span class="a"><b>{short}</b>{dex}'
            f'{side}{tag}</span><span class="b">{size}{lev}<span class="by">{by}</span></span></span>'
            f'<span class="r">{pnl}{roe}</span></button>'
            f'<div class="pfd"><h2><span>{short}</span> {dex} <span>{word}</span></h2>'
            f'<span role="cell" class="c mk"><a href="{href}">{ui.logo(coin)}<b>{short}</b>{dex}</a>{side}{lev}{tag}<span class="by">{by}</span></span>'
            f'<span class="c sn" data-l="">{seen}</span>'
            + cell("Size", size + f'<i class="ph">{_fig(p["value"], _usd, " data-val")}</i>', "o6")
            + cell("Value", _fig(p["value"], _usd, " data-val"), "n10 cp") + cell("Entry", _fig(p["entry"], _px), "o2")
            + cell("Mark", _fig(p["mark"], _px, " data-px"), "o3") + cell("P&amp;L", pnl + roe, "o1")
            + cell("Liq. price", _fig(p["liq"], _px), "n10 o7")
            + cell("Stop", _level(p, "stop", acts), "o4")
            + cell("Target", _level(p, "target", acts), "o5") + menu + foot
            + f'<a class="pfb op" href="{href}">Open {short}</a></div><div class="sn">{seen}</div></div>')


def _size(x) -> str:
    q = abs(D(str(x))).normalize()
    return f"{q:,f}" if q >= 1000 else format(q, "f")


def pf_tab(fig: dict) -> str:
    """PORTFOLIO'S POSITIONS FOR AN ACCOUNT THAT TRADES HERE: each with its gestures."""
    modes, book = fig.get("modes") or {}, fig.get("book") or []
    return pf_table("".join(pf_row(dict(leveled(p, levels(p, book)), mode=modes.get(p["coin"])), net=fig.get("net", "test"), acts=True)
                            for p in fig.get("positions") or []), True)


def payload(fig: dict) -> dict:
    """WHAT THE PAGE PUTS IN PLACE (`ui.LIVE_JS`, `oiAccountDraw`): the bar's part, the button's list and its lines'
    count (`k`), the tab and its count (`n`), Portfolio's own table (`pf`)."""
    free, used = fig.get("available"), fig.get("used")
    return {"n": len(fig.get("positions") or []), "k": len(fig.get("positions") or []) + len(fig.get("orders") or []),
            "bar": bar(fig), "list": listing(fig), "tab": tab(fig), "pf": pf_tab(fig),
            #: THE ASSET PAGE'S TICKET FOOT (framing 106, lot 6): Available and Margin used, to the cent; unread, None
            "foot": {"available": _usd(free) if free is not None else None,
                     "used": _usd(used) if used is not None else None}}
