"""THE PAPER DASHBOARD — one snapshot, five static pages, read-only.

Pure: `render(snapshot, ctx)` returns `{relative path: html}`; `write_site`
puts them on disk atomically. Every page reads the SAME snapshot, so a value
shown on two pages is the same value (a test holds it). The visual contract
is the validated UX canvas, version 14: dark, portfolio level, side
navigation, Manrope / Inter / Roboto Mono.

No market chart is drawn: the "Open in TradingView" link carries the symbol
and the timeframe, and the levels to read are listed next to it. The only
curves are internal (cumulative R, drawdown, distribution), in inline SVG.
"""
from __future__ import annotations

import json
import os
from html import escape
from pathlib import Path

from .model import (APPROVED, DISPLAY, EXPIRED, HOUR_S, INVALIDATED, LIVE,
                    MARKET, MINUS, PENDING, REJECTED, SIDES, TEST,
                    TRADINGVIEW_INTERVAL, TRADINGVIEW_SYMBOL, D, fmt_int,
                    fmt_r, fmt_size, fmt_usd, local_time, stop_sign_text)

FONTS = ("https://fonts.googleapis.com/css2?family=Manrope:wght@500;600;700"
         "&family=Inter:wght@400;500;600&family=Roboto+Mono:wght@400;500&display=swap")
TRADINGVIEW = (f"https://www.tradingview.com/chart/?symbol="
               f"{TRADINGVIEW_SYMBOL.replace(':', '%3A')}&interval={TRADINGVIEW_INTERVAL}")
#: BTC maintenance margin at its 40× maximum leverage (half the initial margin).
MAINTENANCE = D("0.0125")

CSS = """
:root{--bg:#0C0D12;--s1:#151720;--s2:#1C1F2A;--line:#2A2E3B;--ink:#F3F4F8;--ink2:#9EA4B3;
--pr:#8B7CFF;--sec:#5B8CFF;--pos:#38C793;--warn:#F5B94C;--crit:#F05D6C}
*{box-sizing:border-box}
body{margin:0;font-family:Inter,system-ui,sans-serif;color:var(--ink);background:var(--bg);font-size:13.5px}
a{color:var(--pr);text-decoration:none}a:hover{color:#A99DFF}
h1,h2,h3{font-family:Manrope,Inter,sans-serif;font-weight:600;margin:0}
.num,.mono{font-family:'Roboto Mono',ui-monospace,monospace;font-variant-numeric:tabular-nums}
.lbl{font-size:11.5px;color:var(--ink2);letter-spacing:.01em}
.card{background:var(--s1);border:1px solid var(--line);border-radius:14px}
.pos{color:var(--pos)}.neg{color:var(--crit)}.warn{color:var(--warn)}.pr{color:var(--pr)}
.pill{display:inline-flex;align-items:center;gap:6px;font-size:11.5px;padding:2px 9px;border:1px solid var(--line);border-radius:999px;color:var(--ink2);white-space:nowrap;background:var(--s2)}
.pill.ok{color:var(--pos);border-color:rgba(56,199,147,.35)}.pill.pr{color:var(--pr);border-color:rgba(139,124,255,.45)}
.pill.wn{color:var(--warn);border-color:rgba(245,185,76,.4)}.pill.cr{color:var(--crit);border-color:rgba(240,93,108,.45)}
.pill.ex{color:var(--sec);border-color:rgba(91,140,255,.45)}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--ink2)}
.dot.approved,.dot.pending{background:var(--pr)}.dot.rejected{background:var(--warn)}.dot.expired{background:var(--sec)}.dot.invalidated{background:var(--ink2)}
.paper{font-family:'Roboto Mono',monospace;font-size:10.5px;letter-spacing:.1em;background:rgba(245,185,76,.15);color:var(--warn);border:1px solid rgba(245,185,76,.5);padding:2px 8px;border-radius:6px;font-weight:500}
.test{font-family:'Roboto Mono',monospace;font-size:10px;letter-spacing:.08em;color:var(--sec);border:1px solid rgba(91,140,255,.5);padding:1px 6px;border-radius:5px;margin-left:6px}
.layout{display:flex;min-height:100vh}
aside{width:216px;flex-shrink:0;display:flex;flex-direction:column;gap:6px;padding:18px 12px;background:var(--s1);border-right:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:10px;padding:4px 10px 16px}
.logo{width:26px;height:26px;border-radius:8px;background:linear-gradient(135deg,#8B7CFF,#5B8CFF);display:inline-block}
.nav{display:flex;flex-direction:column;gap:4px}
.nav a{display:flex;align-items:center;gap:10px;padding:10px 14px;border-radius:10px;color:var(--ink2);font-size:14px;font-weight:500}
.nav a.on{background:rgba(139,124,255,.14);color:var(--ink)}
.nav svg{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.side-status{padding:12px;border-radius:10px;background:var(--s2);display:flex;flex-direction:column;gap:6px;font-size:12px;color:var(--ink2)}
main{flex-grow:1;min-width:0;display:flex;flex-direction:column}
.top{display:flex;align-items:center;gap:14px;padding:12px 24px;border-bottom:1px solid var(--line);background:var(--s1)}
.top input{font:inherit;font-size:13px;width:300px;padding:7px 12px;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--ink)}
.btn{font:inherit;font-size:12.5px;padding:6px 12px;border-radius:10px;border:1px solid var(--line);background:var(--s2);color:var(--ink);cursor:pointer}
.content{padding:18px 24px;display:flex;flex-direction:column;gap:14px}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:middle}
th{font-size:11.5px;color:var(--ink2);font-weight:500}
tr.row:hover td{background:rgba(139,124,255,.07)}tr.link{cursor:pointer}
td.num,th.num{text-align:right;white-space:nowrap}
.chip{font:inherit;font-size:12.5px;padding:5px 12px;border-radius:999px;border:1px solid var(--line);background:var(--s2);color:var(--ink2);cursor:pointer}
.chip.on{background:rgba(139,124,255,.18);border-color:var(--pr);color:var(--ink);font-weight:500}
.seg{display:inline-flex;border:1px solid var(--line);border-radius:10px;overflow:hidden}
.seg button{font:inherit;font-size:12.5px;padding:6px 12px;background:transparent;color:var(--ink2);border:0;cursor:pointer}
.seg button.on{background:rgba(139,124,255,.18);color:var(--ink);font-weight:500}
.kpis{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));background:linear-gradient(90deg,rgba(139,124,255,.10),rgba(91,140,255,.04) 60%,transparent)}
.kpi{display:flex;flex-direction:column;gap:3px;padding:12px 16px;min-width:0}
.kpi .v{font-family:'Roboto Mono',monospace;font-size:20px;font-weight:500;font-variant-numeric:tabular-nums}
.kpi .s{font-size:11.5px;color:var(--ink2)}
.kv{display:grid;grid-template-columns:max-content 1fr;gap:7px 16px;font-size:13px;margin:0}
.kv dt{color:var(--ink2);margin:0}.kv dd{margin:0;font-family:'Roboto Mono',monospace;font-variant-numeric:tabular-nums}
.g3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px 18px}
.g3>div{display:flex;flex-direction:column;gap:2px}.g3 .v{font-family:'Roboto Mono',monospace;font-size:15px;font-variant-numeric:tabular-nums}.g3 .s{font-size:11px;color:var(--ink2)}
.banner{border-radius:14px;padding:14px 18px;display:flex;flex-direction:column;gap:10px}
.banner.warn{border:1px solid rgba(245,185,76,.6);background:rgba(245,185,76,.10)}
.banner.crit{border:2px solid var(--crit);background:rgba(240,93,108,.10)}
.banner.info{border:1px solid var(--line);background:var(--s2)}
.banner h1{font-size:17px}
.mbar{display:flex;flex-wrap:wrap;gap:8px 22px;padding:8px 14px;border-radius:10px;background:var(--s2);font-size:12px;color:var(--ink2)}
.mbar b{font-family:'Roboto Mono',monospace;font-weight:500;color:var(--ink);margin-left:6px}
.cols{display:grid;grid-template-columns:minmax(0,8fr) minmax(0,5fr);gap:14px;align-items:start}
.col{display:flex;flex-direction:column;gap:12px}
.tv{display:inline-flex;align-items:center;gap:8px;background:linear-gradient(135deg,#8B7CFF,#5B8CFF);color:#fff;font-weight:500;font-size:13px;padding:9px 14px;border-radius:10px;white-space:nowrap}
.big{font-family:'Roboto Mono',monospace;font-size:28px;font-weight:500}
.chrono{list-style:none;padding:0;margin:0;font-size:12.5px}
.chrono li{display:grid;grid-template-columns:128px 1fr 76px;gap:12px;padding:7px 0;border-bottom:1px solid var(--line);align-items:baseline}
.chrono .t{font-family:'Roboto Mono',monospace;color:var(--ink2);font-size:11.5px}
.src{font-family:'Roboto Mono',monospace;font-size:10.5px;color:var(--ink2);text-align:right}.src.rec{color:var(--pr)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.three{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
details summary{cursor:pointer;color:var(--ink2)}
.muted{color:var(--ink2)}
.hidden{display:none}
@media (max-width:900px){.layout{flex-direction:column}aside{width:auto}.kpis,.cols,.two,.three,.g3{grid-template-columns:1fr}}
"""

