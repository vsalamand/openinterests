"""THE MOMENTUM WEB — the frozen UX of 2026-10-05 (reviews repo `09-screener-home`,
`UX-FIGEE.md`): the Screener as the home page, the same on the phone and the desktop.

- The Screener lists only the trade candidates — the plans in their window, still
  to decide, tradable now (Vincent, 2026-10-13): no position (Positions lists them), no plan whose
  stop the price has crossed, none on a market in position; a plan that cannot be executed on Testnet
  (not listed there, a builder-deployed « xyz: » market) stays visible in grey, as
  in Telegram, and never looks approvable. Each row: logo, name, its side (« Long » green, « Short »
  red), 24h volume, the price, and the one figure that matters — the RR at the price now for a plan, in
  neutral white, the change since the fill for a position, a short's gaining as the price falls.
- The header: the strategy, a small search icon, « Last scan HH:MM Paris » and a
  countdown to the next scheduled scan (no scan button: a scan costs 501 to 1,102
  of Hyperliquid's weight, Vincent 2026-10-05).
- Prices move in real time in the browser, from Hyperliquid's public WebSocket
  (Mainnet mids for the plans, Testnet's for the positions): no read from the VPS.
- No brand line, no campaign sentence: « Testnet » alone (Vincent, 2026-10-05).
"""
from __future__ import annotations

import json
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from html import escape
from zoneinfo import ZoneInfo

from . import chart, entry_rr
from .record import ms

D = Decimal
PARIS = ZoneInfo("Europe/Paris")
H4_MS = 4 * 3600 * 1000
#: The detection's timer: every 4h close, five seconds after (deploy/…-detect.timer).
SCAN_DELAY_MS = 5_000
LOGO = "https://app.hyperliquid.xyz/coins/{}.svg"
STRATEGY = "Momentum Breakout Swing"
#: THE FIFTH TAB, Strategies (Strategy Editor, mandate §1.1), after Vincent's visual validation — named « Playbook »
#: (Vincent, 2026-10-27: the tab only; « strategy » stays everywhere else)
TABS = (("Markets", "index.html"), ("Positions", "positions.html"),
        ("Journal", "journal.html"), ("Performance", "performance.html"),
        ("Playbook", "strategies/"))
FONTS = ("https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600"
         "&display=swap")


def h(x) -> str:
    return escape(str(x), quote=True)


def short(coin: str) -> str:
    return coin.split(":")[-1]


def paris(ms_: int) -> str:
    return datetime.fromtimestamp(ms_ / 1000, timezone.utc).astimezone(PARIS).strftime("%H:%M")


def price_text(x) -> str:
    """A price as Hyperliquid quotes it (`chart.price_decimals`), in dollars."""
    x = D(str(x))
    q = D(1).scaleb(-chart.price_decimals(x))
    return f"${x.quantize(q, rounding=ROUND_HALF_UP):,}"


def volume_text(x) -> str:
    x = D(str(x))
    for unit, size in (("B", D(10) ** 9), ("M", D(10) ** 6), ("K", D(10) ** 3)):
        if x >= size:
            return f"${x / size:.1f}{unit} Vol"
    return f"${x:.0f} Vol"


def next_scan_ms(now_ms: int) -> int:
    """The next scheduled detection: the next 4h close, plus five seconds."""
    return (now_ms - SCAN_DELAY_MS) // H4_MS * H4_MS + H4_MS + SCAN_DELAY_MS


def left_text(ms_left: int) -> str:
    minutes = max(0, ms_left) // 60_000
    return f"{minutes // 60} h {minutes % 60:02d} min" if minutes >= 60 else f"{minutes} min"


# -- what the list holds -------------------------------------------------------------

def is_candidate(f, now_ms: int) -> bool:
    """A plan in its window, still to decide — never one the engine withdrew (its configuration invalidated, its
    contract failed, its price past its stop or its Target: Builder cadrage 42, § 2)."""
    w = f.get("entry_window") or {}
    return (f.get("status") == "active" and f.get("target") is not None
            and not (f.get("setup_invalidated") or f.get("failed"))
            and w.get("state") in ("waiting", "triggered")
            and f["execution"]["state"] == "not entered"
            and f["decision"]["choice"] == "pending"
            and now_ms < ms(f["signal_expires_at"]))


def is_open(f) -> bool:
    return f.get("status") == "active" and f["execution"]["state"] == "declared"


def executable(f, testnet_marks: dict) -> bool:
    """Testnet can take the order: a contract it lists, not a builder's market
    (« xyz: » markets are not executed on Testnet yet). Testnet unread: no."""
    return ":" not in f["instrument"] and f["instrument"] in testnet_marks


def is_short(f) -> bool:
    return f.get("direction") == "short"


def rr_now(f, price) -> "Decimal | None":
    """The RR of an order sent at `price`: to the plan's Target over to its stop, both sides (Vincent,
    2026-10-13). None once the price has crossed the stop — at or under a long's, at or above a short's. ONE MATHS with
    the strategy's minimum at entry (`entry_rr`, Vincent 2026-10-16), which compares it before this rounding."""
    rr = entry_rr.rr_at(f, price)
    return None if rr is None else rr.quantize(D("0.1"), rounding=ROUND_HALF_UP)



def change_pct(f, mark) -> "Decimal | None":
    """A position's change since its fill, in %, as the position gains: a short gains as the price falls."""
    if mark is None:
        return None
    change = (D(str(mark)) / D(f["execution"]["declared"]["entry_price"]) - 1) * 100
    return (-change if is_short(f) else change).quantize(D("0.01"))


def side_pill(f) -> str:
    """LONG AND SHORT AT A GLANCE (Vincent, 2026-10-13): « Long » green, « Short » red."""
    return ('<span class="pill side short">Short</span>' if is_short(f)
            else '<span class="pill side">Long</span>')


# -- the page ------------------------------------------------------------------------

CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:#0A0A0B;color:#F2F2F0;font:15px/1.4 'IBM Plex Sans',system-ui,sans-serif;
 -webkit-font-smoothing:antialiased;padding-bottom:calc(76px + env(safe-area-inset-bottom))}
