"""THE PAPER DASHBOARD — mobile first, three destinations, one snapshot.

Pure: `render(snapshot, ctx)` returns `{relative path: html}`; `write_site`
puts them on disk atomically. Home answers "what do I need to know now?",
Journal "what happened, and what did it give?", Performance "how are my
trades and my decisions doing?". Everything else lives one level down, in a
trade's detail, or folded inside it.

The visual contract is the mobile canvas validated on 2026-09-23: 390 px
first, bottom navigation, one column of cards, 44 px touch targets, a single
accent colour, and green, red and amber kept for business states. The desktop
layout is those same three screens widened — not a second product.

No market chart is drawn: the "Open in TradingView" link carries the symbol
and the timeframe. The only curve is the cumulative R of the trades taken —
a trade still open, a rejection or an expiry never enters it.
"""
from __future__ import annotations

import json
import os
from html import escape
from pathlib import Path

from .model import (APPROVED, DISPLAY, EXPIRED, HOUR_S, INVALIDATED, LIVE,
                    MINUS, PENDING, REJECTED, SIDES, STOP, TARGET, TEST,
                    TRADINGVIEW_INTERVAL, TRADINGVIEW_SYMBOL, WON, D, fmt_int,
                    fmt_cash, fmt_r, fmt_size, fmt_usd, local_time)

FONTS = ("https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700"
         "&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap")
TRADINGVIEW = (f"https://www.tradingview.com/chart/?symbol="
               f"{TRADINGVIEW_SYMBOL.replace(':', '%3A')}&interval={TRADINGVIEW_INTERVAL}")
PLANNED = ("Planned, before costs — fees, funding and slippage are counted in "
           "the result.")
CAUSES = {TARGET: "take profit", STOP: "stop loss", "exit rule": "exit rule"}

CSS = """
*{box-sizing:border-box}
html,body{max-width:100%;overflow-x:hidden}
body{margin:0;font-family:'IBM Plex Sans',system-ui,sans-serif;background:#0E1013;color:#F2F4F7;font-size:14px}
a{color:#6C7BFF;text-decoration:none}a:hover{color:#9AA5FF}
h1,h2,h3{font-family:'Space Grotesk','IBM Plex Sans',sans-serif;font-weight:600;margin:0}
.num{font-family:'IBM Plex Mono',ui-monospace,monospace;font-variant-numeric:tabular-nums}
.muted{color:#9AA3B2}.pos{color:#2ED3A0}.neg{color:#F0525B}.warn{color:#F2A93B}
.wrap{max-width:430px;margin:0 auto;padding:18px 16px 96px;display:flex;flex-direction:column;gap:16px}
header{display:flex;align-items:center;gap:10px}
.brand{font-family:'Space Grotesk',sans-serif;font-size:17px;font-weight:600}
.paper{font-family:'IBM Plex Mono',monospace;font-size:10px;letter-spacing:.1em;color:#F2A93B;border:1px solid rgba(242,169,59,.45);border-radius:6px;padding:2px 7px}
.test{font-family:'IBM Plex Mono',monospace;font-size:10px;letter-spacing:.08em;color:#5B8CFF;border:1px solid rgba(91,140,255,.5);border-radius:5px;padding:1px 6px;margin-left:6px}
.dot{width:7px;height:7px;border-radius:50%;display:inline-block}
.card{background:#171A1F;border:1px solid #272C35;border-radius:18px;padding:16px;display:flex;flex-direction:column;gap:12px}
.card.accent{border-color:rgba(108,123,255,.55)}
.card.good{border-color:rgba(46,211,160,.4)}
.sec{display:flex;flex-direction:column;gap:10px}
.row{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.grow{flex-grow:1}
.g3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.g2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.lab{font-size:11.5px;color:#9AA3B2}
.val{font-family:'IBM Plex Mono',monospace;font-size:17px;font-variant-numeric:tabular-nums}
.big{font-family:'IBM Plex Mono',monospace;font-size:30px;font-weight:500}
.pill{font-size:11.5px;font-weight:600;border-radius:999px;padding:3px 10px;white-space:nowrap;background:#1E222A;color:#9AA3B2}
.pill.open{color:#2ED3A0;background:rgba(46,211,160,.12)}
.pill.won{color:#2ED3A0;background:rgba(46,211,160,.12)}
.pill.lost{color:#F0525B;background:rgba(240,82,91,.12)}
.pill.wait{color:#6C7BFF;background:rgba(108,123,255,.14)}
.pill.warn{color:#F2A93B;background:rgba(242,169,59,.14)}
.pill.crit{color:#F0525B;background:rgba(240,82,91,.14)}
.plan{background:#1E222A;border-radius:12px;padding:10px 14px;display:flex;flex-direction:column;gap:2px}
.planrow{display:flex;align-items:baseline;justify-content:space-between;gap:12px;padding:6px 0;border-bottom:1px solid rgba(255,255,255,.05)}
.planrow:last-child{border-bottom:0}
.note{background:rgba(242,169,59,.10);border:1px solid rgba(242,169,59,.35);border-radius:12px;padding:10px 12px;font-size:12.5px;color:#E7D6B8;line-height:1.5}
.btn{min-height:44px;display:flex;align-items:center;justify-content:center;border-radius:12px;font-size:14px;font-weight:600;padding:0 16px}
.btn.primary{background:#6C7BFF;color:#0E1013}
.btn.ghost{border:1px solid #272C35;color:#F2F4F7;font-weight:500}
.banner{border-radius:16px;padding:16px;display:flex;flex-direction:column;gap:10px}
.banner.warn{border:1px solid rgba(242,169,59,.55);background:rgba(242,169,59,.10)}
.banner.crit{border:2px solid #F0525B;background:rgba(240,82,91,.10)}
.banner.info{border:1px solid #272C35;background:#1E222A}
.kv{display:grid;grid-template-columns:minmax(0,max-content) minmax(0,1fr);gap:7px 14px;margin:0;font-size:13px}
.kv dd{overflow-wrap:anywhere}
.kv dt{color:#9AA3B2;margin:0}.kv dd{margin:0;font-family:'IBM Plex Mono',monospace}
.list{background:#171A1F;border:1px solid #272C35;border-radius:16px;overflow:hidden}
.list a{display:flex;align-items:center;gap:8px;flex-wrap:wrap;padding:12px 14px;min-height:44px;color:inherit;border-bottom:1px solid #272C35}
.list a:last-child{border-bottom:0}
.list a .num{margin-left:auto;text-align:right}
.row>*,.list a>*{min-width:0}
.big,.val,.num{overflow-wrap:anywhere}
.chips{display:flex;gap:8px;flex-wrap:wrap}
.chip{font:inherit;font-size:13px;min-height:36px;padding:6px 14px;border-radius:999px;border:1px solid #272C35;background:#171A1F;color:#9AA3B2;cursor:pointer}
.chip.on{border-color:#6C7BFF;background:rgba(108,123,255,.16);color:#F2F4F7;font-weight:600}
.track{position:relative;height:26px}
.track .bar{position:absolute;top:10px;left:0;right:0;height:6px;border-radius:999px;background:#272C35}
.track .fill{position:absolute;top:10px;height:6px;border-radius:999px}
.track .mark{position:absolute;top:3px;width:3px;height:20px;border-radius:2px}
.track .now{position:absolute;top:0;width:12px;height:26px;border-radius:4px;background:#F2F4F7}
.tabs{display:flex;gap:6px}
.tabs a{flex-grow:1;min-height:44px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;border-radius:12px;color:#9AA3B2;font-size:11px;font-weight:500}
.tabs a.on{background:rgba(108,123,255,.14);color:#6C7BFF;font-weight:600}
.tabs svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.bottom{position:fixed;left:0;right:0;bottom:0;padding:8px 12px 14px;background:#12151A;border-top:1px solid #272C35;z-index:2}
details summary{list-style:none;cursor:pointer;min-height:36px;display:flex;align-items:center;gap:8px;font-size:13px;color:#9AA3B2}
details summary::-webkit-details-marker{display:none}
table{border-collapse:collapse;width:100%}
th,td{text-align:left;padding:12px 14px;border-bottom:1px solid #272C35;font-size:13px}
th{font-size:11.5px;color:#9AA3B2;font-weight:500}
td.n,th.n{text-align:right;font-family:'IBM Plex Mono',monospace;white-space:nowrap}
tr.link{cursor:pointer}tr.link:hover td{background:rgba(108,123,255,.07)}
.chrono{list-style:none;padding:0;margin:0;font-size:12.5px;display:flex;flex-direction:column;gap:9px}
.chrono li{display:grid;grid-template-columns:52px 1fr;gap:10px}
.hide{display:none}
.desk{display:none}
@media (min-width:900px){
 .wrap{max-width:1180px;padding:20px 28px 40px;gap:20px}
 .cols{display:grid;grid-template-columns:minmax(0,7fr) minmax(0,5fr);gap:20px;align-items:start}
 .g4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
 .mob{display:none}
 .desk{display:block}
 .tabs.desk{display:flex}
 .top .tabs a{flex-grow:0;flex-direction:row;padding:0 16px;font-size:14px;min-height:40px}
 .top .tabs svg{width:18px;height:18px}
 .big{font-size:34px}
}
"""