ICONS = {
    "Dashboard": '<rect x="3" y="3" width="8" height="8" rx="2"></rect><rect x="13" y="3" width="8" height="5" rx="2"></rect><rect x="13" y="11" width="8" height="10" rx="2"></rect><rect x="3" y="14" width="8" height="7" rx="2"></rect>',
    "Signals": '<path d="M3 12h4l3-7 4 14 3-7h4"></path>',
    "Trades": '<path d="M4 17l5-5 4 4 7-8"></path><path d="M16 8h4v4"></path>',
    "Performance": '<rect x="4" y="12" width="3" height="8"></rect><rect x="10.5" y="7" width="3" height="13"></rect><rect x="17" y="4" width="3" height="16"></rect>',
    "Strategies": '<circle cx="12" cy="12" r="3"></circle><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1"></path>',
}
PAGES = (("Dashboard", "index.html"), ("Signals", "signals.html"),
         ("Trades", "trades.html"), ("Performance", "performance.html"),
         ("Strategies", "strategies.html"))

JS = """
(function(){
var r=+document.body.dataset.rendered*1000;
function stale(){var e=document.getElementById('stale');if(!e||!r)return;var m=(Date.now()-r)/60000;
 if(m>3){e.textContent='Data stale · '+Math.round(m)+' min old';e.className='warn';}}
stale();setInterval(stale,30000);
var s=document.getElementById('search');if(s){s.addEventListener('keydown',function(ev){if(ev.key!=='Enter')return;
 var v=s.value.trim(),m=/^#?(\\d+)$/.exec(v);location=m?'trade-'+m[1]+'.html':'signals.html?q='+encodeURIComponent(v);});}
document.querySelectorAll('tr[data-href]').forEach(function(tr){tr.addEventListener('click',function(){location=tr.dataset.href;});});
document.querySelectorAll('[data-group]').forEach(function(g){g.querySelectorAll('button').forEach(function(b){b.addEventListener('click',function(){
 g.querySelectorAll('button').forEach(function(x){x.classList.remove('on')});b.classList.add('on');
 if(window.onSelect)window.onSelect();});});});
})();
"""

SIGNALS_JS = """
(function(){
var rows=[].slice.call(document.querySelectorAll('#sig tbody tr')),page=0,per=15,key='t',dir=-1;
var q=new URLSearchParams(location.search).get('q')||'';
function sel(g){var b=document.querySelector('[data-group="'+g+'"] .on');return b?b.dataset.v:'';}
function show(){var f={decision:sel('decision'),status:sel('status'),source:sel('source')};
 var ok=rows.filter(function(r){for(var k in f){if(f[k]&&r.dataset[k]!==f[k])return false;}
  return !q||r.textContent.toLowerCase().indexOf(q.toLowerCase())>=0;});
 ok.sort(function(a,b){var x=+a.dataset[key]||0,y=+b.dataset[key]||0;return dir*(x-y);});
 var tb=document.querySelector('#sig tbody');rows.forEach(function(r){r.classList.add('hidden')});
 var n=Math.max(1,Math.ceil(ok.length/per));if(page>=n)page=n-1;
 ok.forEach(function(r,i){tb.appendChild(r);if(i>=page*per&&i<(page+1)*per)r.classList.remove('hidden');});
 document.getElementById('pg').textContent=(ok.length?(page*per+1):0)+'–'+Math.min(ok.length,(page+1)*per)+' of '+ok.length;}
window.onSelect=function(){page=0;show();};
document.getElementById('prev').onclick=function(){if(page>0)page--;show();};
document.getElementById('next').onclick=function(){page++;show();};
document.querySelectorAll('th[data-sort]').forEach(function(th){th.style.cursor='pointer';th.onclick=function(){
 if(key===th.dataset.sort)dir=-dir;else{key=th.dataset.sort;dir=-1;}show();};});
if(q){var s=document.getElementById('search');if(s)s.value=q;}
show();})();
"""

PERF_JS = """
window.onSelect=function(){var s=document.querySelector('[data-group="source"] .on').dataset.v,
 d=document.querySelector('[data-group="dec"] .on').dataset.v;
 document.querySelectorAll('[data-view]').forEach(function(e){var v=e.dataset.view;
  e.classList.toggle('hidden',!(v===s||v===s+'-'+d));});};window.onSelect();
"""


# -- formatting ------------------------------------------------------------------

def h(text) -> str:
    return escape(str(text), quote=True)


def when(ts, ctx) -> str:
    if ts is None:
        return "—"
    jour = local_time(ctx["rendered"], with_date=True)[:10]
    complet = local_time(ts, with_date=True)
    return complet[11:] if complet[:10] == jour else complet


def signed(value, fmt) -> str:
    if value is None:
        return "—"
    classe = "pos" if D(value) > 0 else "neg" if D(value) < 0 else ""
    return f'<span class="{classe}">{h(fmt(value))}</span>'


def r_or(sim, *, open_text="open") -> str:
    if sim is None:
        return "—"
    if sim["status"] == "open":
        return open_text
    if sim.get("r") is None:
        return '<span class="warn">incomplete</span>'
    return signed(sim["r"], fmt_r)


def side_text(sig) -> str:
    return f"{MARKET} · {SIDES[sig['side']]}"


def test_badge(sig, ctx) -> str:
    return '<span class="test">TEST</span>' if sig["source"] == TEST or ctx.get("fixture") else ""


def source_label(sig, ctx) -> str:
    return "Test" if sig["source"] == TEST or ctx.get("fixture") else "Live"


def decision_pill(sig) -> str:
    classe = {APPROVED: "pr", PENDING: "pr", REJECTED: "wn", EXPIRED: "ex",
              INVALIDATED: ""}[sig["decision"]]
    return f'<span class="pill {classe}">{h(sig["decision_label"])}</span>'


def status_pill(text) -> str:
    classe = ("ok" if text.startswith("Open") else "wn" if "unknown" in text
              or text.startswith("Paused") else "pr" if "Awaiting" in text else "")
    return f'<span class="pill {classe}">{h(text)}</span>'


def kv(pairs) -> str:
    return '<dl class="kv">' + "".join(f"<dt>{h(k)}</dt><dd>{v}</dd>" for k, v in pairs) + "</dl>"


def cell(label, value, sub) -> str:
    return (f'<div><span class="lbl">{h(label)}</span><span class="v">{value}</span>'
            f'<span class="s">{sub}</span></div>')


def usd_abs(value) -> str:
    return f"{MINUS}{abs(D(value)):.2f} $"


# -- snapshot views ------------------------------------------------------------------

def views(snap) -> dict:
    sigs = snap["signals"]
    ouvertes = [s for s in sigs if s["recorded"] and s["recorded"]["status"] == "open"]
    return {"signals": sigs, "open": ouvertes,
            "pending": [s for s in sigs if s["decision"] == PENDING],
            "live_closed": [s for s in sigs if s["source"] == LIVE and s["recorded"]
                            and s["recorded"]["status"] == "closed"
                            and s["recorded"].get("net") is not None],
            "risk": sum((D(s["recorded"]["stop_loss_gross"]) for s in ouvertes), D(0))}


def paper_pnl(v) -> D:
    return sum((D(s["recorded"]["net"]) for s in v["live_closed"]), D(0))


def strategy_status(snap, v) -> str:
    if snap["status"]["system"] == "paused":
        return "Paused · position not evaluated" if v["open"] else "Paused"
    live = [s for s in v["open"] if s["source"] == LIVE] or v["open"]
    if live:
        s = live[0]
        etat = "Status unknown" if s["status"] == "Status unknown" else SIDES[s["side"]]
        return f"Open · {etat} {s['label']}"
    if v["pending"]:
        return "Flat · signal pending"
    return "Flat"


# -- the shell -------------------------------------------------------------------------

