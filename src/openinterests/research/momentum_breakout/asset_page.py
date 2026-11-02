"""ONE PAGE PER ASSET — manual trade process mandate, revision 6, §0quinquies.7 and .8 (UX-M1 validated by Vincent,
2026-11-02; arbitrages G and L), lot 2.

Pump.fun's coin page: the Markets column it was opened from on the left; in the centre the header on one line (Mark and
its 24h change, 24h volume, open interest, funding and its APR, the next funding), the chart, then the tabs Data ·
Position · Orders · History; the Trade panel on the right. Rendered on demand by the approval service's desk, from the
latest capture and the asset's state — no page per asset written every minute. No Back, no trade number, no
explanatory text."""
from __future__ import annotations

from decimal import Decimal

from . import chart, columns, ui
from .ui import h

D = Decimal
H4_MS = 4 * 3_600_000


# -- the header ----------------------------------------------------------------------------------------------------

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
             "close": float(k["c"])} for k in candles if k["t"] + H4_MS <= now_ms]
    stop = float(draft["stop"]) if draft.get("stop") else None
    target = float(draft["target"]) if draft.get("target") else None
    entry = (float(draft["entry"]) if draft.get("kind") == "limit" and draft.get("entry")
             else float(price) if draft.get("kind") == "market" and price is not None else None)
    complete = None not in (entry, stop, target)
    held = []
    if entry is not None and draft.get("kind") == "limit":
        held.append({"price": entry, "title": "Entry", "color": "#58a6ff", "role": "limit", "name": "Limit"})
    if stop is not None:
        held.append({"price": stop, "title": "Stop", "color": "#ef5350"})
    if target is not None:
        held.append({"price": target, "title": "Target", "color": "#26a69a"})
    ref = entry or (float(price) if price is not None else (bars[-1]["close"] if bars else 1.0))
    return {"coin": coin, "mode": "pre", "bars": bars, "tf": "4H", "tf_s": 14400,
            "stop": stop if complete else None, "target": target if complete else None, "target_kind": "price",
            "entry": entry if complete else None, "entry_label": "Entry", "limit": None,
            #: THE BOX FROM THE CANDLE FORMING NOW, whatever candles the browser reads (none kept here)
            "from": now_ms // H4_MS * H4_MS // 1000, "dec": chart.price_decimals(D(str(ref))),
            "levels": [], "keys": [], "abc": [], "fills": [], "net": net, "held": held}


# -- the tabs ------------------------------------------------------------------------------------------------------

TABS = ("Data", "Position", "Orders", "History")


def tabs(panels: dict, *, active: str = "Data", counts=None) -> str:
    """THE TRADE UNDER THE CHART (Vincent, 2026-11-02, pump.fun's and Hyperliquid's coin page): Data · Position · Orders ·
    History, a count beside a tab that holds something; nothing written where there is nothing."""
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
    if cvd_pair:
        rows.append(("CVD Spot $ · 24h", f'<b class="oi-sk" data-sk="cvd" data-pair="{h(cvd_pair)}" aria-busy="true"></b>'))
    if books:
        rows.append(("OB depth ±5%", f'<b class="oi-sk" data-sk="book" data-books="{h(books)}" aria-busy="true"></b>'))
    at = (capture or {}).get("t_ms")
    return ('<div class="clist">' + "".join(f'<div class="cr"><span>{k}</span><span class="cv">{v}</span></div>'
                                            for k, v in rows)
            + (f'<div class="cfoot">Updated {ui.paris(at)}</div>' if at else "") + "</div>")


# -- the trade panel, a preparation ----------------------------------------------------------------------------------

def _hr(k: str, v: str, cls: str = "", attrs: str = "") -> str:
    return f'<div class="hr"{attrs}><span>{k}</span><b class="{cls}">{v}</b></div>'


DASH = '<span class="dash">—</span>'