JS = """
(function(){
var r=+document.body.dataset.rendered*1000;
function stale(){var e=document.getElementById('stale');if(!e||!r)return;
 var m=(Date.now()-r)/60000;if(m>3){e.textContent='· data '+Math.round(m)+' min old';e.className='warn';}}
stale();setInterval(stale,30000);
document.querySelectorAll('[data-href]').forEach(function(el){
 el.addEventListener('click',function(){location=el.dataset.href;});});
var chips=document.querySelectorAll('.chips [data-filter]');
if(chips.length){chips.forEach(function(c){c.addEventListener('click',function(){
 chips.forEach(function(x){x.classList.remove('on')});c.classList.add('on');
 var f=c.dataset.filter,shown=0;
 document.querySelectorAll('[data-decision]').forEach(function(row){
  var ok=!f||(f==='open'?row.dataset.open==='1':row.dataset.decision===f);
  row.classList.toggle('hide',!ok);if(ok)shown++;});
 var n=shown/2,e=document.getElementById('count');
 if(e)e.textContent=n+(n===1?' trade':' trades');});});}
})();
"""

ICONS = {
    "Home": '<path d="M4 11l8-6 8 6v8a1 1 0 0 1-1 1h-4v-6h-6v6H5a1 1 0 0 1-1-1z"></path>',
    "Journal": '<path d="M6 4h12v16H6z"></path><path d="M9 9h6M9 13h6M9 17h3"></path>',
    "Performance": '<path d="M4 19V5"></path><path d="M8 19v-6M13 19V9M18 19v-4"></path>',
}
PAGES = (("Home", "index.html"), ("Journal", "journal.html"),
         ("Performance", "performance.html"))


# -- small helpers -------------------------------------------------------------

def h(text) -> str:
    return escape(str(text), quote=True)


def when(ts, ctx, with_date=False) -> str:
    if ts is None:
        return "—"
    complet = local_time(ts, True)
    if with_date:
        return complet
    return complet[11:] if complet[:10] == local_time(ctx["rendered"], True)[:10] else complet[5:]


def signed(value, fmt=fmt_r) -> str:
    if value is None:
        return '<span class="muted">—</span>'
    classe = "pos" if D(value) > 0 else "neg" if D(value) < 0 else ""
    return f'<span class="{classe}">{h(fmt(value))}</span>'


def money(value) -> str:
    """A loss, as the product writes money everywhere: `−$10.00`."""
    return f"{MINUS}{fmt_cash(value)}"


def test_badge(sig, ctx) -> str:
    return '<span class="test">TEST</span>' if sig["source"] == TEST or ctx.get("fixture") else ""


def side_text(sig) -> str:
    return f"BTC · {SIDES[sig['side']]}"


def result_pill(sig) -> str:
    d, rec = sig["decision"], sig["recorded"]
    if d == PENDING:
        return '<span class="pill wait">Waiting for you</span>'
    if d in (INVALIDATED, REJECTED, EXPIRED):
        return f'<span class="pill">{h(sig["decision_label"])}</span>'
    if rec is None:
        return '<span class="pill warn">Not opened</span>'
    if rec["status"] == "open":
        if sig["status"] == "Status unknown":
            return '<span class="pill warn">Unknown</span>'
        if sig["status"].startswith("Paused"):
            return '<span class="pill crit">Paused</span>'
        return '<span class="pill open">Open</span>'
    gagne = sig["result"] == WON
    return (f'<span class="pill {"won" if gagne else "lost"}">{"Won" if gagne else "Lost"}</span>'
            f'<span class="lab">{h(CAUSES.get(rec["exit_kind"], rec["exit_kind"]))}</span>')