def shell(title, active, body, snap, ctx, *, script="") -> str:
    st = snap["status"]
    en_ligne = st["system"] == "online"
    donnees = "Data up to date" if st["data"] == "up to date" else "Data delayed"
    couleur_d = "var(--pos)" if st["data"] == "up to date" else "var(--warn)"
    nav = "".join(
        f'<a class="{"on" if nom == active else ""}" href="{page}"><svg viewBox="0 0 24 24">'
        f'{ICONS[nom]}</svg>{nom}</a>' for nom, page in PAGES)
    bandeau = ""
    if ctx.get("fixture"):
        bandeau = (f'<div class="banner info"><b>TEST SCENARIOS · {h(ctx["fixture"])}</b>'
                   f'<span class="muted">Injected offline with the same engine, never the live '
                   f'journal. Other test states: <a href="index.html">history · status unknown</a> · '
                   f'<a href="paused.html">system paused</a> · <a href="partial.html">partially filled</a> · '
                   f'<a href="stop-not-confirmed.html">stop not confirmed</a> · '
                   f'<a href="{ctx["live_href"]}">back to the live dashboard</a></span></div>')
    lien_test = ("" if ctx.get("fixture") else
                 '<a class="lbl" href="test/index.html" style="padding:0 12px">Test scenarios ↗</a>')
    derniere = when(st["last_candle_close"], ctx)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{h(title)} · OpenInterests paper</title>
<link rel="stylesheet" href="{FONTS}"><style>{CSS}</style></head>
<body data-rendered="{0 if ctx.get('fixture') else ctx['rendered']}"><div class="layout">
<aside><div class="brand"><span class="logo"></span><span style="font-family:Manrope,sans-serif;font-weight:700;font-size:15px">OpenInterests</span><span class="paper">PAPER</span></div>
<nav class="nav">{nav}</nav><span style="flex-grow:1"></span>{lien_test}
<div class="side-status"><span style="display:flex;align-items:center;gap:8px;color:{'var(--pos)' if en_ligne else 'var(--crit)'}"><span class="dot" style="background:{'var(--pos)' if en_ligne else 'var(--crit)'}"></span>{'System online' if en_ligne else 'System paused'}</span>
<span style="display:flex;align-items:center;gap:8px;color:{couleur_d}"><span class="dot" style="background:{couleur_d}"></span>{donnees}</span>
<span id="stale"></span><span class="num">candle {h(derniere)} · updated {h(when(ctx['rendered'], ctx))}</span><span>Europe/Paris</span></div></aside>
<main><div class="top"><label for="search" class="lbl">Search</label><input id="search" placeholder="signal id (#47), market, strategy…">
<span style="flex-grow:1"></span><button class="btn" onclick="location.reload()">Refresh</button><span class="lbl">Paper account · no key · no capital</span></div>
<div class="content">{bandeau}{body}</div></main></div>
<script>{JS}</script>{('<script>' + script + '</script>') if script else ''}</body></html>"""


# -- pieces ------------------------------------------------------------------------------

def kpi_strip(snap, v, ctx) -> str:
    st = snap["status"]
    tests = any(s["source"] == TEST and s["recorded"] for s in v["signals"])
    pnl = paper_pnl(v)
    ouvertes = v["open"]
    inconnues = sum(1 for s in ouvertes if s["status"] == "Status unknown")
    if st["system"] == "paused":
        systeme, sous = '<span class="neg">Paused</span>', h(st["paused_reason"])
    elif st["data"] != "up to date":
        systeme = '<span class="warn">Online · data delayed</span>'
        sous = f"no 1h candle since {h(when(st['last_candle_close'], ctx))}"
    else:
        systeme, sous = '<span class="pos">Online</span>', "all strategies active"
    attente = v["pending"][0] if v["pending"] else None
    items = [
        ("Paper P&amp;L", signed(pnl, fmt_usd), "recorded trades · all strategies"
         + (" · test excluded" if tests else "")),
        ("Risk to stops", usd_abs(v["risk"]) if ouvertes else "0.00 $",
         f"{len(ouvertes)} position{'s' if len(ouvertes) != 1 else ''} · 1 R each"
         if ouvertes else "no open position"),
        ("Open positions", str(len(ouvertes)),
         f"{inconnues} status unknown" if inconnues else
         (" · ".join(f"EMA {SIDES[s['side']].lower()}" for s in ouvertes) or "—")),
        ("Pending signals", str(len(v["pending"])),
         f'<span class="pr">{attente["label"]} · expires {h(when(attente["expires"], ctx))}</span>'
         if attente else "—"),
        ("System status", systeme, sous),
        ("Last update", h(when(ctx["rendered"], ctx)), "Europe/Paris"),
    ]
    return '<div class="card kpis">' + "".join(
        f'<div class="kpi"><span class="lbl">{k}</span><span class="v">{val}</span>'
        f'<span class="s">{s}</span></div>' for k, val, s in items) + "</div>"


def market_bar(snap, ctx) -> str:
    m = snap["market"]
    if not m:
        return '<div class="mbar">No Hyperliquid market data recorded yet.</div>'
    parts = []
    if m.get("mid"):
        parts.append(f"<span>Mark<b>{fmt_int(m['mid']['price'])}</b></span>")
    if m.get("funding_rate") is not None:
        parts.append(f"<span>Funding rate<b>{D(m['funding_rate']) * 100:.4f} %/h</b></span>")
    if m.get("next_funding_ts"):
        parts.append(f"<span>Next funding<b>{h(when(m['next_funding_ts'], ctx))}</b></span>")
    if m.get("change_24h_pct") is not None:
        valeur = D(m["change_24h_pct"])
        parts.append(f'<span>24h change<b class="{"pos" if valeur >= 0 else "neg"}">'
                     f'{"+" if valeur >= 0 else MINUS}{abs(valeur):.1f} %</b></span>')
    volume = D(m["volume_24h_usd"])
    texte = f"{volume / D(10) ** 9:.1f} B $" if volume >= 10 ** 9 else f"{volume / D(10) ** 6:.0f} M $"
    parts.append(f"<span>24h volume<b>{texte}</b></span>")
    lu = m["mid"]["t_read"] if m.get("mid") else m["last_close_ts"]
    parts.append(f'<span style="margin-left:auto">Hyperliquid market data · read {h(when(lu, ctx))}</span>')
    return '<div class="mbar">' + "".join(parts) + "</div>"


def tradingview(snap, levels, ctx) -> str:
    m = snap["market"]
    prix = fmt_int(m["last_close"]) if m else "—"
    niveaux = " · ".join(f"{k} {fmt_int(val)}" for k, val in levels if val is not None)
    return f"""<div class="card" style="padding:16px 18px;display:flex;flex-direction:column;gap:10px">