def prepare_panel(state: dict) -> str:
    """THE TRADE PANEL OF A PREPARATION (§0quinquies.8; arbitrages B, C, F): Long · Short; Market buy · Limit buy (sell
    for a short); Entry, Stop and Target, each a menu that shows its price alone, « Set › » until it is set; RR, Risk,
    At the stops after, Size, Leverage, « — » until the prices are set (C); for a limit, what ends it; Approve trade,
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
        return (f'<button type="button" class="eb" data-menu="{key}" aria-expanded="false">'
                f'{h(ui.price_text(D(value)))}<i>⌄</i></button>')
    now = state.get("now")
    if limit:
        entry = menu("entry", d.get("entry"))
    elif now is not None:
        cap = D(now) * (D("0.99") if short else D("1.01"))
        entry = f'{"≥" if short else "≤"} {h(ui.price_text(cap))}'
    else:
        entry = DASH
    out = side + kind + _hr("Entry", entry, attrs=' data-row="entry"').replace('class="hr"', 'class="hr ef"', 1)
    out += _hr("Stop", menu("stop", d.get("stop")), attrs=' data-row="stop"').replace('class="hr"', 'class="hr ef"', 1)
    out += _hr("Target", menu("target", d.get("target")), attrs=' data-row="target"').replace('class="hr"', 'class="hr ef"', 1)
    fig = state.get("figures") or {}
    out += _hr("RR", h(fig.get("rr")) if fig.get("rr") and fig.get("rr") != "—" else DASH)
    out += _hr("Risk", h(fig["risk"]) if fig.get("risk") else DASH)
    out += _hr("At the stops after", h(fig["after"]) if fig.get("after") else DASH)
    out += _hr("Size", f'{h(fig["qty"])} {h(ui.short(state["coin"]))} · {h(fig["value"])}' if fig.get("qty") else DASH)
    out += _hr("Leverage", f'{int(fig["lev"])}× isolated' if fig.get("lev") else DASH)
    if limit:
        out += '<div class="cif">Cancelled if <b>Target or stop first</b></div>'
    why = state.get("why")
    ready = bool(fig.get("qty")) and not why
    go = ('<div class="bact"><div class="decide">' + (f'<div class="why">{h(why)}</div>' if why else "")
          + f'<div class="row2"><button type="button" class="go" data-go="approve"{"" if ready else " disabled"}>'
          f'Approve trade</button></div></div></div>')
    return f'<div class="tb prep" id="oiprep" data-coin="{h(state["coin"])}">{out}{go}</div>'


# -- the trade panel, Approve then Confirm --------------------------------------------------------------------------

def confirm_panel(state: dict) -> str:
    """APPROVE, THEN CONFIRM (UX-M1, t1; independent review, objection 1): the order named first in the product's words
    — « Buy · Limit », « Sell · Market » —, then the quote's figures, those Confirm submits; Place order for a limit,
    Confirm trade at Market; Cancel gives the preparation back. Approved but refused now: the reason, the act disabled."""
    m = state.get("manual") or {}
    card = state.get("card") or {}
    short, limit = m.get("direction") == "short", m.get("kind") == "limit"
    order = f'{"Sell" if short else "Buy"} · {"Limit" if limit else "Market"}'
    lev = (state.get("quote") or {}).get("leverage") or state.get("lev")
    rows = _hr("Order", order)
    rows += _hr("Entry", h(card.get("entry") or "—"))
    rows += _hr("Stop", h(card.get("stop") or ui.price_text(D(m["stop"])) if m.get("stop") else "—"))
    rows += _hr("Target", h(ui.price_text(D(m["target"]))) if m.get("target") else DASH)
    rows += _hr("RR", h(m.get("rr") or "—"))
    rows += _hr("Risk", h(card.get("risk") or "—"))
    rows += _hr("At the stops after", h(card["after"]) if card.get("after") else DASH)
    rows += _hr("Size", h(card.get("size") or "—"))
    rows += _hr("Leverage", f"{int(lev)}× isolated" if lev else DASH)
    if limit:
        rows += '<div class="cif">Cancelled if <b>Target or stop first</b></div>'
    pending = state.get("panel") == "confirming"
    why = state.get("refusal")
    label = (state.get("confirm_label") or ("Place order" if limit else "Confirm trade")) if pending else "Approve trade"
    act = "confirm" if pending else "approve"
    quote = (state.get("quote") or {}).get("id")
    go = ('<div class="bact"><div class="decide">' + (f'<div class="why">{h(why)}</div>' if why else "")
          + f'<div class="row2"><button type="button" class="go" data-go="{act}"'
          + (f' data-quote="{h(quote)}"' if quote else "") + (" disabled" if why else "") + f">{h(label)}</button></div>"
          '<button type="button" class="pcancel" data-go="cancel">Cancel</button></div></div>')
    return (f'<div class="tb prep conf" id="oiprep" data-coin="{h(state["coin"])}" data-plan="{h(state["plan_id"])}">'
            f'{rows}{go}</div>')


def panel(state: dict) -> str:
    """THE RIGHT PANEL BY THE ASSET'S STATE: its preparation; its manual trade approved, to confirm; after Confirm, its
    order or its position (`side_summary`)."""
    if state.get("panel") == "prepare":
        return prepare_panel(state)
    if state.get("panel") in ("to_decide", "confirming", "not_proposed"):
        return confirm_panel(state)
    return side_summary(state)


def side_summary(state: dict) -> str:
    """AFTER CONFIRM (lot 2, L2d): what the desk says of the order or the position, its gestures in a column."""
    return f'<div class="tb prep sumr" id="oiprep" data-coin="{h(state["coin"])}"><div class="sumh">{h(state.get("say") or "")}</div></div>'


# -- the page ------------------------------------------------------------------------------------------------------

def page(coin: str, *, capture, bases, config, origin: "int | None", states: dict, hrefs: dict, state: dict,
         candles: list, now_ms: int, net: str, cvd_pair=None, books=None) -> str:
    """THE ASSET'S PAGE: its origin column on the left (`origin`, a Markets column; the first without), the centre —
    header, chart, tabs —, the trade panel on the right."""
    table = columns.facts(capture, bases)
    cfg = config or columns.default()
    i = origin if origin is not None and 0 <= origin < len(cfg["columns"]) else 0
    left = '<aside class="lp">' + columns.column(table, cfg["columns"][i], states=states, hrefs=hrefs, index=i,
                                                 here=coin) + "</aside>"
    f = table.get(coin)
    draft = state.get("draft") or {}
    side = states.get(coin) if states.get(coin) in ("Long", "Short") else None
    p = payload(coin, candles, draft=draft, price=D(state["now"]) if state.get("now") else None, now_ms=now_ms, net=net)
    oi_total = sum((x["oi"] for x in table.values() if x.get("oi") is not None), D(0))
    from .market import chart_html
    below = tabs({"Data": data_tab(coin, f, oi_total=oi_total, capture=capture, cvd_pair=cvd_pair, books=books)})
    #: ON A PHONE: the header and the chart, the trade panel, then the tabs (UX-M1, a6); on a desktop the tabs under
    #: the chart, the panel beside them
    body = (left + f'<div data-net="{h(net)}" data-coin="{h(coin)}"><div class="v6"><div class="dgrid">'
            f'<div class="dchart">{head(coin, f, side=side)}{chart_html(p)}</div>'
            f'<div class="dside">{panel(state)}</div><div class="dpos">{below}</div></div></div></div>'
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
function post(changes,say){return fetch("/api/asset/prepare",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
  body:JSON.stringify({coin:coin,changes:changes})}).then(function(r){return r.json();}).then(function(j){
  if(!j.ok){if(say)say.textContent=j.say||"Not saved";return false;}location.reload();return true;})
  .catch(function(){if(say)say.textContent="Not saved";return false;});}
var M=null;function close(){if(M){M.remove();M=null;}}
function sheet(key){close();var label={entry:"Entry",stop:"Stop",target:"Target"}[key];
  M=document.createElement("div");M.className="psheet";M.setAttribute("role","dialog");
  M.innerHTML='<div class="scrim"></div><div class="pbox"><h3>'+label+'</h3><input class="pin" inputmode="decimal" placeholder="Price">'
   +'<div class="psay" aria-live="polite"></div><div class="pfoot"><button type="button" class="pno">Cancel</button>'
   +'<button type="button" class="pgo">Save</button></div></div>';document.body.appendChild(M);
  var i=M.querySelector(".pin");i.focus();
  M.addEventListener("click",function(e){e.stopPropagation();if(e.target.closest(".pno")||e.target.classList.contains("scrim"))return close();
    if(!e.target.closest(".pgo"))return;var c={};c[key]=i.value.trim();post(c,M.querySelector(".psay"));});
  i.addEventListener("keydown",function(e){if(e.key==="Enter")M.querySelector(".pgo").click();});}
function menu(btn,key){close();M=document.createElement("div");M.className="em pm";M.setAttribute("role","listbox");
  M.innerHTML='<div class="o typed" role="option" data-typed="1"><span>Type a price</span><b>›</b></div>';
  var r=btn.getBoundingClientRect();document.body.appendChild(M);
  M.style.top=(window.scrollY+r.bottom+6)+"px";M.style.left=Math.max(8,window.scrollX+r.right-M.offsetWidth)+"px";
  M.addEventListener("click",function(e){e.stopPropagation();if(e.target.closest("[data-typed]"))sheet(key);});}
function act(path,body,btn){var say=P.querySelector(".why");if(!say){say=document.createElement("div");say.className="why";
    P.querySelector(".decide").prepend(say);}btn.disabled=true;
  fetch(path,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify(body)})
   .then(function(r){return r.json();}).then(function(j){if(!j.ok){say.textContent=j.say||"Not done";btn.disabled=false;return;}
     location.reload();}).catch(function(){say.textContent="Not done";btn.disabled=false;});}
P.addEventListener("click",function(e){var t=e.target;e.stopPropagation();
  var g=t.closest("[data-go]");if(g){var a=g.dataset.go;
    if(a==="approve")return act("/api/asset/approve",{coin:coin},g);
    if(a==="cancel")return act("/api/asset/cancel",{coin:coin},g);
    if(a==="confirm")return act("/api/confirm",{plan:P.dataset.plan,quote_at:g.dataset.quote||null},g);}
  var s=t.closest("[data-set]");if(s){var c={};c[s.dataset.set]=s.dataset.v;return post(c,P.querySelector(".why"));}
  var m=t.closest("[data-menu]");if(m)return menu(m,m.dataset.menu);});
document.addEventListener("click",function(e){if(M&&!M.contains(e.target))close();});
document.addEventListener("keydown",function(e){if(e.key==="Escape")close();});
})();"""


