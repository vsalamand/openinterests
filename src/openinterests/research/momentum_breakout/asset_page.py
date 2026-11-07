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

from . import chart, columns, ui
from .ui import h

D = Decimal
H4_MS = 4 * 3_600_000


# -- the header ----------------------------------------------------------------------------------------------------

def signal_line(strategy: "dict | None", now_ms: int) -> str:
    """A STRATEGY'S TRADE, UNDER THE HEADER (UX-M1 v2): its strategy and its signal's age — « Divergence fade · signal
    1 min ago · 47 h left » —, no end said where its version has none."""
    if not strategy:
        return ""
    from . import trade_view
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


def head(coin: str, f: "dict | None", *, side: "str | None" = None) -> str:
    """PUMP.FUN'S COIN HEADER: the asset and its pill while a trade holds it; Mark, live, with its 24h change; the 24h
    volume; the open interest; the funding per hour and its APR; the next funding's countdown — Hyperliquid pays every
    hour. A value not read: the placeholder."""
    pill = (f'<span class="pill side{" short" if side == "Short" else ""}">{h(side)}</span>' if side else "")
    if f is None:
        stats = ui.skeleton("div", cls="kst")
    else:
        ch = (f.get("price_change") or {}).get("24h")
        chg = ("" if ch is None else
               f'<span class="chg{" neg" if ch < 0 else ""}">{"↓" if ch < 0 else "↑"} {abs(ch).quantize(D("0.1"))}%</span>')
        fr = f.get("funding")
        fund = ("—" if fr is None else
                f'{"−" if fr < 0 else ""}{abs(fr * 100).quantize(D("0.0001"))}% '
                f'<span class="{"neg" if fr < 0 else "pos"}">({columns.pct(fr * 24 * 365 * 100)} APR)</span>')
        stats = (f'<div class="kst"><div><em>Mark</em><b class="big"><span data-px>{h(ui.price_text(f["mark"]))}</span> {chg}</b></div>'
                 f'<div><em>24h volume</em><b>{h(ui.money_short(f["volume"]))}</b></div>'
                 f'<div><em>Open interest</em><b>{h(ui.money_short(f["oi"]))}</b></div>'
                 f'<div><em>Funding</em><b>{fund}</b></div>'
                 f'<div><em>Next funding</em><b data-funding>—</b></div></div>')
    return (f'<div class="dh pf"><div class="hrow">{ui.logo(coin)}<div class="nm"><div class="name">'
            f'{ui.name(coin)}-USD{pill}</div></div>{stats}</div></div>')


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
        held.append({"price": stop, "title": "Stop", "color": "#ef5350", "name": named("Stop loss", "stop")})
    if target is not None:
        held.append({"price": target, "title": "Target", "color": "#26a69a", "name": named("Target", "target")})
    ref = entry or (float(price) if price is not None else (bars[-1]["close"] if bars else 1.0))
    return {"coin": coin, "mode": "pre", "bars": bars, "tf": "4H", "tf_s": 14400,
            "stop": stop if complete else None, "target": target if complete else None, "target_kind": "price",
            "entry": entry if complete else None, "entry_label": "Entry", "limit": None,
            #: THE BOX FROM THE CANDLE FORMING NOW, whatever candles the browser reads (none kept here)
            "from": now_ms // H4_MS * H4_MS // 1000, "dec": chart.price_decimals(D(str(ref))),
            "levels": [], "keys": [], "abc": [], "fills": [], "net": net, "held": held, "legend": True}


# -- the tabs ------------------------------------------------------------------------------------------------------

TABS = ("Data", "Position", "Orders", "History")
#: THE WORDS OF THE TWO STEPS (Vincent, 2026-11-02, on UX-M2: « Place order » rather than « Approve trade »): the
#: preparation is reviewed, then its order placed — market or limit, Hyperliquid's own word; a wait keeps its own
REVIEW, PLACE = "Review order", "Place order"


def tabs(panels: dict, *, active: str = "Data", counts=None) -> str:
    """THE TRADE UNDER THE CHART (Vincent, 2026-11-02, pump.fun's and Hyperliquid's coin page): Data · Position · Orders ·
    History, a count beside a tab that holds something; nothing written where there is nothing. The tabs stay beside
    the trade block (Vincent, 2026-11-05: never asked to remove them)."""
    counts = counts or {}
    bar = "".join(f'<button type="button" data-tab="{t}" class="{"on" if t == active else ""}">{t}'
                  + (f'<span class="tc">{counts[t]}</span>' if counts.get(t) else "") + "</button>" for t in TABS)
    body = "".join(f'<div class="bpanel" data-panel="{t}"{"" if t == active else " hidden"}>{panels.get(t, "")}</div>'
                   for t in TABS)
    return f'<div class="btabs">{bar}</div>{body}'


def data_tab(coin: str, f: "dict | None", *, oi_total, capture, cvd_pair: "str | None", books: "str | None") -> str:
    """DATA, A LIST (Vincent, 2026-11-02: the name on the left, the value on the right): every metric read now for this
    asset, in Markets' names and units — the spot CVD and the book's depth read by the browser from the public venues,
    as the trade page's Positioning reads them. Nothing written where nothing is read."""
    if f is None:
        return ""
    def sg(x):
        return ("+" if x >= 0 else "−") + f"{abs(x).quantize(D('0.1'))}%"
    def cls(x):
        return "pos" if x >= 0 else "neg"
    rows = []
    ch = (f.get("price_change") or {}).get("24h")
    if ch is not None:
        rows.append(("Price % · 24h", f'<b class="{cls(ch)}">{sg(ch)}</b>'))
    vc = (f.get("volume_change") or {}).get("24h")
    if vc is not None:
        rows.append(("Volume % · 24h", f'<b class="{cls(vc)}">{sg(vc)}</b><i>{h(ui.money_short(f["volume"]))}</i>'))
    rows.append(("Open interest $", f'<b>{h(ui.money_short(f["oi"]))}</b>'
                 + (f'<i>{columns.pct(f["oi"] / oi_total * 100)} of all</i>' if oi_total else "")))
    oc = (f.get("oi_change") or {}).get("24h")
    if oc is not None:
        rows.append(("Open interest % · 24h", f'<b class="{cls(oc)}">{sg(oc)}</b>'))
    fr = f.get("funding")
    if fr is not None:
        rows.append(("Funding rate %", f'<b class="{cls(fr)}">{"−" if fr < 0 else ""}{abs(fr * 100).quantize(D("0.0001"))}%/h</b>'
                                       f'<i>{columns.pct(fr * 24 * 365 * 100)}/yr</i>'))
    #: CVD SPOT, THE SAME NUMBER AS MARKETS' COLUMN (one thing, one place): the facts pass's, in the column's words;
    #: the browser's own read only without it
    cv, share = (f.get("spot_cvd") or {}).get("24h"), (f.get("spot_cvd_pct") or {}).get("24h")
    if cv is not None:
        rows.append(("CVD Spot $ · 24h", f'<b class="{cls(cv)}">{h(columns.value_text("spot_cvd", cv))}</b><i>'
                     + (f'{h(columns.value_text("spot_cvd_pct", share))} of volume · ' if share is not None else "")
                     + "Binance</i>"))
    elif cvd_pair:
        rows.append(("CVD Spot $ · 24h", f'<b class="oi-sk" data-sk="cvd" data-pair="{h(cvd_pair)}" aria-busy="true"></b>'))
    if books:
        rows.append(("OB depth ±5%", f'<b class="oi-sk" data-sk="book" data-books="{h(books)}" aria-busy="true"></b>'))
    #: THE INDICATORS AFTER THE FLOWS, as the validated mock-up (a6)
    for m, label in (("rsi", "RSI 14 · 4H"), ("adx", "ADX 14 · 4H")):
        x = (f.get(m) or {}).get("4h")
        if x is not None:
            rows.append((label, f"<b>{x.quantize(D('0.1'))}</b>"))
    at = (capture or {}).get("t_ms")
    return ('<div class="clist">' + "".join(f'<div class="cr"><span>{k}</span><span class="cv">{v}</span></div>'
                                            for k, v in rows)
            + (f'<div class="cfoot">Updated {ui.paris(at)}</div>' if at else "") + "</div>")


# -- the trade panel, a preparation ----------------------------------------------------------------------------------

def _hr(k: str, v: str, cls: str = "", attrs: str = "") -> str:
    return f'<div class="hr"{attrs}><span>{k}</span><b class="{cls}">{v}</b></div>'


DASH = '<span class="dash">—</span>'


#: THE MENU'S CHEVRON, DRAWN, CENTRED ON ITS PRICE (Vincent's test, 2026-11-03: « la petite icône n'est pas alignée »)
CHEV = ('<svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" '
        'stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')


