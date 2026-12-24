"""ONE PAGE PER ASSET — manual trade process mandate, revision 6, §0quinquies.7 and .8 (UX-M1 validated by Vincent,
2026-11-02; arbitrages G and L), lot 2.

Pump.fun's coin page: the Markets column it was opened from on the left; in the centre the header on one line (Mark and
its 24h change, 24h volume, open interest, funding and its APR, the next funding), the chart, then the tabs Data ·
Position · Orders · History; the Trade panel on the right. Rendered on demand by the approval service's desk, from the
latest capture and the asset's state — no page per asset written every minute. No Back, no trade number, no
explanatory text."""
from __future__ import annotations

import json as _json
from decimal import Decimal

from openinterests.market import chart
from openinterests.app import columns, market_data
from openinterests.app import ui
from .ui import h

D = Decimal
H4_MS = 4 * 3_600_000


# -- the header ----------------------------------------------------------------------------------------------------

def signal_line(strategy: "dict | None", now_ms: int) -> str:
    """A STRATEGY'S TRADE, UNDER THE HEADER (UX-M1 v2): its strategy and its signal's age — « Divergence fade · signal
    1 min ago · 47 h left » —, no end said where its version has none."""
    if not strategy:
        return ""
    from openinterests.app import trade_view
    parts = [h(strategy.get("name") or "")]
    if strategy.get("at"):
        age = max(0, now_ms - trade_view.ms_of(strategy["at"]))
        parts.append(f"signal {age // 60_000} min ago" if age < 3_600_000 else f"signal {age // 3_600_000} h ago")
    until = strategy.get("until")
    if until and not until.startswith("2100"):
        left = trade_view.ms_of(until) - now_ms
        if left > 0:
            parts.append(f"{left // 3_600_000} h left")
    return f'<div class="sigl">{" · ".join(p for p in parts if p)}</div>'


def funding_text(fr) -> tuple:
    """`(« 0.00125%/h », « 11.0% »)`: THE HOURLY FUNDING AND ITS APR, ONE FIGURE (audit of 2026-11-21: « 0.0012%/h »
    beside « 11.0% APR », and 0.0012 × 8760 is 10.5 %) — the rate with four decimals, more when four would not give
    the APR shown beside it (rate × 24 × 365, rounded as the APR is)."""
    apr, rate = columns.pct(fr * 24 * 365 * 100), D(str(fr)) * 100
    shown = rate
    for places in range(4, 30):
        q = rate.quantize(D(1).scaleb(-places))
        if columns.pct(q * 24 * 365) == apr:
            shown = q
            break
    return f'{"−" if shown < 0 else ""}{abs(shown)}%/h', apr


#: WHERE AN ASSET'S PANE READS THE REST OF MARKETS' FACTS (`columns.data`, `full`; the desk's `markets_facts`)
FACTS_PATH = "/api/markets/facts"


def head(coin: str, f: "dict | None", *, side: "str | None" = None, live_mark: bool = False, now_px=None,
         prev_day=None) -> str:
    """PUMP.FUN'S COIN HEADER: the asset and its pill while a trade holds it; Mark, live, with its 24h change; the 24h
    volume; the open interest; the funding per hour and its APR; the next funding's countdown — Hyperliquid pays every
    hour. A value not read: the placeholder. `prev_day`: the order network's previous day prices (`{coin: prevDayPx}`,
    `Service.display_prev_day`), read with `now_px`."""
    pill_ = pill(side)
    if f is None:
        stats = ui.skeleton("div", cls="kst")
    else:
        ch = (f.get("price_change") or {}).get("24h")
        if live_mark:
            #: THE CHANGE OF THE PRICE BESIDE IT, ON ITS OWN NETWORK (audit of 2026-11-21: « Testnet mark $295.81 −11.0% »
            #: where −11.0 % was Mainnet's): the order network's mid against its own previous day price, read together —
            #: either not read, no change, never another network's
            mid, base = (now_px or ({}, None))[0].get(coin), (prev_day or {}).get(coin)
            ch = None if mid is None or base is None else columns._change(D(str(mid)), D(str(base)))
        #: THE HEADER'S CHANGE AS MARKETS WRITES IT (`columns.value_text`; lot 2, seventh review): signed, never an arrow
        #: (Vincent, 2026-11-14) — « −3.2% », « +0.04% », « 0.00% » without a sign nor a colour once it rounds to nothing
        q = None if ch is None else columns.as_shown("price_change", ch)
        chg = ("" if ch is None else
               f'<span class="chg{" neg" if q < 0 else " zero" if q == 0 else ""}">{h(columns.value_text("price_change", ch))}</span>')
        fr = f.get("funding")
        #: THE HEADER'S FUNDING, ONE FIGURE IN WHITE (framing 106, DIRECTION §1.1: colour is for direction); its APR is
        #: Market data's second figure
        fund = "—" if fr is None else funding_text(fr)[0]
        #: THE ORDER NETWORK'S MARK, NEVER ANOTHER'S FIRST (review of the journeys, 2026-11-12: on Testnet the page drew
        #: Mainnet's capture, then the live Testnet price — two prices in two seconds, the P&L on the wrong one):
        #: `live_mark`, loading until the order network's own price arrives
        #: AT ONCE, THE MID THE DESK HAS JUST READ ON IT, dated (Vincent, 2026-11-15; `ui.seeded`, `now_px`)
        mark = (ui.seeded(now_px, coin) if live_mark
                else f'<span data-px>{h(ui.price_text(f["mark"]))}</span>')
        #: THE CHART'S NETWORK NAMED WITH ITS PRICE (Vincent, 2026-11-14): « Testnet mark » over the price while the page
        #: reads Testnet's; Mainnet's Mark bare, as Hyperliquid's strip (framing 106)
        said = '<em>Testnet mark</em>' if live_mark else ""
        #: MAINNET IS NEVER SHOWN (Vincent, 2026-11-22: « On n'affiche jamais "Mainnet" dans le produit »)
        #: THE 24H RANGE (framing 106, DIRECTION §1.1): the low and the high of the last 24 hourly candles, the live one
        #: included, read by the browser with Market data's own (`market_data.SCRIPT`); the dot the last price among them
        #: Loading, it shimmers; never read, the field leaves (a figure exact or none)
        rng = ('<div class="krg"><em>24h range</em><b class="rng oi-sk" aria-busy="true" data-range><span data-lo></span>'
               '<span class="rbar"><span class="rdot"></span></span><span data-hi></span></b></div>')
        stats = (f'<div class="kst"><div class="kmk">{said}<b class="big">{mark} {chg}</b></div>'
                 f'<div><em>24h volume</em><b>{h(ui.money_short(f["volume"]))}</b></div>'
                 f'<div><em>Open interest</em><b>{h(ui.money_short(f["oi"]))}</b></div>'
                 f'<div><em>Funding</em><b>{fund}</b></div>'
                 f'<div><em>Next funding</em><b data-funding>—</b></div>'
                 + rng + '</div>')
    #: WHERE ROOM IS SHORT, THE FOUR OTHER FIGURES BEHIND A CHEVRON (framing 88, lot 2), the header on one line
    fold = ('<button type="button" class="kfold" aria-expanded="false" aria-label="Market figures">'
            '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5"></path></svg></button>'
            if f is not None else "")
    #: ITS NAME FOR THE BROWSER TAB'S TITLE, which follows the price below it (framing 88, C20, `SCRIPT`'s `tabTitle`).
    #: THE NAME IN ITS OWN SPAN, IT YIELDS BEFORE THE PRICE DOES (framing 90, lot 2, UX reviews of 7c1d3e70 and bfdb43a3:
    #: the star's width took the room between the side's pill and the price on a phone): « -USD » first, then the ticker
    #: cut; its dex's badge always whole, after the quote (Vincent, 2026-12-09: « le petit XYZ aussi, il va après le USD »)
    dex = f'<span class="dex">{h(coin.split(":")[0])}</span>' if ":" in coin else ""
    return (f'<div class="dh pf" data-tab="{h(tab_name(coin))}"><div class="hrow">{star(coin)}{ui.logo(coin)}<div class="nm"><div class="name">'
            f'<span class="nmt"><span class="tk">{h(ui.short(coin))}</span><span class="usd">-USD</span>{dex}</span>'
            #: THE PAIR'S CHEVRON OPENS THE SEARCH (framing 106, Hyperliquid's market selector): the served palette
            f'<a class="nmchev" href="search.html" data-palette aria-label="Search markets">{CHEV}</a>{pill_}'
            f'</div></div>{stats}{fold}</div></div>')


def star(coin: str) -> str:
    """THE STAR LEFT OF THE LOGO (framing 90, lot 2, mock-ups validated 2026-12-09): the asset in the account's watchlist
    or not. The page is the market's, for anyone: drawn off, then set by the account's view (`SCRIPT`'s `starIn`); a
    visitor's tap asks to Connect, never writes."""
    return (f'<button type="button" class="wstar" data-coin="{h(coin)}" aria-pressed="false" '
            'aria-label="Add to watchlist"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.6l2.6 5.3 5.8.8'
            '-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z"></path></svg></button>')


def tab_name(coin: str) -> str:
    """THE ASSET AS THE BROWSER TAB NAMES IT (framing 88, C20, as Hyperliquid's « META (xyz) »): « BTC », « META (xyz) »."""
    return ui.short(coin) + (f" ({coin.split(':')[0]})" if ":" in coin else "")


def tab_title(coin: str, price=None) -> str:
    """THE ASSET PAGE'S TAB TITLE (framing 88, C20, Vincent 2026-12-08, as Hyperliquid's « 659.41 | META (xyz) |
    Hyperliquid »): « 659.41 | META (xyz) | Open Interests », the price as the header writes it without « $ »; before a
    price is read « META (xyz) | Open Interests »."""
    said = ui.price_text(D(str(price))).lstrip("$") if price is not None else ""
    return (f"{said} | " if said else "") + f"{tab_name(coin)} | {ui.TAB}"


def pill(side: "str | None") -> str:
    """THE HEADER'S WORD WHILE A TRADE HOLDS THE ASSET: « Long », « Short »; nothing without one, nor for an order resting
    (`ui.said`)."""
    side = ui.said(side)
    return (f'<span class="pill {"tag opill" if side == ui.ON_BOOK else "side short" if side == "Short" else "side"}">{h(side)}</span>'
            if side else "")


def side_of(word: "str | None", state: dict) -> "str | None":
    """THE HEADER'S WORD (§0septies.4; Vincent, 2026-11-10): an order without a position « On the book », as Markets says it;
    what Markets says of the market (`word`), else the asset's own trade's side."""
    #: A SIGNED ACCOUNT'S BLOCK READ NOW SAYS IT ALONE (scene S-A rehearsal, 2026-11-19): never Markets' word of a minute ago
    word = None if state.get("signed") else word
    return (ui.ON_BOOK if word == ui.ON_BOOK or (state.get("panel") == "prepared" and not state.get("is_strategy"))
            else word if word in ("Long", "Short")
            else _side_word(state) if state.get("panel") in ("prepared", "filled") else None)


def opened_tab(chosen, hist: str, position: str, rows) -> str:
    """THE TAB A PAGE OPENS ON: opened from the Journal, its History (independent review, objection 3); else its
    orders open while no position; else Positions, empty or not (framing 88, lot 2: the Data tab retired)."""
    return ("History" if chosen is not None and hist else "Orders" if not position and any(o["open"] for o in rows)
            else "Positions")


# -- the chart -----------------------------------------------------------------------------------------------------

def payload(coin: str, candles: list, *, draft: dict, price, now_ms: int, net: str) -> dict:
    """THE CHART OF AN ASSET: its 4h candles kept, if any — else the browser reads them from Hyperliquid —, and the
    preparation's prices as the trade page draws a plan's: Entry (a limit, dashed until it is on the book; Market's
    bound), Stop, Target, their box once the three are set."""
    bars = [{"time": k["t"] // 1000, "open": float(k["o"]), "high": float(k["h"]), "low": float(k["l"]),
             "close": float(k["c"]), **({"volume": float(k["v"])} if "v" in k else {})}
            for k in candles if k["t"] + H4_MS <= now_ms]
    stop = float(draft["stop"]) if draft.get("stop") else None
    target = float(draft["target"]) if draft.get("target") else None
    entry = (float(draft["entry"]) if draft.get("kind") == "limit" and draft.get("entry")
             else float(price) if draft.get("kind") == "market" and price is not None else None)
    complete = None not in (entry, stop, target)
    held = []

    def named(word, key):
        """A PRICE CHOSEN SAYS ITS ORIGIN ON ITS LINE (D2, Vincent 2026-11-07): « Entry · Fib 50% · 4H »."""
        frm = str(draft.get(f"{key}_from") or "")
        return f"{word} · " + " · ".join(frm.split(" · ")[:2]) if frm else word
    if entry is not None and draft.get("kind") == "limit":
        held.append({"price": entry, "title": "Entry", "color": "#58a6ff", "role": "limit", "name": named("Entry", "entry")})
    #: EACH LINE SAYS WHAT IT IS (Vincent's test, 2026-11-03: « afficher un petit code qui dit stop loss ou target »)
    if stop is not None:
        held.append({"price": stop, "title": "Stop", "color": "#F0616D", "name": named("Stop loss", "stop")})
    if target is not None:
        held.append({"price": target, "title": "Target", "color": "#3DD68C", "name": named("Target", "target")})
    ref = entry or (float(price) if price is not None else (bars[-1]["close"] if bars else 1.0))
    return {"coin": coin, "mode": "pre", "bars": bars, "tf": "4H", "tf_s": 14400,
            "stop": stop if complete else None, "target": target if complete else None, "target_kind": "price",
            "entry": entry if complete else None, "entry_label": "Entry", "limit": None,
            #: THE BOX FROM THE CANDLE FORMING NOW, whatever candles the browser reads (none kept here)
            "from": now_ms // H4_MS * H4_MS // 1000, "dec": chart.price_decimals(D(str(ref))),
            "levels": [], "keys": [], "abc": [], "fills": [], "net": net, "held": held, "legend": True,
            #: ITS INDICATORS (framing 74, lot 2): EMA 20 · 50 · 200 under « Indicators »
            "indicators": True}


# -- the tabs ------------------------------------------------------------------------------------------------------

#: POSITIONS FIRST (framing 74, lot 1; Vincent, 2026-11-27): the account's positions under the chart, where Hyperliquid
#: and Bybit show them — Orders and History the asset's. THE DATA TAB RETIRED (framing 88, lot 2): the Market data column
#: says the market; ON A NARROW SCREEN, where the column has no room, it is the first tab (`market_data.SCRIPT` moves it
#: in), its button hidden where the column shows
TABS = ("Market data", "Positions", "Orders", "History")
EMPTY = {"Positions": "No open positions", "Orders": "No open orders", "History": "No trades yet"}
#: THE WORDS OF THE TWO STEPS (Vincent, 2026-11-02, on UX-M2: « Place order » rather than « Approve trade »): the
#: preparation is reviewed, then its order placed — market or limit, Hyperliquid's own word; a wait keeps its own
REVIEW, PLACE = "Review order", "Place order"
#: A BETA ACCOUNT'S ONE STEP BEFORE ITS FIRST ORDER (trading plan, lots L1, L2; UX-B1 sheet 03): its press
ENABLE = "Enable trading"
#: ITS SIGNED GESTURES UNDER WAY, SAID BY THEIR BUTTON (Vincent, 2026-11-18)
PLACING, CLOSING = "Placing order…", "Closing…"
#: ITS NEW ENTRIES PAUSED, ON EVERY MARKET'S TICKET (mandate §6.6; UX-B1 10), WHY BEHIND ITS ⓘ (`orders.relay.PAUSED`)
PAUSED, NO_STOP = "New orders paused", "A position has no stop"
#: A READ THAT FAILED, IN ITS OWN WORDS (`Desk._circuit`, « Testnet could not be read »): said by the button
UNREAD = "could not be read"
#: AN ACCOUNT NOT READ WHOLE (`relay.Unseen`) UNDER R8, WHICH HAS NO PAUSE (adversarial review of R8's final text,
#: finding 2): its entries refused, its true cause said — never « New orders paused », « A position has no stop »
ACCOUNT_UNREAD = "The account " + UNREAD
#: A LEVEL NOT SET, SAID BY THE BUTTON (manual-trade mandate §1.3: « désactivé sans stop ou sans Target, motif court »;
#: live on Testnet, 2026-11-19: a Limit without its Target, « Place order » greyed with no word) — the first row missing
SET_ENTRY, SET_STOP, SET_TARGET = "Set an entry", "Set a stop", "Set a target"
#: A SIGNED LIMIT'S ONE UNCOVERED CASE SAID (mandate amendment 3.2 point 3; UX-B1 05), behind the ⓘ of its Order line
LIMIT_TIP = "A rest filled after the stop closed the position has no stop"
#: ITS STOP WHILE A LIMIT FILLS IN PART (§6.3; UX-B1 09)
AFTER_ENTRY = "After the entry · cancel the rest first"
#: AN ENTRY INTERRUPTED, ITS STOP STILL RESTING (§6.2; UX-B1 11)
RESTING_STOP = "Until removed, its stop acts on any {} position"


def spot_market(coin: "str | None") -> bool:
    """A BINANCE SPOT MARKET FOR THE COIN, as the facts pass reads it (Markets' section included, framing 83): the Pressure
    question's test, Markets' — its reading weighs the spot share against Binance spot's own volume
    (`readings.SPOT_FLOOR`), so a market Coinbase alone reads shows its CVD Spot in Markets, named « Coinbase », and has
    no Pressure question, as before."""
    if not coin:
        return False
    from openinterests.market import binance
    return binance.facts_spot_symbol(coin) is not None


def tabs(panels: dict, *, active: str = "Positions", counts=None) -> str:
    """THE TRADE UNDER THE CHART (Vincent, 2026-11-02, pump.fun's and Hyperliquid's coin page): Positions · Orders ·
    History, a count beside a tab that holds something; nothing written where there is nothing. The tabs stay beside
    the trade block (Vincent, 2026-11-05: never asked to remove them)."""
    counts = counts or {}
    bar = "".join(f'<button type="button" data-tab="{t}" class="{"on" if t == active else ""}'
                  + (' mdt' if t == "Market data" else "") + f'">{t}'
                  + (f'<span class="tc">{counts[t]}</span>' if counts.get(t) else "") + "</button>" for t in TABS)
    #: AN EMPTY TAB SAYS SO IN THE RIGHT COLUMN (framing 90, C26, review of bd317f9c, M1), one line (`EMPTY`, its CSS)
    body = "".join(f'<div class="bpanel" data-panel="{t}"'
                   + (f' data-empty="{EMPTY[t]}"' if t in EMPTY else "")
                   + f'{"" if t == active else " hidden"}>{panels.get(t, "")}</div>' for t in TABS)
    fold = '<button type="button" class="bfold" aria-label="Open"><svg viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"/></svg></button>'
    return f'<div class="btabs">{bar}{fold}</div>{body}'


#: THE PHONE'S THREE TABS UNDER THE HEADER (framing 106, DIRECTION §1.2, Hyperliquid's Chart · Order Book · Trades): the
#: chart, Market data, the account's Positions, Orders and History; hidden on a computer, where the three stand side by side
PHONE_TABS = (("chart", "Chart"), ("md", "Market data"), ("pos", "Positions"))


def phone_tabs(on: str = "chart") -> str:
    """The phone's tab bar, `on` the tab shown (`SCRIPT` switches the grid's `data-pt`)."""
    return ('<div class="dtabs3" role="tablist">' + "".join(
        f'<button type="button" role="tab" data-pt="{k}" aria-selected="{"true" if k == on else "false"}">{n}</button>'
        for k, n in PHONE_TABS) + "</div>")


# -- the trade panel, a preparation ----------------------------------------------------------------------------------

def missing_level(d: dict) -> "str | None":
    """THE FIRST LEVEL A PREPARATION LACKS, IN THE TICKET'S ORDER (`SET_ENTRY`, `SET_STOP`): a Limit's entry, the stop;
    None, every one set. THE TARGET OPTIONAL (framing 74, lot 4A: « Set a target » gone — R7 never requires one); THE
    STOP TOO UNDER R8 (lot 4B, `revision.stop_optional`: « Set a stop » gone — the size typed then decides, `sizing`)."""
    from openinterests.orders.revision import stop_optional
    return next((w for k, w in (("entry", SET_ENTRY), ("stop", SET_STOP))
                 if not d.get(k) and (k != "entry" or d.get("kind") == "limit")
                 and (k != "stop" or not stop_optional())), None)


def blocked(why) -> "tuple | None":
    """WHAT BLOCKS THE ORDER, SAID BY ITS BUTTON (Portfolio mandate rev. 3 §1.6), `(label, href or None)`: no risk yet
    (its Risk line says « Set › »); a leverage chosen whose liquidation comes before the stop; the free margin short;
    new orders paused; a forced risk above the max loss; the size the rule gives under Hyperliquid's minimum, or rounding
    to zero; a level not set — a Limit's entry, the stop, the Target —; a read that failed (scene S-A, 2026-11-19: no quote and « Place order » greyed without a word). A
    profile not complete or a volatility not read never blocks it (Vincent, 2026-11-10). Any other refusal keeps its
    sentence (None)."""
    from openinterests.execution import margin as mg
    from openinterests.account import profile
    from openinterests.orders import sizing
    w = str(why or "")
    if w.endswith(sizing.UNDER_MINIMUM):
        return f"Under Hyperliquid's ${sizing.MIN_NOTIONAL_USD:,.0f} minimum", None
    if w.endswith(sizing.ROUNDS_TO_ZERO):
        return "Size rounds to zero", None
    if w.endswith(UNREAD):
        return w[:1].upper() + w[1:], None
    if w in (SET_ENTRY, SET_STOP, SET_TARGET, sizing.NO_SIZE):
        return w, None
    if w == mg.NO_LEVERAGE:
        #: NO STOP, NO LEVERAGE CHOSEN NOR READ (lot 4B, R8 §2.3 proposed): no order, said by the button
        return "Set leverage", None
    if w == profile.NO_RISK:
        return PLACE, None
    if w.startswith(mg.LIQUIDATION_FIRST):
        return mg.LIQUIDATION_FIRST, None
    if mg.figures(w) is not None or "free margin" in w:
        return "Insufficient margin", None
    if w == PAUSED or w.endswith(("orders are off", "orders are not authorized")):
        return PAUSED, None
    if w.startswith("Max $"):
        return w, None
    return None


def size_refused(label: str) -> bool:
    """A REFUSAL THE SIZE DECIDES (`blocked`'s labels): above the max loss or the trading capital, under Hyperliquid's
    minimum, rounding to zero, the margin short — the ones a smaller or the Profile's size answers."""
    return label.startswith(("Max $", "Under Hyperliquid's")) or label in ("Size rounds to zero", "Insufficient margin")


def risk_sheet(fig: dict, d: dict, coin: "str | None" = None) -> str:
    """THE RISK SHEET (§1.6): a dollar amount for this trade, the Profile's and the max loss in one gesture each; above
    the max, Confirm says « Max $x », greyed. The Profile is unchanged."""
    shown = (d.get("risk") and f"{D(str(d['risk'])):f}") or (fig.get("risk_auto") or "").lstrip("$").replace(",", "")
    q = fig.get("quote") or {}
    if d.get("size") and q.get("qty") and q.get("limit_px"):
        #: A SIZE TYPED: ITS RISK AT THE QUOTE, EXACT (Codex adversarial, 2026-11-19: never the Profile's beside it, and a
        #: Confirm unchanged keeps the size)
        shown = format((D(str(q["qty"])) * abs(D(str(q["limit_px"])) - D(str(q["stop"])))).normalize(), "f")
    chips = "".join(f'<button type="button" class="rkc" data-rk="{h(v)}">{h(v)}</button>'
                    for v in (fig.get("risk_auto"), fig.get("risk_max")) if v)
    mx = (fig.get("risk_max") or "").lstrip("$").replace(",", "")
    #: SIZE AND RISK LINKED (Vincent, 2026-11-19): the size its amount gives, said on one row as it is typed
    at = _size_inputs(fig, coin)
    size = (f'<div class="srow rkd"><span>Size</span><b>{h(_size_text(fig, coin))}</b></div>' if at else "")
    return (f'<div class="rkf"><input id="oirk" inputmode="decimal" value="{h(shown)}" data-v0="{h(shown)}" '
            f'data-max="{h(mx)}" data-auto="{h((fig.get("risk_auto") or "").lstrip("$").replace(",", ""))}"{at}>'
            f'<span>$</span></div>'
            f'<div class="rkcs">{chips}</div>{size}<div class="rkgo"><button type="button" class="rkx" data-close>Cancel</button>'
            f'<button type="button" class="rkok go" data-close{"" if shown else " disabled"}>Confirm</button></div>')


def _size_inputs(fig: dict, coin: "str | None", target=None) -> str:
    """WHAT THE PAGE COMPUTES A SIZE OR ITS RISK WITH, exactly as the quote one press sends (`quotes.quote`): its limit
    (`px`) — before any quote, the block's price —, the distance from it to the stop (`dist`), the asset's size decimals
    (`szd`), the trading capital (`cap`, the value a size is bounded by), the coin; nothing without a price and a stop."""
    q = fig.get("quote") or {}
    px, stop = (q.get("limit_px"), q.get("stop")) if q.get("limit_px") else (fig.get("at"), fig.get("stop"))
    #: WITHOUT A STOP (framing 74, lot 4B): the size and its value, no distance — no risk to say
    if not (coin and px and (stop or fig.get("unstopped")) and fig.get("szd") is not None):
        return ""
    px = D(str(px))
    dist = abs(px - D(str(stop))) if stop else None
    if dist is not None and not dist:
        return ""
    cap = f' data-cap="{h(format(D(str(fig["cap"])).normalize(), "f"))}"' if fig.get("cap") else ""
    #: `data-spx`, NEVER `data-px`: `[data-px]` is a price shown, which the live prices write and withdraw (`ui.LIVE_JS`) —
    #: the size field read as one took the price as its text and the absent mark (`abs`), hidden (CI on 5efce855)
    #: THE P&L BESIDE THE STOP AND THE TARGET, THE POSITION'S RULE (framing 88, C17: « −$0.52 » in the ticket, « −$0.50 »
    #: in the position for one stop — the ticket counted from the quote's limit, the book + 0.2 %, the position from its
    #: entry): from the ticket's price, a Market's price now, a Limit's entry (`fig["at"]`), following the size as it is
    #: typed (`data-hdist`, `data-tdist`); the quote's limit stays what a risk typed is sized with (`data-dist`)
    at = D(str(fig.get("at") or px))
    hdist = abs(at - D(str(stop))) if stop else None
    gain = abs(at - D(str(target))) if target else None
    return (f' data-spx="{h(format(px.normalize(), "f"))}"'
            + (f' data-dist="{h(format(dist.normalize(), "f"))}"' if dist is not None else "")
            + (f' data-hdist="{h(format(hdist.normalize(), "f"))}"' if hdist else "")
            + (f' data-tdist="{h(format(gain.normalize(), "f"))}"' if gain else "")
            + f' data-szd="{int(fig["szd"])}" data-coin="{h(ui.short(coin))}"{cap}')


def _size_text(fig: dict, coin: str) -> str:
    """The Size line's words: « 82.1 AVAX · $837 » (its value at the price the block estimates)."""
    return f'{fig["qty"]} {ui.short(coin)} · {fig["value"]}' if fig.get("qty") else "—"


#: THE TICKET'S ROWS AFTER ITS ENTRY, IN ITS ORDER (framing 74, lot 4, §4.4; framing 88 §6: the leverage first, before
#: the entry, no Risk row — the risk beside the stop): the size, the stop and the Target, the figures, the estimated
#: liquidation; THEN THE MARGIN AND HYPERLIQUID'S FEES (framing 106, lot 6, `ticket-review-1280`: Hyperliquid's own two
#: rows), last before the button
TICKET_ROWS = ("Size", "Stop", "Target", "RR", "Funding", "Liq. price", "Margin", "Fees")
#: THE ORDER'S TWO KINDS, ONE WORD EACH (framing 106, DIRECTION §4.2 and §7: « Market buy » and « Limit buy » become
#: « Market » and « Limit », the side said one line above)
KINDS = ("Market", "Limit")
#: A FIGURE NOT VALUED YET, HYPERLIQUID'S WORD (framing 106, lot 6, round 3: `N/A` in the ticket's figures)
NA = '<span class="dash">N/A</span>'
#: HYPERLIQUID'S MAKER FEE ON ITS OWN DEX (verified 2026-08-31, CLAUDE.md: taker 0.045 %, maker 0.015 %); the taker's is
#: `orders.fees.BASE_TAKER`
MAKER = Decimal("0.00015")


def fees_text(coin: str) -> str:
    """THE FEES ROW (framing 106, lot 6, `ticket-review-1280`: « 0.045% / 0.015% », Hyperliquid's taker and maker):
    Hyperliquid's own dex's rates; a builder's dex (`dex:COIN`) has its own, not read here: `N/A`, never the base rate
    said as its own."""
    from openinterests.orders.fees import BASE_TAKER
    if ":" in (coin or ""):
        return NA
    pct = lambda r: f"{(r * 100).normalize():f}%"                                    # noqa: E731
    return f"{pct(BASE_TAKER)} / {pct(MAKER)}"


def margin_text(fig: dict) -> str:
    """THE MARGIN THE ORDER HOLDS (framing 106, lot 6, `ticket-review-1280`: « $225.72 » = 0.050 × $45,143 ÷ 10): its
    size × the ticket's price ÷ the leverage in force, to the cent; `N/A` without a size, a price or a leverage. It
    follows the size as it is typed (`data-mg`, `SCRIPT`'s `szShow`)."""
    from decimal import ROUND_HALF_UP
    try:
        qty, at, lev = D(str(fig["qty"])), D(str(fig["at"])), int(fig["lev"])
    except (KeyError, TypeError, ValueError, ArithmeticError):
        return NA
    if lev <= 0:
        return NA
    return f"${(qty * at / lev).quantize(D('0.01'), ROUND_HALF_UP):,}"


def size_field(state: dict, fig: dict, d: dict, limit: bool, est: bool = False) -> str:
    """THE SIZE, TYPED IN PLACE (framing 74, lot 4, §4.4; Vincent, 2026-11-27: « l'ordre du bloc de trade comme
    Hyperliquid : la taille et le prix d'entrée d'abord »): the Size sheet's field in the row — the size in the coin, or
    in USDC (its two units, a tap, « la même bascule »), its value or its size beside it as it is typed —, on a
    ticket with or without its stop. Left (Enter, or the field left), it is kept for this trade (`manual.save_draft`
    `size`, as the sheet's Confirm kept it): with a stop its risk forced at each quote (R6 §2.2), « Max $x » on the button
    above the max loss or the trading capital, as before; without a stop (R8) the size itself. The size shown is the
    quote's, else the one typed; nothing typed, empty. What the page computes it with: `_size_inputs` (the quote's limit,
    else the ticket's price — a Market's the price now, a Limit's its entry)."""
    coin = state["coin"]
    q = fig.get("quote") or {}
    shown = fig.get("qty") or d.get("size") or ""
    value = (f'{fig["value"]}' if fig.get("qty") and fig.get("value") else "")
    attrs = _size_inputs(fig, coin, d.get("target"))
    if not attrs:
        #: NO FIGURES YET (a stop not set under R7, or no price read): the ticket's own price — a Market's the price now,
        #: a Limit's its entry — so the value is said as it is typed; the asset's step decided by the server's figures
        px = d.get("entry") if limit else (q.get("limit_px") or fig.get("at") or state.get("now"))
        try:
            px = D(str(px)) if px else None
        except ArithmeticError:
            px = None
        attrs = (f' data-spx="{h(format(px.normalize(), "f"))}"' if px else "") + f' data-coin="{h(ui.short(coin))}"'
    mx = (fig.get("risk_max") or "").lstrip("$").replace(",", "")
    off = " disabled" if state.get("visitor") else ""
    #: A VISITOR'S FIELD EMPTY, NO « 0 » IN IT (framing 106, `signedout-1280`; Vincent, 2026-12-22: « il y a un bug au
    #: niveau du champs Size non ? »): nothing to type there before Connect
    hint = "" if off else ' placeholder="0"'
    #: THE SIZE QUOTED, EXACT, KEPT WITH THE VALUE SHOWN until it is edited (Codex adversarial: a value rounded read back as
    #: another size at the first unit switch)
    kept = f' data-q="{h(shown)}" data-qv="{h(shown)}"' if shown else ""
    field = (f'<input id="oiszi" inputmode="decimal" autocomplete="off"{hint} aria-label="Size" '
             f'value="{h(shown)}" data-v0="{h(shown)}"{kept} data-max="{h(mx)}" data-u="coin"{attrs}{off}>'
             f'<em class="szv">{h(value)}</em>'
             f'<span class="szus"><button type="button" class="szu2" data-u="coin" aria-pressed="true"{off}>'
             f'{h(ui.short(coin))}</button><button type="button" class="szu2" data-u="usd" aria-pressed="false"{off}>'
             'USDC</button></span>')
    #: ITS VALUE ESTIMATED AT THE PRICE NOW, SAID BESIDE « SIZE » (GO of review 85), never « ≈ » before it
    #: NO ⓘ IN THE TICKET (framing 88, C17, Vincent 2026-12-08: « Tu mets des i partout »)
    return _hr("Size", field, "szf", attrs=' data-row="size"').replace(
        'class="hr"', 'class="hr ef szr"', 1)


def size_gauge(fig: dict, d: dict, state: dict) -> str:
    """THE SIZE GAUGE UNDER THE SIZE ROW (framing 88, C15, Vincent 2026-12-08: « un peu comme Hyperliquid : une sorte de
    jauge […] max, 50 %, 25 % »): Hyperliquid's drawing — a track from 0 to 100 %, its marks at 25, 50, 75 and 100 %, the
    percentage in a box at its right —; its 100 % the largest size the ticket accepts, served (`web_decide._gauge`:
    `sizing.size_at` unforced, bounded by the margin). Moved, it types the size (`SCRIPT`, `sgSet`): never a bound of its
    own, the quote judges that size as any size typed. ALWAYS THERE, NO ⓘ (framing 88, C17, Vincent 2026-12-08: « Ça, ça
    doit être toujours le même bloc » ; « il y a encore le i à côté de la barre de max size »): without a 100 % served —
    the free margin unread, a dex whose collateral is not USDC —, drawn at 0 %, disabled; never a 100 % made up. A
    VISITOR'S TOO (framing 106, `signedout-1280`; Vincent, 2026-12-22: « je ne vois pas le slider »): no account, no
    100 %, the same drawing at 0 %."""
    top = fig.get("size_max")
    #: HYPERLIQUID'S FIVE STOPS (framing 106, lot 6, `ticket-review-1280`): 0, 25, 50, 75 and 100 %
    if not top:
        marks = "".join(f'<b class="sgk" style="left:{k}%"></b>' for k in (0, 25, 50, 75, 100))
        return (f'<div class="sgz off"><div class="sgt" style="--p:0%"><i class="sgf"></i>{marks}<span class="sgh"></span>'
                '<input type="range" class="sgr" min="0" max="100" step="1" value="0" disabled '
                'aria-label="Size, share of the largest accepted"></div><span class="sgp"><b>0</b>%</span></div>')
    pct = int(fig.get("size_pct") or 0)
    #: THE FIGURE NEVER STOPS AT 100 % (framing 106, round 3: « Slider says 100 % for 113 % » — dev 3, copy 5, PM 5): a
    #: size over the largest accepted says its own share, « 113% » in `down`; the knob stops at the end
    said = over_pct(fig) or pct
    marks = "".join(f'<b class="sgk{" on" if pct >= k else ""}" style="left:{k}%"></b>' for k in (0, 25, 50, 75, 100))
    coin = ui.short(state["coin"])
    auto = ' data-sauto="1"' if fig.get("size_max_auto") else ""
    return (f'<div class="sgz{" over" if said > 100 else ""}" data-smax="{h(top)}" data-sby="{h(fig.get("size_max_by") or "")}"{auto}>'
            f'<div class="sgt" style="--p:{pct}%"><i class="sgf"></i>{marks}<span class="sgh"></span>'
            f'<input type="range" class="sgr" min="0" max="100" step="1" value="{pct}" '
            f'aria-label="Size, share of the largest accepted" aria-valuetext="{said}% · max {h(top)} {h(coin)}"></div>'
            f'<span class="sgp"><b>{said}</b>%</span></div>')


def over_pct(fig: dict) -> "int | None":
    """A SIZE OVER THE GAUGE'S 100 %, ITS OWN SHARE (framing 106, round 3: « the figure says `113%` in `down`, the knob
    stops at the end »): the size × 100 ÷ the largest accepted, rounded half up as the gauge's (`web_decide._gauge`, which
    stops at 100); None at 100 % or under, or without both figures."""
    from decimal import ROUND_HALF_UP
    try:
        qty, top = D(str(fig["qty"])), D(str(fig["size_max"]))
    except (KeyError, TypeError, ArithmeticError):
        return None
    if top <= 0:
        return None
    raw = int((qty * 100 / top).to_integral_value(rounding=ROUND_HALF_UP))
    return raw if raw > 100 else None


def _stop_risk(fig: dict, d: dict, state: dict) -> str:
    """THE RISK BESIDE THE STOP (framing 88 §6, Vincent 2026-12-08: « si on affiche le risk à côté du champ stop, on le
    voit »): « −$50.00 », the size × the distance to the stop — the quote's —, following the size as it is typed
    (`data-rv`); « · max » when the trading capital lowers a risk confirmed (its reason behind the Stop's ⓘ); a click
    opens the Risk sheet (C16). Without a stop, nothing; a risk not yet said, « Risk › » opens the same sheet. THE RISK
    PROFILE NOT COMPLETE, « Set my risk » before it (Vincent, 2026-11-10: one click to fill it, never a block)."""
    pill = ""
    if ui.risk_incomplete():
        #: AND BACK TO THE PAGE AS IT WAS (Vincent, 2026-11-16: « retrouver exactement l'idée consultée »): `data-back`
        pill = f'<a class="srk" data-back href="/portfolio/risk/set/?from={h(ui.asset_href(state["coin"]))}">Set my risk</a>'
    if not d.get("stop"):
        return pill
    sheet = ui.sheet("oirisk", "Risk", risk_sheet(fig, d, state["coin"]))
    if fig.get("risk"):
        #: THE POSITION'S RULE AND STYLE (framing 88, C17): the size × the distance from the ticket's price to the stop
        at = fig.get("at")
        lost = (abs(level_pnl(fig["qty"], at, d["stop"], short=False)) if fig.get("qty") and at else None)
        said = (f"−${lost:,}" if lost is not None else f'−{fig["risk"]}') + (" · max" if fig.get("capped") else "")
        return (pill + f'<button type="button" class="hat rkhat" data-sheet="oirisk" aria-expanded="false">'
                f'<span data-rv>{h(said)}</span></button>' + sheet)
    if fig.get("forced") or fig.get("risk_max") or fig.get("no_risk"):
        #: NO RISK SAID YET — no max loss set, a size refused —: the sheet still reached, the amount typed there
        return pill + '<button type="button" class="hat rkhat set" data-sheet="oirisk">Risk<i>›</i></button>' + sheet
    return pill


def _target_gain(fig: dict, d: dict) -> str:
    """THE GAIN AT THE TARGET BESIDE IT (framing 88, maquettes v8c): « +$100.03 », the size × the distance from the
    ticket's price to the Target, the position's rule (C17), following the size as it is typed (`data-tv`); nothing
    without a size or a Target."""
    at = fig.get("at")
    if not (d.get("target") and fig.get("qty") and at):
        return ""
    gain = abs(level_pnl(fig["qty"], at, d["target"], short=False))
    return f'<em class="hat pos" data-tv>+${gain:,}</em>'


def level_pnl(qty, at, level, *, short: bool) -> D:
    """THE P&L AT A LEVEL, THE TICKET'S AND THE POSITION'S ONE RULE (framing 88 §6, C17): the size × the distance from
    the price it is counted from to the level, signed by the side, to the cent — no fee, as the ticket says it."""
    return ((-1 if short else 1) * D(str(qty)) * (D(str(level)) - D(str(at)))).quantize(D("0.01"))


def level_hat(qty, at, level, *, short: bool) -> str:
    """A POSITION'S P&L BESIDE ITS STOP OR ITS TARGET (framing 88, C17, Vincent 2026-12-08: « une fois que j'ai passé
    l'ordre, pourquoi je ne vois plus, à côté de stop et target, le PNL ? »): the ticket's figure at the same place,
    red when lost, green when gained; at the entry « $0.00 », no sign, in the text's colour (`111-raise-stop`)."""
    x = level_pnl(qty, at, level, short=short)
    return f'<em class="hat {"neg" if x < 0 else "pos" if x else "nil"}">{"−" if x < 0 else "+" if x else ""}${abs(x):,}</em>'


def lev_sheet(lev: int, auto, top: int) -> str:
    """THE LEVERAGE SHEET, AS HYPERLIQUID'S « ADJUST LEVERAGE »: the leverage in force in a field and on a slider, from
    1× to the asset's maximum on Hyperliquid; Confirm keeps it for this trade — the margin rule's clears the choice."""
    return (f'<div class="rkf"><input id="oilv" inputmode="numeric" value="{int(lev)}" data-max="{int(top)}" '
            f'data-auto="{"" if auto is None else int(auto)}"><span>×</span></div>'
            f'<input id="oilvr" class="lvr" type="range" min="1" max="{int(top)}" step="1" value="{int(lev)}">'
            '<div class="lvb"><span>1×</span><span>' + f'{int(top)}×</span></div>'
            '<div class="rkgo"><button type="button" class="rkx" data-close>Cancel</button>'
            '<button type="button" class="lvok go" data-close>Confirm</button></div>')


def _hr(k: str, v: str, cls: str = "", attrs: str = "", tip: str = "") -> str:
    """A ROW: its name — and `tip`, a ⓘ beside the name, never before the figure (Vincent, 2026-11-30) — then its value."""
    return f'<div class="hr"{attrs}><span>{k}{ui.info(tip) if tip else ""}</span><b class="{cls}">{v}</b></div>'


#: THE TICKET'S FIGURES GROUP (framing 106, DIRECTION §4.2, 5): its rows, values only, no hairline between them
FIGURES = ("RR", "Funding", "Liq. price", "Margin", "Fees")


def _gr(k: str, v: str, cls: str = "", attrs: str = "") -> str:
    """A ROW OF THE FIGURES GROUP (`FIGURES`): a row as `_hr`'s, marked `g`."""
    return _hr(k, v, cls, attrs).replace('class="hr"', 'class="hr g"', 1)


#: A FIGURE ESTIMATED, SAID BESIDE ITS NAME, NEVER BY A SIGN BEFORE IT (Vincent, 2026-12-01, GO of review 85: « supprimer
#: les symboles ≈ du ticket tout en conservant une distinction explicite entre valeurs estimées et certaines »): a
#: Market's RR and value, a limit's figures at the price it already reaches — read at the price now
EST_TIP = "Estimated at the price now"


def _estimated(limit: bool, at_quote: bool = False) -> bool:
    """A FIGURE READ AT THE PRICE NOW: a Market's, or a limit's at a price it already reaches."""
    return not limit or bool(at_quote)


DASH = '<span class="dash">—</span>'


#: THE MENU'S CHEVRON, DRAWN, CENTRED ON ITS PRICE (Vincent's test, 2026-11-03: « la petite icône n'est pas alignée »)
CHEV = ('<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" '
        'stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def funding_row(rate, fig: dict, direction) -> str:
    """AS HYPERLIQUID SAYS IT (Vincent, UX-I2: « un montant rouge ou vert en fonction du signe »): « −$5.04/day » red when
    paid, « +$0.09/day » green when received — the hourly rate × 24 × the order's value, a long paying a positive rate, a
    short a negative one. ALWAYS ITS ROW (framing 88, C17: the same lines in every state): « — » without the rate or a
    size."""
    if rate is None or not fig.get("qty") or not fig.get("value"):
        return _gr("Funding", NA)
    value = D(str(fig["value"]).replace("$", "").replace(",", ""))
    day = D(str(rate)) * 24 * value
    pays = (day > 0) == (direction == "long") and day != 0
    usd = abs(day).quantize(D("0.01"))
    #: « FUNDING » ON BOTH NETWORKS (Vincent, 2026-11-22: « Le champ Mainnet Funding doit s'appeler seulement Funding »)
    return _gr("Funding", f'{"−" if pays else "+"}${usd:,}/day', "neg" if pays else "pos")


#: THE ⓘ OF A LIMIT BORN FROM AN IDEA (framing 61 §5.2, §5.7, C1): its written limits, in the ticket
IDEA_ORDER_TIP = "Cancelled at the end of the idea · not while the app is stopped"
IDEA_STOP_TIP = "With the order · a partial fill is protected by the app, not while it is stopped"


#: `asset.ticket.no_target`'s ⓘ (COPY.md §2, round 5): why the Target a press left empty is « None above » or « below »
NO_TARGET_TIP = "No previous day, week or month high or low"


def spot_card(spot: "dict | None") -> str:
    """THE LIVE EVENT'S CARD ABOVE LONG / SHORT (epic-spotting-notifications, story 7.3; COPY.md `asset.chip`,
    `asset.ticket.set`, `asset.chip.ended`; framing 106's rows, BUILD-NOTES « Build order and spotting 7.3 »): the
    event's line and its close time UTC, then « Set Long stop & target » in the side's colour — the side the ticket's
    own; hidden once a press set this side. Ended: « Ended » with its end, no button and no text in its place; after a
    press found it ended, the button's place kept empty at its height (`spot-ended-at-press`). Nothing on the chart."""
    if not spot:
        return ""
    side = spot.get("side")
    coin = spot.get("coin")
    who = f'{ui.logo(coin)}<b class="spn">{ui.name(coin)}</b>' if coin else ""
    head = (f'<div class="spr"><span class="spw">{who}</span><span class="spt">{h(spot["time"])}</span></div>'
            f'<div class="spl">{h(spot["line"])}</div>')
    if spot.get("ended"):
        act = '<span class="spb gap" aria-hidden="true"></span>' if spot.get("gap") else ""
    elif side not in ("long", "short"):
        #: NO SIDE KNOWN (a funding flip on a ticket that draws none): no button, never a side made up
        act = ""
    else:
        #: THE SIDE THE BUTTON SAYS IS THE SIDE ITS PRESS WRITES (`data-side`, review of 9a06df9a)
        word = "Short" if side == "short" else "Long"
        act = (f'<button type="button" class="spb {"s" if side == "short" else "l"}" data-side="{side}" data-spotfill'
               f'{" hidden" if spot.get("set") else ""}>Set {word} stop &amp; target</button>')
    return (f'<div class="spc{" ended" if spot.get("ended") else ""}" data-spot="{h(spot["id"])}">'
            f'{head}{act}</div>')


def prepare_panel(state: dict) -> str:
    """THE TRADE PANEL OF A PREPARATION (§0quinquies.8; arbitrages B, C, F): Long · Short; Market buy · Limit buy (sell
    for a short); Entry, Stop and Target, each a menu that shows its price alone, « Set › » until it is set; RR, Risk,
    Size, Leverage, « — » until the prices are set (C); for a limit, what ends it; Review order,
    disabled with its reason until the order can be proposed."""
    d = state.get("draft") or {}
    short, limit = d.get("direction") == "short", d.get("kind") == "limit"
    #: « MARKET » AND « LIMIT » (framing 106, DIRECTION §4.2 and §7: « Market buy » and « Limit buy » become « Market » and
    #: « Limit »; the side is said one line above)
    a, b = KINDS
    side = (f'<div class="lsx"><button type="button" data-set="direction" data-v="long" class="{"" if short else "l"}">Long</button>'
            f'<button type="button" data-set="direction" data-v="short" class="{"s" if short else ""}">Short</button></div>')
    kind = (f'<div class="side{" sh" if short else ""}"><button type="button" data-set="kind" data-v="market" '
            f'aria-pressed="{"false" if limit else "true"}">{a}</button><button type="button" data-set="kind" data-v="limit" '
            f'aria-pressed="{"true" if limit else "false"}">{b}</button></div>')

    def menu(key: str, value, word: str = "Set") -> str:
        if not value:
            return f'<button type="button" class="set" data-menu="{key}">{word}<i>›</i></button>'
        frm = d.get(f"{key}_from")
        return (f'<button type="button" class="eb" data-menu="{key}" data-v="{h(value)}"'
                + (f' data-from="{h(frm)}"' if frm else "") + ' aria-expanded="false">'
                f'{h(ui.price_text(D(value)))}<i>{CHEV}</i></button>')
    if state.get("not_traded"):
        #: A MARKET THE ORDER'S NETWORK DOES NOT TRADE (D1, Vincent 2026-11-07: « laisser le bloc de trade, en grisé » ;
        #: « sur le bouton Place order qu'il faut mettre le texte de blocage »): the block as it is, closed — its sides,
        #: no price to open, every figure « — » — and its press says why
        from openinterests.execution import network
        shut = lambda x: x.replace('<button type="button" data-set', '<button type="button" disabled data-set')  # noqa: E731
        #: ITS GAUGE UNDER ITS SIZE, DISABLED (framing 88, C17: the same lines in every state)
        rows = "".join((_gr(k, NA) if k in FIGURES else _hr(k, DASH)) + (size_gauge({}, d, state) if k == "Size" else "")
                       for k in ("Leverage",) + (("Price",) if limit else ()) + TICKET_ROWS)
        return (f'<div class="tb prep off" id="oiprep" data-coin="{h(state["coin"])}">{shut(side)}{shut(kind)}{rows}'
                f'<div class="bact"><div class="decide"><div class="row2"><button type="button" class="go" disabled>'
                f'Not traded on {h(network.where())}</button></div></div></div></div>')
    fig = state.get("figures") or {}
    q = fig.get("quote") or {}
    out = spot_card(state.get("spot")) + side + kind
    #: THE TICKET SAYS WHERE IT EXECUTES (Vincent, 2026-11-14: « le contexte d'exécution Testnet du graphique et du
    #: ticket »): on Testnet, the order network's price, live — an idea's above it is Mainnet's (`idea_card`, « Mainnet
    #: price »); on Mainnet nothing is named
    from openinterests.execution import network
    if network.two_networks():
        out += _hr("Testnet price", ui.seeded(state.get("now_px"), state["coin"]))
    #: ESTIMATED AT A QUOTE, OR AT THE PRICE A LIMIT ALREADY REACHES WITHOUT ONE (no risk set: `web_decide._preparation`)
    #: A MARKET'S FIGURES ARE READ AT THE PRICE NOW, QUOTED OR NOT (independent review of lot 2, finding 1: a size typed
    #: before any quote, a quote refused, no risk set — the same estimate said certain); a limit's only at a price it
    #: already reaches (`at_quote`)
    est = not limit or bool(fig.get("at_quote"))
    #: THE LEVERAGE FIRST, UNDER MARKET / LIMIT (Vincent, 2026-12-08, framing 88 §6: « à la place de price, tu peux mettre
    #: le leverage plutôt »), its one place in the ticket. ITS ▾ CHOOSES IT FOR THIS TRADE (Vincent, 2026-11-10: « on doit
    #: pouvoir changer le leverage »): 1× up to the asset's maximum on Hyperliquid — one whose liquidation comes before the
    #: stop, its button says it. WITHOUT A STOP (lot 4B, R8) none read nor chosen: « Set › » opens the same sheet
    lev = f'{int(fig["lev"])}× isolated' if fig.get("lev") else DASH
    if fig.get("lev_max") and (fig.get("lev") or fig.get("unstopped")):
        opener = (f'<button type="button" class="eb" data-sheet="oilev" aria-expanded="false">{lev}<i>{CHEV}</i></button>'
                  if fig.get("lev") else '<button type="button" class="set" data-sheet="oilev">Set<i>›</i></button>')
        lev = opener + ui.sheet("oilev", "Leverage", lev_sheet(int(fig.get("lev") or 1), fig.get("lev_auto"),
                                                               int(fig["lev_max"])))
        out += _hr("Leverage", lev, attrs=' data-row="lev"').replace('class="hr"', 'class="hr ef"', 1)
    else:
        out += _hr("Leverage", lev, attrs=' data-row="lev"')
    #: A MARKET HAS NO ENTRY LINE (Vincent on the C2 page, 2026-11-05: « on dit juste qu'on achète au prix actuel »):
    #: Market buy says it; its fill is the book's at the press. A LIMIT'S, WITHOUT A ⓘ (framing 88 §6)
    #: ITS ROW NAMED « PRICE » (framing 106, DIRECTION §4.2: « Price, Limit only »), Hyperliquid's word
    if limit:
        out += _hr("Price", menu("entry", d.get("entry")), attrs=' data-row="entry"').replace('class="hr"', 'class="hr ef"', 1)
    #: THE SIZE, TYPED IN PLACE (framing 74, lot 4, §4.4: Hyperliquid's order — « la taille et le prix d'entrée
    #: d'abord »); the Size sheet's field, its unit switch and its value now the row itself
    #: ITS VALUE'S ⓘ WITH A VALUE SHOWN ONLY (independent review of lot 2, second pass: an ⓘ beside an empty field)
    out += size_field(state, fig, d, limit, est and bool(fig.get("qty") and fig.get("value")))
    #: UNDER IT, THE SIZE GAUGE (framing 88, C15): its 100 % the largest size the ticket accepts, served
    out += size_gauge(fig, d, state)
    #: STOP AND TARGET AFTER THE SIZE, « ADD › » ON A SIGNED TICKET (framing 74, §4.4: « Add › », its mockup
    #: `mockup-1280.png`) — the stop too: under R7 its absence is said by the button (« Set a stop », `missing_level`),
    #: under R8 it is optional (4B); the trader's own path keeps « Set › », its Target mandatory; the same price
    #: windows, the same drag on the chart
    signed = bool(state.get("signed"))
    #: THE RISK BESIDE THE STOP, NO RISK ROW (Vincent, 2026-12-08, framing 88 §6: « si on affiche le risk à côté du champ
    #: stop, on le voit »): its amount is the risk, size × distance, following the size as it is typed (`data-rv`); a
    #: click opens the Risk sheet (Portfolio mandate rev. 3 §1.6). A RISK CONFIRMED THE TRADING CAPITAL LOWERS AT THIS
    #: QUOTE (adversarial review of 8f3b0595, 3): « · max » beside it, why behind the Stop's ⓘ
    #: A SIGNED LIMIT'S ONE UNCOVERED CASE (UX-B1 05), behind the Stop's ⓘ since its Order line left (framing 88 §6)
    #: NO ⓘ IN THE TICKET (framing 88, C17, Vincent 2026-12-08: « Tu mets des i partout »), and ONE WORD, « Set › »,
    #: whatever the account (C17: « Add › » on a signed ticket, « Set › » on the trader's, said the same thing twice)
    #: SAVE ONE, THE LIMIT'S UNCOVERED CASE, NAMED BEFORE IT IS SENT (BETA-MAINNET-MANDATE §6.3; the review of 39c02485):
    #: a signed limit's rest filled after the stop closed the position, an idea's limit protected by the app — behind
    #: the Stop's ⓘ, on a limit only, the row's height unchanged
    signed_limit = limit and bool(state.get("signed"))
    idea_end = (d.get("origin") or {}).get("valid_until_ms") if limit and not state.get("signed") else None
    tip = LIMIT_TIP if signed_limit else IDEA_STOP_TIP if idea_end else ""
    out += _hr("Stop", _stop_risk(fig, d, state) + menu("stop", d.get("stop")),
               "hwb", attrs=' data-row="stop"', tip=tip).replace('class="hr"', 'class="hr ef"', 1)
    #: A TARGET A PRESS LEFT EMPTY (spotting story 7.3, SP-REQ-29; COPY.md `asset.ticket.no_target`): « None above » or
    #: « None below » in its row, with its ⓘ — never a lone dash; its menu as « Set › »'s
    none = (state.get("spot") or {}).get("none")
    target = (f'<button type="button" class="set" data-menu="target">{h(none)}<i>›</i></button>{ui.info(NO_TARGET_TIP)}'
              if none and not d.get("target") else menu("target", d.get("target")))
    out += _hr("Target", _target_gain(fig, d) + target, "hwb",
               attrs=' data-row="target"').replace('class="hr"', 'class="hr ef"', 1)
    #: THE ORDER'S FIGURES, ONE GROUP UNDER THE PRICES (framing 106, DIRECTION §4.2, 5: « a second group, values only »;
    #: `ticket-review-1280`): RR, Funding, Liq. price, Margin and Fees, `N/A` while not valued (Hyperliquid's word)
    rr = fig.get("rr") and fig.get("rr") != "—"
    #: NO RR ROW WHILE A TICKET SIZED ON ITS STOP ALONE HAS NO TARGET (spotting story 7.3, SP-REQ-29, AD-16; Vincent,
    #: 2026-12-17, `spot-manual-no-target`): Funding, Liq. price and the button one row higher; the trader's ticket,
    #: never sized without its Target, keeps its row
    if not (d.get("stop") and not d.get("target") and fig.get("qty")):
        out += _gr("RR", h(fig.get("rr")) if rr else NA)
    #: FUNDING, BEFORE « PLACE ORDER » (Trade Ideas mandate §5.3): to pay or receive, per day of an open position at the
    #: rate read and the size proposed — a rate read, no forecast, no total
    out += funding_row(state.get("funding_rate"), fig, d.get("direction"))
    #: « LIQ. PRICE », THE ONE ROW ADDED (framing 74, lot 4, §4.4): the estimated liquidation at the leverage in force —
    #: without a stop the one bound, seen before the button; `N/A` without a leverage
    #: A MARKET'S, AT THE BOOK'S ESTIMATE: said beside its name, as its other figures
    out += _gr("Liq. price", h(fig["liq"]) if fig.get("liq") else NA, attrs=' data-row="liq"')
    #: THE MARGIN IT HOLDS AND HYPERLIQUID'S FEES (framing 106, lot 6): the margin follows the size as it is typed
    lev_at = (f' data-lev="{int(fig["lev"])}" data-at="{h(format(D(str(fig["at"])).normalize(), "f"))}"'
              if fig.get("lev") and fig.get("at") else "")
    out += _gr("Margin", f'<span data-mg>{margin_text(fig)}</span>', attrs=f' data-row="margin"{lev_at}')
    out += _gr("Fees", fees_text(state["coin"]), attrs=' data-row="fees"')
    why = state.get("why")
    #: « SET A SIZE » WHILE THERE IS NO SIZE, ONE WORDING WHATEVER THE ACCOUNT (framing 88, C17): never a greyed
    #: « Place order » on the trader's ticket and « Set a size » on a signed one for the same blank ticket; a level still
    #: missing keeps its own words (« Set a stop », « Set an entry »)
    from openinterests.account import profile as _profile
    from openinterests.orders import sizing as _sizing
    if not fig.get("qty") and str(why or "") in ("", _profile.NO_RISK):
        why = _sizing.NO_SIZE
    ready = bool(fig.get("qty")) and not why
    #: ONE PRESS SENDS THE FIGURES SHOWN (§0septies.2, §0octies): the quote named; without one, nothing to press
    press = (f'data-go="place" data-quote="{h(q["id"])}"' if q.get("id") else 'data-go="place"')
    named = blocked(why)
    if state.get("visitor"):
        #: A VISITOR'S TICKET (plan A5 §6, mockup UX-B1 02): its one step, « Connect to trade », opens the Connect window
        go = ('<div class="bact"><div class="decide"><div class="row2"><button type="button" class="go" data-oi-connect>'
              'Connect to trade</button></div></div></div>')
    elif why == ENABLE:
        go = (f'<div class="bact"><div class="decide"><div class="row2"><button type="button" class="go" data-go="enable">'
              f'{ENABLE}</button></div></div></div>')
    elif named:
        #: THE BUTTON NAMES THE BLOCK (Portfolio mandate rev. 3 §1.6, as « Not traded on … »): no sentence above it
        label, href = named
        act = (f'<a class="go" href="{h(href)}">{h(label)}</a>' if href
               else f'<button type="button" class="go" disabled>{h(label)}</button>')
        #: NO ⓘ BESIDE IT (framing 88, C17, « Tu mets des i partout »): the button's words say the block — the margin's
        #: figures no longer behind one
        tip = None
        #: A SIZE OR A RISK TYPED THAT THE QUOTE REFUSES, ITS WAY BACK UNDER THE REFUSAL (Vincent, 2026-12-06: « refus
        #: explicite et manière de revenir à une taille cotable »): « Reset size » clears the one typed for this trade —
        #: the Profile's rule sizes it again (`manual.save_draft`: an empty size or risk), the desk's checks unchanged;
        #: the Size row marked while its size is the one refused. SAID WHERE THE SIZE WAS TYPED (mock-up
        #: 1796555864-7b22, C8, GO of 2026-12-06): the limit in short words under the Size row, « Reset size » beside it,
        #: the one way back while the refusal lasts; « Place order » greyed at its place
        back = size_refused(label) and ("size" if d.get("size") else "risk" if fig.get("forced") else "")
        if back:
            at = out.find('data-row="size"')
            end = out.find("</div>", at) + len("</div>") if at >= 0 else -1
            say = (f'<div class="szx" role="status"><span class="szw">{h(label)}{ui.info(tip) if tip else ""}</span>'
                   f'<button type="button" class="back" data-szback="{back}">Reset size</button></div>')
            if end > 0:
                out = out[:end] + say + out[end:]
                act = f'<button type="button" class="go" disabled>{PLACE}</button>'
            else:
                act += f'<button type="button" class="back" data-szback="{back}">Reset size</button>'
            out = out.replace('class="hr ef szr"', 'class="hr ef szr no"', 1)
        go = f'<div class="bact"><div class="decide"><div class="row2">{act}</div></div></div>'
    else:
        go = ('<div class="bact"><div class="decide">' + (f'<div class="why">{h(why)}</div>' if why else "")
              + f'<div class="row2"><button type="button" class="go" {press}{"" if ready and q.get("id") else " disabled"}>'
              f'{PLACE}</button></div></div></div>')
    #: ITS ASSISTED PRICES' OPTIONS, for the page to recompute them at their units' closes (§1.3, until Confirm)
    opts = {k: dict(d[f"{k}_opt"], words=d.get(f"{k}_from")) for k in ("entry", "stop")
            if d.get(f"{k}_opt") and (k != "entry" or limit)}
    data = f" data-opts='{h(_json.dumps(opts))}'" if opts else ""
    #: A MARKET'S QUOTE STAYS NEAR THE PRICE SHOWN ABOVE IT (Vincent, 2026-11-03: never two prices): requoted every few
    #: seconds while the page is seen — the reads the page keeps warm, no more
    requote = ' data-requote="1"' if q and not limit else ""
    #: ITS REVISION, AND WHETHER A VISIT'S END RESETS IT: made in a page, or kept from before revisions (a test's or a
    #: tool's preparation, written by the desk, is kept)
    #: THE ASSET'S REVISION, which only grows across drops (GPT review of #1223's closure), the draft's otherwise
    rev = f' data-rev="{int(state.get("rev", d.get("rev")) or 0)}"' + (' data-reset="1"' if d.get("at_ms") and (d.get("page") or not d.get("rev")) else "")
    #: ITS SIDE ON THE BLOCK (`sh`, a Short): its act and its mark in the side's colour (Vincent, 2026-11-15: « vert = long,
    #: rouge = short »)
    #: SIGNED BY THIS BROWSER (trading plan, lot L2): its presses run the account's own sequence (`oiWallet`)
    signed = ' data-signed="1"' if state.get("signed") else ""
    #: A BLANK TICKET ON ITS IDEA'S SIDE (Vincent, 2026-11-21; `web_decide._preparation`): nothing saved yet — the page's
    #: first gesture names that side (`SCRIPT`'s `send`), never the desk's default Long rebuilt under it
    blank = f' data-side="{h(state["side"])}"' if state.get("side") else ""
    return (f'<div class="tb prep{" sh" if short else ""}" id="oiprep" data-coin="{h(state["coin"])}"{rev}{data}{requote}'
            f'{signed}{blank}>{out}{go}</div>')


# -- the trade panel, Approve then Confirm --------------------------------------------------------------------------

def _rr_text(entry, stop, target) -> str:
    """None once the stop is at or past the entry (nothing risked any more), as the price window's `rrw`."""
    if entry is None or stop is None or target is None:
        return "—"
    from decimal import ROUND_HALF_UP
    risk, reward = D(str(entry)) - D(str(stop)), D(str(target)) - D(str(entry))
    if risk * reward <= 0:
        return "—"
    return str((reward / risk).quantize(D("0.1"), ROUND_HALF_UP))


def _usd(x, *, sign: bool = False) -> str:
    from decimal import ROUND_HALF_UP
    q = D(str(x)).quantize(D("0.01"), ROUND_HALF_UP)
    return ("−" if q < 0 else "+" if sign and q > 0 else "") + f"${abs(q):,}"


def _quote_lines(q: dict, m: dict, coin: str) -> dict:
    """A QUOTE'S LINES as the block shows them (§0octies): a limit at its price; a Market's RR at the book's estimate,
    its risk, its amount alone (Vincent, 2026-11-18) — its entry not shown; the size, the leverage."""
    limit = m.get("kind") == "limit"
    lim, qty = D(str(q["limit_px"])), D(str(q["qty"]))
    est = D(str(q.get("book") or q["limit_px"]))
    at = lim if limit else est
    return {"Entry": ui.price_text(lim),
            "RR": _rr_text(at, m.get("stop"), m.get("target")),
            "Risk": (_usd(q["risk_usd"]) if q.get("risk_usd") else "—"),
            "Size": f"{qty.normalize():f} {ui.short(coin)} · ${(qty * at).quantize(D(1)):,}",
            "Leverage": f'{int(q["leverage"])}× isolated' if q.get("leverage") else "—"}


def _chg_hr(k: str, new: str, old: "str | None" = None, tip: str = "") -> str:
    """A LINE, ITS NEW VALUE MARKED when it differs from the one shown before (amber, the former struck)."""
    if old is None or old == new:
        return _hr(k, h(new), tip=tip)
    return f'<div class="hr chg"><span>{k}{ui.info(tip) if tip else ""}</span><b><s>{h(old)}</s>{h(new)}</b></div>'


def confirm_panel(state: dict) -> str:
    """APPROVE, THEN CONFIRM (UX-M1, t1; independent review, objection 1): the order named first in the product's words
    — « Buy · Limit », « Sell · Market » —, then the quote's figures, those Confirm submits; Place order for a limit,
    Confirm trade at Market; Cancel gives the preparation back. Approved but refused now: the reason, the act disabled."""
    m = state.get("trade") or {}
    card = state.get("card") or {}
    short, limit = m.get("direction") == "short", m.get("kind") == "limit"
    full = state.get("quote_full")
    if full and not state.get("is_strategy"):
        return _confirm_block(state, m, full)
    order = f'{"Sell" if short else "Buy"} · {"Limit" if limit else "Market"}'
    lev = (state.get("quote") or {}).get("leverage") or state.get("lev")
    rows = _hr("Order", order)
    #: A MARKET ORDER CONFIRMED AT THE PRICE NOW, as it was prepared (independent review of df7f6d4b: the « ≥ » bound
    #: came back at Review order) — the page's live price
    rows += _hr("Entry", h(card.get("entry") or "—") if limit else ui.seeded(state.get("now_px"), state.get("coin") or ""))
    rows += _hr("Stop", h(card.get("stop") or ui.price_text(D(m["stop"])) if m.get("stop") else "—"))
    rows += _hr("Target", h(ui.price_text(D(m["target"]))) if m.get("target") else DASH)
    rows += _hr("RR", h(m.get("rr") or "—"))
    rows += _hr("Risk", h(card.get("risk") or "—"))
    rows += _hr("Size", h(card.get("size") or "—"))
    rows += _hr("Leverage", f"{int(lev)}× isolated" if lev else DASH)
    pending = state.get("panel") == "confirming"
    why = state.get("refusal")
    label = (state.get("confirm_label") or PLACE) if pending else REVIEW
    act = "confirm" if pending else "approve"
    quote = (state.get("quote") or {}).get("id")
    go = ('<div class="bact"><div class="decide">' + (f'<div class="why">{h(why)}</div>' if why else "")
          + f'<div class="row2"><button type="button" class="go" data-go="{act}"'
          + (f' data-quote="{h(quote)}"' if quote else "") + (" disabled" if why else "") + f">{h(label)}</button></div>"
          + ("" if state.get("is_strategy") else '<button type="button" class="pcancel" data-go="cancel">Cancel</button>')
          + "</div></div>")
    return (f'<div class="tb prep conf{" sh" if short else ""}" id="oiprep" data-coin="{h(state["coin"])}" data-plan="{h(state["plan_id"])}"'
            f'{_visit_reset(state)}>'
            f'{rows}{go}</div>')


def _visit_reset(state: dict) -> str:
    """BEFORE CONFIRM, THE VISIT'S PREPARATION (2026-11-09, SOL: a trade reviewed and never confirmed, kept six days):
    its asset's revision, and the mark a new visit resets it by — as a draft's (`prepare_panel`)."""
    if state.get("rev") is None:
        return ""
    return f' data-rev="{int(state["rev"])}"' + (' data-reset="1"' if state.get("visit_reset") else "")


def _confirm_block(state: dict, m: dict, q: dict) -> str:
    """NEW FIGURES SHOWN AFTER A PRESS (§0septies.2, §0octies): the preparation's block, its lines from the new quote,
    those that changed since the block showed the former marked; one press sends them, or Cancel gives the preparation
    back. Nothing was sent."""
    coin = state["coin"]
    now = _quote_lines(q, m, coin)
    was = _quote_lines(state["was"], m, coin) if state.get("was") else {}
    short = m.get("direction") == "short"
    rows = _chg_hr("Entry", now["Entry"], was.get("Entry")) if m.get("kind") == "limit" else ""
    rows += _hr("Stop", h(ui.price_text(D(str(m["stop"])))) if m.get("stop") else DASH)
    rows += _hr("Target", h(ui.price_text(D(str(m["target"])))) if m.get("target") else DASH)
    #: A MARKET'S RR AND VALUE, AT THE BOOK'S ESTIMATE: said beside their names (GO of review 85)
    est = _estimated(m.get("kind") == "limit")
    for k in ("RR", "Risk", "Size", "Leverage"):
        rows += _chg_hr(k, now[k], was.get(k), tip=EST_TIP if est and k in ("RR", "Size") else "")
    why = state.get("refusal")
    #: SIGNED, THE NEW PRICE OF ITS PRESS (Vincent, 2026-11-19: « New price - confirm again », his words where the
    #: trader's block says « New figures — confirm again. »): its press the account's own sequence (`ui.SIGNED_JS`)
    signed = bool(state.get("signed"))
    said = why or (state.get("again") if signed else None)
    go = ('<div class="bact"><div class="decide">' + (f'<div class="why">{h(said)}</div>' if said else "")
          + f'<div class="row2"><button type="button" class="go" data-go="{"place" if signed else "confirm"}" '
          f'data-quote="{h(q["id"])}"'
          + (" disabled" if why else "") + f">{PLACE}</button></div>"
          + '<button type="button" class="pcancel" data-go="cancel">Cancel</button></div></div>')
    limit = m.get("kind") == "limit"
    mark = ' data-signed="1"' if signed else ""
    mk, lk = KINDS
    side = (f'<div class="lsx"><button type="button" class="{"" if short else "l"}" disabled>Long</button>'
            f'<button type="button" class="{"s" if short else ""}" disabled>Short</button></div>'
            f'<div class="side{" sh" if short else ""}"><button type="button" aria-pressed="{"false" if limit else "true"}" '
            f'disabled>{mk}</button><button type="button" aria-pressed="{"true" if limit else "false"}" disabled>{lk}</button></div>')
    return (f'<div class="tb prep conf{" sh" if short else ""}" id="oiprep" data-coin="{h(coin)}" data-plan="{h(state["plan_id"])}"'
            f'{_visit_reset(state)}{mark}>'
            f'{side}{rows}{go}</div>')


# -- the permanent trade block (manual trade mandate §0septies.3, §0octies) -----------------------------------------

def _eb(key: str, value, words: str, shown: "dict | None" = None) -> str:
    mark = f' data-shown="{h(_json.dumps(shown))}"' if shown else ""
    return (f'<button type="button" class="eb" data-menu="{key}" data-v="{h(str(value))}"{mark} aria-expanded="false">'
            f'{words}<i>{CHEV}</i></button>')


def _ehr(k: str, v: str, cls: str = "", tip: str = "", hat: str = "") -> str:
    """A line whose value is a gesture (the stop's or the Target's price): the preparation's editable line; `hat`, its
    P&L before its price, as the ticket's (`hwb`)."""
    return (f'<div class="hr ef{(" " + cls) if cls else ""}" data-row="{k.lower()}"><span>{k}'
            f'{ui.info(tip) if tip else ""}</span><b{' class="hwb"' if hat else ""}>{hat}{v}</b></div>')


def _sized(q: D) -> str:
    return f"{q.normalize():f}"


def _block_position(state: dict) -> "tuple[str, list, str]":
    """THE BLOCK OF A POSITION, PARTLY FILLED OR WHOLE: its lines, its gestures, its last button. A gesture chosen and
    not sent (`pending`) shows what follows, marked, above its one press and the way back."""
    held = state["held"]
    rows_by = {r[0]: r for r in held.get("rows") or ()}
    b, part = held.get("block") or {}, held.get("partial")
    hd = held.get("held") or {}
    coin = ui.short(state["coin"])
    short = _side_word(state) == "Short"
    sign = D(-1) if short else D(1)
    entry, size = D(hd["entry"]), abs(D(hd["size"]))
    stop = D(b["stop"]) if b.get("stop") else None
    target = D(b["target"]) if b.get("target") else None
    mark = D(b["mark"]) if b.get("mark") else None
    own = [D(x) for x in b.get("stop_sizes") or ()]
    #: THE TRADE'S R (§0octies): the quantity held at its initial stop — while the limit fills, after a reduce; a stop
    #: moved changes the risk, never the R
    first = D(b["initial_stop"]) if b.get("initial_stop") else stop
    unit = size * abs(entry - first) if first is not None else None

    def r_of(x):
        #: THE PRODUCT'S R, ROUNDED AS EVERYWHERE ELSE (`market.r_text`)
        from openinterests.app.market_page import r_text
        return "" if unit is None or unit <= 0 else r_text(x / unit)

    #: NO ORANGE WORD IN THE BLOCK (framing 88, C18, Vincent 2026-12-08: « ces messages orange-là à propos de mon stop
    #: et de ma liquidation, et tout ce genre de messages, tu les enlèves »): each line its plain value — « not
    #: resting », « N of M », « covers … », « after the full fill » said nowhere
    pend = state.get("pending") or {}
    kind, value = pend.get("kind"), pend.get("value")
    new_stop = D(value) if kind == "stop" else stop
    new_target = D(value) if kind == "target" else target
    new_size = size * (1 - D(value)) if kind == "reduce" else size
    out = ""
    pnl = rows_by.get("P&L")
    if pnl:
        v = pnl[1]
        if part and mark is not None and "<span data-r></span>" in v:
            v = v.replace("<span data-r></span>", f"<span data-r>{h(r_of(sign * size * (mark - entry)))}</span>")
        #: THE BLOCK'S FIRST FIGURE, LARGER (framing 106, `position-open-1280`)
        out += f'<div class="hr big"><span>P&amp;L</span><b class="{pnl[3]}">{v}</b></div>'
    #: ITS FEES AND FUNDING APART, UNDER ITS P&L (D1, Vincent, 2026-11-13: « funding et frais restent séparés »;
    #: independent review of 989672ec: nothing showed them here any more) — « — » while unread, never 0 nor « unknown »
    #: (framing 88, C18). TWO ROWS (framing 106, round 3: « Fees and Funding on two rows », `position-open-1280`)
    ff = rows_by.get("Fees · Funding")
    if ff:
        fees, _sep, fund = ff[1].partition(" · ")
        out += _hr("Fees", fees) + _hr("Funding", fund or fees)
    out += _hr("Entry", h(ui.price_text(entry)))
    #: SIGNED, FILLED IN PART (lot L3; UX-B1 09): its stop waits for the entry's end, its Target for the full fill — its
    #: stop and « Reduce » closed until then (lot L4, §6.3), its Target open to « Move target »
    wait = bool(state.get("signed") and part)
    on = b.get("shown") or {}
    #: ONE OF THE LIMIT KIND NEVER MOVED (`relay.order_shown`, `limit`): its price opens the window that reads it and removes
    #: it, where the relay takes « Remove »
    fixed = [k for k in ("stop", "target") if (on.get(k) or {}).get("limit") and not (state.get("may") or {}).get(f"remove_{k}")]
    _eb_ = lambda key, v, w: w if wait and key == "stop" or key in fixed else _eb(key, v, w, on.get(key))   # noqa: E731
    #: A LEVEL'S P&L ON THE SIZE OF THE ORDER SHOWN, what is open at most: its window's figure (`ui.LIVE_JS`, `oiOrderSize`)
    at_ = lambda key, q: min(D(on[key]["sz"]), q) if on.get(key) and D(on[key]["sz"]) > 0 else q      # noqa: E731
    #: EVERY STOP FIGURE FROM THE ENTRY, NO « TO THE STOP » (framing 106, round 3: « One stop, two losses »; Vincent,
    #: 2026-11-10: « le champ To the stop est inutile, il faut le supprimer »): a stop moved or a reduce says the Stop's
    #: P&L before, struck, and after, beside the price proposed — the same figure as the chart's tag
    #: NOT PROTECTED, A REDUCE REVIEWED (review of c66b352d, finding 5): « Set stop » kept, never the plan's stop shown
    #: as if it rested
    bare = bool(state.get("signed") and not own)
    if kind in ("stop", "reduce") and stop is not None and new_stop is not None and not (kind == "reduce" and bare):
        was, now = (level_hat(at_("stop", q), entry, x, short=short) for q, x in ((size, stop), (new_size, new_stop)))
        out += _ehr("Stop", _eb("stop", new_stop, h(ui.price_text(new_stop))) if kind == "stop" else _eb_("stop", stop, h(ui.price_text(stop))),
                    "chg", hat=f"<s>{was}</s>{now}")
    elif kind == "stop":
        out += _ehr("Stop", _eb("stop", new_stop, f"<s>{h(ui.price_text(stop))}</s>{h(ui.price_text(new_stop))}"), "chg")
    elif state.get("signed") and not own:
        #: NOT PROTECTED, NO STOP RESTING (§6.5, §6.6; UX-B1 10): its one gesture in the stop's place, by its price window
        out += _ehr("Stop", '<button type="button" class="set" data-menu="stop">Set stop<i>›</i></button>')
    else:
        #: ITS P&L AT THE STOP BESIDE IT, AS THE TICKET'S (framing 88, C17): the size held from its entry
        out += _ehr("Stop", _eb_("stop", stop, h(ui.price_text(stop))) if stop is not None else DASH,
                    tip=AFTER_ENTRY if wait else "",
                    hat=level_hat(at_("stop", size), entry, stop, short=short) if stop is not None else "")
    if kind == "target":
        out += _ehr("Target", _eb("target", new_target, f"<s>{h(ui.price_text(target))}</s>{h(ui.price_text(new_target))}"), "chg")
    else:
        #: NONE ON A POSITION SIGNED HERE: « Set Target » (framing 74, §4.3), its price window
        none = ('<button type="button" class="set" data-menu="target">Set Target<i>›</i></button>'
                if state.get("signed") and not wait else DASH)
        out += _ehr("Target", _eb_("target", target, h(ui.price_text(target))) if target is not None else none,
                    hat=level_hat(at_("target", size), entry, target, short=short) if target is not None else "")
    #: — NONE WITHOUT A STOP RESTING (framing 114-trade-alerts): it was the RR of a stop gone
    if not bare:
        out += _chg_hr("RR", _rr_text(entry, new_stop, new_target), _rr_text(entry, stop, target) if kind in ("stop", "target") else None)
    #: NO RISK ROW (framing 88, C17-C20, « une chose, un seul endroit »): the loss at the stop is the Stop's P&L beside
    #: it, as in the ticket; a move of the stop or a reduce says it there
    #: ITS SIZE AND ITS VALUE SET APART, NO DOT JOINING THEM (framing 106, round 3: « `0.050 BTC  $2,245` set 12 px apart »)
    planned = f" of {_sized(D(part['qty']))}" if part else ""
    size_text = lambda q: f'{_sized(q)}{planned} {coin}<i class="gap"></i>${(q * entry).quantize(D(1)):,}'     # noqa: E731
    sz = _hr("Size", size_text(new_size))
    if kind == "reduce":
        sz = f'<div class="hr chg"><span>Size</span><b><s>{size_text(size)}</s>{size_text(new_size)}</b></div>'
    out += sz
    #: THE LEVERAGE HYPERLIQUID HOLDS (§0octies), never the preparation's: on the block's head (framing 106,
    #: `position-open-1280`: « 10× isolated » beside the side), `position_head`
    #: ITS LIQUIDATION, READ ONLY, AT EVERY WIDTH (decision 6, Vincent, 2026-11-21: « Oui »): Hyperliquid's
    #: `liquidationPx` as the position is read — « — » when it states none; Hyperliquid not read (no leverage read with
    #: it), loading, as the Position tab (`position_tab`)
    liq = hd.get("liq")
    out += _hr("Liq. price", (h(ui.price_text(D(str(liq)))) if liq is not None else DASH) if b.get("leverage")
               else ui.skeleton("span"))
    if part:
        rest, px = D(part["rest"]), D(part["px"])
        extra = f" · +{_usd(rest * abs(px - stop))} risk" if stop is not None else ""
        out += _hr("Order", h(f"{_sized(rest)} at {ui.price_text(px)}{extra}"), attrs=' data-q="order"')
    for e in pend.get("estimates") or ():
        out += _hr(h(e[0]), h(e[1]), e[2])
    #: NO DATED ORANGE ALERT IN THE BLOCK (framing 88, C18: « tout ce genre de messages, tu les enlèves »)
    if kind:
        if pend.get("refused"):
            out += f'<div class="why">{h(pend["refused"])}</div>'
        word = {"stop": "Move stop", "target": "Move Target"}.get(kind) or f"Reduce {int(D(value) * 100)}%"
        keep = {"stop": f"Keep {ui.price_text(stop)}" if stop is not None else "Keep",
                "target": f"Keep {ui.price_text(target)}" if target is not None else "Keep"}.get(kind, "Keep the position")
        last = (f'<button type="button" class="go" data-go="move_confirm"{" disabled" if pend.get("refused") else ""}>'
                f'{h(word)}</button><button type="button" class="back" data-go="move_keep">{h(keep)}</button>')
        return out, [], last
    acts, last = [], ""
    close = state.get("close")
    if close in ("open", "stalled", "confirming", None):
        acts = [("reduce", "Reduce", " disabled" if wait else "")]
        if part and state.get("cancel"):
            acts.append(("cancel-rest", "Cancel the rest"))
        last = '<button type="button" class="cl" data-go="close">Close position</button>'
        if state.get("signed"):
            #: ITS REVIEW BEFORE ITS CONFIRM, as today's close's (`close_rows`): for the page's own sheet (`ui.SIGNED_JS`)
            last += ("<template data-oi-close>" + "".join(_hr(h(r[0]), h(r[1]), r[2]) for r in state.get("close_rows") or ())
                     + "</template>")
    elif state.get("say"):
        out += f'<div class="cif">{h(state["say"])}</div>'
    return out, acts, last


def _block_on_book(state: dict) -> "tuple[str, str]":
    """AN ORDER ON THE BOOK, ITS PLAN WHOLE (§0septies.3): Entry, Stop and Target, RR, Risk, Size, Leverage,
    what ends it; Cancel order."""
    from openinterests.orders.revision import stop_optional
    t = state.get("trade") or {}
    #: ITS PRICES OPEN TO A CHANGE WHILE IT RESTS (manual trade mandate §0decies, M1): each the price window, as at
    #: the preparation and on a position; NO « at fill » (Vincent, 2026-11-08: « ça ne sert à rien »)
    editable = state.get("on_book") and "cancelling" not in (state.get("head") or "")

    def price(key, label, value):
        if not value and editable and state.get("signed") and key in ("stop", "target") and (
                key == "target" or stop_optional() and not state.get("idea_order")):
            #: ITS STOP (R8) OR ITS TARGET SET WHERE IT HAS NONE (Vincent, 2026-11-29: « Même en pending order »): the
            #: same price window, its Confirm the signed « Modify order »
            return _ehr(label, f'<button type="button" class="set" data-menu="{key}">Add<i>›</i></button>')
        if not value:
            return _hr(label, DASH)
        words = h(ui.price_text(D(str(value))))
        return _ehr(label, _eb(key, value, words)) if editable else _hr(label, words)
    out = price("entry", "Entry", t.get("limit")) + price("stop", "Stop", t.get("stop"))
    out += price("target", "Target", t.get("target"))
    out += _hr("RR", h(t.get("rr") or "—"))
    #: ITS RISK A LOSS, IN `down` (framing 106, `order-resting-1280`), its size and value set apart (round 3)
    risk = state.get("risk")
    out += _hr("Risk", ("−" + h(risk).lstrip("−-")) if risk else "—", "neg" if risk else "")
    out += _hr("Size", h(state.get("size") or "—").replace(" · ", '<i class="gap"></i>'), attrs=' data-row="osize"')
    lev = state.get("lev")
    out += _hr("Leverage", f"{int(lev)}× isolated" if lev else DASH)
    if "cancelling" in (state.get("head") or ""):
        out += '<div class="cif">Cancelling</div>'
        return out, ""
    last = '<button type="button" class="cl" data-go="cancel-order">Cancel order</button>' if state.get("cancel") else ""
    return out, last


def panel(state: dict) -> str:
    """THE RIGHT PANEL BY THE ASSET'S STATE: its preparation; its manual trade approved, to confirm; after Confirm, its
    order or its position (`side_summary`)."""
    if state.get("panel") == "prepare":
        return prepare_panel(state)
    if state.get("panel") in ("to_decide", "confirming", "not_proposed"):
        return confirm_panel(state)
    return side_summary(state)


import re as _re

#: THE PANEL'S FIGURES WHILE A TRADE IS OPEN (Vincent, 2026-11-02): those a decision needs, nothing repeated
SUMMARY_ROWS = ("P&L", "Size", "Leverage")
#: THE POSITION TAB'S COLUMNS (Hyperliquid's positions table)
#: « TO THE STOP » LEFT THEM (Vincent, 2026-11-10: « le champ To the stop est inutile, il faut le supprimer »); a move's
#: review still says what the move changes
POSITION_COLS = ("P&L", "Entry", "Stop", "Target", "Size")


def _side_word(state) -> str:
    return "Short" if (state.get("trade") or {}).get("direction") == "short" else "Long"


def _held_rows(state, keep) -> list:
    rows = ((state.get("held") or {}).get("rows")) or []
    return [r for r in rows if r[0] in keep and r[4] != "raw"]


def _live_risk(held: dict) -> str:
    """THE R THE LIVE P&L IS COUNTED IN: the initial risk; while the limit still fills, the risk engaged (§0octies)."""
    hd, b = held.get("held") or {}, held.get("block") or {}
    if held.get("partial") and b.get("stop"):
        return str(abs(D(hd["size"])) * abs(D(hd["entry"]) - D(b["stop"])))
    return str(hd.get("risk"))


def side_summary(state: dict) -> str:
    """THE RIGHT PANEL WHILE A TRADE IS OPEN (Vincent, 2026-11-02, UX-M1 t2, t4, t5): its state; the figures a decision
    needs; its gestures in a column, each opening its wizard (K); the one that frees the market last and apart. A limit
    on the book: its size, its leverage, Cancel order."""
    side, panel = _side_word(state), state.get("panel")
    plan = h(state.get("plan_id") or "")
    out, acts, last = "", [], ""
    head = None
    if panel == "prepared" and not state.get("is_strategy"):
        #: « LONG · LIMIT » (Vincent, 2026-11-21: « on s'en fout de on the book »): an order, named as the chart's line
        title = f"{side} · Limit"
        out, last = _block_on_book(state)
        #: ITS HEAD (framing 106, `order-resting-1280`): the market, `Long` in its colour, `Limit`; NO « ON THE BOOK »
        #: (Vincent, 2026-11-21: « je veux pas avoir marqué on the book, on s'en fout de on the book » — his own words kept
        #: over the mock-up's word, `tests/test_on_the_book_and_liquidation.py`)
        head = (title, "")
    elif panel == "filled" and state.get("held") and not state.get("is_strategy"):
        partial = state["held"].get("partial")
        title = f"{side} · partly filled" if partial else side
        out, acts, last = _block_position(state)
        #: ITS HEAD (framing 106, `position-open-1280`): the market, its side in its colour, the leverage Hyperliquid holds
        #: (§0octies) on the right — not read, the placeholder
        b = state["held"].get("block") or {}
        head = (title, h(f'{b["leverage"]}× {"cross" if b.get("cross") else "isolated"}') if b.get("leverage")
                else ui.skeleton("span"))
    elif panel == "prepared":
        cancelling = "cancelling" in (state.get("head") or "")
        title = f"{side} · limit order"
        out += _hr("Size", h(state.get("size") or "—"))
        lev = state.get("lev")
        out += _hr("Leverage", f"{int(lev)}× isolated" if lev else DASH)
        if cancelling:
            out += '<div class="cif">Cancelling</div>'
        elif state.get("cancel"):
            last = '<button type="button" data-go="cancel-order">Cancel order</button>'
    elif panel == "filled" and state.get("held"):
        partial = state["held"].get("partial")
        title = f"{side} · partly filled" if partial else f"{side} position"
        for k, v, em, cls, _a in _held_rows(state, SUMMARY_ROWS):
            out += f'<div class="hr"><span>{h(k)}</span><b class="{cls}">{v}' + (f" <em>{em}</em>" if em else "") + "</b></div>"
        close = state.get("close")
        if close in ("open", "stalled", "confirming", None):
            acts = [("move_stop", "Move stop"), ("move_target", "Move Target"), ("reduce", "Reduce")]
            if partial and state.get("cancel"):
                acts.append(("cancel-rest", "Cancel the rest"))
            last = '<button type="button" class="cl" data-go="close">Close position</button>'
        if state.get("say") and close not in ("open", None):
            out += f'<div class="cif">{h(state["say"])}</div>'
    else:
        title = f"{side} · {'filled' if panel == 'filled' else 'sending'}"
        #: WHAT IS SENT, WHILE IT IS (Vincent, 2026-11-10: « avant que ce soit envoyé, il n'y a rien qui s'affiche »):
        #: the order's stop, Target, size and leverage as confirmed, and its button busy — never an empty panel
        if panel != "filled":
            t, q = state.get("trade") or {}, state.get("quote") or {}
            px = lambda x: h(ui.price_text(D(str(x)))) if x not in (None, "") else DASH          # noqa: E731
            out += _hr("Stop", px(t.get("stop"))) + _hr("Target", px(t.get("target")))
            out += _hr("Size", f'{h(format(D(str(q["qty"])).normalize(), "f"))} {h(ui.short(state.get("coin") or ""))}'
                       if q.get("qty") else DASH)
            out += _hr("Leverage", f'{h(q["leverage"])}× isolated' if q.get("leverage") else DASH)
            last = '<button type="button" class="go" aria-busy="true" disabled>Sending…</button>'
            if state.get("signed"):
                #: THE BUTTON CARRIES THE WAIT (Vincent, 2026-11-18: « Ça fait bricolage »): its spinner and its words,
                #: no line of steps; its end said by the toasts (`ui.py`, the signed ticket's script)
                last = f'<button type="button" class="go" aria-busy="true" disabled><span class="oisp"></span>{PLACING}</button>'
            if state.get("resume"):
                #: A SIGNED ENTRY INTERRUPTED, ITS STOP AND TARGET RESTING (trading plan, lot L2; UX-B1, 11): removed
                #: by « Continue »
                #: by « Continue »; WHILE IT RESTS IT WOULD ACT ON A POSITION OPENED ELSEWHERE (mandate §6.2), behind its ⓘ
                out += (f'<div class="cif anom">{ui.info(RESTING_STOP.format(ui.short(state["coin"])))}'
                        '<em class="amb">Cancel not finished</em></div>')
                last = '<button type="button" class="go" data-go="place">Continue</button>'
        if state.get("say"):
            out += f'<div class="cif">{h(state["say"])}</div>'
    if state.get("anomaly") and not (panel == "filled" and state.get("held") and not state.get("is_strategy")):
        at, said = state["anomaly"]
        out += f'<div class="cif anom"><em class="amb">{h(ui.paris(at))} · {h(said)}</em></div>'
    lst = "".join(f'<button type="button" class="act" data-wz="{k}"{off}>{h(w)}<i>›</i></button>'
                  for k, w, off in (a + ("",) * (3 - len(a)) for a in acts))
    held = state.get("held") or {}
    #: ITS LIVE P&L AT ITS OWN NETWORK'S PRICE (Vincent, 2026-12-09: a Mainnet xyz:MSTR long at its entry said +$541.75,
    #: priced at Testnet's xyz:MSTR) — the circuit's network, as the trade page's card (`trade_view.position_card`)
    from openinterests.app.market_page import net_tag
    data = (f' data-net="{net_tag()}" data-kind="held" data-dir="{h((state.get("trade") or {}).get("direction") or "long")}"'
            f' data-entry="{h(held["held"]["entry"])}"'
            f' data-size="{h(held["held"]["size"])}" data-risk="{h(_live_risk(held))}"'
            + (f' data-lev="{h((held.get("block") or {})["leverage"])}"' if (held.get("block") or {}).get("leverage") else "")
            + (f' data-planned="{h((held.get("block") or {})["planned"])}"' if (held.get("block") or {}).get("planned") else "")
            ) if held.get("held") else ""
    #: AN ORDER ON THE BOOK (§0decies): its side and its prices, for its price window measured from its entry
    trade = state.get("trade") or {}
    #: ITS LEVELS REMOVED FROM THEIR WINDOWS (Vincent, 2026-11-29; R8 §1.2, §2.1 corrected): a position's as the relay
    #: takes them (`may`), an order on the book's — the stop under R8 only, never a strategy's
    if state.get("signed"):
        from openinterests.orders.revision import stop_optional
        blk, may = (held.get("block") or {}), state.get("may") or {}
        #: NO STOP RESTING, NONE TO REMOVE (framing 114-trade-alerts): « Set stop »'s window said « Remove stop »
        rm = ([k for k in ("stop", "target") if may.get(f"remove_{k}") and blk.get(k) is not None
               and (k == "target" or blk.get("stop_sizes"))] if held.get("held")
              else [k for k in ("stop", "target") if trade.get(k) and (k == "target" or stop_optional()
                                                                        and not state.get("idea_order"))]
              if state.get("on_book") else [])
        data += f' data-rm="{" ".join(rm)}"' if rm else ""
        #: ITS STOP'S LINE DRAGGED ON THE CHART WHERE THE RELAY PERMITS « MOVE STOP » (framing 84, §4.6; `_may`)
        data += ' data-mvstop="1"' if held.get("held") and may.get("move_stop") \
            and not ((blk.get("shown") or {}).get("stop") or {}).get("limit") else ""
    #: SIGNED, ITS WINDOW'S CONFIRM IS THE SIGNED « MODIFY ORDER » (`ui.SIGNED_JS`), never the trader's order route
    if not data and state.get("on_book") and trade.get("limit") and not state.get("signed"):
        data = (f' data-order="1" data-dir="{h(trade.get("direction") or "long")}" data-entry="{h(trade["limit"])}"'
                f' data-stop="{h(trade.get("stop") or "")}" data-target="{h(trade.get("target") or "")}"')
    return (f'<div class="tb prep sumr" id="oiprep" data-coin="{h(state["coin"])}" data-plan="{plan}"{data}'
            + (' data-signed="1"' if state.get("signed") else "")
            #: WHAT THE BLOCK HOLDS, FOR THE PHONE'S BAR (adversarial review of 97ce57ad, finding A): « Position » or « Order »
            + f' data-held="{"position" if held.get("held") else "order"}">'
            + (block_head(state["coin"], *head) if head else f'<div class="sumh">{h(title)}</div>')
            #: ITS ORIGIN, the idea it was prepared from (Trade Ideas mandate §5.3, §7): its order and its position say it
            + (_hr("Origin", h(state["origin"])) if state.get("origin") else "")
            + out + (f'<div class="acts">{lst}</div>' if lst else "")
            + (f'<div class="row2">{last}</div>' if last else "") + "</div>")


def block_head(coin: str, title: str, right: str) -> str:
    """THE HEAD OF A POSITION'S OR AN ORDER'S BLOCK (framing 106, `position-open-1280`, `order-resting-1280`): the
    market's logo and pair, its title — its side in its colour (« Long », « Short »), then what follows it in the label's
    colour (« Limit », « partly filled ») — and, on the right, `right` (HTML): a position's leverage held. The
    title's words stay whole in `.sumh` (« Long · Limit »), the dot set apart for the eye only."""
    side, _sep, rest = title.partition(" · ")
    tone = "neg" if side == "Short" else "pos"
    words = f'<em class="{tone}">{h(side)}</em>' + (f'<i> · </i><span>{h(rest)}</span>' if rest else "")
    return (f'<div class="phd">{ui.logo(coin)}<b class="phn">{h(ui.short(coin))}-USD</b>'
            f'<span class="sumh">{words}</span><span class="phr">{right}</span></div>')


def panes_of(coin: str, url: str, levels: "str | None" = None) -> dict:
    """WHERE EACH PANE UNDER THE CHART IS READ (framing 88, lot 5): the desk's series, Binance's spot pair and USDⓈ-M
    perpetual — the very pairs Market data's tiles are decided by (`market_data.absent`; review of bd317f9c, finding 2:
    one rule for « this market has spot », xyz:EUR its CVD Spot pane as its tile, by EURUSDT); none, no pane."""
    from openinterests.market import binance
    return {"series": url, "spot": binance.facts_spot_symbol(coin), "perp": binance.facts_symbol(coin),
            #: THE OPEN INTEREST BY PRICE AND THE LIQUIDATION LEVELS (framing 106, lot 7), None on a market not collected
            "lv": levels}


def crow(href: str, l1: str, fig: str, l2: str, end: str, *, tone: str = "", attrs: str = "") -> str:
    """ONE ROW OF THE RIGHT COLUMN'S TABS (framing 90, C26, mock-ups `asset-*-after.png`): two lines, a link to its asset
    — the asset, its side and size, its figure right; under it its prices, and its last fact right. Every argument is
    HTML already escaped."""
    return (f'<a class="crow" href="{h(href)}"{attrs}><span class="c1"><span>{l1}</span><b class="{tone}">{fig}</b></span>'
            f'<span class="c2"><span>{l2}</span><span>{end}</span></span></a>')


def compact(rows: str) -> str:
    """The right column's rows (`crow`), shown on a computer's asset page only, the tables and the phone's lists hidden
    there."""
    return f'<div class="pcmp">{rows}</div>' if rows else ""


def _table(cols) -> str:
    """ONE TABLE PER TAB, HYPERLIQUID'S: a column per figure on a desktop; on a phone, the same figures as a list."""
    head = "".join(f'<span class="th">{h(k)}</span>' for k, _v, _c in cols)
    cells = "".join(f'<span class="td {c}">{v}</span>' for _k, v, c in cols)
    return (f'<div class="ptab" style="--n:{len(cols)}">{head}{cells}</div>'
            '<div class="ptabm">' + "".join(_hr(h(k), v, c) for k, v, c in cols) + "</div>")


def orders_tab(state: dict, orders=()) -> str:
    """ORDERS, THE ASSET'S ORDER HISTORY (manual trade mandate §0decies, M5; Hyperliquid's Order History): every order
    sent on it, newest first — Time, Type, Entry, Stop, Target, Size, Status —; a replaced or cancelled one stays,
    « Cancelled », at its time. On a phone the newest as a card, the others one line each (as History)."""
    if not orders:
        return ""
    from openinterests.app.market_page import paris_day
    cols = ("Time", "Type", "Entry", "Stop", "Target", "Size", "Status")
    head = "".join(f'<span class="th">{c}</span>' for c in cols)
    cells, phone, rows = "", "", ""
    coin = state.get("coin") or ""
    for k, o in enumerate(orders):
        when = paris_day(o["at_ms"])
        vals = (when, o["type"], o["entry"], o["stop"], o["target"], o["size"], o["status"])
        mute = "" if o["open"] or o["status"].startswith("Filled") else " mute"
        cells += "".join(f'<span class="td{mute}">{h(v)}</span>' for v in vals)
        rows += crow(ui.asset_href(coin) if coin else "#", f'{h(ui.short(coin))} · {h(o["type"])} {h(o["size"].rsplit(" ", 1)[0])}',
                     h(o["entry"]), f'{h(when)} · Stop {h(o["stop"])}', h(o["status"]), tone=mute.strip())
        if k == 0:
            phone += '<div class="hcard">' + "".join(_hr(c, h(v)) for c, v in zip(cols, vals)) + "</div>"
        else:
            phone += (f'<div class="hrow"><span>{h(when)} · {h(o["type"])} {h(o["entry"])}</span>'
                      f'<b class="{mute.strip()}">{h(o["status"])}</b></div>')
    return f'<div class="ptab" style="--n:{len(cols)}">{head}{cells}</div><div class="ptabm">{phone}</div>' + compact(rows)


def position_tab(state: dict) -> str:
    """POSITION: Hyperliquid's positions table — its gestures stay the panel's, never repeated here. On a desktop the
    columns and figures of the position's row in Portfolio (one position, one reading: Vincent, 2026-11-10) — Size,
    Value, Entry → Mark, P&L with its R and ROE, Liq. price, Stop · Target —; a phone's list unchanged."""
    rows = _held_rows(state, POSITION_COLS)
    if not rows:
        return ""
    by = {r[0]: r for r in rows}
    former = _table([(k, _re.sub(r"\s*·\s*<span data-pct>.*?</span>", "", by[k][1]).strip(), by[k][3])
                     for k in POSITION_COLS if k in by])
    hd = (state.get("held") or {}).get("held") or {}
    #: THE STOP, TARGET, PRICE AND LEVERAGE AS THEY STAND, the trade block's facts (`web_decide`)
    fx = (state.get("held") or {}).get("block") or {}
    if not hd or "P&L" not in by:
        return former
    phone = former[former.index('<div class="ptabm">'):]
    from openinterests.app.market_page import price_text
    from .trades import ROE_WORDS
    px = lambda x: h(price_text(x)) if x is not None else "—"                               # noqa: E731
    mark = fx.get("mark")
    cols = (("Size", f'{h(format(abs(D(str(hd["size"]))).normalize(), "f"))} {h(ui.short(state.get("coin") or ""))}', ""),
            ("Value", f'${D(str(hd["value"])).quantize(D("0.01")):,}' if hd.get("value") is not None else "—", ""),
            #: EACH FIGURE ON ITS LINE WHERE THE COLUMN IS NARROW (the 1 280 px centre, 2026-11-15: « $73,791 → » over
            #: « $62,799 », « −$6.70 −0.7R · » over « −59.6% »): the second part a line of its own, `.l2`
            ("Entry → Mark", f'{px(hd.get("entry"))}<span class="l2"> → '
             + (f'<span data-px>{px(mark)}</span>' if mark is not None else ui.skeleton("span", attrs=" data-px"))
             + "</span>", ""),
            (f'<u title="{h(ROE_WORDS)}">P&amp;L (ROE %)</u>',
             by["P&L"][1].replace("<span data-r>", '<span class="l2"><span data-r>', 1) + "</span>", by["P&L"][3]),
            #: HYPERLIQUID NOT READ (no leverage read with it): loading, never « — », which says it states none
            ("Liq. price", px(hd.get("liq")) if fx.get("leverage") is not None else ui.skeleton("span"), ""),
            ("Stop · Target", f'{px(fx.get("stop"))}<span class="l2"><i> · </i>{px(fx.get("target"))}</span>', ""))
    head = "".join(f'<span class="th">{k}</span>' for k, _v, _c in cols)
    cells = "".join(f'<span class="td {c}">{v}</span>' for _k, v, c in cols)
    #: ITS FIGURES FOLLOW THE PRICE, as the panel's (independent review of #1280): the position's live facts on the table
    from openinterests.app.market_page import net_tag
    live = (f' data-net="{net_tag()}" data-coin="{h(state.get("coin") or "")}" data-kind="held" data-entry="{h(hd.get("entry"))}"'
            f' data-size="{h(hd.get("size"))}" data-risk="{h(_live_risk(state.get("held") or {}))}"'
            + (f' data-lev="{h(fx["leverage"])}"' if fx.get("leverage") else ""))
    coin = state.get("coin") or ""
    size = D(str(hd["size"]))
    row = crow(ui.asset_href(coin) if coin else "#",
               f'{h(ui.short(coin))} · {"Long" if size > 0 else "Short"} {h(format(abs(size).normalize(), "f"))}',
               _re.sub(r"\s*·\s*<span data-pct>.*?</span>", "", by["P&L"][1]).strip(), f'{px(hd.get("entry"))} → '
               + (f'<span data-px>{px(mark)}</span>' if mark is not None else ui.skeleton("span", attrs=" data-px")),
               f'Liq. {px(hd.get("liq"))}' if fx.get("leverage") is not None else "", tone=by["P&L"][3], attrs=live)
    return f'<div class="ptab"{live} style="--n:{len(cols)}">{head}{cells}</div>' + phone + compact(row)


# -- the page ------------------------------------------------------------------------------------------------------

def _held(minutes: int) -> str:
    return f"{minutes // 1440} d" if minutes >= 1440 else f"{minutes // 60} h" if minutes >= 60 else f"{minutes} min"


def history_rows(trips, numbers, coin: str) -> list:
    """HISTORY'S ROWS, THE JOURNAL'S TRADES (D2, Vincent, 2026-11-13: « une seule reconstruction des trades fermés depuis
    les exécutions Hyperliquid, utilisée par Journal et History »): `coin`'s closed round trips of the account's fills
    (`history_figures.round_trips`), each with the Journal's prices, size, net and fees; its origin from the app's
    record it matches (`portfolio_page.origin_of`), none, none; its R the Journal's (`r_of`: the history's judgment)."""
    from . import portfolio_page as pf
    from openinterests.app.market_page import paris_day, price_text, r_text
    out = []
    for t in trips or ():
        if t["coin"] != coin:
            continue
        m, o, r = pf._matched(t, numbers), pf.origin_of(t, numbers), pf.r_of(t, numbers)
        net = D(str(t["net"])).quantize(D("0.01")) if t["net"] is not None else D(0)
        out.append({"at_ms": int(t["closed_ms"]), "key": int(t["closed_ms"]), "number": m[2] if m is not None else None,
                    "coin": coin,
                    "day": paris_day(int(t["closed_ms"])).rsplit(" ", 1)[0],
                    "side": t["side"] + (f" · {o}" if o else ""), "size": f"{pf._qty(t['size'])} {ui.short(coin)}",
                    "entry": price_text(t["entry"]) if t["entry"] is not None else "—",
                    "exit": price_text(t["exit"]) if t["exit"] is not None else "—",
                    "net": pf._usd(t["net"], sign=True) if t["net"] is not None else "—", "tone": "pos" if net > 0 else "neg" if net < 0 else "",
                    "r": r_text(r) if r is not None else "—",
                    "held": _held(max(0, int(t["closed_ms"]) - int(t.get("opened_ms") or t["closed_ms"])) // 60_000)})
    return sorted(out, key=lambda x: -x["at_ms"])


def closed_of(root, coin: str, net: str) -> tuple:
    """AN ASSET'S CLOSED TRADES (D2, Vincent, 2026-11-13: one reconstruction, the Journal's): `(trips, numbers)` — the
    account's closed round trips of `coin` from the fills Portfolio keeps (`account_history.kept_fills`,
    `history_figures.round_trips`), and the app's records they match, each `(coin, last exit fill ms, number, origin, initial
    risk)` as the minute's render wrote them (`trades.NETS_FILE`). Unread: no trip, never a guess."""
    from openinterests.account import files as account_files, history as account_history
    from openinterests.app import history_figures
    from openinterests.app import portfolio_page as pf
    from openinterests.app import trades as tr
    rows = account_history.kept_fills(root, net)
    #: EACH TRADE'S NET AFTER FEES AND FUNDING (history report S4): the funding Portfolio keeps (`account_history.funding`,
    #: its « portfolio » folder), never read here; not kept yet, the trade listed all the same (rule 7), its net and R
    #: « — » — never a net without its funding; so too a trade closed after the funding's last read (independent review:
    #: the fills kept can be newer, a funding read failed or the fills alone collected)
    kept = tr.kept_funding(account_history.folder(root, net) / "portfolio")
    funding, read_ms = kept if kept is not None else (None, -1)
    trips = (history_figures.netted(rows or (), funding) if funding is not None
             else [dict(t, net=None) for t in history_figures.round_trips(rows or ())])
    trips = [t if int(t["closed_ms"]) <= read_ms else dict(t, net=None) for t in trips if t["coin"] == coin]
    #: AND THE R THE HISTORY JUDGED, the account's record's (`portfolio_page.judged`): the R « Your <coin> trades » sums
    #: above them (pre-order review PRD, revision 4, slice 0) — read from the same folder as its fills
    from openinterests.account import insights
    rec = insights.record(root, net)
    trips = with_reviews(pf.judged(trips, rec), rec)
    #: THE TRADER'S RECORDS FOR THE HISTORY OWNER'S ACCOUNT ALONE, AND THE ACCOUNT'S SIGNED TRADES (Testnet switch, lot
    #: P2): its Journal's numbers, never another account's
    who = account_files.asking(root)
    return trips, ((pf.kept_numbers(root, coin) if who and who.lower() == pf.history_owner(root) else [])
                   + [n for n in pf.signed_numbers(pf.signed_trades(root, who, net)) if n[0] == coin])


def chosen_of(trips, numbers, coin: str, *, trade, closed) -> "int | None":
    """THE CLOSED TRADE AN ADDRESS NAMES: `?closed=<its close ms>` (every Journal line), or an app's trade by its number
    (`?trade=N`, its former addresses) — the key of its row in History; None when it names none of `coin`'s."""
    keys = {r["key"]: r for r in history_rows(trips, numbers, coin)}
    try:
        if closed not in (None, "") and int(closed) in keys:
            return int(closed)
        if trade not in (None, ""):
            return next((k for k, r in keys.items() if r["number"] == int(trade)), None)
    except (TypeError, ValueError):
        return None
    return None


# -- the review at the press under a closed trade (pre-order review S3.6, technical design 2.3.0, AD-84) ----------------
#: HOW A TRADE ENDED, by the kind the history pass writes on its row's `exit` (`insights.exit_of`, its last fill's
#: order in the kept order history); any other kind, or none (a row of a pass before S3.4, an order history unread),
#: « Closed » — never guessed from the price
ENDED = {"stop": "Stopped out", "target": "Target hit"}
CLOSED = "Closed"
#: THE SELECTION'S STEPS THAT CUT A FACT FROM THE ROWS (`preorder.select`: THREE, FAMILY, COMBINED): only those are
#: « Not shown »; a repeat of a tile or a row said earlier that day were shown elsewhere
CUT = ("three", "family", "combined")
#: HYPERLIQUID MAY STAMP A FILL A LITTLE BEFORE OUR CLOCK'S PRESS: `insights.SKEW_MS`, the history pass's own
#: allowance (the account module imported only where it is read; their equality tested)
SKEW_MS = 5_000


def with_reviews(trips, rec) -> list:
    """THE TRIPS WITH THEIR REVIEWS AND HOW THEY ENDED (AD-84): each trip the account's record holds — by market and
    close, as `portfolio_page.judged` matches them — carries the record row's `reviews` (`coach.join`'s items) and
    `ended` (its `exit`, `{kind, ms}`, or None); a trip the record does not hold, as given."""
    rows = {(r.get("coin"), int(r["closed_ms"])): r for r in (rec or {}).get("trades") or ()
            if isinstance(r, dict) and isinstance(r.get("closed_ms"), int)}
    out = []
    for t in trips or ():
        r = rows.get((t["coin"], int(t["closed_ms"])))
        #: THE ROW'S FIRST FILL (`kept_trades`' `opened_ms`): the trips the page draws carry none, and without it an
        #: add's review would pass for the opening order's
        opened = {"opened_ms": int(r["opened_ms"])} if r is not None and isinstance(r.get("opened_ms"), int) else {}
        out.append(t if r is None else dict(t, reviews=list(r.get("reviews") or ()), ended=r.get("exit"), **opened))
    return out


def opening_item(trip: dict) -> "dict | None":
    """THE REVIEW OF THE ORDER THAT OPENED THE TRADE (AD-84), or None: its first reviewed entry, sent at or before the
    trade's first fill — an add's review is recorded, never drawn."""
    items = sorted((it for it in trip.get("reviews") or () if isinstance(it, dict) and it.get("at") is not None),
                   key=lambda it: int(it["at"]))
    if not items or items[0].get("drawn_t_ms") is None:
        return None
    first = items[0]
    opened = trip.get("opened_ms")
    return first if opened is None or int(first["at"]) <= int(opened) + SKEW_MS else None


_DRAWN: dict = {}


def drawn_line(folder, coin: str, t_ms: int) -> "dict | None":
    """THE DRAWN LINE OF THE REVIEW RECORD AT `t_ms` on `coin` (`preorder.record`, the account's own folder), read once
    and kept in memory by (folder, coin, instant): a drawn line is never rewritten, and it is written before the press
    its item names, so before the trade it opened ever closed. Only the lines naming that instant are parsed; none
    found, None, kept as well once the file was read whole (the view refreshes every few seconds: the month's file is
    never read again for it); a file that could not be read, nothing kept. Two requests reading at once both read: the
    result is kept only after the read (review of f73c7d9a, finding 3)."""
    from pathlib import Path
    from openinterests.preorder import record
    key = (str(folder), coin, int(t_ms))
    if key in _DRAWN:
        return _DRAWN[key]
    mark = f'"t_ms": {int(t_ms)}'.encode()
    try:
        raw = Path(record.path_of(folder, t_ms)).read_bytes()
    except OSError:
        return None
    if len(_DRAWN) > 256:
        _DRAWN.clear()
    for line in raw.splitlines():
        if mark not in line or b'"drawn"' not in line:
            continue
        try:
            x = _json.loads(line)
        except ValueError:
            continue
        if isinstance(x, dict) and x.get("kind") == record.DRAWN and x.get("coin") == coin \
                and x.get("t_ms") == int(t_ms):
            _DRAWN[key] = x
            return x
    _DRAWN[key] = None
    return None


def _cut(line: dict) -> list:
    """THE FACTS THE SELECTION CUT AT THE PRESS, `[{id, left, right}]`, in the order it cut them: their words rebuilt
    from the recorded facts' figures with the recorded catalogue version (a person's version keeps its base's words)."""
    from openinterests.preorder import catalogue as cat_mod, select
    ids = [d.get("id") for d in line.get("dropped") or () if isinstance(d, dict) and d.get("step") in CUT]
    if not ids:
        return []
    facts = {f["id"]: f for f in line.get("facts") or () if isinstance(f, dict) and f.get("id") and f.get("fired")}
    side = (line.get("ticket") or {}).get("side") or "long"
    try:
        cat = cat_mod.load(line.get("catalogue"))
    except (OSError, ValueError, KeyError):
        return []
    out = []
    for fid in ids:
        f = facts.get(fid)
        if f is None or fid in {x["id"] for x in out}:
            continue
        try:
            got = select._drawn(cat, f, side)
        except (KeyError, TypeError, AttributeError):
            continue
        if got["left"]:
            out.append({"id": fid, "left": got["left"], "right": got["right"]})
    return out


def closed_review(root, net: str, trips, chosen: "int | None") -> "dict | None":
    """THE REVIEW AT THE PRESS OF THE TRADE `chosen` MARKS (AD-84, PO-REQ-84), or None — no trade marked, the trade not
    reviewed (traded before S1, outside the app, its record not read), its drawn line not found: no block, never a
    « Not reviewed » line. `{at_ms, rows: the rows shown as recorded, cut: the facts the selection cut, end, end_ms}`."""
    if chosen is None:
        return None
    trip = next((t for t in trips or () if int(t["closed_ms"]) == int(chosen)), None)
    item = opening_item(trip) if trip is not None else None
    if item is None:
        return None
    from openinterests.account import history
    try:
        line = drawn_line(history.folder(root, net), trip["coin"], int(item["drawn_t_ms"]))
    except Exception:                                   # noqa: BLE001 — no account named: no block, never a failed page
        return None
    if line is None:
        return None
    rows = [{k: r.get(k) for k in ("id", "left", "right", "colour")} for r in line.get("shown") or ()
            if isinstance(r, dict)]
    kind = (trip.get("ended") or {}).get("kind")
    return {"at_ms": int(item["at"]), "rows": rows, "cut": _cut(line), "end": ENDED.get(kind, CLOSED),
            "end_ms": int(trip["closed_ms"])}


def _utc(ms: int, dated: bool) -> str:
    from datetime import datetime, timezone
    d = datetime.fromtimestamp(ms / 1000, timezone.utc)
    return (f"{d.day} {d.strftime('%b')} " if dated else "") + d.strftime("%H:%M") + " UTC"


#: « ✓ NOTHING FLAGGED », ITS TICK DRAWN AS UNDER « PLACE ORDER » (`SCRIPT`'s `TICK`), written by the server here
TICK_SVG = ('<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 6.2l2.3 2.3 4.7-4.9" '
            'fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')
NOTHING = "Nothing flagged"


def review_block(rv: "dict | None") -> str:
    """THE BLOCK UNDER THE MARKED TRADE (the validated mock-ups of `98-pre-order-review-s3`): « At order » and the
    press's time, the rows shown in their recorded words and colours, « Not shown » and under it the facts the
    selection cut, their figure uncoloured; « ✓ Nothing flagged » only when the press showed it (a press whose fired
    facts were all repeats or said earlier that day showed no row and no tick: none here either; review of f73c7d9a,
    finding 2); then how it ended and when. The date beside each time only when the order's UTC day differs from the
    exit's."""
    if not rv:
        return ""
    from datetime import datetime, timezone
    days = {datetime.fromtimestamp(ms / 1000, timezone.utc).date() for ms in (rv["at_ms"], rv["end_ms"])}
    dated = len(days) > 1

    def row(cls: str, left: str, right: str, fid: str = "") -> str:
        at = f' data-id="{h(fid)}"' if fid else ""
        return (f'<div class="rv-row {cls}" role="listitem"{at}><span class="rv-l">{left}</span>'
                f'<span class="rv-r">{right}</span></div>')
    #: THE TICK IN ITS RECORDED WORDS (« Nothing flagged » to v0005, « Nothing against your long » from v0006, round 29)
    body = "".join(row("rv-white", TICK_SVG + h((r.get("left") or "").lstrip("✓").strip() or NOTHING), "", "NOTHING")
                   if r.get("id") == "NOTHING" else
                   row(f'rv-{h(str(r.get("colour") or "white"))}', h(r.get("left") or ""), h(r.get("right") or ""),
                       str(r.get("id") or "")) for r in rv["rows"])
    if rv["cut"]:
        body += row("rv-white jt", "Not shown", "")
        body += "".join(row("rv-white rec", h(c["left"]), h(c["right"]), c["id"]) for c in rv["cut"])
    return (f'<div class="rv jrv" role="list">{row("rv-white jt", "At order", h(_utc(rv["at_ms"], dated)))}{body}'
            f'{row("rv-white jt", h(rv["end"]), h(_utc(rv["end_ms"], dated)))}</div>')


def history_tab(rows: list, *, chosen: "int | None" = None, review: "dict | None" = None) -> str:
    """HISTORY (UX-M1 t8c): the asset's closed trades, newest first — Closed, Side, Size, Entry, Exit, Net, R, Held; the
    trade opened from the Journal first and marked, the others after it; under the marked trade, on the computer's
    row and the phone's card, its review at the press (`review`, `closed_review`'s; pre-order review S3.6, AD-84),
    written here with History so nothing below it moves and its tick never blinks at a refresh."""
    if not rows:
        return ""
    rows = sorted(rows, key=lambda r: (r["key"] != chosen, -r["at_ms"]))
    cols = ("Closed", "Side", "Size", "Entry", "Exit", "Net", "R", "Held")
    from .portfolio_page import NET_INFO
    #: « NET » AFTER FEES AND FUNDING, SAID BEHIND ITS ⓘ (history report S4, HR-REQ-106)
    head = "".join(f'<span class="th rinfo">{c}{NET_INFO}</span>' if c == "Net" else f'<span class="th">{c}</span>'
                   for c in cols)
    cells = ""
    phone = rows_ = ""
    block = review_block(review) if chosen is not None else ""
    for k, r in enumerate(rows):
        sel = " sel" if chosen is not None and r["key"] == chosen else ""
        vals = (r["day"], r["side"], r["size"], r["entry"], r["exit"], r["net"], r["r"], r["held"])
        cells += "".join(f'<span class="td{sel}{" s0" if sel and i == 0 else ""}{" " + r["tone"] if i in (5, 6) and not sel else ""}">'
                         f'{h(v)}</span>' for i, v in enumerate(vals))
        #: ON A PHONE (UX-M1 t8c): the trade chosen as a card, figure by figure; the others one line each
        if sel or chosen is None and k == 0:
            phone += (f'<div class="hcard{sel}">' + "".join(_hr(c, h(v), r["tone"] if c in ("Net", "R") else "")
                                                             for c, v in zip(cols, vals)) + "</div>"
                      + (block if sel else ""))
        else:
            phone += (f'<div class="hrow"><span>{h(vals[0])} · {h(vals[1])}</span>'
                      f'<b class="{r["tone"]}">{h(vals[5])} · {h(vals[6])}</b></div>')
        coin = r.get("coin") or ""
        fig = h(r["net"]) + ("" if r["r"] == "—" else f' · {h(r["r"])}')
        rows_ += crow((ui.asset_href(coin) + f"?closed={r['key']}") if coin else "#",
                      f'{h(ui.short(coin))} · {h(r["side"])} · {h(r["day"])}', fig,
                      f'{h(r["size"])} · {h(r["entry"])} → {h(r["exit"])}', f'Held {h(r["held"])}', tone=r["tone"],
                      attrs=' aria-current="true"' if sel else "") + (block if sel else "")
    return (f'<div class="ptab hist" style="--n:8">{head}{cells}</div><div class="ptabm">{phone}</div>'
            + compact(rows_))


def chart_payload(coin: str, state: dict, candles: list, *, now_ms: int, net: str) -> dict:
    """THE CHART'S PRICES FOR THE ASSET'S STATE: the preparation's; a trade under way its own — its limit (on the book
    once placed), its stop and Target; filled, the fill and what really rests (`market.held_lines`). The page draws it
    first; the preparation's answers redraw it in place."""
    #: A MARKET NOT TRADED HERE DRAWS NO PLAN (independent review, 2026-11-07): its block says « — », its chart nothing
    draft = {} if state.get("not_traded") else state.get("draft") or {}
    m = state.get("trade") or {}
    if m:
        draft = {"kind": m.get("kind"), "entry": m.get("limit"), "stop": m.get("stop"), "target": m.get("target")}
    p = payload(coin, candles, draft=draft, price=D(state["now"]) if state.get("now") else None, now_ms=now_ms, net=net)
    held = (state.get("held") or {}).get("lines")
    if held:
        #: EACH LINE SAYS WHAT IT IS, IN POSITION TOO (Vincent, 2026-11-03: « stop loss, target ou entry »): the entry
        #: filled, its stop and its Target; a part still resting keeps its own name
        names = {"Entry": "Entry", "Stop": "Stop loss", "Target": "Target"}
        held = [dict(l, name=names[l["title"]]) if l["title"] in names else l for l in held]
        p = dict(p, held=held, entry=held[0]["price"])
    elif state.get("on_book"):
        p = dict(p, held=[dict(x, role="placed") if x["title"] == "Entry" else x for x in p["held"]])
    #: THE PLOT ON THE PAGE'S ONE SURFACE (framing 106, DIRECTION §3.1: `bg`, the whole page and the plot)
    return dict(tagged(p, state), bg=PAGE_BG)


#: THE ORDER LINES' COLOURS ON THIS PAGE (framing 106, round 3, rule 5: « Red is the stop, Liq. price and down; green the
#: target and up; white the entry »), the page's palette (`ui.py`'s `--oi-up`, `--oi-down`, `--oi-text`)
TAG_COLOURS = {"Stop": "#F0616D", "Target": "#3DD68C", "Liquidation": "#F0616D", "Entry": "#ECEDEF", "Limit": "#ECEDEF"}


def _money_pnl(x: D) -> str:
    """A P&L AS THE TICKET AND THE BLOCK WRITE IT (`level_hat`): « −$25.35 », « +$94.65 »."""
    return f'{"−" if x < 0 else "+" if x else ""}${abs(x):,}'


def _num(text) -> "D | None":
    """A FIGURE THE PAGE WROTE (« $41,143 », « 0.05 BTC · $2,240 »), read back; None when it holds none."""
    try:
        return D(str(text).split()[0].replace("$", "").replace(",", ""))
    except Exception:                                                                       # noqa: BLE001
        return None


def tagged(p: dict, state: dict) -> dict:
    """THE CHART'S ORDER LINES AS TRADINGVIEW'S, ON THIS PAGE (framing 106, lot 6b; `position-open-1280`, `limit-1280`,
    `order-resting-1280`, `ticket-review-1280`; `market.chart_tags`): each line of the order, the position or its Liq.
    price in its colour, with its tag — « Stop −$25.35 », « Target +$94.65 », « Liq. price »; an entry its price alone —;
    the P&L the ticket's and the block's own figure (`level_pnl`, size × distance from the entry, no fee), counted again by
    the chart while a line is dragged (`pnl`); the box's label, « RR 2.2 » while preparing, « Long 0.05 » once held.
    A preparation's Liq. price, the ticket's estimate, drawn and tagged, never weighed by the frame (`frame`)."""
    held, out = [dict(x) for x in p.get("held") or ()], {}
    hd = (state.get("held") or {}).get("held") or {}
    short = (state.get("trade") or state.get("draft") or {}).get("direction") == "short"
    if hd.get("entry") and hd.get("size"):
        #: A POSITION: its P&L signed, from its entry (the block's `level_hat`)
        qty, at, gain = abs(D(str(hd["size"]))), D(str(hd["entry"])), False
        out["boxlab"] = f'{"Short" if short else "Long"} {_sized(qty)}'
        out["quiet"] = True
    elif state.get("on_book"):
        #: AN ORDER RESTING: its risk and gain at its size, from its limit (`_block_on_book`)
        qty, at, gain = _num(state.get("size")), _num((state.get("trade") or {}).get("limit")), True
        rr = (state.get("trade") or {}).get("rr")
        out["boxlab"] = f"RR {rr}" if rr and rr != "—" else None
    else:
        #: A PREPARATION: the ticket's risk beside its stop, its gain beside its Target (`_stop_risk`, `_target_gain`)
        fig = state.get("figures") or {}
        qty, at, gain = (_num(fig.get("qty")) if fig.get("qty") else None), (_num(fig.get("at")) if fig.get("at") else None), True
        rr = fig.get("rr")
        out["boxlab"] = f"RR {rr}" if rr and rr != "—" and p.get("target") else None
        liq = _num(fig.get("liq")) if fig.get("liq") and qty else None
        if liq and liq > 0:
            held.append({"price": float(liq), "title": "Liquidation", "name": "Liquidation", "frame": False})
    sized = bool(qty and qty > 0 and at and at > 0)
    #: A POSITION'S STOP OR TARGET OF A FIXED SIZE: the P&L on what its order covers, the block's figure (`block.shown`)
    on = ((state.get("held") or {}).get("block") or {}).get("shown") or {}
    of = {k: D(on[k.lower()]["sz"]) for k in ("Stop", "Target") if hd and sized and on.get(k.lower())
          and 0 < D(on[k.lower()]["sz"]) < qty}
    for x in held:
        k = x["title"]
        if k not in TAG_COLOURS or x.get("idea"):
            continue
        x["color"] = TAG_COLOURS[k]
        if k in ("Stop", "Target"):
            if not sized:
                x["tag"] = k
                continue
            v = level_pnl(of.get(k, qty), at, x["price"], short=short)
            if gain:
                v = abs(v) if k == "Target" else -abs(v)
            x["tag"] = f"{k} {_money_pnl(v)}"
        else:
            x["tag"] = "Liq. price" if k == "Liquidation" else ""
    if sized:
        out["pnl"] = {"qty": float(qty), "at": float(at), "short": short, "abs": gain,
                      #: A LIMIT BEING PREPARED, ITS ENTRY DRAGGED: the P&L counted from the entry line where it is
                      "follow": bool(not hd and not state.get("on_book") and (state.get("draft") or {}).get("kind") == "limit"),
                      **({"of": {k: float(v) for k, v in of.items()}} if of else {})}
    #: A POSITION'S BOX TO THE STOP AND THE TARGET IN FORCE (a stop moved since the order, Hyperliquid's read)
    by = {x["title"]: x["price"] for x in held}
    if hd and by.get("Stop") and by.get("Target"):
        out.update(stop=by["Stop"], target=by["Target"])
    return dict(p, held=held, tags=True, **out)


#: THE PAGE'S SURFACE (framing 106, DIRECTION §3.1), its style's `--oi-bg` and its chart's background
PAGE_BG = "#0B0C0E"


def trade_ideas(root, now_ms: int, **k) -> tuple:
    """THE TRADE IDEAS FOR AN ASSET'S PAGE (Trade Ideas mandate §5.1, §7): read here, a renderer, for the desk that serves
    the page — the order path never reads them (`pages.trade_ideas`)."""
    from .pages import trade_ideas as read
    return read(root, now_ms, **k)


def ideas_html(coin: str, ideas, row: "dict | None", *, idea: "str | None", asked: "str | None",
               prepare: bool, ended: "dict | None" = None, mark=None, followed: "list | None" = None,
               signal: "dict | None" = None, fresh: bool = True) -> tuple:
    """THE ASSET'S IDEAS AND THE ONE OPEN, ONE RULE FOR THE PAGE AND ITS MINUTE (Trade Ideas mandate §5.1; Strategies ›
    Ideas mandate §5.2): above the trade block; the one the address names open, never another (issue #1320); named and
    unknown (`asked`, `pages.idea_fate`), « Idea not found ». « Use this plan » only while the block prepares, on a
    market the order's network trades; ended (`ended`, the idea itself), its « Ended » card. `(html, the idea open)`.
    `mark`: THE ORDER NETWORK'S PRICE (§5.4; Vincent's objection on 2e975c87: the card offered a Long the ticket refused
    at once) — it decides the card's RR and « Use this plan », as the ticket's quote and bound do; None, not read: « — »
    and no plan, never Mainnet's in its place. The card's « Mainnet price » is the row's, the idea's own."""
    from openinterests.app import idea_card
    from .pages import ENDED, UNKNOWN
    live, _strategies, untraded = ideas or ([], [], frozenset())
    #: A TRADE SIGNAL OF THE MARKET (`signal_card`, the Break / Bounce engine's), IN THE IDEA CARD'S PLACE (RETRAIT-SURFACES
    #: §3: « la carte d'idée lit les hypothèses »): its card, its « Copy trade » only while the block prepares on a
    #: market the order's network trades, its zone judged on its own market's price (`row`'s mark), current (`fresh`)
    if signal is not None:
        from openinterests.app import signal_card
        return (signal_card.card(signal, price=(row or {}).get("mark"), current=fresh,
                                 use=prepare and coin not in untraded), None)
    #: THE STRATEGIES FOLLOWED, AND THE IDEA THE ADDRESS NAMES (Vincent, 2026-11-15: « j'ai unfollow les 3 strategies et
    #: pourtant […] les trade ideas »): `followed` None — no choice written, every strategy in service followed
    mine = [i for i in live if i["coin"] == coin and (followed is None or i["strategy"] in followed or i["id"] == idea)]
    opened = idea_card.opened(mine, idea)
    lost = idea is not None and opened is None and asked == UNKNOWN
    return (idea_card.block(coin, mine, row, mark=mark, price=(row or {}).get("mark"), chosen=idea,
                            use=prepare and coin not in untraded, lost=lost,
                            ended=ended if opened is None and asked == ENDED else None), opened)


def centre_table(capture, bases, extra, table: dict, now_ms: int) -> dict:
    """THE CENTRE KEEPS ITS CAPTURE'S FIGURES (D4 governs the lists, Markets and the left pane): a late capture's table
    holds no value, and the header, the Data tab and the ticket's funding are the asset's own, read as before."""
    return columns.facts(capture, bases, extra) if columns.is_stale(capture, now_ms) else table


def waiting(coin: str) -> str:
    """THE TICKET'S PLACE WHILE THE PAGE WAITS FOR ITS ACCOUNT'S VIEW (independent review of be330711, finding 2): a
    neutral card of a fixed height — no side, no button, no word: it pretends no state."""
    return (f'<div class="tb prep twait" id="oiprep" data-coin="{h(coin)}">'
            + "".join(f'<div class="hr">{ui.skeleton("span")}{ui.skeleton("b")}</div>' for _ in range(8)) + "</div>")


#: THE TICKET'S FOOT (framing 106, lot 6, round 3: « the account foot (Available, Margin used) »): hidden until the
#: account's view gives both figures (`SCRIPT`'s `foot`); never for a visitor nor an account not trading here
FOOT = ('<div class="tfoot" id="oiacc" hidden><div class="acc"><span>Available</span><b data-av></b></div>'
        '<div class="acc"><span>Margin used</span><b data-mu></b></div></div>')


def ticket(state: dict, row: "dict | None") -> str:
    """THE TICKET AS THE PAGE AND ITS IN-PLACE REDRAW BOTH DRAW IT (served a77eac4f, 2026-11-14: the redraw lost its
    « Funding » row): the panel, with the asset's funding rate from its capture row."""
    return panel(dict(state, funding_rate=(row or {}).get("funding")))


def page(coin: str, *, capture, bases, config, origin: "int | None", states: dict, hrefs: dict, state: dict,
         candles: list, now_ms: int, net: str, cvd_pair=None, books=None, history=(), orders=(), trade=None, extra=None,
         left=None, off=frozenset(), ideas=None, idea: "str | None" = None, from_ideas: bool = False,
         asked: "str | None" = None, followed: "list | None" = None, ended: "dict | None" = None,
         order_mark=None, now_px=None, prev_day=None, series_url: "str | None" = None, common: bool = False,
         on_trade: bool = False, signal: "dict | None" = None, context: str = "", panes_url: "str | None" = None, levels_url: "str | None" = None,
         review: "dict | None" = None) -> str:
    """THE ASSET'S PAGE: the Market data column on the left (framing 88, lot 2; `market_data`), the centre — header,
    chart, tabs —, the trade panel on the right. `left`: `(table, per_market)` kept by the caller while the capture, the
    bases and the facts hold. `asked`: what became of the idea the address names when it is not live. `series_url`:
    where the column's open interest series is read. `common` (plan A3, lot 3): the page for nobody — its chip's place,
    its ideas, ticket and tabs blurred and inert until the account's view fills them (`SCRIPT`, `/api/asset/view`).
    `origin`, `states`, `hrefs` and `from_ideas` are kept for the callers: Markets' list no longer shows here."""
    #: WAITED FOR, BLURRED AND INERT (plan A3, lot 3) — to the keyboard too, from the first bytes (Codex on 8f0bf92b):
    #: what the account's view fills
    wait = ' oi-view" aria-busy="true" inert="' if common else ""
    #: THE IDEAS, ASKED AFTER THE TICKET (independent review of be330711, finding 1): theirs blurred until they answer
    wait_ideas = ' oi-ideas" aria-busy="true" inert="' if common else ""
    table, per = left if left is not None else (columns.facts(capture, bases, extra, now_ms=now_ms), None)
    #: D4 HERE TOO (independent review of L3): a late capture shows no value, said as on Markets
    stale = columns.is_stale(capture, now_ms)
    cfg = config or columns.default()
    live = (ideas or ([], [], frozenset()))[0]
    from openinterests.app import idea_card
    #: ITS PAGE TOO: header, block and chart at the main network's prices, one source (D1)
    if coin in off:
        net = "main"
    centre = centre_table(capture, bases, extra, table, now_ms)
    f = centre.get(coin)
    #: AN ORDER WITHOUT A POSITION IS « On the book » (decision 6, 2026-11-21), in the header as in Markets
    side = side_of(states.get(coin), state)
    p = chart_payload(coin, state, candles, now_ms=now_ms, net=net)
    #: THE PANES OF MARKET DATA'S TILES (framing 88, lot 5): where each is read once opened — the desk's series per candle,
    #: Binance's spot pair and USDⓈ-M perpetual; nothing read while they are off
    if panes_url:
        p = dict(p, panes=panes_of(coin, panes_url, levels_url))
    #: THE ASSET'S IDEAS (Trade Ideas mandate §5.1): above the trade block; the one the user came by open — on the chart,
    #: its level, stop and Target while no price of a preparation or a trade is drawn. « Use this plan » only while the
    #: block prepares: a trade under way on the asset leaves none (§11, proof 6)
    #: A LINK NAMING AN IDEA NO LONGER LIVE OPENS NONE, never another of the asset (issue #1320)
    block, opened = ideas_html(coin, ideas, f, idea=idea, asked=asked, prepare=state.get("panel") == "prepare",
                               ended=ended, mark=order_mark, followed=followed, signal=signal, fresh=not stale)
    if opened and not p.get("held"):
        p = dict(p, held=idea_card.lines(opened))
    #: A TRADE SIGNAL'S LEVELS (`signal_card.lines`, marked `idea` as an idea's) and its level's contacts, while no
    #: price of a preparation or a trade is drawn
    if signal is not None and not p.get("held"):
        from openinterests.app import signal_card
        p = dict(p, held=signal_card.lines(signal), abc=signal_card.marks(signal))
    #: OPENED FROM AN IDEA, THE CHART AND DATA ON ITS UNIT (Vincent, 2026-11-21: 4h → 4h and 4h, Daily → 1d and 24h): the
    #: chart's first unit, never the user's last choice kept in this browser (`SCRIPT`: `oi.tf` neither applied nor
    #: written); Data's window, never Markets' timeframe
    born = idea_card.named(live, coin, idea)
    unit = idea_card.CHART_TF.get(born["unit"]) if born else None
    if unit:
        p = dict(p, open_tf=unit)
    period = idea_card.DATA_PERIOD.get(born["unit"]) if born else None
    born_tf = f' data-idea-tf="{unit}"' if unit else ""
    from openinterests.app.market_page import chart_html
    rows = list(orders)
    orders, position, hist = orders_tab(state, rows), position_tab(state), history_tab(list(history), chosen=trade,
                                                                                         review=review)
    #: OPENED FROM THE JOURNAL, ITS HISTORY FIRST (independent review, objection 3): the trade chosen, marked
    active = opened_tab(trade, hist, position, rows)
    below = tabs({"Orders": orders, "Positions": position, "History": hist}, active=active,
                 counts={"Orders": sum(1 for o in rows if o["open"]), "Positions": 1 if position else 0,
                         "History": len(history)})
    #: THE MARKET DATA COLUMN (framing 88, lot 2), in place of Markets' list and of the Data tab: Markets' figures for
    #: the asset, its period Markets' timeframe — an idea's unit when opened from one
    left = market_data.column(coin, f, period=period or (cfg.get("scope") or {}).get("tf") or "24h", pair=cvd_pair,
                              books=books, series=series_url, levels=levels_url, updated_ms=(capture or {}).get("t_ms"))
    #: NO DATE AND TREND LINE OVER THE UNITS (Vincent, 2026-12-06: « retirer ligne date/tendance au-dessus des
    #: timeframes »): the signal's `context` is no longer written on this page — its facts stay on its card and on Home
    #: ON A PHONE: the header and the chart, the trade panel, then the tabs (UX-M1, a6); on a desktop the tabs under
    #: the chart, the panel beside them
    #: FROM THE JOURNAL, ON A PHONE, THE TRADE CHOSEN BEFORE A NEW PREPARATION (UX-M1 t8c; objection 4): its History
    #: then the panel; from anywhere else the panel first (a6)
    #: FOR NOBODY, BY ITS ADDRESS (`on_trade`, finding 2): a page opened on a trade keeps its order once filled
    first = " hfirst" if active == "History" or (common and on_trade) else ""
    if common and block:
        block = block.replace('<div class="ideas"', f'<div class="ideas{wait_ideas}"', 1)
    #: FOR NOBODY, THE TICKET'S PLACE — AND A VISITOR'S TICKET, put there by the page on a 401 (plan A5 §6, mockup 02)
    side_ticket = (waiting(coin) + f'<template id="oivisit">{ticket(dict(state, now_px=now_px, visitor=True), f)}</template>'
                   if common else ticket(dict(state, now_px=now_px), f))
    #: THE ORDER NETWORK'S MIDS JUST READ SEED THE PAGE'S OTHER PRICES OF THAT NETWORK (`ui.seed_script`, its rows)
    #: HYPERLIQUID'S PAGE PLAN (framing 106, lot 1; Vincent, 2026-12-21: « j'adore, bravo. Je valide ! »): the header
    #: strip, the chart, Market data in the middle column, the ticket's column the whole height on the right, Positions,
    #: Orders and History under the chart. ON A PHONE, Chart, Market data and Positions are three tabs under the header
    #: (`PHONE_TABS`), the chart first — History first when the page opens on it —; the ticket after them, as before
    pt = "pos" if first else "chart"
    body = (ui.seed_script(now_px, "test", now_ms)
            + f'<div data-net="{h(net)}" data-coin="{h(coin)}"><div class="v6"><div class="dgrid{first}" data-pt="{pt}">'
            f'<div class="dtop">{head(coin, f, side=side, live_mark=net == "test" and coin not in off, now_px=now_px, prev_day=prev_day)}</div>'
            + phone_tabs(pt)
            + f'<div class="dchart"{born_tf}>{signal_line(state.get("strategy"), now_ms)}{chart_html(p)}</div>'
            + left
            + f'<div class="dpos{wait}">{below}</div>'
            #: THE TICKET'S COLUMN (framing 106): the ideas and the ticket, one scroll of its own on a computer
            #: THE IDEA AND THE ACCOUNT AT THE COLUMN'S FOOT, UNDER THE TICKET (framing 106, lot 6, round 3: « the idea row
            #: moved to the column's foot », « the account foot (Available, Margin used) »): the ideas stay first in the
            #: page's order (their script inserts them there), the column's style puts them after the ticket
            f'<div class="dright"><div class="dside{wait}">{block}{side_ticket}{FOOT}</div></div>'
            '</div></div></div>'
            #: ON A PHONE, THE PANEL'S ACT STAYS IN REACH (mandate §7, criterion 3; UX-M1 a9): once its button leaves the
            #: screen, the same button at the bottom, above the tabs — the same press, never another
            #: A NAVIGATION, NEVER THE SEND (§0octies, A): it brings the block back on screen
            + '<div class="adock" hidden><button type="button" class="go nav">Go to order ↑</button></div>'
            #: THE PHONE'S BAR (framing 106, DIRECTION §1.2; build rule 13): Long and Short while no position and no order
            #: rests on this coin, else one neutral button, « Position » or « Order »; a press opens the ticket's column
            #: as a sheet (`SCRIPT`'s `pbar`), a side pressed chosen first by the ticket's own gesture
            + '<div class="pbar" hidden></div>'
            + f"<script>{SCRIPT}</script>")
    #: OPENED FROM IDEAS, THE WATCHLIST LIT (§5.1)
    #: THE TAB'S TITLE, THE HEADER'S PRICE IN IT (framing 88, C20): the order network's mid the header shows at once, else
    #: its Mark — the stream then keeps it as the header (`SCRIPT`'s `tabTitle`)
    live = net == "test" and coin not in off
    shown_px = (now_px or ({}, None))[0].get(coin) if live else (f or {}).get("mark")
    page = ui.shell(f"{ui.short(coin)}", "Watchlist" if from_ideas else "Markets", body, wide=True,
                    common=common, tab=tab_title(coin, shown_px)).replace('<div class="page wide">', '<div class="page wide tri">', 1)
    #: THE PAGE WAITS FOR ITS ACCOUNT'S VIEW, not for a common page's part (`ui.LIVE_JS` leaves it to `SCRIPT`)
    return page.replace('<html lang="en" data-oi-part="wait">', '<html lang="en" data-oi-part="wait" data-oi-view>', 1) \
        if common else page


#: THE PAGE'S SCRIPT: the tabs; the preparation's gestures — Long · Short, Market · Limit, a price's menu (« Type a
#: price », then its sheet: Cancel · Save) — kept by the desk (`/api/asset/prepare`), then the page read again
SCRIPT = r"""(function(){
//: THE PHONE'S THREE TABS (framing 106, `phone_tabs`): the grid's `data-pt` says which part is shown
function ptab(k){var dg=document.querySelector(".dgrid");if(!dg)return;dg.dataset.pt=k;
  [].forEach.call(document.querySelectorAll(".dtabs3 [data-pt]"),function(b){b.setAttribute("aria-selected",b.dataset.pt===k?"true":"false");});}
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest(".dtabs3 [data-pt]");if(b)ptab(b.dataset.pt);});
window.oiPtab=ptab;
//: A TAB NEVER MAKES THE PAGE JUMP (Vincent, 2026-11-10: « c'est comme si la page sautait et remontait tout en haut »):
//: the tabs' area keeps the tallest height it showed, so a shorter panel never shortens the page under the reader
document.querySelectorAll(".btabs [data-tab]").forEach(function(b){b.addEventListener("click",function(){
  var ps=document.querySelectorAll("[data-panel]"),box=ps.length?ps[0].parentNode:null;if(framed())box=null;
  if(box)box.style.minHeight=Math.max(box.offsetHeight,parseFloat(box.style.minHeight)||0)+"px";
  document.querySelectorAll(".btabs [data-tab]").forEach(function(x){x.classList.toggle("on",x===b);});
  ps.forEach(function(p){p.hidden=p.dataset.panel!==b.dataset.tab;});});});
//: THE TABS AT THE WINDOW'S FOOT (the fixed frame, Vincent, 2026-12-22): closed as the page opens; a tab opens its table
//: over the chart's foot, pressed again, the chevron or Escape closes it; nothing under it moves
function framed(){return !!(window.matchMedia&&window.matchMedia("(min-width:900px) and (min-height:600px)").matches);}
(function(){var D=document.querySelector(".dpos"),T=D&&D.querySelector(".btabs");if(!T)return;
  function open(on){D.classList.toggle("open",on);var f=T.querySelector(".bfold");if(f){f.setAttribute("aria-expanded",on?"true":"false");f.setAttribute("aria-label",on?"Close":"Open");}
    [].forEach.call(T.querySelectorAll("[data-tab]"),function(b){b.setAttribute("aria-expanded",on&&b.classList.contains("on")?"true":"false");});}
  T.addEventListener("click",function(e){var b=e.target.closest("[data-tab],.bfold");if(!b||!framed())return;
    var was=D.classList.contains("open");
    if(b.classList.contains("bfold")){e.stopPropagation();return open(!was);}
    if(was&&b.classList.contains("on")){e.stopPropagation();e.preventDefault();return open(false);}open(true);},true);
  //: ESCAPE CLOSES ONE THING, THE TOP ONE (build rule 2): what was open is read before anyone closes it
  window.addEventListener("keydown",function(e){if(e.key==="Escape")window.oiEscBusy=!!window.oiProposal||!!document.querySelector(".pm,.wz,.cpop,.sheet[open],.i3d,.lgm[open]");},true);
  window.addEventListener("keydown",function(e){if(e.key!=="Escape"||e.defaultPrevented||window.oiEscBusy||!framed()||!D.classList.contains("open"))return;open(false);});
  window.oiDock=open;
  //: THE POSITION'S P&L BESIDE « Positions », the table's own live figure (`data-pnl`), so that it is read with the table
  //: closed: this market's row alone, the table holding every position of the account; none without one on this market
  var panel=D.querySelector('.bpanel[data-panel="Positions"]'),tab=T.querySelector('[data-tab="Positions"]');
  function pnl(){var m=document.getElementById("oiprep"),q=m&&[].filter.call(panel.querySelectorAll("[data-pnl]"),function(x){var r=x.closest("[data-coin]");
      return r&&r.dataset.coin===m.dataset.coin;})[0],t=q?q.textContent.trim():"",s=tab.querySelector(".bpnl");
    if(!/\d/.test(t)){if(s)s.remove();return;}
    if(!s){s=document.createElement("span");s.className="bpnl";tab.appendChild(s);}
    if(s.textContent!==t)s.textContent=t;s.className="bpnl "+(/^[+]/.test(t)?"pos":/^[-\u2212]/.test(t)?"neg":"");}
  if(panel&&tab){pnl();new MutationObserver(pnl).observe(panel,{subtree:true,childList:true,characterData:true});}
  open(false);})();
//: OPENED ON A CLOSED TRADE, THE PAGE SHOWS IT (independent review of 989672ec: on a laptop it sat under the fold): its
//: row in History brought into view — a phone already shows History first; THE ONE SHOWN, the table's or the right
//: column's (framing 90, C26, second review of 7f424033)
//: — AT THE WINDOW'S FOOT, ITS TABLE OPENED FIRST (the fixed frame): closed, the trade the address names would be unseen
function toClosed(){var q=new URLSearchParams(location.search);if((q.get("closed")||q.get("trade"))&&framed()&&window.oiDock&&document.querySelector('.bpanel[data-panel="History"]:not([hidden])'))oiDock(true);
  var r=[].filter.call(document.querySelectorAll('.bpanel[data-panel="History"]:not([hidden]) .td.sel,.bpanel[data-panel="History"]:not([hidden]) .crow[aria-current]'),function(e){return e.offsetParent;})[0];
  if(r&&(q.get("closed")||q.get("trade"))&&!(window.matchMedia&&window.matchMedia("(max-width:899px)").matches))
    r.scrollIntoView({block:"center"});}
//: THE PAGE FOR NOBODY WAITS FOR ITS ACCOUNT'S VIEW (plan A3, lot 3: `<html data-oi-view>`): both run once it is in
var VIEWING=document.documentElement.hasAttribute("data-oi-view");
//: THE BANNER OF POSITIONS WITHOUT A STOP DRAWN FROM THIS PAGE'S VIEW, WHICH CARRIES THEM (`nostop`, `oiNoStopDraw`):
//: never read again on its own route here (Testnet session of 2026-11-23: the same reads at Hyperliquid twice a minute
//: and after each gesture, `ui.LIVE_JS`)
window.oiNoStopByView=true;
if(!VIEWING)toClosed();
//: ONE IDEA OPEN AT A TIME (Trade Ideas mandate §5.1): another one opened is the page of that idea — its card and its
//: lines on the chart
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest(".idea.shut .ih");if(!b)return;
  var u=new URL(location.href);u.searchParams.set("idea",b.dataset.idea);location.replace(u.toString());});
//: THE OPEN CARD, FOLDED, NEVER LOCKED (Vincent, 2026-11-15: « je ne peux pas déplier le bloc idea »): its header folds
//: and unfolds it in place, and says which
function fold(card,shut){card.classList.toggle("used",shut);var b=card.querySelector("button.ih");
  if(b)b.setAttribute("aria-expanded",shut?"false":"true");
  //: ITS STATE IN WORDS (Vincent, 2026-12-06: no fold sign): « Show » folded, « Hide » open
  var w=b&&b.querySelector(".shw");if(w)w.textContent=shut?"Show":"Hide";
  //: ITS LEVELS ON THE CHART WITH IT (Vincent, 2026-11-21: « seulement tant que sa carte est ouverte »): the lines in
  //: force drawn again, the idea's left out while it is folded (`oiIdeaShown`)
  if(window.oiReplan)window.oiReplan(window.oiPlanP||{});}
//: THE IDEA'S LEVELS ARE DRAWN WHILE ITS CARD IS OPEN (`idea_card.lines`, marked `idea`): read by the chart at each draw
window.oiIdeaShown=function(){var c=document.querySelector("#oiideas .idea:not(.shut):not(.gone):not(.ended)");
  return !!c&&!c.classList.contains("used");};
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest(".idea:not(.shut) button.ih");if(!b)return;
  var c=b.closest(".idea");fold(c,!c.classList.contains("used"));});
var P=document.getElementById("oiprep");if(!P)return;var coin=P.dataset.coin;
var G=P.querySelector(".go"),K=document.querySelector(".adock"),KB=K&&K.querySelector("button"),IO=null,
  PB=document.querySelector(".pbar");
//: THE PHONE'S BAR (framing 106, DIRECTION §1.2; build rule 13, `default-400`, `ticket-sheet-400`, `position-sheet-400`):
//: while the ticket prepares, Long and Short — a press chooses that side by the ticket's own gesture (`data-set`, its
//: save, never another), then opens the ticket's column as a sheet; a position or an order on this coin, one neutral
//: button, « Position » or « Order », that opens its block as the sheet. The sheet closes on its handle, outside it,
//: Escape or the system's back (rule 7); nothing is sent by the bar
function sheetOn(){return document.documentElement.classList.contains("oisheet");}
//: A DOUBLE TAP NEVER PRESSES THE SHEET (review of c66b352d, finding 1: the sheet opened under the finger, its « Place
//: order » or « Cancel order » under the bar's band): for 400 ms after it opens, the sheet takes no pointer and a tap
//: on its backdrop is ignored — the second tap of a double tap lands on nothing
var PGUARD=0;
function tsheet(on,popped){var R=document.querySelector(".tri .v6 .dright"),H=document.documentElement;if(!R)return;
  var S=document.querySelector(".pscrim");
  if(on){if(!S){S=document.createElement("div");S.className="pscrim";
      S.addEventListener("click",function(){if(Date.now()<PGUARD)return;tsheet(false);});
      document.body.appendChild(S);}
    if(!sheetOn()){PGUARD=Date.now()+400;R.classList.add("pguard");
      setTimeout(function(){R.classList.remove("pguard");},400);}
    if(!R.querySelector(".phandle"))R.insertAdjacentHTML("afterbegin",'<button type="button" class="phandle" aria-label="Close"></button>');
    if(!sheetOn()){H.classList.add("oisheet");try{history.pushState({oisheet:1},"");}catch(x){}}
    R.scrollTop=0;return;}
  if(!sheetOn())return;H.classList.remove("oisheet");if(S)S.remove();
  if(!popped){try{if(history.state&&history.state.oisheet)history.back();}catch(x){}}}
document.addEventListener("click",function(e){if(e.target.closest&&e.target.closest(".phandle"))tsheet(false);});
//: LONG AND SHORT ONLY WHILE THE TICKET'S OWN SIDE BUTTONS ARE LIVE (rule 13; adversarial review of 97ce57ad, finding
//: A: a « Short » pressed at the Confirm step or on a gesture under review opened a one-press send of the other side):
//: otherwise one button, « Position » for a position held (`data-held`, drawn by the server), else « Order »
function pbar(){if(!PB)return;
  var ls=P.classList.contains("prep")&&!P.classList.contains("conf")&&!P.classList.contains("sumr")
      &&P.querySelectorAll('.lsx [data-set="direction"]:not([disabled])').length===2,
    k=ls?"ls":P.dataset.held==="position"?"Position":"Order";
  if(PB.dataset.k!==k){PB.dataset.k=k;
    PB.innerHTML=k==="ls"?'<button type="button" class="l" data-pb="long">Long</button><button type="button" class="s" data-pb="short">Short</button>'
      :'<button type="button" class="n" data-pb="open">'+k+'</button>';}
  PB.hidden=false;}
//: THE SIDE LAST ASKED, NOT THE SIDE DRAWN (review of c66b352d, finding 2: Short then Long before the desk answered left
//: Short): the ticket's side buttons say the last choice at once (`choose`), the panel only once the desk answers
if(PB)PB.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("[data-pb]");if(!b)return;
  var w=b.dataset.pb;if(w!=="open"){var s=P.querySelector('.lsx [data-set="direction"][data-v="'+w+'"]'),
      cur=P.querySelector('.lsx [data-set="direction"][data-v="short"].s')?"short":"long";
    if(s&&cur!==w&&!s.disabled)s.click();}
  tsheet(true);});
//: THE PREPARATION ANSWERS IN PLACE (Vincent's screen recording, 2026-11-03): the tap busy at once, then the desk's panel
//: and the chart's prices redrawn — never the page reloaded. ONE CHANGE IN FLIGHT AT A TIME (review of #1185): the taps
//: made meanwhile are merged, the last winning, and sent next — the desk applies them in order, so its preparation ends
//: on the last choice; only the last send's answer is drawn; Review order waits while a change is under way.
var pending={},dones=[],inflight=false,gen=0,later=false,acting=false,lastSay=null;
function hold(on){busyP(on);[G,KB].forEach(function(b){if(!b)return;
  if(on){if(b.dataset.held===undefined)b.dataset.held=b.disabled?"1":"0";b.disabled=true;}
  else if(b.dataset.held!==undefined){b.disabled=b.dataset.held==="1";delete b.dataset.held;}});
  //: A SIZE TYPED AND NOT KEPT STILL HOLDS THE BUTTON once a change in flight is answered (second adversarial pass on
  //: lot 4: a change refused without its panel gave the button back beside a size the server never quoted)
  var zi=!on&&document.getElementById("oiszi");if(zi&&G&&!szSame(zi))G.disabled=true;}
function busyP(on){if(on)P.setAttribute("aria-busy","true");else P.removeAttribute("aria-busy");}
function swap(html){var t=document.createElement("div");t.innerHTML=html;var n=t.firstElementChild;if(!n)return false;
  Array.from(P.attributes).forEach(function(a){if(a.name!=="id"&&a.name!=="aria-busy")P.removeAttribute(a.name);});
  Array.from(n.attributes).forEach(function(a){if(a.name!=="id")P.setAttribute(a.name,a.value);});
  //: THE PRICE TYPED IN THE TICKET SURVIVES ITS REDRAW (C6: « Le focus, la sélection et le brouillon survivent à un tick,
  //: à une nouvelle lecture »): the editor, its field, its focus and its selection put back under the same row
  var W1=window.oiPriceWindow,ed=W1&&W1.current(),fa=ed&&P.contains(ed)?document.activeElement:null,fs=null;
  if(fa&&!ed.contains(fa))fa=null;if(fa)try{fs=[fa.selectionStart,fa.selectionEnd];}catch(x){}if(ed&&!P.contains(ed))ed=null;
  //: DRAWN AROUND THE EDITOR, NEVER THROUGH IT (independent review of 4f918bff: iOS closes the keyboard of a focused
  //: field taken out of the page, a `focus()` given back by a script never opens it again): its row found in the block
  //: drawn, everything else replaced, the editor left where it is, under the new row; its row gone, drawn whole as before
  var sk=szKeep(),kept=false;
  if(ed&&ed.parentNode===P){var fr=document.createDocumentFragment();while(n.firstChild)fr.appendChild(n.firstChild);
    var nb=fr.querySelector('[data-menu="'+ed.dataset.key+'"]'),nr=nb&&nb.closest(".hr");
    if(nr&&nr.parentNode===fr){Array.from(P.childNodes).forEach(function(c){if(c!==ed)P.removeChild(c);});
      var tail=document.createDocumentFragment();while(nr.nextSibling)tail.appendChild(nr.nextSibling);
      P.insertBefore(fr,ed);P.appendChild(tail);kept=true;}
    else{while(fr.firstChild)n.appendChild(fr.firstChild);}}
  if(!kept)P.innerHTML=n.innerHTML;G=P.querySelector(".go");szBack(sk);dock();pbar();if(window.oiRepaint)window.oiRepaint();
  //: A STOP PROPOSED IN THE BLOCK (lot 6b) SAID AGAIN IN THE BLOCK DRAWN — gone with it when the stop in force moved or
  //: the position may no longer be moved
  //: — nor when the block names ANOTHER ORDER, at the same price even (`PROP.on`, the order dragged)
  if(PROP&&PROP.block){OF=null;var sb=stopBtn();if(sb&&mayDrag("stop")&&+sb.dataset.v===PROP.was&&shownOn("stop")===PROP.on)paintOffer();else keep();}
  if(ed){place(ed,window.innerWidth<900,null);if(fa)try{fa.focus({preventScroll:true});if(fs&&fs[0]!==null)fa.setSelectionRange(fs[0],fs[1]);}catch(x){}}
  //: A PRICE'S WINDOW OPEN OVER THE BLOCK DRAWN AGAIN: what it acts on read again (`price_window`, `check`)
  if(window.oiPriceWindow)oiPriceWindow.check();
  return true;}
//: THE BOTTOM BUTTON IS THE PANEL'S ACT OR NOTHING (review of 5001f57e): an order resting, a position — no act, no button;
//: the next act brings it back, its words and its state
//: A NAVIGATION, NEVER THE SEND (manual trade mandate §0octies, A): « Go to order ↑ » brings the block back on screen;
//: the send is the block's own button, under its figures
function dock(){if(!K||!KB)return;if(IO)IO.disconnect();
  if(!G){K.hidden=true;return;}if(IO)IO.observe(G);}
function toBlock(){P.scrollIntoView({block:"start",behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth"});}
//: THE CHART STAYS, ITS LINES MOVE (Vincent's test, 2026-11-03: « le chart se recharge alors que c'est le même chart »):
//: the plan's prices replayed on the chart shown — its candles, its unit, its zoom kept
function redraw(p){if(!p||!window.oiReplan)return;window.oiHeldOverride={};
  window.oiReplan({stop:p.stop,target:p.target,entry:p.entry,entry_label:p.entry_label,target_rule:p.target_rule,held:p.held,
    pnl:p.pnl,boxlab:p.boxlab,quiet:p.quiet});}
//: A WHOLE VIEW APPLIED: the panel, the chart's prices, the Orders, Position and History tabs and their counts
//: THE TRADE THE ADDRESS OPENED, KEPT AFTER AN ACTION TOO (Vincent, 2026-11-13): an action's answer knows no address —
//: its History is not drawn over the marked one; the view, asked with the address (`kept`), draws it at once
var OPENED=(function(){var u=new URLSearchParams(location.search);return u.get("closed")||u.get("trade");})();
function apply(j,viewed){if(j.ideas){ideas(j.ideas);ideasIn();}if(j.panel&&swap(j.panel)){redraw(j.chart);originMarks();BASE=P.dataset.rev||"0";review();}
  //: THE TITLE'S WORD WITH THE BLOCK IT SAYS (scene S-A rehearsal, 2026-11-19: « Pending » left beside the name after
  //: « Cancel order », « Long » after « Close position »): each view drawn draws it — none when it says none
  if(j.pill!==undefined)pill(j.pill);
  //: « YOUR <COIN> TRADES » FIRST OF MARKET DATA (history report S3, HR-REQ-95): the account's view draws it, none
  //: without a closed trade on the market
  if(j.mine!==undefined){var mo=document.querySelector('.mdin .mdc[data-t="mine"]');
    if(mo&&j.mine)mo.outerHTML=j.mine;else if(mo)mo.remove();
    else if(j.mine){var sg=document.querySelector(".mdin .mdh");if(sg)sg.insertAdjacentHTML("afterend",j.mine);}}
  var again=false;
  Object.keys(j.panes||{}).forEach(function(t){if(t==="History"&&OPENED&&!viewed&&!j.kept){again=true;return;}
    var el=document.querySelector('.bpanel[data-panel="'+t+'"]');if(el)el.innerHTML=j.panes[t];
    var b=document.querySelector('.btabs [data-tab="'+t+'"]');if(!b)return;var c=b.querySelector(".tc"),n=(j.counts||{})[t];
    if(n){if(!c){c=document.createElement("span");c.className="tc";b.appendChild(c);}c.textContent=n;}else if(c)c.remove();});
  if(again)setTimeout(function(){view();},0);}
//: THE PRE-ORDER REVIEW UNDER « PLACE ORDER » (epic-pre-order-review, S1.5; round 27's rows, Vincent 2026-12-18: « Donc
//: en termes de design, ça me va »): the rows the desk drew for the ticket it kept at this revision
//: (`/api/asset/review`), in `#rv` directly after the ticket's button, so nothing above them ever moves; no gesture, no
//: block — the press neither calls nor waits for them. Asked after each ticket drawn that holds an entry (a side, a
//: size): ONE REQUEST IN FLIGHT, THE LAST STATE ASKED NEXT; an answer for an older revision dropped; « Checking… » until
//: the current one; the same rows still shown 3 s later said settled (`held`); a review pending, or whose slower
//: series are still read (`review.MORE`), asked again until whole (`ready`): a quarter of a second on, then twice as
//: long each time, 3 s at most (Vincent, 2026-12-23: « La revue doit être quasi instantanée »). THE ALERT THE PAGE
//: WAS OPENED FROM (`?spot=`, sixteen hex digits), read once, sent with each
var RV={base:null,html:"",hash:null,said:null,fly:false,next:null,held:null,ready:null,wait:0,miss:0},RV_MS=3000,
  SPOT=(function(){var v=new URLSearchParams(location.search).get("spot");return v&&/^[0-9a-f]{16}$/.test(v)?v:null;})(),
  CHECKING='<div class="rv-row rv-white" data-id="CHECKING"><span class="rv-l">Checking\u2026</span><span class="rv-r"></span></div>',
  TICK='<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 6.2l2.3 2.3 4.7-4.9" fill="none" '
   +'stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>';
//: A TICKET THAT HOLDS AN ENTRY: a preparation's, its « Place order » (no visitor's, no market not traded, no block
//: named on the button), a size quoted
function rvEntry(){var z=document.getElementById("oiszi");return P.classList.contains("prep")&&!P.classList.contains("off")&&
  !!P.querySelector('.bact .go[data-go="place"]')&&!!(z&&z.dataset.q);}
//: ITS PLACE, AFTER THE BUTTON'S BLOCK, PUT BACK WHERE A TICKET DRAWN AGAIN TOOK IT
function rvShow(html){var b=document.getElementById("rv"),a=P.querySelector(".bact");
  if(!html||!a){if(b)b.remove();return;}
  if(!b){b=document.createElement("div");b.id="rv";b.className="rv";b.setAttribute("role","list");}
  if(b.previousElementSibling!==a||b.parentNode!==a.parentNode)a.insertAdjacentElement("afterend",b);
  if(b.dataset.h===html)return;b.dataset.h=html;b.innerHTML=html;
  [].forEach.call(b.children,function(r){r.setAttribute("role","listitem");
    //: « ✓ NOTHING FLAGGED », ITS TICK DRAWN (round 27: « une petite sorte de checkbox ou un petit logo »)
    var l=r.dataset.id==="NOTHING"&&r.querySelector(".rv-l");if(l)l.innerHTML=TICK+esc(l.textContent.replace(/^\u2713\s*/,""));});}
function review(){if(!rvEntry()){rvDrop();RV.html="";rvShow("");return;}
  if(RV.base!==+BASE)RV.wait=0;
  rvShow(RV.base===+BASE?RV.html:CHECKING);rvAsk("change");}
//: ASKED AGAIN, UNLESS THE TICKET CHANGED MEANWHILE: that change asks its own; a hidden tab waits to be seen
function rvAgain(asked){clearTimeout(RV.ready);RV.wait=Math.min(RV_MS,RV.wait*2||250);
  RV.ready=setTimeout(function(){if(+BASE!==asked||!rvEntry())return;
    if(document.hidden)rvAgain(asked);else rvAsk("ready");},RV.wait);}
//: NO STATE SHOWN ANY MORE: its `held` neither armed nor queued (review of 8907f0d7: a state shown again after a pending
//: or failed answer is a new one, its 3 s counted again)
function rvDrop(){RV.base=null;RV.hash=null;RV.said=null;clearTimeout(RV.held);RV.held=null;if(RV.next==="held")RV.next=null;}
//: SENT, OR QUEUED BEHIND THE ONE IN FLIGHT (true); a `held` or a `ready` behind a change queued is dropped (false)
function rvAsk(why){if(RV.fly){if(why==="change"||!RV.next){if(RV.next==="held")RV.said=null;RV.next=why;return true;}
  return false;}
  RV.fly=true;var base=+BASE,body={coin:coin,base:base,why:why};if(SPOT)body.alert=SPOT;
  fetch("/api/asset/review",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify(body)}).then(function(r){return r.ok?r.json():null;}).catch(function(){return null;})
  .then(function(j){try{rvGot(j,base);}catch(e){}RV.fly=false;var n=RV.next;RV.next=null;if(n&&rvEntry())rvAsk(n);});
  return true;}
function rvGot(j,asked){
  //: AN ANSWER FOR AN OLDER REVISION, OR A TICKET THAT NO LONGER HOLDS AN ENTRY: dropped
  if(asked!==+BASE||!rvEntry())return;
  //: ONE OF THOSE ASKED AGAIN FAILED (a second without network, the service restarting): what is shown stays, asked again,
  //: five failures in a row at most; its `held` due again if that is the one that failed (the server keeps one)
  if(!j&&RV.wait&&RV.miss++<5){RV.said=null;rvAgain(asked);return;}
  //: NOT ANSWERED: nothing said, the ticket and « Place order » as they are
  if(!j||j.base!==asked){rvDrop();RV.html="";rvShow("");return;}
  RV.miss=0;
  if(j.pending){rvDrop();rvShow(CHECKING);rvAgain(asked);return;}
  var h=j.hash||null;clearTimeout(RV.ready);if((j.html||"").indexOf("<!--more-->")===0)rvAgain(asked);else RV.wait=0;
  //: A NEW STATE: the former one's `held` never sent for it
  if(h!==RV.hash){clearTimeout(RV.held);RV.held=null;RV.said=null;if(RV.next==="held")RV.next=null;}
  RV.base=asked;RV.html=j.html||"";RV.hash=h;rvShow(RV.html);
  //: STILL SHOWN 3 S LATER: `held`, once per state shown — armed again when the one due was dropped behind a change
  if(h&&!RV.held&&RV.said!==h)RV.held=setTimeout(function(){RV.held=null;
    if(RV.hash===h&&RV.base===+BASE&&rvEntry()&&rvAsk("held"))RV.said=h;},RV_MS);}
//: THE IDEAS READ AGAIN (Strategies › Ideas mandate §5.2): redrawn only when what they say changed — the card gone to
//: the trade, an idea come or gone —, never under a « Why » opened or a card folded once its plan is used; the block
//: beside it untouched
//: AND THE LIST ON THE LEFT, opened from Ideas: an idea taken or ended leaves it, under the user's filters again
//: A SIGNAL'S CARD DRAWN AGAIN KEEPS THE TRADER'S FOLD (Vincent, 2026-12-06: « Trade ID replié à arrivée »; the audit
//: of 071404ba: a new card « peut réimposer le défaut ouvert »): the same signal (`data-id`) opened or folded by a
//: press stays so when what it says changes; another signal, or the first card, arrives folded as the server draws it
var FOLDS={};
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest(".idea.sg1 button.ih"),c=b&&b.closest(".idea");
  if(c&&c.dataset.id)setTimeout(function(){FOLDS[c.dataset.id]=c.classList.contains("used");},0);});
function refold(){var c=document.querySelector("#oiideas .idea.sg1[data-id]");if(!c||!(c.dataset.id in FOLDS))return;
  var shut=FOLDS[c.dataset.id];if(c.classList.contains("used")!==shut)fold(c,shut);}
function ideas(x){var L=document.getElementById("oilist");if(L&&x.list&&L.dataset.sig!==x.list_sig){L.outerHTML=x.list;
    if(window.oiIdeaList)window.oiIdeaList();}
  var o=document.getElementById("oiideas");if((o?o.dataset.sig:"")===x.sig)return;
  if(!x.html){if(o)o.remove();return;}if(o){o.outerHTML=x.html;return refold();}
  var d=document.querySelector(".dside");if(d)d.insertAdjacentHTML("afterbegin",x.html);refold();}
//: EVERY READ NUMBERED, ONLY THE LATEST ASKED DRAWN (review of 5001f57e): an older answer arriving last — a refresh asked
//: before an act's, a follow-up's before the next — never replaces a newer state
//: A READ NEVER STARTS DURING A SAVE (review of 53a90d31): it waits; the save's answer — what the desk holds — is drawn,
//: then the read goes. NOR DURING A LINE'S DRAG (lot 6): the line under the finger is never redrawn
//: NOR DURING A SIGNED GESTURE (L3 + L4 scene, 2026-11-18: « le bloc initial est réapparu », « Closing » lost): no
//: read is drawn while it is under way — the minute's, a requote, none started; a read asked before its press, its
//: answer outnumbered (`gen`) —; its end reads the view, draws it, then says how it ended (`ui.SIGNED_JS`): the wait,
//: then what Hyperliquid holds, never an older state. ITS END WAITS FOR A VIEW DRAWN (Codex adversarial review of
//: 757451ef: the end's read outnumbered by the minute's, or failed, said « Cancelled » over the order still drawn): the
//: first view drawn after it — its own or a newer one —; a read failed meanwhile asked again
//: OR END_WAIT_MS AFTER IT, WHATEVER THE VIEW DOES (Testnet session of 2026-11-23, 08:14:32–08:16:33: the close relayed
//: « Closed », every read of the page at Hyperliquid failed, « Closing… » on its button for two minutes): its outcome is
//: the relay's answer, said then; what the gesture changed — the block, its Position and Orders, the title's word — no
//: longer shown as it stood before it: in the page's loading blur (`oi-view`, its first state) until a view is drawn,
//: its views asked again meanwhile
var SIGNING=false,DRAWN=null,END_WAIT_MS=4000,STALE=false,VFAIL=false;
window.oiSigned={start:function(){SIGNING=true;++gen;},
  end:function(){SIGNING=false;later=false;return new Promise(function(ok){DRAWN=ok;
    //: THE ACCOUNT'S LINES TOO, THE TOP BAR'S OPEN LIST AMONG THEM (adversarial review of the integration of lots 3 and
    //: 4, finding 1: a gesture pressed on the list, its end not drawn in time, left the list's buttons on the state before)
    setTimeout(function(){if(DRAWN!==ok)return;DRAWN=null;unknown(true);if(window.oiAccountUnread)window.oiAccountUnread();
      ok();},END_WAIT_MS);view();});}};
function unknown(on){STALE=on;[].forEach.call(document.querySelectorAll('#oiprep,.bpanel[data-panel="Positions"],'+
    '.bpanel[data-panel="Orders"],.dh .name .pill'),function(e){
    //: A GESTURE'S END NOT DRAWN: the state before it never shown sharp (« Long » after « Closed »), in the loading blur
    //: until a view is drawn. AN ACCOUNT NOT READ OUTSIDE A GESTURE is not this path: as it stood, never blurred
    //: (framing 88, C18: « Ça doit rester tel quel »; `ui.LIVE_JS`, `grey`)
    e.classList.toggle("oi-view",on);
    if(on){e.setAttribute("aria-busy","true");e.setAttribute("inert","");}else{e.removeAttribute("aria-busy");e.removeAttribute("inert");}});
  if(window.oiPriceWindow)oiPriceWindow.check();}
function drawn(){FAILS=0;if(window.oiPriceWindow)oiPriceWindow.check();if(STALE)unknown(false);if(PROP&&PROP.view)unpropose();if(DRAWN){var d=DRAWN;DRAWN=null;d();}}
//: A FAILED VIEW ASKED AGAIN LATER AND LATER (Testnet session of 2026-11-23: every 2 s while a gesture's end waited —
//: 105 reads in 30 s against Hyperliquid's 429 on the browser's address): 2, 4, 8, 16, then every 30 s, never before
//: Hyperliquid's own hold is over (`oiOwnRead`); the first view drawn starts again from 2 s
var FAILS=0;
function later_ms(){var ms=Math.min(2000*Math.pow(2,FAILS),30000);FAILS++;
  return Math.max(ms,window.oiReadHold?window.oiReadHold():0);}
//: ONE WAIT AT A TIME (Codex adversarial review of 43af1586: each refusal its own timer, live polling asking meanwhile):
//: until the time the desk said, no trigger asks the view; one timer asks it then
var WAIT=0,RETRY=null,HELDW=false;
//: A TICKET'S BUTTONS GIVEN BACK — NEVER WHILE A CHANGE ANSWERED WITH ITS WAIT HAS NO PANEL DRAWN SINCE (`HELDW`; Codex
//: adversarial review of 6ff22e7f: a later change refused, or its request failed, gave back the former quote's button);
//: still held, its view asked again (the one asked before the change outnumbered by it, never drawn)
function unheld(fresh){if(fresh)HELDW=false;if(!HELDW)hold(false);else waited(1);}
//: A VIEW OR A TICKET DRAWN AROUND A READ THE DESK REFUSED FOR WANT OF THE PAGES' SHARE (its answer's `wait`; framing 67:
//: « could not be read », nothing asked again): its view asked again then — one timer, never holding another read
var AGAIN=null;
function again_in(s){if(typeof s!=="number")return;if(AGAIN)clearTimeout(AGAIN);
  AGAIN=setTimeout(function(){AGAIN=null;view();},1000*Math.min(60,Math.max(1,s)));}
function waited(s){WAIT=Math.max(WAIT,Date.now()+1000*Math.min(60,Math.max(1,s)));
  if(!RETRY)RETRY=setTimeout(function tick(){var left=WAIT-Date.now();if(left>0){RETRY=setTimeout(tick,left);return;}
    RETRY=null;WAIT=0;view();},WAIT-Date.now());}
function view(){if(Date.now()<WAIT)return Promise.resolve();if(SIGNING||inflight||acting||DG||Object.keys(pending).length){later=true;return Promise.resolve();}
  //: NO VIEW ASKED UNDER A SIZE BEING TYPED (framing 74, lot 4: the field in the ticket) — asked once it is left
  //: (independent review of lot 4, finding 3: a gesture's end waiting on it left the ticket blurred a minute); an answer
  //: already in flight keeps the field as typed (`szKeep`). A SIZE BEING TYPED ONLY — one changed and not yet kept
  //: (adversarial review of the integration of lots 3 and 4, finding 2: the cursor left in the field held every read of
  //: the account's lines, a position closed elsewhere kept with its buttons): a field focused, its size kept, holds none
  var ae=document.activeElement;if(ae&&ae.id==="oiszi"&&!szSame(ae)){later=true;if(!ae.dataset.vw){ae.dataset.vw="1";
    ae.addEventListener("blur",function(){delete ae.dataset.vw;setTimeout(view,0);},{once:true});}return Promise.resolve();}
  //: ITS ACCOUNT'S READS NEED THE PAGE'S SCRIPT (`oi.js`, after this one): the first view waits for it
  if(!window.oiOwnRead&&document.readyState==="loading")return new Promise(function(ok){
    document.addEventListener("DOMContentLoaded",function(){view().then(ok,ok);},{once:true});});
  //: THE TRADE THE ADDRESS OPENED, KEPT THROUGH THE REFRESH (independent review of 989672ec)
  //: THE TICKET FIRST (independent review of be330711, finding 1): a view before the page is filled asks no ideas
  var u=new URLSearchParams(location.search),k=(u.get("closed")?"&closed="+encodeURIComponent(u.get("closed")):"")
    +(u.get("trade")?"&trade="+encodeURIComponent(u.get("trade")):"")
    //: THE IDEA THE PAGE WAS OPENED FROM, ITS FIRST VIEW TOO (Vincent, 2026-11-21): a blank ticket on its side
    +(u.get("idea")?"&idea="+encodeURIComponent(u.get("idea")):"")
    //: THE ALERT THE PAGE WAS OPENED FROM (story 7.3): its event's card, read by its id
    +(SPOT?"&spot="+SPOT:"")+(!FILLED?"":"&ideas=1"
    +(document.getElementById("oilist")?"&list=1":""));
  var my=++gen;return (window.oiOwnRead||fetch)("/api/asset/view?coin="+encodeURIComponent(coin)+k+(HELD?"&held=1":""),
    {cache:"no-store"})
  .then(function(r){
    //: NO ACCOUNT, OR ANOTHER THAN THE TRADER'S (plan A3, lot 3: a 403 read as a 401): a visitor's page
    if(r.status===401||r.status===403)return visitor(r.status);
    if(NOBODY)return location.reload();
    //: ITS READ NOT MADE, THE PAGES' SHARE SPENT (Testnet, 2026-11-20: five tries in 7 s, then the ticket blurred for
    //: good): asked again after the seconds the desk says, never counted as a failure
    if(r.status===503)return r.json().then(function(j){
      //: THE DESK'S OWN « Busy » ONLY (a proxy's 503 is a failure, its tries counted)
      if(!j||typeof j.wait!=="number"||!/^Busy/.test(j.say||""))throw 503;
      //: THE LATEST DEADLINE KEPT, THE TIMER CHECKING IT WHEN IT FIRES (Codex adversarial review of c9176d4f: two
      //: refusals in flight, the first one's timer cleared the second one's longer wait)
      waited(j.wait);});
    if(!r.ok)throw r.status;
    return r.json().then(function(j){if(my===gen&&!inflight){VFAIL=false;var one=!FILLED;if(one)fill(j);apply(j,true);
      if(HELDW){HELDW=false;hold(false);}again_in(j.wait);live(j);drawn();
      //: ITS ACCOUNT NOT READ (framing 74, lot 3, criterion 9): its lines greyed, no gesture of theirs on figures not
      //: known — AFTER the view's own blur is lifted (`drawn`), which would lift theirs too (review of lot 3, finding 1)
      if(j.account===undefined&&j.account_unread&&window.oiAccountUnread)window.oiAccountUnread();
      if(one){filled();view();}}});})
  .catch(function(){
    //: A VIEW NOT READ, ITS ACCOUNT'S LINES NEITHER (framing 74, lot 3, criterion 9): greyed until one is drawn
    if(FILLED&&!NOBODY&&my===gen&&window.oiAccountUnread)window.oiAccountUnread();
    if(FILLED&&!NOBODY&&my===gen)foot(null);
    //: AND A PRICE'S WINDOW OPEN ON A POSITION OR AN ORDER OF THE BLOCK (`VFAIL`, `stateOf`): its Confirm held until a
    //: view is drawn, its draft kept (Vincent, 2026-12-06: « focus et brouillon stables même si lecture compte échoue »)
    if(FILLED&&!NOBODY&&my===gen){VFAIL=true;if(window.oiPriceWindow)oiPriceWindow.check();}
    if(!FILLED||!IDEAS)again();else if((DRAWN||STALE)&&my===gen)setTimeout(view,later_ms());});}
function after(){if(later){later=false;view();}}
//: A SIGNED POSITION OR ORDER FOLLOWED EVERY FEW SECONDS, ITS ACCOUNT READ BY THIS BROWSER (trading plan, lot L5; §4.3,
//: `ui.LIVE_JS`): the banner drawn from the same reads; its stop triggered said once (UX-B1 20)
//: ONE AT A TIME (Codex's review of 7c09d8e8: a read slower than five seconds outnumbered by the next, none ever drawn);
//: A POSITION IT FOLLOWED WITH ITS STOP ACTIVE (`HELD`): the next view asks whether that stop triggered, once
var LIVE=false,HELD=false,SAID={},POLL=false;
//: THE TICKET'S FOOT (framing 106, lot 6, `ticket-review-1280`, `position-open-1280`): the account's Available and its
//: Margin used, from the view's own reads (`account_bar.payload`'s `foot`); an account not trading here, or a figure not
//: read: no foot, never a figure guessed
function foot(a){var f=document.getElementById("oiacc");if(!f)return;var x=a&&a.foot;
  //: ONCE SHOWN, ITS PLACE KEPT (adversarial review of 97ce57ad, finding B: hidden, the sheet's buttons moved 77 px
  //: under a finger): its figures withdrawn, never its height
  if(!x||x.available==null||x.used==null){if(f.hidden)return;f.style.visibility="hidden";return;}
  f.querySelector("[data-av]").textContent=x.available;f.querySelector("[data-mu]").textContent=x.used;
  f.style.visibility="";f.hidden=false;}
function live(j){var s=j.state||{};LIVE=!!(s.signed&&(s.panel==="filled"||s.on_book));HELD=!!(s.signed&&s.panel==="filled"&&s.guarded);
  if(j.nostop&&window.oiNoStopDraw)window.oiNoStopDraw(j.nostop);
  //: THE ACCOUNT'S POSITIONS AND AVAILABLE, FROM THE SAME READS (framing 74, lot 1): the top bar and the Positions tab
  if(j.account!==undefined&&window.oiAccountDraw)window.oiAccountDraw(j.account);
  //: ITS ACCOUNT NOT READ, NO FOOT (review of c66b352d, finding 4): never the last figures kept sharp
  if(j.account_unread)foot(null);else if(j.account!==undefined)foot(j.account);
  if(s.said&&!SAID[s.said.id]){SAID[s.said.id]=1;toast(false,s.said.title,s.said.line);}}
//: THE ACCOUNT READ NOW ON THIS PAGE IS ITS VIEW (`ui.LIVE_JS`, `oiAccountRead`: the top bar's list opened, and while open)
window.oiViewRead=function(){return view();};
//: EVERY 15 s (Vincent, 2026-11-21: « L'app n'a pas besoin d'un affichage en temps réel »); a gesture reads afresh
setInterval(function(){if(!LIVE||POLL||document.visibilityState!=="visible")return;POLL=true;
  function end(){POLL=false;}view().then(end,end);},15000);
//: AFTER AN ACT, THE PAGE FOLLOWS WHAT THE TRADER DOES NEXT (the order sent, resting, filled), by itself
function follow(){[2000,6000,15000].forEach(function(ms){setTimeout(view,ms);});}
//: A REFUSAL SAID WHERE THE TRADER LOOKS (independent review of 1616b18b): the sheet still open that sent the last
//: change, else the panel
function tell(t){var el=lastSay&&lastSay.isConnected?lastSay:P.querySelector(".why");
  if(!el){el=document.createElement("div");el.className="why";var d=P.querySelector(".decide");if(d)d.prepend(el);else P.appendChild(el);}
  el.textContent=t;
  //: SAID IN VIEW (the audit of 2026-12-06: « Les messages du bas peuvent être hors champ »): the column scrolled to it
  if(t&&el.scrollIntoView)try{el.scrollIntoView({block:"nearest"});}catch(x){}}
//: NOTHING SENT BEFORE THE PAGE HOLDS ITS ACCOUNT'S VIEW (Codex on 8f0bf92b): never a change on a preparation not shown
function post(changes,say,done){if(!FILLED||NOBODY)return;Object.keys(changes).forEach(function(k){pending[k]=changes[k];});
  if(done)dones.push(done);lastSay=say||null;if(say)say.textContent="";hold(true);if(!inflight)send();}
//: « USE THIS PLAN » (Trade Ideas mandate §5.3): the idea's plan and origin into this preparation, as one change — the
//: block's own answer then draws its figures; the only gesture that fills it from an idea
//: USED, THEN SAID (Vincent, 2026-11-13: « aucune interaction, aucune animation […] le bouton pour continuer est caché »):
//: once the block holds the plan, the idea's card folds, the trade block comes forward, marked a moment, its button in reach
document.addEventListener("click",function(e){var u=e.target.closest&&e.target.closest("[data-use]");if(!u||u.disabled)return;
  var plan;try{plan=JSON.parse(u.dataset.plan);}catch(x){return;}var card=u.closest(".idea");
  //: after the answer has redrawn the block (its callbacks run just before), never on the block it replaces
  post(plan,null,function(){setTimeout(function(){if(card)fold(card,true);var b=document.getElementById("oiprep");if(!b)return;
    var still=window.matchMedia&&window.matchMedia("(prefers-reduced-motion: reduce)").matches;b.classList.add("flash");
    setTimeout(function(){b.classList.remove("flash");},1600);b.scrollIntoView({block:"nearest",behavior:still?"auto":"smooth"});
    var go=b.querySelector(".go:not([disabled])");if(go)go.focus({preventScroll:true});},0);});});
//: THE RISK SHEET (Portfolio mandate rev. 3 §1.6): a chip fills the amount; above the max loss Confirm says « Max $x »,
//: greyed; Confirm keeps it for this trade — the Profile's amount clears it. Caught before the sheet closes
function rk(i){var ok=document.querySelector(".cpop .rkok");if(!ok)return;var v=(window.oiNum||Number)(i.value),m=i.dataset.max?+i.dataset.max:Infinity;
  //: SIZE AND RISK LINKED (Vincent, 2026-11-19): the size this amount gives, as the quote sizes it — the risk over the
  //: distance to the stop, rounded down, at most the trading capital's value
  var row=document.querySelector(".cpop .rkd b"),r=dz(i.value),d=dz(i.dataset.dist),k=+i.dataset.szd;
  var u=r&&d&&v>0?r[0]*p10(d[1]+k)/(d[0]*p10(r[1])):null,c=d?capq(i):null,top=null;
  //: ABOVE WHAT THE TRADING CAPITAL CARRIES AT THIS STOP, SAID BEFORE CONFIRM (Vincent, 2026-12-08, on Mainnet: « je le
  //: mets sur 10, et quand je valide, ça reste sur 5,67 »): the size it gives is the capital's (`sizing.size_at`), its
  //: risk lower than the amount typed. Confirm greyed, its words the most this stop allows, to the cent as the quote
  //: says it (half to even, `quotes.quote`); the lower of it and the max loss named. NEVER AN AMOUNT THE QUOTE WOULD SAY
  //: AS IT IS, NOR THE PROFILE'S OWN (adversarial review of 8f3b0595, 2): Confirm gives the sizing back to the Profile
  var auto=v===+i.dataset.auto&&!!i.dataset.auto;
  if(!auto&&u!==null&&c!==null&&u>c){var R=cents([c*d[0],k+d[1]]);
    if(R*p10(r[1])<r[0]*BigInt(100)&&(Number(ds(R,2))<m||!(v>m)))top=usd([R,2]);}
  ok.disabled=!(v>0)||v>m||!!top;ok.textContent=top?"Max "+top:v>m?mx(m):"Confirm";
  if(!row||!d)return;
  if(u===null){row.textContent="—";return;}
  //: THE CAPITAL'S SIZE AND THE CAPITAL ITSELF, on the Size row: why the amount typed is not the risk
  if(top){row.textContent=ds(c,k)+" "+i.dataset.coin+" · trading capital "+usd(dz(i.dataset.cap)).replace(/\.00$/,"");return;}
  if(c!==null&&u>c)u=c;
  var px=dz(i.dataset.spx);row.textContent=ds(u,k)+" "+i.dataset.coin+" · $"+Math.round(Number(ds(u*px[0],k+px[1]))).toLocaleString("en-US");}
function mx(m){return "Max $"+(m%1===0?m.toLocaleString("en-US"):m.toFixed(2));}
//: A DECIMAL TYPED, EXACT (`[digits, scale]`, BigInt): a size or a risk computed as the server does, never a float's
function dz(t){var p=window.oiPlain?window.oiPlain(t):String(t==null?"":t);if(p==null)return null;
  var m=/^(\d*)(?:\.(\d*))?$/.exec(String(p).trim());if(!m||!(m[1]||m[2]))return null;var f=m[2]||"";
  return [BigInt((m[1]||"0")+f),f.length];}
function p10(k){return BigInt(10)**BigInt(k);}
function ds(n,k){var t=n.toString();while(t.length<=k)t="0"+t;return k?(t.slice(0,-k)+"."+t.slice(-k)).replace(/\.?0+$/,""):t;}
//: THE LARGEST SIZE THE TRADING CAPITAL ALLOWS AT THE PRICE (R6 §2.2), in the asset's steps; none set, no bound
function capq(i){var c=dz(i.dataset.cap),px=dz(i.dataset.spx),k=+i.dataset.szd;return c&&px?c[0]*p10(px[1]+k)/(px[0]*p10(c[1])):null;}
//: THE SIZE TYPED IN PLACE (framing 74, lot 4, §4.4; the Size sheet's rules, now its row): the size typed — in the coin,
//: or USDC at the quote's limit —, rounded down to the asset's step (none known yet: eight decimals, the server's figures
//: then floor it); the risk it gives, its size × the distance to the stop, said on the Risk line as it is typed.
//: A UNIT SWITCHED NEVER CHANGES THE SIZE (Codex framing): the size kept with the value shown, until it is edited
function szk(i){return i.dataset.szd?+i.dataset.szd:8;}
function szc(a,k){return a[1]>k?a[0]/p10(a[1]-k):a[0]*p10(k-a[1]);}
function szq(i){var k=szk(i);if(i.dataset.q&&i.value===i.dataset.qv){var q=dz(i.dataset.q);return q?szc(q,k):null;}
  var a=dz(i.value);if(!a)return null;if(i.dataset.u==="coin")return szc(a,k);
  var px=dz(i.dataset.spx);return px&&px[0]>BigInt(0)?a[0]*p10(px[1]+k)/(px[0]*p10(a[1])):null;}
function szr(i){var u=szq(i),d=dz(i.dataset.hdist||i.dataset.dist);return u===null||!d?null:[u*d[0],szk(i)+d[1]];}
//: BESIDE THE FIELD: its value in USDC when typed in the coin, its size in the coin when typed in USDC — never « ≈ » before
//: it (GO of review 85): an estimate is said by the ⓘ beside « Size »
function szShow(i){var v=P.querySelector(".szv"),u=szq(i),k=szk(i),px=dz(i.dataset.spx);
  if(v)v.textContent=u===null||!px||u<=BigInt(0)?"":i.dataset.u==="coin"?usd([u*px[0],k+px[1]]):ds(u,k)+" "+i.dataset.coin;
  //: THE RISK BESIDE THE STOP AND THE GAIN BESIDE THE TARGET FOLLOW IT (framing 88 §6), the gauge its share (C15)
  var rv=P.querySelector("[data-rv]"),r=szr(i);if(rv&&r)rv.textContent="−"+usd(r);
  var tv=P.querySelector("[data-tv]"),t=dz(i.dataset.tdist),uq=szq(i);if(tv&&t&&uq!==null)tv.textContent="+"+usd([uq*t[0],k+t[1]]);
  //: THE MARGIN IT HOLDS FOLLOWS IT (framing 106, lot 6): the size × the ticket's price ÷ the leverage, to the cent
  var mr=P.querySelector('[data-row="margin"][data-lev][data-at]'),mg=mr&&mr.querySelector("[data-mg]"),
    lv=mr?+mr.dataset.lev:0,ma=mr?dz(mr.dataset.at):null;
  if(mg&&lv>0&&ma&&uq!==null&&uq>BigInt(0)){var n=uq*ma[0]*BigInt(100),dv=BigInt(lv)*p10(k+ma[1]);mg.textContent=usd([(n+dv/BigInt(2))/dv,2]);}
  //: NO SIZE, NO MARGIN (review of c66b352d, finding 7): « N/A » again, never the former figure
  else if(mg&&(uq===null||uq<=BigInt(0)))mg.innerHTML='<span class="dash">N/A</span>';
  sgShow(uq);szGate(i);}
//: THE SIZE GAUGE (framing 88, C15): its share of the 100 % served (`data-smax`, `web_decide._gauge`), as typed; moved,
//: it types the size — the 100 %'s exact figure, else that share rounded down to the asset's step, as `floor_size` —;
//: released, the size is kept as any size typed (the quote judges it). AT 100 % OF THE PROFILE'S OWN SIZE, the size and
//: the risk typed cleared: the Profile sizes it again at each quote, never a size a requote would refuse
function sgShow(u){var g=P.querySelector(".sgz");if(!g)return;var m=dz(g.dataset.smax),i=document.getElementById("oiszi");
  if(!m||!i)return;var k=szk(i),M=szc(m,k),pc=u===null||M<=BigInt(0)?0:Number((u*BigInt(200)/M+BigInt(1))/BigInt(2));
  pc=Math.max(0,pc);sgDraw(g,Math.min(100,pc),pc);}
//: THE KNOB STOPS AT THE END, THE FIGURE NEVER DOES (framing 106, round 3): « 113% » in `down` (`.over`)
function sgDraw(g,pc,said){var t=g.querySelector(".sgt"),r=g.querySelector(".sgr"),b=g.querySelector(".sgp b");
  if(said===undefined)said=pc;
  t.style.setProperty("--p",pc+"%");if(r&&document.activeElement!==r)r.value=pc;if(b)b.textContent=said;g.classList.toggle("over",said>100);
  [].forEach.call(g.querySelectorAll(".sgk"),function(x){x.classList.toggle("on",parseFloat(x.style.left)<=pc);});}
function sgSet(pc){var g=P.querySelector(".sgz"),i=document.getElementById("oiszi");if(!g||!i)return;
  var m=dz(g.dataset.smax),k=szk(i);if(!m)return;var M=szc(m,k),u=pc>=100?M:M*BigInt(pc)/BigInt(100);
  if(i.dataset.u==="usd"){var px=dz(i.dataset.spx);if(!px)return;
    i.value=u>BigInt(0)?usd([u*px[0],k+px[1]]).slice(1).replace(/,/g,"").replace(/\.00$/,""):"";i.dataset.q=ds(u,k);i.dataset.qv=i.value;}
  else i.value=u>BigInt(0)?ds(u,k):"";
  szShow(i);sgDraw(g,pc);}
function sgKeep(pc){var g=P.querySelector(".sgz"),i=document.getElementById("oiszi");if(!g||!i)return;
  if(pc>=100&&g.dataset.sauto==="1")return post({size:"",risk:""});
  var q=szq(i);if(q===null||q<=BigInt(0)){if(i.dataset.v0)post({size:""});return;}
  var s=ds(q,szk(i));if(s!==i.dataset.v0)post({size:s});}
document.addEventListener("input",function(e){var t=e.target;if(t&&t.classList&&t.classList.contains("sgr")&&P.contains(t))sgSet(+t.value);});
document.addEventListener("change",function(e){var t=e.target;if(t&&t.classList&&t.classList.contains("sgr")&&P.contains(t))sgKeep(+t.value);});
//: A SIZE TYPED, NOT YET KEPT, HOLDS THE BUTTON (independent review of lot 4, finding 1: « 0.001 » or « 1,234 » left in
//: the field while « Place order » sent the quote shown before): its press sends a quote, and the quote is the size the
//: server kept — never another size than the one the field shows; the same size in the other unit holds nothing
function szSame(i){var v=dz(i.dataset.v0||""),u=szq(i);if(!i.value.trim())return !i.dataset.v0;
  return !!v&&u!==null&&u===szc(v,szk(i));}
function szGate(i){if(!G)return;var dirty=!szSame(i);
  if(dirty&&G.dataset.szwas===undefined){G.dataset.szwas=G.disabled?"1":"0";G.disabled=true;}
  else if(!dirty&&G.dataset.szwas!==undefined){G.disabled=G.dataset.szwas==="1";delete G.dataset.szwas;}}
//: A REDRAW NEVER TAKES A SIZE BEING TYPED NOR ITS UNIT (independent review of lot 4, finding 2: a view or a change's
//: answer in flight replaced the field under the fingers, its unit back to the coin): kept across `swap`
var SZU="coin";
//: A FIELD FOCUSED, NOTHING TYPED IN IT, TAKES THE SIZE THE SERVER NOW QUOTES, its focus kept (second review of the
//: integration of lots 3 and 4: a view drawn under a focused field put the former size back, « Place order » greyed)
function szKeep(){var i=document.getElementById("oiszi");if(!i)return null;
  return {f:document.activeElement===i,v:i.value,s:i.selectionStart,c:szSame(i)};}
function szBack(k){var i=document.getElementById("oiszi");if(!i)return;
  if(SZU==="usd"){var b=P.querySelector('.szu2[data-u="usd"]');if(b)szUnit(b);}
  if(k&&k.f){if(!k.c)i.value=k.v;i.focus();var s=Math.min(k.s,i.value.length);try{i.setSelectionRange(s,s);}catch(x){}szShow(i);}}
//: TO THE CENT AS THE QUOTE SAYS ITS RISK (`Decimal.quantize`, half to even): never a cent apart from the ticket's line
function cents(r){var n=r[0],k=r[1];if(k>2){var d=p10(k-2),q=n/d,m=n%d;if(m*BigInt(2)>d||(m*BigInt(2)===d&&q%BigInt(2)===BigInt(1)))q+=BigInt(1);return q;}
  return n*p10(2-k);}
function usd(r){var t=ds(cents(r),0);while(t.length<3)t="0"+t;
  return "$"+(+t.slice(0,-2)).toLocaleString("en-US")+"."+t.slice(-2);}
//: OPENED, THE SHEET JUDGES ITS AMOUNT AT ONCE (adversarial review of 8f3b0595, 1): a risk kept from before, above what
//: the stop now allows, says « Max » before anything is typed; the sheet focuses its field as it opens (`oiUI`)
document.addEventListener("focusin",function(e){if(e.target&&e.target.id==="oirk")rk(e.target);});
document.addEventListener("input",function(e){if(e.target&&e.target.id==="oirk")rk(e.target);
  if(e.target&&e.target.id==="oiszi")szShow(e.target);});
//: LEFT, THE SIZE IS KEPT FOR THIS TRADE (the sheet's Confirm, now the field's change: Enter, or the field left) —
//: unchanged, nothing sent; emptied, the Profile's size again
document.addEventListener("change",function(e){var i=e.target;if(!i||i.id!=="oiszi")return;
  if(!i.value.trim()){if(i.dataset.v0)post({size:""});return;}
  var q=szq(i);if(q===null||q<=BigInt(0))return;var s=ds(q,szk(i));if(s!==i.dataset.v0)post({size:s});});
document.addEventListener("keydown",function(e){if(e.target&&e.target.id==="oiszi"&&e.key==="Enter"){e.preventDefault();e.target.blur();}});
//: ITS TWO UNITS, THE COIN AND USDC (the sheet's switch): the field says the same size in the other — the field kept
//: focused (a unit switched is no size left: never kept by it)
document.addEventListener("mousedown",function(e){if(e.target.closest&&e.target.closest("#oiprep .szu2")&&
  document.activeElement&&document.activeElement.id==="oiszi")e.preventDefault();});
//: CALLED BY THE BLOCK'S OWN CLICK (`P`'s listener, which stops every click of the block)
function szUnit(b){var i=document.getElementById("oiszi");if(!i||i.dataset.u===b.dataset.u)return;
  var u=szq(i),k=szk(i),px=dz(i.dataset.spx);i.dataset.u=SZU=b.dataset.u;
  [].forEach.call(P.querySelectorAll(".szu2"),function(x){x.setAttribute("aria-pressed",x===b?"true":"false");});
  if(u!==null&&px){i.value=b.dataset.u==="coin"?ds(u,k):usd([u*px[0],k+px[1]]).slice(1).replace(/,/g,"").replace(/\.00$/,"");
    i.dataset.q=ds(u,k);i.dataset.qv=i.value;}
  szShow(i);}
document.addEventListener("click",function(e){if(!e.target.closest)return;var c=e.target.closest(".cpop [data-rk]");
  if(c){var i=document.getElementById("oirk");i.value=c.dataset.rk.replace(/[$,]/g,"");rk(i);e.preventDefault();
    e.stopPropagation();return;}
  if(e.target.closest(".cpop .rkok:not([disabled])")){var t=document.getElementById("oirk"),v=t.value.trim();
    //: UNCHANGED, NOTHING CHANGES (Codex adversarial, 2026-11-19: a size typed, then Risk opened and confirmed as it was)
    if(v!==t.dataset.v0)post({risk:((window.oiNum||Number)(v)===+t.dataset.auto)?"":v});}
  //: THE LEVERAGE SHEET: Confirm keeps it for this trade — the margin rule's clears it
  if(e.target.closest(".cpop .lvok:not([disabled])")){var f=document.getElementById("oilv"),n=+f.value;
    post({lev:(String(n)===f.dataset.auto)?"":String(n)});}},true);
//: ITS FIELD AND ITS SLIDER SAY THE SAME LEVERAGE; Confirm only on a whole leverage from 1× to the asset's maximum
document.addEventListener("input",function(e){var t=e.target;if(!t||(t.id!=="oilv"&&t.id!=="oilvr"))return;
  var f=document.getElementById("oilv"),r=document.getElementById("oilvr"),ok=document.querySelector(".cpop .lvok");
  if(t===r)f.value=r.value;else if(+f.value>=1)r.value=f.value;var n=+f.value;
  if(ok)ok.disabled=!(n>=1&&n<=+f.dataset.max&&n%1===0);});
//: EACH CHANGE NAMES THE REVISION IT CHANGES, AND THE PAGE AS ITS MAKER (independent review of #1223): a preparation
//: reset by another page is never rebuilt on a default here — refused, the page read again
var BASE=P.dataset.rev||"0";
function send(){var c=pending;pending={};inflight=true;var my=++gen;c.base=BASE;c.page=true;
  //: A BLANK TICKET ON ITS IDEA'S SIDE (Vincent, 2026-11-21: `data-side`): its first gesture saves that side, never the
  //: desk's default Long
  //: THE SIDE CHOSEN SINCE, NOT THE IDEA'S (adversarial review of 97ce57ad, finding D: Long tapped, then Limit before the
  //: desk answered, sent Short): the side buttons say the last choice at once (`choose`)
  if(P.dataset.side&&!("direction" in c)){var cs=P.querySelector('.lsx [data-set="direction"].s,.lsx [data-set="direction"].l');
    c.direction=cs?cs.dataset.v:P.dataset.side;}
  fetch("/api/asset/prepare",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify(SPOT?{coin:coin,changes:c,spot:SPOT}:{coin:coin,changes:c})}).then(function(r){return r.json();}).then(function(j){
    //: THE REVISION THE DESK NOW HOLDS: the next change names it, even before the panel is drawn again
    //: — SAID BY THE ANSWER ITSELF, DRAWN OR NOT (`rev`; Codex adversarial review of 72df03e2: a change saved and not
    //: drawn left the next one on its former revision, refused « changed in another page »)
    var rv=/data-rev="(\d+)"/.exec(j.panel||"");if(j.rev!=null)BASE=String(j.rev);else if(rv)BASE=rv[1];
    //: A CHANGE SAVED AND NOT DRAWN, ITS BUTTONS HELD — SAID BEFORE A QUEUED CHANGE GOES (Codex adversarial review of
    //: fbefbab2: the queued one refused without a panel gave the former quote's button back, the saved one never shown)
    if(j.ok&&!j.panel)HELDW=true;
    if(Object.keys(pending).length){if(!j.ok)tell(j.say||"Not saved");return send();}
    inflight=false;var ds=dones;dones=[];var latest=my===gen;
    if(!j.ok){if(j.panel&&latest)apply(j);unheld(!!(j.panel&&latest));tell(j.say||"Not saved");return after();}
    //: THE CHANGE KEPT, ITS TICKET NOT READ — THE PAGES' SHARE SPENT (framing 67, « États »: « ok » alone left the button
    //: unusable until the next change): the view asked again after the seconds the desk says, which draws the ticket
    //: ITS BUTTONS HELD UNTIL A VIEW IS DRAWN (Codex adversarial review of 80b7ba3e: given back at once, the former
    //: quote's « Place order » pressed meanwhile spent an entry's reads on a ticket no longer shown); a change goes on
    if(!j.panel&&typeof j.wait==="number"&&/^Busy/.test(j.say||"")){ds.forEach(function(d){try{d();}catch(e){}});
      HELDW=true;waited(j.wait);return after();}
    ds.forEach(function(d){try{d();}catch(e){}});if(latest)apply(j);if(window.oiPriceWindow)oiPriceWindow.forget();warm();unheld(latest&&!!j.panel);
    if(latest)again_in(j.wait);after();})
  .catch(function(){inflight=false;pending={};dones=[];unheld(false);tell("Not saved");later=false;view();});}
function choose(btn){var v=btn.dataset.v;
  //: A SHORT'S ORDER TYPE RED AT ONCE, never green until the desk answers (independent review of #1223)
  if(btn.dataset.set==="direction"){var sd=P.querySelector(".side");if(sd)sd.classList.toggle("sh",v==="short");
    //: THE EVENT'S BUTTON SAYS THE SIDE NOW DRAWN (contract `ticket_fill`, the ticket's own side), at once
    var sb=P.querySelector("[data-spotfill]");if(sb){sb.dataset.side=v;sb.className="spb "+(v==="short"?"s":"l");
      sb.textContent="Set "+(v==="short"?"Short":"Long")+" stop & target";}}
  btn.parentNode.querySelectorAll("button").forEach(function(x){
  if(btn.dataset.set==="direction")x.className=x===btn?(v==="short"?"s":"l"):"";
  else x.setAttribute("aria-pressed",x===btn?"true":"false");});}
//: THE WINDOW OPEN ON THIS PAGE (`M`): a price's (`price_window.SCRIPT`, closed by it) or a typed price's sheet
var M=null;function cleanup(){drawOff();originMarks();document.documentElement.classList.remove("oi-modal");
  var oh=document.querySelector("#oichart .ohlc");if(oh)oh.style.visibility="";}
function close(){var W0=window.oiPriceWindow;if(M&&W0&&W0.current()===M)return W0.close();if(M){M.remove();M=null;}cleanup();}
function sheet(key){close();var label={entry:"Entry",stop:"Stop",target:"Target"}[key];
  M=document.createElement("div");M.className="psheet";M.setAttribute("role","dialog");
  M.innerHTML='<div class="scrim"></div><div class="pbox"><h3>'+label+'</h3><input class="pin" inputmode="decimal" placeholder="Price">'
   +'<div class="psay" aria-live="polite"></div><div class="pfoot"><button type="button" class="pno">Cancel</button>'
   +'<button type="button" class="pgo">Save</button></div></div>';document.body.appendChild(M);
  var i=M.querySelector(".pin");i.focus();
  M.addEventListener("click",function(e){e.stopPropagation();if(e.target.closest(".pno")||e.target.classList.contains("scrim"))return close();
    if(!e.target.closest(".pgo"))return;var c={};c[key]=i.value.trim();post(c,M.querySelector(".psay"),close);});
  i.addEventListener("keydown",function(e){if(e.key==="Enter")M.querySelector(".pgo").click();});}
function esc(t){return String(t).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
function unitNow(){var b=document.querySelector("#oitf button.on");return b?b.dataset.tf:"4h";}
//: THE WINDOW'S UNIT, ONE THE PROPOSED PRICES HAVE (independent review of #1223: a 15m or 1w chart kept as the default
//: emptied every window): 15m priced on 1H, 1w on 1D, said in the window
function unitWin(){var u=unitNow();return {"15m":"1h","1w":"1d"}[u]||u;}
//: WHAT THE BLOCK'S PROPOSED PRICES ARE MEASURED FROM. AN ORDER ON THE BOOK (§0decies): its Stop and Target from its
//: entry, its Entry from the price. A POSITION — a strategy's trade, or one signed here (framing 74, lot 3: the window
//: its line opens, the same) —: its side, from the price now
function mvNow(){
  if(P.dataset.order)return {direction:P.dataset.dir==="short"?"short":"long",reference:"order",entry:P.dataset.entry,
    stop:P.dataset.stop,target:P.dataset.target};
  return P.dataset.plan||P.dataset.kind==="held"?{direction:P.dataset.dir==="short"?"short":"long",reference:"price"}:{};}
//: THE PROPOSED PRICES READ ONCE, SHOWN AT ONCE (`price_window.SCRIPT`, `levels`): the opening's read is the windows' —
//: ITS SCRIPT THE PAGE'S (`oi.js`, after this one): asked once it is there
function windowed(f){var W0=window.oiPriceWindow;if(W0)return f(W0);
  return new Promise(function(ok,ko){function go(){var W1=window.oiPriceWindow;if(W1)f(W1).then(ok,ko);else ko("no window");}
    if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",go,{once:true});else go();});}
function lv(u,mv){return windowed(function(W){return W.levels(coin,u,mv);});}
//: AND THE REFRESH OF THOSE TAKEN (`refresh`), the same request
function assisted(body){return windowed(function(W){return W.assisted(body);});}
function warm(){if(P.querySelector("[data-menu]"))lv(unitWin(),mvNow()).catch(function(){});}
function pxw(x){return window.oiPrice?oiPrice(x):String(x);}
//: THE MOVE AND THE PRICE DRAWN WHILE A WINDOW IS OPEN (R3, reviews/47): the move's two ends marked in yellow, framed;
//: the one price pointed, taken or typed, in its role's colour, its short name; never the whole scale
var FD=null,PM=null,TS={"15m":900,"1h":3600,"4h":14400,"1d":86400,"1w":604800};
function chartSeries(){var el=document.getElementById("oichart"),c=el&&el.oiChart;return c&&window.LightweightCharts?c.oiSeries:null;}
function chartOf(){var el=document.getElementById("oichart");return el&&el.oiChart;}
function ends(f){return [{time:Math.floor(f.t_low/1000),position:"belowBar",color:"#F0C541",shape:"arrowUp",text:"Low "+pxw(f.low)},
  {time:Math.floor(f.t_high/1000),position:"aboveBar",color:"#F0C541",shape:"arrowDown",text:"High "+pxw(f.high)}].sort(function(a,b){return a.time-b.time;});}
//: THE PRICE AIMED AT NEVER MOVES THE CHART (Vincent, 2026-12-06: « préserver plage et échelle lors de
//: saisie/aperçu/tick »; the audit of 071404ba: a pan [200,245] became [265,324] and stayed after Escape, an axis set
//: by hand widened by the preview): its line drawn where it is; out of the frame, its name at the frame's edge with its
//: price (`market.chart`, `oiAim`) — neither the time range, nor the price scale, nor its margins are touched
function also(px,name,color){var c=chartOf();if(!c)return;c.oiAim=px===null?null:{price:px,title:name||"Price",color:color||"#58a6ff"};
  if(c.oiPlaceNames)requestAnimationFrame(c.oiPlaceNames);}
function drawOff(){also(null);if(!FD)return;try{if(FD.mk)FD.mk.detach();if(FD.line)FD.s.removePriceLine(FD.line);}catch(e){}FD=null;}
function drawStart(){var s=chartSeries();if(!s)return null;if(!FD||FD.s!==s){drawOff();FD={s:s,mk:null,line:null};}return FD;}
//: THE MOVE'S TWO ENDS MARKED WHERE THEY ARE, THE CHART NEVER FRAMED ON THEM (Vincent, 2026-12-06; the former `frame`
//: set a time range, an offset and margins the closing never gave back)
function drawMove(f){var D=drawStart();if(!D)return;try{if(D.mk)D.mk.detach();D.mk=null;if(PM){PM.detach();PM=null;window.oiOriginMarks=null;}
  if(f&&!f.why)D.mk=LightweightCharts.createSeriesMarkers(D.s,ends(f));window.oiWindowMarks=D.mk;}catch(e){}}
function drawLine(px,name,color){var D=drawStart();if(!D)return;try{if(D.line)D.s.removePriceLine(D.line);D.line=null;
  if(px&&isFinite(+px))D.line=D.s.createPriceLine({price:+px,color:color,lineWidth:2,lineStyle:2,axisLabelVisible:true,title:name});}catch(e){}
  also(px&&isFinite(+px)?+px:null,name,color);}
//: A FIB'S PRICE TAKEN KEEPS ITS MOVE'S TWO ENDS MARKED, WHATEVER THE UNIT SHOWN (R2, R3)
function originMarks(){if(PM){try{PM.detach();}catch(e){}PM=null;}window.oiOriginMarks=null;if(FD&&FD.mk)return;
  var o=opts().entry,s=chartSeries();if(!o||!o.move||!s)return;
  try{PM=window.oiOriginMarks=LightweightCharts.createSeriesMarkers(s,ends(o.move));}catch(e){}}
//: THE CHART DRAWN — at the opening as its candles come, at a unit chosen —: the marks and the window's move drawn on it
var CH=document.getElementById("oichart");if(CH)CH.addEventListener("oi-drawn",function(){FD=null;originMarks();if(M&&M.oiRedraw)M.oiRedraw();});
//: A PREPARATION'S LINE DRAGGED ON THE CHART (framing 61, lot 6: « glisser Entry, Stop, Target sur le graphique change
//: le prix dans le ticket »), as Hyperliquid's order lines: pointed within a few pixels it moves, on the market's grid,
//: its box and the ticket's field with it; released, the ticket's own change is sent (`post`) — its figures the desk's,
//: as for a price typed, on its wrong side too (the desk's reason said). Before Review order only: an order's, a
//: position's, an idea's lines and the key levels stay; off the lines the chart pans as before
var DG=null,RN={entry:"Entry",stop:"Stop",target:"Target"};
function rowV(k){var b=P.querySelector('[data-row="'+k+'"] .eb[data-menu]');return b?+b.dataset.v:null;}
//: NEVER ON THE PRICE AXIS, A FINGER ON THE HANDLE ONLY (Vincent, 2026-12-06: « poignées de drag ordre à gauche sans
//: conflit axe droit »; the audit of 071404ba: a drag on the right axis at the stop's height opened the Stop's window —
//: the grab was judged by its height alone, over the whole chart, its axis included): the axis keeps its own gesture,
//: the price scale's; a mouse takes a line in the pane, within a few pixels; a finger takes it on its handle, drawn on
//: the left beside its name (`market.chart`, `oigrip`, `oiGripAt`), 44 px high — the rest of the line pans the chart
function prepping(){return P.matches(".prep:not(.conf):not(.sumr):not(.off)");}
function onLine(c,e,k,ly,tol){var r=c.chartElement().getBoundingClientRect();
  //: A MOUSE TAKES IT BY ITS WORD TOO (« Stop −$25.35 », the fixed frame, Vincent, 2026-12-22), pushed off its line or not:
  //: before any line under it; never by the price scale, where the scale is dragged
  if(e.pointerType==="mouse"){var w=c.oiEl&&c.oiEl.querySelector('.oitag[data-k="'+(PROP?"Proposed":RN[k])+'"]:not([hidden])'),b=w&&w.getBoundingClientRect();
    if(b&&b.width&&e.clientX>=b.left&&e.clientX<=b.right&&e.clientY>=b.top&&e.clientY<=b.bottom)return -1;
    return Math.abs(ly-(e.clientY-r.top))<=tol?Math.abs(ly-(e.clientY-r.top)):null;}
  var g=c.oiGripAt&&c.oiGripAt(RN[k]);if(!g)return null;var dx=Math.abs(e.clientX-r.left-g.x),dy=Math.abs(e.clientY-r.top-g.y);
  return dx<=30&&dy<=22?dy:null;}
//: THE LONG / SHORT POSITION TOOL'S PRESS IS ITS OWN (framing 88, lot 4, A2 and B4): selected, no real line is taken;
//: unselected, a press within 5 px of it neither
function grabAt(e){var c=chartOf();if(M||W||!c||!c.oiHeld||window.oiPriceHid&&oiPriceHid(c)||window.oiToolOwns&&oiToolOwns(e))return null;
  var r=c.chartElement().getBoundingClientRect(),ax=0;try{ax=c.priceScale("right").width();}catch(x){}
  if(e.clientX>=r.right-ax)return null;
  var tol=5,best=null;
  if(!prepping())return grabHeld(c,e);
  Object.keys(RN).forEach(function(k){var l=c.oiHeld[RN[k]],v=rowV(k);if(!l||v===null)return;
    var ly=c.oiSeries.priceToCoordinate(l.options().price),d=ly===null?null:onLine(c,e,k,ly,tol);
    if(d!==null&&(!best||d<best.d))best={k:k,d:d,v0:v,v:v,c:c};});return best;}
//: AN OPEN POSITION'S STOP DRAGGED (framing 84; Vincent, 2026-11-30: « déplacer à la souris le stop d'une position
//: ouverte. Au relâchement, affiche le prix proposé et reprends la confirmation et les contrôles de « Move stop ». Garde le
//: stop en vigueur identifiable jusqu'à la confirmation par Hyperliquid »), as Hyperliquid's own TP/SL lines: a position
//: signed here, where the relay permits « Move stop » (`data-mvstop`, `relay.line_gestures`), its stop a button of the
//: block — never while a gesture runs or its account is not read. Dragged, a price proposed on its own line
//: (`oiPropose`), the stop in force never moved; released, « Move stop »'s window — the block's stop's — opened on it:
//: its checks, its Confirm and its relay call today's (`ui.SIGNED_JS`); nothing sent before its Confirm
//: — AND A RESTING ORDER'S ENTRY, STOP AND TARGET (Vincent, 2026-12-01, `openinterests-reviews/81-trading-intelligence`,
//: DECISIONS-2026-11-30: « oui mais en voie rapide »; his ENA « Long · Limit », its lines not taken): the same drag, the
//: same handle, the order's own window — each price's, its Confirm the signed « Modify order » (`ui.SIGNED_JS`) —; the
//: order in force drawn and named until Hyperliquid's read-back
function rowBtn(k){return P.querySelector('[data-row="'+k+'"] .eb[data-menu="'+k+'"]');}
function stopBtn(){return rowBtn("stop");}
function idle(){return !P.hasAttribute("inert")&&P.getAttribute("aria-busy")!=="true"&&!document.documentElement.hasAttribute("data-oi-gesture");}
function stopFree(){var b=stopBtn();return !!b&&!b.disabled&&P.matches('.sumr[data-kind="held"][data-signed][data-mvstop]')&&idle();}
//: AN ORDER SIGNED HERE, RESTING: ITS PRICE A BUTTON OF ITS BLOCK WHERE ITS WINDOW'S CONFIRM IS THE SIGNED « MODIFY ORDER »
//: — the block's own rule (`_block_on_book`: on the book, not cancelling; `ui.SIGNED_JS`: « Cancel order » offered)
function orderFree(k){var b=rowBtn(k);return !!b&&!b.disabled&&P.matches('.sumr[data-signed]:not([data-kind="held"])')
  &&!!P.querySelector('[data-go="cancel-order"]')&&idle();}
function mayDrag(k){return P.dataset.kind==="held"?k==="stop"&&stopFree():orderFree(k);}
//: A FINGER TAKES IT ON ITS HANDLE, A 44 PX BAND (framing 84, §4.7: « a handle large enough to grab »)
//: — A STOP PROPOSED IN THE BLOCK (framing 106, lot 6b) TAKEN AGAIN ON ITS OWN LINE, the proposal's price its start
function grabHeld(c,e){if(PROP&&!PROP.block)return null;var best=null;
  Object.keys(RN).forEach(function(k){var l=PROP?(k==="stop"?c.oiProp:null):c.oiHeld[RN[k]],b=rowBtn(k);if(!l||!b||!mayDrag(k))return;
    var v=PROP?PROP.v:+b.dataset.v,ly=c.oiSeries.priceToCoordinate(l.options().price),d=ly===null?null:onLine(c,e,k,ly,5);
    if(d!==null&&v>0&&(!best||d<best.d))best={k:"held",key:k,on:PROP?PROP.on:shownOn(k),d:d,v0:v,v:v,c:c};});return best;}
//: ITS HANDLE SHOWN WHILE IT MAY BE TAKEN (`market.chart`, `oigrip`, one per line), placed again whenever that may change
//: — A PREPARATION'S LINES TOO (2026-12-06: a finger takes a line on its handle, so each line that moves shows one)
window.oiGrip=function(c,t){var k={Entry:"entry",Stop:"stop",Target:"target"}[t||"Stop"];
  if((PROP&&!(PROP.block&&k==="stop"))||DG||M||!k)return false;
  var T=window.oiToolState&&oiToolState();if(T&&T.sel)return false;
  return prepping()?rowV(k)!==null&&idle():mayDrag(k);};
function regrip(){var c=chartOf();if(c&&c.oiPlaceNames)requestAnimationFrame(c.oiPlaceNames);if(window.oiToolRefresh)oiToolRefresh();}
window.oiToolMoved=regrip;
//: THE LONG / SHORT POSITION TOOL'S TICKET (framing 88, lot 4): its size the ticket's own, asked of the desk (B1);
//: « Prepare » offered only on a preparation once the account's view is read — no position, no order resting, nothing
//: under way (A3, B3) —, and written as one change of the ticket (B2), refused by the desk if the account holds one
//: since (B5), said on the tool's bar; nothing sent to an exchange: the order is « Place order »'s
window.oiToolHost={size:function(t){return fetch("/api/asset/tool",{method:"POST",headers:{"Content-Type":"application/json",
  "X-OI-Decide":"1"},body:JSON.stringify(Object.assign({coin:coin},t))}).then(function(r){return r.json();});},
 can:function(){return FILLED&&!NOBODY&&!STALE&&prepping()&&idle()&&!P.dataset.plan;},
 prepare:function(t,say,done){if(!this.can())return;var s=function(x){return String(pxw(x)).replace(/[$,]/g,"");};
  post({direction:t.direction,kind:"limit",entry:s(t.entry),stop:s(t.stop),target:s(t.target),size:"",risk:"",lev:"",
   origin:"",bound:"",tool:true},say,done);}};
if(window.MutationObserver){new MutationObserver(regrip).observe(P,{childList:true,attributes:true,attributeFilter:["data-mvstop","inert","aria-busy","data-kind","data-signed","class"]});
  new MutationObserver(regrip).observe(document.documentElement,{attributes:true,attributeFilter:["data-oi-gesture"]});}
//: THE PRICE PROPOSED (`PROP`): dragged, then in its window — its field's price, as the window's own preview would draw
//: it —, then pending once confirmed (`armed`: its Confirm pressed, the gesture under way): « Move stop » on a position,
//: « Modify order » on an order (`oiGestureEnd`'s gesture)
var PROP=null;
//: A PHONE'S SHEET A DRAGGED STOP OPENED (lot 6b, `offer`) CLOSED WITH ITS PROPOSAL, OR ONCE « MOVE STOP »'S WINDOW IS CLOSED
//: (`sheetAfter`, read from outside the window, whose code is unchanged): the chart seen again, the stop in force or the
//: one pending on it
var SHEETBY=false,SHW=0;function unsheet(){clearInterval(SHW);if(SHEETBY){SHEETBY=false;if(sheetOn())tsheet(false);}}
function sheetAfter(){clearInterval(SHW);if(!SHEETBY)return;SHW=setInterval(function(){var w=window.oiPriceWindow&&oiPriceWindow.current();
  if(!w&&(!PROP||!PROP.block))unsheet();},200);}
function unpropose(){PROP=null;if(window.oiPropose)oiPropose(null);unsheet();}
//: ITS CONDITIONS READ AGAIN AT THE RELEASE (adversarial review of framing 84, finding 4: a view drawn during the drag)
//: FULLSCREEN LEFT FIRST, ITS WINDOW AND CONFIRM ALWAYS SEEN (review of #1818, `oiFullLeave`)
//: — ONLY THE ORDER DRAGGED (`on`, the one its line named at the press): the block naming another since, nothing proposed
function propose(k,v,on){if(window.oiFullLeave&&oiFullLeave(function(){propose(k,v,on);}))return;
  var b=rowBtn(k);if(!b||!mayDrag(k)||shownOn(k)!==on)return unpropose();
  var me=PROP={v:v,k:k,role:RN[k],gesture:P.dataset.kind==="held"?"move_stop":"modify"};
  menu(b,k,{quiet:true,draw:{move:drawMove,line:function(px){if(PROP!==me||me.pending)return;
      var x=px===null||px===undefined?null:+(window.oiPlain||String)(String(px));
      oiPropose(x&&isFinite(x)?x:null,false,me.role);}},
    //: CLOSED: ITS CONFIRM PRESSED AND THE GESTURE UNDER WAY ON ITS PRICE'S ROW (`run`, its row carrying the wait), THE
    //: PRICE SENT PENDING; ANY OTHER CLOSE (×, Escape, a tap outside, another window, « Remove stop ») ITS PROPOSAL GONE
    closed:function(m){var f=m&&m.querySelector(".pin"),sent=f?+(window.oiPlain||String)(f.value.trim()):NaN,armed=me.armed;
      setTimeout(function(){if(PROP!==me)return;
        if(armed&&sent>0&&document.documentElement.hasAttribute("data-oi-gesture")&&P.querySelector('[data-row="'+k+'"] .oiwait')){
          me.pending=true;return oiPropose(sent,true,me.role);}
        unpropose();},0);}});
  var w=window.oiPriceWindow&&oiPriceWindow.current(),i=w&&w.querySelector(".pin");if(!i)return unpropose();
  i.value=String(pxw(v)).replace(/[$,]/g,"");i.dispatchEvent(new Event("input",{bubbles:true}));}
//: THE RELEASE'S OWN CLICK NEVER ACTS, WHEREVER IT LANDS (adversarial review of framing 84, findings 1 and 3): never a
//: tap outside closing the window it opens (`price_window`), never — a finger's, on a phone — a press of the sheet
//: opened under it (its Confirm, « Remove stop », a level); only Confirm pressed afterwards sends
//: — A PRESS OF ITS OWN, A NEW POINTER DOWN, ACTS AS EVER
var NOCLICK=0;window.addEventListener("click",function(e){if(e.isTrusted&&Date.now()<NOCLICK){NOCLICK=0;
  e.stopPropagation();e.preventDefault();}},true);
window.addEventListener("pointerdown",function(){if(!DG)NOCLICK=0;},true);
//: ITS CONFIRM PRESSED — caught before the signed gesture's own handler (`ui.SIGNED_JS`, on the document)
window.addEventListener("click",function(e){var g=PROP&&e.target.closest&&e.target.closest(".pm .pmt .pgo"),
  w=window.oiPriceWindow&&oiPriceWindow.current();if(!g||!w||!w.contains(g))return;var me=PROP;me.armed=true;
  //: FOR THAT PRESS ONLY: a Confirm the signed handler did not take (nothing typed, a gesture under way) arms nothing later
  setTimeout(function(){me.armed=false;},0);},true);
//: FRAMING 106, LOT 6b — AN OPEN POSITION'S STOP DRAGGED, PROPOSED IN ITS BLOCK (`position-stop-1280`, build rule 6):
//: released, the block says what the move changes as lot 6's block does for a stop move — the Stop's P&L from the entry
//: struck then new, its price the one proposed, RR struck then new — and in Reduce's and Close position's place « Move
//: stop » and « Keep $10.000 ». NOTHING SENT BY EITHER: « Keep » takes the proposal away; « Move stop » opens « Move
//: stop »'s own window on the price proposed (`propose`), its checks, its Confirm and its one relay call today's
//: (`ui.SIGNED_JS`, `move_stop`). Its Confirm takes no press for 600 ms (`HOLDGO`): a double press on « Move stop » never
//: lands on it. The stop in force drawn dotted, its proposal tagged (`chart_tags`). A stop proposed past the price is
//: said in the block in the relay's words, « Move stop » held
var HOLDGO=0,OF=null;
//: — nor a tap outside it, which would close it (a phone's double tap): every press of those 600 ms lands on nothing
window.addEventListener("click",function(e){if(e.isTrusted&&Date.now()<HOLDGO){e.stopPropagation();e.preventDefault();}},true);
function lastPx(){var c=chartOf(),d=c&&c.oiSeries?c.oiSeries.data():[];return d.length?d[d.length-1].close:null;}
//: THE PRICE A STOP IS JUDGED BY, THE RELAY'S (review of #1837, finding 2; `orders/moves.stop_refusal`, `mark`): the order
//: network's mark as the page's stream brings it (`ui.LIVE_JS`, « oi-mid »), else as the header says it read, else the
//: last candle's close; each mark come judges the proposal shown again
var MK=null;
function markPx(){if(MK>0)return MK;var e=document.querySelector(".kmk [data-px]"),
  v=e&&!e.classList.contains("oi-sk")?parseFloat(e.textContent.replace(/[^0-9.]/g,"")):NaN;return v>0?v:lastPx();}
document.addEventListener("oi-mid",function(e){var d=e.detail||{},m=d.mids&&d.mids[coin];
  if(d.net!==P.dataset.net||m==null||!(+m>0))return;MK=+m;judge();});
//: « WRONG SIDE OF THE PRICE » SAID, « MOVE STOP » HELD: true while the proposal shown is past the mark (a short's under
//: it, a long's over it); past the entry it stays a stop, a gain locked (its P&L a gain, its RR « — »)
function judge(){var me=PROP,row=OF&&OF.row;if(!me||!me.block||!row||!row.isConnected)return false;
  var m=markPx(),bad=m>0&&(P.dataset.dir==="short"?me.v<=m:me.v>=m),w=row.querySelector(".why"),
    go=row.querySelector("[data-oi-move]");
  if(bad&&!w){w=document.createElement("div");w.className="why";w.textContent="Wrong side of the price";row.prepend(w);}
  if(!bad&&w)w.remove();if(go)go.disabled=bad;return bad;}
function rrOf(en,st,tg){if(!(en>0&&st>0&&tg>0))return "—";var r=en-st,w=tg-en;if(r*w<=0)return "—";
  return (Math.round(w/r*10+1e-9)/10).toFixed(1);}
function unpaint(){if(!OF)return;var o=OF;OF=null;o.back.forEach(function(x){if(x[0].isConnected)x[0].innerHTML=x[1];});
  o.hide.forEach(function(x){if(x.isConnected)x.hidden=false;});if(o.row&&o.row.isConnected)o.row.remove();
  P.classList.remove("oiof");}
function paintOffer(){var me=PROP;unpaint();if(!me||!me.block)return;
  var r=P.querySelector('[data-row="stop"]'),b=r&&r.querySelector('.eb[data-menu="stop"]'),w=b&&b.closest("b");if(!w)return;
  var short=P.dataset.dir==="short",q={qty:window.oiOrderSize(shownOn("stop"),P.dataset.size),at:+P.dataset.entry,short:short,abs:false},
    was=window.oiTagPnl(q,"Stop",me.was),now=window.oiTagPnl(q,"Stop",me.v),tb=rowBtn("target"),
    rr=[].filter.call(P.querySelectorAll(".hr"),function(x){var s=x.querySelector("span");return s&&s.textContent==="RR";})[0],
    rb=rr&&rr.querySelector("b"),keep=b.firstChild?b.firstChild.nodeValue:"";
  OF={back:[[w,w.innerHTML]].concat(rb?[[rb,rb.innerHTML]]:[]),hide:[],row:null};
  function hat(x){return '<em class="hat '+(x.charAt(0)==="\u2212"?"neg":x.charAt(0)==="+"?"pos":"nil")+'">'+x+"</em>";}
  w.innerHTML=(was&&now?"<s>"+hat(was)+"</s>"+hat(now):"")+b.outerHTML;
  var nb=w.querySelector(".eb");if(nb&&nb.firstChild)nb.firstChild.nodeValue=pxw(me.v);
  if(rb&&tb){var en=+P.dataset.entry,tg=+tb.dataset.v,a=rrOf(en,me.was,tg),z=rrOf(en,me.v,tg);
    rb.innerHTML=a===z?z:"<s>"+a+"</s>"+z;}
  //: A STOP PAST THE PRICE NOW (the relay's own refusal, said before it): `judge`
  [].forEach.call(P.querySelectorAll(":scope > .acts, :scope > .row2"),function(x){if(!x.hidden){x.hidden=true;OF.hide.push(x);}});
  var row=document.createElement("div");row.className="row2 oiofr";
  row.innerHTML='<button type="button" class="go" data-oi-move>Move stop</button><button type="button" class="back" data-oi-keep></button>';
  row.querySelector("[data-oi-keep]").textContent="Keep "+keep;P.appendChild(row);OF.row=row;P.classList.add("oiof");judge();}
function keep(){unpaint();unpropose();}
//: THE PHONE'S SHEET CLOSED WHILE THE PROPOSAL IS SHOWN — its scrim, its handle, Escape, the system's back (review of
//: #1837, finding 3: the proposal left on the chart, the stop in force untagged): as « Keep ». Read from outside the
//: sheet (its class on the page), whose code is unchanged
var SHWAS=sheetOn();
if(window.MutationObserver)new MutationObserver(function(){var on=sheetOn(),was=SHWAS;SHWAS=on;
  if(!was||on||!PROP||PROP.pending)return;
  if(PROP.block){SHEETBY=false;keep();}
  //: — « MOVE STOP »'S WINDOW LEFT OPEN IN THE SHEET ITS PROPOSAL OPENED (review of f10c7aed, finding 3): closed as Cancel
  else if(SHEETBY){SHEETBY=false;oiPriceWindow.close();}})
  .observe(document.documentElement,{attributes:true,attributeFilter:["class"]});
//: RELEASED: the proposal drawn on the chart and in the block; on a phone the block's sheet opened over the page (its own
//: 400 ms guard: the release's tap never presses it)
function offer(v,on){if(window.oiFullLeave&&oiFullLeave(function(){offer(v,on);}))return;
  var b=stopBtn();if(!b||!mayDrag("stop")||shownOn("stop")!==on)return keep();
  PROP={v:v,k:"stop",role:"Stop",gesture:"move_stop",block:true,was:+b.dataset.v,on:on};
  oiPropose(v,false,"Stop");paintOffer();
  if(window.innerWidth<900&&PB&&!sheetOn()){tsheet(true);SHEETBY=true;}}
document.addEventListener("click",function(e){var m=e.target.closest&&e.target.closest("[data-oi-move],[data-oi-keep],#oiprep.oiof [data-menu=\"stop\"]");
  if(!m||!P.contains(m))return;e.preventDefault();e.stopPropagation();var me=PROP;if(!me||!me.block)return;
  //: « KEEP » TAKES NO SECOND PRESS EITHER (finding 5: a double tap's second on « Close position » under it); « MOVE STOP »
  //: AND THE STOP'S PRICE OPEN THE WINDOW ONLY WHILE THE PROPOSAL IS ON THE RIGHT SIDE OF THE MARK, judged again at the
  //: press (finding 1)
  if(m.hasAttribute("data-oi-keep")){HOLDGO=Date.now()+600;return keep();}if(judge())return;
  unpaint();HOLDGO=Date.now()+600;propose("stop",me.v,me.on);sheetAfter();},true);
//: ESCAPE: the top first (a window, a sheet, a menu — build rule 2), then the proposal, as « Keep »
window.addEventListener("keydown",function(e){if(e.key!=="Escape"||DG||!PROP||!PROP.block)return;
  if(sheetOn()||window.oiChartEsc&&oiChartEsc()||document.querySelector(".pm,.wz,.cpop,.sheet[open],.ilw,.i3d.sd"))return;
  var t=e.target;if(t&&t.closest&&t.closest("input,textarea,select,[contenteditable]"))return;keep();},true);
//: THE GESTURE'S END — ITS VIEW READ BACK FROM HYPERLIQUID DRAWN, ACCEPTED OR REFUSED (`run`, `oiSigned.end`): THE PENDING
//: PRICE GONE, the stop as Hyperliquid holds it alone. ITS VIEW NOT DRAWN IN TIME (`STALE`; adversarial review of framing
//: 84, finding 2: the read refused, « Stop updated » said over the old line alone): pending until a view is drawn — ITS
//: MOVE DONE ONLY (second pass, finding 1: a refusal's proposal left « pending »; `oiGestureEnd`, `ui.SIGNED_JS`)
if(window.MutationObserver)new MutationObserver(function(){
  if(!PROP||!PROP.pending||document.documentElement.hasAttribute("data-oi-gesture"))return;
  var end=window.oiGestureEnd;if(STALE&&end&&end.ok&&end.gesture===PROP.gesture)PROP.view=true;else unpropose();})
  .observe(document.documentElement,{attributes:true,attributeFilter:["data-oi-gesture"]});
//: ONE PRICE AT THE LINE'S HEIGHT (the coordinator's reading of the stop drag's capture: « $9.7207 » on the axis over the
//: line's 9.7144): the chart's own crosshair, its label the pointer's whole pixel's price, frozen where the press
//: began while the drag holds the chart's moves, taken away at the press and at the release — the dragged line's own
//: label is the price; the next move of the pointer shows the crosshair again
function uncross(g){var c=g&&g.c;if(!c||!c.clearCrosshairPosition)return;try{c.clearCrosshairPosition();}catch(x){}
  requestAnimationFrame(function(){try{c.clearCrosshairPosition();}catch(x){}});}
function dragTo(k,v){var b=P.querySelector('[data-row="'+k+'"] .eb[data-menu]');if(b&&b.firstChild)b.firstChild.nodeValue=pxw(v);
  (window.oiCharts||[]).forEach(function(c){var x=c.oiBoxes||[];
    if(k!=="target"&&x[1])x[1][k==="stop"?"p0":"p1"]=v;if(k!=="stop"&&x[0])x[0][k==="entry"?"p0":"p1"]=v;
    x.forEach(function(q){if(q&&q.a&&q.a.requestUpdate)q.a.requestUpdate();});});
  if(window.oiHeldLine)oiHeldLine(RN[k],v);}
if(CH){CH.addEventListener("pointerdown",function(e){var g=e.button===0&&grabAt(e);if(!g)return;
    //: TAKEN BY ITS WORD, THE LINE KEEPS ITS DISTANCE TO THE POINTER: it moves by what the hand moves, never jumps to it
    if(g.d<0)g.dy=e.clientY-g.c.chartElement().getBoundingClientRect().top-g.c.oiSeries.priceToCoordinate(g.v0);
    e.preventDefault();e.stopPropagation();DG=g;g.id=e.pointerId;try{CH.setPointerCapture(e.pointerId);}catch(x){}uncross(g);},true);
  CH.addEventListener("pointermove",function(e){
    if(!DG){if(e.pointerType==="mouse")CH.classList.toggle("oigrab",!e.buttons&&!!grabAt(e));return;}
    if(e.pointerId!==DG.id)return;e.preventDefault();e.stopPropagation();
    var px=DG.c.oiSeries.coordinateToPrice(e.clientY-DG.c.chartElement().getBoundingClientRect().top-(DG.dy||0));
    if(px===null||!(px>0))return;var v=+String(pxw(px)).replace(/[$,]/g,"");
    if(v!==DG.v){DG.v=v;if(DG.k==="held")oiPropose(v,false,RN[DG.key]);else dragTo(DG.k,v);}},true);
  //: CANCELLED OR UNMOVED, BACK TO THE TICKET'S PRICE — the one it holds now, an answer come during the drag included
  var drop=function(e){var g=DG;if(!g||e.pointerId!==g.id)return;DG=null;uncross(g);
    //: A POSITION'S STOP, AN ORDER'S PRICE: CANCELLED OR UNMOVED, NOTHING PROPOSED; RELEASED ELSEWHERE, ITS WINDOW ON IT
    //: — A POSITION'S STOP PROPOSED IN ITS BLOCK (framing 106, lot 6b); taken again, cancelled or unmoved, back to the
    //: price it proposed
    if(g.k==="held"){var again=PROP&&PROP.block;
      if(e.type!=="pointerup"||g.v===g.v0){if(again)oiPropose(PROP.v,false,"Stop");else unpropose();}
      else{NOCLICK=Date.now()+700;if(P.dataset.kind==="held"&&g.key==="stop")offer(g.v,g.on);else propose(g.key,g.v,g.on);}return after();}
    var v0=rowV(g.k)===null?g.v0:rowV(g.k);
    if(e.type!=="pointerup"||g.v===v0){dragTo(g.k,v0);return after();}
    var c={};c[g.k]=String(pxw(g.v)).replace(/[$,]/g,"");post(c,P.querySelector(".why"));};
  CH.addEventListener("pointerup",drop,true);CH.addEventListener("pointercancel",drop,true);
  //: ESCAPE DURING A DRAG PUTS THE LINE BACK, AS A CANCELLED POINTER (framing 106, build rule 6): a preparation's at the
  //: ticket's price, a position's stop at the stop in force or at the price it proposed — the drag ended, nothing sent
  window.addEventListener("keydown",function(e){if(e.key!=="Escape"||!DG)return;e.preventDefault();e.stopPropagation();
    var id=DG.id;try{CH.releasePointerCapture(id);}catch(x){}drop({type:"pointercancel",pointerId:id});},true);
  CH.addEventListener("pointerleave",function(){if(!DG)CH.classList.remove("oigrab");});
  //: THE CHART'S OWN PAN AND ZOOM NEVER SEE A DRAG, NOR THE PAGE'S SCROLL
  ["mousedown","mousemove","touchstart","touchmove"].forEach(function(t){CH.addEventListener(t,function(e){if(!DG)return;
    e.stopPropagation();if(t==="touchmove"&&e.cancelable)e.preventDefault();},{capture:true,passive:false});});}
//: THE ORDER THE WINDOW PRICES (D2): Entry says the order (« Limit sell »); Stop and Target the trade's side (R8) — a
//: position's, signed here too (framing 74, lot 3: its line's window says it)
function sideOf(key){if(P.dataset.plan||P.dataset.kind==="held")return P.dataset.dir==="short"?"Short":"Long";
  if(key!=="entry"){var d=P.querySelector('[data-set="direction"].s,[data-set="direction"].l');return d?d.textContent:"";}
  var k=P.querySelector('[data-set="kind"][aria-pressed="true"]');return k?k.textContent:"";}
//: THE PRICE WINDOW ON THIS PAGE (`price_window.SCRIPT`; framing 74, lot 3: « un mécanisme à sortir du bloc »): ITS
//: GEOMETRY AND ITS PREVIEW THIS PAGE'S — on a computer over the trade column (D2), the chart, its axis and the move
//: drawn left in view; on a phone the page on the chart above the sheet (R3), its OHLC legend hidden while the price is
//: chosen —, its unit the chart's
//: IN THE TICKET, AT ITS ROW (Vincent, 2026-12-06: « saisie directe Entry/Stop/Target dans ticket avec chart visible »):
//: on a computer the window sits in the trade column at the height of the row that opened it — as tall as what it
//: holds, the chart, its axis and the rest of the column left in view —, kept within the screen as it grows (its
//: levels opened); a line's of the Positions tab, at the column's top. On a phone the page goes to the chart above its
//: sheet, AND COMES BACK WHERE IT WAS at the closing (the audit of 071404ba: `scrollTo` with no way back)
//: — NOW IN THE TICKET'S FLOW, UNDER ITS ROW, ON A COMPUTER AND A PHONE ALIKE (mock-up 1796555864-7b22, C6, GO of
//: 2026-12-06: « La ligne active s'ouvre dans le ticket, à sa place »): the rows under it pushed down, never covered;
//: no title nor ×, Cancel closes it; brought into view once, the page back where it was at the closing. A window of another surface (a line of another asset, the
//: top bar's list) keeps its place over the column (`side`) or its sheet
function rowOf(me,btn){var b=btn&&btn.isConnected&&P.contains(btn)?btn:null;
  if(!b&&me.oiInl)b=P.querySelector('[data-menu="'+me.dataset.key+'"]');return b?b.closest(".hr"):null;}
//: — ITS WAY BACK READ BEFORE IT IS PUT IN THE TICKET: inserted above what is in view, the browser's scroll anchoring
//: moves the page by its height at the next read of `scrollY`; the trade column's own scroll too (review of 2d7723ff,
//: finding 1: on a computer the column scrolls in itself, the page never)
function place(me,phone,btn){var r0=rowOf(me,btn);
  if(r0){if(!me.oiInl){var sc=r0.closest(".dright");me.oiY=window.scrollY;me.oiCol=sc?[sc,sc.scrollTop]:null;}
    if(r0.nextElementSibling!==me)r0.after(me);me.classList.add("inl");
    if(!me.oiInl){me.oiInl=true;try{me.scrollIntoView({block:phone?"center":"nearest"});}catch(x){}
      //: GROWN BY THE FIGURES ITS PRICE BRINGS (its distance, its RR, « At the Target »), BROUGHT BACK INTO VIEW: Confirm
      //: never under the bottom of the window (full proof 50927296012, 1 280 × 680), the page back where it was at closing
      if(window.ResizeObserver&&!me.oiRO){me.oiRO=new ResizeObserver(function(){if(!me.oiInl||!me.isConnected)return;
        var r=me.getBoundingClientRect();if(r.bottom>window.innerHeight||r.top<0)try{me.scrollIntoView({block:"nearest"});}catch(x){}});
        me.oiRO.observe(me);}}return;}
  if(me.oiInl){if(me.parentNode!==P)P.appendChild(me);return;}
  var col=!phone&&document.querySelector(".dside");
  if(col){var r=col.getBoundingClientRect(),row=btn&&btn.isConnected&&col.contains(btn)?btn.closest(".hr")||btn:null;
    me.classList.add("side");me.style.left=r.left+"px";me.style.width=r.width+"px";
    if(me.oiTop===undefined)me.oiTop=row?row.getBoundingClientRect().top-12:r.top;
    var floor=Math.max(r.top,64),max=window.innerHeight-12;me.style.maxHeight="none";
    var top=Math.max(floor,Math.min(me.oiTop,max-me.offsetHeight));me.style.top=top+"px";me.style.maxHeight=(max-top)+"px";return;}
  if(me.oiY!==undefined)return;me.oiY=window.scrollY;
  var ch=document.getElementById("oichart"),oh=ch&&ch.querySelector(".ohlc");if(oh)oh.style.visibility="hidden";
  if(ch)window.scrollTo(0,ch.getBoundingClientRect().top+window.scrollY-70);
  document.documentElement.classList.add("oi-modal");}
function chartCx(){return {unit:unitWin,draw:{move:drawMove,line:drawLine},place:place,
  onUnit:function(u){var tb=window.oiTfButton?oiTfButton(u):document.querySelector('#oitf [data-tf="'+u+'"]');if(tb)tb.click();},
  closed:function(m){if(M===m)M=null;cleanup();if(m&&m.oiY!==undefined)window.scrollTo(0,m.oiY);
    if(m&&m.oiCol&&m.oiCol[0].isConnected)m.oiCol[0].scrollTop=m.oiCol[1];}};}
//: A POSITION'S LINE OF THIS VERY ASSET (framing 74, lot 3): its window with this chart's preview, its context its line's
window.oiAssetCoin=coin;
//: — THE POSITION THE TICKET HOLDS, ITS ROW'S EDITOR IN THE TICKET (mock-up 1796555864-7b22: the Positions tab's Stop
//: and Target open the same editor as the ticket's rows), from the tab only — the top bar's list keeps its window; on a
//: phone any other line its sheet, as before
window.oiAssetWindow=function(btn,key,cx){var pb=P.dataset.kind==="held"&&P.dataset.signed&&cx&&cx.line===coin
    &&!(btn&&btn.closest(".cpop"))&&P.querySelector('[data-menu="'+key+'"]:not([disabled])');
  //: — WHEN BOTH SHOW THE SAME ORDER (of two stops, the block and the line may each show one): else the line's own window
  if(pb&&(pb.dataset.shown||"")===(cx.shown||"")){menu(pb,key);return M;}
  if(window.innerWidth<900)return window.oiPriceWindow.open(btn,key,cx);
  close();var o=chartCx(),c=Object.assign({},o,cx);
  c.closed=function(m){if(cx.closed)cx.closed(m);o.closed(m);};M=window.oiPriceWindow.open(btn,key,c);return M;};
//: A MOVE'S LEVELS FROM THE PRICE NOW (Move stop's, Move Target's): the position's side, and each level with what it
//: gives this position there (UX-M1 t6, objection 6: « At the stop » beside each level) — a strategy's trade's, and a
//: position signed here (framing 74, lot 3: its line's window, the same)
//: — ON THE SIZE OF THE ORDER SHOWN (`data-shown`), the position's for its own
function shownOn(key){var b=P.querySelector('[data-row="'+key+'"] [data-shown]');return b?b.dataset.shown:null;}
function atStop(o,key){if(!P.dataset.size||!P.dataset.entry)return "";var sh=P.dataset.dir==="short",x=(sh?-1:1)*window.oiOrderSize(shownOn(key),P.dataset.size)*(+o.price-(+P.dataset.entry));
  return "<small>At the "+(key==="target"?"Target":"stop")+" "+money(x)+"</small>";}
//: THE ESTIMATED P&L AT A STOP OR A TARGET TYPED (Vincent, 2026-12-06: « Pour une position ouverte prends son prix
//: moyen et sa taille restante; pour un ticket prends entrée et taille estimées si connues »), gross — the side times
//: the size times the distance from the entry, whatever the field (a stop in profit is a gain): a position's average
//: entry and size as the block holds them; an order resting, its limit and its size; a ticket's, a Limit's entry or
//: the price its quote estimates, and the size its field holds, kept — none of them known, nothing (never a figure
//: on a size typed and not yet quoted)
//: AN ESTIMATE, SAID BY ITS ⓘ (brief of 2026-12-06, C7; review 86, L4): a Market preparation's, its entry the price now
function pnlEst(){if(!prepping())return false;var k=P.querySelector('[data-set="kind"][aria-pressed="true"]');return !(k&&k.dataset.v==="limit");}
function dirNow(){if(P.dataset.dir)return P.dataset.dir==="short"?"short":"long";return P.querySelector(".lsx button.s")?"short":"long";}
function pnlAt(px,key){if(key==="entry"||!(px>0))return null;var e=NaN,sz=NaN;
  if(P.dataset.size&&P.dataset.entry){e=+P.dataset.entry;sz=window.oiOrderSize(shownOn(key),P.dataset.size);}
  else if(P.matches(".sumr")){e=rowV("entry");var t=P.querySelector('[data-row="osize"] b'),m=t&&/^([\d,]*\.?\d+)\s/.exec(t.textContent.trim()+" ");
    sz=m?+m[1].replace(/,/g,""):NaN;}
  else if(prepping()){var i=document.getElementById("oiszi"),k=P.querySelector('[data-set="kind"][aria-pressed="true"]'),q=i&&szSame(i)?szq(i):null;
    e=k&&k.dataset.v==="limit"?rowV("entry"):i?+i.dataset.spx:NaN;sz=q===null||q===undefined?NaN:+ds(q,szk(i));}
  if(!(e>0)||!(sz>0))return null;return (dirNow()==="short"?-1:1)*sz*(px-e);}
//: WHAT A WINDOW OF THE BLOCK ACTS ON (`price_window`, `state`): not read while the page's view is not (`STALE`); gone,
//: its row no longer a price to open; else the block's kind, side, entry and size, and the row's price in force
function stateOf(key){return function(){if(STALE||VFAIL&&P.matches(".sumr"))return "unread";var b=P.querySelector('[data-menu="'+key+'"]');if(!b||b.disabled)return "gone";
  return [P.dataset.kind||"",P.dataset.order||"",P.dataset.plan||"",dirNow(),P.dataset.entry||"",P.dataset.size||"",b.dataset.v||"",b.dataset.shown||""].join("|");};}
//: WHAT CONFIRM DOES FROM THE BLOCK. AN ORDER ON THE BOOK (§0decies, M1–M3): a level touched goes in the field and its
//: size is said; Confirm sends the change, loads until the exchange holds the new order, then a toast. ON A POSITION,
//: CONFIRM SENDS THE MOVE (§0decies, M7: no old → new step): Confirm loads until the exchange holds it, then a toast
//: says it (M3, the web's standard). A SIGNED POSITION'S OR ORDER'S: caught before, the signed gesture (`ui.SIGNED_JS`)
function confirmed(a){var key=a.key,v=a.value,x=a.sel;
  if(P.dataset.order){if(!v)return;return orderNow(key,v,a.go);}
  if(P.dataset.plan&&P.dataset.size&&(key==="stop"||key==="target")){if(!v)return;return moveNow(key,v,a.go);}
  var c={};c[key]=v;
  //: NOTHING NEW TAKEN NOR TYPED, NOTHING CHANGED (GPT review of bad4cbd5: a move explored then Confirm turned the
  //: Fib set into a typed price, its origin and its move erased): the price set keeps its origin
  if(!x&&!a.typed)return close();
  //: A LEVEL TAKEN SENDS ITS OWN PRICE, ITS ORIGIN WITH IT
  if(x&&+x.o.price===+v){c[key]=x.o.price;c[key+"_from"]=x.o.words;
    if(key!=="target"){c[key+"_opt"]={name:x.o.name,unit:x.o.unit,close_ms:+x.o.close_ms};
      //: A FIB'S PRICE KEEPS ITS MOVE (R2): never recomputed
      var m=x.o.fib&&a.move;if(m)c[key+"_opt"].move={low:m.low,high:m.high,t_low:m.t_low,t_high:m.t_high,unit:m.unit};}}
  return post(c,a.say,close);}
//: A PRICE'S MENU (lot 2b): the block's prices, its window opened over the trade column with the chart's preview
//: `extra` (framing 84): a dragged stop's own preview and close, the window otherwise the same
function menu(btn,key,extra){close();var held=P.dataset.kind==="held"&&!!P.dataset.signed;
  var cx=chartCx();if(extra&&extra.closed){var base=cx.closed;cx.closed=function(m){base(m);extra.closed(m);};}
  M=window.oiPriceWindow.open(btn,key,Object.assign(cx,{coin:coin,side:sideOf(key),shown:shownOn(key),held:P.dataset.size,fix:window.oiReadOnly(shownOn(key)),mv:mvNow,at:atStop,pnl:pnlAt,pnlEst:pnlEst,state:stateOf(key),
    back:function(){return P.querySelector('[data-menu="'+key+'"]');},quiet:!!(extra&&extra.quiet),
    again:function(){var b=P.querySelector('[data-menu="'+key+'"]');if(!b)return null;menu(b,key);return window.oiPriceWindow.current();},
    //: A POSITION SIGNED HERE, ITS RR ITS OWN PRICES' (framing 74, lot 3: its line's window, the same): its entry, its
    //: stop and its Target as held — a strategy's trade's window as before (review of lot 3, finding 3)
    set:held?{entry:P.dataset.entry,stop:rowV("stop"),target:rowV("target")}:undefined,
    picked:sized,typed:sized,confirm:confirmed,
    //: ITS LEVEL REMOVED (Vincent, 2026-11-29): where the block says the relay takes it (`data-rm`)
    remove:key!=="entry"&&(" "+(P.dataset.rm||"")+" ").indexOf(" "+key+" ")>=0?{word:key==="stop"?"Remove stop":"Remove Target",
      go:function(){if(window.oiBlockRemove)window.oiBlockRemove(key);}}:null},extra&&extra.draw?{draw:extra.draw}:{}));}
//: AN ACT IN FLIGHT HOLDS THE READS (independent review of 1616b18b): none starts while it is sent, the older ones are
//: ignored — its button never offered again by an earlier read
//: A CHANGE OF STATE, AS THE WEB SAYS IT (§0decies, M3; Vincent, 2026-11-08: « utilise les standards du web »): the
//: pressed button loads; the answer a toast — bottom right on a desktop, top on a phone —, on the price window's surface
function toast(ok,title,line){var t=document.createElement("div");t.className="oitoast"+(ok?"":" no");t.setAttribute("role","status");
  t.innerHTML='<i></i><div><b>'+esc(title)+'</b><span>'+esc(line||"")+'</span></div>';document.body.appendChild(t);
  setTimeout(function(){t.classList.add("out");setTimeout(function(){t.remove();},400);},ok?4000:7000);}
//: A NEUTRAL LINE (spotting story 7.3, COPY.md `asset.toast.stop_passed`, `asset.toast.no_stop`; Vincent, 2026-12-17:
//: « ok »): its « i » mark, the reason as its one line, never red, nothing on the page moved
function note(title){var t=document.createElement("div");t.className="oitoast info";t.setAttribute("role","status");
  t.innerHTML='<i>i</i><div><b>'+esc(title)+'</b></div>';document.body.appendChild(t);
  setTimeout(function(){t.classList.add("out");setTimeout(function(){t.remove();},400);},5000);}
//: THE TICKET FILLED FROM THE EVENT (story 7.3, AD-16): one press names the event and the ticket's revision; the answer
//: is the ticket's own save's (`Desk.prepare`), drawn as a change's, or one refusal — `ended`: « Ended » with its end,
//: the button's place kept empty at its height, no toast (`spot-ended-at-press`); the stop passed or no level against
//: the side: one neutral line, the button kept; `changed`: as a change another page made. Never an order
function spotFill(b){if(inflight||Object.keys(pending).length||b.disabled||!FILLED||NOBODY)return;
  var card=b.closest(".spc"),id=card&&card.dataset.spot;if(!id)return;b.disabled=true;inflight=true;var my=++gen;
  var body={coin:coin,event_id:id,base:+BASE,side:b.dataset.side};if(SPOT)body.spot=SPOT;
  fetch("/api/asset/spotting-fill",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify(body)}).then(function(r){return r.json();}).then(function(j){inflight=false;
    if(j.refused==="ended"){var tm=card.querySelector(".spt");if(tm&&j.end)tm.textContent=j.end;card.classList.add("ended");
      var gap=document.createElement("span");gap.className="spb gap";gap.setAttribute("aria-hidden","true");b.replaceWith(gap);
      return after();}
    b.disabled=false;
    if(j.refused==="stop_passed"||j.refused==="no_stop_level"){note(j.say||"");return after();}
    if(j.refused==="changed"){tell("Changed in another page");later=false;return view();}
    if(j.rev!=null)BASE=String(j.rev);
    if(!j.ok){if(j.panel&&my===gen)apply(j);tell(j.say||"Not saved");return after();}
    if(my===gen)apply(j);warm();after();})
  .catch(function(){inflight=false;b.disabled=false;tell("Not saved");view();});}
function moveNow(key,v,b){var name=key==="stop"?"Stop":"Target",mine=M;
  //: ONE CHANGE AT A TIME (§0decies, M3; independent review of #1225): the page's own, the desk's too
  if(window.oiMoving)return toast(false,name+" not updated","A change is under way.");
  if(b.disabled)return;var w=b.innerHTML;window.oiMoving=true;b.disabled=true;b.innerHTML='<span class="oisp"></span>'+w;
  function back(){window.oiMoving=false;b.disabled=false;b.innerHTML=w;}
  //: THE ANSWER CLOSES ITS OWN WINDOW, never one opened since
  function done(ok,title,line){window.oiMoving=false;if(M===mine)close();
    return view().then(function(){toast(ok,title,typeof line==="function"?line():line);});}
  function held(){var e=P.querySelector('[data-row="'+key+'"] .eb');return e?pxw(e.dataset.v):"not read";}
  function call(path,body){return fetch(path,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify(body)}).then(function(r){return r.json();});}
  call("/api/move_"+key,{plan:P.dataset.plan,value:v,shown:String(P.dataset.size).replace("-","")}).then(function(j){
    //: REFUSED AT THE PRESS (its side, the risk, the position changed since, a change under way): nothing sent
    if(!j.ok){back();if(j.state)view();return toast(false,name+" not updated",j.say||"Not done");}
    //: NO ANSWER FROM THE TRADER IN 30 S, OR FROM THE EXCHANGE IN 60 S (M3): the page reads what is held and says it —
    //: never a success it did not see, never a button loading for ever (a failed read counts the time too)
    var t0=Date.now(),wait=window.oiMoveWait||30000,answered=false;
    function late(){return Date.now()-t0>(answered?2*wait:wait);}
    function timeout(){done(false,name+" not updated yet",function(){return "No answer yet. "+name+" held: "+held()+".";});}
    (function poll(){setTimeout(function(){call("/api/move_status",{plan:P.dataset.plan,request:j.request}).then(function(s){
      if(s.state==="done")return done(true,name+" updated",name+" "+pxw(s.price||v));
      if(s.state==="refused")return done(false,name+" not updated",s.say);
      answered=answered||!!s.answered;if(late())return timeout();poll();
    }).catch(function(){if(late())return timeout();poll();});},2000);})();
  }).catch(function(){back();toast(false,name+" not updated","No answer. Check the page before trying again.");});}
//: THE SIZE AT THE PRICE IN THE FIELD (§0decies, M1–M2: the size follows the risk), said under it before Confirm
var SZ=0;function sized(key,v){if(!P.dataset.order||!M)return;var my=++SZ,line=M.querySelector(".psz");
  if(!line){line=document.createElement("div");line.className="psz";var t=M.querySelector(".pmt");if(t)t.after(line);}
  if(!v){line.textContent="";return;}
  fetch("/api/modify_preview",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify({plan:P.dataset.plan,key:key,value:v})}).then(function(r){return r.json();}).then(function(j){
    if(my!==SZ||!line.isConnected)return;line.textContent=j.ok?"Size "+j.size:(j.say||"");line.classList.toggle("no",!j.ok);})
    .catch(function(){});}
function orderNow(key,v,b){var mine=M;
  if(window.oiMoving)return toast(false,"Order not updated","A change is under way.");
  if(b.disabled)return;var w=b.innerHTML;window.oiMoving=true;b.disabled=true;b.innerHTML='<span class="oisp"></span>'+w;
  function back(){window.oiMoving=false;b.disabled=false;b.innerHTML=w;}
  function done(ok,title,line){window.oiMoving=false;if(M===mine)close();
    return view().then(function(){toast(ok,title,typeof line==="function"?line():line);});}
  function held(){var e=P.querySelector('[data-row="'+key+'"] .eb');return e?pxw(e.dataset.v):"not read";}
  function call(path,body){return fetch(path,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify(body)}).then(function(r){return r.json();});}
  var name={entry:"Entry",stop:"Stop",target:"Target"}[key];
  call("/api/modify_order",{plan:P.dataset.plan,key:key,value:v}).then(function(j){
    if(!j.ok){back();if(j.state)view();return toast(false,"Order not updated",j.say||"Not done");}
    var t0=Date.now(),wait=window.oiMoveWait||30000,answered=false;
    function late(){return Date.now()-t0>(answered?2*wait:wait);}
    function timeout(){done(false,"Order not updated yet",function(){return "No answer yet. "+name+" held: "+held()+".";});}
    (function poll(){setTimeout(function(){call("/api/modify_status",{plan:P.dataset.plan,request:j.request}).then(function(s){
      if(s.state==="done")return done(true,"Order updated",s.line||"");
      if(s.state==="refused")return done(false,"Order not updated",s.say);
      answered=answered||!!s.answered;if(late())return timeout();poll();
    }).catch(function(){if(late())return timeout();poll();});},2000);})();
  }).catch(function(){back();toast(false,"Order not updated","No answer. Check the page before trying again.");});}
function act(path,body,btn){if(!FILLED||NOBODY||inflight||acting||Object.keys(pending).length)return;
  var say=P.querySelector(".why");if(!say){say=document.createElement("div");say.className="why";
    var d=P.querySelector(".decide");if(d)d.prepend(say);else P.appendChild(say);}btn.disabled=true;busyP(true);acting=true;++gen;
  //: THE SEND UNDER WAY SAYS SO (mock-up m3, ratified 2026-11-05): « Sending… », its word back if refused
  var word=btn.textContent;if(/place$|confirm$/.test(path)){btn.textContent="Sending…";}
  function back(){if(btn.isConnected)btn.textContent=word;}
  fetch(path,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify(body)})
   .then(function(r){return r.json();}).then(function(j){acting=false;
     //: A PRESS REFUSED ON NEW FIGURES (§0septies.2): nothing sent; the new figures drawn, said, and on screen
     if(!j.ok&&j.state&&!j.stale){var t=j.say||"Not done";later=false;return view().then(function(){busyP(false);tell(t);toBlock();});}
     if(!j.ok){back();busyP(false);say.textContent=j.say||"Not done";btn.disabled=false;if(j.stale)refresh();return after();}
     //: IN PLACE (Vincent, 2026-11-03): the asset's whole view read, then followed while the trader acts
     later=false;follow();return view().then(function(){busyP(false);});})
   .catch(function(){acting=false;back();busyP(false);say.textContent="Not done";btn.disabled=false;after();});}
//: THE ASSISTED PRICES CHECKED AT THEIR UNITS' CLOSES, NEVER RECOMPUTED (R2, reviews/47; mandate §1.3 until Confirm,
//: on each option's own unit, whatever the chart shows): at the page's read when one is older than its close, and at
//: each close while it is open — its price and its move kept, its side judged
var STEP={"1h":36e5,"4h":144e5,"1d":864e5};
function opts(){try{return JSON.parse(P.dataset.opts||"{}");}catch(e){return {};}}
function stale(){var o=opts();return Object.keys(o).some(function(k){var s=STEP[o[k].unit];return Math.floor(Date.now()/s)*s>o[k].close_ms;});}
function refresh(){return assisted({coin:coin,refresh:true}).then(function(j){var c={},f=j.refresh||{};
    var o=opts();
    Object.keys(f).forEach(function(k){if(f[k].price!==undefined){c[k]=f[k].price;c[k+"_from"]=f[k].words;
      c[k+"_opt"]={name:f[k].name,unit:f[k].unit,close_ms:f[k].close_ms};if(f[k].move)c[k+"_opt"].move=f[k].move;}
      //: AN OPTION NOT USABLE AT THIS CLOSE (not read, gone, wrong side): its choice and its price kept, why said —
      //: never turned into a typed price; the trader chooses another option or types one
      else if(o[k]){var b=P.querySelector('[data-menu="'+k+'"]');if(b&&b.dataset.v){c[k]=b.dataset.v;c[k+"_from"]=o[k].words||o[k].name;
        c[k+"_opt"]={name:o[k].name,unit:o[k].unit,close_ms:f[k].close_ms};if(o[k].move)c[k+"_opt"].move=o[k].move;c[k+"_why"]=f[k].why;}}});
    if(Object.keys(c).length)return post(c,null);}).catch(function(){});}
//: AT THE PAGE'S READ — its account's view's, on the page for nobody (plan A3, lot 3)
function checkOpts(){if(!P.dataset.opts)return;if(stale())refresh();var next=Object.keys(opts()).map(function(k){var s=STEP[opts()[k].unit];
  return (Math.floor(Date.now()/s)+1)*s-Date.now();}).sort(function(a,b){return a-b;})[0];
  if(next!==undefined)setTimeout(refresh,next+5000);}
if(!VIEWING)checkOpts();
//: THE POSITION'S WIZARD (arbitrage K): its price or its part, then the review old → new, then Confirm — the page under
//: it does not move; Cancel or × sends nothing
var W=null;function wclose(keep){if(W){W.remove();W=null;}if(keep)gesture("move_keep",{});}
function gesture(g,extra){return fetch("/api/"+g,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
  body:JSON.stringify(Object.assign({plan:P.dataset.plan},extra))}).then(function(r){return r.json();});}
function rows(rs){return rs.map(function(r){return '<div class="hr"><span>'+r[0]+'</span><b class="'+(r[2]||"")+'">'+r[1]+"</b></div>";}).join("");}
function money(x){var a=Math.abs(x).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});return (a==="0.00"?"":x<0?"−":"+")+"$"+a;}
//: A GESTURE'S WIZARD (mandate §0quinquies.9; UX-M1 t6, t7): Close and Reduce choose their part first — Close's 100%
//: is the product's close, 25 to 75% its existing Reduce —, Move stop a typed price or an assisted level, each with its
//: At the stop; then the review, then Confirm. The page under it does not move.
function wizard(kind){if(W)W.remove();var titles={move_stop:"Move stop",move_target:"Move Target",reduce:"Reduce",close:"Close position"};
  var parted=kind==="close"||kind==="reduce",steps=[parted?"Part":"Price","Review"];
  W=document.createElement("div");W.className="wz";document.body.appendChild(W);
  function frame(step,inner,primary,danger){W.innerHTML='<div class="scrim"></div><div class="wzbox" role="dialog"><div class="wzh"><h3>'+titles[kind]
    +'</h3><button type="button" class="x" aria-label="Close">×</button></div><div class="wzs">'+steps.map(function(n,k){
    return '<span class="'+(k+1===step?"on":k+1<step?"done":"")+'">'+(k+1)+" · "+n+"</span>";}).join("")+'</div><div class="wzc">'+inner
    +'</div><div class="psay" aria-live="polite"></div><div class="wzf"><button type="button" class="no">'+(step>1?"Back":"Cancel")
    +'</button><button type="button" class="'+(danger?"cl":"go")+'">'+primary+"</button></div></div>";}
  function say(t){W.querySelector(".psay").textContent=t||"";}
  function review(st,whole){var sh=whole?null:(st.move||{});var rs=whole?(st.close_rows||[]):(sh.rows||[]);
    frame(2,rows(rs),"Confirm",kind==="close");
    if(sh&&sh.refused){say(sh.refused);W.querySelector(".go,.cl").disabled=true;}
    W.querySelector(".no").onclick=function(){if(whole)gesture("close_keep",{}).catch(function(){});else gesture("move_keep",{}).catch(function(){});first();};
    //: × AND THE SCRIM WITHDRAW WHAT THIS REVIEW HOLDS: a close's confirmation (`close_keep`), a move's (`move_keep`)
    W.querySelector(".x").onclick=function(){if(W){W.remove();W=null;}gesture(whole?"close_keep":"move_keep",{}).catch(function(){});};
    W.querySelector(".scrim").onclick=W.querySelector(".x").onclick;
    W.querySelector(".go,.cl").onclick=function(){gesture(whole?"close_confirm":"move_confirm",{}).then(function(j){
      if(!j.ok)return say(j.say||"Not done");wclose(false);follow();view();}).catch(function(){say("Not done");});};}
  function first(){var parts=kind==="close"?[["0.25","25%"],["0.5","50%"],["0.75","75%"],["1","100%"]]:[["0.25","25%"],["0.5","50%"],["0.75","75%"]];
    var v=kind==="close"?"1":"0.25";
    var inner=parted?'<div class="seg wzp">'+parts.map(function(x){
      return '<button type="button" data-v="'+x[0]+'" class="'+(x[0]===v?"on":"")+'">'+x[1]+"</button>";}).join("")+"</div>"
      :'<input class="pin" inputmode="decimal" placeholder="Price">'+(kind==="move_stop"||kind==="move_target"?'<div class="wzl"><div class="g oi-sk blk"></div></div>':"");
    frame(1,inner,"Next",false);
    W.querySelectorAll(".wzp button").forEach(function(b){b.onclick=function(){v=b.dataset.v;
      W.querySelectorAll(".wzp button").forEach(function(x){x.classList.toggle("on",x===b);});};});
    if(kind==="move_stop"||kind==="move_target")levels();
    W.querySelector(".no").onclick=function(){wclose(false);};W.querySelector(".x").onclick=W.querySelector(".no").onclick;
    W.querySelector(".scrim").onclick=W.querySelector(".no").onclick;
    W.querySelector(".go").onclick=function(){
      if(kind==="close"&&v==="1")return gesture("close",{}).then(function(j){if(!j.ok)return say(j.say||"Not done");review(j.state||{},true);})
        .catch(function(){say("Not done");});
      var val=parted?v:W.querySelector(".pin").value.trim();
      gesture(parted?"reduce":kind,{value:val}).then(function(j){if(!j.ok)return say(j.say||"Not done");review(j.state||{},false);})
      .catch(function(){say("Not done");});};}
  //: MOVE STOP'S ASSISTED LEVELS on the chart's unit (the strategy editor's process, as the preparation's Stop): from
  //: the price now, at their level (R7), each with its At the stop for this position; the wrong side greyed
  //: THE PROPOSED PRICES OF A MOVE, STOP AS TARGET (Vincent, 2026-11-03: « Move Target […] les mêmes infos que quand je
  //: set la target »): the chart's unit from the price now, each with what it gives this position at it
  function levels(){var L=W.querySelector(".wzl"),entry=+P.dataset.entry,size=+P.dataset.size,sh=P.dataset.dir==="short",u=unitWin();
    var key=kind==="move_target"?"target":"stop",word=key==="target"?"Target":"Stop";
    lv(u,{direction:sh?"short":"long",reference:"price"}).then(function(j){
      var U={"1h":"1H","4h":"4H","1d":"1D"}[u]||u,why=(j.unknown||{})["*"],html='<div class="g">'+word+' · '+U+"</div>";
      if(why)html+='<div class="o off"><span>'+esc(why)+"</span></div>";
      (j[key]||[]).forEach(function(o){var at=(sh?-1:1)*Math.abs(size)*(+o.price-entry);
        html+='<div class="o'+(o.why?" off":"")+'" data-pr="'+esc(o.price)+'"><span>'+esc(o.label||o.name)+(o.why?"<small>"+esc(o.why)+"</small>"
          :"<small>At the "+(key==="target"?"Target":"stop")+" "+money(at)+"</small>")+"</span><b>"+esc(window.oiPrice?oiPrice(o.price):o.price)+"</b></div>";});
      L.innerHTML=html;
      L.querySelectorAll(".o[data-pr]:not(.off)").forEach(function(o){o.onclick=function(){W.querySelector(".pin").value=o.dataset.pr;
        L.querySelectorAll(".o").forEach(function(x){x.classList.toggle("on",x===o);});};});
    }).catch(function(){L.innerHTML='<div class="o off"><span>Not read</span></div>';});}
  first();}
//: REDUCE'S PART (UX-M2's validated sheet, its first step): 25, 50 or 75 %, then the block shows what follows above its
//: one press (§0octies, C)
function part(btn){if(W)W.remove();W=document.createElement("div");W.className="wz";document.body.appendChild(W);var v="0.5";
  W.innerHTML='<div class="scrim"></div><div class="wzbox" role="dialog"><div class="wzh"><h3>Reduce</h3><button type="button" class="x" aria-label="Close">×</button></div>'
    +'<div class="wzc"><div class="seg wzp">'+[["0.25","25%"],["0.5","50%"],["0.75","75%"]].map(function(x){
      return '<button type="button" data-v="'+x[0]+'" class="'+(x[0]===v?"on":"")+'">'+x[1]+"</button>";}).join("")+'</div></div>'
    +'<div class="psay" aria-live="polite"></div><div class="wzf"><button type="button" class="no">Cancel</button><button type="button" class="go">Next</button></div></div>';
  W.querySelectorAll(".wzp button").forEach(function(b){b.onclick=function(){v=b.dataset.v;
    W.querySelectorAll(".wzp button").forEach(function(x){x.classList.toggle("on",x===b);});};});
  W.querySelector(".no").onclick=function(){W.remove();W=null;};W.querySelector(".x").onclick=W.querySelector(".no").onclick;
  W.querySelector(".scrim").onclick=W.querySelector(".no").onclick;
  W.querySelector(".go").onclick=function(){W.remove();W=null;act("/api/reduce",{plan:P.dataset.plan,value:v},btn);};}
P.addEventListener("click",function(e){var t=e.target;if(!FILLED||NOBODY)return;
  //: A SHEET OF THE BLOCK (Risk ▾, Portfolio mandate rev. 3 §1.6) is the page's one sheet component's (`oiUI`): let it pass
  //: AND A ⓘ (framing 61: the margin short's platform behind « Insufficient margin »), the page's one tip component's
  if(t.closest&&t.closest("[data-sheet],.oii"))return;
  //: ANY OTHER CONTROL CLOSES AN OPEN TIP OR SHEET first (second review of lot 3: the ⓘ's tip stayed over Entry ▾)
  if(window.oiUI)oiUI.close();e.stopPropagation();
  //: THE SIZE'S UNIT (framing 74, lot 4): the field says the same size in the other, nothing sent
  var su=t.closest(".szu2");if(su){e.preventDefault();return szUnit(su);}
  //: « SET LONG STOP & TARGET » (story 7.3): the ticket's stop and target from the live event, nothing sent
  var sp=t.closest("[data-spotfill]");if(sp)return spotFill(sp);
  var g=t.closest("[data-go]");if(g){var a=g.dataset.go;
    if(a==="approve")return act("/api/asset/approve",{coin:coin},g);
    //: ONE PRESS SENDS THE FIGURES SHOWN (§0septies.2): the quote named
    if(a==="place")return act("/api/asset/place",{coin:coin,quote:g.dataset.quote||null},g);
    //: A GESTURE CHOSEN: its one press, or the way back (§0octies, C)
    if(a==="move_confirm"||a==="move_keep")return act("/api/"+a,{plan:P.dataset.plan},g);
    if(a==="confirm"&&!P.dataset.plan)return;
    if(a==="cancel")return act("/api/asset/cancel",{coin:coin},g);
    if(a==="confirm")return act("/api/confirm",{plan:P.dataset.plan,quote_at:g.dataset.quote||null},g);
    if(a==="cancel-order")return act("/api/cancel",{plan:P.dataset.plan},g);
    if(a==="close")return wizard("close");}
  var w=t.closest("[data-wz]");if(w){if(w.dataset.wz==="cancel-rest")return act("/api/cancel",{plan:P.dataset.plan},w);
    if(w.dataset.wz==="reduce")return part(w);
    return wizard(w.dataset.wz);}
  //: « RESET SIZE » (a size or a risk typed, refused): the one typed cleared, the Profile's rule again
  var zb=t.closest("[data-szback]");if(zb)return post(zb.dataset.szback==="risk"?{risk:""}:{size:""},P.querySelector(".why"));
  var s=t.closest("[data-set]");if(s){var c={};c[s.dataset.set]=s.dataset.v;choose(s);return post(c,P.querySelector(".why"));}
  var m=t.closest("[data-menu]");if(m)return menu(m,m.dataset.menu);});
//: A REAL TAP OUTSIDE CLOSES A MENU — never a click the chart's redraw makes itself (its unit's button)
//: — A PRICE'S WINDOW BY ITS OWN RULE (`price_window`, `outside`: never one holding a draft, never a tap on the chart)
document.addEventListener("click",function(e){var W0=window.oiPriceWindow;if(!M||!e.isTrusted||M.contains(e.target))return;
  if(W0&&W0.current()===M)return;close();});
//: THE PAGE READS ITSELF EACH MINUTE, IN PLACE (the lists' reload no longer reaches it)
//: ITS VIEW ONLY WHILE THE TAB IS SHOWN AND NOT ALREADY FOLLOWED EVERY 15 s (Testnet session of 2026-11-23: the same reads
//: twice); a tab shown again reads at once
setInterval(function(){if(document.visibilityState==="visible"&&!LIVE)view();
  var el=document.getElementById("oichart");if(el&&el.oiFresh)el.oiFresh();},60000);
document.addEventListener("visibilitychange",function(){if(document.visibilityState==="visible"&&FILLED&&!NOBODY)view();});
setInterval(function(){if(P.dataset.requote&&document.visibilityState==="visible")view();},10000);
//: THE PROPOSED PRICES READY BEFORE THEY ARE ASKED (Vincent's test, 2026-11-03: « trop de temps à charger »): the unit's
//: candles read once at the page's opening, so that the menu opens on them
if(!VIEWING){warm();originMarks();}
//: A UNIT CHOSEN ON THE CHART: its levels read then, before a window asks them; a Fib chosen on it marked again
//: THE LAST UNIT CHOSEN IS THE NEXT CHART'S (Vincent's test, 2026-11-08: « c'est le dernier choix que j'ai fait sur le
//: chart qui devient la valeur par défaut »): kept in this browser, applied at the opening
var TF=document.getElementById("oitf");if(TF)TF.addEventListener("click",function(e){var b=e.target.closest("button[data-tf]");
  if(!b)return;if(window.oiStoreSet)oiStoreSet("tf",b.dataset.tf);setTimeout(warm,0);});
//: OPENED FROM AN IDEA, ITS UNIT (Vincent, 2026-11-21: `data-idea-tf`, the chart's first unit): the last choice neither
//: applied nor written over — the next page not opened from an idea opens on it again
//: KEPT IN THE CHART'S STORE (framing 106, lot 2: `oi.chart`, `oi.tf` written beside it), its button added to the bar
//: when it is no favourite (`oiTfButton`)
if(!document.querySelector(".dchart[data-idea-tf]"))
try{var lastTf=window.oiStoreGet?oiStoreGet("tf",null):null,
  tb=lastTf&&TF&&(window.oiTfButton?oiTfButton(lastTf):TF.querySelector('[data-tf="'+lastTf+'"]'));
  if(tb&&!tb.classList.contains("on"))tb.click();}catch(x){}
//: A NEW VISIT STARTS FRESH (Vincent's test, 2026-11-08: « à chaque fois que je change de page, il faut reset » ; the
//: independent review of #1223: the back button, a closed tab, an older preparation kept it): the page shown — loaded or
//: restored from the browser's cache — after another page, in a new tab, drops the preparation made in a page before any
//: change here; a reload of the same page keeps it; a trade under way is never touched (the desk checks)
//: DECIDED AS THE SCRIPT RUNS, the old preparation hidden meanwhile (confirmation review of #1223: shown a second or more
//: after the load, its gestures open); a reset not answered within 5 s frees the page, said
function visit(again){var prev=null;try{prev=sessionStorage.getItem("oi.visit");}catch(x){}
  var H=document.documentElement;
  function mark(){try{sessionStorage.setItem("oi.visit",coin);}catch(x){}}
  if(prev===coin||!P.dataset.reset){mark();H.classList.add("oi-visit");if(again)view();return;}
  //: THE VISIT MARKED ONCE THE RESET IS ANSWERED (confirmation review of #1223: a reload while it waited kept the old
  //: preparation); its chart lines gone at once
  H.classList.remove("oi-visit");redraw({held:[],stop:null,target:null,entry:null});hold(true);acting=true;var done=false;
  function free(ok){if(done)return;done=true;acting=false;hold(false);if(ok)mark();H.classList.add("oi-visit");
    if(!ok)tell("Couldn't reset — refresh the page");view();}
  var t=setTimeout(function(){free(false);},5000);
  fetch("/api/asset/leave",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify({coin:coin,base:P.dataset.rev||"0"})}).then(function(r){return r.json();})
    //: THE REVISION AFTER THE RESET, the page's own (a newer preparation made elsewhere kept: the page shows it)
    //: REFUSED (a newer preparation made elsewhere): hidden until the page has read it — never a gesture on what it
    //: never showed (consolidated review of #1227); its revision then the view's own
    .then(function(j){clearTimeout(t);if(j&&j.ok){if(j.rev!=null)BASE=String(j.rev);return free(true);}
      acting=false;view().then(function(){free(true);});}).catch(function(){clearTimeout(t);free(false);});}
//: THE PAGE FOR NOBODY FILLED BY ITS ACCOUNT'S VIEW (plan A3, lot 3): read at once — the chip, the header's word and the
//: strategy's line, the tab the page opens on, Data's period, then the ticket, the tabs, the ideas and the chart's lines
//: as every view draws them (`apply`); blurred and inert until then. A visitor's (401, 403): no chip, no ticket, no
//: Portfolio tab. Unanswered: asked again, the ticket kept blurred — never a preparation shown that the desk does not hold
var H0=document.documentElement,FILLED=!VIEWING,NOBODY=false,TRIES=0,IDEAS=!VIEWING;
var PANED=!document.querySelector("aside.lp[data-pane]")||!!window.oiPaneIn;
window.oiPaneDone=function(){PANED=true;done();};
function done(){if(!H0.hasAttribute("data-oi-view")&&PANED&&IDEAS&&H0.getAttribute("data-oi-part")==="wait")H0.removeAttribute("data-oi-part");}
function frag(html){var t=document.createElement("template");t.innerHTML=html||"";return t.content;}
function pill(html){var n=document.querySelector(".dh .name");if(!n)return;var o=n.querySelector(".pill");if(o)o.remove();
  if(html)n.appendChild(frag(html));}
//: THE IDEAS IN, AFTER THE TICKET (finding 1): their blur falls
function ideasIn(){IDEAS=true;[].forEach.call(document.querySelectorAll(".oi-ideas"),function(e){e.classList.remove("oi-ideas");
  e.removeAttribute("aria-busy");e.removeAttribute("inert");});done();}
function unblur(){[].forEach.call(document.querySelectorAll(".oi-view"),function(e){e.classList.remove("oi-view");e.removeAttribute("aria-busy");
  e.removeAttribute("inert");});
  H0.removeAttribute("data-oi-view");}
//: THE CHIP IN PLACE, ITS MENU WITH IT: a session's page listens to its wallet (`ui.LIVE_JS`, Codex on #1390, finding 1)
function fill(j){var s=document.querySelector("[data-oi-chip]");if(s)s.replaceWith(frag(j.chip));
  if(window.oiWatchMenu)window.oiWatchMenu();
  var g=document.querySelector(".dchart .sigl");if(g)g.remove();var dc=document.querySelector(".dchart");
  if(dc&&j.signal)dc.prepend(frag(j.signal));
  //: OPENED ON HISTORY, THE PHONE'S POSITIONS TAB SHOWN (framing 106)
  var dg=document.querySelector(".dgrid");if(dg){dg.classList.toggle("hfirst",j.active==="History");
    if(j.active==="History")ptab("pos");}
  var act=j.active;
  if(act)[].forEach.call(document.querySelectorAll(".btabs [data-tab]"),function(b){b.classList.toggle("on",b.dataset.tab===act);
    var pn=document.querySelector('.bpanel[data-panel="'+b.dataset.tab+'"]');if(pn)pn.hidden=b.dataset.tab!==act;});
  //: THE MARKET DATA COLUMN ON MARKETS' TIMEFRAME, the account's (`market_data.SCRIPT`)
  if(j.tf&&window.oiMdPeriod)window.oiMdPeriod(j.tf);
  starIn(j.watchlist);spotBan(j.spotting);}
//: ALERTS QUIET OR HELD (epic-spotting-notifications, S3, SP-REQ-62): the account's banner under the navigation bar, as
//: its view says it — the page for nobody carries none
function spotBan(html){if(html===undefined)return;[].forEach.call(document.querySelectorAll(".oiban,style[data-oiban]"),function(e){e.remove();});
  if(!html)return;var at=document.getElementById("oipos");if(at)at.before(frag(html));}
//: THE WATCHLIST'S STAR (framing 90, lot 2): set by the account's list; a tap stars or unstars at once and writes it on
//: the version read — refused when another page or device changed the list since, then written again on the list kept
//: (the tap is about this one asset); a visitor's tap opens Connect, nothing written
var WL=null,WBUSY=false;
function starIn(w){if(!w)return;WL=w;var b=document.querySelector(".wstar");if(!b)return;
  var on=(w.coins||[]).indexOf(b.dataset.coin)>=0;b.setAttribute("aria-pressed",on?"true":"false");
  b.setAttribute("aria-label",on?"Remove from watchlist":"Add to watchlist");}
function starSave(b,on,again){WBUSY=true;
  fetch("/api/watchlist",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify({coin:b.dataset.coin,on:on,v:WL?WL.v:null})}).then(function(r){
    if(r.status===401){WBUSY=false;starIn({coins:[],v:null});return window.oiWalletLoad(function(){window.oiWallet.open();});}
    return r.json().then(function(j){WBUSY=false;
      if(j&&j.ok)return starIn(j);
      if(j&&j.stale&&!again){starIn(j);if(((j.coins||[]).indexOf(b.dataset.coin)>=0)!==on){starIn(dict(j,b.dataset.coin,on));WL=j;return starSave(b,on,true);}return;}
      if(j&&j.stale)starIn(j);else if(WL)starIn(WL);
      toast(false,"Not saved",r.status===400&&j&&j.say?j.say:"No answer. Try again.");});})
  .catch(function(){WBUSY=false;if(WL)starIn(WL);toast(false,"Not saved","No answer. Try again.");});}
function dict(w,c,on){var l=(w.coins||[]).filter(function(x){return x!==c;});if(on)l.push(c);return {coins:l,v:w.v};}
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest(".wstar");if(!b)return;
  if(NOBODY||document.documentElement.classList.contains("oi-visitor"))
    return window.oiWalletLoad(function(){window.oiWallet.open();});
  if(!WL||WBUSY)return;var on=b.getAttribute("aria-pressed")!=="true",kept=WL;
  starIn(dict(WL,b.dataset.coin,on));WL=kept;starSave(b,on,false);});
function filled(){FILLED=true;if(window.oiToolRefresh)oiToolRefresh();if(window.oiVisitor)window.oiVisitor(false);unblur();if(window.oiRepaint)window.oiRepaint();toClosed();warm();originMarks();checkOpts();
  visit(false);done();setStop();stopEntry();noStop();}
//: A POSITION WITHOUT A STOP, ITS BANNER (UX-B1 10c, `ui.LIVE_JS`), for an account: read with the page, and each minute
function noStop(){if(FILLED&&!NOBODY&&window.oiNoStop)window.oiNoStop();}
//: « SET STOP » OF THE BANNER (UX-B1 10c, `ui.LIVE_JS`): the position's page opened on its stop's window, once
function setStop(){if(location.hash!=="#stop")return;try{history.replaceState(null,"",location.pathname+location.search);}catch(x){}
  var s=P.querySelector('.set[data-menu="stop"]');if(!s)return;
  //: ON A PHONE, IN ITS SHEET (framing 114-trade-alerts): the window opened below the screen
  var by=window.innerWidth<900&&PB&&!sheetOn();if(by){tsheet(true);SHEETBY=true;}s.click();if(by)sheetAfter();}
//: « MOVE STOP » OF THE +1R MESSAGE (`openinterests-reviews/111-raise-stop`, Vincent, 2026-12-23: « Ok »): `?stop=entry`
//: opens « Move stop »'s own window filled at the entry the page reads now — the link names no price —, once; its checks,
//: its Confirm and its relay call today's, nothing sent before it. The price back past the entry: the proposal in the
//: block, « Wrong side of the price », « Move stop » held (`offer`). No position nor order: « Position closed »; the stop at the
//: entry or better: « Stop already moved ». The block without « Move stop » (`mayDrag`): the page as it opens
//: « MOVE STOP » OF THE RISK MESSAGE (framing 114-trade-alerts, Vincent, 2026-12-24: « Oui »): `?stop=plan`, the same, at
//: the price where the size held now loses what was planned (`data-planned`); none noted, the page as it opens
function stopEntry(){var u=new URLSearchParams(location.search),how=u.get("stop");if(how!=="entry"&&how!=="plan")return;u.delete("stop");
  var q=u.toString();try{history.replaceState(history.state,"",location.pathname+(q?"?"+q:"")+location.hash);}catch(x){}
  if(P.dataset.kind!=="held")return P.matches(".sumr")?undefined:note("Position closed");
  var b=stopBtn(),short=P.dataset.dir==="short",m=markPx(),on=shownOn("stop"),
    to=+P.dataset.entry+(how==="plan"?(short?1:-1)*(+P.dataset.planned||NaN)/Math.abs(+P.dataset.size):0),
    v=+String(pxw(to)).replace(/[$,]/g,"");
  if(!b||!(v>0))return;if(window.innerWidth<900&&PB&&!sheetOn()){tsheet(true);SHEETBY=true;}
  if(short?+b.dataset.v<=v:+b.dataset.v>=v){SHEETBY=false;return note("Stop already moved");}
  if(m>0&&(short?m>=v:m<=v))return offer(v,on);propose("stop",v,on);sheetAfter();}
//: « SET STOP » ON A LINE OF THIS VERY ASSET (framing 74, lot 1: the banner's gesture on the position's line): the page
//: is not opened again — its stop's window opens here
window.addEventListener("hashchange",function(){if(FILLED&&!NOBODY)setStop();});
//: A VISITOR'S (401; plan A5 §6, mockup UX-B1 02): the chip « Connect », the ticket as it opens and its one step
//: « Connect to trade » — its gestures inert (`NOBODY`). ANOTHER ACCOUNT'S (403): no ticket; its own chip and menu, from
//: its part, its wallet listened to as well
function visitor(st){if(st===401&&window.oiVisitor)window.oiVisitor(true);
  if(FILLED&&!NOBODY)return location.reload();if(NOBODY)return;NOBODY=true;FILLED=true;
  var T=st===401&&document.getElementById("oivisit"),S=document.querySelector("[data-oi-chip]");if(T)swap(T.innerHTML);
  if(S&&T)S.replaceWith(frag('<button type="button" class="achip aconn" data-oi-connect>Connect</button>'));
  else if(S)fetch("/api/account/part",{cache:"no-store"}).then(function(r){return r.ok?r.json():{};}).then(function(p){
    if(!p.chip)return S.remove();S.replaceWith(frag(p.chip));window.oiWatchMenu();}).catch(function(){S.remove();});
  [].forEach.call(document.querySelectorAll((T?"":"#oiprep,.pbar,")+".adock,[data-use]"),function(e){e.remove();});
  if(!T)PB=null;
  [].forEach.call(document.querySelectorAll("nav.desk a,nav.tabs a"),function(a){if(a.textContent.trim()==="Portfolio")a.remove();});
  unblur();ideasIn();}
function again(){if(++TRIES<5)setTimeout(view,1500);}
if(VIEWING){view();setTimeout(function(){H0.removeAttribute("data-oi-part");},3000);}else visit(false);
window.addEventListener("pageshow",function(e){if(e.persisted&&FILLED&&!NOBODY)visit(true);});
if(K&&KB&&window.IntersectionObserver){
  KB.addEventListener("click",toBlock);
  //: ONLY WHEN ITS ACT IS POSSIBLE: a disabled bar over the page says nothing the panel does not; set up whatever the
  //: page opens on, so that a later act (a new preparation after a position) brings it back
  //: A PREPARATION'S ONLY: on a position the block's gestures are where the trader chose them
  IO=new IntersectionObserver(function(es){K.hidden=!!PB||!G||G.disabled||P.classList.contains("sumr")||es[0].isIntersecting||window.innerWidth>=900;});dock();}
document.addEventListener("keydown",function(e){if(e.key==="Escape"){close();if(sheetOn())tsheet(false);}});
pbar();
window.addEventListener("popstate",function(){if(sheetOn())tsheet(false,true);});
//: THE BROWSER TAB'S TITLE FOLLOWS THE HEADER'S PRICE (framing 88, C20, as Hyperliquid's « 659.41 | META (xyz) |
//: Hyperliquid »): « 659.41 | META (xyz) | Open Interests », the price as the header writes it, without « $ », each time
//: the stream changes it; no price read (its skeleton, « — »), « META (xyz) | Open Interests » (`tab_title`)
(function(){var D=document.querySelector(".dh[data-tab]");if(!D)return;
  function tabTitle(){var e=D.querySelector("[data-px]"),t=e&&!e.classList.contains("oi-sk")?e.textContent.trim().replace(/^\$/,""):"";
    var w=(/\d/.test(t)?t+" | ":"")+D.dataset.tab+" | Open Interests";if(document.title!==w)document.title=w;}
  tabTitle();if(window.MutationObserver)new MutationObserver(tabTitle).observe(D,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:["class"]});})();
})();""" + market_data.SCRIPT


#: THE PAGE'S FRAME, FRAMING 106, LOT 1 (Vincent, 2026-12-21, on the mock-ups of openinterests-reviews `106-asset-page`:
#: « j'adore, bravo. Je valide ! »; DIRECTION §1, §3.1, §4.1): Hyperliquid's page plan on the page's own palette. Last
#: in the page's style, over the served frame it replaces
FRAME_CSS = """
/* THE HEADER STRIP (DIRECTION §1.1): the pair and its chevron to the search, then the market's fields on one line */
.nmchev{display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;margin-left:4px;border-radius:6px;
 color:var(--oi-sub);text-decoration:none}.nmchev:hover{background:var(--oi-raise);color:var(--oi-text)}
.nmchev svg{width:12px;height:12px}
.kst .krg b.rng{display:flex;align-items:center;gap:8px;font-weight:500}
.kst .krg b.rng.oi-sk{min-width:180px}
.rbar{position:relative;display:block;width:84px;height:2px;border-radius:1px;background:var(--oi-chip)}
.rbar .rdot{position:absolute;top:-3px;left:50%;width:8px;height:8px;margin-left:-4px;border-radius:50%;background:var(--oi-text)}
.rng.oi-sk .rdot{display:none}
/* THE PHONE'S TABS (DIRECTION §1.2): Chart, Market data, Positions, a white underline on the one shown */
.dtabs3{display:flex;gap:24px;height:40px;padding:0 16px;border-bottom:1px solid var(--oi-line)}
.dtabs3 button{position:relative;padding:0;border:0;background:none;color:var(--oi-sub);cursor:pointer;
 font:500 var(--oi-fs-md) var(--oi-font)}
.dtabs3 button[aria-selected=true]{color:var(--oi-text)}
.dtabs3 button[aria-selected=true]::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:var(--oi-text)}
/* MARKET DATA (DIRECTION §4.1): the title and the period on one line, the reading line, then rows of 52 px — the name,
   the figure and its second one on the left; the curve and the status word on the right; hairlines, no box, no pill */
#oimd .mdin{padding:0}
#oimd .mdh{display:flex;align-items:center;gap:2px;height:40px;padding:0 12px;border-bottom:1px solid var(--oi-line)}
#oimd .mdh h2{flex:1;margin:0;font:600 var(--oi-fs-xs) var(--oi-font);color:var(--oi-text)}
#oimd .mdseg{display:flex;gap:2px;margin:0;padding:0;border-radius:0;background:none}
#oimd .mdseg button{min-height:24px;height:24px;padding:0 7px;border-radius:6px;font-weight:500;font-size:var(--oi-fs-xs);color:var(--oi-sub)}
#oimd .mdseg button[aria-selected="true"]{background:var(--oi-chip);color:var(--oi-text);font-weight:500}
#oimd .mdcb,#oimd .mdcb.pos,#oimd .mdcb.neg{margin:0;padding:10px 12px 9px;border-radius:0;background:none;color:var(--oi-text);
 border-bottom:1px solid var(--oi-line);font:500 var(--oi-fs-sm)/1.35 var(--oi-font)}
#oimd .mdc:not(.itile){display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-areas:"n s" "f w";align-items:center;
 column-gap:4px;row-gap:3px;min-height:52px;margin:0;padding:7px 12px;border:0;border-bottom:1px solid var(--oi-line);
 border-radius:0;background:none}
#oimd .mdc:not(.itile) .mdr,#oimd .mdc:not(.itile) .mdb{display:contents}
#oimd .mdc:not(.itile) .mdn{grid-area:n;display:flex;align-items:center;gap:2px;min-height:14px;font-size:var(--oi-fs-xs);color:var(--oi-sub)}
#oimd .mdn .oii{width:16px;height:16px;margin:0}#oimd .mdn .oii svg{width:12px;height:12px}
#oimd .mdc:not(.itile) .mdp{grid-area:w;justify-self:end;padding:0;border-radius:0;background:none;box-shadow:none;
 color:var(--oi-sub);font-size:var(--oi-fs-xs);font-weight:500}
/* Inter is wider than the former font: the figures a little tighter, never over the words beside (« Shorts pay ») */
#oimd .mdc:not(.itile) .mdf{grid-area:f;display:flex;align-items:baseline;gap:4px;min-width:0;white-space:nowrap;letter-spacing:-.02em}
.md .mdin .mdc .mdw{display:flex;align-items:baseline;gap:6px}
/* A ROW WHOSE CURVE IS REFUSED SAYS « Not available » ALONE (`oiP5TileNa`), above the flex just set */
.md .mdin .mdc.p5no .mdw{display:none}
#oimd .mdc:not(.itile) .mdf b{font-size:var(--oi-fs-md);font-weight:600;line-height:18px}
#oimd .mdc:not(.itile) .mdf em{margin:0;font-size:var(--oi-fs-xs);color:var(--oi-text)}
#oimd .mdc:not(.itile) .mdf b.na{font-size:var(--oi-fs-xs);font-weight:500;color:var(--oi-sub)}
#oimd .mdc:not(.itile) .mds{grid-area:s;justify-self:end;width:72px;height:22px}
#oimd .mdc.sel,#oimd .mdc[role=button]:hover{background:var(--oi-raise);border-color:var(--oi-line)}
/* POSITIONS, ORDERS, HISTORY UNDER THE CHART (DIRECTION §4.3): text tabs, a white underline, the served tables */
@media (min-width:900px){
 .tri .v6 .dpos .btabs{gap:20px;height:36px;padding:0 12px;margin:0;border-bottom:1px solid var(--oi-line);background:var(--oi-bg)}
 .tri .v6 .dpos .btabs button{padding:0;font-size:var(--oi-fs-xs);border-bottom:0;position:relative}
 .tri .v6 .dpos .btabs button.on{border-bottom:0}
 .tri .v6 .dpos .btabs button.on::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:var(--oi-text)}
 .tri .v6 .dpos .btabs .tc{padding:0;background:none;color:var(--oi-sub);font-size:var(--oi-fs-xs)}
 .tri .v6 .dpos .bpanel{padding:0 12px}
 .tri .v6 .dpos .bpanel:empty::before{padding:10px 0;color:var(--oi-sub);font-size:var(--oi-fs-xs)}
}
/* THE TICKET, RESTYLED ONLY (DIRECTION §4.2; its rows, words and semantics lot 6's): Long and Short two segments, the
   chosen one in its colour at 16 %; the order's kind as text tabs with a white underline; the button 44 px, radius 8 */
.tri .v6 .lsx{gap:4px;margin:0 0 6px;padding:3px;border:0;border-radius:8px;background:var(--oi-raise)}
.tri .v6 .lsx button{min-height:30px;border-radius:6px;font-weight:500}
.tri .v6 .lsx button.l{background:rgba(61,214,140,.16);color:var(--oi-up)}
.tri .v6 .lsx button.s{background:rgba(240,97,109,.16);color:var(--oi-down)}
.tri .v6 .tb .side{gap:20px;margin:0 0 6px;border-bottom:1px solid var(--oi-line)}
.tri .v6 .tb .side button,.tri .v6 .tb .side.sh button{position:relative;flex:none;min-height:36px;padding:0;border:0;border-radius:0;
 background:none;color:var(--oi-sub);font-weight:500}
.tri .v6 .tb .side button[aria-pressed=true],.tri .v6 .tb .side.sh button[aria-pressed=true]{background:none;color:var(--oi-text);font-weight:500}
.tri .v6 .tb .side button[aria-pressed=true]::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:var(--oi-text)}
.tri .v6 .bact .decide .go{min-height:44px;border-radius:8px;color:var(--oi-bg)}
/* THE LIVE EVENT'S CARD ABOVE LONG / SHORT (spotting story 7.3; validated `asset-event`, restyled in 106's rows): its line
   and its time on one row, the button under it in the side's colour; ended, its place kept at the button's height after
   a press (`spot-ended-at-press`) */
.tri .v6 .spc{margin:0 0 12px;padding:12px 14px 14px;border:1px solid var(--oi-line);border-radius:12px}
.tri .v6 .spc .spr{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:24px}
.tri .v6 .spc .spw{display:flex;align-items:center;gap:8px;min-width:0}
.tri .v6 .spc .spw .logo{width:22px;height:22px;border-radius:50%}
.tri .v6 .spc .spn{color:var(--oi-text);font-size:var(--oi-fs-md);font-weight:600}
.tri .v6 .spc .spl{margin:8px 0 0;color:var(--oi-text);font-size:var(--oi-fs-md);font-weight:400}
.tri .v6 .spc .spt{flex:none;color:var(--oi-sub);font-size:var(--oi-fs-xs);font-variant-numeric:tabular-nums}
.tri .v6 .spc .spb{display:block;box-sizing:border-box;width:100%;height:38px;margin:12px 0 0;border-radius:8px;
 font:600 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.tri .v6 .spc .spb[hidden]{display:none}
.tri .v6 .spc .spb.l{background:rgba(61,214,140,.12);border:1px solid rgba(61,214,140,.55);color:var(--oi-up)}
.tri .v6 .spc .spb.s{background:rgba(240,97,109,.12);border:1px solid rgba(240,97,109,.55);color:var(--oi-down)}
.tri .v6 .spc .spb:disabled{opacity:.6;cursor:default}
.tri .v6 .spc .spb.gap{visibility:hidden;border:0}
.tri .v6 [data-row="target"] .oii{margin-left:6px}
/* THE PLAN ON A COMPUTER (DIRECTION §1.1): the header over the chart, the tabs under it, the ticket's column the whole
   height on the right; from 1 180 px Market data between the chart and the ticket — under it, its tab under the chart */
@media (min-width:900px){
 .tri .v6{padding:0}
 .tri .v6 .dgrid{grid-template-columns:minmax(0,1fr) 304px;grid-template-areas:"head side" "chart side" "pos side";column-gap:0;row-gap:0}
 .tri .v6 .dtop{grid-area:head;min-width:0;padding:0 12px;border-bottom:1px solid var(--oi-line)}
 .tri .v6 .dchart{grid-area:chart;min-width:0;padding:0}
 .tri .v6 .dpos{grid-area:pos;min-width:0;padding:0;border-top:1px solid var(--oi-line)}
 .tri .v6 .dright{grid-area:side;display:block;align-self:stretch;min-width:0;border-left:1px solid var(--oi-line)}
 .tri .v6 .dside{padding:12px 16px}
 .dtabs3{display:none}
 .tri .dh.pf,.tri .dh.pf.kopen{padding:0;border-bottom:0}
 .tri .dh.pf .hrow{flex-wrap:nowrap;align-items:center;gap:8px;--hg:8px;min-height:52px}
 .tri .dh.pf .hrow .logo{width:22px;height:22px}
 .tri .dh.pf .name{font-size:var(--oi-fs-md);font-weight:600;gap:0}
 .tri .dh.pf .nm{flex:none;margin-right:12px}
 .tri .dh.pf .kst{display:flex;flex-wrap:wrap;flex:1;min-width:0;gap:4px 28px;align-items:center;margin:0}
 .tri .dh.pf .kst>div{display:flex;flex-direction:column;gap:3px}
 .tri .dh.pf .kst>div.kmk{gap:0;margin-right:-6px}
 .tri .dh.pf .kst em{font-size:var(--oi-fs-xs);color:var(--oi-sub)}
 .tri .dh.pf .kst b{font-size:var(--oi-fs-xs);font-weight:500}
 .tri .dh.pf .kst b.big{font-size:var(--oi-fs-xl);font-weight:600;line-height:26px}
 .tri .dh.pf .kst .chg,.tri .dh.pf .kst .chg.neg,.tri .dh.pf .kst .chg.zero{margin:0;padding:0;background:none;font-size:var(--oi-fs-xs);font-weight:500}
 .tri .dh.pf .kst .chg.zero{color:var(--oi-sub)}
 .tri .chartcard{border-bottom:0}
}
@media (min-width:1180px){
 .page.tri{display:block}
 .tri .v6 .dgrid{grid-template-columns:minmax(0,1fr) 256px 304px;grid-template-areas:"head head side" "chart md side" "pos pos side"}
 .tri .v6 #oimd{grid-area:md;display:block;position:static;top:auto;max-height:none;min-height:0;overflow:auto;border-right:0;
  border-left:1px solid var(--oi-line)}
 body:has(.page.tri) .oitoast{left:calc((100vw - 304px) / 2)}
}
/* THE FIXED FRAME (Vincent, 2026-12-22, on the live mock-up `106-asset-page/mockup/fit.html`: « oui je valdie »): nothing
   scrolls in the chart, its curves share its height (`chart_indicators.oiP5Hp`); Positions, Orders and History one line of
   36 px at the window's foot, always in view, the one pressed opened over the chart's foot (`.open`, `dock` in SCRIPT) */
@media (min-width:900px) and (min-height:600px){
 .tri .v6 .dgrid{grid-template-rows:auto minmax(0,1fr) 36px}
 .tri .dh.pf{margin-top:0}.tri .v6 .dchart .chartcard{margin-top:0}
 .tri .v6 #oimd::after{content:"";position:sticky;bottom:0;display:block;height:20px;pointer-events:none;background:linear-gradient(transparent,var(--oi-bg))}
 .tri .tvb{height:40px;padding:0}.tri .tvb .tfbar{padding:0 0 0 5px;align-items:center}.tri .tvb .tfbar button,.tri .tvb .indb{height:28px;min-height:0}
 .tri .v6 .dpos{position:relative;z-index:8;min-height:0;background:var(--oi-bg)}
 .tri .v6 .dpos .btabs{position:static;height:35px;border-bottom:0}
 .tri .v6 .dpos .bpanel{position:absolute;left:0;right:0;bottom:35px;max-height:148px;overflow:auto;background:var(--oi-panel);
  border-top:1px solid var(--oi-line2);border-bottom:1px solid var(--oi-line);box-shadow:0 -12px 28px rgba(0,0,0,.45)}
 .tri .v6 .dpos .bpanel[data-panel="Market data"]{max-height:min(420px,60vh)}
 .tri .v6 .dpos:not(.open) .bpanel{display:none}
 .tri .v6 .dpos .bpanel thead th{position:sticky;top:0;background:var(--oi-panel)}
 .tri .v6 .dpos .bpanel:empty::before{padding:12px 0}
 .tri .v6 .dpos:not(.open) .btabs button.on{color:var(--oi-sub)}
 .tri .v6 .dpos:not(.open) .btabs button.on::after{display:none}
 .tri .v6 .dpos .btabs .bfold{display:inline-flex;align-items:center;margin-left:auto}
 .tri .v6 .dright{overflow:auto}
}
@media (min-width:900px) and (max-height:599px){
 .tri .dh.pf .hrow{min-height:44px}
}
.btabs .bfold{display:none}.bfold svg{width:12px;height:12px;fill:none;stroke:currentColor;stroke-width:2;transform:rotate(180deg)}
.dpos.open .bfold svg{transform:none}.btabs .bpnl{margin-left:6px;font-size:var(--oi-fs-xs)}.btabs .bpnl.pos{color:var(--oi-up)}
.btabs .bpnl.neg{color:var(--oi-down)}@media (max-width:899px){.btabs .bpnl{display:none}}
/* THE PHONE (DIRECTION §1.2): the header, the three tabs, the part shown, then the ticket as before */
@media (max-width:899px){
 .tri .v6 .dtop{display:contents}
 .tri .v6 .dgrid[data-pt=chart] #oimd,.tri .v6 .dgrid[data-pt=chart] .dpos,
 .tri .v6 .dgrid[data-pt=md] .dchart,.tri .v6 .dgrid[data-pt=md] .dpos,
 .tri .v6 .dgrid[data-pt=pos] .dchart,.tri .v6 .dgrid[data-pt=pos] #oimd{display:none}
 .tri .v6 .dgrid[data-pt=md] #oimd{display:block}
 .tri .v6 .dgrid[data-pt=pos] .dpos.oi-view{display:block}
 .btabs .mdt{display:none}
 #oimd .mdh h2{display:none}
 #oimd .mdh{height:48px;padding:0 16px}
 #oimd .mdseg button{height:32px;padding:0 10px;font-size:var(--oi-fs-md)}
 #oimd .mdcb{padding:12px 16px;font-size:var(--oi-fs-md)}
 #oimd .mdc:not(.itile){min-height:48px;padding:8px 16px}
 #oimd .mdc:not(.itile) .mdn{font-size:var(--oi-fs-sm)}
 #oimd .mdc:not(.itile) .mdp{font-size:var(--oi-fs-md)}
 #oimd .mdc:not(.itile) .mdf b{font-size:var(--oi-fs-lg);line-height:22px}
 #oimd .mdc:not(.itile) .mdf em{font-size:var(--oi-fs-md)}
 .tri .v6 .dpos .btabs{margin-top:0}
 .nmchev{display:none}
 .tri .v6 .dpos .bpanel:empty::before{content:attr(data-empty);display:block;padding:12px 16px;color:var(--oi-sub);font-size:var(--oi-fs-md)}
}
.tri .btabs button.on{border-bottom-color:var(--oi-text)}
/* FRAMING 106, LOT 6: THE TICKET'S COLUMN AS THE MOCK-UP DRAWS IT (`ticket-review-1280`, `position-open-1280`,
   `order-resting-1280`; BUILD-NOTES « Lots, round 3 corrections »). The ticket first, then the idea, then the account's
   foot at the column's end */
.tri .v6 .dside{display:flex;flex-direction:column}
.tri .v6 .dside>*{order:1}.tri .v6 .dside>.ideas{order:2;margin:12px 0 0}.tri .v6 .dside>.tfoot{order:3}
@media (min-width:900px) and (min-height:600px){.tri .v6 .dside{min-height:100%}.tri .v6 .dside>.tfoot{margin-top:auto}}
.tfoot{margin-top:12px;padding:10px 0 2px;border-top:1px solid var(--oi-line)}
.tfoot .acc{display:flex;align-items:center;justify-content:space-between;height:26px;font-size:var(--oi-fs-xs)}
.tfoot .acc span{color:var(--oi-sub)}.tfoot .acc b{font-weight:500;color:var(--oi-text);font-variant-numeric:tabular-nums}
/* THE FIGURES GROUP: RR, Funding, Liq. price, Margin, Fees — compact rows, no hairline, label colour; « N/A » muted */
.tb .hr.g{min-height:26px;padding:0;border-bottom:0;font-size:var(--oi-fs-xs)}
.tb .hr.g>span{color:var(--oi-sub)}.tb .hr.g>b{font-weight:500}
.tb .hr.g:first-of-type{margin-top:6px}
.tb .hr:has(+.hr.g){border-bottom-color:var(--oi-line)}
.tb .hr .dash{color:var(--oi-sub);font-weight:500}
/* THE GAUGE OVER THE LARGEST SIZE: its figure in `down`, the knob held at the end */
.tb.prep .sgz.over .sgp b{color:var(--oi-down)}
/* PLACE ORDER NOT READY: Hyperliquid's neutral pill, green only once the order is ready */
.tri .v6 .bact .decide .go:disabled{background:var(--oi-chip);border-color:var(--oi-chip);color:var(--oi-sub);opacity:1}
/* THE POSITION'S AND THE ORDER'S BLOCK: its head (the pair, the side in its colour, the leverage), its P&L larger */
.tb.sumr .phd{display:flex;align-items:center;gap:8px;min-height:44px;margin:0 0 4px;border-bottom:1px solid var(--oi-line);
 font-size:var(--oi-fs-sm)}
.tb.sumr .phd .logo{width:18px;height:18px;flex:none}
.tb.sumr .phd .phn{font-weight:600}
.tb.sumr .phd .sumh{flex:1;padding:0;font-size:var(--oi-fs-sm);font-weight:500}
.tb.sumr .phd .sumh em{font-style:normal}.tb.sumr .phd .sumh em.pos{color:var(--oi-up)}.tb.sumr .phd .sumh em.neg{color:var(--oi-down)}
.tb.sumr .phd .sumh i{font-size:0}.tb.sumr .phd .sumh span{margin-left:6px;color:var(--oi-sub)}
.tb.sumr .phd .phr{color:var(--oi-sub);font-size:var(--oi-fs-xs)}
.tb.sumr .hr.big{min-height:52px}.tb.sumr .hr.big>b{font-size:var(--oi-fs-lg);font-weight:600}
.tb .hr i.gap{display:inline-block;width:12px}
.tb .hr>b.neg{color:var(--oi-down)}
/* THE TICKET'S ROWS WITHOUT HAIRLINES UNTIL THE FIGURES GROUP, THE SIZE'S BOX KEEPING ITS BOTTOM EDGE (Vincent,
   2026-12-22: « il y a un bug au niveau du champs Size non ? »); THE LEVERAGE PLAIN TEXT AND ITS CHEVRON; THE SIZE'S BOX
   AND THE PRICES' PILLS RADIUS 8 AND 6; THE GAUGE'S FIGURE TIGHT, « 23% » */
.tri .v6 .tb.prep:not(.sumr) .hr:not(.szr){border-bottom:0}
.tri .v6 .tb.prep:not(.sumr) .hr:not(.g):has(+.hr.g){border-bottom:1px solid var(--oi-line);padding-bottom:10px}
.tri .v6 .tb.prep [data-row="lev"] .eb{border:0;background:none;padding:0 2px 0 0;min-height:0;font-weight:500}
.tri .v6 .tb.prep .hr.szr{border-radius:8px;padding:4px 6px 4px 12px;background:none}
.tri .v6 .tb.prep .eb{border-radius:6px}
.tri .v6 .tb.prep .sgp{justify-content:flex-end;gap:0;min-width:64px}
/* THE BLOCK'S GESTURES (`position-open-1280`): Reduce an outlined button, Close position a neutral pill */
.tri .v6 .sumr .acts{flex-direction:row;gap:8px;margin:14px 0 0;border:0;border-radius:0;overflow:visible}
.tri .v6 .sumr .act{flex:1;justify-content:center;min-height:40px;border:1px solid var(--oi-line2);border-radius:8px;
 font-size:var(--oi-fs-sm)}
.tri .v6 .sumr .act:last-child{border-bottom:1px solid var(--oi-line2)}.tri .v6 .sumr .act i{display:none}
.tri .v6 .sumr .row2{margin-top:8px}
.tri .v6 .sumr .row2 button{min-height:44px;border-radius:8px;font-size:var(--oi-fs-md)}
.tri .v6 .sumr .row2 button.cl{background:var(--oi-chip);border-color:var(--oi-chip);color:var(--oi-text)}
/* THE PHONE'S BAR AND SHEET (build rule 13; `default-400`, `ticket-sheet-400`, `position-sheet-400`) */
.pbar{position:fixed;left:0;right:0;bottom:calc(63px + env(safe-area-inset-bottom));z-index:3;display:flex;gap:8px;
 padding:10px 16px;background:var(--oi-bg);border-top:1px solid var(--oi-line)}
.pbar button{flex:1;min-height:44px;border:0;border-radius:var(--oi-r-md);font:600 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.pbar .l{background:var(--oi-up);color:var(--oi-bg)}.pbar .s{background:var(--oi-down);color:var(--oi-bg)}
.pbar .n{background:var(--oi-chip);color:var(--oi-text)}
@media (max-width:899px){body:has(.pbar:not([hidden])){padding-bottom:calc(143px + env(safe-area-inset-bottom))}}
@media (min-width:900px){.pbar{display:none!important}.phandle,.pscrim{display:none!important}}
.phandle{display:none}
@media (max-width:899px){
 html.oisheet{overflow:hidden}
 /* OUT OF THE SHEET, THE FOOT ON THE PAGE'S GUTTER */
 html:not(.oisheet) .tfoot{padding-left:16px;padding-right:16px}
 .oisheet .tri .v6 .dright{display:block;position:fixed;left:0;right:0;bottom:0;z-index:45;max-height:88vh;overflow:auto;
  background:var(--oi-panel);border-top:1px solid var(--oi-line2);border-radius:var(--oi-r-xl) var(--oi-r-xl) 0 0;box-shadow:var(--oi-shadow);
  padding-bottom:env(safe-area-inset-bottom)}
 .oisheet .tri .v6 .dright .dside{display:flex!important;padding:0 16px 16px}
 .oisheet .tri .v6 .dright .phandle{display:block;width:100%;height:20px;margin:0;padding:8px 0;border:0;background:none;cursor:pointer}
 .oisheet .tri .v6 .dright .phandle::before{content:"";display:block;width:36px;height:4px;margin:0 auto;border-radius:2px;background:var(--oi-line2)}
 .oisheet .pbar{display:none}
 .oisheet .tri .v6 .dright .tb.prep{border:0;background:none;padding:0;margin:0}
 /* THE PHONE'S TICKET WITHOUT MARGIN AND FEES (`ticket-sheet-400`) */
 .tri .v6 .tb.prep [data-row="margin"],.tri .v6 .tb.prep [data-row="fees"]{display:none}
 .pscrim{position:fixed;inset:0;z-index:44;background:var(--oi-scrim)}
 /* A DOUBLE TAP NEVER PRESSES THE SHEET (review of c66b352d, finding 1): no pointer for 400 ms after it opens */
 .oisheet .tri .v6 .dright.pguard{pointer-events:none}
 /* THE LEVERAGE AND RISK SHEETS ABOVE THE TICKET'S SHEET (review of c66b352d, finding 3; `columns.POP_CSS` 40, 39) */
 .oisheet .cpop{z-index:47}.oisheet .cscrim{z-index:46}
}
/* UNDER 760 PX OF HEIGHT, THE STICKY TOP BAR IS COUNTED WHEN THE PRICE WINDOW SCROLLS ITSELF INTO VIEW (BUILD-NOTES,
   « Known limits », #1817) */
@media (max-height:599px){html:has(.page.tri){scroll-padding-top:calc(var(--oi-nav) + 16px)}}
"""


#: THE DATA TAB'S EXPANDABLE ROWS AND LABEL / VALUE ROWS (`.dq`, `.dm`, `.mr`, `.strip`), as served: reused as they are
#: by the Home's Market Outlook (lot H1, D7: « les lignes dépliables et les lignes libellé / valeur de l'onglet Data »)
#: FRAMING 106, LOT 2: THE CHART'S BAR, ITS MENUS AND ITS BOTTOM BAR AS THE MOCK-UP DRAWS THEM (shots `timeframes-1280`,
#: `charttype-1280`, `heikin-1280`, `default-400`), the page's palette (DIRECTION §3)
BAR_CSS = """
.tri .tvb{gap:2px;padding:6px 0;border-bottom:1px solid var(--oi-line)}
.tri .tvb .tfbar button,.tri .tvb .tvc,.tri .tvb .ctb,.tri .tvb .indb,.cbb button{height:28px;min-width:28px;padding:0 7px;border:0;
 border-radius:6px;background:none;color:var(--oi-sub);font:500 var(--oi-fs-xs) var(--oi-font);cursor:pointer;
 display:inline-flex;align-items:center;justify-content:center;gap:6px}
.tri .tvb .tfbar button.on,.tri .tvb .ctb[aria-pressed="true"]{background:var(--oi-chip);color:var(--oi-text);font-weight:500}
@media(hover:hover){.tri .tvb .tfbar button:hover,.tri .tvb .tvc:hover,.tri .tvb .ctb:hover,.tri .tvb .indb:hover,.cbb button:hover{
 background:var(--oi-raise);color:var(--oi-text)}}
.tri .tvb .indb{color:var(--oi-text);padding:0 8px}.tri .tvb .indb svg,.tri .tvb .ctb .cti{width:18px;height:18px;stroke-width:1.5}
.tri .tvb .tvpen{display:none}.tri .tvb .tvc{width:auto}.tri .tvb .tvc svg{width:14px;height:14px}.tri .tvb .tvcur{display:none}.tvgrow{flex:1}
.tri .tvb .tvs,.cbb .tvs{width:1px;height:16px;margin:0 6px;background:var(--oi-line2)}
.cpop[data-of=oitfl]{width:248px;padding:8px 8px 10px}
.cpop .tfm .tvg{padding:6px 4px;text-transform:none;letter-spacing:0;font-size:var(--oi-fs-xs);color:var(--oi-sub)}
.cpop .tfgr{display:grid;grid-template-columns:repeat(4,1fr);gap:4px}
.cpop .tfc{position:relative;height:28px;border:1px solid var(--oi-line2);border-radius:6px;background:none;color:var(--oi-text);
 font:inherit;font-size:var(--oi-fs-xs);cursor:pointer}
.cpop .tfc.on{background:var(--oi-text);border-color:var(--oi-text);color:var(--oi-bg)}
.cpop .tfst{position:absolute;right:2px;top:1px;width:12px;height:12px;display:none;color:var(--oi-sub)}
.cpop .tfst svg{display:block;width:12px;height:12px;fill:none;stroke:currentColor;stroke-width:1.5}
.cpop .tfc.fav .tfst{display:block;color:var(--oi-text)}.cpop .tfc.fav .tfst svg{fill:currentColor}
.cpop .tfc.on .tfst{color:var(--oi-bg)}
@media(hover:hover){.cpop .tfc:not(.on):hover{background:var(--oi-raise)}.cpop .tfc:hover .tfst{display:block}}
.cpop[data-of=oictl]{width:200px;padding:4px 0}
.cpop[data-of=oictl] .mrow{min-height:32px;border-radius:0;padding:0 12px;font-size:var(--oi-fs-xs)}
.cpop[data-of=oictl] .mrow .cti{color:var(--oi-sub);margin-right:10px}.cpop[data-of=oictl] .ctsep{margin:4px 0;border-color:var(--oi-line2)}
/* THE DRAWING BAR (lot 5, `drawing-1280`): 40 px at the chart's left, the chart in the rest; a short chart scrolls it */
.cmid{display:flex}.cmid>.chartbox{flex:1;min-width:0}
.dbar{display:flex;flex-direction:column;align-items:center;gap:2px;flex:none;box-sizing:border-box;width:40px;min-height:0;padding-top:6px;overflow-y:auto;
 scrollbar-width:none;border-right:1px solid var(--oi-line)}
.dbar button{position:relative;flex:none;width:32px;height:32px;padding:6px;border:0;border-radius:6px;background:none;color:var(--oi-sub);cursor:pointer}
.dbar svg{display:block;width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.dbar [aria-pressed="true"]{background:var(--oi-chip);color:var(--oi-text)}@media(hover:hover){.dbar button:not([aria-pressed="true"]):hover{background:var(--oi-raise);color:var(--oi-text)}}
.dbar i{position:absolute;right:0;bottom:0;width:12px;height:12px}.dbar i::after{content:"";position:absolute;right:2px;bottom:2px;border-left:4px solid transparent;border-bottom:4px solid var(--oi-dim)}
.dbar hr{flex:none;width:24px;height:1px;margin:4px 0;border:0;background:var(--oi-line2)}
.nS .olgn,.nO .olc,.nC .olx,.nV [data-lk=vol],.nI .oli,.nL .olv{display:none!important}
.cbb{display:flex;align-items:center;gap:2px;height:32px;padding:0 8px 0 44px;border-top:1px solid var(--oi-line)}
.cbb button{height:24px;min-width:0;padding:0 6px}.cbb [aria-pressed="true"]{color:var(--oi-text)}
.cbb .ctb .cti{width:16px;height:16px;margin:0}.cbb .cbclk{color:var(--oi-sub);font-size:var(--oi-fs-xs);font-variant-numeric:tabular-nums;padding:0 6px}
.cpop[data-of=oirng]{padding:12px}.cpop .rgf{display:flex;flex-direction:column;gap:10px;font-size:var(--oi-fs-xs);color:var(--oi-sub)}
.cpop .rgf label{display:flex;align-items:center;justify-content:space-between;gap:12px}
.cpop .rgf input{height:30px;padding:0 8px;border:1px solid var(--oi-line2);border-radius:6px;background:var(--oi-bg);color:var(--oi-text);font:inherit;color-scheme:dark}
.cpop .rgok{height:30px;border:0;border-radius:6px;background:var(--oi-text);color:var(--oi-bg);font:inherit;font-weight:600;cursor:pointer}
.ohlc .oha{color:var(--oi-sub)}
.chartbox .cab{display:none}
/* THE LIBRARY'S ATTRIBUTION (its licence): Hyperliquid's small dark round badge, always shown */
.tri .chartbox a#tv-attr-logo{--fill:var(--oi-soft);--stroke:var(--oi-panel);width:28px;height:28px;left:8px;bottom:8px;border-radius:50%;
 background:var(--oi-panel);border:1px solid var(--oi-line2);display:flex;align-items:center;justify-content:center;opacity:.9}
.tri .chartbox a#tv-attr-logo svg{flex:none;width:35px;height:19px;transform:scale(.5)}
/* FULLSCREEN: the browser's own, or a fixed overlay on an iPhone (build rule 12) */
.tri .chartcard:fullscreen,.tri .chartcard.oifull{position:fixed;inset:0;z-index:1000;display:flex;flex-direction:column;
 background:var(--oi-bg);padding:0 8px}
.tri .chartcard:fullscreen .cmid,.tri .chartcard.oifull .cmid,.tri .chartcard:fullscreen .chartbox,.tri .chartcard.oifull .chartbox{flex:1;height:auto;min-height:0}
html.oifull-on,html.oifull-on body{overflow:hidden}
/* THE MENUS OVER THE OVERLAY (review of #1818: the interval menu, a phone's only way to change it, opened under it) */
html.oifull-on .cscrim{z-index:1001}html.oifull-on .cpop{z-index:1002}
.tri .chartcard.oifull .cbb,.tri .chartcard:fullscreen .cbb{display:flex}
@media (max-width:899px){
 .tri .tvb .tfbar{display:none}.tri .tvb .tvcur{display:inline}
 .tri .tvb .tfdd{background:var(--oi-chip);color:var(--oi-text);font-size:var(--oi-fs-md);padding:0 10px;height:32px}
 .tri .tvb .indb{font-size:var(--oi-fs-md)}
 .cbb,.dbar,.tri .tvb [data-shot],.tri .tvb [data-cset]{display:none}.tri .tvb .tvpen,.tri .oifull .tvb [data-shot],.tri .oifull .tvb [data-cset],.tri .chartcard:fullscreen .tvb [data-shot],.tri .chartcard:fullscreen .tvb [data-cset]{display:inline-flex}
 .chartbox .cab{display:flex;position:absolute;z-index:5;right:6px;bottom:34px;gap:4px}
 .chartbox .cab button{width:22px;height:20px;border:0;border-radius:4px;background:var(--oi-raise);color:var(--oi-sub);
  font:500 var(--oi-fs-xs) var(--oi-font);padding:0}
 .chartbox .cab [aria-pressed="true"]{background:var(--oi-chip);color:var(--oi-text)}
}
"""
DATA_ROWS_CSS = """.dq{border-bottom:1px solid var(--oi-line)}
.dq>summary{list-style:none;display:grid;grid-template-columns:minmax(0,1fr) 16px;grid-template-areas:"q c" "s c";gap:3px 10px;
 align-items:center;padding:12px 2px;cursor:pointer;-webkit-tap-highlight-color:transparent}
.dq>summary::-webkit-details-marker{display:none}
.dq .q{grid-area:q;display:flex;align-items:center;gap:2px;min-height:20px;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.dq .s{grid-area:s;min-width:0;color:var(--oi-sub);font-size:var(--oi-fs-md);line-height:1.4}
.dq .s.hot{color:var(--oi-text);font-weight:600}.dq .s.na{color:var(--oi-dim)}
.dq .s .l2{display:block;margin-top:2px;color:var(--oi-sub);font-weight:400;font-size:var(--oi-fs-sm)}
.dq .dqc{grid-area:c;color:var(--oi-dim);transition:transform .15s}.dq[open] .dqc{transform:rotate(180deg);color:var(--oi-soft)}
@container (min-width:480px){.dq>summary{grid-template-columns:172px minmax(0,1fr) 16px;grid-template-areas:"q s c";gap:12px;align-items:first baseline}
 .dq .q{font-size:var(--oi-fs-md);white-space:nowrap}.dq .dqc{align-self:center}}
/* ITS DETAIL: the measures and their values, then one discreet source line */
.dm{padding:0 2px 12px}
.mr{display:flex;justify-content:space-between;align-items:baseline;gap:16px;padding:6px 0;font-size:var(--oi-fs-sm)}
.mr .mn{color:var(--oi-sub);white-space:nowrap}
.mr .mv{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:flex-end;gap:2px 10px;text-align:right}
.mr .mv i{font-style:normal;color:var(--oi-sub)}.mr .mv b{color:var(--oi-text);font-weight:600;white-space:nowrap}
.mr .mv .na{color:var(--oi-dim)}.mr .mv b.pos{color:var(--oi-up)}.mr .mv b.neg{color:var(--oi-down)}
.mr .mv b.abs{color:var(--oi-dim);font-weight:400}
.mr .strip{display:inline-flex;flex-wrap:wrap;justify-content:flex-end;gap:4px 14px}.mr .strip span{white-space:nowrap}
.mr .strip em{font-style:normal;color:var(--oi-dim);font-weight:400;margin-right:5px}
.msrc{padding-top:6px;color:var(--oi-dim);font-size:var(--oi-fs-xs)}
@container (min-width:480px){.dm{padding-left:186px}}
"""


CSS = """
/* A SESSION CLOSING (`wallet.py`, html.oi-closed): the page's own windows hidden with it — never a figure of the account
   left visible, nor a press left within reach (Codex adversarial review of 8128e40f) */
html.oi-closed body>.wz,html.oi-closed body>.pm,html.oi-closed body>.psheet:not(.oiconn){visibility:hidden}
/* THE PERMANENT TRADE BLOCK (§0septies.3, §0octies): a value changed — after a press refused, or a gesture chosen — in
   amber, the former struck before it (on a phone, the new value alone); the exchange's marks; the way back */
.tb .hr.chg>b{color:#F0C541}.tb .hr.chg>b s{color:var(--oi-sub);font-weight:400;margin-right:8px}
.tb .hr.chg .eb{border-color:#F0C541;color:#F0C541}.tb .hr.chg .eb s{color:var(--oi-sub);font-weight:400;margin-right:6px}
@media (max-width:600px){.tb .hr.chg>b s,.tb .hr.chg .eb s{display:none}}
.tb .hr>b>em{font-style:normal;font-weight:400;color:var(--oi-sub);margin-left:8px}.tb .hr>b>em.ok{color:var(--oi-up)}
.tb .hr>b>em.amb{color:#F0C541}
.tb .row2 .back{display:block;width:100%;min-height:40px;margin-top:8px;border:0;background:none;color:var(--oi-sub);
  font:500 var(--oi-fs-md) var(--oi-font);cursor:pointer}
/* A STOP PROPOSED BY A DRAG (framing 106, lot 6b, `position-stop-1280`): the former figure struck in the label's colour,
   the new one in its own; « Keep $10.000 » in the text's colour */
.tb.oiof .hr>b>s{color:var(--oi-sub);font-weight:400}.tb.oiof .hr>b:not(.hwb)>s{margin-right:8px}.tb.oiof .hr b.hwb s em.hat{color:var(--oi-sub);margin:0}
.tb.oiof [data-row="stop"] b.hwb{gap:4px 5px}.tb.oiof [data-row="stop"]{gap:8px}
.tb.oiof [data-row="stop"] .hat{white-space:nowrap}
.tb.oiof .row2.oiofr .go{border:0;background:var(--oi-up);color:var(--oi-bg)}
.tb.oiof .row2.oiofr .go:disabled{opacity:.5;cursor:default}
.tb.oiof .row2.oiofr .back{border:0;min-height:40px;font-weight:500;font-size:var(--oi-fs-md);color:var(--oi-text)}
.tb.oiof .row2 .why{margin-bottom:8px;color:var(--oi-down)}
.adock .go.nav{background:#1A1A1E;color:var(--oi-text);border:1px solid #3A3A42}
.page.tri{max-width:none}
.lp{display:none}
.dh.pf{border-bottom:1px solid var(--oi-line);padding:10px 0 14px;margin-bottom:0}.dh.pf .hrow{display:flex;align-items:center;flex-wrap:wrap;gap:10px;--hg:10px}
/* THE WATCHLIST'S STAR (framing 90, lot 2): outlined grey, filled once starred */
.wstar{flex:none;display:grid;place-items:center;width:28px;height:28px;margin:0 calc(4px - var(--hg)) 0 -4px;padding:0;border:0;
 background:none;cursor:pointer}
.wstar svg{width:20px;height:20px;fill:none;stroke:var(--oi-sub);stroke-width:1.6;stroke-linejoin:round}
/* THE STAR 10 PX FROM THE LOGO, WHATEVER THE ROW'S GAP (Vincent, 2026-12-09: « l'étoile, là, à côté du sigle. C'est
   trop moche »: on a short desktop the row's 10 px less the logo's 15 px put it against the logo): its margin the row's
   gap `--hg` taken back */
.wstar:hover svg{stroke:var(--oi-text)}.wstar[aria-pressed="true"] svg{fill:var(--oi-text);stroke:var(--oi-text)}
.kst em{white-space:nowrap}
.sigl{color:var(--oi-sub);font-size:var(--oi-fs-md);padding:8px 0 0}
.tri .tfbar button{min-width:0;min-height:34px;padding:0 10px;border:0;background:none;color:var(--oi-sub);text-transform:lowercase;font-weight:500}
.tri .tfbar button.on{background:none;color:var(--oi-up);font-weight:600}
.tri .chartcard{border:0;background:none;padding:0}
.tri .chartbox{position:relative}
#oichart.oigrab,#oichart.oigrab *{cursor:ns-resize!important}
#oiprep.flash{box-shadow:0 0 0 2px var(--oi-up);transition:box-shadow .3s}#oiprep.sh.flash{box-shadow:0 0 0 2px var(--oi-down)}
#oiprep.sh .bact .decide .go:not(:disabled){background:var(--oi-down);border-color:var(--oi-down);color:#2A0710}
#oiprep.sh .bact .decide .go:not(:disabled):hover{background:#FC8C9C}
@media (prefers-reduced-motion: reduce){#oiprep.flash{transition:none}}
.lp .lpsk{display:block;height:48px;margin:8px 12px;border-radius:10px}
.ohlc{position:absolute;z-index:3;left:12px;top:30px;font:500 var(--oi-fs-sm) var(--oi-font);pointer-events:none;
 color:var(--oi-sub)}.ohlc .pos{color:var(--oi-up)}.ohlc .neg{color:var(--oi-down)}.ohlc .vl{margin-top:3px}
/* A PHONE'S CHART, A USEFUL HEIGHT (review 85's next lot; Hyperliquid's mobile chart, measured 2026-12-01 at 400 px:
   420 px with its tools): 360 px, the timeframes above it */
@media(max-width:899px){.tri .v6 .chartbox{height:360px}}
@media(max-width:899px){.ohlc .ohl{display:none}}
@media (max-width:899px){.ohlc{font-size:var(--oi-fs-xs);left:8px;max-width:calc(100% - 92px)}}
.dh.pf .name{font-size:var(--oi-fs-xl);font-weight:600;display:flex;align-items:center;gap:8px;white-space:nowrap}
.dh.pf .name .nmt{display:flex;align-items:center;min-width:0}.dh.pf .name .nmt>*{flex:none}.dh.pf .name .nmt .dex{margin-left:8px}
@media (max-width:899px){.dh.pf .name .nmt .usd{display:none}}
.kst{display:flex;flex-wrap:wrap;gap:8px 22px;align-items:flex-end}.kst div{display:flex;flex-direction:column;gap:2px}
.kst em{font-style:normal;color:var(--oi-sub);font-size:var(--oi-fs-sm)}.kst b{font-size:var(--oi-fs-sm);font-weight:600;color:var(--oi-text);white-space:nowrap}
.kst b.big{font-size:var(--oi-fs-xl)}.kst .chg{font-size:var(--oi-fs-sm);padding:2px 6px;border-radius:6px;background:rgba(61,214,140,.14);color:var(--oi-up);margin-left:6px}
.kst .chg.neg{background:rgba(240,97,109,.14);color:var(--oi-down)}.kst .chg.zero{background:var(--oi-line);color:var(--oi-sub)}.kst .pos{color:var(--oi-up)}.kst .neg{color:var(--oi-down)}
.btabs{display:flex;gap:22px;border-bottom:1px solid var(--oi-line);padding:0 2px;overflow-x:auto;scrollbar-width:none;margin-top:12px}
.btabs button{background:none;border:0;padding:14px 0 12px;color:var(--oi-sub);font:500 var(--oi-fs-md) var(--oi-font);
 border-bottom:2px solid transparent;white-space:nowrap;cursor:pointer}.btabs button.on{color:var(--oi-text);border-bottom-color:var(--oi-up)}
.btabs .tc{margin-left:6px;padding:1px 6px;border-radius:6px;background:var(--oi-line);font-size:var(--oi-fs-xs);color:var(--oi-soft)}
.bpanel{padding-top:10px}
.clist{padding:6px 0 14px}.clist .cr{display:flex;justify-content:space-between;align-items:baseline;gap:16px;min-height:40px;padding:9px 0;
 border-bottom:1px solid var(--oi-line);color:var(--oi-sub);font-size:var(--oi-fs-md)}
.clist .cv{display:flex;align-items:baseline;justify-content:flex-end;gap:10px;text-align:right}.clist .cv b{color:var(--oi-text);font-weight:600;white-space:nowrap}
.clist .cr>span:first-child{white-space:nowrap}
@media (max-width:899px){.clist .cv{flex-wrap:wrap;justify-content:flex-end;row-gap:2px}.clist .cv i{flex-basis:100%;order:2}}
.clist .cv b.pos{color:var(--oi-up)}.clist .cv b.neg{color:var(--oi-down)}.clist .cv i{font-style:normal;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.clist .cv b em{font-style:normal;font-weight:400;color:var(--oi-sub);margin-left:8px}
.clist .cfoot{padding-top:10px;color:var(--oi-dim);font-size:var(--oi-fs-sm)}
/* DATA ON ITS OWN PERIOD (metrics mandate §1.6): the band, then one row per trader question (framing 61, §2) */
.dbl{margin-top:8px;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.dband{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;margin:4px 0 6px}
.dband button{display:flex;flex-direction:column;align-items:flex-start;gap:2px;min-height:48px;padding:6px 10px;border-radius:10px;
 border:1px solid var(--oi-line2);background:none;color:var(--oi-sub);font:500 var(--oi-fs-sm) var(--oi-font);cursor:pointer}
.dband button b{color:var(--oi-text);font-weight:600;font-size:var(--oi-fs-md)}.dband button b.pos{color:var(--oi-up)}.dband button b.neg{color:var(--oi-down)}
.dband button[aria-selected="true"]{border-color:var(--oi-text);background:var(--oi-raise);color:var(--oi-text)}
.dfi{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;margin:-6px 0;padding:0;border:0;background:none;
 color:var(--oi-sub);cursor:pointer}
.dfi svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round}
.dlist[data-period="1h"] .dq [data-p]:not([data-p="1h"]),.dlist[data-period="4h"] .dq [data-p]:not([data-p="4h"]),
.dlist[data-period="24h"] .dq [data-p]:not([data-p="24h"]),.dlist[data-period="7d"] .dq [data-p]:not([data-p="7d"]){display:none}
/* A QUESTION COLLAPSED: its name (grey) above its interpretation on a phone, beside it where the tab is wide; the words
   white when its rule holds, grey when usual, dimmer when not available — no figure, no colour */
.dlist{container-type:inline-size}
.dqs{margin-top:10px;border-top:1px solid var(--oi-line)}
.dquiet{padding:10px 2px;border-bottom:1px solid var(--oi-line);color:var(--oi-sub);font-size:var(--oi-fs-md)}
.dlist[data-period="1h"] .dquiet:not([data-p="1h"]),.dlist[data-period="4h"] .dquiet:not([data-p="4h"]),
.dlist[data-period="24h"] .dquiet:not([data-p="24h"]),.dlist[data-period="7d"] .dquiet:not([data-p="7d"]){display:none}
""" + DATA_ROWS_CSS + """.lsx{display:flex;gap:0;margin:0 0 10px;padding:3px;border-radius:12px;background:#0F0F11;border:1px solid var(--oi-chip)}
.lsx button{flex:1;min-height:36px;border-radius:9px;border:0;background:transparent;color:var(--oi-sub);font:600 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.lsx button.l{background:rgba(61,214,140,.16);color:var(--oi-up)}.lsx button.s{background:rgba(240,97,109,.16);color:var(--oi-down)}
.tb.prep .hr b .set{background:none;border:0;color:var(--oi-soft);font:500 var(--oi-fs-md) var(--oi-font);cursor:pointer;padding:0}
.tb.prep .hr.szr{padding:8px 12px;margin:4px 0 6px;border:1px solid var(--oi-line2);border-radius:12px;background:var(--oi-raise)}
.tb.prep .hr.szr>span{flex:none;color:var(--oi-sub)}
/* THE SAME BLOCK IN EVERY STATE (framing 88, C17, « Ça doit être toujours le même bloc »): the size, its value and its
   unit on one line; a row's « Set › » as tall as a price's pill, so that nothing moves when one is set */
.tb.prep .hr b.szf{display:flex;flex-wrap:nowrap;align-items:center;justify-content:flex-end;gap:4px 8px;min-width:0;flex:1}
.tb.prep .hr.ef>b{min-height:34px;display:flex;align-items:center;justify-content:flex-end}
.tb.prep .hr.ef>span{align-self:center}
.tb.prep .hr b.szf input{flex:1;min-width:4em;width:4em;border:0;background:none;color:var(--oi-text);text-align:right;outline:0;padding:0;
 font:600 var(--oi-fs-lg) var(--oi-font);font-variant-numeric:tabular-nums}
.tb.prep .hr b.szf input::placeholder{color:var(--oi-dim)}
.tb.prep .hr b.szf .szv{flex:none;font-style:normal;font-weight:400;color:var(--oi-sub);margin:0;white-space:nowrap}
.tb.prep .hr b.szf .szus{flex:none;display:inline-flex;border:1px solid var(--oi-line2);border-radius:8px;overflow:hidden}
.tb.prep .hr b.szf .szu2{border:0;background:none;color:var(--oi-sub);padding:3px 8px;font:500 var(--oi-fs-xs) var(--oi-font);cursor:pointer}
.tb.prep .hr b.szf .szu2[aria-pressed="true"]{background:var(--oi-chip);color:var(--oi-text)}
.tb.prep .hr b .set i{font-style:normal;color:var(--oi-dim);margin-left:6px}.tb .hr .dash{color:#5E5E5A;font-weight:500}
.tb.prep .eb{cursor:pointer}
/* THE PRE-ORDER REVIEW'S ROWS UNDER « PLACE ORDER » (epic-pre-order-review, S1.5; round 27, validated 2026-12-18): rows
   of the ticket, its left edge and hairline; the consequence left in white, the proof right in the fact's colour (red
   the stop's danger and UR-2's, amber the others, white a status); every word at 400, no unfold, no button; on a phone
   40 px rows and the faintest line */
.tb.prep .rv{margin:12px 0 0;font-variant-numeric:tabular-nums;color:var(--oi-text)}
.tb.prep .rv-row{display:flex;align-items:center;gap:10px;min-height:34px;padding:6px 0;font-size:var(--oi-fs-sm);line-height:1.35}
.tb.prep .rv-row+.rv-row{border-top:1px solid var(--oi-line)}
.tb.prep .rv,.tb.prep .rv *{font-weight:400}
.tb.prep .rv-l{flex:1;min-width:0}
.tb.prep .rv-r{flex:none;max-width:60%;text-align:right;color:var(--oi-text)}
.tb.prep .rv-red .rv-r{color:var(--oi-down)}.tb.prep .rv-amber .rv-r{color:var(--oi-amber)}
.tb.prep .rv-row[data-id="NOTHING"] .rv-l{display:inline-flex;align-items:center;gap:6px}
/* S3.6 (mock-ups 98, round 4): G1's and PROFILE's proof opens the Trade journal on its trades, a dotted underline in the
   proof's own colour its only mark */
.tb.prep .rv-r a{color:inherit;text-decoration:underline dotted;text-underline-offset:3px;text-decoration-thickness:1px}
/* THE PHONE'S SHEET STANDS ON ITS FOOT: THREE ROWS' ROOM KEPT, « PLACE ORDER » NEVER MOVES UNDER THE THUMB */
@media (max-width:899px){.oisheet .tb.prep .rv{min-height:122px}.oisheet .tb.prep .bact:not(:has(+.rv)){margin-bottom:134px}}
@media (max-width:899px){.tb.prep .rv-row{min-height:40px;padding:4px 0}.tb.prep .rv-row+.rv-row{border-top-color:var(--oi-raise)}}
/* THE REVIEW AT THE PRESS UNDER A CLOSED TRADE (pre-order review S3.6, AD-84; mock-ups 98-pre-order-review-s3): the same
   rows, on the marked trade's own selection (the computer's row background, the phone card's green edge and tint), no
   hairline between them; « At order », « Not shown » and how it ended in the trade row's second-line colour, the facts
   not shown with their figure uncoloured */
.jrv{font-variant-numeric:tabular-nums;color:var(--oi-text)}
.jrv,.jrv *{font-weight:400}
.jrv .rv-row{display:flex;align-items:center;gap:10px;min-height:30px;padding:4px 0;font-size:var(--oi-fs-sm);line-height:1.35}
.jrv .rv-l{flex:1;min-width:0}
.jrv .rv-r{flex:none;max-width:60%;text-align:right;color:var(--oi-text)}
.jrv .rv-red .rv-r{color:var(--oi-down)}.jrv .rv-amber .rv-r{color:var(--oi-amber)}
.jrv .rv-row[data-id="NOTHING"] .rv-l{display:inline-flex;align-items:center;gap:6px}
.jrv .jt .rv-l,.jrv .jt .rv-r,.jrv .rec .rv-r{color:var(--oi-sub)}
[aria-current]+.jrv{background:var(--oi-raise);border-bottom:1px solid var(--oi-line)}
[aria-current]:has(+ .jrv){border-bottom-color:transparent}
[aria-current]+.jrv .jt:first-child{padding-top:0}
[aria-current]+.jrv .rv-row:last-child{padding-bottom:10px}
.ptabm .jrv{margin:-11px 0 0;padding:2px 0 8px 12px;border-left:2px solid var(--oi-up);border-radius:0 0 4px 4px;
 background:rgba(61,214,140,.05);border-bottom:1px solid var(--oi-chip)}
.ptabm .hcard.sel:has(+ .jrv){border-bottom-color:transparent;border-radius:4px 4px 0 0}
.ptabm .jrv .rv-row{min-height:36px}
.tb.prep .hr b.rkrow{display:inline-flex;align-items:center;gap:10px}
.tb .hr b.hwb{display:flex;flex-wrap:wrap;align-items:center;justify-content:flex-end;gap:6px 10px;min-width:0}
.tb .hr b.hwb em.hat{font-style:normal;font-weight:500;font-variant-numeric:tabular-nums;color:var(--oi-up)}
.tb .hr b.hwb em.hat.neg{color:var(--oi-down)}.tb .hr b.hwb em.hat.nil{color:var(--oi-text)}
.tb.prep .sgz.off{opacity:.5}.tb.prep .sgz.off .sgr{cursor:default}
.tb.prep .hr b.hwb .rkhat{border:0;background:none;padding:0;font:inherit;font-weight:500;
 font-variant-numeric:tabular-nums;color:var(--oi-down);cursor:pointer;white-space:nowrap}
.tb.prep .hr b.hwb .rkhat.set{color:var(--oi-soft);text-decoration:none}.tb.prep .hr b.hwb .rkhat.set i{font-style:normal;color:var(--oi-dim);margin-left:6px}
.tb.prep .sgz{display:flex;align-items:center;gap:12px;padding:4px 0 10px}
.tb.prep .sgt{position:relative;flex:1;height:4px;border-radius:2px;background:var(--oi-line2);margin:0 8px}
.tb.prep .sgt .sgf{position:absolute;left:0;top:0;bottom:0;width:var(--p);border-radius:2px;background:var(--oi-up)}
.tb.prep .sgt .sgk{position:absolute;top:50%;width:6px;height:6px;margin:-3px 0 0 -3px;border-radius:50%;background:var(--oi-sub)}
.tb.prep .sgt .sgk.on{background:var(--oi-up)}
.tb.prep .sgt .sgh{position:absolute;top:50%;left:var(--p);width:14px;height:14px;margin:-9px 0 0 -9px;border-radius:50%;
 border:2px solid var(--oi-up);background:var(--oi-bg);pointer-events:none}
.tb.prep .sgt .sgr{position:absolute;left:-8px;right:-8px;top:-10px;width:calc(100% + 16px);height:24px;margin:0;opacity:0;cursor:pointer}
.tb.prep.sh .sgt .sgf,.tb.prep.sh .sgt .sgk.on{background:var(--oi-down)}.tb.prep.sh .sgt .sgh{border-color:var(--oi-down)}
.tb.prep .sgp{min-width:58px;height:30px;box-sizing:border-box;display:inline-flex;align-items:center;justify-content:space-between;
 gap:6px;padding:0 10px;border:1px solid var(--oi-line2);border-radius:8px;color:var(--oi-soft)}.tb.prep .sgp b{color:var(--oi-text);font-weight:500}
.tb.prep .sgz:focus-within .sgt{outline:1px solid var(--oi-line2);outline-offset:6px}
.tb.prep .hr b .srk{padding:3px 10px;border-radius:999px;background:rgba(61,214,140,.14);color:var(--oi-up);
 font-size:var(--oi-fs-sm);font-weight:600;text-decoration:none;white-space:nowrap}
.cpop .lvr{width:100%;margin:6px 0 2px;accent-color:var(--oi-up)}
.cpop .lvb{display:flex;justify-content:space-between;color:var(--oi-sub);font-size:var(--oi-fs-sm);margin-bottom:14px}
.cpop .lvok{border:0;background:var(--oi-up);color:#0B0B0D}.cpop .lvok[disabled]{background:#1A1A1D;color:#7A7A76;cursor:default}
.bact .decide a.go{display:flex;align-items:center;justify-content:center;width:100%;min-height:48px;border-radius:12px;
 font-weight:600;text-decoration:none}
.cpop .rkf{display:flex;align-items:center;gap:8px;padding:12px 14px;border:1px solid var(--oi-line2);border-radius:12px;margin:4px 0 10px}
.cpop .rkf input{flex:1;min-width:0;border:0;background:none;color:var(--oi-text);font-size:var(--oi-fs-xl);font-weight:600;font-family:inherit;outline:0;padding:0;min-height:0}
.cpop .rkf span{color:var(--oi-sub)}.cpop .rkcs{display:flex;gap:8px;margin-bottom:14px}
.cpop .szu{flex:none;padding:5px 10px;border-radius:999px;border:1px solid var(--oi-line2);background:none;color:var(--oi-soft);
 font:inherit;font-size:var(--oi-fs-sm);font-weight:600;cursor:pointer}
.cpop .srow.rkd{min-height:36px;margin:-4px 0 10px;padding:0 2px;border-bottom:0;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.cpop .srow.rkd b{color:var(--oi-text)}
.cpop .rkc{padding:6px 12px;border-radius:999px;border:1px solid #2E2E34;background:none;color:var(--oi-soft);font:inherit;font-size:var(--oi-fs-sm);cursor:pointer}
.cpop .rkgo{display:grid;grid-template-columns:1fr 1fr;gap:10px}.cpop .rkgo button{min-height:46px;border-radius:12px;font:600 var(--oi-fs-md) inherit;
 font-family:inherit;cursor:pointer}.cpop .rkx{border:1px solid #2E2E34;background:none;color:var(--oi-text)}
.cpop .rkok,.cpop .szok{border:0;background:var(--oi-up);color:#0B0B0D}.cpop .rkok[disabled],.cpop .szok[disabled]{background:#1A1A1D;color:#7A7A76;cursor:default}
.tb.prep .cif{color:var(--oi-sub);font-size:var(--oi-fs-sm);padding:10px 0 2px}.tb.prep .cif b{color:var(--oi-text);font-weight:600}
.tb.prep .why{color:var(--oi-amber);font-size:var(--oi-fs-sm);margin:10px 0 0}.tb.prep .why:empty{display:none}
.tb.prep .pcancel{display:block;width:100%;min-height:44px;margin-top:6px;border:0;background:none;color:var(--oi-sub);
 font:500 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.em.pm{position:absolute;z-index:40;min-width:240px;padding:6px;border-radius:12px;background:var(--oi-raise);border:1px solid var(--oi-line2);
 box-shadow:0 16px 40px rgba(0,0,0,.55)}
.em.pm .o{display:flex;align-items:baseline;gap:10px;padding:10px;border-radius:8px;color:var(--oi-text);font-size:var(--oi-fs-md);cursor:pointer}
.em.pm{max-height:70vh;overflow:auto;min-width:300px}
.oitoast{position:fixed;z-index:120;right:24px;bottom:24px;width:340px;display:flex;gap:12px;align-items:flex-start;padding:14px 16px;border-radius:12px;background:#17171A;border:1px solid #2A2A30;box-shadow:0 12px 32px rgba(0,0,0,.5);color:var(--oi-text);font-size:var(--oi-fs-md);line-height:1.4;transition:opacity .4s}
.oitoast.out{opacity:0}.em.pm .psz{color:var(--oi-sub);font-size:var(--oi-fs-sm);margin:8px 2px 0;font-variant-numeric:tabular-nums}.em.pm .psz.no{color:var(--oi-amber)}.em.pm .psz:empty{display:none}.oitoast b{display:block;font-weight:600}.oitoast span{display:block;color:var(--oi-sub);margin-top:2px}
.oitoast>i{flex:none;width:20px;height:20px;margin-top:1px;border-radius:50%;background:var(--oi-up) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20'%3E%3Cpath d='M6 10.5l2.6 2.6L14 7.6' stroke='%230B0B0D' stroke-width='2' fill='none' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E") center/20px no-repeat}
.oitoast.wait>i{background:none;box-sizing:border-box;border:2px solid var(--oi-sub);border-right-color:transparent;animation:oirot .8s linear infinite}
.oitoast.no>i{background:#F87171 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20'%3E%3Cpath d='M7 7l6 6M13 7l-6 6' stroke='%230B0B0D' stroke-width='2' stroke-linecap='round'/%3E%3C/svg%3E") center/20px no-repeat}
.oitoast.info{align-items:center}.oitoast.info>i{background:var(--oi-line2);color:var(--oi-text);font:600 var(--oi-fs-xs)/20px var(--oi-font);font-style:normal;text-align:center}
@media (max-width:899px){.oitoast{left:16px;right:16px;bottom:auto;top:calc(12px + env(safe-area-inset-top));width:auto}}
@keyframes oirot{to{transform:rotate(360deg)}}.oisp{display:inline-block;width:16px;height:16px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;vertical-align:-3px;margin-right:8px;animation:oirot .8s linear infinite}
/* A ROW CHANGED BY A SIGNED GESTURE (L3 + L4 scene, 2026-11-18): its value a spinner in its own place, its size kept */
.oiwait{position:relative;cursor:default}.oiwait>*,.oiwait{color:transparent!important}.oiwait>*{visibility:hidden}
.oiwait::after{content:"";position:absolute;left:50%;top:50%;width:14px;height:14px;margin:-9px 0 0 -9px;border:2px solid var(--oi-text);border-right-color:transparent;border-radius:50%;animation:oirot .8s linear infinite}
@media (prefers-reduced-motion: reduce){.oiwait::after{animation-duration:2s}}
.em.pm .o b{margin-left:auto;color:var(--oi-text);font-weight:500;font-variant-numeric:tabular-nums}.em.pm .o em{margin-left:auto;font-style:normal;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.em.pm .o em+b{margin-left:12px}.em.pm .o span{display:flex;flex-direction:column}.em.pm .o small{color:var(--oi-sub);font-size:var(--oi-fs-xs)}
.em.pm .o.on{background:rgba(61,214,140,.14);box-shadow:inset 0 0 0 1px var(--oi-up)}.em.pm .o.on span{color:var(--oi-up)}
.em.pm .o.off{color:#5E5E5A;cursor:default}.em.pm .o.off b{color:#5E5E5A}
.em.pm .g{padding:8px 10px 4px;font-size:var(--oi-fs-xs);letter-spacing:.08em;text-transform:uppercase;color:var(--oi-dim)}
.em.pm .g.oi-sk{height:120px;margin:6px}
.em.pm.full{position:fixed;inset:0;z-index:60;max-height:none;min-width:0;border:0;border-radius:0;background:#0B0B0C;
 padding:calc(14px + env(safe-area-inset-top)) 16px calc(16px + env(safe-area-inset-bottom));overflow:auto;-webkit-overflow-scrolling:touch}
.pm.full .pmh{display:flex;align-items:center;justify-content:space-between;margin:0 0 14px}
.pm.full .pmh h3{margin:0;font-size:var(--oi-fs-xl);color:var(--oi-text)}
.pm.full .pmh .x{min-width:44px;min-height:44px;border:0;background:none;color:var(--oi-sub);font-size:var(--oi-fs-xl);cursor:pointer}
/* THE PRICE TYPED DIRECTLY (2026-12-06): the field on its own line, whole width, its digits large and aligned; its
   distance, RR and estimated P&L on the line under it (a line kept even empty: a figure come never moves Cancel and
   Confirm); the two acts under them, side by side */
.pm.full .pmt{display:flex;gap:10px;margin-top:10px}
.pm.full .pin{flex:1;min-height:56px;border-radius:12px;border:1px solid var(--oi-line2);background:var(--oi-raise);color:var(--oi-text);
 font:600 var(--oi-fs-xl)/1.2 var(--oi-font);font-variant-numeric:tabular-nums;letter-spacing:.01em;padding:0 14px}
.pm.full .pin:focus{outline:none;border-color:var(--oi-up);box-shadow:0 0 0 1px var(--oi-up)}
.pm.full .pgo,.pm.full .pno{flex:1 1 0;min-height:48px;padding:0 16px;border:0;border-radius:12px;background:var(--oi-up);color:#06210F;
 font:600 var(--oi-fs-lg) var(--oi-font);cursor:pointer}
.pm.full .pno{background:none;border:1px solid var(--oi-line2);color:var(--oi-text);font-weight:500}
.pm.full .pgo:disabled{opacity:.4;cursor:default}
.pm.full .pinf{display:flex;flex-wrap:wrap;gap:2px 14px;align-items:baseline;min-height:40px;margin:8px 2px 0;color:var(--oi-sub);
 font-size:var(--oi-fs-md);font-variant-numeric:tabular-nums}
.pm.full .pinf .tz{font-style:normal;white-space:nowrap}.pm.full .pat{white-space:nowrap;font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.pm.full .pat b{font-weight:500;color:inherit}.pm.full .pat small{font-size:var(--oi-fs-xs);color:var(--oi-dim);margin-left:4px}
.pm.full .phold{display:flex;align-items:center;gap:10px;margin:6px 2px 0;color:var(--oi-amber);font-size:var(--oi-fs-sm)}
.pm.full .phold[hidden]{display:none}
.pm.full .phold .pag{min-height:32px;padding:0 12px;border-radius:8px;border:1px solid var(--oi-amber);background:none;color:var(--oi-amber);
 font:500 var(--oi-fs-sm) var(--oi-font);cursor:pointer}
.pm.full .plv{display:flex;align-items:center;justify-content:space-between;width:100%;min-height:44px;margin-top:6px;padding:0 2px;border:0;
 background:none;color:var(--oi-sub);font:500 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.pm.full .plv{margin-top:8px;border-top:1px solid var(--oi-line);color:var(--oi-soft)}.pm.full .plv i{font-style:normal;color:var(--oi-sub)}
.pm.full .pat .oii{width:24px;height:24px;margin:-4px 0;vertical-align:middle;color:var(--oi-sub)}
.pm.full .plb[hidden]{display:none}
.pm.full .psay{color:var(--oi-down);font-size:var(--oi-fs-sm);margin:6px 2px 0}.pm.full .psay:empty{display:none}
.pm.full .prm{margin-top:4px}
.tb.prep .hr.szr.no{border-color:rgba(240,97,109,.55)}
.tb .szx{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:-2px 0 6px}
.tb .szx .szw{display:inline-flex;align-items:center;color:var(--oi-down);font-size:var(--oi-fs-sm)}
.tb .szx .back{min-height:32px;padding:0 12px;border-radius:10px;border:1px solid var(--oi-line2);background:none;color:var(--oi-text);
 font:500 var(--oi-fs-sm) var(--oi-font);cursor:pointer;white-space:nowrap}
/* A LEVEL OUT OF THE FRAME, NAMED AT ITS EDGE (`market.chart`, `oiHeldNames`): the arrow says which way it lies — never
   shrunk, as the price beside it (`oiNameText`) */
#oichart [data-edge]::before{flex:none}
#oichart [data-edge=up]::before{content:"\\2191\\00a0"}#oichart [data-edge=down]::before{content:"\\2193\\00a0"}
.pm.full .g{padding:18px 2px 6px}.pm.full .o{padding:14px 4px;border-radius:0;font-size:var(--oi-fs-lg)}
.pm.full,.pm.full *,#oiprep [data-menu]{-webkit-tap-highlight-color:transparent}
.pm.full .o b{min-width:5.2em;text-align:right}
.pm.full .o+.o{border-top:1px solid #1C1C20}
.tb.prep.off .lsx,.tb.prep.off .side,.tb.prep.off .hr{opacity:.4;pointer-events:none}
.pm.full .pmt{align-items:stretch}
html:not(.oi-visit) #oiprep[data-reset]{visibility:hidden}
.v6 .tb .side.sh button[aria-pressed=true]{background:rgba(240,97,109,.14);border-color:var(--oi-down);color:var(--oi-down)}
.em.pm.full{--pt:calc(14px + env(safe-area-inset-top))}@media (min-width:900px){.em.pm.full{--pt:18px}}
.pm.full .pmtop{position:sticky;top:calc(-1 * var(--pt));z-index:3;background:inherit;margin-top:calc(-1 * var(--pt));
  padding:var(--pt) 0 8px}.pm.full.lvs .pmtop{box-shadow:0 1px 0 #1C1C20}.pm.full .pfield{display:flex;min-width:0}
.pm.full .pfield .pin{width:100%;min-width:0}
.pm.full .pgo,.pm.full .pno{white-space:nowrap}
.pm.full .lvl .o.lv{align-items:flex-start}
.pm.full .lvl .o.lv .pc{margin-left:auto;display:flex;flex-direction:column;align-items:flex-end;gap:2px}
.pm.full .lvl .o.lv .pc b{margin:0}.pm.full .lvl .o.lv .pc .dz{font-style:normal;color:var(--oi-sub);font-size:var(--oi-fs-sm);font-variant-numeric:tabular-nums}
.pm.full .o.lv.pt{background:rgba(240,197,65,.10);box-shadow:inset 0 0 0 1px #F0C541}
.pm.full .os{display:flex;align-items:center;justify-content:space-between;color:var(--oi-dim);font-size:var(--oi-fs-md);padding:12px 10px;cursor:pointer}
.pm.full .os.open{color:var(--oi-sub)}
.pm.full .mv{display:flex;align-items:center;gap:10px;width:100%;min-height:56px;background:#17171B;border:1px solid var(--oi-line2);
  border-radius:10px;padding:10px 12px;color:var(--oi-text);font:inherit;text-align:left;cursor:pointer;margin:4px 0 8px}
.pm.full .mv .mt{display:flex;flex-direction:column;gap:3px;flex:1}
.pm.full .mv .m1{font-size:var(--oi-fs-md);font-variant-numeric:tabular-nums}.pm.full .mv .m2{font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.pm.full .mv .sz{font-size:var(--oi-fs-md);color:var(--oi-sub);font-variant-numeric:tabular-nums}
.pm.full .mv .cv{color:var(--oi-sub);width:14px;text-align:center}
.pm.full .mvl{display:flex;flex-direction:column;gap:6px;margin:0 0 10px}
.pm.full .mvl .mv{margin:0;background:none}.pm.full .mvl .mv.on{border-color:var(--oi-up);background:rgba(61,214,140,.08)}
.pm.full .mvl .mv.on .cv{color:var(--oi-up)}.pm.full .mvl .mv.hot{border-color:#F0C541;background:rgba(240,197,65,.10)}
.pm.full .tag{font-size:var(--oi-fs-xs);letter-spacing:.06em;text-transform:uppercase;color:#7AB8FF;margin-left:6px}
@media (max-width:600px){.em.pm.full{top:auto!important;bottom:0;height:auto;max-height:54vh;overflow:auto;
  border-radius:16px 16px 0 0;border-top:1px solid var(--oi-line2);box-shadow:0 -12px 32px rgba(0,0,0,.6)}}
.pm.full .pmh h3 em{font-style:normal;font-weight:400;color:var(--oi-sub);font-size:var(--oi-fs-md);margin-left:6px}
.pm.full .lvu{display:flex;gap:6px;margin:12px 0 2px}
.pm.full .lvu button{flex:1;min-height:36px;border:1px solid var(--oi-line2);border-radius:8px;background:none;color:var(--oi-sub);font:500 var(--oi-fs-md) inherit}
.pm.full .lvu button.on{border-color:var(--oi-up);color:var(--oi-up);background:rgba(61,214,140,.10)}
.pm.full .fa{display:flex;flex-direction:column;gap:4px;padding:2px 10px 10px;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.pm.full .fa span{display:flex;gap:8px;align-items:baseline}.pm.full .fa b{color:var(--oi-text);font-weight:500;margin-left:auto}
.pm.full .fa i{font-style:normal;color:var(--oi-dim);min-width:96px;text-align:right}
@media (min-width:900px){.em.pm.full.side{transform:none;top:72px;max-height:calc(100vh - 96px);padding:14px 16px;border-radius:14px;
 box-shadow:0 0 0 1px var(--oi-line2),0 12px 32px rgba(0,0,0,.55)}.em.pm.full.side{--pt:14px}.em.pm.full.side .pmh{margin-bottom:8px}}
html.oi-modal,html.oi-modal body{overflow:hidden}
/* THE EDITOR IN THE TICKET'S FLOW (mock-up 1796555864-7b22, C6; GO of 2026-12-06): under its row, whose price button
   is outlined; no title nor ×; the field whole width, 48 px, its digits at 17 px; its distance and RR, then « At the
   Target », two grey lines of 13 px kept even empty; Cancel and Confirm under them, staying in view while the levels
   scroll; « Remove … » a discreet link; « Levels » a whole row, « Show » or « Hide » */
.em.pm.full.inl{position:static;inset:auto;transform:none;z-index:auto;width:auto;min-width:0;max-height:none;overflow:visible;
 margin:0;padding:4px 0 12px;border:0;border-bottom:1px solid var(--oi-line);border-radius:0;background:none;box-shadow:none}
.em.pm.full.inl .pmh{display:none}
.em.pm.full.inl .pmtop{position:sticky;top:0;z-index:2;margin:0;padding:0 0 2px;background:var(--oi-bg);box-shadow:none}
/* ON A PHONE THE TICKET IS A CARD OF ITS OWN COLOUR (`.v6 .tb`): the editor and its held top take the card's, never the page's */
@media (max-width:899px){.em.pm.full.inl,.em.pm.full.inl .pmtop{background:inherit}}
.em.pm.full.inl .pin{min-height:48px;height:48px;border-radius:12px;font:500 var(--oi-fs-lg) var(--oi-font);
 font-variant-numeric:tabular-nums;letter-spacing:0}
.em.pm.full.inl .pinf{display:block;min-height:17px;margin:8px 0 0;font-size:var(--oi-fs-sm)}
.em.pm.full.inl .pat{display:block;min-height:17px;margin:2px 0 0}
.em.pm.full.inl .pmt{margin-top:10px}
.em.pm.full.inl .pgo,.em.pm.full.inl .pno{min-height:44px;border-radius:10px;font:600 var(--oi-fs-md) var(--oi-font)}
.em.pm.full.inl .g{padding:10px 2px 4px}
.tb .hr:has(+.pm.inl){border-bottom:0;padding-bottom:4px}.tb .hr:has(+.pm.inl) .eb{border-color:var(--oi-text)}
@media (min-width:900px){.em.pm.full{inset:auto;left:50%;top:10vh;transform:translateX(-50%);width:460px;max-height:78vh;
 border:1px solid var(--oi-line2);border-radius:16px;background:var(--oi-raise);padding:18px 20px;box-shadow:0 0 0 100vmax rgba(0,0,0,.55)}}
.tb.prep .eb i{display:inline-flex;align-items:center;line-height:0}
.psheet .scrim{position:fixed;inset:0;z-index:50;background:rgba(0,0,0,.5)}
.psheet .pbox{position:fixed;z-index:51;left:50%;top:50%;transform:translate(-50%,-50%);width:360px;max-width:calc(100vw - 32px);
 padding:18px;border-radius:16px;background:var(--oi-raise);border:1px solid var(--oi-line2)}
.psheet h3{margin:0 0 12px;font-size:var(--oi-fs-lg);color:var(--oi-text)}
.psheet .pin{width:100%;min-height:46px;border-radius:12px;border:1px solid var(--oi-line2);background:#0F0F11;color:var(--oi-text);
 font:500 var(--oi-fs-lg) var(--oi-font);padding:0 12px}
.psheet .psay{color:var(--oi-down);font-size:var(--oi-fs-sm);margin-top:8px}.psheet .psay:empty{display:none}
.psheet .pfoot{display:flex;justify-content:space-between;margin-top:16px}
.psheet .pno{min-height:44px;padding:0 12px;border:0;background:none;color:var(--oi-text);font:500 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.psheet .pgo{min-height:44px;padding:0 22px;border:0;border-radius:12px;background:var(--oi-up);color:#06210F;font:600 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.row.cr.here{background:#13161D;box-shadow:inset 3px 0 0 var(--oi-blue)}
.wz .wzl{display:flex;flex-direction:column;gap:2px;margin-top:10px;max-height:260px;overflow:auto}
.wz .wzl .o{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:9px 10px;border-radius:8px;cursor:pointer}
.wz .wzl .o span{display:flex;flex-direction:column}.wz .wzl .o small{color:var(--oi-sub);font-size:var(--oi-fs-xs)}
.wz .wzl .o.on{background:#1B2A20}.wz .wzl .o.off{opacity:.45;cursor:default}.wz .wzl .g{color:var(--oi-sub);font-size:var(--oi-fs-xs);
 text-transform:uppercase;letter-spacing:.04em;padding:4px 10px}
.adock{position:fixed;left:0;right:0;bottom:calc(63px + env(safe-area-inset-bottom));z-index:3;padding:10px 16px;
 background:var(--oi-bg);border-top:1px solid rgba(255,255,255,.09)}
.adock .go{width:100%;min-height:48px;border:0;border-radius:12px;background:var(--oi-up);color:#06210F;
 font:600 var(--oi-fs-lg) var(--oi-font)}.adock .go:disabled{background:#1F1F23;color:var(--oi-dim)}
.adock .why{color:var(--oi-amber);font-size:var(--oi-fs-sm);margin:0 2px 8px}.adock .why:empty{display:none}
.tb.prep[aria-busy=true] .hr b,.tb.prep[aria-busy=true] .go{opacity:.45;transition:opacity .12s}
#oiprep button:active,.adock .go:active,.wz button:active,.pm.full .o:active,.pm.full .pgo:active,.psheet button:active{opacity:.65}
.go[aria-busy=true],.adock .go[aria-busy=true]{background:var(--oi-up);color:#06210F;opacity:.6;animation:oibusy 1s ease-in-out infinite}
@keyframes oibusy{50%{opacity:.35}}
@media (min-width:900px){.adock{display:none!important}}
.tb.twait .hr .oi-sk{min-width:5em}.tb.twait .hr b.oi-sk{min-width:4em}
/* WAITING FOR ITS VIEW, ON A PHONE (independent review of be330711, finding 2): what follows the ticket's place moves with
   the ticket's height, which only the view knows — laid out once it is filled, never moved */
/* THE RIGHT COLUMN'S WRAPPER IS NO BOX BUT ON A COMPUTER'S ASSET PAGE (framing 90, C26): the phone's order unchanged */
.dright{display:contents}
@media (max-width:899px){.dgrid:not(.hfirst) .dpos.oi-view,.dgrid.hfirst .dside.oi-view{display:none}}
@media (max-width:899px){.dgrid.hfirst{display:flex;flex-direction:column}.dgrid.hfirst .dchart{order:0}
 .dgrid.hfirst .dpos{order:1}.dgrid.hfirst .dside{order:2}}
.sumr .sumh{font-size:var(--oi-fs-lg);font-weight:600;color:var(--oi-text);padding:2px 0 8px}
.sumr .acts{display:flex;flex-direction:column;margin:14px 0 10px;border:1px solid var(--oi-chip);border-radius:12px;overflow:hidden}
.sumr .act{display:flex;justify-content:space-between;align-items:center;min-height:48px;padding:0 14px;background:none;border:0;
 border-bottom:1px solid var(--oi-chip);color:var(--oi-text);font:500 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.sumr .act:last-child{border-bottom:0}.sumr .act i{font-style:normal;color:var(--oi-dim);font-size:var(--oi-fs-lg)}
.sumr .row2{margin-top:10px}.sumr .row2 button{width:100%;min-height:48px;border-radius:12px;background:none;cursor:pointer;
 font:600 var(--oi-fs-lg) var(--oi-font);border:1px solid #3A3A42;color:var(--oi-text)}
.sumr .row2 button.cl{border-color:rgba(240,97,109,.45);color:var(--oi-down)}
.ptab .td.mute,.ptabm b.mute{color:var(--oi-sub)}
.ptab{display:grid;grid-template-columns:repeat(var(--n),auto);justify-content:space-between;column-gap:14px;row-gap:10px;padding:14px 0 18px;overflow-x:auto}
/* EVERY FIGURE IN VIEW (review of the journeys, 2026-11-12: at 1 280 px a long « Side » pushed Exit, Net and R out of
   the column): a cell of words wraps, a figure never */
.ptab{grid-template-columns:repeat(var(--n),minmax(min-content,auto))}div.ptab .td,div.ptab .th{white-space:normal;overflow-wrap:normal}
@media(min-width:1180px) and (max-width:1439px){.ptab{column-gap:10px}}
.ptab .th{color:var(--oi-sub);font-size:var(--oi-fs-sm);white-space:nowrap}.ptab .td{color:var(--oi-text);font-size:var(--oi-fs-sm);white-space:nowrap}
.ptab .td em{font-style:normal;color:var(--oi-sub)}.ptab .td.pos{color:var(--oi-up)}.ptab .td.neg{color:var(--oi-down)}
.ptabm{display:none}.ptab .td i{font-style:normal}
@media(min-width:1180px) and (max-width:1439px){.ptab .td .l2{display:block}.ptab .td .l2>i{display:none}}
.kst .kmd{color:var(--oi-dim);font-size:var(--oi-fs-xs);flex-basis:100%}
.ptab .td.sel{font-weight:600;color:var(--oi-text)}.ptab .td.s0{border-left:2px solid var(--oi-up);padding-left:8px}
.ptabm .hr{display:flex;justify-content:space-between;align-items:baseline;gap:16px;padding:9px 0;border-bottom:1px solid #1C1C20;
 color:var(--oi-sub);font-size:var(--oi-fs-md)}.ptabm .hr b{color:var(--oi-text);font-weight:600;text-align:right}
.ptabm .hr b.pos{color:var(--oi-up)}.ptabm .hr b.neg{color:var(--oi-down)}.ptabm .hr em{font-style:normal;color:var(--oi-sub)}
.ptabm .hrow{display:flex;justify-content:space-between;gap:12px;padding:12px 0;border-bottom:1px solid #1C1C20;
 color:var(--oi-soft);font-size:var(--oi-fs-md)}.ptabm .hrow b.pos{color:var(--oi-up)}.ptabm .hrow b.neg{color:var(--oi-down)}
.ptabm .hcard{padding:4px 0 10px;border-bottom:1px solid var(--oi-chip)}.ptabm .hcard.sel{border-left:2px solid var(--oi-up);padding-left:12px;
 background:rgba(61,214,140,.05);border-radius:4px}
.wz .scrim{position:fixed;inset:0;z-index:50;background:rgba(0,0,0,.5)}
.wzbox{position:fixed;z-index:52;left:50%;top:50%;transform:translate(-50%,-50%);width:440px;max-width:calc(100vw - 32px);
 padding:18px;border-radius:16px;background:var(--oi-raise);border:1px solid var(--oi-line2)}
.wzh{display:flex;align-items:center;justify-content:space-between}.wzh h3{margin:0;font-size:var(--oi-fs-lg);color:var(--oi-text)}
.wzh .x{border:0;background:none;color:var(--oi-sub);font-size:var(--oi-fs-xl);cursor:pointer}
.wzs{display:flex;gap:14px;margin:10px 0 14px;font-size:var(--oi-fs-sm);color:var(--oi-dim)}.wzs .on{color:var(--oi-up);font-weight:600}.wzs .done{color:var(--oi-soft)}
.wzc .hr{display:flex;justify-content:space-between;gap:16px;min-height:42px;padding:10px 0;border-bottom:1px solid var(--oi-line);color:var(--oi-sub);font-size:var(--oi-fs-md)}
.wzc .hr b{color:var(--oi-text);text-align:right}.wzc .hr b.neg{color:var(--oi-down)}.wzc .hr b.pos{color:var(--oi-up)}.wzc .hr b.amb{color:var(--oi-amber)}
.wzc .pin{width:100%;min-height:46px;border-radius:12px;border:1px solid var(--oi-line2);background:#0F0F11;color:var(--oi-text);
 font:500 var(--oi-fs-lg) var(--oi-font);padding:0 12px}
.wzc .wzp{display:flex;gap:6px}.wzc .wzp button{flex:1;min-height:42px;border-radius:10px;border:1px solid var(--oi-line2);background:none;
 color:var(--oi-soft);font:600 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.wzc .wzp button.on{border-color:var(--oi-up);color:var(--oi-up);background:rgba(61,214,140,.1)}
.wz .psay{color:var(--oi-down);font-size:var(--oi-fs-sm);margin-top:8px}.wz .psay:empty{display:none}
.wzf{display:flex;gap:10px;margin-top:16px}.wzf button{flex:1;min-height:46px;border-radius:12px;font:600 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.wzf .no{background:none;border:1px solid #3A3A42;color:var(--oi-text)}.wzf .go{background:var(--oi-up);border:0;color:#06240F}
.wzf .go:disabled{opacity:.4}.wzf .cl{background:none;border:1px solid rgba(240,97,109,.5);color:var(--oi-down)}
@media (max-width:899px){.psheet .pbox{top:auto;bottom:0;left:0;right:0;transform:none;width:auto;max-width:none;border-radius:18px 18px 0 0}
 .wzbox{top:auto;bottom:0;left:0;right:0;transform:none;width:auto;max-width:none;border-radius:18px 18px 0 0}
 .ptab{display:none}.ptabm{display:block;padding:4px 16px 16px}
 .btabs{padding:0 16px}.clist{padding-left:16px;padding-right:16px}.dh.pf{padding-left:16px;padding-right:16px}}
@media (min-width:900px){
 .tri .v6 .dgrid{grid-template-columns:minmax(0,1fr) 360px;grid-template-areas:"chart side";column-gap:24px}
 .tri .v6 .dchart{grid-area:chart}.tri .v6 .dright{grid-area:side;align-self:start;display:block;min-width:0}
 .tri .v6{padding:0 24px 40px}
 .tri .dside .tb.prep{border:0;background:none;padding:0}
 /* NEVER A FIGURE CUT AT THE COLUMN'S EDGE (UX-I2 visual review): the figures wrap under the name, never scroll */
 .dh.pf .hrow{flex-wrap:wrap;gap:10px 14px;--hg:14px}
 .dh.pf .hrow .logo{flex:none}.kst{flex-wrap:wrap;gap:8px 22px}.kst div{flex:none}
}
@media (min-width:1180px){
 .wrap:has(.page.tri){max-width:none}
 .page.tri{display:grid;grid-template-columns:320px minmax(0,1fr);gap:0;padding:0}
 .lp{display:block;position:sticky;top:var(--oi-nav);align-self:start;max-height:calc(100vh - var(--oi-nav));overflow:auto;border-right:1px solid var(--oi-line)}
 .lp .board{display:block;margin-top:0}.lp .rd,.lp .board>.rd{display:block}.lp .row{padding-left:6px;padding-right:12px}
 .lp .cdsc{white-space:normal}
 .tri .chartbox{height:540px}
 /* THE NARROW CENTRE OF THREE COLUMNS: the figures under the name, the Mark beside two rows of the four others */
 .dh.pf .hrow{gap:12px 14px;--hg:14px}
 .kst{display:grid;grid-template-columns:repeat(3,max-content);gap:8px 28px;flex-basis:100%;align-items:end}
 .kst>div:first-child{grid-row:span 2;align-self:center}.kst .kmd{grid-column:2/4}
}
/* THE INDICATORS (framing 74, lot 2): « Indicators » after the units, the EMAs drawn named in their colour */
.tfrow{display:flex;align-items:center;gap:6px 12px;flex-wrap:wrap}.tfrow .tfbar{flex:none}
.indb{display:inline-flex;align-items:center;gap:6px;min-height:32px;padding:0 12px;border-radius:8px;border:1px solid var(--oi-line2);
 background:none;color:var(--oi-text);font:500 var(--oi-fs-sm) var(--oi-font);cursor:pointer}
.indb svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
/* THE LEGEND (framing 106, lot 3, the shots `legend-hover-1280` and `default-400`): the symbol and its candle on one line, a
   row per indicator on the page's own ground, the row under the pointer outlined, its figures giving way to its eye, its
   settings and its removal; on a phone the names alone, on lines that wrap, a touch showing the three */
.ohlc .ilg{display:flex;align-items:center;gap:6px;height:20px;width:max-content;box-sizing:border-box;padding:0 4px;border:1px solid transparent;
 border-radius:4px;background:rgba(11,12,14,.72);white-space:nowrap;pointer-events:auto;position:relative}.ohlc .lgn{color:var(--oi-text)}
.ohlc .ilg em{font-style:normal}.ohlc .olv{display:inline-flex;gap:8px;font-variant-numeric:tabular-nums}.ohlc .olv:empty{display:none}
.ohlc .ilg.off .lgn,.ohlc .ilg.off em{opacity:.45}
.ohlc .olb{display:inline-flex;gap:2px;position:absolute;opacity:0;pointer-events:none}
.ohlc .ilg:focus-within .olb,.ohlc .ilg.act .olb{position:static;opacity:1;pointer-events:auto}
.ohlc .ilg:focus-within,.ohlc .ilg.act{border-color:var(--oi-line2);background:rgba(11,12,14,.94)}.ohlc .ilg:focus-within .olv,.ohlc .ilg.act .olv{display:none}
@media(hover:hover){.ohlc .ilg:hover{border-color:var(--oi-line2);background:rgba(11,12,14,.94)}.ohlc .ilg:hover .olv{display:none}
 .ohlc .ilg:hover .olb{position:static;opacity:1;pointer-events:auto}}
.ohlc .ilg button{display:inline-flex;width:20px;height:18px;align-items:center;justify-content:center;border:0;
 border-radius:4px;background:none;color:var(--oi-text);cursor:pointer;padding:0}.ohlc .ilg button:hover{background:var(--oi-chip)}
.ohlc .ilg svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.6}
.ohlc.olg{top:4px;left:4px;font-size:var(--oi-fs-xs);max-width:calc(100% - 76px)}.ohlc .olgr{display:block}.ohlc.olg:not(.open) .olgr{display:none}
.ohlc .olgh{display:flex;flex-wrap:wrap;align-items:center;gap:0 8px;min-height:20px;width:max-content;max-width:100%;padding:0 5px;border-radius:4px;
 background:rgba(11,12,14,.72);font-variant-numeric:tabular-nums}.ohlc .olgn{color:var(--oi-text);white-space:nowrap}
.ohlc .olgb i{font-style:normal;color:var(--oi-sub);margin-left:4px}.ohlc .olgb i:first-child{margin-left:0}
.ohlc .olgd{width:6px;height:6px;border-radius:50%;background:var(--oi-up);box-shadow:0 0 0 3px rgba(61,214,140,.15)}.ohlc .olgd[hidden]{display:none}
.ohlc .olgc{pointer-events:auto;display:inline-flex;align-items:center;gap:4px;height:18px;padding:0 5px;border:0;border-radius:4px;
 background:rgba(11,12,14,.72);color:var(--oi-sub);font:inherit;cursor:pointer}.ohlc .olgc[hidden],.ohlc .olgc b:empty{display:none}
.ohlc .olgc:hover{color:var(--oi-text)}.ohlc .olgc b{font-weight:500}
.ohlc .olgc svg{width:12px;height:12px;fill:none;stroke:currentColor;stroke-width:2}.ohlc:not(.open) .olgc svg{transform:rotate(180deg)}
@media (max-width:899px){.ohlc.olg .olgr,.ohlc.olg:not(.open) .olgr{display:flex;flex-wrap:wrap}.ohlc.olg .olgr>div{display:contents}.ohlc.olg .olgc{display:none}
 .ohlc.olg .olgb{flex-basis:100%}.ohlc.olg .ilg{padding:0 6px 0 5px;gap:4px;background:rgba(11,12,14,.94)}.ohlc.olg .lgn{color:var(--oi-sub)}
 .ohlc.olg .olv,.ohlc.olg #oiind3l .oli{display:none}.ohlc .ilg.act{height:32px}.ohlc .ilg.act button{width:32px;height:30px}.ohlc.olg .olgr:has(.act){row-gap:2px}}
.ohlc.rlg{top:0;left:12px}
.pna{position:absolute;z-index:3;right:90px;top:45%;color:var(--oi-sub);font-size:var(--oi-fs-sm);pointer-events:none}
.mdc[data-t=rsi]{cursor:pointer}
/* FRAMING 88, LOT 5: a tile opens its pane under the chart, marked while open (mock-ups v9b); a CVD Binance refused says
   « Not available » as its pane; on a computer the price keeps its height, each pane adds its own under it and the page
   grows and scrolls, the terminal's fixed frame left while a pane is open (`.oipg`, `chart_indicators.oiP5Size`) */
.mdc[role=button]{cursor:pointer}.mdc.sel,.mdc.sel.hot{background:var(--oi-raise);border-color:var(--oi-sub)}
.mdc .p5na{display:none}.mdc.p5no .p5na{display:inline}.mdc.p5no .mdw,.mdc.p5no .mdp,.mdc.p5no .mds{display:none}
/* THE DATES RIGHT UNDER THE PRICE WHILE A PANE IS OPEN (framing 92's open defect; Vincent, 2026-12-14: « je ne vois plus
   les dates qu'il faudrait coller sous le chart de prix »): the chart's one time axis, its crosshair's date with it, drawn
   between the price and the first pane. The library keeps its rows in order, the price first and the axis last, and
   inserts every pane before the axis; only the order they are drawn in changes (`.oiax`, `chart_indicators.oiP5Size`) */
.oiax table{display:flex;flex-direction:column}.oiax table>tr{order:2}
.oiax table>tr:first-child{order:0}.oiax table>tr:last-child{order:1}
/* THE LINE BETWEEN TWO PANES TAKEN OVER THE CHART'S WHOLE WIDTH: in a flex column its cell had none (0 px, 2026-12-22) */
.oiax table>tr{display:flex}.oiax table>tr>td[colspan]{flex:1}
/* ONE PANE ENLARGED (`oiP5Max`): its dates under it; a curve's hides what belongs to the price */
.oiax.oimx table>tr:last-child{order:3}
.oimx:not(.oimx0)>.ohlc:not(.p5lg):not(.rlg),.oimx:not(.oimx0)>.oitag,.oimx:not(.oimx0)>.oibox,.oimx:not(.oimx0)>.oipt,
.oimx:not(.oimx0) .oiheld,.oimx:not(.oimx0) .oiaim,.oimx:not(.oimx0) .oigrip,.oimx .oip5off{visibility:hidden!important}
.oimxb{position:absolute;z-index:7;display:flex;align-items:center;justify-content:center;width:24px;height:24px;padding:0;border:0;
 border-radius:4px;background:rgba(11,12,14,.8);color:var(--oi-sub);cursor:pointer}.oimxb:hover{background:var(--oi-chip);color:var(--oi-text)}
.oimxb svg{width:14px;height:14px;fill:none;stroke:currentColor;stroke-width:1.8}
@media (min-width:900px){.ohlc.p5lg .ilg{flex-wrap:nowrap;overflow:hidden}}
.ohlc.p5lg{left:12px;max-width:calc(100% - 84px);font-family:var(--oi-font)}
.ohlc .ilg em.na{color:var(--oi-sub)}.ohlc.rlg{font-size:var(--oi-fs-xs)}
/* ON A PHONE A PANE'S LEGEND HOLDS ON ONE LINE OVER ITS CURVE'S TOP (v9b-390): the width of the pane, its remove kept, show and
   settings in Indicators */
@media (max-width:899px){.ohlc.p5lg{max-width:calc(100% - 20px)}.ohlc.p5lg .ilg{flex-wrap:nowrap;white-space:nowrap;overflow:hidden}
}
/* THE RIGHT COLUMN'S TABS (framing 90, C26, mock-ups `asset-*-after.png`): two lines a row (`crow`), each a link to its
   asset (their style the account's tab's, `ui.CSS`) — the tables and the phone's lists not shown there; an empty tab
   says so in one line */
@media (min-width:900px){
 .tri .v6 .dpos .btabs{gap:18px}.tri .v6 .dpos .btabs button{font-size:var(--oi-fs-sm)}
 /* THE COUNTS AS THE MOCK-UPS (second review of 7f424033): « Positions 3 · Orders 2 · History 4 » in the column's width,
    never the trade card's margin (`market_page` `.tc`) */
 .tri .v6 .dpos .btabs .tc{margin:0 0 0 6px}
 .tri .v6 .dpos .bpanel:empty::before{content:attr(data-empty);display:block;padding:14px 0;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
}
@media (min-width:900px) and (max-height:599px){
 html:has(.page.tri.oipg),body:has(.page.tri.oipg){height:auto;overflow:visible}
 .wrap:has(.page.tri.oipg){height:auto}.page.tri.oipg>div[data-net]{height:auto}.tri.oipg .v6{height:auto}
 .tri.oipg .v6 .dgrid{height:auto;grid-template-rows:auto}
 .tri.oipg .v6 .dchart .chartcard,.tri.oipg .v6 .dchart .cmid{flex:none}
}
/* FRAMING 88, LOT 4: the Long / Short Position tool, TradingView's (`chart_position_tool`; its colours set by its script) */
.cpop .mgl{padding:6px 10px 2px;font-size:var(--oi-fs-xs);color:var(--oi-sub)}
.oipt{position:absolute;inset:0;z-index:5;pointer-events:none}.oipt [hidden]{display:none!important}
.oiptl{position:absolute;padding:2px 6px;border-radius:4px;color:var(--oi-text);font-size:var(--oi-fs-xs);line-height:16px;
 text-align:center;white-space:nowrap;font-variant-numeric:tabular-nums}
.oipth{position:absolute;width:12px;height:12px;margin:-6px 0 0 -6px;box-sizing:border-box;border:2px solid;border-radius:2px;
 cursor:ns-resize;touch-action:none;pointer-events:auto}.oipth.r{border-radius:50%}.oipth[data-k=w]{cursor:ew-resize}
.oipth[data-k=e]{cursor:move}@media (pointer:coarse){.oipth::before{content:"";position:absolute;inset:-16px}}
.oiptb,.oipts{position:absolute;display:flex;align-items:center;gap:2px;padding:3px;border:1px solid var(--oi-line2);
 border-radius:6px;background:var(--oi-chip);box-shadow:0 2px 8px rgba(0,0,0,.4);pointer-events:auto;white-space:nowrap}
.oiptb button{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;padding:0;border:0;
 border-radius:4px;background:none;color:var(--oi-text);cursor:pointer}.oiptb button:hover{background:var(--oi-line2)}
.oiptb button[aria-pressed=true]{color:var(--oi-blue)}.oiptb svg{width:18px;height:18px;fill:none;stroke:currentColor;
 stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}.oiptb .dsep{width:1px;height:18px;margin:0 3px;background:var(--oi-line2)}
.oiptb button.txt{width:auto;padding:0 10px;font:500 var(--oi-fs-xs) var(--oi-font)}
.oiptb .oisay{padding:0 6px;color:var(--oi-down);font-size:var(--oi-fs-xs)}.oiptb .oisay:empty{display:none}
.oipts{transform:translateX(-50%);gap:8px;padding:6px}.oipts label{display:flex;flex-direction:column;gap:2px;
 font-size:var(--oi-fs-xs);color:var(--oi-sub)}.oipts input{width:84px;padding:4px 6px;border:1px solid var(--oi-line2);
 border-radius:4px;background:var(--oi-raise);color:var(--oi-text);font:inherit;font-variant-numeric:tabular-nums}
.oiptdim .oiheld,.oiptdim .oiaim{opacity:.4}.oiptdim .oigrip{visibility:hidden}
@media (max-width:899px){.tfrow{padding:0 16px}.tfrow .tfbar{padding:0}}
/* THE TERMINAL (framing 74, lot 1; Vincent, 2026-11-27: « les blocs fixes, chacun défilant en lui-même, comme un
   terminal »): on a desktop the page fits the window — the top bar, then the list on the left (from 1 180 px), the
   asset's header on one line, its chart taking the height left, the tabs under it, the ideas and the ticket on the
   right — and each panel scrolls in itself; the page never does. A window under 760 px high scrolls as before (the
   chart would fall under 280 px — measured 2026-12-06 at 1280 × 680: a 145 px chart, its pane 116 px; the tabs keep
   250 px of a tall window, 30 % of a shorter one) */
@media (min-width:900px) and (min-height:600px){
 html:has(.page.tri),body:has(.page.tri){height:100%;overflow:hidden}
 body:has(.page.tri){padding-bottom:0}
 .wrap:has(.page.tri){height:100%;display:flex;flex-direction:column}
 .wrap:has(.page.tri)>.top{flex:none}
 .page.tri{flex:1;min-height:0}
 .page.tri>div[data-net]{height:100%;min-height:0}
 .tri .v6{height:100%;padding:0}
 /* THE TABS UNDER THE TICKET (framing 90, C26, Vincent 2026-12-09: « on les déplace sous le bloc de trade dans la colonne
    de droite […] pour gagner de la place au milieu »): the chart takes the whole height of the centre; the right
    column the ticket, then Positions, Orders and History in its flow, the whole column one scroll (review of bd317f9c,
    finding 1: the positions always reachable, however tall the ticket) */
 .tri .v6 .dgrid{height:100%;grid-template-columns:minmax(0,1fr) 312px;grid-template-rows:minmax(0,1fr);
  grid-template-areas:"chart side";column-gap:0}
 .tri .v6 .dgrid>*{align-self:stretch}
 .tri .v6 .dchart{display:flex;flex-direction:column;min-height:0;padding:0 16px}
 .tri .v6 .dchart .chartcard{flex:1;display:flex;flex-direction:column;min-height:0}
 .tri .v6 .dchart .cmid,.tri .v6 .dchart .chartbox{flex:1;min-height:0;height:auto}
 .tri .v6 .dright{align-self:stretch;min-height:0;overflow:auto;border-left:1px solid var(--oi-line)}
 .tri .v6 .dside{position:static;padding:14px 16px}
 .tri .v6 .dpos{border-top:1px solid var(--oi-line);padding:0 16px}
 .tri .v6 .dpos .btabs{position:sticky;top:0;z-index:2;margin-top:0;background:var(--oi-bg)}
 .tri .v6 .dpos .bpanel{padding-top:0}.tri .v6 .dpos .btabs button{padding:11px 0 9px}
 /* THE HEADER ON ONE LINE (Hyperliquid's, Rialto's): the asset, its Mark, its four facts */
 .tri .dh.pf{padding:10px 0}.tri .dh.pf .hrow{flex-wrap:nowrap;gap:12px 18px;--hg:18px}.tri .dh.pf .hrow .logo{width:32px;height:32px}
 .tri .dh.pf .name{font-size:var(--oi-fs-lg)}
 .tri .dh.pf .kst{display:flex;flex-wrap:wrap;flex:1;min-width:0;flex-basis:auto;gap:4px 16px;align-items:flex-end}
 .tri .dh.pf .kst em{font-size:var(--oi-fs-xs)}
 .tri .dh.pf .kst>div:first-child{grid-row:auto;align-self:auto}
 /* A TOAST NEVER OVER « PLACE ORDER » NOR A LINE'S GESTURE (criterion 8): at the top of the chart, centred */
 body:has(.page.tri) .oitoast{right:auto;left:calc((100vw - 312px) / 2);bottom:auto;top:72px;transform:translateX(-50%)}
}
@media (min-width:1180px) and (min-height:600px){
 .page.tri{grid-template-columns:280px minmax(0,1fr)}
 body:has(.page.tri) .oitoast{left:calc(280px + (100vw - 280px - 312px) / 2)}
 .tri .lp{position:static;max-height:none;height:100%;min-height:0}
}
/* FRAMING 88, LOT 2. THE CHART BAR AS TRADINGVIEW'S: favourites, their list, two types and theirs, Indicators */
.tvb{display:flex;align-items:center;gap:2px;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none}
.tvb .tfbar{display:flex;gap:2px;flex:none;width:auto}.tvb .tfx{order:9}.tri .tvb .tfbar button{text-transform:none;padding:0 8px}
.tvc,.ctb{display:inline-flex;align-items:center;justify-content:center;flex:none;width:28px;height:28px;border:0;border-radius:6px;
 background:none;color:var(--oi-sub);cursor:pointer}
.tvc svg{width:12px;height:12px;fill:none;stroke:currentColor;stroke-width:2}
.cti{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.6;vertical-align:middle;margin-right:8px}
.ctb .cti{margin:0}.ctb[aria-pressed="true"]{color:var(--oi-text);background:var(--oi-raise)}
.ctsep{border:0;border-top:1px solid var(--oi-line);margin:4px 8px}
/* FRAMING 106, LOT 3: THE INDICATORS DIALOG AND AN INDICATOR'S SETTINGS (the shots `indicators-1280`, `indicator-settings-1280`,
   `indicators-sheet-400`); sheets on a phone */
.i3d{color:var(--oi-text);font:500 var(--oi-fs-sm) var(--oi-font)}.i3d button{font:inherit;color:inherit;cursor:pointer}
.i3d svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round;flex:none}
.i3d button:focus-visible{outline:1px solid var(--oi-text);outline-offset:-1px}.i3d .hd{display:none}
.ilw{position:fixed;inset:0;z-index:1003;background:rgba(0,0,0,.55);display:flex;align-items:center;justify-content:center}
.ild,.i3d.sd{background:var(--oi-panel);border:1px solid var(--oi-line2);border-radius:10px;box-shadow:0 16px 48px rgba(0,0,0,.55);display:flex;flex-direction:column}
.ild{width:560px;height:min(600px,calc(100vh - 32px))}
.i3d.sd{position:fixed;z-index:1003;width:400px;left:calc(50% - 200px);top:max(16px,calc(50% - 270px));max-height:min(540px,calc(100vh - 32px))}
.i3d .dh{display:flex;align-items:center;flex:none;height:52px;padding:0 16px 0 20px}.i3d h2{flex:1;margin:0;font-size:var(--oi-fs-md);font-weight:600}
.i3d .dx{display:flex;align-items:center;justify-content:center;width:28px;height:28px;padding:0;border:0;border-radius:6px;background:none;color:var(--oi-sub)}
.i3d .dx:hover{background:var(--oi-hover);color:var(--oi-text)}.i3d .dn{display:none;border:0;padding:8px 0;background:none;font-size:var(--oi-fs-md);font-weight:600}
.iq{display:flex;align-items:center;gap:8px;flex:none;height:36px;margin:0 16px 8px;padding:0 10px;border:1px solid var(--oi-field);border-radius:6px}
.iq input{flex:1;min-width:0;border:0;padding:0;background:none;color:var(--oi-text);font:inherit;outline:none}.iq input::placeholder{color:var(--oi-dim)}
.il{flex:1;overflow:auto;padding-bottom:8px;overscroll-behavior:contain}.ih{padding:12px 20px 6px;color:var(--oi-sub);font-size:var(--oi-fs-xxs)}
.ir{display:flex;align-items:center;height:40px}.ir:hover,.ir:focus-within,.ir.hit{background:var(--oi-hover)}
.ir .is{display:flex;align-items:center;justify-content:center;width:46px;height:100%;padding:0 0 0 10px;border:0;background:none;color:transparent}
.ir:hover .is,.ir .is:focus-visible{color:var(--oi-sub)}.ir .is.on{color:var(--oi-text)}.ir .is.on svg{fill:currentColor}
.ir .ib{display:flex;align-items:center;gap:12px;flex:1;min-width:0;height:100%;padding:0 16px 0 0;border:0;background:none;text-align:left}
.ir .ib span{flex:1;white-space:pre;overflow:hidden;text-overflow:ellipsis}.ir .lo{color:var(--oi-sub)}.ir .lo b{color:var(--oi-text);font-weight:500}.ir span b{font-weight:500}
.ir em{min-width:20px;height:20px;padding:0 6px;box-sizing:border-box;border-radius:10px;background:var(--oi-chip);font-style:normal;font-size:var(--oi-fs-xxs);line-height:20px;text-align:center}
.ir .pl{display:none}.ir:hover .pl,.ir:focus-within .pl,.ir.hit .pl{display:block}
.i3d .st{display:flex;gap:20px;flex:none;height:36px;padding:0 20px;border-bottom:1px solid var(--oi-line2)}
.i3d .st button{position:relative;padding:0;border:0;background:none;color:var(--oi-sub)}.i3d .st .on{color:var(--oi-text)}
.i3d .st .on::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:var(--oi-text)}
.i3d .sb{flex:1;overflow:auto;padding:12px 20px}.i3d hr{height:1px;margin:8px 0;border:0;background:var(--oi-line2)}
.sr{display:flex;align-items:center;gap:10px;min-height:40px}.sr .sl{flex:1;color:var(--oi-sub)}.sr .sc{display:flex;align-items:center;gap:10px;flex:1;min-height:40px;cursor:pointer}
.sr input[type=checkbox]{appearance:none;flex:none;width:16px;height:16px;margin:0;border:1px solid var(--oi-check);border-radius:4px;background:none;cursor:pointer}
.sr input[type=checkbox]:checked{border-color:var(--oi-text);background:var(--oi-text) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16' fill='none' stroke='%230B0C0E' stroke-width='2'%3E%3Cpath d='M3.5 8.5l3 3 6-7'/%3E%3C/svg%3E") center/14px}
.sr .sf{height:30px;width:120px;box-sizing:border-box;padding:0 8px;border:1px solid var(--oi-line2);border-radius:6px;background:var(--oi-bg);color:var(--oi-text);font:inherit;
 font-variant-numeric:tabular-nums;color-scheme:dark}.sr .sc~.sf{width:76px}.sr .sf:focus{outline:none;border-color:var(--oi-text)}.sr .sf.bad{border-color:var(--oi-down)}.sr .sf:disabled{color:var(--oi-dim)}
.sr .sw{width:28px;height:22px;padding:3px;border:1px solid var(--oi-line2);border-radius:4px;background:none}.sr .sw i{display:block;height:100%;border-radius:2px}
.sr .sw.wd{display:flex;align-items:center;justify-content:center;width:44px}.sr .wd i,.pw i{width:24px;background:var(--oi-text);border-radius:0}
.sg{display:inline-flex;gap:2px;padding:2px;border-radius:8px;background:var(--oi-raise)}.i3d .sg button{height:28px;padding:0 14px;border:0;border-radius:6px;background:none;color:var(--oi-sub);font-size:var(--oi-fs-xs)}
.i3d .sg .on{background:var(--oi-chip);color:var(--oi-text)}.sr .po{flex:1;margin:0 0 0 24px}
.i3d .sf0{display:flex;align-items:center;gap:8px;flex:none;height:60px;padding:0 16px 0 20px;border-top:1px solid var(--oi-line2);font-size:var(--oi-fs-xs)}.i3d .sf0>i{flex:1}
.i3d .sf0 button{height:32px;padding:0 14px;border:1px solid var(--oi-line2);border-radius:6px;background:none}.i3d .sf0 .ok{border-color:var(--oi-text);background:var(--oi-text);color:var(--oi-bg)}
.i3d .sf0 .df{display:flex;align-items:center;gap:4px;padding:0;border:0}
.i3d .pp{position:absolute;z-index:2;padding:4px;border:1px solid var(--oi-line2);border-radius:8px;background:var(--oi-raise);box-shadow:0 8px 24px rgba(0,0,0,.5)}
.pp.pc{padding:10px}.pg{display:grid;grid-template-columns:repeat(6,24px);gap:6px}.i3d .pg button{width:24px;height:24px;padding:0;border:1px solid rgba(255,255,255,.12);border-radius:4px}
.i3d .pg .on{outline:2px solid var(--oi-text);outline-offset:1px}.po{display:flex;align-items:center;gap:8px;margin-top:12px;color:var(--oi-sub);font-size:var(--oi-fs-xs)}
.po input{flex:1;width:60px;accent-color:var(--oi-text)}.po b{width:36px;color:var(--oi-text);font-weight:500;text-align:right}
.i3d .pw button{display:flex;align-items:center;justify-content:center;width:56px;height:26px;border:0;border-radius:4px;background:none}
.i3d .pd button{display:block;width:100%;height:32px;padding:0 12px;border:0;border-radius:4px;background:none;text-align:left;white-space:nowrap}
.i3d .pw button:hover,.i3d .pw .on,.i3d .pd button:hover{background:var(--oi-hover)}
@media (max-width:899px){html.ilon{overflow:hidden}.ilw{align-items:flex-end}
 .ild,.i3d.sd{left:0;top:auto;bottom:0;width:100%;box-sizing:border-box;border-width:1px 0 0;border-radius:14px 14px 0 0}.ild{height:calc(100dvh - 24px)}.i3d.sd{max-height:70dvh}
 .i3d .hd{display:block;flex:none;width:36px;height:4px;margin:8px auto 4px;border-radius:2px;background:var(--oi-field)}
 .ild .dx{display:none}.ild .dn{display:block}.i3d .dh{height:48px;padding:0 16px}.i3d h2,.i3d .dn{font-size:var(--oi-fs-ph)}
 .iq{height:44px;margin:0 16px 4px}.iq input{font-size:var(--oi-fs-ph)}.ih{padding:14px 16px 6px;font-size:var(--oi-fs-sm)}
 .ir{height:48px;font-size:var(--oi-fs-ph)}.ir .is{width:42px;padding:0;color:var(--oi-dim)}.ir .pl{display:none!important}.ir.hit .pl{display:block!important}
 .i3d .sf0 button{height:40px}.sr{min-height:44px}.sr .sf{height:38px;font-size:var(--oi-fs-ph)}.sr .sw{width:40px;height:34px}.sr .sw.wd{width:52px}}
.tri .tvb .tfbar button.on{background:var(--oi-raise);color:var(--oi-text);border-radius:6px;font-weight:600}
.tvb .indb{border:0;padding:0 10px}
.tvs{flex:none;width:1px;height:18px;margin:0 4px;background:var(--oi-line)}
/* ON A PHONE THE BAR HOLDS IN ITS WIDTH: Indicators by its icon, as TradingView's app */
@media (max-width:899px){.tvb .indb{font-size:0;gap:0;padding:0 8px;border:0}.tvb .tvs{margin:0 2px}.tri .tvb .tfbar button{padding:0 7px}
 /* ON A PHONE THE LINE TYPE IN THE LIST ONLY, THE BAR'S LONG AND SHORT IN VIEW (framing 88, C1, the mock-up v8c 390) */
 .tvb .ctb[data-ct="line"]{display:none}}
.cpop .tvg{padding:10px 10px 4px;color:var(--oi-sub);font-size:var(--oi-fs-xs);text-transform:uppercase;letter-spacing:.04em}
.cpop .star{color:var(--oi-line)}.cpop .star.on{color:var(--oi-amber)}
.cpop [data-ct] b{visibility:hidden}.cpop [data-ct][aria-pressed="true"] b{visibility:visible}
.tfna{position:absolute;z-index:4;left:50%;top:12px;transform:translateX(-50%);padding:6px 10px;border-radius:8px;
 background:var(--oi-raise);color:var(--oi-text);font-size:var(--oi-fs-sm);pointer-events:none}
/* Market data's tab only where the column has no room */
@media (min-width:1180px){.btabs .mdt{display:none}}
.bpanel[data-panel="Market data"] .mdin{padding:10px 0 16px}
@media (max-width:899px){.bpanel[data-panel="Market data"] .mdin{padding:10px 16px 16px}}
/* THE HEADER ON ONE LINE WHERE ROOM IS SHORT (a phone, a desktop under 760 px high; Vincent, 2026-12-07 14:38 and 14:49):
   the asset, its Mark and its 24h change; its four other figures behind the chevron */
.kfold{display:none;flex:none;width:32px;height:32px;border:0;border-radius:8px;background:none;color:var(--oi-sub);cursor:pointer}
.kfold svg{width:14px;height:14px;fill:none;stroke:currentColor;stroke-width:2;transition:transform .15s}
.dh.kopen .kfold svg{transform:rotate(180deg)}
@media (max-width:899px),(min-width:900px) and (max-height:599px){
 .kfold{display:inline-flex;align-items:center;justify-content:center}
 .tri .dh.pf .hrow{flex-wrap:nowrap;align-items:center;gap:10px;--hg:10px}
 .tri .dh.pf .kst{display:flex;flex:1;justify-content:flex-end;min-width:0;gap:4px 16px;grid-template-columns:none}
 .tri .dh.pf .kst>div:not(:first-child){display:none}.tri .dh.pf .kst>div:first-child em{display:none}
 .tri .dh.pf .kst>div:first-child{grid-row:auto}
 .tri .dh.pf .nm{flex:none}.tri .dh.pf .kst>div:first-child b.big{white-space:nowrap}
 /* THE NAME YIELDS BEFORE THE PRICE (framing 90, lot 2): « -USD » hidden on a phone (above), then only a ticker that
    still does not fit cut with an ellipsis; its dex's badge and the side's pill whole, the price 30 px from it at least,
    as before the star */
 .tri .dh.pf .nm{flex:0 1 auto;min-width:0}.tri .dh.pf .name{min-width:0}.tri .dh.pf .name .pill{flex:none}
 .tri .dh.pf .name .nmt .tk{flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis}
 .tri .dh.pf .kst{margin-left:20px;flex:1 0 auto}
 .tri .dh.pf.kopen .kst{margin-left:0}
 /* UNFOLDED, THE ASSET'S LINE KEPT AS IT WAS, ITS FOUR FIGURES ON THE LINE UNDER IT, each label over its value
    (Vincent, 2026-12-09: « si je déplie le haut […] c'est trop moche »: label and value were run together, the chevron
    alone on a third line) */
 .tri .dh.pf.kopen .hrow{flex-wrap:wrap;row-gap:12px}.tri .dh.pf.kopen .kst{display:contents}
 .tri .dh.pf.kopen .kst>div:first-child{margin-left:auto}
 .tri .dh.pf.kopen .hrow::after{content:"";order:2;flex-basis:100%;height:0}
 .tri .dh.pf.kopen .kst>div:not(:first-child){display:flex;order:3;margin-right:14px}
}
/* ON A PHONE THE HEADER STAYS AT THE TOP (the mock-up `pdata`): out of the chart's box, so that it holds over the whole page */
@media (max-width:899px){
 .tri .v6 .dchart{display:contents}
 .tri .dh.pf{position:sticky;top:0;z-index:6;background:var(--oi-bg);padding:8px 16px}
 .tri .dh.pf .hrow>.logo,.tri .dh.pf .hrow>img,.tri .dh.pf .hrow>span:first-child{width:28px;height:28px;flex:none}
 .tri .dh.pf .name{font-size:var(--oi-fs-lg)}
}
/* AT 1 280 × 680 THE CHART TAKES THE FRAME'S HEIGHT (« donner plus de hauteur, plus de place au chart »): 488 px, the
   tabs under it reached by scrolling, the column scrolling alone */
@media (min-width:1180px) and (max-height:599px){
 .tri .chartbox{height:max(280px,calc(100vh - 192px))}
 .tri .dh.pf{padding:6px 0}
}
""" + market_data.CSS + FRAME_CSS + BAR_CSS