a{color:inherit;text-decoration:none}
body.detail{padding-bottom:0}
.wrap{max-width:1180px;margin:0 auto}
.sec{color:#9A9A96}.mut{color:#6E6E6A}.pos{color:#4ADE80}.neg{color:#FB7185}
.oi-sk{display:inline-block;min-width:4.5em;min-height:1em;border-radius:6px;color:transparent!important;vertical-align:middle;
 background:linear-gradient(90deg,#1C1C20 0%,#26262B 50%,#1C1C20 100%);background-size:200% 100%;animation:oisk 1.4s ease-in-out infinite}
.oi-sk.blk{display:block;width:100%;min-width:0}.oi-sk.btn{height:44px;border-radius:12px}
@keyframes oisk{0%{background-position:100% 0}100%{background-position:-100% 0}}
@media (prefers-reduced-motion:reduce){.oi-sk{animation:none}}
.top{display:flex;align-items:center;gap:10px;padding:14px 16px 0;min-height:30px}
/* THE WAY BACK STAYS IN REACH (Vincent, 2026-10-19): on a detail page the top bar holds while one scrolls; on a phone
   the back button sits at its left, on the account menu's line (Vincent, 2026-10-20); on a desktop the bar's tabs are
   the way back, the button stays put (held, it would lie over the chart) */
body.detail .top{position:sticky;top:env(safe-area-inset-top,0px);z-index:30;background:#0A0A0B;padding-bottom:8px}
body.detail :not(.brow)>.backbtn{display:flex;position:sticky;top:calc(env(safe-area-inset-top,0px) + 10px);z-index:31;margin-top:-48px}
.grow{flex:1}
.stratrow{display:flex;align-items:center;gap:10px;margin:12px 16px 0}
.sub .by{color:#9A9A96}.sub .vol:not(:empty)+.by::before{content:" · "}
.strat{flex:1;min-width:0;display:flex;align-items:center;gap:8px;min-height:44px;padding:10px 12px;
 border-radius:10px;background:#141416;border:1px solid #232327;color:#F2F2F0;font:500 15px inherit;
 font-family:inherit}
.strat svg,.iconbtn svg{width:18px;height:18px;stroke:#9A9A96;fill:none;stroke-width:2;stroke-linecap:round}
.iconbtn{display:inline-flex;align-items:center;justify-content:center;flex:none;width:44px;height:44px;
 border-radius:12px;border:1px solid #2A2A2F;background:#141416}
.iconbtn svg{stroke:#F2F2F0;width:21px;height:21px}
.scanline{display:flex;align-items:center;gap:8px;padding:12px 16px 0;font-size:13px;color:#9A9A96}
.dot{display:inline-block;width:7px;height:7px;border-radius:4px;background:#4ADE80;margin-right:6px}
.lh{display:flex;justify-content:space-between;padding:14px 16px 6px;font-size:11.5px;letter-spacing:.08em;
 text-transform:uppercase;color:#7A7A76;border-bottom:1px solid rgba(255,255,255,.06)}
.row{display:flex;align-items:center;gap:12px;padding:11px 16px;border-bottom:1px solid rgba(255,255,255,.06)}
.logo{width:42px;height:42px;border-radius:21px;flex:none;background:#1B1B1F;object-fit:cover}
.mid{flex:1;min-width:0}
.name{font-size:17px;font-weight:600;display:flex;align-items:center;gap:8px}
.sub{font-size:13.5px;color:#9A9A96;font-variant-numeric:tabular-nums}
.end{text-align:right;flex:none;font-variant-numeric:tabular-nums}
.px{font-size:16px;font-weight:600}
.fig{font-size:15px;font-weight:600;margin-top:2px}
.dex{font-size:11px;font-weight:500;color:#9A9A96;border:1px solid #2A2A2F;border-radius:5px;padding:1px 5px}
.pill.short{background:#2A1418;color:#FB7185}
.pill{font-size:11.5px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;padding:2px 7px;
 border-radius:5px;background:#13241A;color:#4ADE80}
.col,.lh.d{display:none}
.ptitle{padding:14px 16px 0;font-size:28px;font-weight:600;letter-spacing:-.01em}
.jseg{display:flex;gap:4px;margin:12px 16px 0;padding:4px;border-radius:12px;background:#111113;border:1px solid #1F1F24}
.jseg .sg{flex:1;min-height:36px;border:0;border-radius:9px;background:transparent;color:#9A9A96;font-family:inherit;font-size:14px;font-weight:500;padding:0}
.jseg .sg.sgon{background:#232327;color:#F2F2F0}
.chips{display:flex;gap:6px;margin:10px 16px 0;overflow-x:auto;scrollbar-width:none}.chips::-webkit-scrollbar{display:none}
.chips .ch{flex:none;min-height:32px;padding:0 12px;border-radius:16px;border:1px solid #26262B;background:transparent;color:#9A9A96;font-family:inherit;font-size:13.5px;white-space:nowrap}
.chips .ch.on{background:#232327;border-color:#232327;color:#F2F2F0}
.row.vrow{padding-left:32px;min-height:0}.row.vrow .name{font-size:14.5px;color:#C8C8C4}
.acct.exec .xs{flex:1;display:grid;gap:6px}.acct.exec .xt{margin-bottom:2px}
.acct.exec .xl{display:flex;align-items:baseline;gap:10px}.acct.exec .xl i{flex:1;text-transform:none;letter-spacing:0;font-size:15px;color:#C8C8C4}
.acct.exec .xl b{font-size:20px;margin:0}.acct.exec .xl span{font-size:13px}
.acct{margin:12px 16px 0;padding:16px;border-radius:14px;background:#111113;border:1px solid #1F1F24;display:flex;justify-content:space-between;align-items:flex-end}
.acct i{display:block;font-style:normal;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:#8C8C88}
.acct b{display:block;font-size:30px;font-weight:600;margin-top:4px;font-variant-numeric:tabular-nums}
.acct span{font-size:14px;color:#9A9A96}
.amb,.acct b.amb{font-style:normal;color:#F0A93B}
.acct.stack{display:block}.acct.stack b{white-space:nowrap}.acct.stack>span{display:block;margin-top:6px}
.acct.risk{flex-wrap:wrap}.acct.risk .sides{flex-basis:100%;display:flex;gap:18px;margin-top:10px;padding-top:10px;border-top:1px solid #1F1F24;font-size:14px;color:#9A9A96}
.acct.risk .sides b{display:inline;font-size:15px;font-weight:600;margin:0 0 0 6px;color:#F2F2F0}
.acct.usable{display:block}.acct.usable .dexl{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding-top:8px}
.acct.usable .dexl span{font-size:14px;color:#9A9A96}.acct.usable .dexl b{display:block;margin:0;font-size:17px;text-align:right}
.acct.usable .dexl.main b{font-size:30px}.acct.usable .dexl b.amb{font-size:15px;font-weight:500}
.empty{padding:28px 16px;font-size:15px;color:#9A9A96}
.sbar{display:flex;align-items:center;gap:12px;padding:12px 16px 10px}
.sfield{flex:1;display:flex;align-items:center;gap:8px;height:42px;padding:0 12px;border-radius:12px;
 background:#17171A;border:1px solid #2A2A2F}
.sfield input{flex:1;min-width:0;background:none;border:0;outline:0;color:#F2F2F0;font:16px inherit;
 font-family:inherit}
.sfield svg{width:18px;height:18px;flex:none;stroke:#9A9A96;fill:none;stroke-width:2;stroke-linecap:round}
.hero{padding:18px 16px 20px}h1{margin:0;font-size:34px;font-weight:600;letter-spacing:-.015em;line-height:1.1}
.kpi{margin-top:12px;color:#9A9A96}.kpi .k{font-size:16px}.note{padding:14px 16px;font-size:14.5px;color:#9A9A96}
.scancel{font-size:15px;color:#C8C8C4;min-height:44px;display:inline-flex;align-items:center}
nav.tabs{position:fixed;left:0;right:0;bottom:0;display:flex;padding-bottom:env(safe-area-inset-bottom);
 background:#0A0A0B;border-top:1px solid rgba(255,255,255,.09);z-index:2}
nav.tabs a{flex:1;min-height:62px;display:flex;flex-direction:column;align-items:center;
 justify-content:center;gap:4px;font-size:12px;color:#8C8C88}
nav.tabs a.on{color:#F2F2F0;font-weight:600}
nav.tabs svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round}
nav.desk{display:none}
.acctm{position:relative;font-size:13px}
.acctm summary{list-style:none;display:inline-flex;align-items:center;gap:4px;min-height:36px;padding:0 10px;
 border-radius:10px;color:#9A9A96;cursor:pointer}.acctm summary::-webkit-details-marker{display:none}
.acctm summary svg{width:14px;height:14px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round}
.acctm summary svg.acct-i{width:22px;height:22px;stroke-width:1.8}
.acctm[open] summary{background:#1B1B1F;color:#F2F2F0}
.acctmenu{position:absolute;right:0;top:calc(100% + 6px);z-index:30;min-width:220px;padding:6px;border-radius:12px;
 background:#141416;border:1px solid #2A2A2F;box-shadow:0 12px 32px rgba(0,0,0,.5)}
.acctid{padding:8px 10px;color:#6E6E6A;white-space:nowrap;font-variant-numeric:tabular-nums}
.acctmenu a{display:flex;align-items:center;min-height:44px;padding:0 10px;border-radius:8px;font-size:15px;color:#F2F2F0}
@media(hover:hover){.acctmenu a:hover{background:#1F1F24}}
@media(min-width:900px){
 .posx .col{width:104px}.posx .col.st{display:none}.posx .lh.d{gap:12px}
 body{padding-bottom:40px}
 nav.tabs{display:none}
 nav.desk{display:flex;gap:6px}
 nav.desk a{padding:0 12px;min-height:40px;display:inline-flex;align-items:center;color:#8C8C88;font-size:15px}
 nav.desk a.on{color:#F2F2F0}
 .top{padding:14px 24px 12px;border-bottom:1px solid rgba(255,255,255,.06)}
 body.detail :not(.brow)>.backbtn{position:static;margin-top:12px}
 .page{max-width:976px;margin:0 auto}
 .stratrow{margin:16px 0 0;justify-content:flex-start}.strat{flex:none}
 .scanline,.lh,.row,.empty{padding-left:12px;padding-right:12px}
 .lh.m,.row .sub,.row .end,.row .name .pill:not(.side){display:none}
 .row .sub.named{display:block}.row .sub.named .vol{display:none}.row .sub.named .by::before{content:none}
 /* THE JOURNAL AND PERFORMANCE have no desktop columns: their line and their P&L stay (2026-10-13) */
 .row.ledger .sub,.row.ledger .end{display:block}
 .row.watch .sub,.row.watch .end{display:block}
 .lh.d{display:flex}
 .col{display:block;width:130px;text-align:right;font-size:15px;font-variant-numeric:tabular-nums}
 .col.st{width:110px;text-align:left}
 /* MARKETS BY OPEN INTEREST (2026-10-13): seven figures beside the asset */
 .col.n{width:94px}
 .lh .col{font-size:11.5px}
 .row .logo{width:28px;height:28px}.row .name{font-size:15px}
}
"""

ICON_SEARCH = '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5"></circle><path d="M20 20l-4.2-4.2"></path></svg>'
ICON_DOWN = '<svg viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"></path></svg>'
ICON_ACCOUNT = ('<svg class="acct-i" viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"></circle>'
                '<path d="M4.5 20c1.2-3.6 4-5.5 7.5-5.5s6.3 1.9 7.5 5.5"></path></svg>')
TAB_ICONS = {
    "Markets": '<path d="M4 6h16M4 12h10M4 18h6"></path>',
    "Positions": '<path d="M4 17l5-5 4 3 7-8"></path><path d="M4 20h16"></path>',
    "Journal": '<path d="M6 4h12v16H6z"></path><path d="M9 9h6M9 13h6"></path>',
    "Performance": '<path d="M6 20v-6M12 20V8M18 20v-10"></path>',
    "Playbook": '<path d="M5 6h14M5 12h14M5 18h9"></path><circle cx="18" cy="18" r="2"></circle>',
}

#: LIVE PRICES, READ BY THE BROWSER (Vincent, 2026-10-05): Hyperliquid's public
#: WebSocket, `allMids`, Mainnet for the plans and Testnet for the positions; a
#: row keeps its last price if the stream stops. A plan's RR and a position's
#: P&L follow the price. The next-scan countdown follows the clock.
LIVE_JS = r"""
//: THE SKELETON'S HELPER (the design system's, 2026-10-14): the value in place of its skeleton, or « — » on a failure
window.oiSk={done:function(e){e.classList.remove("oi-sk");e.removeAttribute("aria-busy");},
  fill:function(e,html,cls){oiSk.done(e);e.innerHTML=html;(cls||"").split(" ").forEach(function(c){if(c)e.classList.add(c);});},
  fail:function(e,text){oiSk.done(e);e.classList.add("abs");e.textContent=text||"\u2014";}};
//: POSITIONING THE SPOT CACHE DID NOT HOLD (2026-10-14): read here from the public venues, the server's definitions
//: (`spot.live`): CVD 24h, the six 4h candles closed, Σ (2 × taker buy quote − quote volume), its share of the volume;
//: OB depth ±5 %, (bids − asks) ÷ (bids + asks) within 5 % of each venue's own mid, the venues summed
(function(){
var H4=14400000,BOOK={"binance-spot":"https://api.binance.com/api/v3/depth?symbol=%s&limit=1000",
  "coinbase":"https://api.exchange.coinbase.com/products/%s/book?level=2"};
function sg(x){return x<0?"\u2212":x>0?"+":"";}
function r0(x){return (x<0?-1:1)*Math.round(Math.abs(x));}
function tone(x){return x>0?"pos":x<0?"neg":"";}
function msig(x){var a=Math.abs(x),u=[["B",1e9],["M",1e6],["K",1e3]];
  for(var i=0;i<3;i++)if(a>=u[i][1])return sg(x)+"$"+(Math.round(a/u[i][1]*10)/10).toFixed(1)+u[i][0];
  return sg(x)+"$"+Math.round(a);}
function getj(u){return fetch(u).then(function(r){if(!r.ok)throw r.status;return r.json();});}
function cvd(rows,now){var k=rows.filter(function(x){return +x[0]+H4<=now;}).slice(-6);
  if(k.length<6)return null;for(var i=1;i<6;i++)if(+k[i][0]-+k[i-1][0]!==H4)return null;
  var usd=0,vol=0;k.forEach(function(x){usd+=2*(+x[10])-(+x[7]);vol+=+x[7];});return {usd:usd,vol:vol};}
function band(k){var mid=(+k.bids[0][0]+ +k.asks[0][0])/2,b=0,a=0;
  k.bids.forEach(function(l){if(+l[0]>=mid*0.95)b+=l[0]*l[1];});k.asks.forEach(function(l){if(+l[0]<=mid*1.05)a+=l[0]*l[1];});
  return [b,a];}
window.oiSpot={cvd:cvd,band:band,msig:msig};
document.querySelectorAll('[data-sk="cvd"]').forEach(function(e){
  getj("https://api.binance.com/api/v3/klines?symbol="+encodeURIComponent(e.dataset.pair)+"&interval=4h&limit=8").then(function(rows){
    var c=cvd(rows,Date.now());if(!c)throw 0;var s=c.vol>0?r0(c.usd/c.vol*100):null;
    oiSk.fill(e,msig(c.usd)+(s!==null?" <em>"+sg(s)+Math.abs(s)+" % of volume</em>":""),tone(c.usd));
  }).catch(function(){oiSk.fail(e,"\u2014 not read");});});
document.querySelectorAll('[data-sk="book"]').forEach(function(e){
  var v=e.dataset.books.split(" ").map(function(x){var i=x.indexOf(":");return [x.slice(0,i),x.slice(i+1)];});
  Promise.all(v.map(function(x){if(!BOOK[x[0]])throw 0;return getj(BOOK[x[0]].replace("%s",encodeURIComponent(x[1])));})).then(function(bs){
    var b=0,a=0;bs.forEach(function(k){var s=band(k);b+=s[0];a+=s[1];});if(!(b+a>0))throw 0;
    var im=Math.round((b-a)/(b+a)*1e4)/1e4,p=r0(im*100);oiSk.fill(e,sg(p)+Math.abs(p)+" %",tone(im));
  }).catch(function(){oiSk.fail(e,"\u2014 not read");});});
})();
(function(){
var last={main:null,test:null};
function dec(x){x=Math.abs(x);if(!x)return 2;var e=Math.floor(Math.log10(x));return Math.max(0,Math.min(6,4-e));}
function money(x){var d=dec(x);return "$"+x.toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});}
function upd(net,mids){document.querySelectorAll('[data-net="'+net+'"]').forEach(function(r){
  var v=mids[r.dataset.coin];if(v===undefined)return;var p=+v;
  r.querySelectorAll("[data-px]").forEach(function(e){e.textContent=money(p);oiSk.done(e);});
  r.querySelectorAll("[data-fig]").forEach(function(f){
  var sh=r.dataset.side==="short";
  if(r.dataset.kind==="plan"){var s=+r.dataset.stop,t=+r.dataset.target;
    var pre=f.hasAttribute("data-bare")?"":"RR ";
    f.textContent=sh?(p<s?pre+((p-t)/(s-p)).toFixed(1):pre+"—"):(p>s?pre+((t-p)/(p-s)).toFixed(1):pre+"—");}
  else if(r.dataset.kind==="position"){var e=+r.dataset.entry,c=(sh?-1:1)*(p/e-1)*100;
    f.textContent=(c>0?"+":c<0?"−":"")+Math.abs(c).toFixed(2)+" %";
    f.classList.toggle("pos",c>0);f.classList.toggle("neg",c<0);}});
  //: THE DISTANCE TO THE STOP FOLLOWS THE PRICE TOO (2026-10-13, the trade page's Signal line)
  if(r.dataset.kind==="plan")r.querySelectorAll("[data-stopd]").forEach(function(e){var s=+r.dataset.stop,
    d=(r.dataset.side==="short"?s-p:p-s)/p;e.textContent=d>0?"stop −"+(d*100).toFixed(1)+" %":"stop —";});
});}
function held(net,mids){document.querySelectorAll('[data-kind="held"][data-net="'+net+'"]').forEach(function(b){
  var v=mids[b.dataset.coin];if(v===undefined)return;var pnl=(+v-b.dataset.entry)*b.dataset.size+(+b.dataset.carry||0),k=+b.dataset.risk;
  var q=b.querySelector("[data-pnl]"),r=b.querySelector("[data-r]");
  if(q)q.textContent=(pnl>0?"+":pnl<0?"−":"")+"$"+Math.abs(pnl).toFixed(2);
  if(r&&k>0){var x=pnl/k;r.textContent=(x>0?"+":x<0?"−":"")+Math.abs(x).toFixed(1)+"R";}
  var g=b.querySelector("[data-pct]");if(g){var c=(+v/b.dataset.entry-1)*100*(b.dataset.size<0?-1:1);
    g.textContent=(c>0?"+":c<0?"−":"")+Math.abs(c).toFixed(1)+" %";}
  b.classList.toggle("loss",pnl<0);});}
function stream(net,url){var ws;try{ws=new WebSocket(url);}catch(e){return;}
  ws.onopen=function(){ws.send(JSON.stringify({method:"subscribe",subscription:{type:"allMids"}}));};
  ws.onmessage=function(m){try{var d=JSON.parse(m.data);if(d.channel==="allMids"){last[net]=d.data.mids;upd(net,d.data.mids);held(net,d.data.mids);
    document.dispatchEvent(new CustomEvent("oi-mid",{detail:{net:net,mids:d.data.mids}}));}}catch(e){}};
  ws.onclose=function(){setTimeout(function(){stream(net,url);},5000);};}
//: A PRICE THE SERVER LACKED AND NO TICK BROUGHT within 15 s: « — », as before (2026-10-14)
setTimeout(function(){document.querySelectorAll("[data-px].oi-sk").forEach(function(e){oiSk.fail(e);});},15000);
if(document.querySelector('[data-net="main"]'))stream("main","wss://api.hyperliquid.xyz/ws");
if(document.querySelector('[data-net="test"]'))stream("test","wss://api.hyperliquid-testnet.xyz/ws");
function tick(){var n=document.getElementById("nextscan");if(!n)return;var at=+n.dataset.at,m=Math.max(0,Math.floor((at-Date.now())/60000));
  n.textContent="Next scan in "+(m>=60?Math.floor(m/60)+" h "+String(m%60).padStart(2,"0")+" min":m+" min");}
tick();setInterval(tick,30000);
function fund(){var fd=document.querySelector("[data-funding]");if(!fd)return;var l=3600000-Date.now()%3600000,p=function(x){return String(x).padStart(2,"0");};
  fd.textContent=p(Math.floor(l/3600000))+":"+p(Math.floor(l/60000)%60)+":"+p(Math.floor(l/1000)%60);}
fund();setInterval(fund,1000);
//: a page being edited (the builder, a preview) never reloads under its user's hands
//: A TRADE'S PAGE NEVER RELOADS (Vincent, 2026-10-12: the chart and the block jumped every minute): its
//: block and its chart are updated in place
//: a sheet open (`data-still` set while it is) holds the refresh until it closes; the account menu closes outside
//: THE LISTS REFRESH IN PLACE (Vincent, 2026-10-13: the page jumped every minute): the new version is read in the
//: background; unchanged, nothing moves; changed, its content is swapped in place (the scroll kept, the last
//: prices applied again); a content holding its own script (the Profile's sheets) still reloads, only when changed
var pg=document.querySelector(".page"),served=pg?pg.innerHTML:null;
function again(){if(document.querySelector("[data-still]"))return setTimeout(again,60000);
  fetch(location.href,{cache:"no-store"}).then(function(r){if(!r.ok)throw r.status;return r.text();}).then(function(t){
    var nw=new DOMParser().parseFromString(t,"text/html").querySelector(".page");
    if(!nw||!pg||nw.innerHTML===served)return;
    if(nw.innerHTML.indexOf("<script")>=0){location.reload();return;}
    served=nw.innerHTML;pg.innerHTML=served;
    ["main","test"].forEach(function(k){if(last[k]){upd(k,last[k]);held(k,last[k]);}});tick();fund();
  }).catch(function(){}).then(function(){setTimeout(again,60000);});}
if(!document.querySelector("[data-still]")&&!document.getElementById("oidecide")&&!/^\/trade\//.test(location.pathname))
  setTimeout(again,60000);
document.addEventListener("click",function(e){document.querySelectorAll("details.acctm[open]").forEach(function(d){
  if(!d.contains(e.target))d.removeAttribute("open");});});
})();
"""


def skeleton(tag: str = "b", *, cls: str = "", attrs: str = "") -> str:
    """THE SKELETON (the design system's, 2026-10-14): a value the page loads after it is served, a shimmering block
    of its width, no word — `window.oiSk` (`LIVE_JS`) puts the value in its place, or « — » on a real failure."""
    return f'<{tag} class="{(cls + " ") if cls else ""}oi-sk" aria-busy="true"{attrs}></{tag}>'


def logo(coin: str) -> str:
    return (f'<img class="logo" src="{h(LOGO.format(coin))}" alt="" loading="lazy" '
            f'onerror="this.style.visibility=\'hidden\'">')


def name(coin: str) -> str:
    dex = f'<span class="dex">{h(coin.split(":")[0])}</span>' if ":" in coin else ""
    return f"{h(short(coin))}{dex}"


# -- the addresses (Vincent, 2026-10-06) ---------------------------------------------------
#: ONE ADDRESS PER OBJECT, readable: a trade — the same address from the plan to
#: decide to the position and the trade closed —, and each of its orders, whose
#: address stays when it moves from open to filled. The pages are files under
#: these paths (`file_of`); every page resolves its links from the root (`<base>`).
#: NO STRATEGY IN AN ADDRESS (Vincent, 2026-10-12: Ttttt's ALGO trade was under /momentum-breakout/): a trade's
#: number is one for all strategies. The former addresses under /momentum-breakout/ lead to these
#: (`scripts/machine/dashboard_server.py`, `former_address`). NO MARKET PAGE (Vincent, 2026-10-16): every link
#: that opened a market's own page opens the concerned trade's.


def slug(coin: str) -> str:
    """`SUI` → `sui`; `xyz:BRENTOIL` → `xyz-brentoil`."""
    return re.sub(r"[^a-z0-9]+", "-", coin.lower()).strip("-")


def trade_href(coin: str, number: int) -> str:
    return f"/trade/{int(number)}"


def wait_href(rec_id: str) -> str:
    """A WAIT'S PAGE (Mainnet readiness plan, M3, lot P4): its own address, from its identity — it has no number
    before its first proposal, and keeps this address after."""
    return f"/wait/{slug(rec_id)}"


def order_href(coin: str, number: int, oid) -> str:
    return f"{trade_href(coin, number)}/orders/{int(oid)}"


def page_href(f) -> "str | None":
    """A plan's page: its own address when given (`pages.rec_href`: a recommendation numbered as an earlier
    Momentum card), else its trade once it has a number — none before: NO MARKET PAGE (Vincent, 2026-10-16)."""
    if f.get("href"):
        return f["href"]
    n = (f.get("approval") or {}).get("number")
    return trade_href(f["instrument"], n) if n else None


def file_of(href: str) -> str:
    """The file a path is served from (`/a/b` → `a/b/index.html`)."""
    return href.strip("/") + "/index.html"


def redirect(href: str) -> str:
    """A former address, sent on to the object's page (Telegram's older links) — its « #limit » with it (Define Entry,
    lot B5's review: a card proposed again sends its former link through here)."""
    return (f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url={h(href)}">'
            f'<link rel="canonical" href="{h(href)}"><script>location.replace({json.dumps(href)} + location.hash)</script>'
            f'<a href="{h(href)}">{h(href)}</a>')


#: THE TRADER'S PUBLIC ACCOUNT, shown in the account menu: set by the every-minute render from the trader's
#: state (`pages.render_live`); None when unread — the menu then names the network alone.
ACCOUNT = None


@contextmanager
def account(address):
    """The account menu names `address` for the pages rendered within; the former one after."""
    global ACCOUNT
    previous, ACCOUNT = ACCOUNT, address
    try:
        yield
    finally:
        ACCOUNT = previous


def account_menu(network: "str | None") -> str:
    """THE ACCOUNT MENU (Vincent, 2026-10-08 and 2026-10-12): the label at the top right opens the trader's account,
    shortened, and « Capital and risk » — never a main tab. It names « Testnet » there; on Mainnet (`network` None) no
    network is ever named (Vincent, 2026-10-19) and the label is an icon (Vincent, 2026-10-20: « juste un icone suffit
    ici »), so the back button shares its line; the account's short address is inside."""
    from .profile import short_address
    if network:
        who = f"{network} · {short_address(ACCOUNT)}" if ACCOUNT else network
        summary, ident = f"<summary>{h(network)}{ICON_DOWN}</summary>", f'<div class="acctid">{h(who)}</div>'
    else:
        summary = f'<summary aria-label="Account">{ICON_ACCOUNT}</summary>'
        ident = f'<div class="acctid">{h(short_address(ACCOUNT))}</div>' if ACCOUNT else ""
    return (f'<details class="acctm">{summary}<div class="acctmenu">'
            f'{ident}<a href="profile/capital/">Capital and risk</a>'
            f'<a href="profile/notifications/">Notifications</a></div></details>')


def shell(title: str, active: str, body: str, *, network: "str | None" = None, tabs: bool = True) -> str:
    """A page of the frozen UX. A detail view (`tabs=False`) has its back button and
    its buttons held at the bottom, no tab bar (Vincent, 2026-10-05). The account menu names the circuit's network
    (Mainnet readiness plan, M1): « Testnet », never Mainnet (Vincent, 2026-10-19)."""
    if network is None:
        from . import network as net
        network = net.shown()
    bar = "".join(f'<a class="{"on" if t == active else ""}" href="{href}">'
                  f'<svg viewBox="0 0 24 24" aria-hidden="true">{TAB_ICONS[t]}</svg>{t}</a>'
                  for t, href in TABS)
    desk = "".join(f'<a class="{"on" if t == active else ""}" href="{href}">{t}</a>' for t, href in TABS)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            f'<base href="/"><title>{h(title)} · OpenInterests</title><link rel="stylesheet" href="{FONTS}">'
            f'<link rel="stylesheet" href="{STYLE_FILE}"></head><body{"" if tabs else " class=detail"}><div class="wrap">'
            f'<div class="top"><nav class="desk">{desk}</nav><span class="grow"></span>'
            f'{account_menu(network)}</div>'
            f'<div class="page">{body}</div></div>' + (f'<nav class="tabs">{bar}</nav>' if tabs else "")
            + f'<script src="{SCRIPT_FILE}"></script></body></html>')


def _cols(f, kind, *, price, volume, figure, fig_class) -> str:
    """The desktop's columns of a row (board 11); hidden on the phone."""
    status = '<span class="pill">● Open</span>' if kind == "position" else ""
    target = price_text(f["target"]["price"]) if f.get("target") else ""
    return (f'<span class="col st">{status}</span><span class="col">{h(volume.replace(" Vol", ""))}</span>'
            f'<span class="col" data-px>{h(price)}</span><span class="col">{h(target)}</span>'
            f'<span class="col {fig_class}" data-fig>{h(figure)}</span>')


#: THE STRATEGY'S NAME on a plan or a position (Strategy Builder v2 mandate §2.2): read from the
#: plan itself — the Screener shows together every strategy in service, no filter, no version.
STRATEGY_NAMES = {"momentum-breakout-swing": STRATEGY}


#: A UNIT'S WORD ON THE PAGE, THE CARD AND THE LISTS (timeframe mandate §2)
UNIT_WORDS = {"1h": "1H", "4h": "4H", "Daily": "Daily"}


def unit_pair(r: dict) -> str:
    """« Daily → 1H »: a version on its units' closes, its configuration's unit then its entry's, compact (designer
    review, 2026-10-18: the couple seen from Markets and the Telegram list on); « Daily » when the entry is at the
    confirmation; "" for a recommendation of a version before. A record (`configuration`, `trigger`) or its plan
    (`rec_signal`)."""
    sig = r.get("rec_signal") or r
    cfg, trig = sig.get("configuration") or {}, sig.get("trigger") or {}
    if cfg.get("timeframe") not in UNIT_WORDS:
        return ""
    setup, entry = UNIT_WORDS[cfg["timeframe"]], UNIT_WORDS.get(trig.get("timeframe"), UNIT_WORDS[cfg["timeframe"]])
    return setup if setup == entry else f"{setup} → {entry}"


def strategy_line(f: dict) -> str:
    """The strategy under a market, its units after it when it has some: « Pullback in a trend · Daily → 1H »."""
    pair = unit_pair(f)
    return strategy_name(f) + (f" · {pair}" if pair else "")


def strategy_name(f: dict) -> str:
    if f.get("strategy"):                                    # a recommendation's plan names its strategy
        return f["strategy"]["name"]
    spec = f.get("specialist") or "momentum-breakout-swing"
    return STRATEGY_NAMES.get(spec) or spec.replace("-", " ").capitalize()


def money_short(x) -> str:
    """« $82.3M », « $950.0K », « $12 »: a dollar amount in a list's cell."""
    return volume_text(x).replace(" Vol", "")


def signed_pct(x, places="0.1") -> str:
    """« −4.6 % », « +12.8 % »: a change already in percent, its sign spelled."""
    x = D(str(x)).quantize(D(places), rounding=ROUND_HALF_UP)
    return f'{"+" if x > 0 else "−" if x < 0 else ""}{abs(x)} %'


def plan_cols(f, *, values, before, price, volume, figure, fig_class) -> str:
    """MARKETS' DESKTOP COLUMNS (Vincent, 2026-10-13, Markets by OI level): Open interest · OI 24h · Funding ·
    24h vol · Last price · Target · RR — « — » where a figure is not read, never a zero."""
    oi = change = fund = None
    if values:
        oi = D(values[0]) * D(values[1])
        if before is not None and D(str(before)) > 0:
            change = (D(values[0]) / D(str(before)) - 1) * 100
        fund = (D(values[3]) * 100).quantize(D("0.0001"))
    tone = lambda x: "" if x is None or x == 0 else " pos" if x > 0 else " neg"          # noqa: E731
    target = price_text(f["target"]["price"]) if f.get("target") else ""
    #: FUNDING AS HYPERLIQUID SHOWS IT: per hour, the minus spelled, red when negative
    fund_text = "—" if fund is None else ("−" if fund < 0 else "") + f"{abs(fund)} %"
    return (f'<span class="col n">{h(money_short(oi)) if oi is not None else "—"}</span>'
            f'<span class="col n{tone(change)}">{h(signed_pct(change)) if change is not None else "—"}</span>'
            f'<span class="col n{" neg" if fund is not None and fund < 0 else ""}">{h(fund_text)}</span>'
            f'<span class="col n">{h(volume.replace(" Vol", "")) if volume else "—"}</span>'
            f'<span class="col n" data-px>{h(price)}</span><span class="col n">{h(target)}</span>'
            f'<span class="col n {fig_class}" data-fig>{h(figure)}</span>')


def _row(f, kind, *, price, volume, figure, fig_class, grey, href, net, extra_cols=None, sub=None, sub_html=None,
         way=None):
    extra_cols = extra_cols if extra_cols is not None else _cols(f, kind, price=price, volume=volume, figure=figure,
                                                                   fig_class=fig_class)
    data = (f' data-net="{net}" data-coin="{h(f["instrument"])}" data-kind="{kind}"'
            f' data-side="{"short" if is_short(f) else "long"}"'
            + (f' data-stop="{h(f["initial_stop"])}" data-target="{h(f["target"]["price"])}"'
               if kind == "plan" else
               f' data-entry="{h(f["execution"]["declared"]["entry_price"])}"'))
    pill = '<span class="pill">● Open</span>' if kind == "position" else ""
    inner = (f'{logo(f["instrument"])}<div class="mid"><div class="name">{name(f["instrument"])}{side_pill(f)}{pill}</div>'
             #: MARKETS: THE STRATEGY ON ITS OWN LINE under the market, the OI under it on a phone (Vincent, 2026-10-14)
             + (f'<div class="sub named"><span class="vol">{h(volume)}</span><span class="by">{h(strategy_line(f))}</span></div>'
                #: A LINE OF ITS OWN UNDER THE STRATEGY, written by the caller (Positions' « to the stop », swing lot 2)
                + (f'<div class="sub oi">{sub_html}</div>' if sub_html is not None else "") + '</div>'
                if sub is None else
                f'<div class="sub named"><span class="by">{h(strategy_line(f))}</span>'
                #: HOW IT ENTERS, ON THE LINE EVERY WIDTH SHOWS (the four journeys' review, 2026-10-29: a phone said
                #: « Limit $3.4000 », a desktop hid it with the row's other sub-lines)
                + (f'<span class="way"> · {h(way)}</span>' if way else "")
                + f'</div><div class="sub oi">{h(sub)}</div></div>')
             + f'{extra_cols}'
             f'<div class="end"><div class="px" data-px>{h(price)}</div>'
             f'<div class="fig {fig_class}" data-fig>{h(figure)}</div></div>')
    tag = "a" if href else "div"
    return (f'<{tag} class="row{" grey" if grey else ""}"{f" href={chr(34)}{h(href)}{chr(34)}" if href else ""}'
            f'{data}>{inner}</{tag}>')


def screener_body(fiches, *, scan, capture, testnet_marks: dict, now_ms: int, held=frozenset(), oi_before=None,
                  next_close_ms: "int | None" = None, last_scan_ms: "int | None" = None, watching=()) -> str:
    """The home page's body: header, then the plans tradable now (Vincent, 2026-10-13): no position — Positions
    lists them —, no plan whose stop the price has crossed, none on a market where a position is open, whatever
    its strategy (one trade per market): the open plans' and recommendations' and `held`, the account's.
    ORDERED BY OPEN INTEREST IN DOLLARS (Vincent, 2026-10-13, never by RR), a Long before a Short at equal level;
    `oi_before`: `{coin: open interest}` of the capture 24 hours before, the OI 24h column's base."""
    ctx = (capture or {}).get("ctx", {})
    #: THE LAST PASS OF THE ENGINE THAT JUDGED A STRATEGY IN SERVICE (timeframe mandate §5, lot 6), given; the
    #: latest detection's otherwise
    last = last_scan_ms if last_scan_ms is not None else (scan.get("signal_close_ms") or scan.get("decision_ms") if scan else None)
    #: THE NEXT PASS THAT JUDGES A STRATEGY IN SERVICE (timeframe mandate §4), given; the next 4h close otherwise
    nxt = next_scan_ms(now_ms) if next_close_ms is None else next_close_ms + SCAN_DELAY_MS
    head = (f'<div class="stratrow"><span class="grow"></span>'
            f'<a class="iconbtn" href="search.html" aria-label="Search">{ICON_SEARCH}</a></div>'
            f'<div class="scanline"><span><i class="dot"></i>Last scan '
            f'{paris(last) + " Paris" if last else "—"}</span><span class="grow"></span>'
            f'<span id="nextscan" data-at="{nxt}">Next scan in {left_text(nxt - now_ms)}</span></div>'
            '<div class="lh m"><span>Asset · Open interest</span><span>Last price · RR</span></div>'
            '<div class="lh d"><span class="grow">Asset</span><span class="col n">Open interest</span>'
            '<span class="col n">OI 24h</span><span class="col n">Funding</span>'
            '<span class="col n">24h vol</span><span class="col n">Last price</span>'
            '<span class="col n">Target</span><span class="col n">RR</span></div>')
    in_position = set(held) | {f["instrument"] for f in fiches if is_open(f)}
    rows = []
    for f in (f for f in fiches if is_candidate(f, now_ms) and f["instrument"] not in in_position):
        values = ctx.get(f["instrument"])
        price = D(values[1]) if values else D(f["execution"]["suggested"]["entry_price"])
        #: A LIMIT RESTING FROM CONFIRM (M3, lot P4): its RR at its limit, fixed — not the price now's
        at = D(str(f["limit_order"]["price"])) if f.get("limit_order") else price
        rr = rr_now(f, at)
        if rr is None:                                  # its stop crossed: not tradable now
            continue
        #: UNDER THE STRATEGY'S MINIMUM RR AT ENTRY (Vincent, 2026-10-16): listed, greyed like a row Testnet cannot take
        grey = not executable(f, testnet_marks) or entry_rr.rr_refusal(f, at) is not None
        oi = D(values[0]) * D(values[1]) if values else None
        volume = volume_text(values[4]) if values else ""
        #: THE RR COLOURED (Vincent, 2026-10-14); a row Testnet cannot take stays grey
        figure, cls = f"RR {rr}", "mut" if grey else "pos"
        cols = plan_cols(f, values=values, before=(oi_before or {}).get(f["instrument"]), price=price_text(price),
                         volume=volume, figure=figure, fig_class=cls)
        key = (oi is None, -(oi or 0), is_short(f), f["instrument"])
        row = _row(f, "plan", price=price_text(price), volume=volume, figure=figure, fig_class=cls,
                   grey=grey, href=page_href(f), net="main", extra_cols=cols,
                   sub=f"OI {money_short(oi) if oi is not None else '—'}",
                   #: A LIMIT FROM CONFIRM SAYS IT ON ITS ROW (the four journeys' review, 2026-10-29): the order it rests
                   #: at, beside its strategy — never read as an immediate entry
                   way=f"Limit {price_text(D(str(f['limit_order']['price'])))}" if f.get("limit_order") else None)
        rows.append((key, row.replace(" data-fig>", ">") if f.get("limit_order") else row))
    body = head + ("".join(r for _k, r in sorted(rows, key=lambda x: x[0])) if rows else
                   f'<div class="empty">No trade candidate. Next scan {paris(nxt - SCAN_DELAY_MS)} Paris.</div>')
    return body + watching_section(watching, ctx)


def _listed(x) -> list:
    return list(x) if isinstance(x, (list, tuple)) else [x]


def watching_section(watching, ctx) -> str:
    """« WATCHING · WAITING FOR THE ENTRY » (swing trader experience mandate, lot 5, D3): under the tradable plans, one
    row per armed configuration — the strategy and its units, what it waits for and its candles left, its
    invalidation —, by open interest in dollars; nothing when nothing is armed."""
    if not watching:
        return ""
    def oi(w):
        v = ctx.get(w["coin"])
        return D(v[0]) * D(v[1]) if v else None
    rows = []
    for w in sorted(watching, key=lambda w: (oi(w) is None, -(oi(w) or 0), w["coin"], w["strategy"])):
        o = oi(w)
        tag = "a" if w.get("href") else "div"
        rows.append(f'<{tag} class="row watch"' + (f' href="{h(w["href"])}"' if w.get("href") else "")
                    + f' data-coin="{h(w["coin"])}">{logo(w["coin"])}<div class="mid">'
                    f'<div class="name">{h(short(w["coin"]))}</div>'
                    #: DECIDED, SAID IN PLACE (the four journeys' review, 2026-10-29): « Waiting for its 1H trigger · #3 »
                    + (f'<div class="sub"><b class="ok">{h(w["state"])}</b></div>' if w.get("state") else "") +
                    f'<div class="sub">{h(w["strategy"])} · {h(w["pair"])}</div>'
                    f'<div class="sub">{h(w["waits"])}{" · " + h(w["left"]) if w["left"] else ""}</div>'
                    + (f'<div class="sub">{h(w["then"])}</div>' if w.get("then") else "") +
                    f'<div class="sub">Invalid if {h(" or ".join(_listed(w["invalidation"])))}</div></div>'
                    f'<div class="end"><div class="sub">OI {money_short(o) if o is not None else "—"}</div></div></{tag}>')
    return ('<div class="lh watchsec"><span>Watching</span><span>Open interest</span></div>'
            + "".join(rows))


def search_body(fiches, *, capture, now_ms: "int | None" = None) -> str:
    """Every market of the strategy's universe (the latest capture), by 24h volume,
    filtered as one types. NO MARKET PAGE (Vincent, 2026-10-16): a market with a position, or a plan to decide
    (`now_ms`), opens that trade's page; the others open none."""
    ctx = (capture or {}).get("ctx", {})
    trades = {}
    for f in fiches:
        if is_open(f) or (now_ms is not None and is_candidate(f, now_ms)):
            href = page_href(f)
            if href and (f["instrument"] not in trades or is_open(f)):
                trades[f["instrument"]] = href
    rows = []
    for coin, values in sorted(ctx.items(), key=lambda kv: -D(kv[1][4])):
        href = trades.get(coin)
        tag = "a" if href else "div"
        rows.append(f'<{tag} class="row" data-name="{h(short(coin).lower())}"'
                    + (f' href="{h(href)}"' if href else "")
                    + f' data-net="main" data-coin="{h(coin)}">{logo(coin)}<div class="mid">'
                    f'<div class="name">{name(coin)}</div><div class="sub">{h(volume_text(values[4]))}</div>'
                    f'</div><div class="end"><div class="px" data-px>{h(price_text(values[1]))}</div></div>'
                    f'</{tag}>')
    js = ('<script>(function(){var i=document.getElementById("q");i.focus();i.addEventListener("input",'
          'function(){var q=i.value.trim().toLowerCase();document.querySelectorAll("[data-name]").forEach('
          'function(r){r.hidden=q&&r.dataset.name.indexOf(q)!==0;});});})();</script>')
    return (f'<div class="sbar"><label class="sfield">{ICON_SEARCH}<input id="q" type="search" '
            f'autocomplete="off" placeholder="Search a market"></label>'
            f'<a class="scancel" href="index.html">Cancel</a></div>' + "".join(rows) + js)


#: ONE STYLE AND ONE SCRIPT FOR EVERY PAGE, served by the site: each page stays a
#: few kilobytes, rewritten every minute (331 market pages).
STYLE_FILE, SCRIPT_FILE = "oi.css", "oi.js"


def assets() -> dict:
    from . import market
    return {STYLE_FILE: CSS + market.CSS, SCRIPT_FILE: LIVE_JS}


def pages(fiches, *, scan, capture, testnet_marks: dict, now_ms: int, held=frozenset(), oi_before=None,
          next_close_ms: "int | None" = None, last_scan_ms: "int | None" = None, watching=()) -> dict:
    """The pages of the frozen UX this delivery writes: the Screener at the home page and at its former
    address, and the search. Positions is `trades.pages`' — one source (2026-10-13)."""
    home = shell("Markets", "Markets", screener_body(fiches, scan=scan, capture=capture,
                                                       testnet_marks=testnet_marks, now_ms=now_ms, held=held,
                                                       oi_before=oi_before, next_close_ms=next_close_ms,
                                                       last_scan_ms=last_scan_ms, watching=watching))
    return {**assets(), "index.html": home, "screener.html": home,
            "search.html": shell("Search", "Markets", search_body(fiches, capture=capture, now_ms=now_ms))}