def prepare_panel(state: dict) -> str:
    """THE TRADE PANEL OF A PREPARATION (§0quinquies.8; arbitrages B, C, F): Long · Short; Market buy · Limit buy (sell
    for a short); Entry, Stop and Target, each a menu that shows its price alone, « Set › » until it is set; RR, Risk,
    At the stops after, Size, Leverage, « — » until the prices are set (C); for a limit, what ends it; Review order,
    disabled with its reason until the order can be proposed."""
    d = state.get("draft") or {}
    short, limit = d.get("direction") == "short", d.get("kind") == "limit"
    a, b = ("Market sell", "Limit sell") if short else ("Market buy", "Limit buy")
    side = (f'<div class="lsx"><button type="button" data-set="direction" data-v="long" class="{"" if short else "l"}">Long</button>'
            f'<button type="button" data-set="direction" data-v="short" class="{"s" if short else ""}">Short</button></div>')
    kind = (f'<div class="side{" sh" if short else ""}"><button type="button" data-set="kind" data-v="market" '
            f'aria-pressed="{"false" if limit else "true"}">{a}</button><button type="button" data-set="kind" data-v="limit" '
            f'aria-pressed="{"true" if limit else "false"}">{b}</button></div>')

    def menu(key: str, value) -> str:
        if not value:
            return f'<button type="button" class="set" data-menu="{key}">Set<i>›</i></button>'
        frm = d.get(f"{key}_from")
        return (f'<button type="button" class="eb" data-menu="{key}" data-v="{h(value)}"'
                + (f' data-from="{h(frm)}"' if frm else "") + ' aria-expanded="false">'
                f'{h(ui.price_text(D(value)))}<i>{CHEV}</i></button>')
    if state.get("not_traded"):
        #: A MARKET THE ORDER'S NETWORK DOES NOT TRADE (D1, Vincent 2026-11-07: « laisser le bloc de trade, en grisé » ;
        #: « sur le bouton Place order qu'il faut mettre le texte de blocage »): the block as it is, closed — its sides,
        #: no price to open, every figure « — » — and its press says why
        from . import network
        shut = lambda x: x.replace('<button type="button" data-set', '<button type="button" disabled data-set')  # noqa: E731
        rows = "".join(_hr(k, DASH) for k in (("Entry",) if limit else ()) + ("Stop", "Target", "RR", "Risk", "Size",
                                                                              "Leverage"))
        return (f'<div class="tb prep off" id="oiprep" data-coin="{h(state["coin"])}">{shut(side)}{shut(kind)}{rows}'
                f'<div class="bact"><div class="decide"><div class="row2"><button type="button" class="go" disabled>'
                f'Not traded on {h(network.where())}</button></div></div></div></div>')
    fig = state.get("figures") or {}
    q = fig.get("quote") or {}
    out = side + kind
    #: A MARKET HAS NO ENTRY LINE (Vincent on the C2 page, 2026-11-05: « on dit juste qu'on achète au prix actuel »):
    #: Market buy says it; its fill is the book's at the press, not a figure to show — its RR (≈) and Risk (≤) say the rest
    if limit:
        out += _hr("Entry", menu("entry", d.get("entry")), attrs=' data-row="entry"').replace('class="hr"', 'class="hr ef"', 1)
    out += _hr("Stop", menu("stop", d.get("stop")), attrs=' data-row="stop"').replace('class="hr"', 'class="hr ef"', 1)
    out += _hr("Target", menu("target", d.get("target")), attrs=' data-row="target"').replace('class="hr"', 'class="hr ef"', 1)
    est = "≈ " if q and not limit else ""
    out += _hr("RR", est + h(fig.get("rr")) if fig.get("rr") and fig.get("rr") != "—" else DASH)
    #: A MARKET'S RISK AT ITS CEILING (≤): what the Profile bounds
    out += _hr("Risk", ("≤ " if est else "") + h(fig["risk"]) if fig.get("risk") else DASH)
    #: SHOWN ONLY WHEN IT SAYS SOMETHING (§0octies): another position's stop
    if fig.get("after"):
        out += _hr("At the stops after", h(fig["after"]))
    out += _hr("Size", f'{h(fig["qty"])} {h(ui.short(state["coin"]))} · {est}{h(fig["value"])}' if fig.get("qty") else DASH)
    out += _hr("Leverage", f'{int(fig["lev"])}× isolated' if fig.get("lev") else DASH)
    why = state.get("why")
    ready = bool(fig.get("qty")) and not why
    #: ONE PRESS SENDS THE FIGURES SHOWN (§0septies.2, §0octies): the quote named; without one, nothing to press
    press = (f'data-go="place" data-quote="{h(q["id"])}"' if q.get("id") else 'data-go="place"')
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
    return f'<div class="tb prep" id="oiprep" data-coin="{h(state["coin"])}"{data}{requote}>{out}{go}</div>'


# -- the trade panel, Approve then Confirm --------------------------------------------------------------------------

def _rr_text(entry, stop, target) -> str:
    if entry is None or stop is None or target is None or entry == stop:
        return "—"
    from decimal import ROUND_HALF_UP
    return str((abs(D(str(target)) - D(str(entry))) / abs(D(str(entry)) - D(str(stop)))).quantize(D("0.1"), ROUND_HALF_UP))


def _usd(x, *, sign: bool = False) -> str:
    from decimal import ROUND_HALF_UP
    q = D(str(x)).quantize(D("0.01"), ROUND_HALF_UP)
    return ("−" if q < 0 else "+" if sign and q > 0 else "") + f"${abs(q):,}"


def _quote_lines(q: dict, m: dict, coin: str) -> dict:
    """A QUOTE'S LINES as the block shows them (§0octies): a limit at its price; a Market's RR at the book's estimate (≈),
    its risk at the ceiling (≤) — its entry not shown; the size, the leverage."""
    limit = m.get("kind") == "limit"
    lim, qty = D(str(q["limit_px"])), D(str(q["qty"]))
    est = D(str(q.get("book") or q["limit_px"]))
    at = lim if limit else est
    return {"Entry": ui.price_text(lim),
            "RR": ("" if limit else "≈ ") + _rr_text(at, m.get("stop"), m.get("target")),
            "Risk": ("" if limit else "≤ ") + (_usd(q["risk_usd"]) if q.get("risk_usd") else "—"),
            "Size": f"{qty.normalize():f} {ui.short(coin)} · {'' if limit else '≈ '}${(qty * at).quantize(D(1)):,}",
            "Leverage": f'{int(q["leverage"])}× isolated' if q.get("leverage") else "—"}


def _chg_hr(k: str, new: str, old: "str | None" = None) -> str:
    """A LINE, ITS NEW VALUE MARKED when it differs from the one shown before (amber, the former struck)."""
    if old is None or old == new:
        return _hr(k, h(new))
    return f'<div class="hr chg"><span>{k}</span><b><s>{h(old)}</s>{h(new)}</b></div>'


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
    rows += _hr("Entry", h(card.get("entry") or "—") if limit else ui.skeleton("span", attrs=" data-px"))
    rows += _hr("Stop", h(card.get("stop") or ui.price_text(D(m["stop"])) if m.get("stop") else "—"))
    rows += _hr("Target", h(ui.price_text(D(m["target"]))) if m.get("target") else DASH)
    rows += _hr("RR", h(m.get("rr") or "—"))
    rows += _hr("Risk", h(card.get("risk") or "—"))
    rows += _hr("At the stops after", h(card["after"]) if card.get("after") else DASH)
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
    return (f'<div class="tb prep conf" id="oiprep" data-coin="{h(state["coin"])}" data-plan="{h(state["plan_id"])}">'
            f'{rows}{go}</div>')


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
    for k in ("RR", "Risk", "Size", "Leverage"):
        rows += _chg_hr(k, now[k], was.get(k))
    why = state.get("refusal")
    go = ('<div class="bact"><div class="decide">' + (f'<div class="why">{h(why)}</div>' if why else "")
          + f'<div class="row2"><button type="button" class="go" data-go="confirm" data-quote="{h(q["id"])}"'
          + (" disabled" if why else "") + f">{PLACE}</button></div>"
          + '<button type="button" class="pcancel" data-go="cancel">Cancel</button></div></div>')
    limit = m.get("kind") == "limit"
    mk, lk = ("Market sell", "Limit sell") if short else ("Market buy", "Limit buy")
    side = (f'<div class="lsx"><button type="button" class="{"" if short else "l"}" disabled>Long</button>'
            f'<button type="button" class="{"s" if short else ""}" disabled>Short</button></div>'
            f'<div class="side{" sh" if short else ""}"><button type="button" aria-pressed="{"false" if limit else "true"}" '
            f'disabled>{mk}</button><button type="button" aria-pressed="{"true" if limit else "false"}" disabled>{lk}</button></div>')
    return (f'<div class="tb prep conf" id="oiprep" data-coin="{h(coin)}" data-plan="{h(state["plan_id"])}">'
            f'{side}{rows}{go}</div>')


# -- the permanent trade block (manual trade mandate §0septies.3, §0octies) -----------------------------------------

def _eb(key: str, value, words: str) -> str:
    return (f'<button type="button" class="eb" data-menu="{key}" data-v="{h(str(value))}" aria-expanded="false">'
            f'{words}<i>{CHEV}</i></button>')


def _ehr(k: str, v: str, cls: str = "") -> str:
    """A line whose value is a gesture (the stop's or the Target's price): the preparation's editable line."""
    return f'<div class="hr ef{(" " + cls) if cls else ""}" data-row="{k.lower()}"><span>{k}</span><b>{v}</b></div>'


def _sized(q: D) -> str:
    return f"{q.normalize():f}"


def _stop_mark(b: dict, held: D) -> str:
    """WHAT THE EXCHANGE HOLDS AS STOPS, as the decision needs it (§0septies.3, §0octies): ✓ when the position is
    covered; in amber, covered in part or not at all, and every order named when more than one rests (the entry's
    attached stop beside the trader's own while the limit fills)."""
    own = [D(x) for x in b.get("stop_sizes") or ()]
    att = [D(x) for x in b.get("attached_sizes") or ()]
    if not own:
        return '<em class="amb">not resting</em>'
    sizes = sorted(own + att, reverse=True)
    many = f' · {len(sizes)} orders: {" + ".join(_sized(x) for x in sizes)}' if len(sizes) > 1 else ""
    covered = min(sum(own), held)
    if covered < held:
        return f'<em class="amb">✓ {_sized(covered)} of {_sized(held)}{many}</em>'
    return f'<em class="{"amb" if many else "ok"}">✓{many}</em>'