def outcome_text(sig, *, short=False) -> str:
    """The right-hand number of a row: your result, or a hypothetical one.
    `short` keeps the R only — what a narrow list can hold."""
    rec, ref = sig["recorded"], sig["reference"]
    if rec and rec["status"] == "closed" and rec.get("r") is not None:
        return (signed(rec["r"]) if short else
                f'{signed(rec["net"], fmt_usd)} · {signed(rec["r"])}')
    if rec and rec["status"] == "open":
        if short:
            return f'{signed(rec.get("unrealized_r"))} <span class="lab">open</span>'
        return (f'{signed(rec.get("unrealized"), fmt_usd)} · {signed(rec.get("unrealized_r"))} '
                f'<span class="lab">unrealised</span>')
    if sig["decision"] in (REJECTED, EXPIRED) and ref and ref["status"] == "closed" \
            and ref.get("r") is not None:
        return f'<span class="muted">hypothetical {h(fmt_r(ref["r"]))}</span>'
    if sig["decision"] == INVALIDATED:
        return '<span class="muted">—</span>'
    return '<span class="muted">running</span>'


def plan_block(terms, *, estimated=False) -> str:
    """Entry, Stop Loss, Take Profit: the same three numbers, same order,
    everywhere they appear — and a target said to be ABSENT when it is, so
    that a version without one is never read as a plan without a ceiling."""
    cases = [("Entry (est.)" if estimated else "Entry", fmt_int(terms["fill"]), ""),
             ("Stop Loss", fmt_int(terms["stop"]), "neg")]
    if terms.get("target") is not None:
        cases.append(("Take Profit", fmt_int(terms["target"]), "pos"))
    else:
        cases.append(("Take Profit", "none", "muted"))
    return '<div class="g3">' + "".join(
        f'<div><div class="lab">{h(k)}</div><div class="val {c}">{v}</div></div>'
        for k, v, c in cases) + "</div>"


def version_note(sig, sim) -> str:
    """A trade of an older driver version, said in plain words where it is
    read — not folded into the technical details."""
    if sim is None or sim.get("target") is not None:
        return ""
    return (f'<div class="note"><b>No take profit on this one.</b> It comes from '
            f'{h(sig["driver"]["strategy"])}, the version before the target: it can only '
            f'close at its stop or on an opposite EMA cross. Signals opened since carry a '
            f'2 R take profit.</div>')


def risk_block(sim) -> str:
    """Risk, potential profit and the ratio — planned, before costs."""
    if not sim or sim.get("stop_loss_gross") is None:
        return ""
    cases = [("Risk", f'<span class="neg">{money(sim["stop_loss_gross"])} · 1 R</span>')]
    if sim.get("target_gain_gross") is not None:
        cible_r = D(sim["target_r"]).normalize()
        cases += [("Potential profit",
                   f'<span class="pos">{h(fmt_usd(sim["target_gain_gross"]))} · {cible_r} R</span>'),
                  ("Risk/Reward", f"1:{cible_r}")]
    return ('<div class="plan">' + "".join(
        f'<div class="planrow"><span class="lab">{h(k)}</span>'
        f'<span class="num">{v}</span></div>'
        for k, v in cases) + f'</div><div class="lab">{PLANNED}</div>')


def track(sim, side, *, stale_at=None) -> str:
    """Where the price sits between the stop and the target, and how far.

    WHEN THE PRICE STOPPED COMING, the distances are not distances any more:
    they are how far things were at the last reliable candle. The scale goes
    grey, every label carries that hour, and nothing says "now".
    """
    dernier, cible = sim.get("last_price"), sim.get("target")
    if dernier is None:
        return ""
    if cible is None:
        #: NO TARGET (an older driver version): the distance to the stop is
        #: still the thing to know, and it carries its hour when it is old.
        ecart = abs(D(dernier) - D(sim["stop"])) / D(dernier) * 100
        quand = f" at {stale_at}" if stale_at else " away"
        prix = ("Last price " if stale_at else "Now ") + fmt_int(dernier)
        return (f'<div class="row lab"><span>Stop {MINUS}{ecart:.1f} %{quand}</span>'
                f'<span class="grow"></span><span class="num" '
                f'style="color:{"#9AA3B2" if stale_at else "#F2F4F7"}">{prix}</span></div>')
    stop = D(sim["stop"])
    bas, haut = (stop, D(cible)) if side == 1 else (D(cible), stop)
    if haut <= bas:
        return ""

    def pos(v):
        return max(0.0, min(100.0, float((D(v) - bas) / (haut - bas) * 100)))
    entree, maintenant = pos(sim["fill"]), pos(dernier)
    gauche, largeur = min(entree, maintenant), abs(maintenant - entree)
    gagnant = (D(dernier) - D(sim["fill"])) * side > 0
    vers_stop = abs(D(dernier) - stop) / D(dernier) * 100
    vers_cible = abs(D(cible) - D(dernier)) / D(dernier) * 100
    perime = stale_at is not None
    couleur = "#5A6070" if perime else ("#2ED3A0" if gagnant else "#F0525B")
    curseur = "#9AA3B2" if perime else "#F2F4F7"
    quand = f" at {stale_at}" if perime else " away"
    prix = (f'Last price {fmt_int(dernier)}' if perime else f'Now {fmt_int(dernier)}')
    avis = (f'<div class="lab warn">No price since {stale_at} — these distances are the '
            f'ones of that moment, not of now.</div>' if perime else "")
    return f"""<div class="sec"><div class="track">
<div class="bar"></div>
<div class="fill" style="left:{gauche:.1f}%;width:{largeur:.1f}%;background:{couleur}"></div>
<div class="mark" style="left:{pos(stop):.1f}%;background:{'#5A6070' if perime else '#F0525B'}"></div>
<div class="mark" style="left:{entree:.1f}%;top:5px;height:16px;width:2px;background:#9AA3B2"></div>
<div class="now" style="left:calc({maintenant:.1f}% - 6px);background:{curseur}"></div>
<div class="mark" style="left:calc({pos(cible):.1f}% - 3px);background:{'#5A6070' if perime else '#2ED3A0'}"></div></div>
<div class="row lab"><span>Stop {MINUS}{vers_stop:.1f} %{quand}</span><span class="grow"></span>
<span class="num" style="color:{curseur}">{prix}</span><span class="grow"></span>
<span>Target +{vers_cible:.1f} %{quand}</span></div>{avis}</div>"""


# -- the shell -------------------------------------------------------------------

