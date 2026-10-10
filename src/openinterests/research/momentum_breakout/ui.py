"""THE MOMENTUM WEB — the frozen UX of 2026-10-05 (reviews repo `09-screener-home`,
`UX-FIGEE.md`): the Screener as the home page, the same on the phone and the desktop.

- The Screener lists only the trade candidates — the plans in their window, still
  to decide — under the open positions; a plan that cannot be executed on Testnet
  (not listed there, a builder-deployed « xyz: » market) stays visible in grey, as
  in Telegram, and never looks approvable. Each row: logo, name, 24h volume, the
  price, and the one figure that matters — the RR at the price now for a plan, the
  P&L since the fill for a position.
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
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from html import escape
from zoneinfo import ZoneInfo

from . import chart
from .record import ms

D = Decimal
PARIS = ZoneInfo("Europe/Paris")
H4_MS = 4 * 3600 * 1000
#: The detection's timer: every 4h close, five seconds after (deploy/…-detect.timer).
SCAN_DELAY_MS = 5_000
LOGO = "https://app.hyperliquid.xyz/coins/{}.svg"
STRATEGY = "Momentum Breakout Swing"
#: THE FIFTH TAB, Strategies (Strategy Editor, mandate §1.1), after Vincent's visual validation
TABS = (("Markets", "index.html"), ("Positions", "positions.html"),
        ("Journal", "journal.html"), ("Performance", "performance.html"),
        ("Strategies", "strategies/"))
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
    """A plan in its window, still to decide."""
    w = f.get("entry_window") or {}
    return (f.get("status") == "active" and f.get("target") is not None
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


def rr_now(f, price) -> "Decimal | None":
    """The RR of an order sent at `price`: to the plan's Target over to its stop."""
    price, stop, target = D(str(price)), D(f["initial_stop"]), D(f["target"]["price"])
    if price <= stop:
        return None
    return ((target - price) / (price - stop)).quantize(D("0.1"), rounding=ROUND_HALF_UP)


# -- the page ------------------------------------------------------------------------

CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:#0A0A0B;color:#F2F2F0;font:15px/1.4 'IBM Plex Sans',system-ui,sans-serif;
 -webkit-font-smoothing:antialiased;padding-bottom:calc(76px + env(safe-area-inset-bottom))}