<div style="display:flex;justify-content:space-between;align-items:center;gap:12px"><div style="display:flex;flex-direction:column;gap:2px">
<span style="font-family:Manrope,sans-serif;font-weight:600;font-size:14px">Chart · TradingView</span>
<span class="lbl">{TRADINGVIEW_SYMBOL} · 1h · indicators: EMA 20 · EMA 50</span></div>
<a class="tv" href="{TRADINGVIEW}" target="_blank" rel="noopener">Open in TradingView ↗</a></div>
<div style="display:flex;flex-wrap:wrap;gap:8px 18px;align-items:baseline"><span class="lbl">Current paper price <b class="num" style="color:var(--ink);font-weight:500">{prix}</b> · last closed 1h candle</span>
{f'<span class="lbl">Levels to read on the chart: <span class="num" style="color:var(--ink)">{niveaux}</span></span>' if niveaux else ''}</div>
<span class="lbl" style="font-size:11px">No chart is rendered by OpenInterests. TradingView shows Hyperliquid data and native indicators; signal, entry and stop are listed here and on the position card.</span></div>"""


def positions_table(v, ctx) -> str:
    if not v["open"]:
        return ""
    lignes = "".join(
        f'<tr class="row link" data-href="trade-{s["n"]}.html"><td>{side_text(s)}{test_badge(s, ctx)}</td><td>{DISPLAY}</td>'
        f'<td class="num">{fmt_size(s["recorded"]["size"])} BTC</td><td class="num">{fmt_int(s["recorded"]["fill"])}</td>'
        f'<td class="num">{fmt_int(s["recorded"]["stop"])}</td><td class="num">'
        f'{signed(s["recorded"]["unrealized_r"], fmt_r) if s["status"].startswith("Open") else "as of " + h(when(s["recorded"]["last_ts"], ctx))}</td>'
        f'<td>{status_pill(s["status"])}</td></tr>' for s in v["open"])
    return (f'<div class="card" style="padding:4px 8px"><table><thead><tr><th>Open positions</th><th>strategy</th>'
            f'<th class="num">size</th><th class="num">entry</th><th class="num">stop</th><th class="num">unrealised</th>'
            f'<th>status</th></tr></thead><tbody>{lignes}</tbody></table></div>')


def timeline(snap, ctx, limit=8) -> str:
    evenements = list(reversed(snap["events"]))[:limit]
    if not evenements:
        return ""
    lignes = "".join(
        f'<tr class="row"><td class="num">{h(when(e["t"], ctx))}</td><td>'
        f'{("candle " + h(when(e["candle"], ctx)) + " ") if e.get("candle") else ""}{h(e["text"])}</td>'
        f'<td class="num">{h(e["signal"] or "EMA")}</td></tr>' for e in evenements)
    return (f'<div class="card" style="padding:4px 8px"><table><thead><tr><th class="num">time</th><th>event</th>'
            f'<th class="num">signal</th></tr></thead><tbody>{lignes}</tbody></table></div>')


def liquidation(rec, side) -> D:
    entree = D(rec["fill"])
    return entree - side * entree * (1 - MAINTENANCE) / (1 - MAINTENANCE * side)


def position_card(s, snap, ctx) -> str:
    rec = s["recorded"]
    side = s["side"]
    dernier = rec.get("last_price")
    distance = (f"{abs(D(dernier) - D(rec['stop'])) / D(dernier) * 100:.2f} %" if dernier else "—")
    heures = max(0, ctx["rendered"] - rec["start_ts"]) // HOUR_S
    inconnu = s["status"] == "Status unknown"
    net_stop = rec.get("stop_loss_net")
    grille = "".join([
        cell("Market", h(side_text(s)), f"{DISPLAY} · signal {s['label']}"),
        cell("Size", f"{fmt_size(rec['size'])} BTC", f"notional {fmt_int(rec['notional'])} $"),
        cell("Entry", fmt_int(rec["fill"]), "simulated fill at confirmation"),
        cell("Current paper price", fmt_int(dernier) if dernier else "—",
             f"last closed candle {h(when(rec['last_ts'], ctx))}" if dernier else "no closed candle since entry"),
        cell("Unrealised P&L", (f"{signed(rec['unrealized_r'], fmt_r)} · {signed(rec['unrealized'], fmt_usd)}"
                                     if rec.get("unrealized") is not None else "—"),
             "net of fees and funding" + (" · as of the last reliable candle" if inconnu else "")),
        cell("Stop", fmt_int(rec["stop"]), f"{stop_sign_text(side)} · never moved"),
        cell("Distance to stop", distance, "below current price" if side == 1 else "above current price"),
        cell("Modelled loss at stop", f"{usd_abs(rec['stop_loss_gross'])} · 1 R",
             f"net {usd_abs(net_stop)} with fees and stop slippage" if net_stop else "fee rate not read yet"),
        cell("Liquidation estimate", f"≈ {fmt_int(liquidation(rec, side))}", "assumes 1× isolated · not an account value"),
        cell("Leverage · margin", "1× · isolated", "assumption for paper"),
        cell("Fees · funding", (f"{usd_abs(rec['fees_so_far'])} · {signed(D(rec['funding']) * -1, fmt_usd)}"
                                if rec.get("fees_so_far") else "—"), "paid so far"),
        cell("Time in position", f"{heures} h", f"since {h(when(rec['start_ts'], ctx))}"),
    ])
    return (f'<div class="card" style="padding:14px 18px;display:flex;flex-direction:column;gap:12px">'
            f'<div style="display:flex;align-items:center;gap:12px"><h2 style="font-size:17px">Position · '
            f'{side_text(s)}{test_badge(s, ctx)}</h2>{status_pill(s["status"] if not inconnu else "Status unknown")}</div>'
            f'<div class="g3">{grille}</div></div>')


def awaiting_card(s, ctx) -> str:
    e = s["estimate"]
    ref = s["reference"] or {}
    signal = ("EMA 20 ↑ EMA 50" if s["side"] == 1 else "EMA 20 ↓ EMA 50") if s["source"] == LIVE else "Test signal"
    grille = "".join([
        cell("Signal", signal, f"1h close {fmt_int(s['close_ref'])} · {h(when(s['t_signal'], ctx))}"),
        cell("Estimated entry", fmt_int(e["fill"]), "recalculated at confirmation"),
        cell("Size · notional", f"{fmt_size(e['size'])} BTC · {fmt_int(e['notional'])} $", "recalculated at confirmation"),
        cell("Stop", fmt_int(e["stop"]), f"{stop_sign_text(s['side'])} · estimated"),
        cell("Modelled risk", f"{usd_abs(ref['stop_loss_gross'])} · 1 R" if ref else f"{MINUS}10.00 $ · 1 R",
             f"net {usd_abs(ref['stop_loss_net'])} with fees and stop slippage" if ref.get("stop_loss_net") else "fee rate not read yet"),
        cell("Expires", h(when(s["expires"], ctx)), "if no action: expires, outcome still simulated"),
    ])
    etat = "Awaiting approval · Telegram" if s["proposal"] == "proposed" else "Being proposed"
    return (f'<div class="card" style="padding:14px 18px;display:flex;flex-direction:column;gap:12px;border:1px solid rgba(139,124,255,.6)">'
            f'<div style="display:flex;align-items:center;gap:12px"><h2 style="font-size:17px">Signal {s["label"]} · '
            f'{side_text(s)}{test_badge(s, ctx)}</h2><span class="pill pr">{etat}</span></div><div class="g3">{grille}</div></div>')


def flat_card(snap, v, ctx) -> str:
    fermes = [s for s in v["signals"] if s["recorded"] and s["recorded"]["status"] == "closed"]
    if fermes:
        dernier = max(fermes, key=lambda s: s["recorded"]["exit_ts"])
        texte = (f"{DISPLAY} is Flat since {h(when(dernier['recorded']['exit_ts'], ctx))} "
                 f"(signal {dernier['label']} closed by {dernier['recorded']['exit_kind']}).")
    elif snap["status"]["first_run"]:
        texte = (f"{DISPLAY} is Flat: no paper position opened since the first run "
                 f"({h(when(snap['status']['first_run'], ctx))}).")
    else:
        texte = f"{DISPLAY} has not run yet."
    return (f'<div class="card" style="padding:14px 18px;display:flex;flex-direction:column;gap:8px">'
            f'<div style="display:flex;align-items:center;gap:12px"><h2 style="font-size:17px">No open position · portfolio</h2>'
            f'<span class="pill">Flat</span></div><span class="muted">{texte}</span></div>')


def banners(snap, v, ctx) -> str:
    st = snap["status"]
    if st["system"] == "paused":
        return (f'<div class="banner crit"><h1>System paused at {h(when(st["paused_since"], ctx))} — {h(st["paused_reason"])}</h1>'
                + kv([("Positions", f"{len(v['open'])} open · not evaluated"),
                      ("Stops", "rules kept · no stop is evaluated while paused"),
                      ("Action expected", "Maintainer · no proposal, no simulation until repaired"),
                      ("Last reliable data", f"candle {h(when(st['last_candle_close'], ctx))}"),
                      ("Alert", "Telegram · loud"),
                      ("After repair", "missed candles replayed in order, stops first")]) + "</div>")
    if st["data"] != "up to date":
        manquees = [t["t"] for t in snap["ticks"] if t["status"] == "missing"][-st["unknown_streak"]:]
        paires = []
        for s in v["open"]:
            paires += [("Position", f"Open · {side_text(s)} {fmt_size(s['recorded']['size'])} BTC · unchanged"),
                       ("Stop", f"{fmt_int(s['recorded']['stop'])} · kept · applied to every candle once data returns; a stop touched in the gap is a stop")]
        paires += [("Action expected", f"None from you · retry {h(when(st['next_decision'], ctx))}"),
                   ("Last reliable data", f"candle {h(when(st['last_candle_close'], ctx))}"),
                   ("Alert", "Telegram at the 3rd decision without data · loud")]
        return (f'<div class="banner warn"><h1>Status unknown — {DISPLAY}: no closed candle for '
                f'{st["unknown_streak"]} decision{"s" if st["unknown_streak"] > 1 else ""} '
                f'({", ".join(h(when(t + 60, ctx)) for t in manquees)})</h1>{kv(paires)}</div>')
    return ""


def page_dashboard(snap, ctx) -> str:
    v = views(snap)
    st = snap["status"]
    if v["pending"]:
        focus = v["pending"][0]
        principal = awaiting_card(focus, ctx)
        niveaux = [("stop", focus["estimate"]["stop"]), ("est. entry", focus["estimate"]["fill"]),
                   ("signal", focus["close_ref"])]
        droite = ('<div class="card" style="padding:14px 16px;display:flex;flex-direction:column;gap:10px">'
                  '<span class="lbl">Action expected</span>' + kv([
                      ("Where", "Telegram · Approve then Confirm"),
                      ("Deadline", f"{h(when(focus['expires'], ctx))} · 60 min"),
                      ("If no action", "expires · outcome simulated"),
                      ("This page", "read-only")]) + "</div>")
    elif v["open"]:
        focus = v["open"][0]
        principal = position_card(focus, snap, ctx)
        niveaux = [("entry", focus["recorded"]["fill"]), ("stop", focus["recorded"]["stop"]),
                   ("signal", focus["close_ref"])]
        droite = ('<div class="card" style="padding:14px 16px;display:flex;flex-direction:column;gap:10px">'
                  '<span class="lbl">Risk and next action</span>' + kv([
                      ("Risk to stops", f"{usd_abs(v['risk'])} · {len(v['open'])} R · not offset by unrealised P&amp;L"),
                      ("This position", f"{usd_abs(focus['recorded']['stop_loss_gross'])} at stop"),
                      ("Protection", "Stop rule kept · not evaluated while paused" if st["system"] == "paused"
                       else "Stop active · never moved (simulated)"),
                      ("Action expected", "Maintainer · repair the registries" if st["system"] == "paused" else "None"),
                      ("Next event", f"decision {h(when(st['next_decision'], ctx))}"),
                      ("Exit rule", "opposite EMA cross, or stop")]) + "</div>")
    else:
        principal = flat_card(snap, v, ctx)
        niveaux = []
        droite = ('<div class="card" style="padding:14px 16px;display:flex;flex-direction:column;gap:10px">'
                  '<span class="lbl">Next event</span>' + kv([
                      ("Action expected", "None"),
                      ("Next decision", h(when(st["next_decision"], ctx))),
                      ("Entry rule", "EMA 20 crosses EMA 50 on a closed 1h candle")]) + "</div>")
    statut = ('<div class="card" style="padding:14px 16px;display:flex;flex-direction:column;gap:10px">'
              '<span class="lbl">Strategy status</span>' + kv([(DISPLAY, h(strategy_status(snap, v)))]) + "</div>")
    corps = (kpi_strip(snap, v, ctx) + banners(snap, v, ctx)
             + f'<div class="cols"><div class="col">{principal}{market_bar(snap, ctx)}'
             f'{tradingview(snap, niveaux, ctx)}</div><div class="col">{droite}{statut}'
             f'{positions_table(v, ctx)}{timeline(snap, ctx)}</div></div>')
    return shell("Dashboard", "Dashboard", corps, snap, ctx)


# -- Signals -------------------------------------------------------------------------------

def status_key(sig) -> str:
    texte = sig["status"]
    if texte == "Status unknown":
        return "unknown"
    if texte.startswith("Open") or texte == "Simulated · open":
        return "open"
    if texte.startswith("Closed") or texte.startswith("Simulated"):
        return "closed"
    return "other"


def page_signals(snap, ctx) -> str:
    sigs = snap["signals"]

    def compte(pred):
        return sum(1 for s in sigs if pred(s))

    def groupe(nom, options):
        return (f'<span class="lbl">{nom.capitalize()}</span><span data-group="{nom}" style="display:inline-flex;gap:6px;flex-wrap:wrap">'
                + "".join(f'<button class="chip{" on" if i == 0 else ""}" data-v="{val}">{h(lab)}</button>'
                          for i, (val, lab) in enumerate(options)) + "</span>")
    decisions = [("", f"All · {len(sigs)}")] + [
        (d, f"{lab} · {compte(lambda s, d=d: s['decision'] == d)}")
        for d, lab in ((APPROVED, "Approved"), (REJECTED, "Rejected"), (EXPIRED, "Expired"),
                       (INVALIDATED, "Invalidated"), (PENDING, "Awaiting"))]
    statuts = [("", "Any")] + [(k, f"{lab} · {compte(lambda s, k=k: status_key(s) == k)}")
                               for k, lab in (("open", "Open"), ("closed", "Closed"), ("unknown", "Status unknown"))]
    sources = [("", "Any")] + [(k, f"{lab} · {compte(lambda s, k=k: (TEST if ctx.get('fixture') else s['source']) == k)}")
                               for k, lab in ((LIVE, "Live"), (TEST, "Test"))]
    filtres = (f'<div class="card" style="padding:12px 16px;display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center">'
               f'{groupe("decision", decisions)}{groupe("status", statuts)}'
               f'<span class="lbl">Strategy</span><span class="chip on">{DISPLAY}</span>'
               f'<span class="lbl">Market</span><span class="chip on">{MARKET}</span>{groupe("source", sources)}</div>')
    lignes = []
    for s in sorted(sigs, key=lambda s: -s["n"]):
        ref = s["reference"]
        valeur = ref.get("r") if ref else None
        lignes.append(
            f'<tr class="row link" data-href="trade-{s["n"]}.html" data-decision="{s["decision"]}" '
            f'data-status="{status_key(s)}" data-source="{TEST if ctx.get("fixture") else s["source"]}" '
            f'data-t="{s["t_signal"]}" data-outcome="{valeur or ""}">'
            f'<td class="num">{s["label"]}{test_badge(s, ctx)}</td><td class="num">{h(local_time(s["t_signal"], True))}</td>'
            f'<td>{side_text(s)}</td><td>{DISPLAY}</td><td><span class="dot {s["decision"]}"></span> {h(s["decision_label"])}</td>'
            f'<td>{h(s["status"])}</td><td class="num">{r_or(ref) if s["decision"] != INVALIDATED else "—"}</td></tr>')
    table = (f'<div class="card" style="padding:4px 8px"><table id="sig"><thead><tr><th>id</th><th data-sort="t">time ▾</th>'
             f'<th>market</th><th>strategy</th><th>decision</th><th>status</th><th class="num" data-sort="outcome">simulated outcome ⇅</th>'
             f'</tr></thead><tbody>{"".join(lignes)}</tbody></table>'
             f'<div style="display:flex;align-items:center;gap:10px;padding:10px 12px" class="lbl"><span id="pg"></span>'
             f'<span>· click a row to open the trade</span><span style="flex-grow:1"></span>'
             f'<button class="btn" id="prev">‹ Previous</button><button class="btn" id="next">Next ›</button></div></div>')
    vide = ("" if sigs else '<div class="banner info">No signal yet. The strategy decides once an hour, '
            'at the close of each 1h candle plus one minute; an EMA 20 / EMA 50 cross is rare.</div>')
    corps = f'<h1 style="font-size:22px">Signals</h1>{vide}{filtres}{table}'
    return shell("Signals", "Signals", corps, snap, ctx, script=SIGNALS_JS)


# -- Trades ------------------------------------------------------------------------------------

def _sim_block(titre, etiquette, explication, sim, s, ctx, *, recorded) -> str:
    if sim is None:
        return ""
    side = s["side"]
    lignes = [("Entry", f"{fmt_int(sim['fill'])} · simulated fill"),
              ("Size", f"{fmt_size(sim['size'])} BTC · {fmt_int(sim['notional'])} $"),
              ("Stop", f"{fmt_int(sim['stop'])} · {stop_sign_text(side)} · "
                       f"{'touched' if sim.get('exit_kind') == 'stop' else 'not touched'}")]
    frais = sim.get("fee_entry")
    taux = (f"{D(frais['rate']) * 100:.3f} % per side · userFees read {h(when(frais['t_read'], ctx))}"
            if frais else "rate not read yet")
    if sim["status"] == "closed":
        glis = "stop + 0.10 % slippage" if sim["exit_kind"] == "stop" else "next open − 0.04 %" if side == 1 else "next open + 0.04 %"
        if sim["exit_kind"] == "stop" and side == -1:
            glis = "stop + 0.10 % slippage"
        heures = sim["held_s"] // HOUR_S
        lignes += [("Exit", f"{fmt_int(sim['exit'])} · {sim['exit_kind']} · {glis}"),
                   ("Gross", signed(sim["gross"], fmt_usd)),
                   ("Fees", (f"{usd_abs(sim['fees'])} · {taux}" if sim.get("fees") else taux)),
                   ("Funding", f"{signed(D(sim['funding']) * -1, fmt_usd)} · {heures} h · recorded hourly rates")]
        if sim.get("net") is not None:
            lignes.append(("Net", f"{signed(sim['net'], fmt_usd)} = {signed(sim['r'], fmt_r)}"))
            gros = f'<span class="big">{signed(sim["r"], fmt_r)}</span><span class="num">{signed(sim["net"], fmt_usd)} net</span>'
        else:
            lignes.append(("Net", '<span class="warn">incomplete — ' + h("; ".join(sim["incomplete"])) + "</span>"))
            gros = '<span class="big warn">incomplete</span>'
    else:
        lignes += [("Current paper price", f"{fmt_int(sim['last_price'])} · candle {h(when(sim['last_ts'], ctx))}"
                    if sim.get("last_price") else "no closed candle since the start"),
                   ("Unrealised", (f"{signed(sim['unrealized'], fmt_usd)} = {signed(sim['unrealized_r'], fmt_r)} · net of fees and funding"
                                   if sim.get("unrealized") is not None else "—")),
                   ("Fees", taux)]
        gros = f'<span class="big">open</span><span class="num">{signed(sim.get("unrealized_r"), fmt_r) if sim.get("unrealized_r") else ""} unrealised</span>'
    classe = "rec" if recorded else ""
    return (f'<div class="card" style="padding:16px 18px;display:flex;flex-direction:column;gap:10px">'
            f'<div style="display:flex;justify-content:space-between;align-items:baseline"><h3>{titre}</h3>'
            f'<span class="src {classe}">{etiquette}</span></div><span class="muted">{explication}</span>'
            f'<div style="display:flex;gap:14px;align-items:baseline">{gros}</div>{kv(lignes)}</div>')


def _trade_timeline(s, snap, ctx) -> str:
    rows = []
    if s["source"] == LIVE:
        croix = "above" if s["side"] == 1 else "below"
        rows.append((s["t_signal"], f"1h candle closed at {fmt_int(s['close_ref'])} · EMA 20 crossed {croix} EMA 50", False))
    else:
        rows.append((s["t_signal"], f"test signal injected · last 1h close {fmt_int(s['close_ref'])}", True))
    if s["proposed_at"]:
        rows.append((s["proposed_at"], f"signal {s['label']} proposed in Telegram · expires {when(s['expires'], ctx)}", True))
    elif s["proposal"] == "failed":
        rows.append((s["t_signal"], f"not proposed · {s['proposal_why']}", True))
    d = s["decision"]
    if d == APPROVED and s["consumed"]:
        rows.append((s["consumed"]["t"], f"approved · confirmed · mark {fmt_int(s['consumed']['mid']['price'])}", True))
        rec = s["recorded"]
        rows.append((s["consumed"]["t"], f"paper position opened at {fmt_int(rec['fill'])} · stop {fmt_int(rec['stop'])} set", True))
    elif d == APPROVED:
        rows.append((s["decided_at"], f"approved · not consumed in its window ({s['not_consumed']})", True))
    elif d == REJECTED:
        rows.append((s["decided_at"], "rejected" + (f" · reason: {s['motif']}" if s["motif"] else ""), True))
    elif d == EXPIRED:
        rows.append((s["expires"], "expired · no decision · retrospective simulation started", False))
    elif d == INVALIDATED:
        rows.append((s["decided_at"], "invalidated · the opposite cross came before a decision", False))
    sim = s["recorded"] or s["reference"]
    if sim:
        rows.append((sim["start_ts"], f"{sim['candles_evaluated']} candles evaluated · best {fmt_r(sim['best_r'])}", False))
        if sim["status"] == "closed":
            if sim["exit_kind"] == "stop":
                rows.append((sim["exit_ts"], f"stop {fmt_int(sim['stop'])} touched on the 1h candle · stop", False))
            else:
                rows.append((sim["exit_ts"], "candle closed · opposite EMA cross", False))
            net = fmt_r(sim["r"]) + " net" if sim.get("r") is not None else "net incomplete"
            rows.append((sim["exit_ts"], f"{'closed' if s['recorded'] else 'simulation closed'} by {sim['exit_kind']} at {fmt_int(sim['exit'])} · {net}", False))
        elif sim.get("gap_at"):
            rows.append((sim["gap_at"] + HOUR_S, "no closed candle · status unknown · position kept", False))
    items = "".join(f'<li><span class="t">{h(when(t, ctx))}</span><span>{h(txt)}</span>'
                    f'<span class="src {"rec" if rec else ""}">{"recorded" if rec else "derived"}</span></li>'
                    for t, txt, rec in sorted(rows, key=lambda r: r[0]))
    return (f'<div class="card" style="padding:16px 18px;display:flex;flex-direction:column;gap:8px"><h3>Timeline</h3>'
            f'<ul class="chrono">{items}</ul><span class="lbl">recorded = journal entry · derived = computed by the rule</span></div>')


def trade_body(s, snap, ctx) -> str:
    fin = s["recorded"] or s["reference"]
    borne = (f" → {h(when(fin['exit_ts'], ctx))}" if fin and fin.get("exit_ts") else "")
    tete = (f'<div class="card" style="padding:14px 18px;display:flex;flex-wrap:wrap;align-items:center;gap:12px">'
            f'<h2 style="font-size:18px">Signal {s["label"]} · {side_text(s)}{test_badge(s, ctx)}</h2>'
            f'<span class="lbl">{DISPLAY}</span>{decision_pill(s)}{status_pill(s["status"])}'
            f'<span class="lbl" style="margin-left:auto">Source: {source_label(s, ctx)} · '
            f'{h(local_time(s["t_signal"], True))}{borne} · model {s["model_version"][:10]}…</span>'
            f'<span class="lbl" style="flex-basis:100%">Telegram and journal identity: '
            f'<span class="num">{h(s["intention_id"] or "not proposed")}</span></span></div>')
    d = s["decision"]
    if d == INVALIDATED:
        return tete + ('<div class="banner info">Invalidated: the opposite cross came before a decision. '
                       'No position was opened and no outcome is simulated. Counted in All signals, never in Approved.</div>'
                       + _trade_timeline(s, snap, ctx))
    if d == PENDING:
        return tete + ('<div class="banner info">Awaiting your decision in Telegram. The outcome from signal time '
                       'is simulated whatever you decide; the recorded paper trade exists only if you approve and confirm.</div>'
                       + awaiting_card(s, ctx) + _trade_timeline(s, snap, ctx))
    ref_expl = (f"Entry from the {h(when(s['t_signal'], ctx))} closed candle ({fmt_int(s['close_ref'])}), "
                "the same rule for every signal, approved or not. Used to compare decisions.")
    if d == APPROVED and s["recorded"]:
        c = s["consumed"]
        un = _sim_block("1 · Outcome from approval time", "Recorded paper trade",
                        f"Entry from the mark at your confirmation ({fmt_int(c['mid']['price'])} at "
                        f"{h(when(c['t'], ctx))}); stop and size from that fill. This is the paper position that was opened.",
                        s["recorded"], s, ctx, recorded=True)
    else:
        pourquoi = {APPROVED: f"Approved, but the confirmation was not consumed in its window ({h(s['not_consumed'] or '')}): no paper position.",
                    REJECTED: "You rejected this signal" + (f" (reason: {h(s['motif'])})" if s["motif"] else "") + ": no approval time exists.",
                    EXPIRED: f"None. The signal expired at {h(when(s['expires'], ctx))} without a decision, so no approval time exists."}[d]
        un = ('<div class="card" style="padding:16px 18px;display:flex;flex-direction:column;gap:8px">'
              f'<h3>1 · Outcome from approval time</h3><span class="muted">{pourquoi}</span></div>')
        if d != APPROVED:
            tete += ('<div class="banner info">No paper position was opened. The outcome below is a retrospective '
                     'simulation from the signal time, with the same rule as every other signal.</div>')
    deux = _sim_block("2 · Outcome from signal time", "Reference simulation", ref_expl, s["reference"], s, ctx, recorded=False)
    impact = ""
    if d == APPROVED and s["recorded"]:
        delai = (s["consumed"]["t"] - s["t_signal"]) // 60
        valeur = signed(s["delay_impact_r"], fmt_r) if s["delay_impact_r"] is not None else "not yet — both simulations must close"
        impact = (f'<div class="card" style="padding:14px 18px;display:flex;gap:14px;align-items:baseline;flex-wrap:wrap">'
                  f'<h3>3 · Delay impact</h3><span class="big" style="font-size:22px">{valeur}</span>'
                  f'<span class="lbl">approval-time outcome minus signal-time outcome · {delai} min between signal and confirmation · '
                  f'each simulation has its own entry, stop, size and costs</span></div>')
    pied = ""
    if d == EXPIRED:
        pied = '<span class="lbl">Counted in All signals and in Expired, never in Approved. Expired measures whether a decision was taken in time, not the quality of a judgement.</span>'
    return tete + f'<div class="two">{un}{deux}</div>' + impact + _trade_timeline(s, snap, ctx) + pied


def page_trade(s, snap, ctx) -> str:
    autres = " ".join(f'<a class="chip{" on" if x["n"] == s["n"] else ""}" href="trade-{x["n"]}.html">{x["label"]}</a>'
                      for x in sorted(snap["signals"], key=lambda x: -x["n"])[:20])
    corps = (f'<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center"><span class="lbl">Trades</span>{autres}</div>'
             + trade_body(s, snap, ctx))
    return shell(f"Trade {s['label']}", "Trades", corps, snap, ctx)


def page_trades(snap, ctx) -> str:
    decides = [s for s in snap["signals"] if s["decision"] != PENDING] or snap["signals"]
    if not decides:
        corps = ('<h1 style="font-size:22px">Trades</h1><div class="banner info">No signal yet: no trade to show. '
                 'Each signal gets its page as soon as it exists.</div>')
        return shell("Trades", "Trades", corps, snap, ctx)
    return page_trade(max(decides, key=lambda s: s["n"]), snap, ctx)


# -- Performance ----------------------------------------------------------------------------------

def _svg_line(series, *, idx, title, negative=False) -> str:
    w, hgt, pad = 420, 150, 28
    if not series:
        return (f'<div class="card" style="padding:12px 14px"><span class="lbl">{title}</span>'
                f'<p class="muted">n = 0 · nothing to draw yet</p></div>')
    ys = [D(p[idx]) * (-1 if negative else 1) for p in series]
    lo, hi = min(ys + [D(0)]), max(ys + [D(0)])
    if hi == lo:
        hi = lo + 1
    def X(i):
        return pad + (w - 2 * pad) * (i / max(1, len(ys) - 1))
    def Y(v):
        return hgt - pad - (hgt - 2 * pad) * float((v - lo) / (hi - lo))
    points = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(ys))
    couleur = "#F05D6C" if negative else "#8B7CFF"
    zero = Y(D(0))
    return (f'<div class="card" style="padding:12px 14px"><span class="lbl">{title}</span>'
            f'<svg viewBox="0 0 {w} {hgt}" width="100%" role="img" aria-label="{h(title)}">'
            f'<line x1="{pad}" x2="{w - pad}" y1="{zero:.1f}" y2="{zero:.1f}" stroke="#2A2E3B"/>'
            f'<polyline fill="none" stroke="{couleur}" stroke-width="2" points="{points}"/>'
            f'<text x="4" y="{Y(hi) + 4:.1f}" fill="#9EA4B3" font-size="10">{fmt_r(hi * (-1 if negative else 1))}</text>'
            f'<text x="4" y="{Y(lo) + 4:.1f}" fill="#9EA4B3" font-size="10">{fmt_r(lo * (-1 if negative else 1))}</text>'
            f'</svg></div>')


def _svg_hist(values, title) -> str:
    w, hgt, pad = 420, 150, 24
    if not values:
        return (f'<div class="card" style="padding:12px 14px"><span class="lbl">{title}</span>'
                f'<p class="muted">n = 0 · nothing to draw yet</p></div>')
    bornes = [D("-1.25") + D("0.25") * k for k in range(15)]
    comptes = [0] * (len(bornes) - 1)
    for v in values:
        x = min(max(D(v), bornes[0]), bornes[-1] - D("0.0001"))
        comptes[int((x - bornes[0]) / D("0.25"))] += 1
    haut = max(comptes)
    larg = (w - 2 * pad) / len(comptes)
    barres = "".join(
        f'<rect x="{pad + i * larg + 1:.1f}" y="{hgt - pad - (hgt - 2 * pad) * c / haut:.1f}" width="{larg - 2:.1f}" '
        f'height="{(hgt - 2 * pad) * c / haut:.1f}" fill="{"#38C793" if bornes[i] >= 0 else "#F05D6C"}"/>'
        for i, c in enumerate(comptes) if c)
    return (f'<div class="card" style="padding:12px 14px"><span class="lbl">{title}</span>'
            f'<svg viewBox="0 0 {w} {hgt}" width="100%" role="img" aria-label="{h(title)}">{barres}'
            f'<text x="{pad}" y="{hgt - 6}" fill="#9EA4B3" font-size="10">−1.25 R</text>'
            f'<text x="{w - pad - 30}" y="{hgt - 6}" fill="#9EA4B3" font-size="10">+2.25 R</text></svg></div>')


def _perf_view(perf, src, approuves) -> str:
    tout = perf["all"]
    comptes = perf["counts"]
    kpis = [("Net P&amp;L", signed(tout["net_usd"], fmt_usd), f"n = {tout['n']} · from signal time"),
            ("Cumulative R", signed(tout["cum_r"], fmt_r), f"n = {tout['n']}"),
            ("Max drawdown", f"{D(tout['max_dd_r']):.2f} R", "peak to trough"),
            ("Wins / losses", f"{tout['wins']} / {tout['losses']}", f"n = {tout['n']}"),
            ("Average R", signed(tout["avg_r"], fmt_r) if tout["avg_r"] else "—", "per signal"),
            ("Fees and funding", usd_abs(tout["costs_usd"]), "recorded rates"),
            ("Signals", str(comptes["signals"]), f"{tout['n']} resolved · {comptes['open']} open · {comptes['invalidated']} invalidated")]
    bloc = '<div class="card kpis" style="grid-template-columns:repeat(7,minmax(0,1fr))">' + "".join(
        f'<div class="kpi"><span class="lbl">{k}</span><span class="v">{v}</span><span class="s">{s}</span></div>'
        for k, v, s in kpis) + "</div>"
    lignes = ""
    for cle, nom in (("all", "All signals"), (APPROVED, "Approved"), (REJECTED, "Rejected"), (EXPIRED, "Expired")):
        g = perf[cle]
        lignes += (f'<tr class="row"><td>{nom}</td><td class="num">{g["n"]}</td><td class="num">{signed(g["net_usd"], fmt_usd)}</td>'
                   f'<td class="num">{signed(g["cum_r"], fmt_r)}</td><td class="num">{D(g["max_dd_r"]):.2f} R</td>'
                   f'<td class="num">{g["wins"]} / {g["losses"]}</td><td class="num">{signed(g["avg_r"], fmt_r) if g["avg_r"] else "—"}</td>'
                   f'<td class="num">{usd_abs(g["costs_usd"])}</td><td class="num">{g["avg_held_h"] + " h" if g["avg_held_h"] else "—"}</td></tr>')
    rec = perf["approved_recorded"]
    taux = perf["decision_rate"]
    impact = f"{fmt_r(perf['delay_impact_avg_r'])} (n = {perf['delay_impact_n']})" if perf["delay_impact_avg_r"] else "— (n = 0)"
    note = (f'<tr><td colspan="9" class="lbl">Approved, from approval time: {fmt_r(rec["cum_r"])} · n = {rec["n"]} · '
            f'Decision rate {taux[0]} / {taux[1]} · Delay impact {impact}. No edge and no value of the decision filter '
            f'can be concluded at this size.</td></tr>')
    table = (f'<div class="card" style="padding:4px 8px"><table><thead><tr><th>by decision</th><th class="num">n</th>'
             f'<th class="num">net P&amp;L</th><th class="num">cumulative R</th><th class="num">max DD</th><th class="num">wins / losses</th>'
             f'<th class="num">avg R</th><th class="num">fees + funding</th><th class="num">avg held</th></tr></thead>'
             f'<tbody>{lignes}{note}</tbody></table></div>')
    strat = (f'<div class="card" style="padding:4px 8px"><table><thead><tr><th>strategy</th><th>version</th><th class="num">signals</th>'
             f'<th class="num">approved</th><th class="num">open</th><th class="num">net R · all</th><th class="num">net R · approved</th>'
             f'<th class="num">max DD</th></tr></thead><tbody><tr class="row"><td>{DISPLAY}</td><td>v1</td>'
             f'<td class="num">{comptes["signals"]}</td><td class="num">{approuves}</td>'
             f'<td class="num">{comptes["open"]}</td><td class="num">{fmt_r(tout["cum_r"])} n={tout["n"]}</td>'
             f'<td class="num">{fmt_r(rec["cum_r"])} n={rec["n"]}</td><td class="num">{D(tout["max_dd_r"]):.2f} R</td></tr>'
             f'<tr><td colspan="8" class="lbl">One strategy, exploratory. No ranking is drawn from this table.</td></tr></tbody></table></div>')
    return f'<div data-view="{src}" class="col">{bloc}{table}{strat}</div>'


def page_performance(snap, ctx) -> str:
    vues, courbes = "", ""
    for src in ("live", "all"):
        perf = snap["performance"][src]
        approuves = sum(1 for s in snap["signals"] if s["decision"] == APPROVED
                        and (src == "all" or s["source"] == LIVE))
        vues += _perf_view(perf, src, approuves)
        for dec, nom in (("all", "All signals"), (APPROVED, "Approved"), (REJECTED, "Rejected"), (EXPIRED, "Expired")):
            g = perf[dec]
            cumul = _svg_line(g["series"], idx=1, title="Cumulative R · " + nom)
            baisse = _svg_line(g["series"], idx=2, title="Drawdown · " + nom, negative=True)
            histo = _svg_hist(g["distribution"], "Distribution · R · n = " + str(g["n"]))
            courbes += f'<div data-view="{src}-{dec}" class="three">{cumul}{baisse}{histo}</div>'
    selecteurs = ('<div class="card" style="padding:12px 16px;display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center">'
                  f'<span class="lbl">Strategy</span><span class="chip on">{DISPLAY} (the only one)</span>'
                  '<span class="lbl">Signals</span><span class="seg" data-group="source"><button class="on" data-v="live">Live</button>'
                  '<button data-v="all">Live + test</button></span>'
                  '<span class="lbl">Curves</span><span class="seg" data-group="dec"><button class="on" data-v="all">All signals</button>'
                  '<button data-v="approved">Approved</button><button data-v="rejected">Rejected</button>'
                  '<button data-v="expired">Expired</button></span>'
                  '<span class="lbl">Outcomes from signal time, closed and complete; approved also from approval time.</span></div>')
    corps = f'<h1 style="font-size:22px">Performance</h1>{selecteurs}{vues}{courbes}'
    return shell("Performance", "Performance", corps, snap, ctx, script=PERF_JS)


# -- Strategies ------------------------------------------------------------------------------------

def page_strategies(snap, ctx) -> str:
    perf = snap["performance"]["live"]
    v = views(snap)
    etat = "Paused" if snap["status"]["system"] == "paused" else "Active"
    frais = [s["reference"]["fee_entry"] for s in snap["signals"] if s["reference"] and s["reference"].get("fee_entry")]
    dernier_frais = (f"{D(frais[-1]['rate']) * 100:.3f} % per side, taker · userFees.userCrossRate of "
                     f"{frais[-1]['address'][:6]}…{frais[-1]['address'][-4:]}, read {when(frais[-1]['t_read'], ctx)}"
                     if frais else "userFees.userCrossRate of the machine account, per side, same UTC day only")
    table = (f'<div class="card" style="padding:4px 8px"><table><thead><tr><th>strategy</th><th>v</th><th class="num">signals</th>'
             f'<th class="num">open positions</th><th class="num">net R</th><th class="num">max drawdown</th><th>status</th></tr></thead>'
             f'<tbody><tr class="row"><td>{DISPLAY}</td><td>v1</td><td class="num">{perf["counts"]["signals"]}</td>'
             f'<td class="num">{len(v["open"])}</td><td class="num">{fmt_r(perf["all"]["cum_r"])}</td>'
             f'<td class="num">{D(perf["all"]["max_dd_r"]):.2f} R</td><td><span class="pill {"ok" if etat == "Active" else "cr"}">{etat}</span></td></tr></tbody></table></div>')
    regles = kv([("Version", "v1"), ("Market", MARKET),
                 ("Timeframe", "1h closed candles · decision at close + 1 min"),
                 ("Entry rule", "EMA 20 crosses EMA 50 on a closed 1h candle: above → long, below → short"),
                 ("Exit rule", "Opposite EMA cross at a decision, or stop"),
                 ("Stop", "2 % from the simulated fill, never moved · below entry for a long, above for a short"),
                 ("Sizing", "1 R = 10 $ → size = 10 $ / stop distance"),
                 ("Activated", h(when(snap["status"]["first_run"], ctx)) if snap["status"]["first_run"] else "not yet run"),
                 ("Signals", str(perf["counts"]["signals"]))])
    details = kv([("Identifier", f"driver-ema-v1 · DRIVER.json {ctx['driver_sha'][:8]}…{ctx['driver_sha'][-4:]} · model {snap['model_version'][:10]}…"),
                  ("Prices", "Hyperliquid 1h candles, close · paper fill = signal close ± 0.04 % (adverse)"),
                  ("Estimated vs entry", "before confirmation: estimated entry from the signal close · at confirmation: entry, stop, size and risk recalculated from the mark"),
                  ("Stop fill", "stop level ± 0.10 % (adverse) · stop wins if stop and exit touch the same candle"),
                  ("Fees", h(dernier_frais)),
                  ("Funding", "recorded hourly fundingHistory rates × entry notional"),
                  ("Leverage", "1× isolated assumed · liquidation shown as an estimate only"),
                  ("Missing data", "no decision · position and stop kept · Status unknown recorded"),
                  ("Approval", "Telegram · Approve then Confirm within 60 s · a signal expires at the next decision (60 min)"),
                  ("Recorded paper trade", "the simulation from approval time · the simulation from signal time is the reference for comparing decisions"),
                  ("Any change", "new version, new hash · the previous journal is closed and kept")])
    carte = (f'<div class="card" style="padding:16px 18px;display:flex;flex-direction:column;gap:12px">'
             f'<div style="display:flex;gap:12px;align-items:center"><h2 style="font-size:17px">{DISPLAY}</h2>'
             f'<span class="pill {"ok" if etat == "Active" else "cr"}">{etat}</span></div>{regles}'
             f'<details><summary>Technical details and simulation assumptions</summary><div style="margin-top:10px">{details}</div></details>'
             f'<span class="lbl">This strategy exists to test the experience. Its results are recorded, not evaluated.</span></div>')
    return shell("Strategies", "Strategies", f'<h1 style="font-size:22px">Strategies</h1>{table}{carte}', snap, ctx)


# -- the two interface fixtures (cannot occur in paper) --------------------------------------------

def page_state_fixture(cle, fixture, snap, ctx) -> str:
    grille = "".join(cell(k, h(v), h(sub)) for k, v, sub in fixture["rows"])
    corps = (f'<div class="banner crit"><h1>{h(fixture["title"])}</h1>'
             f'<span class="pill cr" style="align-self:flex-start">TEST SCENARIO · cannot occur in paper</span></div>'
             f'<div class="card" style="padding:14px 18px;display:flex;flex-direction:column;gap:12px">'
             f'<div style="display:flex;align-items:center;gap:12px"><h2 style="font-size:17px">Position · {MARKET} · LONG'
             f'<span class="test">TEST</span></h2>{status_pill(fixture["status"])}</div><div class="g3">{grille}</div></div>'
             f'<div class="card" style="padding:14px 16px;display:flex;flex-direction:column;gap:10px">'
             f'<span class="lbl">Risk to stops</span>{kv([("This position", h(fixture["risk"])), ("Meaning", h(fixture["risk_sub"]))])}</div>')
    return shell(fixture["title"], "Dashboard", corps, snap, ctx)


# -- the site ----------------------------------------------------------------------------------------

def render(snap, ctx) -> dict:
    fichiers = {"index.html": page_dashboard(snap, ctx), "signals.html": page_signals(snap, ctx),
                "trades.html": page_trades(snap, ctx), "performance.html": page_performance(snap, ctx),
                "strategies.html": page_strategies(snap, ctx)}
    for s in snap["signals"]:
        fichiers[f"trade-{s['n']}.html"] = page_trade(s, snap, ctx)
    return fichiers


def write_site(fichiers: dict, out_dir) -> None:
    racine = Path(out_dir)
    racine.mkdir(parents=True, exist_ok=True)
    for nom, texte in fichiers.items():
        cible = racine / nom
        cible.parent.mkdir(parents=True, exist_ok=True)
        tmp = cible.with_name(cible.name + ".tmp")
        tmp.write_text(texte, encoding="utf-8")
        os.replace(tmp, cible)


def context(*, rendered, driver_sha, fixture=None, live_href="../index.html") -> dict:
    return {"rendered": int(rendered), "driver_sha": driver_sha, "fixture": fixture,
            "live_href": live_href}


def dumps(snap) -> str:
    return json.dumps(snap, sort_keys=True, ensure_ascii=False)


def test_site(driver_bytes: bytes, driver_sha: str) -> dict:
    """The TEST scenarios, under `test/`: the full site of the synthetic
    journal (history and a current status unknown), its paused variant, and
    the two interface fixtures that cannot occur in paper."""
    from . import fixtures
    snap = fixtures.snapshot(driver_bytes=driver_bytes)
    ctx = context(rendered=snap["generated_at"], driver_sha=driver_sha,
                  fixture="rare journeys")
    fichiers = {f"test/{nom}": texte for nom, texte in render(snap, ctx).items()}
    pause = fixtures.snapshot(paused=True, driver_bytes=driver_bytes)
    fichiers["test/paused.html"] = page_dashboard(pause, context(
        rendered=pause["generated_at"], driver_sha=driver_sha, fixture="system paused"))
    for cle, fixture in fixtures.STATE_FIXTURES.items():
        fichiers[f"test/{cle}.html"] = page_state_fixture(cle, fixture, snap, context(
            rendered=snap["generated_at"], driver_sha=driver_sha, fixture=fixture["status"]))
    return fichiers