def _target_mark(b: dict) -> str:
    return '<em class="ok">✓</em>' if b.get("sale") else '<em class="amb">not resting</em>'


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
    covered = sum(own, D(0))
    #: THE RISK ENGAGED (§0octies): the quantity held to the stop that rests
    risk = size * abs(entry - stop) if stop is not None else None
    #: THE TRADE'S R (§0octies): the quantity held at its initial stop — while the limit fills, after a reduce; a stop
    #: moved changes the risk, never the R
    first = D(b["initial_stop"]) if b.get("initial_stop") else stop
    unit = size * abs(entry - first) if first is not None else None

    def r_of(x):
        #: THE PRODUCT'S R, ROUNDED AS EVERYWHERE ELSE (`market.r_text`)
        from .market import r_text
        return "" if unit is None or unit <= 0 else r_text(x / unit)

    def unbounded(q):
        """No figure the exchange does not hold (independent review of C2): no stop resting, or one covering a part."""
        if not own:
            return '<em class="amb">no stop resting</em>'
        if covered < q:
            return f'<em class="amb">covers {_sized(covered)} of {_sized(q)}</em>'
        return None

    def to_stop(q, at, proposed=False):
        if not proposed and unbounded(q):
            return unbounded(q)
        if at is None:
            return '<em class="amb">no stop resting</em>'
        if mark is None:
            return ui.skeleton("span")                  # the price not read: unknown, never « no stop »
        x = sign * q * (at - mark)
        return f"{_usd(x)} · {r_of(x)}"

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
        out += f'<div class="hr"><span>P&amp;L</span><b class="{pnl[3]}">{v}</b></div>'
    if kind in ("stop", "reduce"):
        out += (f'<div class="hr chg"><span>To the stop</span><b><s>{to_stop(size, stop)}</s>'
                f'{to_stop(new_size, new_stop, proposed=True)}</b></div>')
    else:
        out += f'<div class="hr"><span>To the stop</span><b class="neg">{to_stop(size, stop)}</b></div>'
    out += _hr("Entry", h(ui.price_text(entry)))
    if kind == "stop":
        out += _ehr("Stop", _eb("stop", new_stop, f"<s>{h(ui.price_text(stop))}</s>{h(ui.price_text(new_stop))}"), "chg")
    else:
        out += _ehr("Stop", (_eb("stop", stop, h(ui.price_text(stop))) if stop is not None else DASH) + " " + _stop_mark(b, size))
    if kind == "target":
        out += _ehr("Target", _eb("target", new_target, f"<s>{h(ui.price_text(target))}</s>{h(ui.price_text(new_target))}"), "chg")
    else:
        out += _ehr("Target", (_eb("target", target, h(ui.price_text(target))) if target is not None else DASH)
                    + " " + _target_mark(b))
    out += _chg_hr("RR", _rr_text(entry, new_stop, new_target), _rr_text(entry, stop, target) if kind in ("stop", "target") else None)
    new_risk = new_size * abs(entry - new_stop) if new_stop is not None else None
    if kind in ("stop", "reduce"):
        out += _chg_hr("Risk", _usd(new_risk) if new_risk is not None else "—", _usd(risk) if risk is not None else "—")
    else:
        out += _hr("Risk", unbounded(size) or (h(_usd(risk)) if risk is not None else DASH))
    planned = f" of {_sized(D(part['qty']))}" if part else ""
    size_text = lambda q: f"{_sized(q)}{planned} {coin} · ${(q * entry).quantize(D(1)):,}"     # noqa: E731
    out += _chg_hr("Size", size_text(new_size), size_text(size) if kind == "reduce" else None)
    #: THE LEVERAGE HYPERLIQUID HOLDS (§0octies), never the preparation's; not read, the placeholder
    out += _hr("Leverage", h(f'{b["leverage"]}× {"cross" if b.get("cross") else "isolated"}') if b.get("leverage")
               else ui.skeleton("span"))
    if part:
        rest, px = D(part["rest"]), D(part["px"])
        extra = f" · +{_usd(rest * abs(px - stop))} risk" if stop is not None else ""
        out += _hr("Order", h(f"{_sized(rest)} at {ui.price_text(px)}{extra}"), attrs=' data-q="order"')
    for e in pend.get("estimates") or ():
        out += _hr(h(e[0]), h(e[1]), e[2])
    if state.get("anomaly"):
        at, said = state["anomaly"]
        #: THE PAGE NAMES THE TRADE AND THE NETWORK ALREADY: the alert's own words
        said = _re.sub(r"^#\d+ [^·]+ · ", "", said)
        said = _re.sub(r" · (Testnet|Mainnet)$", "", said)
        out += f'<div class="cif anom"><em class="amb">{h(ui.paris(at))} · {h(said)}</em></div>'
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
        acts = [("reduce", "Reduce")]
        if part and state.get("cancel"):
            acts.append(("cancel-rest", "Cancel the rest"))
        last = '<button type="button" class="cl" data-go="close">Close position</button>'
    elif state.get("say"):
        out += f'<div class="cif">{h(state["say"])}</div>'
    return out, acts, last


def _block_on_book(state: dict) -> "tuple[str, str]":
    """AN ORDER ON THE BOOK, ITS PLAN WHOLE (§0septies.3): Entry, Stop and Target at fill, RR, Risk, Size, Leverage,
    what ends it; Cancel order."""
    t = state.get("trade") or {}
    out = _hr("Entry", h(ui.price_text(D(str(t["limit"])))) if t.get("limit") else DASH)
    out += _hr("Stop", (h(ui.price_text(D(str(t["stop"])))) + " <em>at fill</em>") if t.get("stop") else DASH)
    out += _hr("Target", (h(ui.price_text(D(str(t["target"])))) + " <em>at fill</em>") if t.get("target") else DASH)
    out += _hr("RR", h(t.get("rr") or "—"))
    out += _hr("Risk", h(state.get("risk") or "—"))
    out += _hr("Size", h(state.get("size") or "—"))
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
SUMMARY_ROWS = ("P&L", "To the stop", "Size", "Leverage")
#: THE POSITION TAB'S COLUMNS (Hyperliquid's positions table)
POSITION_COLS = ("P&L", "Entry", "Stop", "Target", "To the stop", "Size")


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
    if panel == "prepared" and not state.get("is_strategy"):
        title = f"{side} · order on the book"
        out, last = _block_on_book(state)
    elif panel == "filled" and state.get("held") and not state.get("is_strategy"):
        partial = state["held"].get("partial")
        title = f"{side} · partly filled" if partial else side
        out, acts, last = _block_position(state)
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
        if state.get("say"):
            out += f'<div class="cif">{h(state["say"])}</div>'
    if state.get("anomaly") and not (panel == "filled" and state.get("held") and not state.get("is_strategy")):
        at, said = state["anomaly"]
        out += f'<div class="cif anom"><em class="amb">{h(ui.paris(at))} · {h(said)}</em></div>'
    lst = "".join(f'<button type="button" class="act" data-wz="{k}">{h(w)}<i>›</i></button>' for k, w in acts)
    held = state.get("held") or {}
    data = (f' data-net="test" data-kind="held" data-dir="{h((state.get("trade") or {}).get("direction") or "long")}"'
            f' data-entry="{h(held["held"]["entry"])}"'
            f' data-size="{h(held["held"]["size"])}" data-risk="{h(_live_risk(held))}"'
            + (f' data-carry="{h(held["held"]["carry"])}"' if held["held"].get("carry") else "")) if held.get("held") else ""
    return (f'<div class="tb prep sumr" id="oiprep" data-coin="{h(state["coin"])}" data-plan="{plan}"{data}>'
            f'<div class="sumh">{h(title)}</div>{out}' + (f'<div class="acts">{lst}</div>' if lst else "")
            + (f'<div class="row2">{last}</div>' if last else "") + "</div>")


def _table(cols) -> str:
    """ONE TABLE PER TAB, HYPERLIQUID'S: a column per figure on a desktop; on a phone, the same figures as a list."""
    head = "".join(f'<span class="th">{h(k)}</span>' for k, _v, _c in cols)
    cells = "".join(f'<span class="td {c}">{v}</span>' for _k, v, c in cols)
    return (f'<div class="ptab" style="--n:{len(cols)}">{head}{cells}</div>'
            '<div class="ptabm">' + "".join(_hr(h(k), v, c) for k, v, c in cols) + "</div>")


def orders_tab(state: dict) -> str:
    """ORDERS: the limit on the book — its type, its price, its stop and Target « at the fill », RR, risk, size; a part
    filled, its rest still on the book beside the position (independent review of UX-M2, objection 3): its price, the
    quantity filled and the quantity left, « Cancelling » once its cancel is asked."""
    part = ((state.get("held") or {}).get("partial")) if state.get("panel") == "filled" else None
    if part:
        m = state.get("trade") or {}
        unit = ui.short(state.get("coin") or m.get("instrument") or "")
        filled = D(part["qty"]) - D(part["rest"])
        return _table([("Type", "Limit sell" if m.get("direction") == "short" else "Limit buy", ""),
                       ("Price", h(ui.price_text(D(part["px"]))), ""),
                       ("Filled", f"{filled.normalize():f} {h(unit)}", ""),
                       ("Left", f"{D(part['rest']).normalize():f} {h(unit)}", ""),
                       ("Status", "Cancelling" if part.get("cancelling") else "Resting", "")])
    if state.get("panel") != "prepared" or not state.get("cancel") and "cancelling" not in (state.get("head") or ""):
        return ""
    m, card = state.get("trade") or {}, state.get("card") or {}
    short = m.get("direction") == "short"
    plain = lambda v: _re.sub(r" · (at the fill|limit)$", "", v or "—")          # noqa: E731
    return _table([("Type", "Limit sell" if short else "Limit buy", ""), ("Entry", h(plain(card.get("entry"))), ""),
                   ("Stop at fill", h(plain(card.get("stop"))), ""), ("Target at fill", h(plain(card.get("target"))), ""),
                   ("RR", h(m.get("rr") or "—"), ""), ("Risk", h(state.get("risk") or "—"), ""),
                   ("Size", h(state.get("size") or "—"), "")])


def position_tab(state: dict) -> str:
    """POSITION: Hyperliquid's positions table — its gestures stay the panel's, never repeated here."""
    rows = _held_rows(state, POSITION_COLS)
    if not rows:
        return ""
    by = {r[0]: r for r in rows}
    return _table([(k, _re.sub(r"\s*·\s*<span data-pct>.*?</span>", "", by[k][1]).strip(), by[k][3])
                   for k in POSITION_COLS if k in by])


# -- the page ------------------------------------------------------------------------------------------------------

def history_tab(rows: list, *, chosen: "int | None" = None) -> str:
    """HISTORY (UX-M1 t8c): the asset's closed trades, newest first — Closed, Side, Size, Entry, Exit, Net, R, Held; the
    trade opened from the Journal first and marked, the others after it."""
    if not rows:
        return ""
    rows = sorted(rows, key=lambda r: (r["number"] != chosen, -r["at_ms"]))
    cols = ("Closed", "Side", "Size", "Entry", "Exit", "Net", "R", "Held")
    head = "".join(f'<span class="th">{c}</span>' for c in cols)
    cells = ""
    phone = ""
    for k, r in enumerate(rows):
        sel = " sel" if chosen is not None and r["number"] == chosen else ""
        from .market import paris_day
        vals = (paris_day(r["at_ms"]).rsplit(" ", 1)[0], r["side"], r["size"], r["entry"], r["exit"], r["net"], r["r"], r["held"])
        cells += "".join(f'<span class="td{sel}{" s0" if sel and i == 0 else ""}{" " + r["tone"] if i in (5, 6) and not sel else ""}">'
                         f'{h(v)}</span>' for i, v in enumerate(vals))
        #: ON A PHONE (UX-M1 t8c): the trade chosen as a card, figure by figure; the others one line each
        if sel or chosen is None and k == 0:
            phone += (f'<div class="hcard{sel}">' + "".join(_hr(c, h(v), r["tone"] if c in ("Net", "R") else "")
                                                             for c, v in zip(cols, vals)) + "</div>")
        else:
            phone += (f'<div class="hrow"><span>{h(vals[0])} · {h(vals[1])}</span>'
                      f'<b class="{r["tone"]}">{h(vals[5])} · {h(vals[6])}</b></div>')
    return f'<div class="ptab hist" style="--n:8">{head}{cells}</div><div class="ptabm">{phone}</div>'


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
    return p