def shell(title, active, body, snap, ctx) -> str:
    st = snap["status"]
    en_ligne = st["system"] == "online"
    retard = st["data"] != "up to date"
    couleur = "#F0525B" if not en_ligne else ("#F2A93B" if retard else "#2ED3A0")
    etat = "Paused" if not en_ligne else ("Needs a look" if retard else "All good")
    tabs = "".join(
        f'<a class="{"on" if nom == active else ""}" href="{page}">'
        f'<svg viewBox="0 0 24 24">{ICONS[nom]}</svg>{nom}</a>' for nom, page in PAGES)
    bandeau = ""
    if ctx.get("fixture"):
        bandeau = (f'<div class="banner info"><b>TEST SCENARIOS · {h(ctx["fixture"])}</b>'
                   f'<span class="muted">Injected offline with the same engine, never the live '
                   f'journal. <a href="paused.html">system paused</a> · '
                   f'<a href="{ctx["live_href"]}">back to the live dashboard</a></span></div>')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{h(title)} · OpenInterests paper</title>
<link rel="stylesheet" href="{FONTS}"><style>{CSS}</style></head>
<body data-rendered="{0 if ctx.get('fixture') else ctx['rendered']}">
<div class="wrap">
<header class="top"><span class="brand">OpenInterests</span><span class="paper">PAPER</span>
<nav class="tabs desk">{tabs}</nav><span class="grow"></span>
<span class="row lab" style="gap:6px"><span class="dot" style="background:{couleur}"></span>
{h(etat)}<span id="stale"></span></span></header>
{bandeau}{body}
<div class="lab" style="text-align:center">paper · no key · no capital · updated
{h(when(ctx['rendered'], ctx))} · Europe/Paris</div>
</div>
<nav class="tabs bottom mob">{tabs}</nav>
<script>{JS}</script></body></html>"""


# -- Home ------------------------------------------------------------------------

def banner(snap, v, ctx) -> str:
    st = snap["status"]
    if st["system"] == "paused":
        return (f'<div class="banner crit"><h2>System paused</h2>'
                f'<span>Something in the system\'s own records does not add up, so it stopped by '
                f'itself at <b class="num">{h(when(st["paused_since"], ctx))}</b>. No new signal, '
                f'no simulation, nothing closed.</span>'
                f'<span class="muted">Open trades are kept exactly as they were and are not '
                f'evaluated. Nothing is at risk: this is paper. A maintainer has to look.</span></div>')
    if st["data"] != "up to date":
        ouvertes = ", ".join(s["label"] for s in v["open"]) or "no open trade"
        return (f'<div class="banner warn"><h2>Price data unavailable</h2>'
                f'<span>No new BTC price since <b class="num">'
                f'{h(when(st["last_candle_close"], ctx))}</b> · {st["unknown_streak"]} decisions '
                f'missed. {h(ouvertes)}: kept exactly as it was, nothing closed.</span>'
                f'<span class="muted">Every missed hour is replayed in order when prices come '
                f'back; if the price touched your stop or your target during the gap, that is '
                f'what counts. Next try {h(when(st["next_decision"], ctx))}.</span></div>')
    return ""


def pending_card(sig, ctx) -> str:
    ref = sig["reference"] or {}
    return f"""<div class="card accent">
<div class="row"><h2 style="font-size:20px">{side_text(sig)}{test_badge(sig, ctx)}</h2>
<span class="grow"></span>{result_pill(sig)}</div>
<div class="lab">{h(sig["reason"])}</div>
{plan_block(sig["estimate"], estimated=True)}
{version_note(sig, sig["estimate"])}
{risk_block(ref)}
<div class="sec"><div class="row" style="gap:8px"><span>Decide in Telegram</span>
<span class="muted">·</span><span class="num warn">expires {h(when(sig["expires"], ctx))}</span></div>
<span class="lab">Entry, Stop Loss, Take Profit, size and Risk/Reward are recalculated together
when you confirm. If you do nothing, the signal expires and nothing is opened.</span></div>
<a class="btn ghost" href="trade-{sig['n']}.html">Trade details</a></div>"""


def open_card(sig, snap, ctx) -> str:
    rec = sig["recorded"]
    fige = sig["status"] == "Status unknown" or sig["status"].startswith("Paused")
    depuis = when(rec.get("last_ts"), ctx) if fige else None
    montant = rec.get("unrealized")
    classe = ("muted" if fige else
              "pos" if montant and D(montant) > 0 else "neg" if montant and D(montant) < 0 else "muted")
    if fige:
        age = f'<span class="lab warn">as of {h(depuis)}, the last reliable price</span>'
    elif rec.get("last_price") is None:
        #: OPENED BETWEEN TWO CANDLES: no closed candle yet, so no value —
        #: and the screen says when the first one comes rather than a bare dash.
        age = (f'<span class="lab">no closed 1h candle since the entry · first value at '
               f'{h(when(snap["status"]["next_decision"], ctx))}</span>')
    else:
        age = '<span class="lab">unrealised</span>'
    return f"""<div class="card {'' if fige else 'good'}">
<div class="row"><h2 style="font-size:20px">{side_text(sig)}{test_badge(sig, ctx)}</h2>
<span class="grow"></span>{result_pill(sig)}</div>
<div class="row" style="align-items:baseline">
<span class="big {classe}">{h(fmt_usd(montant)) if montant is not None else '—'}</span>
<span class="num" style="font-size:17px">{signed(rec.get("unrealized_r"))}</span>{age}</div>
{plan_block(rec)}
{version_note(sig, rec)}
{track(rec, sig["side"], stale_at=depuis)}
{risk_block(rec)}
<div class="row" style="gap:10px;flex-wrap:nowrap">
<a class="btn primary grow" href="trade-{sig['n']}.html">Trade details</a>
<a class="btn ghost grow" href="{TRADINGVIEW}" target="_blank" rel="noopener">TradingView ↗</a>
</div></div>"""


def flat_card(snap, v, ctx) -> str:
    fermes = [s for s in v["signals"] if s["recorded"] and s["recorded"]["status"] == "closed"]
    if fermes:
        dernier = max(fermes, key=lambda s: s["recorded"]["exit_ts"])
        depuis = (f'Flat since {h(when(dernier["recorded"]["exit_ts"], ctx))} — '
                  f'{dernier["label"]} closed at its '
                  f'{h(CAUSES.get(dernier["recorded"]["exit_kind"], "exit"))}.')
    else:
        depuis = "No paper trade has been opened yet."
    return f"""<div class="card" style="align-items:center;text-align:center;padding:26px 18px">