a{color:inherit;text-decoration:none}
body.detail{padding-bottom:0}
.wrap{max-width:1180px;margin:0 auto}
.sec{color:#9A9A96}.mut{color:#6E6E6A}.pos{color:#4ADE80}.neg{color:#FB7185}
.top{display:flex;align-items:center;gap:10px;padding:14px 16px 0;min-height:30px}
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
.acct{margin:12px 16px 0;padding:16px;border-radius:14px;background:#111113;border:1px solid #1F1F24;display:flex;justify-content:space-between;align-items:flex-end}
.acct i{display:block;font-style:normal;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:#8C8C88}
.acct b{display:block;font-size:30px;font-weight:600;margin-top:4px;font-variant-numeric:tabular-nums}
.acct span{font-size:14px;color:#9A9A96}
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
@media(min-width:900px){
 body{padding-bottom:40px}
 nav.tabs{display:none}
 nav.desk{display:flex;gap:6px}
 nav.desk a{padding:0 12px;min-height:40px;display:inline-flex;align-items:center;color:#8C8C88;font-size:15px}
 nav.desk a.on{color:#F2F2F0}
 .top{padding:14px 24px 12px;border-bottom:1px solid rgba(255,255,255,.06)}
 .page{max-width:976px;margin:0 auto}
 .stratrow{margin:16px 0 0;justify-content:flex-start}.strat{flex:none}
 .scanline,.lh,.row,.empty{padding-left:12px;padding-right:12px}
 .lh.m,.row .sub,.row .end,.row .name .pill{display:none}
 .row .sub.named{display:block}.row .sub.named .vol{display:none}.row .sub.named .by::before{content:none}
 .lh.d{display:flex}
 .col{display:block;width:130px;text-align:right;font-size:15px;font-variant-numeric:tabular-nums}
 .col.st{width:110px;text-align:left}
 .lh .col{font-size:11.5px}
 .row .logo{width:28px;height:28px}.row .name{font-size:15px}
}
"""

ICON_SEARCH = '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5"></circle><path d="M20 20l-4.2-4.2"></path></svg>'
ICON_DOWN = '<svg viewBox="0 0 24 24"><path d="M6 9l6 6 6-6"></path></svg>'
TAB_ICONS = {
    "Markets": '<path d="M4 6h16M4 12h10M4 18h6"></path>',
    "Positions": '<path d="M4 17l5-5 4 3 7-8"></path><path d="M4 20h16"></path>',
    "Journal": '<path d="M6 4h12v16H6z"></path><path d="M9 9h6M9 13h6"></path>',
    "Performance": '<path d="M6 20v-6M12 20V8M18 20v-10"></path>',
    "Strategies": '<path d="M5 6h14M5 12h14M5 18h9"></path><circle cx="18" cy="18" r="2"></circle>',
}

#: LIVE PRICES, READ BY THE BROWSER (Vincent, 2026-10-05): Hyperliquid's public
#: WebSocket, `allMids`, Mainnet for the plans and Testnet for the positions; a
#: row keeps its last price if the stream stops. A plan's RR and a position's
#: P&L follow the price. The next-scan countdown follows the clock.
LIVE_JS = r"""
(function(){
function dec(x){x=Math.abs(x);if(!x)return 2;var e=Math.floor(Math.log10(x));return Math.max(0,Math.min(6,4-e));}
function money(x){var d=dec(x);return "$"+x.toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});}
function upd(net,mids){document.querySelectorAll('[data-net="'+net+'"]').forEach(function(r){
  var v=mids[r.dataset.coin];if(v===undefined)return;var p=+v;
  r.querySelectorAll("[data-px]").forEach(function(e){e.textContent=money(p);});
  r.querySelectorAll("[data-fig]").forEach(function(f){
  if(r.dataset.kind==="plan"){var s=+r.dataset.stop,t=+r.dataset.target;
    f.textContent=p>s?"RR "+((t-p)/(p-s)).toFixed(1):"RR —";}
  else if(r.dataset.kind==="position"){var e=+r.dataset.entry,c=(p/e-1)*100;
    f.textContent=(c>0?"+":c<0?"−":"")+Math.abs(c).toFixed(2)+" %";
    f.classList.toggle("pos",c>0);f.classList.toggle("neg",c<0);}});
});}
function held(net,mids){document.querySelectorAll('[data-kind="held"][data-net="'+net+'"]').forEach(function(b){
  var v=mids[b.dataset.coin];if(v===undefined)return;var pnl=(+v-b.dataset.entry)*b.dataset.size,k=+b.dataset.risk;
  var q=b.querySelector("[data-pnl]"),r=b.querySelector("[data-r]");
  if(q)q.textContent=(pnl>0?"+":pnl<0?"−":"")+"$"+Math.abs(pnl).toFixed(2);
  if(r&&k>0){var x=pnl/k;r.textContent=(x>0?"+":x<0?"−":"")+Math.abs(x).toFixed(1)+"R";}
  b.classList.toggle("loss",pnl<0);});}
function stream(net,url){var ws;try{ws=new WebSocket(url);}catch(e){return;}
  ws.onopen=function(){ws.send(JSON.stringify({method:"subscribe",subscription:{type:"allMids"}}));};
  ws.onmessage=function(m){try{var d=JSON.parse(m.data);if(d.channel==="allMids"){upd(net,d.data.mids);held(net,d.data.mids);
    document.dispatchEvent(new CustomEvent("oi-mid",{detail:{net:net,mids:d.data.mids}}));}}catch(e){}};
  ws.onclose=function(){setTimeout(function(){stream(net,url);},5000);};}
if(document.querySelector('[data-net="main"]'))stream("main","wss://api.hyperliquid.xyz/ws");
if(document.querySelector('[data-net="test"]'))stream("test","wss://api.hyperliquid-testnet.xyz/ws");
var n=document.getElementById("nextscan");
function tick(){if(!n)return;var at=+n.dataset.at,m=Math.max(0,Math.floor((at-Date.now())/60000));
  n.textContent="Next scan in "+(m>=60?Math.floor(m/60)+" h "+String(m%60).padStart(2,"0")+" min":m+" min");}
tick();setInterval(tick,30000);
var fd=document.querySelector("[data-funding]");
function fund(){if(!fd)return;var l=3600000-Date.now()%3600000,p=function(x){return String(x).padStart(2,"0");};
  fd.textContent=p(Math.floor(l/3600000))+":"+p(Math.floor(l/60000)%60)+":"+p(Math.floor(l/1000)%60);}
fund();setInterval(fund,1000);
//: a page being edited (the builder, a preview) never reloads under its user's hands
if(!document.querySelector("[data-still]"))setTimeout(function(){location.reload();},60000);
})();
"""


def logo(coin: str) -> str:
    return (f'<img class="logo" src="{h(LOGO.format(coin))}" alt="" loading="lazy" '
            f'onerror="this.style.visibility=\'hidden\'">')


def name(coin: str) -> str:
    dex = f'<span class="dex">{h(coin.split(":")[0])}</span>' if ":" in coin else ""
    return f"{h(short(coin))}{dex}"


# -- the addresses (Vincent, 2026-10-06) ---------------------------------------------------
#: ONE ADDRESS PER OBJECT, readable: the market, a trade — the same address from
#: the plan to decide to the trade closed —, and each of its orders, whose
#: address stays when it moves from open to filled. The pages are files under
#: these paths (`file_of`); every page resolves its links from the root (`<base>`).
STRATEGY_PATH = "momentum-breakout"


def slug(coin: str) -> str:
    """`SUI` → `sui`; `xyz:BRENTOIL` → `xyz-brentoil`."""
    return re.sub(r"[^a-z0-9]+", "-", coin.lower()).strip("-")


def market_href(coin: str) -> str:
    return f"/{STRATEGY_PATH}/{slug(coin)}"


def trade_href(coin: str, number: int) -> str:
    return f"{market_href(coin)}/trade/{int(number)}"


def order_href(coin: str, number: int, oid) -> str:
    return f"{trade_href(coin, number)}/orders/{int(oid)}"


def page_href(f) -> str:
    """A plan's page: its trade once it has a number, else its market."""
    n = (f.get("approval") or {}).get("number")
    return trade_href(f["instrument"], n) if n else market_href(f["instrument"])


def file_of(href: str) -> str:
    """The file a path is served from (`/a/b` → `a/b/index.html`)."""
    return href.strip("/") + "/index.html"


def redirect(href: str) -> str:
    """A former address, sent on to the object's page (Telegram's older links)."""
    return (f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url={h(href)}">'
            f'<link rel="canonical" href="{h(href)}"><script>location.replace({json.dumps(href)})</script>'
            f'<a href="{h(href)}">{h(href)}</a>')


def shell(title: str, active: str, body: str, *, network: str = "Testnet", tabs: bool = True) -> str:
    """A page of the frozen UX. A detail view (`tabs=False`) has its back button and
    its buttons held at the bottom, no tab bar (Vincent, 2026-10-05)."""
    bar = "".join(f'<a class="{"on" if t == active else ""}" href="{href}">'
                  f'<svg viewBox="0 0 24 24" aria-hidden="true">{TAB_ICONS[t]}</svg>{t}</a>'
                  for t, href in TABS)
    desk = "".join(f'<a class="{"on" if t == active else ""}" href="{href}">{t}</a>' for t, href in TABS)
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            f'<base href="/"><title>{h(title)} · OpenInterests</title><link rel="stylesheet" href="{FONTS}">'
            f'<link rel="stylesheet" href="{STYLE_FILE}"></head><body{"" if tabs else " class=detail"}><div class="wrap">'
            f'<div class="top"><nav class="desk">{desk}</nav><span class="grow"></span>'
            f'<span class="sec" style="font-size:13px">{h(network)}</span></div>'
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


def strategy_name(f: dict) -> str:
    spec = f.get("specialist") or "momentum-breakout-swing"
    return STRATEGY_NAMES.get(spec) or spec.replace("-", " ").capitalize()


def _row(f, kind, *, price, volume, figure, fig_class, grey, href, net, extra_cols=None):
    extra_cols = _cols(f, kind, price=price, volume=volume, figure=figure, fig_class=fig_class)
    data = (f' data-net="{net}" data-coin="{h(f["instrument"])}" data-kind="{kind}"'
            + (f' data-stop="{h(f["initial_stop"])}" data-target="{h(f["target"]["price"])}"'
               if kind == "plan" else
               f' data-entry="{h(f["execution"]["declared"]["entry_price"])}"'))
    pill = '<span class="pill">● Open</span>' if kind == "position" else ""
    inner = (f'{logo(f["instrument"])}<div class="mid"><div class="name">{name(f["instrument"])}{pill}</div>'
             f'<div class="sub named"><span class="vol">{h(volume)}</span><span class="by">{h(strategy_name(f))}</span></div></div>'
             f'{extra_cols}'
             f'<div class="end"><div class="px" data-px>{h(price)}</div>'
             f'<div class="fig {fig_class}" data-fig>{h(figure)}</div></div>')
    tag = "a" if href else "div"
    return (f'<{tag} class="row{" grey" if grey else ""}"{f" href={chr(34)}{h(href)}{chr(34)}" if href else ""}'
            f'{data}>{inner}</{tag}>')


def _rec_row(r: dict, ctx: dict) -> str:
    """A RECOMMENDATION'S ROW (activation mandate lot 3): its market, its strategy, its side —
    no Approve, no order; its page."""
    from openinterests.research import recommendations as recs
    values = ctx.get(r["instrument"])
    price = price_text(values[1]) if values else price_text(r["entry"]["reference_price"] or r["entry"]["worst_entry"])
    volume = volume_text(values[4]) if values else ""
    rr = recs.rr(r)
    side = "Long" if r["direction"] == "long" else "Short"
    pill = f'<span class="pill {"" if r["direction"] == "long" else "short"}">{side}</span>'
    return (f'<a class="row" href="{h(recs.page_name(r))}" data-kind="recommendation" data-coin="{h(r["instrument"])}">'
            f'{logo(r["instrument"])}<div class="mid"><div class="name">{name(r["instrument"])}{pill}</div>'
            f'<div class="sub named"><span class="vol">{h(volume)}</span><span class="by">{h(r["strategy"]["name"])}</span></div></div>'
            f'<span class="col st">{pill}</span><span class="col">{h(volume.replace(" Vol", ""))}</span>'
            f'<span class="col">{h(price)}</span><span class="col">{h(price_text(r["target"]["price"]))}</span>'
            f'<span class="col pos">{"RR " + str(rr) if rr is not None else ""}</span>'
            f'<div class="end"><div class="px">{h(price)}</div><div class="fig pos">{"RR " + str(rr) if rr is not None else ""}</div></div></a>')


def recommendation_page(r: dict) -> str:
    """A RECOMMENDATION'S PAGE: what to do, the rules that said so — short labels, no order."""
    from openinterests.research import recommendations as recs
    side = "Long" if r["direction"] == "long" else "Short"
    rows = [("Strategy", r["strategy"]["name"]), ("Side", side),
            ("Max buy" if r["direction"] == "long" else "Min sell", r["entry"]["worst_entry"]),
            ("Reference", r["entry"]["reference_price"]), ("Stop", r["stop"]),
            ("Target", f'{r["target"]["price"]} · {r["target"]["kind"]}'), ("RR", f"{recs.rr(r)} R"),
            ("Risk", recs.risk_text(r)), ("Valid until", r["valid_until"][:16].replace("T", " ") + " UTC"),
            ("Issued", r["issued_at"][:16].replace("T", " ") + " UTC"),
            ("Rules", f'v{r["strategy"]["version"]} · {r["strategy"]["sha256"][:12]}')]
    rows += [("Beyond limits", x) for x in r.get("beyond_limits", [])]
    from . import web
    body = (web.CSS + f'<a class="back sec" href="screener.html">‹ Markets</a>'
            f'<div class="ptitle">{name(r["instrument"])} <span class="pill">{side}</span></div>'
            '<div class="recfig">' + "".join(f'<div class="row"><div class="mid"><div class="sub">{h(k)}</div></div>'
                                              f'<div class="end"><div class="px">{h(v)}</div></div></div>' for k, v in rows) + "</div>"
            #: APPROVE THEN CONFIRM HERE TOO (execution mandate lot 3): the plan page's panel, read live
            + web.decision_panel({"plan_id": r["id"]}))
    return shell(f"{r['instrument']} · recommendation", "Markets", body, network="Mainnet", tabs=False)


def screener_body(fiches, *, scan, capture, testnet_marks: dict, now_ms: int, recommendations=()) -> str:
    """The home page's body: header, then the positions and the trade candidates."""
    ctx = (capture or {}).get("ctx", {})
    last = scan.get("signal_close_ms") or scan.get("decision_ms") if scan else None
    nxt = next_scan_ms(now_ms)
    head = (f'<div class="stratrow"><span class="grow"></span>'
            f'<a class="iconbtn" href="search.html" aria-label="Search">{ICON_SEARCH}</a></div>'
            f'<div class="scanline"><span><i class="dot"></i>Last scan '
            f'{paris(last) + " Paris" if last else "—"}</span><span class="grow"></span>'
            f'<span id="nextscan" data-at="{nxt}">Next scan in {left_text(nxt - now_ms)}</span></div>'
            '<div class="lh m"><span>Asset · 24h volume</span><span>Last price · RR</span></div>'
            '<div class="lh d"><span class="grow">Asset</span><span class="col st">Status</span>'
            '<span class="col">24h vol</span><span class="col">Last price</span>'
            '<span class="col">Target</span><span class="col">RR</span></div>')
    rows = []
    for f in sorted((f for f in fiches if is_open(f)), key=lambda x: x["execution"]["declared"]["at"]):
        mark = testnet_marks.get(f["instrument"])
        entry = D(f["execution"]["declared"]["entry_price"])
        change = None if mark is None else ((D(mark) / entry - 1) * 100).quantize(D("0.01"))
        rows.append((0, 0, _row(
            f, "position", price=price_text(mark) if mark is not None else "price unavailable",
            volume=volume_text(ctx[f["instrument"]][4]) if f["instrument"] in ctx else "",
            figure=("—" if change is None else f'{"+" if change > 0 else "−" if change < 0 else ""}'
                    f'{abs(change)} %'),
            fig_class="pos" if change and change > 0 else "neg" if change and change < 0 else "",
            grey=False, href=page_href(f), net="test")))
    for f in (f for f in fiches if is_candidate(f, now_ms)):
        values = ctx.get(f["instrument"])
        price = D(values[1]) if values else D(f["execution"]["suggested"]["entry_price"])
        rr = rr_now(f, price)
        grey = not executable(f, testnet_marks)
        rows.append((1, -(rr or D(-1)), _row(
            f, "plan", price=price_text(price), volume=volume_text(values[4]) if values else "",
            figure=f"RR {rr}" if rr is not None else "RR —", fig_class="mut" if grey else "pos",
            grey=grey, href=page_href(f), net="main")))
    #: THE RECOMMENDATIONS of the active strategies, newest first, by strategy name (activation lot 3)
    for i, r in enumerate(recommendations):
        rows.append((2, i, _rec_row(r, ctx)))
    if not rows:
        return head + (f'<div class="empty">No trade candidate. Next scan {paris(nxt - SCAN_DELAY_MS)} '
                       f'Paris.</div>')
    return head + "".join(r for _a, _b, r in sorted(rows, key=lambda x: (x[0], x[1])))


def search_body(fiches, *, capture) -> str:
    """Every market of the strategy's universe (the latest capture), by 24h volume,
    filtered as one types; each opens its market page."""
    ctx = (capture or {}).get("ctx", {})
    rows = []
    for coin, values in sorted(ctx.items(), key=lambda kv: -D(kv[1][4])):
        href = market_href(coin)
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


def pages(fiches, *, scan, capture, testnet_marks: dict, now_ms: int, positions_html: str, recommendations=()) -> dict:
    """The pages of the frozen UX this delivery writes: the Screener at the home
    page and at its former address, the search, and Positions at its own."""
    home = shell("Markets", "Markets", screener_body(fiches, scan=scan, capture=capture,
                                                       testnet_marks=testnet_marks, now_ms=now_ms,
                                                       recommendations=recommendations))
    from openinterests.research import recommendations as recs
    return {**assets(), "index.html": home, "screener.html": home,
            **{recs.page_name(r): recommendation_page(r) for r in recommendations},
            "search.html": shell("Search", "Markets", search_body(fiches, capture=capture)),
            "positions.html": shell("Positions", "Positions", positions_html)}