def page(coin: str, *, capture, bases, config, origin: "int | None", states: dict, hrefs: dict, state: dict,
         candles: list, now_ms: int, net: str, cvd_pair=None, books=None, history=(), trade=None, extra=None,
         left=None, off=frozenset()) -> str:
    """THE ASSET'S PAGE: its origin column on the left (`origin`, a Markets column; the first without), the centre —
    header, chart, tabs —, the trade panel on the right. `left`: `(table, per_market)` kept by the caller while the
    capture, the bases and the facts hold."""
    table, per = left if left is not None else (columns.facts(capture, bases, extra), None)
    cfg = config or columns.default()
    i = origin if origin is not None and 0 <= origin < len(cfg["columns"]) else 0
    #: THE LEFT PANE WORKS AS MARKETS' COLUMN (Vincent's test, 2026-11-03: « on ne peut pas renommer, les filtres ne
    #: marchent pas »): Markets' script, this one column, its next rows on scroll
    #: AT THE PRICE OF THE ORDER'S NETWORK (review 44, D1: Mainnet's $77,546 beside the header's Testnet $76,629)
    #: A MARKET THE ORDER'S NETWORK DOES NOT TRADE (`off`, D1): its row at the main network's price
    left = ('<aside class="lp"><div class="board">' + columns.column(table, cfg["columns"][i], states=states, hrefs=hrefs,
                                                                     index=i, here=coin, net=net, off=off)
            + "</div>" + columns.data(table, cfg, states=states, hrefs=hrefs, only=i, here=coin, net=net, per=per,
                                      off=off)
            + "</aside>")
    #: ITS PAGE TOO: header, block and chart at the main network's prices, one source (D1)
    if coin in off:
        net = "main"
    f = table.get(coin)
    #: AN ORDER WITHOUT A POSITION IS « Order » (§0septies.4), in the header as in Markets
    side = ("Order" if states.get(coin) == "Order" or (state.get("panel") == "prepared" and not state.get("is_strategy"))
            else states.get(coin) if states.get(coin) in ("Long", "Short")
            else _side_word(state) if state.get("panel") in ("prepared", "filled") else None)
    p = chart_payload(coin, state, candles, now_ms=now_ms, net=net)
    oi_total = sum((x["oi"] for x in table.values() if x.get("oi") is not None), D(0))
    from .market import chart_html
    orders, position, hist = orders_tab(state), position_tab(state), history_tab(list(history), chosen=trade)
    #: OPENED FROM THE JOURNAL, ITS HISTORY FIRST (independent review, objection 3): the trade chosen, marked
    active = ("History" if trade is not None and hist else "Position" if position else "Orders" if orders else "Data")
    below = tabs({"Data": data_tab(coin, f, oi_total=oi_total, capture=capture, cvd_pair=cvd_pair, books=books),
                  "Orders": orders, "Position": position, "History": hist}, active=active,
                 counts={"Orders": 1 if orders else 0, "Position": 1 if position else 0, "History": len(history)})
    #: ON A PHONE: the header and the chart, the trade panel, then the tabs (UX-M1, a6); on a desktop the tabs under
    #: the chart, the panel beside them
    #: FROM THE JOURNAL, ON A PHONE, THE TRADE CHOSEN BEFORE A NEW PREPARATION (UX-M1 t8c; objection 4): its History
    #: then the panel; from anywhere else the panel first (a6)
    first = " hfirst" if active == "History" else ""
    body = (left + f'<div data-net="{h(net)}" data-coin="{h(coin)}"><div class="v6"><div class="dgrid{first}">'
            f'<div class="dchart">{head(coin, f, side=side)}{signal_line(state.get("strategy"), now_ms)}{chart_html(p)}</div>'
            f'<div class="dside">{panel(state)}</div><div class="dpos">{below}</div></div></div></div>'
            #: ON A PHONE, THE PANEL'S ACT STAYS IN REACH (mandate §7, criterion 3; UX-M1 a9): once its button leaves the
            #: screen, the same button at the bottom, above the tabs — the same press, never another
            #: A NAVIGATION, NEVER THE SEND (§0octies, A): it brings the block back on screen
            + '<div class="adock" hidden><button type="button" class="go nav">Go to order ↑</button></div>'
            + f"<script>{SCRIPT}</script>")
    return ui.shell(f"{ui.short(coin)}", "Markets", body, wide=True).replace('<div class="page wide">',
                                                                            '<div class="page wide tri">', 1)