<h2 style="font-size:19px">Nothing to do right now</h2>
<span class="muted">No open trade, no signal waiting. {depuis}</span>
<span class="num lab" style="background:#1E222A;border-radius:999px;padding:6px 12px">Next check
{h(when(snap["status"]["next_decision"], ctx))}</span></div>"""


def recent_list(v, ctx, limit=3) -> str:
    recents = sorted(v["signals"], key=lambda s: -s["n"])[:limit]
    if not recents:
        return ""
    lignes = "".join(
        f'<a href="trade-{s["n"]}.html"><span class="num lab" style="width:54px">'
        f'{h(when(s["t_signal"], ctx))}</span><span>{side_text(s)}</span>{result_pill(s)}'
        f'<span class="grow"></span><span class="num">{outcome_text(s, short=True)}</span></a>'
        for s in recents)
    return (f'<div class="sec"><div class="row"><span class="lab">Recent trades</span>'
            f'<span class="grow"></span><a class="lab" href="journal.html">See all</a></div>'
            f'<div class="list">{lignes}</div></div>')


def perf_mini(snap) -> str:
    p = snap["performance"]["live"]["taken"]
    taux = p["win_rate_pct"]
    return (f'<div class="sec"><div class="row"><span class="lab">Performance</span>'
            f'<span class="grow"></span><a class="lab" href="performance.html">Details</a></div>'
            f'<div class="card"><div class="g3">'
            f'<div><div class="lab">Net P&amp;L</div><div class="val">{signed(p["net_usd"], fmt_usd)}</div></div>'
            f'<div><div class="lab">Total R</div><div class="val">{signed(p["cum_r"])}</div></div>'
            f'<div><div class="lab">Win rate</div><div class="val">'
            f'{h(taux + " %") if taux else "—"}</div></div></div>'
            f'<span class="lab">{p["n"]} closed trades you took · {p["wins"]} won, '
            f'{p["losses"]} lost</span></div></div>')


def exposure_line(ouvertes) -> str:
    """WHAT IS OPEN, AND WHAT IT RISKS, ABOVE THE CARDS (Vincent,
    2026-09-23). Several paper positions can be open at once — the screen
    says how many and what they cost together at their stops — above the
    cards, and above an open position even when a card is waiting, because
    that is the exposure the decision adds to."""
    if not ouvertes:
        return ""
    total = sum(D(s["recorded"]["stop_loss_gross"]) for s in ouvertes)
    nom = "position" if len(ouvertes) == 1 else "positions"
    return (f'<div class="card"><div class="row"><span>'
            f'<b>{len(ouvertes)} open paper {nom}</b> · total modelled '
            f'stop loss: {h(fmt_usd(-total))}</span></div>'
            f'<div class="lab">Each one risks 1 R at its own paper stop. '
            f'They are simulated: no order rests on the exchange.</div></div>')


def page_home(snap, ctx) -> str:
    """What you need to know now: the decision to take, then what is open.

    A SIGNAL NO LONGER HIDES THE POSITIONS (Vincent, 2026-09-23): several
    paper positions can be open while a card waits, and the exposure a
    decision adds to is exactly what that moment needs on screen.
    """
    v = views(snap)
    principal = "".join(pending_card(s, ctx) for s in v["pending"])
    if v["open"]:
        principal += exposure_line(v["open"]) + "".join(
            open_card(s, snap, ctx) for s in v["open"])
    if not principal:
        principal = flat_card(snap, v, ctx)
    corps = (banner(snap, v, ctx)
             + f'<div class="cols"><div class="sec">{principal}</div>'
             f'<div class="sec">{recent_list(v, ctx)}{perf_mini(snap)}</div></div>')
    return shell("Home", "Home", corps, snap, ctx)


# -- Journal ---------------------------------------------------------------------

def _flags(sig) -> str:
    ouvert = 1 if sig["recorded"] and sig["recorded"]["status"] == "open" else 0
    return f'data-decision="{sig["decision"]}" data-open="{ouvert}"'


def journal_card(sig, ctx) -> str:
    sim = sig["recorded"] or sig["reference"]
    plan = plan_block(sim) if sim else ""
    ratio = (f'R:R 1:{D(sim["target_r"]).normalize()}' if sim and sim.get("target_r")
             else "no target · driver v1")
    return f"""<a class="card" {_flags(sig)} href="trade-{sig['n']}.html" style="color:inherit">
<div class="row"><div><div style="font-weight:600">{side_text(sig)}{test_badge(sig, ctx)}</div>
<div class="lab">{h(when(sig["t_signal"], ctx, True))} · {DISPLAY}</div></div>
<span class="grow"></span>{result_pill(sig)}</div>{plan}
<div class="row" style="border-top:1px solid #272C35;padding-top:9px">
<span class="lab">{h(ratio)}</span><span class="grow"></span>
<span class="num">{outcome_text(sig)}</span></div></a>"""


def journal_row(sig, ctx) -> str:
    sim = sig["recorded"] or sig["reference"] or {}
    motif = f'<div class="lab">{h(sig["motif"])}</div>' if sig.get("motif") else ""
    return f"""<tr class="link" {_flags(sig)} data-href="trade-{sig['n']}.html">
<td class="num">{h(when(sig["t_signal"], ctx, True))}</td>
<td>{side_text(sig)}{test_badge(sig, ctx)}<div class="lab">{DISPLAY}</div></td>
<td>{h(sig["decision_label"])}{motif}</td>
<td class="n">{fmt_int(sim["fill"]) if sim.get("fill") else "—"}</td>
<td class="n neg">{fmt_int(sim["stop"]) if sim.get("stop") else "—"}</td>
<td class="n pos">{fmt_int(sim["target"]) if sim.get("target") else "—"}</td>
<td class="n">{("1:" + str(D(sim["target_r"]).normalize())) if sim.get("target_r") else "—"}</td>
<td>{result_pill(sig)}</td>
<td class="n">{outcome_text(sig)}</td></tr>"""


def page_journal(snap, ctx) -> str:
    sigs = sorted(views(snap)["signals"], key=lambda s: -s["n"])
    chips = "".join(
        f'<button class="chip{" on" if val == "" else ""}" data-filter="{val}">{h(nom)}</button>'
        for val, nom in (("", "All"), (APPROVED, "Approved"), (REJECTED, "Rejected"),
                         (EXPIRED, "Expired"), ("open", "Open")))
    vide = ("" if sigs else '<div class="banner info">No signal yet. The strategy looks at one '
            'closed 1h candle every hour and writes to you only when it finds a trade.</div>')
    corps = f"""<div class="row"><h1 style="font-size:22px">Journal</h1><span class="grow"></span>