CSS = """
.page.tri{max-width:none}
.lp{display:none}
.dh.pf{border-bottom:1px solid #1F1F24;padding:10px 0 14px;margin-bottom:0}.dh.pf .hrow{display:flex;align-items:center;flex-wrap:wrap;gap:10px}
.kst em{white-space:nowrap}
.tri .tfbar button{min-width:0;min-height:34px;padding:0 10px;border:0;background:none;color:#8A8A93;text-transform:lowercase;font-weight:500}
.tri .tfbar button.on{background:none;color:#4ADE80;font-weight:600}
.tri .chartcard{border:0;background:none;padding:0}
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
.clist .cv{display:flex;align-items:baseline;gap:10px;text-align:right}.clist .cv b{color:#F2F2F0;font-weight:600}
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
.em.pm .o b{margin-left:auto;color:#9A9A96}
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
@media (max-width:899px){.psheet .pbox{top:auto;bottom:0;left:0;right:0;transform:none;width:auto;max-width:none;border-radius:18px 18px 0 0}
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
 .lp .rd{display:block}.lp .row{padding-left:6px;padding-right:12px}
 .tri .chartbox{height:540px}
 .dh.pf .hrow{flex-wrap:nowrap;gap:14px}.kst{flex-wrap:nowrap;margin-left:auto;gap:22px}
}
"""