#: THE PAGE'S SCRIPT: the tabs; the preparation's gestures — Long · Short, Market · Limit, a price's menu (« Type a
#: price », then its sheet: Cancel · Save) — kept by the desk (`/api/asset/prepare`), then the page read again
SCRIPT = r"""(function(){
document.querySelectorAll(".btabs [data-tab]").forEach(function(b){b.addEventListener("click",function(){
  document.querySelectorAll(".btabs [data-tab]").forEach(function(x){x.classList.toggle("on",x===b);});
  document.querySelectorAll("[data-panel]").forEach(function(p){p.hidden=p.dataset.panel!==b.dataset.tab;});});});
var P=document.getElementById("oiprep");if(!P)return;var coin=P.dataset.coin;
var G=P.querySelector(".go"),K=document.querySelector(".adock"),KB=K&&K.querySelector("button"),IO=null;
//: THE PREPARATION ANSWERS IN PLACE (Vincent's screen recording, 2026-11-03): the tap busy at once, then the desk's panel
//: and the chart's prices redrawn — never the page reloaded. ONE CHANGE IN FLIGHT AT A TIME (review of #1185): the taps
//: made meanwhile are merged, the last winning, and sent next — the desk applies them in order, so its preparation ends
//: on the last choice; only the last send's answer is drawn; Review order waits while a change is under way.
var pending={},dones=[],inflight=false,gen=0,later=false,acting=false,lastSay=null;
function hold(on){busyP(on);[G,KB].forEach(function(b){if(!b)return;
  if(on){if(b.dataset.held===undefined)b.dataset.held=b.disabled?"1":"0";b.disabled=true;}
  else if(b.dataset.held!==undefined){b.disabled=b.dataset.held==="1";delete b.dataset.held;}});}
function busyP(on){if(on)P.setAttribute("aria-busy","true");else P.removeAttribute("aria-busy");}
function swap(html){var t=document.createElement("div");t.innerHTML=html;var n=t.firstElementChild;if(!n)return false;
  Array.from(P.attributes).forEach(function(a){if(a.name!=="id"&&a.name!=="aria-busy")P.removeAttribute(a.name);});
  Array.from(n.attributes).forEach(function(a){if(a.name!=="id")P.setAttribute(a.name,a.value);});
  P.innerHTML=n.innerHTML;G=P.querySelector(".go");dock();if(window.oiRepaint)window.oiRepaint();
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
  window.oiReplan({stop:p.stop,target:p.target,entry:p.entry,entry_label:p.entry_label,target_rule:p.target_rule,held:p.held});}
//: A WHOLE VIEW APPLIED: the panel, the chart's prices, the Orders, Position and History tabs and their counts
function apply(j){if(j.panel&&swap(j.panel)){redraw(j.chart);originMarks();}
  Object.keys(j.panes||{}).forEach(function(t){var el=document.querySelector('.bpanel[data-panel="'+t+'"]');if(el)el.innerHTML=j.panes[t];
    var b=document.querySelector('.btabs [data-tab="'+t+'"]');if(!b)return;var c=b.querySelector(".tc"),n=(j.counts||{})[t];
    if(n){if(!c){c=document.createElement("span");c.className="tc";b.appendChild(c);}c.textContent=n;}else if(c)c.remove();});}
//: EVERY READ NUMBERED, ONLY THE LATEST ASKED DRAWN (review of 5001f57e): an older answer arriving last — a refresh asked
//: before an act's, a follow-up's before the next — never replaces a newer state
//: A READ NEVER STARTS DURING A SAVE (review of 53a90d31): it waits; the save's answer — what the desk holds — is drawn,
//: then the read goes
function view(){if(inflight||acting||Object.keys(pending).length){later=true;return Promise.resolve();}
  var my=++gen;return fetch("/api/asset/view?coin="+encodeURIComponent(coin),{cache:"no-store"})
  .then(function(r){return r.json();}).then(function(j){if(my===gen&&!inflight)apply(j);}).catch(function(){});}
function after(){if(later){later=false;view();}}
//: AFTER AN ACT, THE PAGE FOLLOWS WHAT THE TRADER DOES NEXT (the order sent, resting, filled), by itself
function follow(){[2000,6000,15000].forEach(function(ms){setTimeout(view,ms);});}
//: A REFUSAL SAID WHERE THE TRADER LOOKS (independent review of 1616b18b): the sheet still open that sent the last
//: change, else the panel
function tell(t){var el=lastSay&&lastSay.isConnected?lastSay:P.querySelector(".why");
  if(!el){el=document.createElement("div");el.className="why";var d=P.querySelector(".decide");if(d)d.prepend(el);else P.appendChild(el);}
  el.textContent=t;}
function post(changes,say,done){Object.keys(changes).forEach(function(k){pending[k]=changes[k];});
  if(done)dones.push(done);lastSay=say||null;if(say)say.textContent="";hold(true);if(!inflight)send();}
function send(){var c=pending;pending={};inflight=true;var my=++gen;
  fetch("/api/asset/prepare",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify({coin:coin,changes:c})}).then(function(r){return r.json();}).then(function(j){
    if(Object.keys(pending).length){if(!j.ok)tell(j.say||"Not saved");return send();}
    inflight=false;var ds=dones;dones=[];var latest=my===gen;
    if(!j.ok){if(j.panel&&latest)apply(j);hold(false);tell(j.say||"Not saved");return after();}
    ds.forEach(function(d){try{d();}catch(e){}});if(latest)apply(j);LV={};warm();hold(false);after();})
  .catch(function(){inflight=false;pending={};dones=[];hold(false);tell("Not saved");later=false;view();});}
function choose(btn){var v=btn.dataset.v;btn.parentNode.querySelectorAll("button").forEach(function(x){
  if(btn.dataset.set==="direction")x.className=x===btn?(v==="short"?"s":"l"):"";
  else x.setAttribute("aria-pressed",x===btn?"true":"false");});}
var M=null;function close(){if(M){M.remove();M=null;}fibOff();document.documentElement.classList.remove("oi-modal");}
function sheet(key){close();var label={entry:"Entry",stop:"Stop",target:"Target"}[key];
  M=document.createElement("div");M.className="psheet";M.setAttribute("role","dialog");
  M.innerHTML='<div class="scrim"></div><div class="pbox"><h3>'+label+'</h3><input class="pin" inputmode="decimal" placeholder="Price">'
   +'<div class="psay" aria-live="polite"></div><div class="pfoot"><button type="button" class="pno">Cancel</button>'
   +'<button type="button" class="pgo">Save</button></div></div>';document.body.appendChild(M);
  var i=M.querySelector(".pin");i.focus();
  M.addEventListener("click",function(e){e.stopPropagation();if(e.target.closest(".pno")||e.target.classList.contains("scrim"))return close();
    if(!e.target.closest(".pgo"))return;var c={};c[key]=i.value.trim();post(c,M.querySelector(".psay"),close);});
  i.addEventListener("keydown",function(e){if(e.key==="Enter")M.querySelector(".pgo").click();});}
//: A PRICE'S MENU (lot 2b): « Type a price », the level chosen, then the assisted prices on the chart's unit — the
//: admissible by proximity, the others greyed with their reason; a choice sets this price alone
function esc(t){return String(t).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
function unitNow(){var b=document.querySelector("#oitf button.on");return b?b.dataset.tf:"4h";}
//: THE PROPOSED PRICES READ ONCE, SHOWN AT ONCE (Vincent's test, 2026-11-06: « on avait dit de les charger pendant
//: l'ouverture de la page, pas au moment d'afficher la fenêtre »): the opening's read is the windows' — kept a minute,
//: forgotten at each change of the preparation (its side, its stop: what the levels are computed from)
var LV={};function mvNow(){return P.dataset.plan?{direction:P.dataset.dir==="short"?"short":"long",reference:"price"}:{};}
function lv(u,mv){var k=u+"|"+(mv.direction||"")+"|"+(mv.reference||""),h=LV[k];
  //: A POSITION'S LEVELS ARE JUDGED FROM THE PRICE NOW: kept a few seconds only (independent review, 2026-11-07)
  if(h&&Date.now()-h.t<(mv.reference==="price"?5000:60000))return h.p;
  var q=fetch("/api/strategies/assisted",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify(Object.assign({coin:coin,unit:u},mv))}).then(function(r){if(!r.ok)throw r.status;return r.json();})
    //: A FAILURE IS NEVER KEPT: the next window asks again
    .then(function(j){if(j&&j.unknown&&j.unknown["*"]&&LV[k]&&LV[k].p===q)delete LV[k];return j;});
  q.catch(function(){if(LV[k]&&LV[k].p===q)delete LV[k];});LV[k]={t:Date.now(),p:q};return q;}
function warm(){if(P.querySelector("[data-menu]"))lv(unitNow(),mvNow()).catch(function(){});}
//: ON A PHONE, A FULL SCREEN (Vincent, 2026-11-03: « un wizard plein écran »): its name and × on top, the price typed
//: there with Save, the same levels under it; the page under it holds still. A computer keeps the menu by its row.
//: THE ORDER THE WINDOW PRICES (D2, Vincent 2026-11-07): on a computer it covers the block — its title says the order
function sideWord(){if(P.dataset.plan)return P.dataset.dir==="short"?"Short":"Long";
  var k=P.querySelector('[data-set="kind"][aria-pressed="true"]');return k?k.textContent:"";}
var UW={"1h":"1H","4h":"4H","1d":"1D"};
function when(ms){var d=new Date(+ms);return d.toLocaleDateString("en-US",{month:"short",day:"numeric"})+" "
  +String(d.getHours()).padStart(2,"0")+":"+String(d.getMinutes()).padStart(2,"0");}
function pxw(x){return window.oiPrice?oiPrice(x):String(x);}
//: THE FIB DRAWN WHILE ITS WINDOW IS OPEN (D2): its two ends marked, its three levels on the chart; the row pointed at
//: stands out. A Fib chosen keeps its two ends marked (`originMarks`)
var FD=null,PM=null;
function chartSeries(){var el=document.getElementById("oichart"),c=el&&el.oiChart;return c&&window.LightweightCharts?c.oiSeries:null;}
function ends(f){return [{time:Math.floor(f.t_low/1000),position:"belowBar",color:"#F0C541",shape:"arrowUp",text:"Low"},
  {time:Math.floor(f.t_high/1000),position:"aboveBar",color:"#F0C541",shape:"arrowDown",text:"High"}].sort(function(a,b){return a.time-b.time;});}
function fibOff(){FW=null;if(!FD)return;try{FD.lines.forEach(function(l){FD.s.removePriceLine(l);});if(FD.mk)FD.mk.detach();}catch(e){}FD=null;}
function fibOn(f,xs){fibOff();FW=[f,xs];var s=chartSeries();if(!s||!f||f.why)return;
  var lines=xs.map(function(o){return s.createPriceLine({price:+o.price,color:"rgba(240,197,65,.6)",lineWidth:1,lineStyle:2,
    axisLabelVisible:true,title:o.name.split(" · ")[0]});});
  [f.low,f.high].forEach(function(x){lines.push(s.createPriceLine({price:+x,color:"rgba(154,154,150,.5)",lineWidth:1,lineStyle:1,
    axisLabelVisible:false,title:""}));});
  var mk=null;if(!PM){try{mk=LightweightCharts.createSeriesMarkers(s,ends(f));}catch(e){}}FD={s:s,lines:lines,mk:mk};}
function fibHot(i){if(!FD)return;FD.lines.forEach(function(l,k){if(k<FD.lines.length-2)l.applyOptions({lineWidth:k===i?2:1,
  color:k===i?"#F0C541":"rgba(240,197,65,.6)"});});}
var FW=null;
function originMarks(){if(PM){try{PM.detach();}catch(e){}PM=null;}window.oiOriginMarks=null;if(FD&&FD.mk)return;
  var b=P.querySelector('[data-menu="entry"][data-from^="Fib "]');if(!b)return;var u=unitNow(),w=b.dataset.from.split(" · ");
  if(w[1]!==UW[u])return;lv(u,mvNow()).then(function(j){var s=chartSeries();if(PM||!s||!j.fib||j.fib.why)return;
    try{PM=window.oiOriginMarks=LightweightCharts.createSeriesMarkers(s,ends(j.fib));}catch(e){}}).catch(function(){});}
//: THE CHART DRAWN — at the opening as its candles come, at a unit chosen —: the marks and the window's Fib drawn on it
var CH=document.getElementById("oichart");if(CH)CH.addEventListener("oi-drawn",function(){originMarks();if(FW&&M)fibOn(FW[0],FW[1]);});
function menu(btn,key){close();M=document.createElement("div");var full=true,phone=window.innerWidth<900;
  M.className="em pm"+(full?" full":"");M.setAttribute("role",full?"dialog":"listbox");
  var label={entry:"Entry",stop:"Stop",target:"Target"}[key];
  //: ON A PHONE THE UNIT IS CHOSEN HERE (D2): the chart's, the same control; on a computer the chart's tabs, beside it
  var chips=phone?'<div class="seg lvu">'+["1h","4h","1d"].map(function(x){return '<button type="button" data-lu="'+x+'"'
    +(x===unitNow()?' class="on"':"")+">"+UW[x]+"</button>";}).join("")+"</div>":"";
  M.innerHTML='<div class="pmh"><h3>'+label+" <em>"+esc(sideWord())+'</em></h3><button type="button" class="x" aria-label="Close">×</button></div>'
    +'<div class="pmt"><input class="pin" inputmode="decimal" placeholder="Type a price"><button type="button" class="pgo">Save</button></div>'
    +'<div class="psay" aria-live="polite"></div>'+chips+'<div class="lvl"><div class="g oi-sk blk"></div></div>';
  document.body.appendChild(M);
  //: ON A COMPUTER THE WINDOW STANDS OVER THE TRADE COLUMN (D2): the chart, its axis and the Fib drawn left in view
  var col=!phone&&document.querySelector(".dside");
  if(col){var r=col.getBoundingClientRect();M.classList.add("side");M.style.left=r.left+"px";M.style.width=r.width+"px";}
  else document.documentElement.classList.add("oi-modal");
  var i=M.querySelector(".pin");i.addEventListener("keydown",function(e){if(e.key==="Enter")M.querySelector(".pgo").click();});
  M.addEventListener("mouseover",function(e){var r=e.target.closest("[data-fi]");fibHot(r?+r.dataset.fi:-1);});
  M.addEventListener("click",function(e){e.stopPropagation();
    if(e.target.closest(".pmh .x"))return close();
    var lu=e.target.closest("[data-lu]");if(lu){var tb=document.querySelector('#oitf [data-tf="'+lu.dataset.lu+'"]');if(tb)tb.click();
      M.querySelectorAll("[data-lu]").forEach(function(x){x.classList.toggle("on",x===lu);});return fill(lu.dataset.lu);}
    //: ON A POSITION, A PRICE CHOSEN IS A MOVE (§0octies): the block then shows what follows, above its one press
    if(P.dataset.plan&&(key==="stop"||key==="target")){var moved=e.target.closest(".pmt .pgo")?M.querySelector(".pin").value.trim():null;
      var oo=e.target.closest("[data-pr]");if(oo&&!oo.classList.contains("off"))moved=oo.dataset.pr;
      if(moved){close();return act("/api/"+(key==="stop"?"move_stop":"move_target"),{plan:P.dataset.plan,value:moved},btn);}return;}
    if(e.target.closest(".pmt .pgo")){var t={};t[key]=M.querySelector(".pin").value.trim();return post(t,M.querySelector(".psay"),close);}
    var o=e.target.closest("[data-pr]");if(o&&!o.classList.contains("off")){var c={};c[key]=o.dataset.pr;c[key+"_from"]=o.dataset.w;
      if(key!=="target")c[key+"_opt"]={name:o.dataset.n,unit:o.dataset.u,close_ms:+o.dataset.c};close();post(c,null);}});
  //: A MOVE'S LEVELS FROM THE PRICE NOW (Move stop's, Move Target's): the position's side, and each level with what it
  //: gives this position there (UX-M1 t6, objection 6: « At the stop » beside each level)
  function at(o){if(!P.dataset.plan||!P.dataset.size)return "";var sh=P.dataset.dir==="short",x=(sh?-1:1)*Math.abs(+P.dataset.size)*(+o.price-(+P.dataset.entry));
    return "<small>At the "+(key==="target"?"Target":"stop")+" "+money(x)+"</small>";}
  function opt(o,u,fi,more){return '<div class="o'+(o.why?" off":"")+'" role="option" data-pr="'+esc(o.price)+'" data-w="'+esc(o.words)
    +'" data-n="'+esc(o.name)+'" data-u="'+esc(o.unit||u)+'" data-c="'+esc(o.close_ms||0)+'"'+(fi===null?"":' data-fi="'+fi+'"')+"><span>"
    +esc(fi===null?o.name:o.name.split(" · ")[0])+(more&&more.length?"<small>"+esc(more.join(" · "))+"</small>":"")
    +(o.why?"<small>"+esc(o.why)+"</small>":at(o))+"</span>"+(o.rr?"<em>RR "+esc(o.rr)+"</em>":"")+"<b>"+esc(pxw(o.price))+"</b></div>";}
  //: THE ANSWER FILLS THE MENU THAT ASKED IT (review of aae5a2a4: Stop's levels filled Target's menu, opened before they
  //: came, and were sent as the Target) — never another, even the same price's menu opened again
  var me=M;
  function fill(u){var L=me.querySelector(".lvl");L.innerHTML='<div class="g oi-sk blk"></div>';fibOff();
    lv(u,mvNow()).then(function(j){
    if(M!==me||u!==unitNow()&&!phone)return;var sk=L.querySelector(".oi-sk");if(!sk)return;var xs=j[key]||[],U=UW[u]||u;
    var why=(j.unknown||{})["*"],html="";
    if(j.chosen&&j.chosen[key])html+='<div class="o on" role="option"><span>'+esc(j.chosen[key])+"</span></div>";
    if(why)html+='<div class="o off"><span>'+esc(why)+"</span></div>";
    //: THE FIB TOGETHER UNDER ITS TWO ENDS, DATED, IN THE ORDER OF THE MOVE (D2) — or why there is none (D3's guards)
    //: THE FIB IN THE ORDER OF ITS LEVELS, 23.6 to 78.6 % (D4)
    var fx=xs.filter(function(o){return o.name.indexOf("Fib ")===0;}).sort(function(a,b){return parseFloat(a.name.slice(4))-parseFloat(b.name.slice(4));}),
      rest=xs.filter(function(o){return o.name.indexOf("Fib ")!==0;});
    if(key==="entry"&&j.fib){html+='<div class="g">Fib · '+U+"</div>";
      if(j.fib.why)html+='<div class="o off"><span>No Fib<small>'+esc(j.fib.why+(j.fib.t?" \u00b7 "+when(j.fib.t):""))+"</small></span></div>";
      else{html+='<div class="fa">'+[["Low",j.fib.low,j.fib.t_low],["High",j.fib.high,j.fib.t_high]].sort(function(a,b){return a[2]-b[2];})
        .map(function(x){return "<span>"+x[0]+" <b>"+esc(pxw(x[1]))+"</b><i>"+esc(when(x[2]))+"</i></span>";}).join("")+"</div>";
        fx.forEach(function(o,k){html+=opt(o,u,k);});}}
    //: THE OTHER LEVELS, ONE ROW PER PRICE (D2): every name at that price on it
    //: ITS IDENTITY THE NAMED LEVEL, « Nearest » SAID UNDER IT (independent review, 2026-11-07): chosen, it is followed
    //: by its own name at each close, never moved to another level by the nearest one
    var by=[],seen={};rest.forEach(function(o){var k=o.price+"|"+(o.why||""),near=o.name.indexOf("Nearest ")===0;
      if(!seen[k]){seen[k]={o:o,more:[]};by.push(seen[k]);return;}var g=seen[k];
      if(g.o.name.indexOf("Nearest ")===0&&!near){g.more.unshift(g.o.name);g.o=o;}else g.more.push(o.name);});
    if(by.length)html+='<div class="g">Levels'+(key==="stop"?" · one price step beyond":"")+"</div>";
    by.forEach(function(x){html+=opt(x.o,u,null,x.more);});
    sk.outerHTML=html;
    if(key==="entry"&&!phone&&j.fib&&!j.fib.why)fibOn(j.fib,fx);})
    .catch(function(){var sk=M===me&&L.querySelector(".oi-sk");if(sk)sk.outerHTML='<div class="o off"><span>Not read</span></div>';});}
  fill(unitNow());}
//: AN ACT IN FLIGHT HOLDS THE READS (independent review of 1616b18b): none starts while it is sent, the older ones are
//: ignored — its button never offered again by an earlier read
function act(path,body,btn){if(inflight||acting||Object.keys(pending).length)return;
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
//: THE ASSISTED PRICES RECOMPUTED AT THEIR UNITS' CLOSES (mandate §1.3: until Confirm, on each option's own unit,
//: whatever the chart shows): at the page's read when one is older than its close, and at each close while it is open
var STEP={"1h":36e5,"4h":144e5,"1d":864e5};
function opts(){try{return JSON.parse(P.dataset.opts||"{}");}catch(e){return {};}}
function stale(){var o=opts();return Object.keys(o).some(function(k){var s=STEP[o[k].unit];return Math.floor(Date.now()/s)*s>o[k].close_ms;});}
function refresh(){return fetch("/api/strategies/assisted",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify({coin:coin,refresh:true})}).then(function(r){return r.json();}).then(function(j){var c={},f=j.refresh||{};
    var o=opts();
    Object.keys(f).forEach(function(k){if(f[k].price!==undefined){c[k]=f[k].price;c[k+"_from"]=f[k].words;
      c[k+"_opt"]={name:f[k].name,unit:f[k].unit,close_ms:f[k].close_ms};}
      //: AN OPTION NOT USABLE AT THIS CLOSE (not read, gone, wrong side): its choice and its price kept, why said —
      //: never turned into a typed price; the trader chooses another option or types one
      else if(o[k]){var b=P.querySelector('[data-menu="'+k+'"]');if(b&&b.dataset.v){c[k]=b.dataset.v;c[k+"_from"]=o[k].words||o[k].name;
        c[k+"_opt"]={name:o[k].name,unit:o[k].unit,close_ms:f[k].close_ms};c[k+"_why"]=f[k].why;}}});
    if(Object.keys(c).length)return post(c,null);}).catch(function(){});}
if(P.dataset.opts){if(stale())refresh();var next=Object.keys(opts()).map(function(k){var s=STEP[opts()[k].unit];
  return (Math.floor(Date.now()/s)+1)*s-Date.now();}).sort(function(a,b){return a-b;})[0];
  if(next!==undefined)setTimeout(refresh,next+5000);}
//: THE POSITION'S WIZARD (arbitrage K): its price or its part, then the review old → new, then Confirm — the page under
//: it does not move; Cancel or × sends nothing
var W=null;function wclose(keep){if(W){W.remove();W=null;}if(keep)gesture("move_keep",{});}
function gesture(g,extra){return fetch("/api/"+g,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
  body:JSON.stringify(Object.assign({plan:P.dataset.plan},extra))}).then(function(r){return r.json();});}
function rows(rs){return rs.map(function(r){return '<div class="hr"><span>'+r[0]+'</span><b class="'+(r[2]||"")+'">'+r[1]+"</b></div>";}).join("");}
function money(x){var a=Math.abs(x);return (x<0?"−":x>0?"+":"")+"$"+a.toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});}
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
  //: the price now, one price step beyond, each with its At the stop for this position; the wrong side greyed
  //: THE PROPOSED PRICES OF A MOVE, STOP AS TARGET (Vincent, 2026-11-03: « Move Target […] les mêmes infos que quand je
  //: set la target »): the chart's unit from the price now, each with what it gives this position at it
  function levels(){var L=W.querySelector(".wzl"),entry=+P.dataset.entry,size=+P.dataset.size,sh=P.dataset.dir==="short",u=unitNow();
    var key=kind==="move_target"?"target":"stop",word=key==="target"?"Target":"Stop";
    lv(u,{direction:sh?"short":"long",reference:"price"}).then(function(j){
      var U={"1h":"1H","4h":"4H","1d":"1D"}[u]||u,why=(j.unknown||{})["*"],html='<div class="g">'+word+' · '+U+"</div>";
      if(why)html+='<div class="o off"><span>'+esc(why)+"</span></div>";
      (j[key]||[]).forEach(function(o){var at=(sh?-1:1)*Math.abs(size)*(+o.price-entry);
        html+='<div class="o'+(o.why?" off":"")+'" data-pr="'+esc(o.price)+'"><span>'+esc(o.name)+(o.why?"<small>"+esc(o.why)+"</small>"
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
P.addEventListener("click",function(e){var t=e.target;e.stopPropagation();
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
  var s=t.closest("[data-set]");if(s){var c={};c[s.dataset.set]=s.dataset.v;choose(s);return post(c,P.querySelector(".why"));}
  var m=t.closest("[data-menu]");if(m)return menu(m,m.dataset.menu);});
//: A REAL TAP OUTSIDE CLOSES A MENU — never a click the chart's redraw makes itself (its unit's button)
document.addEventListener("click",function(e){if(M&&e.isTrusted&&!M.contains(e.target))close();});
//: THE PAGE READS ITSELF EACH MINUTE, IN PLACE (the lists' reload no longer reaches it)
setInterval(function(){view();var el=document.getElementById("oichart");if(el&&el.oiFresh)el.oiFresh();},60000);
setInterval(function(){if(P.dataset.requote&&document.visibilityState==="visible")view();},10000);
//: THE PROPOSED PRICES READY BEFORE THEY ARE ASKED (Vincent's test, 2026-11-03: « trop de temps à charger »): the unit's
//: candles read once at the page's opening, so that the menu opens on them
warm();originMarks();
//: A UNIT CHOSEN ON THE CHART: its levels read then, before a window asks them; a Fib chosen on it marked again
var TF=document.getElementById("oitf");if(TF)TF.addEventListener("click",function(e){if(e.target.closest("button"))setTimeout(warm,0);});
if(K&&KB&&window.IntersectionObserver){
  KB.addEventListener("click",toBlock);
  //: ONLY WHEN ITS ACT IS POSSIBLE: a disabled bar over the page says nothing the panel does not; set up whatever the
  //: page opens on, so that a later act (a new preparation after a position) brings it back
  //: A PREPARATION'S ONLY: on a position the block's gestures are where the trader chose them
  IO=new IntersectionObserver(function(es){K.hidden=!G||G.disabled||P.classList.contains("sumr")||es[0].isIntersecting||window.innerWidth>=900;});dock();}
document.addEventListener("keydown",function(e){if(e.key==="Escape")close();});
})();"""