<span class="lab" id="count">{len(sigs)} trade{'s' if len(sigs) != 1 else ''}</span></div>
<div class="chips">{chips}</div>{vide}
<div class="sec mob">{"".join(journal_card(s, ctx) for s in sigs)}</div>
<div class="card desk" style="padding:0;overflow:hidden;gap:0"><table><thead><tr>
<th>Date</th><th>Market</th><th>Decision</th><th class="n">Entry</th><th class="n">Stop Loss</th>
<th class="n">Take Profit</th><th class="n">R:R</th><th>Result</th><th class="n">P&amp;L</th>
</tr></thead><tbody>{"".join(journal_row(s, ctx) for s in sigs)}</tbody></table></div>
<span class="lab">Rejected and expired signals keep a hypothetical result: it never counts in
your P&amp;L or your win rate. A trade still open is neither won nor lost.</span>"""
    return shell("Journal", "Journal", corps, snap, ctx)


# -- Performance ------------------------------------------------------------------

def curve(serie, *, width=380, height=150) -> str:
    """The one curve: cumulative R of the trades taken, as they closed."""
    if not serie:
        return ('<div class="card"><span class="lab">Cumulative R</span>'
                '<span class="muted">No closed trade yet.</span></div>')
    valeurs = [D(0)] + [D(p[1]) for p in serie]
    bas, haut = min(valeurs), max(valeurs)
    marge = max((haut - bas) / 8, D("0.2"))
    bas, haut = bas - marge, haut + marge
    pad, droite = 40, width - 10

    def X(i):
        return pad + (droite - pad) * (i / max(1, len(valeurs) - 1))

    def Y(v):
        return 18 + (height - 36) * float((haut - D(v)) / (haut - bas))
    points = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(valeurs))
    fin, zero = valeurs[-1], Y(D(0))
    #: the zero label only when it does not collide with a bound's label
    zero_label = ("" if min(abs(zero - Y(haut)), abs(zero - Y(bas))) < 16 else
                  f'<text x="2" y="{zero + 4:.1f}" fill="#9AA3B2" font-size="10">0</text>')
    return f"""<div class="card"><div class="row"><span class="lab">Cumulative R</span>
<span class="grow"></span><span class="lab">{len(serie)} closed trades</span></div>
<svg viewBox="0 0 {width} {height}" style="width:100%;height:170px" role="img"
 aria-label="Cumulative R of the trades taken, ending at {h(fmt_r(fin))}">
<line x1="{pad}" y1="{zero:.1f}" x2="{droite}" y2="{zero:.1f}" stroke="#272C35"></line>
<polyline points="{points}" fill="none" stroke="#6C7BFF" stroke-width="2.5"
 stroke-linejoin="round" stroke-linecap="round"></polyline>
<circle cx="{X(len(valeurs) - 1):.1f}" cy="{Y(fin):.1f}" r="4" fill="#6C7BFF"></circle>
<text x="2" y="{Y(haut) + 10:.1f}" fill="#9AA3B2" font-size="10">{h(fmt_r(haut))}</text>
{zero_label}
<text x="2" y="{Y(bas) - 2:.1f}" fill="#9AA3B2" font-size="10">{h(fmt_r(bas))}</text>
</svg></div>"""


def page_performance(snap, ctx) -> str:
    p = snap["performance"]["live"]
    pris, ouverts = p["taken"], p["open"]
    refus, expires = p["hypothetical"][REJECTED], p["hypothetical"][EXPIRED]
    taux = pris["win_rate_pct"]
    kpis = [("Net P&amp;L", signed(pris["net_usd"], fmt_usd), f'{pris["n"]} closed trades you took'),
            ("Total R", signed(pris["cum_r"]), "1 R = $10 risked"),
            ("Win rate", h(taux + " %") if taux else "—",
             f'{pris["wins"]} won · {pris["losses"]} lost'),
            ("Max drawdown", f'<span class="warn">{D(pris["max_dd_r"]):.2f} R</span>',
             "worst drop from a peak")]
    cartes = "".join(
        f'<div class="card"><span class="lab">{k}</span>'
        f'<span class="big" style="font-size:24px">{v}</span><span class="lab">{s}</span></div>'
        for k, v, s in kpis)
    decisions = [("Trades you took", signed(pris["cum_r"]), f'{pris["n"]} closed'),
                 ("Signals you rejected",
                  f'<span class="muted">hypothetical {h(fmt_r(refus["cum_r"]))}</span>',
                  f'{refus["n"]} closed'),
                 ("Signals you let expire",
                  f'<span class="muted">hypothetical {h(fmt_r(expires["cum_r"]))}</span>',
                  f'{expires["n"]} closed'),
                 ("Answering delay",
                  signed(p["delay_impact_avg_r"]) if p["delay_impact_avg_r"]
                  else '<span class="muted">—</span>',
                  f'{p["delay_impact_n"]} trades')]
    lignes = "".join(
        f'<div class="row"><span class="muted">{h(k)}</span><span class="grow"></span>'
        f'<span class="num">{v}</span><span class="lab" style="width:74px;text-align:right">'
        f'{h(s)}</span></div>' for k, v, s in decisions)
    ouvert = ("" if not ouverts["n"] else
              f'<div class="card" style="flex-direction:row;align-items:center">'
              f'<span class="muted">Open right now</span><span class="grow"></span>'
              f'<span class="num">{signed(ouverts["unrealized_r"])}</span>'
              f'<span class="lab">unrealised, not counted</span></div>')
    corps = f"""<div class="row"><h1 style="font-size:22px">Performance</h1><span class="grow"></span>
<span class="lab">{p["counts"]["signals"]} signals · {pris["n"]} closed trades</span></div>
<div class="g2 g4">{cartes}</div>{ouvert}{curve(pris["series"])}
<div class="card"><span class="lab">Your decisions</span>{lignes}
<span class="lab" style="border-top:1px solid #272C35;padding-top:10px">Hypothetical results never
enter the P&amp;L, the win rate, the drawdown or the curve. {pris["n"]} closed trades is far too
few to tell whether the strategy, or your filtering of it, works: this page records, it proves
nothing yet.</span></div>"""
    return shell("Performance", "Performance", corps, snap, ctx)


# -- one trade --------------------------------------------------------------------

def result_head(sig, ctx) -> str:
    rec, d = sig["recorded"], sig["decision"]
    if d == PENDING:
        return ('<div class="banner info"><h2>Waiting for your decision</h2><span class="muted">'
                'Approve or reject it in Telegram. Whatever you decide, the outcome from the '
                'signal is simulated, so you can see later what the decision cost or saved.</span></div>')
    if d == INVALIDATED:
        return ('<div class="banner info"><h2>Invalidated</h2><span class="muted">The opposite '
                'cross came before any decision. Nothing was opened, and no outcome is '
                'simulated.</span></div>')
    if d in (REJECTED, EXPIRED):
        ref = sig["reference"]
        quoi = (("You rejected this signal"
                 + (f' · reason: {h(sig["motif"])}' if sig.get("motif") else ""))
                if d == REJECTED else
                f'No answer within 60 minutes, so the offer expired at '
                f'{h(when(sig["expires"], ctx))}')
        if ref and ref["status"] == "closed" and ref.get("r") is not None:
            valeur = (f'<span class="big {"pos" if D(ref["r"]) > 0 else "neg"}">'
                      f'{h(fmt_r(ref["r"]))}</span><span class="lab">hypothetical · '
                      f'{h(CAUSES.get(ref["exit_kind"], ""))} reached '
                      f'{h(when(ref["exit_ts"], ctx))}</span>')
        else:
            valeur = '<span class="big muted">running</span>'
        return (f'<div class="banner info"><h2>Not taken</h2><span class="muted">{quoi}. Nothing '
                f'was opened and nothing was at risk.</span>'
                f'<div class="row" style="align-items:baseline">{valeur}</div>'
                f'<span class="lab">Simulated from the signal price, with the same rules as every '
                f'other trade. It never counts in your P&amp;L or your win rate.</span></div>')
    if rec is None:
        return (f'<div class="banner warn"><h2>Approved, not opened</h2>'
                f'<span class="muted">{h(sig["not_consumed"] or "")}. No paper position exists '
                f'for this signal.</span></div>')
    if rec["status"] == "open":
        return ""
    gagne = sig["result"] == WON
    cause = CAUSES.get(rec["exit_kind"], rec["exit_kind"])
    if rec["exit_kind"] == TARGET and rec.get("target_gain_gross"):
        planifie = (f'<span class="lab">Planned {h(fmt_usd(rec["target_gain_gross"]))} at the target, '
                    f'before costs · realised {h(fmt_usd(rec["net"]))} after fees, funding and '
                    f'slippage.</span>')
    elif rec["exit_kind"] == STOP:
        planifie = (f'<span class="lab">Planned {money(rec["stop_loss_gross"])} at the stop, before '
                    f'costs · realised {h(fmt_usd(rec["net"]))} after fees, funding and '
                    f'slippage.</span>')
    else:
        planifie = '<span class="lab">Closed by the rule, before the target or the stop.</span>'
    bord = "rgba(46,211,160,.45)" if gagne else "rgba(240,82,91,.45)"
    fond = "rgba(46,211,160,.10)" if gagne else "rgba(240,82,91,.10)"
    return f"""<div class="banner info" style="border-color:{bord};background:{fond}">