CSS = """
/* THE PERMANENT TRADE BLOCK (§0septies.3, §0octies): a value changed — after a press refused, or a gesture chosen — in
   amber, the former struck before it (on a phone, the new value alone); the exchange's marks; the way back */
.tb .hr.chg>b{color:#F0C541}.tb .hr.chg>b s{color:#8A8A93;font-weight:400;margin-right:8px}
.tb .hr.chg .eb{border-color:#F0C541;color:#F0C541}.tb .hr.chg .eb s{color:#8A8A93;font-weight:400;margin-right:6px}
@media (max-width:600px){.tb .hr.chg>b s,.tb .hr.chg .eb s{display:none}}
.tb .hr>b>em{font-style:normal;font-weight:400;color:#9A9A96;margin-left:8px}.tb .hr>b>em.ok{color:#4ADE80}
.tb .hr>b>em.amb{color:#F0C541}
.tb .row2 .back{display:block;width:100%;min-height:40px;margin-top:8px;border:0;background:none;color:#9A9A96;
  font:500 15px 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.adock .go.nav{background:#1A1A1E;color:#F2F2F0;border:1px solid #3A3A42}
.page.tri{max-width:none}
.lp{display:none}
.dh.pf{border-bottom:1px solid #1F1F24;padding:10px 0 14px;margin-bottom:0}.dh.pf .hrow{display:flex;align-items:center;flex-wrap:wrap;gap:10px}
.kst em{white-space:nowrap}
.sigl{color:#9A9A96;font-size:14px;padding:8px 0 0}
.tri .tfbar button{min-width:0;min-height:34px;padding:0 10px;border:0;background:none;color:#8A8A93;text-transform:lowercase;font-weight:500}
.tri .tfbar button.on{background:none;color:#4ADE80;font-weight:600}
.tri .chartcard{border:0;background:none;padding:0}
.tri .chartbox{position:relative}
.ohlc{position:absolute;z-index:3;left:12px;top:30px;font:500 12.5px 'IBM Plex Mono',ui-monospace,monospace;pointer-events:none;
 color:#9A9A96}.ohlc .pos{color:#26a69a}.ohlc .neg{color:#ef5350}.ohlc .vl{margin-top:3px}
@media (max-width:899px){.ohlc{font-size:10.5px;left:8px}}
.dh.pf .name{font-size:20px;font-weight:600;display:flex;align-items:center;gap:8px;white-space:nowrap}
.kst{display:flex;flex-wrap:wrap;gap:8px 22px;align-items:flex-end}.kst div{display:flex;flex-direction:column;gap:2px}
.kst em{font-style:normal;color:#8A8A93;font-size:12.5px}.kst b{font-size:14px;font-weight:600;color:#F2F2F0;white-space:nowrap}
.kst b.big{font-size:20px}.kst .chg{font-size:13px;padding:2px 6px;border-radius:6px;background:rgba(38,166,154,.14);color:#26a69a;margin-left:6px}
.kst .chg.neg{background:rgba(239,83,80,.14);color:#ef5350}.kst .pos{color:#26a69a}.kst .neg{color:#ef5350}
.btabs{display:flex;gap:22px;border-bottom:1px solid #1F1F24;padding:0 2px;overflow-x:auto;scrollbar-width:none;margin-top:12px}
.btabs button{background:none;border:0;padding:14px 0 12px;color:#8A8A93;font:500 15px 'IBM Plex Sans',system-ui,sans-serif;
 border-bottom:2px solid transparent;white-space:nowrap;cursor:pointer}.btabs button.on{color:#F2F2F0;border-bottom-color:#4ADE80}
.btabs .tc{margin-left:6px;padding:1px 6px;border-radius:6px;background:#1F1F24;font-size:12px;color:#C9C9C5}
.bpanel{padding-top:10px}
.clist{padding:6px 0 14px}.clist .cr{display:flex;justify-content:space-between;align-items:baseline;gap:16px;min-height:40px;padding:9px 0;
 border-bottom:1px solid #1F1F24;color:#9A9A96;font-size:14.5px}
.clist .cv{display:flex;align-items:baseline;gap:10px;text-align:right}.clist .cv b{color:#F2F2F0;font-weight:600;white-space:nowrap}
.clist .cr>span:first-child{white-space:nowrap}
@media (max-width:899px){.clist .cv{flex-wrap:wrap;justify-content:flex-end;row-gap:2px}.clist .cv i{flex-basis:100%}}
.clist .cv b.pos{color:#26a69a}.clist .cv b.neg{color:#ef5350}.clist .cv i{font-style:normal;color:#8A8A93;font-size:13px}
.clist .cv b em{font-style:normal;font-weight:400;color:#8A8A93;margin-left:8px}
.clist .cfoot{padding-top:10px;color:#6E6E6A;font-size:12.5px}
.lsx{display:flex;gap:0;margin:0 0 10px;padding:3px;border-radius:12px;background:#0F0F11;border:1px solid #232327}
.lsx button{flex:1;min-height:36px;border-radius:9px;border:0;background:transparent;color:#9A9A96;font:600 14.5px 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.lsx button.l{background:rgba(74,222,128,.16);color:#4ADE80}.lsx button.s{background:rgba(251,113,133,.16);color:#FB7185}
.tb.prep .hr b .set{background:none;border:0;color:#C9C9C5;font:500 15px 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer;padding:0}
.tb.prep .hr b .set i{font-style:normal;color:#6E6E6A;margin-left:6px}.tb .hr .dash{color:#5E5E5A;font-weight:500}
.tb.prep .eb{cursor:pointer}
.tb.prep .cif{color:#9A9A96;font-size:13.5px;padding:10px 0 2px}.tb.prep .cif b{color:#F2F2F0;font-weight:600}
.tb.prep .why{color:#F0A93B;font-size:13.5px;margin:10px 0 0}.tb.prep .why:empty{display:none}
.tb.prep .pcancel{display:block;width:100%;min-height:44px;margin-top:6px;border:0;background:none;color:#9A9A96;
 font:500 15px 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.em.pm{position:absolute;z-index:40;min-width:240px;padding:6px;border-radius:12px;background:#141416;border:1px solid #2A2A2F;
 box-shadow:0 16px 40px rgba(0,0,0,.55)}
.em.pm .o{display:flex;align-items:baseline;gap:10px;padding:10px;border-radius:8px;color:#F2F2F0;font-size:14.5px;cursor:pointer}
.em.pm{max-height:70vh;overflow:auto;min-width:300px}
.em.pm .o b{margin-left:auto;color:#F2F2F0;font-weight:500;font-variant-numeric:tabular-nums}.em.pm .o em{margin-left:auto;font-style:normal;color:#9A9A96;font-size:13px}
.em.pm .o em+b{margin-left:12px}.em.pm .o span{display:flex;flex-direction:column}.em.pm .o small{color:#8A8A93;font-size:12px}
.em.pm .o.on{background:rgba(74,222,128,.14);box-shadow:inset 0 0 0 1px #4ADE80}.em.pm .o.on span{color:#4ADE80}
.em.pm .o.off{color:#5E5E5A;cursor:default}.em.pm .o.off b{color:#5E5E5A}
.em.pm .g{padding:8px 10px 4px;font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:#6E6E6A}
.em.pm .g.oi-sk{height:120px;margin:6px}
.em.pm.full{position:fixed;inset:0;z-index:60;max-height:none;min-width:0;border:0;border-radius:0;background:#0B0B0C;
 padding:calc(14px + env(safe-area-inset-top)) 16px calc(16px + env(safe-area-inset-bottom));overflow:auto;-webkit-overflow-scrolling:touch}
.pm.full .pmh{display:flex;align-items:center;justify-content:space-between;margin:0 0 14px}
.pm.full .pmh h3{margin:0;font-size:20px;color:#F2F2F0}
.pm.full .pmh .x{min-width:44px;min-height:44px;border:0;background:none;color:#9A9A96;font-size:26px;cursor:pointer}
.pm.full .pmt{display:flex;gap:10px}
.pm.full .pin{flex:1;min-height:50px;border-radius:12px;border:1px solid #2A2A2F;background:#141416;color:#F2F2F0;
 font:500 16px 'IBM Plex Sans',system-ui,sans-serif;padding:0 14px}
.pm.full .pgo{min-height:50px;padding:0 20px;border:0;border-radius:12px;background:#4ADE80;color:#06210F;
 font:600 16px 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.pm.full .psay{color:#FB7185;font-size:13.5px;margin:8px 2px 0}.pm.full .psay:empty{display:none}
.pm.full .g{padding:18px 2px 6px}.pm.full .o{padding:14px 4px;border-radius:0;font-size:16px}
.pm.full,.pm.full *,#oiprep [data-menu]{-webkit-tap-highlight-color:transparent}
.pm.full .o b{min-width:5.2em;text-align:right}
.pm.full .o+.o{border-top:1px solid #1C1C20}
.tb.prep.off .lsx,.tb.prep.off .side,.tb.prep.off .hr{opacity:.4;pointer-events:none}
.pm.full .o[data-fi]:hover{background:rgba(240,197,65,.10);box-shadow:inset 0 0 0 1px #F0C541}
.pm.full .pmh h3 em{font-style:normal;font-weight:400;color:#9A9A96;font-size:15px;margin-left:6px}
.pm.full .lvu{display:flex;gap:6px;margin:12px 0 2px}
.pm.full .lvu button{flex:1;min-height:36px;border:1px solid #2A2A2F;border-radius:8px;background:none;color:#9A9A96;font:500 14px inherit}
.pm.full .lvu button.on{border-color:#4ADE80;color:#4ADE80;background:rgba(74,222,128,.10)}
.pm.full .fa{display:flex;flex-direction:column;gap:4px;padding:2px 10px 10px;color:#8A8A93;font-size:13.5px}
.pm.full .fa span{display:flex;gap:8px;align-items:baseline}.pm.full .fa b{color:#F2F2F0;font-weight:500;margin-left:auto}
.pm.full .fa i{font-style:normal;color:#6E6E6A;min-width:96px;text-align:right}
@media (min-width:900px){.em.pm.full.side{transform:none;top:72px;max-height:calc(100vh - 96px);box-shadow:0 0 0 1px #2A2A2F}}
html.oi-modal,html.oi-modal body{overflow:hidden}
@media (min-width:900px){.em.pm.full{inset:auto;left:50%;top:10vh;transform:translateX(-50%);width:460px;max-height:78vh;
 border:1px solid #2A2A2F;border-radius:16px;background:#141416;padding:18px 20px;box-shadow:0 0 0 100vmax rgba(0,0,0,.55)}}
.tb.prep .eb i{display:inline-flex;align-items:center;line-height:0}
.psheet .scrim{position:fixed;inset:0;z-index:50;background:rgba(0,0,0,.5)}
.psheet .pbox{position:fixed;z-index:51;left:50%;top:50%;transform:translate(-50%,-50%);width:360px;max-width:calc(100vw - 32px);
 padding:18px;border-radius:16px;background:#141416;border:1px solid #2A2A2F}
.psheet h3{margin:0 0 12px;font-size:18px;color:#F2F2F0}
.psheet .pin{width:100%;min-height:46px;border-radius:12px;border:1px solid #2A2A2F;background:#0F0F11;color:#F2F2F0;
 font:500 17px 'IBM Plex Sans',system-ui,sans-serif;padding:0 12px}
.psheet .psay{color:#FB7185;font-size:13.5px;margin-top:8px}.psheet .psay:empty{display:none}
.psheet .pfoot{display:flex;justify-content:space-between;margin-top:16px}
.psheet .pno{min-height:44px;padding:0 12px;border:0;background:none;color:#F2F2F0;font:500 15px 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.psheet .pgo{min-height:44px;padding:0 22px;border:0;border-radius:12px;background:#4ADE80;color:#06210F;font:600 15px 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.row.cr.here{background:#13161D;box-shadow:inset 3px 0 0 #58a6ff}
.wz .wzl{display:flex;flex-direction:column;gap:2px;margin-top:10px;max-height:260px;overflow:auto}
.wz .wzl .o{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:9px 10px;border-radius:8px;cursor:pointer}
.wz .wzl .o span{display:flex;flex-direction:column}.wz .wzl .o small{color:#8A8A93;font-size:12px}
.wz .wzl .o.on{background:#1B2A20}.wz .wzl .o.off{opacity:.45;cursor:default}.wz .wzl .g{color:#8A8A93;font-size:12px;
 text-transform:uppercase;letter-spacing:.04em;padding:4px 10px}
.adock{position:fixed;left:0;right:0;bottom:calc(62px + env(safe-area-inset-bottom));z-index:3;padding:10px 16px;
 background:#0A0A0B;border-top:1px solid rgba(255,255,255,.09)}
.adock .go{width:100%;min-height:48px;border:0;border-radius:12px;background:#4ADE80;color:#06210F;
 font:600 16px 'IBM Plex Sans',system-ui,sans-serif}.adock .go:disabled{background:#1F1F23;color:#6E6E6A}
.adock .why{color:#F0A93B;font-size:13.5px;margin:0 2px 8px}.adock .why:empty{display:none}
.tb.prep[aria-busy=true] .hr b,.tb.prep[aria-busy=true] .go{opacity:.45;transition:opacity .12s}
#oiprep button:active,.adock .go:active,.wz button:active,.pm.full .o:active,.pm.full .pgo:active,.psheet button:active{opacity:.65}
.go[aria-busy=true],.adock .go[aria-busy=true]{background:#4ADE80;color:#06210F;opacity:.6;animation:oibusy 1s ease-in-out infinite}
@keyframes oibusy{50%{opacity:.35}}
@media (min-width:900px){.adock{display:none!important}}
@media (max-width:899px){.dgrid.hfirst{display:flex;flex-direction:column}.dgrid.hfirst .dchart{order:0}
 .dgrid.hfirst .dpos{order:1}.dgrid.hfirst .dside{order:2}}
.sumr .sumh{font-size:17px;font-weight:600;color:#F2F2F0;padding:2px 0 8px}
.sumr .acts{display:flex;flex-direction:column;margin:14px 0 10px;border:1px solid #232327;border-radius:12px;overflow:hidden}
.sumr .act{display:flex;justify-content:space-between;align-items:center;min-height:48px;padding:0 14px;background:none;border:0;
 border-bottom:1px solid #232327;color:#F2F2F0;font:500 15px 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.sumr .act:last-child{border-bottom:0}.sumr .act i{font-style:normal;color:#6E6E6A;font-size:18px}
.sumr .row2{margin-top:10px}.sumr .row2 button{width:100%;min-height:48px;border-radius:12px;background:none;cursor:pointer;
 font:600 16px 'IBM Plex Sans',system-ui,sans-serif;border:1px solid #3A3A42;color:#F2F2F0}
.sumr .row2 button.cl{border-color:rgba(251,113,133,.45);color:#FB7185}
.ptab{display:grid;grid-template-columns:repeat(var(--n),auto);justify-content:space-between;column-gap:14px;row-gap:10px;padding:14px 0 18px;overflow-x:auto}
.ptab .th{color:#8A8A93;font-size:12.5px;white-space:nowrap}.ptab .td{color:#F2F2F0;font-size:14px;white-space:nowrap}
.ptab .td em{font-style:normal;color:#8A8A93}.ptab .td.pos{color:#26a69a}.ptab .td.neg{color:#ef5350}
.ptabm{display:none}
.ptab .td.sel{font-weight:600;color:#F2F2F0}.ptab .td.s0{border-left:2px solid #4ADE80;padding-left:8px}
.ptabm .hr{display:flex;justify-content:space-between;align-items:baseline;gap:16px;padding:9px 0;border-bottom:1px solid #1C1C20;
 color:#9A9A96;font-size:14.5px}.ptabm .hr b{color:#F2F2F0;font-weight:600;text-align:right}
.ptabm .hr b.pos{color:#26a69a}.ptabm .hr b.neg{color:#ef5350}.ptabm .hr em{font-style:normal;color:#8A8A93}
.ptabm .hrow{display:flex;justify-content:space-between;gap:12px;padding:12px 0;border-bottom:1px solid #1C1C20;
 color:#C9C9C5;font-size:14.5px}.ptabm .hrow b.pos{color:#26a69a}.ptabm .hrow b.neg{color:#ef5350}
.ptabm .hcard{padding:4px 0 10px;border-bottom:1px solid #232327}.ptabm .hcard.sel{border-left:2px solid #4ADE80;padding-left:12px;
 background:rgba(74,222,128,.05);border-radius:4px}
.wz .scrim{position:fixed;inset:0;z-index:50;background:rgba(0,0,0,.5)}
.wzbox{position:fixed;z-index:52;left:50%;top:50%;transform:translate(-50%,-50%);width:440px;max-width:calc(100vw - 32px);
 padding:18px;border-radius:16px;background:#141416;border:1px solid #2A2A2F}
.wzh{display:flex;align-items:center;justify-content:space-between}.wzh h3{margin:0;font-size:18px;color:#F2F2F0}
.wzh .x{border:0;background:none;color:#9A9A96;font-size:22px;cursor:pointer}
.wzs{display:flex;gap:14px;margin:10px 0 14px;font-size:13px;color:#6E6E6A}.wzs .on{color:#4ADE80;font-weight:600}.wzs .done{color:#C9C9C5}
.wzc .hr{display:flex;justify-content:space-between;gap:16px;min-height:42px;padding:10px 0;border-bottom:1px solid #1F1F24;color:#9A9A96;font-size:15px}
.wzc .hr b{color:#F2F2F0;text-align:right}.wzc .hr b.neg{color:#ef5350}.wzc .hr b.pos{color:#26a69a}.wzc .hr b.amb{color:#F0A93B}
.wzc .pin{width:100%;min-height:46px;border-radius:12px;border:1px solid #2A2A2F;background:#0F0F11;color:#F2F2F0;
 font:500 17px 'IBM Plex Sans',system-ui,sans-serif;padding:0 12px}
.wzc .wzp{display:flex;gap:6px}.wzc .wzp button{flex:1;min-height:42px;border-radius:10px;border:1px solid #2A2A2F;background:none;
 color:#C9C9C5;font:600 15px 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.wzc .wzp button.on{border-color:#4ADE80;color:#4ADE80;background:rgba(74,222,128,.1)}
.wz .psay{color:#FB7185;font-size:13.5px;margin-top:8px}.wz .psay:empty{display:none}
.wzf{display:flex;gap:10px;margin-top:16px}.wzf button{flex:1;min-height:46px;border-radius:12px;font:600 15px 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.wzf .no{background:none;border:1px solid #3A3A42;color:#F2F2F0}.wzf .go{background:#4ADE80;border:0;color:#06240F}
.wzf .go:disabled{opacity:.4}.wzf .cl{background:none;border:1px solid rgba(251,113,133,.5);color:#FB7185}
@media (max-width:899px){.psheet .pbox{top:auto;bottom:0;left:0;right:0;transform:none;width:auto;max-width:none;border-radius:18px 18px 0 0}
 .wzbox{top:auto;bottom:0;left:0;right:0;transform:none;width:auto;max-width:none;border-radius:18px 18px 0 0}
 .ptab{display:none}.ptabm{display:block;padding:4px 16px 16px}
 .btabs{padding:0 16px}.clist{padding-left:16px;padding-right:16px}.dh.pf{padding-left:16px;padding-right:16px}}
@media (min-width:900px){
 .tri .v6 .dgrid{grid-template-columns:minmax(0,1fr) 360px;grid-template-areas:"chart side" "pos side";column-gap:24px}
 .tri .v6 .dchart{grid-area:chart}.tri .v6 .dside{grid-area:side;position:sticky;top:75px;align-self:start}
 .tri .v6 .dpos{grid-area:pos}.tri .v6{padding:0 24px 40px}
 .tri .dside .tb.prep{border:0;background:none;padding:0}
 .dh.pf .hrow{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;gap:14px}.dh.pf .hrow::-webkit-scrollbar{display:none}
 .dh.pf .hrow .logo{flex:none}.kst{flex-wrap:nowrap;margin-left:auto;gap:22px}.kst div{flex:none}
}
@media (min-width:1180px){
 .wrap:has(.page.tri){max-width:none}
 .page.tri{display:grid;grid-template-columns:320px minmax(0,1fr);gap:0;padding:0}
 .lp{display:block;position:sticky;top:64px;align-self:start;max-height:calc(100vh - 64px);overflow:auto;border-right:1px solid #1F1F24}
 .lp .board{display:block;margin-top:0}.lp .rd,.lp .board>.rd{display:block}.lp .row{padding-left:6px;padding-right:12px}
 .tri .chartbox{height:540px}
 .dh.pf .hrow{flex-wrap:nowrap;gap:14px}.kst{flex-wrap:nowrap;margin-left:auto;gap:22px}
}
"""