<div class="row">{result_pill(sig)}<span class="muted">{h(cause)} reached</span></div>
<div class="row" style="align-items:baseline">
<span class="big {'pos' if gagne else 'neg'}">{h(fmt_usd(rec["net"]))}</span>
<span class="num" style="font-size:18px">{signed(rec["r"])}</span></div>
<span class="muted">Closed at {fmt_int(rec["exit"])} after {rec["held_s"] // HOUR_S} h.</span>
{planifie}</div>"""


def timeline(sig, ctx) -> str:
    rows = []
    if sig["source"] == LIVE:
        sens = "above" if sig["side"] == 1 else "below"
        rows.append((sig["t_signal"], f"1h candle closed at {fmt_int(sig['close_ref'])} · "
                                      f"EMA 20 crossed {sens} EMA 50"))
    else:
        rows.append((sig["t_signal"], f"test signal injected · last 1h close "
                                      f"{fmt_int(sig['close_ref'])}"))
    if sig["proposed_at"]:
        rows.append((sig["proposed_at"], f"proposed in Telegram · expires "
                                         f"{when(sig['expires'], ctx)}"))
    d = sig["decision"]
    if d == APPROVED and sig["consumed"]:
        rec = sig["recorded"]
        rows.append((sig["consumed"]["t"], f"you approved and confirmed · mark "
                                           f"{fmt_int(sig['consumed']['mid']['price'])}"))
        cible = f" · target {fmt_int(rec['target'])}" if rec.get("target") else ""
        rows.append((sig["consumed"]["t"], f"paper position opened at {fmt_int(rec['fill'])} · "
                                           f"stop {fmt_int(rec['stop'])}{cible}"))
    elif d == REJECTED:
        rows.append((sig["decided_at"], "you rejected it"
                     + (f" · reason: {sig['motif']}" if sig.get("motif") else "")))
    elif d == EXPIRED:
        rows.append((sig["expires"], "no answer — the offer expired"))
    elif d == INVALIDATED:
        rows.append((sig["decided_at"], "invalidated — the opposite cross came first"))
    sim = sig["recorded"] or sig["reference"]
    if sim:
        if sim["status"] == "closed":
            rows.append((sim["exit_ts"], f"{CAUSES.get(sim['exit_kind'], sim['exit_kind'])} "
                                         f"reached at {fmt_int(sim['exit'])}"))
        elif sim.get("gap_at"):
            rows.append((sim["gap_at"] + HOUR_S, "no closed candle · kept as it was"))
    items = "".join(f'<li><span class="num lab">{h(when(t, ctx))}</span><span>{h(txt)}</span></li>'
                    for t, txt in sorted(rows, key=lambda r: r[0]))
    return f'<div class="card"><span class="lab">Timeline</span><ul class="chrono">{items}</ul></div>'


def details_fold(sig, ctx) -> str:
    sim = sig["recorded"] or sig["reference"] or {}
    frais = sim.get("fee_entry") or {}
    lignes = [("Strategy", f'{sig["driver"]["strategy"]} · model '
                           f'{sig["driver"]["model_version"][:10]}…'),
              ("Exit rules", "take profit, stop, or an opposite EMA cross · the stop wins inside "
                             "one candle" if sim.get("target") else
                             "stop, or an opposite EMA cross · this version had no target"),
              ("Journal identity", sig["intention_id"] or "not proposed")]
    if sim.get("status") == "closed" and sim.get("net") is not None:
        lignes += [("Gross", fmt_usd(sim["gross"])),
                   ("Fees", f'{money(sim["fees"])} · '
                            f'{D(frais.get("rate", "0")) * 100:.3f} % per side'),
                   ("Funding", fmt_usd(D(sim["funding"]) * -1))]
    if frais:
        lignes.append(("Fee source", f'Hyperliquid userFees, read {when(frais["t_read"], ctx)}'))
    lignes.append(("Slippage model", "0.04 % on the entry and the rule exit · 0.10 % on the stop "
                                     "· the target fills at its level"))
    corps = "".join(f'<dt>{h(k)}</dt><dd>{h(v)}</dd>' for k, v in lignes)
    return (f'<details class="card"><summary>▸ Fees, funding and model details</summary>'
            f'<dl class="kv">{corps}</dl></details>')


def page_trade(sig, snap, ctx) -> str:
    rec, ref = sig["recorded"], sig["reference"]
    blocs = [f'<div class="row"><a class="muted" href="journal.html" '
             f'style="min-height:44px;display:flex;align-items:center">←</a>'
             f'<div><h1 style="font-size:20px">{side_text(sig)}{test_badge(sig, ctx)}</h1>'
             f'<div class="lab">{h(when(sig["t_signal"], ctx, True))} · {DISPLAY} · '
             f'{h(sig["decision_label"])}</div></div></div>',
             result_head(sig, ctx)]
    if rec and rec["status"] == "open":
        blocs.append(open_card(sig, snap, ctx))
    elif sig["decision"] == PENDING:
        blocs.append(pending_card(sig, ctx))
    else:
        plan = rec or ref
        if plan:
            blocs.append(f'<div class="card"><span class="lab">The plan</span>'
                         f'{plan_block(plan)}{version_note(sig, plan)}'
                         f'{risk_block(plan)}</div>')
    if rec and rec["status"] == "closed":
        blocs.append(f"""<div class="card"><span class="lab">Paper execution</span>
<dl class="kv"><dt>Opened</dt><dd>{h(when(rec["start_ts"], ctx, True))} at {fmt_int(rec["fill"])}</dd>
<dt>Closed</dt><dd>{h(when(rec["exit_ts"], ctx, True))} at {fmt_int(rec["exit"])}</dd>
<dt>Size</dt><dd>{fmt_size(rec["size"])} BTC · {h(fmt_cash(rec["notional"], 0))}</dd>
<dt>Held</dt><dd>{rec["held_s"] // HOUR_S} h</dd>
<dt>Best moment</dt><dd>{h(fmt_r(rec["best_r"]))}</dd></dl></div>""")
    if rec and ref and rec.get("r") is not None and ref.get("r") is not None:
        delai = (sig["consumed"]["t"] - sig["t_signal"]) // 60 if sig.get("consumed") else 0
        blocs.append(f"""<div class="card"><span class="lab">Your decision, measured</span>
<div class="g2"><div class="card" style="background:#1E222A;border:0;gap:4px">
<span class="lab">Your trade</span><span class="val">{signed(rec["r"])}</span>
<span class="lab">entry {fmt_int(rec["fill"])}</span></div>
<div class="card" style="background:#1E222A;border:0;gap:4px"><span class="lab">If taken instantly</span>
<span class="val">{signed(ref["r"])}</span><span class="lab">entry {fmt_int(ref["fill"])}</span></div></div>
<div class="row" style="gap:8px"><span class="muted">Decision impact</span>
<span class="num">{signed(sig["delay_impact_r"])}</span>
<span class="lab">{delai} min between the signal and your confirmation</span></div></div>""")
    blocs.append(timeline(sig, ctx))
    blocs.append(details_fold(sig, ctx))
    return shell(f"Trade {sig['label']}", "Journal", "".join(blocs), snap, ctx)


# -- the site ----------------------------------------------------------------------

def views(snap) -> dict:
    sigs = snap["signals"]
    return {"signals": sigs,
            "open": [s for s in sigs if s["recorded"] and s["recorded"]["status"] == "open"],
            "pending": [s for s in sigs if s["decision"] == PENDING]}


def render(snap, ctx) -> dict:
    fichiers = {"index.html": page_home(snap, ctx),
                "journal.html": page_journal(snap, ctx),
                "performance.html": page_performance(snap, ctx)}
    for s in snap["signals"]:
        fichiers[f"trade-{s['n']}.html"] = page_trade(s, snap, ctx)
    return fichiers


def write_site(fichiers: dict, out_dir, *, sole_owner_of=()) -> None:
    """Write the pages, each one replaced atomically.

    `sole_owner_of` names directories this render OWNS ENTIRELY: any `.html`
    left there by an earlier version is removed. Four pages of the previous
    design survived the mobile rewrite and were still served under `test/`
    (found 2026-09-23) — a screen nobody generates any more is a screen
    nobody corrects.
    """
    racine = Path(out_dir)
    racine.mkdir(parents=True, exist_ok=True)
    for nom, texte in fichiers.items():
        cible = racine / nom
        cible.parent.mkdir(parents=True, exist_ok=True)
        tmp = cible.with_name(cible.name + ".tmp")
        tmp.write_text(texte, encoding="utf-8")
        os.replace(tmp, cible)
    ecrits = {(racine / nom).resolve() for nom in fichiers}
    for dossier in sole_owner_of:
        for reste in sorted((racine / dossier).glob("*.html")):
            if reste.resolve() not in ecrits:
                reste.unlink()


def context(*, rendered, driver_sha, fixture=None, live_href="../index.html") -> dict:
    return {"rendered": int(rendered), "driver_sha": driver_sha, "fixture": fixture,
            "live_href": live_href}


def test_site(driver_bytes: bytes, driver_sha: str) -> dict:
    """The TEST scenarios under `test/`: the synthetic journal — both driver
    versions, a target reached, a stop, a rejection, an expiry, an
    invalidation, a current status unknown — and its paused variant."""
    from . import fixtures
    snap = fixtures.snapshot(driver_bytes=driver_bytes)
    ctx = context(rendered=snap["generated_at"], driver_sha=driver_sha,
                  fixture="rare journeys")
    fichiers = {f"test/{nom}": texte for nom, texte in render(snap, ctx).items()}
    pause = fixtures.snapshot(paused=True, driver_bytes=driver_bytes)
    fichiers["test/paused.html"] = page_home(pause, context(
        rendered=pause["generated_at"], driver_sha=driver_sha, fixture="system paused"))
    return fichiers


def dumps(snap) -> str:
    return json.dumps(snap, sort_keys=True, ensure_ascii=False)
