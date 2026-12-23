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
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from html import escape
from urllib.parse import quote as _url_quote
from zoneinfo import ZoneInfo

from openinterests.market import chart
from openinterests.orders import entry_rr
from openinterests.orders.record import ms

D = Decimal
PARIS = ZoneInfo("Europe/Paris")
H4_MS = 4 * 3600 * 1000
#: The detection's timer: every 4h close, five seconds after (deploy/…-detect.timer).
SCAN_DELAY_MS = 5_000
LOGO = "https://app.hyperliquid.xyz/coins/{}.svg"
STRATEGY = "Momentum Breakout Swing"
#: THREE TABS, MARKETS · WATCHLIST · PORTFOLIO (framing 61, S1 and N1): the strategies' library at the top level — the
#: section « Watchlist », formerly « Strategies » (Vincent, 2026-11-18: « oui uniquement la section »), its addresses kept;
#: Positions are Portfolio's, the Journal, Risk and the Playbook its tabs; their former addresses answer 301
#: (`dashboard_server.former_address`). MARKETS AT ITS OWN ADDRESS (Vincent, 2026-11-18, on `/index.html`: « tu pourras
#: renommer ça en /markets »): `/markets/`, its file `markets/index.html`; the root, `/index.html` and `/screener.html`
#: answer 301 (`dashboard_server.former_section`)
MARKETS, MARKETS_FILE = "markets/", "markets/index.html"
#: THREE TABS, HOME · MARKETS · PORTFOLIO (lot H1; D7, `openinterests-reviews/81-trading-intelligence/DECISIONS-2026-11-30.md`:
#: « Home, Markets, Portfolio »): the Home at its own address, `/home/` (its file `home/index.html`) — the site's root
#: leads there (`dashboard_server.former_section`). The Watchlist leaves the bar (`81-trading-intelligence/
#: RETRAIT-SURFACES.md`: Library, Builder, Follow and the public profiles out of the interface, their code and data kept):
#: every `/watchlist/…` address answers 301 to the Home
HOME, HOME_FILE = "home/", "home/index.html"
TABS = (("Home", HOME), ("Markets", MARKETS), ("Portfolio", "portfolio/"))
#: THE PHONE'S BOTTOM BAR, THE SAME THREE (N1): Search leaves it for the top bar, an icon beside the account chip
PHONE_TABS = TABS
FONTS = ("https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600"
         "&display=swap")


#: AN ORDER RESTING ON THE BOOK, ITS ONE WORD EVERYWHERE (decision 6, Vincent, 2026-11-21: « Oui » — it said « Pending »
#: in the header and Markets, « Open » in Orders, « Resting » in Portfolio): Markets' tag, the asset's header and card,
#: its Orders tab, Portfolio's rows
ON_BOOK = "On the book"
#: « ON THE BOOK » NEVER DRAWN (Vincent, 2026-11-21, on the validation page: « je veux pas avoir marqué on the book, on
#: s'en fout de on the book, ça apporte rien du tout »): an order resting is known by where it is — Orders, its limit
#: price —; the state kept for the code, its word on no screen


def said(word):
    """The word a screen draws for a market's or an order's state: nothing for an order resting."""
    return "" if word == ON_BOOK else word


def status_text(st: str) -> str:
    """An order's status as a screen draws it: « On the book » left out, what follows it kept (« 2 filled »)."""
    return st[len(ON_BOOK):].lstrip(" ·") if st.startswith(ON_BOOK) else st

def h(x) -> str:
    return escape(str(x), quote=True)


def short(coin: str) -> str:
    return coin.split(":")[-1]


def paris(ms_: int) -> str:
    return datetime.fromtimestamp(ms_ / 1000, timezone.utc).astimezone(PARIS).strftime("%H:%M")


#: TIMES AS HYPERLIQUID AND PUMP.FUN SAY THEM (Vincent, UX-I2, 2026-11-12): an age « 3h ago », its exact time on hover
#: (pump.fun); an instant in the device's own time zone, no zone written (Hyperliquid). The page says Paris time until
#: its script (`TIME_JS`) rewrites it in the browser
_FMT = {"hm": "%H:%M", "dhm": "%a %H:%M", "dm": "%a %-d %b"}


def ago(ms_: int) -> str:
    """An age, « 3h ago » in the browser; « 13:00 » (Paris) before its script runs."""
    return f'<time data-ago="{int(ms_)}">{paris(ms_)}</time>'


def at(ms_: int, fmt: str = "hm") -> str:
    """An instant in the device's time zone: « 13:00 », « Fri 13:00 » or « Fri 13 Nov » (`fmt` hm, dhm, dm)."""
    d = datetime.fromtimestamp(ms_ / 1000, timezone.utc).astimezone(PARIS)
    return f'<time data-at="{int(ms_)}" data-f="{fmt}">{d.strftime(_FMT[fmt])}</time>'


def left(ms_: int, *, bare: bool = False) -> str:
    """THE TIME LEFT TO AN END (Vincent, 2026-11-15: « ce serait mieux d'avoir un time left »): « 18h 25m left » in the
    browser — « 4d 23h left » past a day; `bare`, « 18h 25m », beside its own « Time left » —, its instant on hover; « Wed 13:00 » (Paris) before
    its script runs."""
    d = datetime.fromtimestamp(ms_ / 1000, timezone.utc).astimezone(PARIS)
    return f'<time data-left="{int(ms_)}"{" data-bare" if bare else ""}>{d.strftime(_FMT["dhm"])}</time>'


def until(ms_: int, now_ms: "int | None" = None) -> str:
    """AN END, WITH ITS DAY WHEN IT IS NOT TODAY (framing 61 §5.0): « 01:00 », « Sun 01:00 » — Paris, as `at`."""
    import time
    day = lambda x: datetime.fromtimestamp(x / 1000, timezone.utc).astimezone(PARIS).date()  # noqa: E731
    return at(ms_, "hm" if day(ms_) == day(time.time() * 1000 if now_ms is None else now_ms) else "dhm")


TIME_JS = r"""
(function(){var F={hm:{hour:"2-digit",minute:"2-digit",hour12:false},dhm:{weekday:"short",hour:"2-digit",minute:"2-digit",hour12:false},
 dm:{weekday:"short",day:"numeric",month:"short"}};
function abs(ms,f){try{return new Date(ms).toLocaleString("en-GB",F[f]||F.hm).replace(",","");}catch(x){return "";}}
function rel(ms){var s=Math.max(0,(Date.now()-ms)/1000);return s<60?"just now":s<3600?Math.floor(s/60)+"m ago":s<86400?Math.floor(s/3600)+"h ago":Math.floor(s/86400)+"d ago";}
function rest(ms){var m=Math.max(0,Math.floor((ms-Date.now())/60000)),h=Math.floor(m/60);
 return m<1?"<1m":m<60?m+"m":h<24?h+"h "+(m%60)+"m":Math.floor(h/24)+"d "+(h%24)+"h";}
function run(){document.querySelectorAll("time[data-ago]").forEach(function(e){var t=+e.dataset.ago;e.textContent=rel(t);e.title=abs(t,"dhm");});
 document.querySelectorAll("time[data-left]").forEach(function(e){var t=+e.dataset.left;e.textContent=rest(t)+("bare" in e.dataset?"":" left");e.title=abs(t,"dhm");});
 document.querySelectorAll("time[data-at]").forEach(function(e){var x=abs(+e.dataset.at,e.dataset.f);if(x)e.textContent=x;});}
window.oiTimes=run;if(document.readyState!=="loading")run();else document.addEventListener("DOMContentLoaded",run);setInterval(run,60000);})();
"""


def price_text(x) -> str:
    """A price as Hyperliquid quotes it (`chart.price_decimals`), in dollars."""
    x = D(str(x))
    q = D(1).scaleb(-chart.price_decimals(x))
    return f"${x.quantize(q, rounding=ROUND_HALF_UP):,}"


def volume_text(x) -> str:
    x = D(str(x))
    #: THE UNIT CHOSEN ON THE ROUNDED VALUE (framing 61, Vincent's small items): never « $1000.0K »
    units = (("B", D(10) ** 9), ("M", D(10) ** 6), ("K", D(10) ** 3))
    for i, (unit, size) in enumerate(units):
        if x >= size:
            if D(f"{x / size:.1f}") >= 1000 and i:
                unit, size = units[i - 1]
            return f"${x / size:.1f}{unit} Vol"
    return f"${x / 1000:.1f}K Vol" if D(f"{x:.0f}") >= 1000 else f"${x:.0f} Vol"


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
html.oi-nav::before{content:"";position:fixed;top:0;left:0;height:3px;width:100%;z-index:50;
 background:linear-gradient(90deg,transparent,var(--oi-up),transparent);background-size:40% 100%;background-repeat:no-repeat;
 animation:oinav 1s linear infinite}
@keyframes oinav{from{background-position:-40% 0}to{background-position:140% 0}}
a.oi-pressed{opacity:.55}
:root{color-scheme:dark;
 /* THE APP'S VISUAL SYSTEM, ONE PLACE (framing 107, SYSTEM.md, validated by Vincent on 2026-12-22; docs/DESIGN-SYSTEM.md
    §2): the asset page's palette (framing 106), its second set folded in. SIX TEXT SIZES, 14 and 16 a phone's */
 --oi-font:Inter,system-ui,-apple-system,sans-serif;
 --oi-fs-xxs:11px;--oi-fs-xs:12px;--oi-fs-sm:13px;--oi-fs-md:15px;--oi-fs-lg:17px;--oi-fs-xl:20px;--oi-fs-phsm:14px;--oi-fs-ph:16px;
 --oi-r-tag:4px;--oi-r-sm:6px;--oi-r-md:8px;--oi-r-lg:10px;--oi-r-xl:14px;
 --oi-nav:48px;--oi-tape:44px;
 --oi-bg:#0B0C0E;--oi-raise:#14161A;--oi-chip:#1C1F24;--oi-panel:#15171B;--oi-hover:#22252B;
 --oi-line:#1A1C21;--oi-div:#23262C;--oi-line2:#262A31;--oi-field:#3A3F48;--oi-check:#4A505A;
 --oi-text:#ECEDEF;--oi-soft:#ECEDEF;--oi-sub:#9299A3;--oi-quiet:#7D838D;--oi-trace:#6B717B;--oi-dim:#5C626C;
 --oi-up:#3DD68C;--oi-down:#F0616D;--oi-amber:#E9B44C;--oi-long:#2DD4BF;--oi-short:#F472B6;--oi-blue:#58A6FF;--oi-logo:#4ADE80;
 --oi-scrim:rgba(0,0,0,.55);--oi-shadow:0 16px 48px rgba(0,0,0,.55)}
@media (max-width:899px){:root{--oi-nav:56px}}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;background:var(--oi-bg);color:var(--oi-text);font:500 var(--oi-fs-md)/1.4 var(--oi-font);
 font-variant-numeric:tabular-nums;font-feature-settings:"tnum" 1,"ss01" 1;-webkit-font-smoothing:antialiased;padding-bottom:calc(78px + env(safe-area-inset-bottom))}
a{color:inherit;text-decoration:none}
/* words keep their natural widths: tabular figures widen a hyphen (BTC-USD) */
h1,.name{font-feature-settings:"tnum" 0,"ss01" 1}
:focus-visible{outline:1px solid var(--oi-text);outline-offset:1px}
body.detail{padding-bottom:0}
/* ONE FRAME ON EVERY PAGE (Vincent, 2026-11-10: « la barre en haut ne bouge pas à chaque fois que je change de
   page »): the bar across the whole width, the content from the same left edge */
.wrap{margin:0}
.sec{color:var(--oi-sub)}.mut{color:var(--oi-dim)}.pos{color:var(--oi-up)}.neg{color:var(--oi-down)}
.oi-sk{display:inline-block;min-width:4.5em;min-height:1em;border-radius:6px;color:transparent!important;vertical-align:middle;
 background:linear-gradient(90deg,var(--oi-chip) 0%,var(--oi-line2) 50%,var(--oi-chip) 100%);background-size:200% 100%;animation:oisk 1.4s ease-in-out infinite}
.oi-sk.blk{display:block;width:100%;min-width:0}.oi-sk.btn{height:44px;border-radius:12px}
@keyframes oisk{0%{background-position:100% 0}100%{background-position:-100% 0}}
@media (prefers-reduced-motion:reduce){.oi-sk{animation:none}}
/* A COMMON PAGE'S ACCOUNT PART, WAITED FOR (plan A3, lot 2): blurred and inert at the product's setting; the chip's place */
.oi-part,.oi-view,.oi-ideas{filter:blur(4px);pointer-events:none;user-select:none}
.achk{display:inline-flex;align-items:center;gap:6px;min-width:0;flex:none;height:32px;padding:0 10px;border:1px solid transparent;
 border-radius:var(--oi-r-sm);font-size:var(--oi-fs-xs);white-space:nowrap}.achk .ich{width:16px;height:16px;visibility:hidden}
.top{display:flex;align-items:center;gap:12px;height:var(--oi-nav);padding:0 16px;border-bottom:1px solid var(--oi-line);background:var(--oi-bg)}
.oilogo{display:flex;flex:none}.oilogo svg{width:28px;height:28px;display:block}
/* THE WAY BACK STAYS IN REACH (Vincent, 2026-10-19): on a detail page the top bar holds while one scrolls; on a phone
   the back button sits at its left, on the account menu's line (Vincent, 2026-10-20); on a desktop the bar's tabs are
   the way back, the button stays put (held, it would lie over the chart) */
body.detail .top{position:sticky;top:env(safe-area-inset-top,0px);z-index:30}
body.detail :not(.brow)>.backbtn{display:flex;position:sticky;top:calc(env(safe-area-inset-top,0px) + 6px);z-index:31;margin-top:-50px;margin-bottom:6px}
/* THE MARKET BANNER BETWEEN THE BAR AND THE PAGE (framing 93, lot 4), 44 px: the back button drawn over it into the bar, as
   before — lifted by a translation, its stuck place lowered as much, the page's flow untouched (review of 953b933c: a
   margin collapsed with the next block's own) */
@media(max-width:899px){body.detail .tape~.page>.backbtn,body.detail .tape~.page :not(.brow)>.backbtn{top:calc(env(safe-area-inset-top,0px) + 50px);transform:translateY(calc(-1*var(--oi-tape)))}
 /* the way back in the logo's place */
 body.detail:has(.page .backbtn) .oilogo{visibility:hidden;margin-right:8px}}
.grow{flex:1}
.stratrow{display:flex;align-items:center;gap:10px;margin:12px 16px 0}
.sub .by{color:var(--oi-sub)}.sub .vol:not(:empty)+.by::before{content:" · "}
.strat{flex:1;min-width:0;display:flex;align-items:center;gap:8px;min-height:44px;padding:10px 12px;
 border-radius:10px;background:var(--oi-raise);border:1px solid var(--oi-chip);color:var(--oi-text);font:500 var(--oi-fs-md) inherit;
 font-family:inherit}
.strat svg,.iconbtn svg{width:18px;height:18px;stroke:var(--oi-sub);fill:none;stroke-width:2;stroke-linecap:round}
.iconbtn{display:inline-flex;align-items:center;justify-content:center;flex:none;width:44px;height:44px;
 border-radius:12px;border:1px solid var(--oi-line2);background:var(--oi-raise)}
.iconbtn svg{stroke:var(--oi-text);width:21px;height:21px}
.scanline{display:flex;align-items:center;gap:8px;padding:12px 16px 0;font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.dot{display:inline-block;width:7px;height:7px;border-radius:4px;background:var(--oi-up);margin-right:6px}
.lh{display:flex;justify-content:space-between;padding:14px 16px 6px;font-size:var(--oi-fs-xs);letter-spacing:.08em;
 text-transform:uppercase;color:var(--oi-sub);border-bottom:1px solid rgba(255,255,255,.06)}
.row{display:flex;align-items:center;gap:12px;padding:11px 16px;border-bottom:1px solid rgba(255,255,255,.06)}
.logo{width:42px;height:42px;border-radius:21px;flex:none;background:var(--oi-chip);object-fit:cover}
.logo.lt{display:inline-flex;align-items:center;justify-content:center;color:var(--oi-soft);font-weight:600;font-size:var(--oi-fs-sm)}
.mid{flex:1;min-width:0}
.name{font-size:var(--oi-fs-lg);font-weight:600;display:flex;align-items:center;gap:8px}
.sub{font-size:var(--oi-fs-sm);color:var(--oi-sub);font-variant-numeric:tabular-nums}
.end{text-align:right;flex:none;font-variant-numeric:tabular-nums}
.px{font-size:var(--oi-fs-lg);font-weight:600}
.fig{font-size:var(--oi-fs-md);font-weight:600;margin-top:2px}
.dex{font-size:var(--oi-fs-xxs);line-height:14px;font-weight:500;color:var(--oi-sub);border:1px solid var(--oi-line2);border-radius:var(--oi-r-tag);padding:0 4px}
@media (max-width:899px){.dex{font-size:var(--oi-fs-xs);line-height:16px}}
.pill.short{background:#2A1418;color:var(--oi-down)}
.pill{font-size:var(--oi-fs-xs);font-weight:600;letter-spacing:.06em;text-transform:uppercase;padding:2px 7px;
 border-radius:5px;background:#13241A;color:var(--oi-up)}
.col,.lh.d{display:none}
.ptitle{padding:14px 16px 0;font-size:var(--oi-fs-xl);font-weight:600;letter-spacing:-.01em}
.jseg{display:flex;gap:4px;margin:12px 16px 0;padding:4px;border-radius:12px;background:var(--oi-panel);border:1px solid var(--oi-line)}
.jseg .sg{flex:1;min-height:36px;border:0;border-radius:9px;background:transparent;color:var(--oi-sub);font-family:inherit;font-size:var(--oi-fs-md);font-weight:500;padding:0}
.jseg .sg.sgon{background:var(--oi-chip);color:var(--oi-text)}
.chips{display:flex;gap:6px;margin:10px 16px 0;overflow-x:auto;scrollbar-width:none}.chips::-webkit-scrollbar{display:none}
.chips .ch{flex:none;min-height:32px;padding:0 12px;border-radius:16px;border:1px solid var(--oi-line2);background:transparent;color:var(--oi-sub);font-family:inherit;font-size:var(--oi-fs-sm);white-space:nowrap}
.chips .ch.on{background:var(--oi-chip);border-color:var(--oi-chip);color:var(--oi-text)}
.row.vrow{padding-left:32px;min-height:0}.row.vrow .name{font-size:var(--oi-fs-md);color:var(--oi-soft)}
.acct.exec .xs{flex:1;display:grid;gap:6px}.acct.exec .xt{margin-bottom:2px}
.acct.exec .xl{display:flex;align-items:baseline;gap:10px}.acct.exec .xl i{flex:1;text-transform:none;letter-spacing:0;font-size:var(--oi-fs-md);color:var(--oi-soft)}
.acct.exec .xl b{font-size:var(--oi-fs-xl);margin:0}.acct.exec .xl span{font-size:var(--oi-fs-sm)}
.acct{margin:12px 16px 0;padding:16px;border-radius:14px;background:var(--oi-panel);border:1px solid var(--oi-line);display:flex;justify-content:space-between;align-items:flex-end}
.acct i{display:block;font-style:normal;font-size:var(--oi-fs-xs);letter-spacing:.06em;text-transform:uppercase;color:var(--oi-sub)}
.acct b{display:block;font-size:var(--oi-fs-xl);font-weight:600;margin-top:4px;font-variant-numeric:tabular-nums}
.acct span{font-size:var(--oi-fs-md);color:var(--oi-sub)}
.amb,.acct b.amb{font-style:normal;color:var(--oi-amber)}
.acct.stack{display:block}.acct.stack b{white-space:nowrap}.acct.stack>span{display:block;margin-top:6px}
.acct.risk{flex-wrap:wrap}.acct.risk .sides{flex-basis:100%;display:flex;gap:18px;margin-top:10px;padding-top:10px;border-top:1px solid var(--oi-line);font-size:var(--oi-fs-md);color:var(--oi-sub)}
.acct.risk .sides b{display:inline;font-size:var(--oi-fs-md);font-weight:600;margin:0 0 0 6px;color:var(--oi-text)}
.acct.usable{display:block}.acct.usable .dexl{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding-top:8px}
.acct.usable .dexl span{font-size:var(--oi-fs-md);color:var(--oi-sub)}.acct.usable .dexl b{display:block;margin:0;font-size:var(--oi-fs-lg);text-align:right}
.acct.usable .dexl.main b{font-size:var(--oi-fs-xl)}.acct.usable .dexl b.amb{font-size:var(--oi-fs-md);font-weight:500}
.empty{padding:28px 16px;font-size:var(--oi-fs-md);color:var(--oi-sub)}
.sbar{display:flex;align-items:center;gap:12px;padding:12px 16px 10px}
.sfield{flex:1;display:flex;align-items:center;gap:8px;height:42px;padding:0 12px;border-radius:12px;
 background:var(--oi-raise);border:1px solid var(--oi-line2)}
.sfield input{flex:1;min-width:0;background:none;border:0;outline:0;color:var(--oi-text);font:var(--oi-fs-lg) inherit;
 font-family:inherit}
.sfield svg{width:18px;height:18px;flex:none;stroke:var(--oi-sub);fill:none;stroke-width:2;stroke-linecap:round}
.hero{padding:18px 16px 20px}h1{margin:0;font-size:var(--oi-fs-xl);font-weight:600;letter-spacing:-.015em;line-height:1.1}
.kpi{margin-top:12px;color:var(--oi-sub)}.kpi .k{font-size:var(--oi-fs-lg)}.note{padding:14px 16px;font-size:var(--oi-fs-md);color:var(--oi-sub)}
.scancel{font-size:var(--oi-fs-md);color:var(--oi-soft);min-height:44px;display:inline-flex;align-items:center}
/* Reserve every tab's place even if the browser paints the bar before the last link is parsed. */
nav.tabs{position:fixed;left:0;right:0;bottom:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));
 padding-bottom:env(safe-area-inset-bottom);
 background:var(--oi-bg);border-top:1px solid var(--oi-line);z-index:2}
/* THE BAR'S BACKGROUND GOES ON BELOW IT (Vincent, 2026-11-21: « on voit l'écran sous la barre de navigation du bas »):
   Safari on iOS 26 lifts a fixed bar while its address bar shrinks on scroll; the strip it leaves is the bar's colour */
nav.tabs::after{content:"";position:absolute;left:0;right:0;top:100%;height:120px;background:inherit}
nav.tabs a{min-height:63px;display:flex;flex-direction:column;align-items:center;
 justify-content:center;gap:4px;font-size:var(--oi-fs-xs);color:var(--oi-sub)}
nav.tabs a.on{color:var(--oi-text)}
nav.tabs svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
nav.desk{display:none}
/* A VISITOR'S BROWSER (Vincent, 2026-11-21: « l'onglet portfolio s'affiche brièvement à chaque clic sur une page »): no
   Portfolio tab from the first paint, before its part answers (`VISITOR_JS`) */
.oi-visitor nav.desk a[href="portfolio/"],.oi-visitor nav.tabs a[href="portfolio/"]{display:none}
.oi-visitor nav.tabs{grid-template-columns:repeat(2,minmax(0,1fr))}
/* THE TOP BAR (framing 107, lot « shell »): the mark, the three tabs, the positions, Available, Search and its shortcut, the
   chip, 48 px; on a phone, 56: the mark, the page's name — the account's two figures in its place —, Search's icon, the
   chip a square */
.top .ttl{font-size:var(--oi-fs-ph);font-weight:600;white-space:nowrap}
.sfind{display:inline-flex;align-items:center;justify-content:center;gap:8px;flex:0 1 40px;min-width:24px;height:40px;color:var(--oi-text)}
.sfind svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;flex:none}
.sfind span,.sfind kbd{display:none}
kbd{display:inline-flex;align-items:center;justify-content:center;padding:1px 5px;border-radius:var(--oi-r-tag);
 background:var(--oi-chip);color:var(--oi-sub);font:500 var(--oi-fs-xxs)/14px var(--oi-font)}
@media(min-width:900px){.sfind{justify-content:flex-start;flex:none;width:220px;height:32px;margin-right:-12px;padding:0 8px 0 10px;
  border-radius:var(--oi-r-sm);border:1px solid var(--oi-line);color:var(--oi-sub);font-size:var(--oi-fs-xs);cursor:text}
 .sfind span{display:inline;flex:1}.sfind kbd{display:inline-flex}.sfind:hover{background:var(--oi-raise)}.sfind:last-child{margin-right:0}
 .top .ttl{display:none}}
@media(min-width:900px) and (max-width:1099px){.top{gap:20px}.sfind{width:104px}.sfind kbd{display:none}}
/* SEARCH, FROM EVERY PAGE (framing 107): over a scrim on a desktop, the whole screen on a phone; the first markets by 24h
   volume, the names beginning by the words typed first; a level within 1 % said on a desktop */
.kscrim{position:fixed;inset:0;z-index:70;background:var(--oi-scrim)}
.kpal{position:fixed;z-index:71;left:50%;top:96px;width:600px;margin-left:-300px;padding:12px 0 8px;border-radius:var(--oi-r-lg);
 background:var(--oi-panel);border:1px solid var(--oi-line2);box-shadow:var(--oi-shadow);font-size:var(--oi-fs-xs)}
.khead{display:flex;align-items:center;gap:8px;height:36px;margin:0 12px 8px;padding:0 4px 0 10px;border:1px solid var(--oi-field);
 border-radius:var(--oi-r-sm)}
.khead svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;flex:none}
.khead input{flex:1;min-width:0;border:0;outline:0;background:none;color:var(--oi-text);font:500 var(--oi-fs-sm) var(--oi-font)}
.khead input::placeholder{color:var(--oi-dim)}.khead input::-webkit-search-cancel-button{display:none}
.kx{display:inline-flex;align-items:center;justify-content:center;width:36px;height:100%;padding:0;border:0;background:none;color:var(--oi-sub);cursor:pointer}
.klist{overflow:auto;max-height:min(400px,calc(100vh - 176px))}.khead{flex:none}
/* late, its figures blurred and « Data delayed » in the field; read for the first time, rows of its shape; not read, one try */
.kld{display:none;flex:none;color:var(--oi-amber);white-space:nowrap}.kpal.late .kld{display:inline}
.kpal.late :is(.kp,.kd,.klv),.krow.kwt>*{filter:blur(4px);opacity:.5;user-select:none}.krow.kwt{pointer-events:none}
.krow.kwt>i{width:18px;height:18px;margin-right:2px;border-radius:50%;background:var(--oi-chip);flex:none}.krow.kwt .kp{margin-left:auto}
.kpal.late .kd{color:inherit}.knr{display:flex;align-items:center;justify-content:space-between;height:48px;padding:0 20px;color:var(--oi-sub)}
.krow{display:flex;align-items:center;gap:6px;height:40px;padding:0 20px;white-space:nowrap;color:var(--oi-text)}
.krow[aria-selected=true],.krow:hover{background:var(--oi-hover)}
.krow .logo{width:18px;height:18px;border-radius:50%;margin-right:2px;flex:none}
.krow .kn{display:flex;align-items:center;gap:6px;min-width:0}.krow .klv{margin-left:auto}.krow .klv i{font-style:normal;color:var(--oi-sub)}
.krow .kp{width:90px;text-align:right}.krow .kd{width:66px;text-align:right}.krow .kna{color:var(--oi-dim)}
.knone{padding:12px 20px;color:var(--oi-sub)}
@media(max-width:899px){.kpal{inset:0;width:auto;margin:0;padding:8px 0;border:0;border-radius:0;background:var(--oi-bg);font-size:var(--oi-fs-ph)}
 .kpal{display:flex;flex-direction:column}.klist{flex:1;min-height:0}.knr{padding:0 16px;font-size:var(--oi-fs-phsm)}.kld{font-size:var(--oi-fs-phsm)}
 .krow.kwt>i{width:24px;height:24px;margin-right:6px}
 .khead{height:44px;margin:0 16px 8px}.khead input{font-size:var(--oi-fs-ph)}.klist{max-height:none}
 .krow{height:52px;padding:0 16px}.krow .logo{width:24px;height:24px;margin-right:6px}.krow .klv{visibility:hidden;width:0;overflow:hidden}
 .krow .kd{width:74px}.krow[aria-selected=true]{background:none}.krow:active{background:var(--oi-hover)}.knone{padding:12px 16px}html.kopen body{overflow:hidden}}
/* ONE ⓘ, ONE SHEET, ONE TOAST FOR EVERY SCREEN (§0ter.4): the ⓘ opens one line on a tap, closed by a tap outside; the
   sheet is Markets' (`.cpop`, a bottom sheet on a phone, a panel under its button on a desktop); the toast the asset
   page's (`.oitoast`) — `oiUI` in the script */
.oii{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;margin:-6px -2px;padding:0;
 border:0;background:none;color:var(--oi-sub);cursor:pointer;vertical-align:middle}
.oii svg{width:15px;height:15px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round}
/* A ⓘ BESIDE A COLUMN'S HEADING (history report S4: « Net », « P&L », after fees and funding), as the validated
   mock-ups place it */
.rinfo{display:inline-flex;align-items:center;justify-content:flex-end;gap:4px}
.rinfo .oii{width:20px;height:20px;min-height:0}
/* A ⓘ BESIDE A DECISION'S BUTTON (framing 61: « Insufficient margin » and its platform) keeps the ⓘ's own size: the
   row's buttons grow, never it */
.decide .row2 .oii,.bact .decide .row2 .oii{flex:none;align-self:center;width:28px;height:28px;min-height:0;margin:0;padding:0;
 border:0;border-radius:50%;background:none;color:var(--oi-sub);font:inherit}
/* a market's split between longs and shorts (framing 110): the longs' share `--l`, two pixels at least each */
.lsb{display:block;height:6px;border-radius:1px;opacity:.75;--x:clamp(3px,var(--l),calc(100% - 3px));
 background:linear-gradient(to right,var(--oi-long) calc(var(--x) - 1px),transparent 0 calc(var(--x) + 1px),var(--oi-short) 0)}
.oitip{white-space:pre-line;position:absolute;z-index:45;max-width:min(320px,calc(100vw - 16px));padding:8px 10px;border-radius:var(--oi-r-md);
 background:var(--oi-panel);border:1px solid var(--oi-line2);box-shadow:var(--oi-shadow);font-size:var(--oi-fs-xs);color:var(--oi-text)}
.cpop .srow{display:flex;justify-content:space-between;align-items:center;gap:12px;min-height:48px;
 border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-md)}.cpop .srow:last-child{border-bottom:0}
.cpop .srow b{font-weight:600;text-align:right;font-variant-numeric:tabular-nums}
/* the wallets' window (app/wallet.py, a capital path) names the former font: ours over it, no line of it changed */
.wrow.wrow.wrow{font-family:var(--oi-font)}
/* THE ACCOUNT CHIP AND ITS MENU (N3, framing 107's drawing): the address, Copy, the network; the green dot of a risk
   profile to set; Sign out; « Connect », the visitor's chip */
.achip{position:relative;display:inline-flex;align-items:center;gap:6px;flex:none;height:32px;padding:0 10px;border-radius:var(--oi-r-sm);
 border:1px solid var(--oi-line);background:none;color:var(--oi-text);font:inherit;font-size:var(--oi-fs-xs);cursor:pointer;white-space:nowrap}
.achip:hover{background:var(--oi-raise)}
.achip .ich{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.achip.aconn{padding:0 14px;border-color:var(--oi-line2)}
.cpop[data-of=oiacct]{width:180px;padding:4px 0;border-radius:var(--oi-r-md);background:var(--oi-panel);box-shadow:var(--oi-shadow)}
.cpop[data-of=oiacct]:not(.sheet) .ph3{display:none}
.cpop[data-of=oiacct] .srow{width:100%;min-height:32px;padding:0 12px;border:0;background:none;color:var(--oi-text);font:inherit;
 font-size:var(--oi-fs-xs);text-align:left;white-space:nowrap}
.cpop[data-of=oiacct] a.srow:hover,.cpop[data-of=oiacct] button.srow:hover{background:var(--oi-hover)}.cpop .aout{cursor:pointer}
.cpop[data-of=oiacct] hr{height:1px;margin:4px 0;border:0;background:var(--oi-line2)}.cpop[data-of=oiacct] .anw{color:var(--oi-sub)}
.cpop[data-of=oiacct] .srow b{font-weight:500;color:var(--oi-sub)}.cpop[data-of=oiacct] .srow .odot{position:static;width:6px;height:6px}
.acopy{display:inline-flex;align-items:center;gap:4px;height:32px;margin-right:-12px;padding:0 12px;border:0;background:none;color:inherit;font:inherit;cursor:pointer}
.cpop.sheet[data-of=oiacct]{width:auto;padding:0 0 calc(12px + env(safe-area-inset-bottom,0px))}
.cpop.sheet[data-of=oiacct] .ph3{height:48px;margin:0;padding:0 16px;border:0;font-size:var(--oi-fs-ph);line-height:48px}
.cpop.sheet[data-of=oiacct] .srow{min-height:48px;padding:0 16px;font-size:var(--oi-fs-ph)}
.acopy .ich{width:14px;height:14px;fill:none;stroke:var(--oi-sub);stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.sheet .acopy{height:44px;margin-right:-16px;padding:0 16px}
/* THE ACCOUNT'S PAGES (framing 107, group 3): Settings and Notifications, one column of 480, rows on the surface; the
   alert line over Notifications (`.anote`) */
.page:has(>.acol){max-width:none;padding:0}.acol{width:480px;max-width:100%;margin:72px auto 0;padding-bottom:64px}
.atop{display:flex;align-items:center;gap:4px;height:36px;margin-bottom:12px;padding:0 16px}
.atop h1{margin:0;font-size:var(--oi-fs-xl);line-height:26px;font-weight:600;letter-spacing:0}
.atop a{display:inline-flex;align-items:center;justify-content:center;width:32px;height:32px;margin-left:-10px;border-radius:var(--oi-r-sm);color:var(--oi-sub)}
.atop a:hover{background:var(--oi-raise);color:var(--oi-text)}
.acol .ich,.anote .ich{width:16px;height:16px;flex:none;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.arows{border-top:1px solid var(--oi-line)}
.arow{display:flex;align-items:center;gap:12px;height:48px;padding:0 16px;border-bottom:1px solid var(--oi-line);color:var(--oi-text);
 font-size:var(--oi-fs-sm);white-space:nowrap}
a.arow:hover{background:var(--oi-raise)}.arow[hidden]{display:none}.arow.two{height:60px}.arow>.k{display:inline-flex;align-items:center;gap:2px;min-width:0}
.arow>.k:has(small){flex-direction:column;align-items:flex-start;gap:4px}.arow small{font-size:var(--oi-fs-xs);line-height:15px;color:var(--oi-sub)}
.arow b{font-weight:500;line-height:16px}.arow>.e{display:inline-flex;align-items:center;gap:8px;margin-left:auto;font-variant-numeric:tabular-nums}
.arow>.e>.ich,.arow>.e.q{color:var(--oi-sub)}.arow>.e:has(small){flex-direction:column;align-items:flex-end;gap:4px}.arow.off>.k{color:var(--oi-sub)}
.arow .oii{width:28px;height:28px;margin:0 0 0 -4px;color:var(--oi-dim)}.arow .oii svg{width:14px;height:14px;stroke-width:1.5}
.arow .tgn{display:inline-flex;align-items:center;gap:10px}.arow .tgn svg{width:20px;height:20px;flex:none}
.abt{display:inline-flex;align-items:center;justify-content:center;flex:none;height:28px;padding:0 12px;border:1px solid var(--oi-line2);
 border-radius:var(--oi-r-sm);background:none;color:var(--oi-text);font:500 var(--oi-fs-xs) var(--oi-font);cursor:pointer;white-space:nowrap}
.abt:hover{background:var(--oi-raise)}.abt.go{border-color:var(--oi-up);background:var(--oi-up);color:var(--oi-bg);font-weight:600}
.arows.asked .rvk,.arows.asked .arow:has([data-oi-renew]){opacity:.4;pointer-events:none}
.abt:disabled{background:none;color:var(--oi-dim);cursor:default}.abt.go:disabled{border-color:var(--oi-chip);background:var(--oi-chip);color:var(--oi-sub)}
.asw{position:relative;flex:none;width:32px;height:18px;padding:0;border:0;border-radius:9px;background:var(--oi-line2);cursor:pointer}
.asw::before{content:"";position:absolute;inset:-8px}
.asw::after{content:"";position:absolute;left:2px;top:2px;width:14px;height:14px;border-radius:50%;background:var(--oi-sub)}
.asw[aria-checked=true]{background:var(--oi-text)}.asw[aria-checked=true]::after{left:16px;background:var(--oi-bg)}.asw:disabled{opacity:.4;cursor:default}
.anote{display:flex;align-items:center;gap:12px;height:36px;padding:0 20px;border-bottom:1px solid var(--oi-line);color:var(--oi-amber);
 font-size:var(--oi-fs-xs);white-space:nowrap}.anote i{font-style:normal;color:var(--oi-sub)}.anote .ich{margin-left:auto;color:var(--oi-text)}
.cpop[data-of=nfirst]{width:300px;padding:12px;border-radius:var(--oi-r-md);background:var(--oi-panel);box-shadow:var(--oi-shadow);font-size:var(--oi-fs-xs);line-height:18px}
.cpop[data-of=nfirst] .ph3{margin:0;padding:0;border:0;font-size:inherit;line-height:18px}.cpop[data-of=nfirst] p{margin:4px 0 0}
@media(max-width:899px){.acol{margin-top:16px;padding-bottom:24px}.atop{height:40px}.atop a{width:40px;height:40px;margin-left:-14px}
 .arow{height:56px;font-size:var(--oi-fs-ph)}.arow.two{height:68px}.arow small{font-size:var(--oi-fs-phsm);line-height:17px}.arow b{line-height:20px}
 .arow .oii{width:36px;height:36px;margin-left:-8px}.arow .oii svg{width:16px;height:16px}.arow .tgn svg{width:24px;height:24px}
 .abt{height:36px;font-size:var(--oi-fs-phsm)}.asw{width:44px;height:26px;border-radius:13px}.asw::after{left:3px;top:3px;width:20px;height:20px}
 .asw[aria-checked=true]::after{left:21px}.anote{height:44px;padding:0 16px;font-size:var(--oi-fs-phsm)}
 .anote.anh{flex-wrap:wrap;align-content:center;gap:4px 12px;height:60px}.anote.anh b{width:100%}
 .cpop.sheet[data-of=nfirst]{width:auto;padding:0 16px 20px;border-radius:var(--oi-r-xl) var(--oi-r-xl) 0 0;font-size:var(--oi-fs-phsm);line-height:21px}
 .cpop.sheet[data-of=nfirst]::before{content:"";display:block;width:36px;height:4px;margin:8px auto 12px;border-radius:2px;background:var(--oi-field)}
 .cpop.sheet[data-of=nfirst] .ph3{line-height:21px}
 body:has(.acol):not(:has(.psheet)) .oitoast{top:auto;bottom:calc(76px + env(safe-area-inset-bottom,0px))}}
.anote b{font-weight:500}
.odot{position:absolute;top:1px;right:1px;width:8px;height:8px;border-radius:50%;background:var(--oi-up)}.achip>.odot{top:-2px;right:-2px;width:6px;height:6px}
/* THE HISTORY'S « NEW » DOT (history report S5; the mock-ups' report.css, round 10): on « Portfolio » in the top bar and
   the phone's bottom bar, beside « Last month » — placed absolutely in the link, nothing moves (HR-REQ-107) */
nav.desk a[href="portfolio/"],nav.tabs a[href="portfolio/"]{position:relative}
nav.desk .odot,nav.tabs .odot{width:6px;height:6px}nav.desk a[href="portfolio/"] .odot{top:0;right:-9px}
nav.tabs a[href="portfolio/"] .odot{top:12px;right:auto;left:calc(50% + 12px)}
.nm.idot .odot{position:static;margin-left:4px}
/* PORTFOLIO'S HEAD (Portfolio mandate rev. 3 §1.2, the v9 mockups): the value and ⋯, the change of the period, the pill,
   the risk profile's card, the periods, the curve; a period shows only what is of it (`data-per`), here or in a sheet */
.phead{padding:12px 16px 4px}
.pbal{font-size:var(--oi-fs-xl);font-weight:600;letter-spacing:-.015em;line-height:1.15;font-variant-numeric:tabular-nums}
.pbal.oi-sk{min-width:6em;min-height:36px}
/* Stats, a phone's (review of the journeys): the button of a chip, its word, never ⋯ */
.btabs.pnav a .odot{margin-left:4px}
.pchg{margin-top:2px;font-size:var(--oi-fs-md);color:var(--oi-sub);font-variant-numeric:tabular-nums}.pchg b{font-weight:600}
.pchg.oi-sk{min-width:8em}
[data-per]{display:none}
html[data-period=day] [data-per=day],html:not([data-period]) [data-per=week],html[data-period=week] [data-per=week],
html[data-period=month] [data-per=month],html[data-period=allTime] [data-per=allTime]{display:block}
.ppill{display:flex;width:max-content;align-items:center;gap:7px;margin-top:10px;padding:4px 11px;border-radius:999px;
 background:var(--oi-chip);border:1px solid var(--oi-line2);font-size:var(--oi-fs-sm);color:var(--oi-soft)}
.ppill i{width:7px;height:7px;border-radius:50%;background:var(--oi-dim)}
.pper{display:flex;gap:4px;margin:14px 0 4px}
.pper button{border:0;background:none;color:var(--oi-sub);font:inherit;font-size:var(--oi-fs-sm);font-weight:600;padding:6px 10px;
 border-radius:8px;cursor:pointer}
html:not([data-period]) .pper [data-c=day],html[data-period=day] .pper [data-c=day],
html[data-period=week] .pper [data-c=week],html[data-period=month] .pper [data-c=month],
html[data-period=allTime] .pper [data-c=allTime]{background:var(--oi-line);color:var(--oi-text)}
@media (min-width:900px){
 .phead{display:grid;grid-template-columns:auto 1fr auto;grid-template-areas:"val . chips" "chg . chips" "pill pill pill"
  "risk risk risk" "curve curve curve";align-items:start;padding:18px 12px 8px}
 .pchg{grid-area:chg}.ppill{grid-area:pill}
 .pper{grid-area:chips;margin:6px 0 0}
 html:not([data-period]) [data-per=day]{display:none}html:not([data-period]) [data-per=week]{display:block}
 html:not([data-period]) .pper [data-c=day]{background:none;color:var(--oi-sub)}
 html:not([data-period]) .pper [data-c=week]{background:var(--oi-line);color:var(--oi-text)}
}
/* PORTFOLIO'S POSITIONS (Portfolio mandate rev. 3 §1.3, the v9 mockups): « Positions », the groups' lines, a row's size and
   TP/SL under its name, its value and P&L at its end; on a desktop the columns, a figure and a smaller one under it */
.hold .sub{display:block;font-size:var(--oi-fs-sm);color:var(--oi-sub);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hold .sub.oi-sk{display:block;width:7em;margin-top:4px}
.hold .end .px.oi-sk,.hold .end .fig.oi-sk{display:block;margin:2px 0 0 auto;width:5em}
.hold .by{color:var(--oi-sub)}
@media (min-width:900px){
 /* THE DESKTOP'S TABLE (the mockups, § 1): Asset (logo, name, size) then five columns; tabs, Hyperliquid's */
 .posx>.otabs{display:flex}.posx>.empty{display:none}.posx>[data-ptab]:not(.on){display:none}
 .posx .empty.dt{display:block}
 .posx .lh.d{text-transform:none;letter-spacing:0;font-size:var(--oi-fs-sm)}
 .posx .col .oi-sk:not(.col){display:inline-block;width:3.5em;vertical-align:middle}
 .page .posx .hold,.page .posx .lh.d{display:grid;grid-template-columns:32px minmax(170px,1.4fr) minmax(0,.9fr) minmax(0,1.5fr) minmax(0,1fr) minmax(0,.9fr) minmax(0,1.3fr);
  gap:0 10px;align-items:center}.page .posx .lh.d .grow{grid-column:span 2}
 .page .posx .hold .col,.page .posx .lh.d .col{width:auto;min-width:0;white-space:nowrap;font-size:var(--oi-fs-md)}
 .page .posx .hold .col small{white-space:normal}.page .posx .lh.d .col{font-size:var(--oi-fs-sm)}
 .page .posx .hold .mid{min-width:0}.page .posx .hold .name{flex-wrap:wrap;row-gap:4px}
 .page .posx .hold .name .pill{white-space:nowrap}}
.pill.opill{background:var(--oi-chip);color:var(--oi-soft)}
.otabs{display:none;gap:28px;margin:4px 16px 0;border-bottom:1px solid var(--oi-line)}
.otabs button{position:relative;padding:10px 0 12px;border:0;background:none;color:var(--oi-sub);cursor:pointer;
 font:500 var(--oi-fs-md) var(--oi-font)}
.otabs button[aria-selected=true]{color:var(--oi-text)}
.otabs button[aria-selected=true]::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:var(--oi-up)}
.otabs em{font-style:normal;font-size:var(--oi-fs-xs);background:var(--oi-chip);color:var(--oi-sub);border-radius:6px;
 padding:1px 6px;margin-left:6px}
.empty.dt{display:none}
/* A DESKTOP'S TRADE HISTORY AND FUNDING (the mockups, § 5 and § 6): one line each, the period's total first; a row
   shows in the periods it is of (`data-in`), the chip's (`html[data-period]`, a week by default on a desktop) */
.jt .sec{color:var(--oi-sub)}
.jt [data-in]{display:none}
html[data-period=day] .jt [data-in~=day],html[data-period=week] .jt [data-in~=week],html[data-period=month] .jt [data-in~=month],
html[data-period=allTime] .jt [data-in~=allTime],html:not([data-period]) .jt [data-in~=week]{display:grid}
.lh.d u{text-decoration:underline dotted var(--oi-dim);text-underline-offset:4px;cursor:help}
/* PORTFOLIO'S STATS AND TRADE JOURNAL (§1.4): four tiles a period; a desktop's right column of two cards */
.pstat h5{margin:0 0 10px;font-size:var(--oi-fs-md);font-weight:600}
/* THE TRADE JOURNAL'S LINES KEEP THEIR FIGURES ON A DESKTOP (independent review of UX-P2), as the Journal's ledger */
.pfo>.back{display:inline-block;margin:8px 16px 0}.pfo>.ptitle{padding:0 16px}
/* PORTFOLIO › RISK AND SET MY RISK (§1.5): three lines reopening their question; three full screens, one figure each */
.mrisk{padding:8px 16px 24px;max-width:560px}.mrisk section{display:flex;flex-direction:column;min-height:calc(100vh - 140px)}
.mrisk section[hidden]{display:none}
.mrstep{font-size:var(--oi-fs-sm);color:var(--oi-sub);margin:6px 0 18px}.mrq{font-size:var(--oi-fs-xl);font-weight:600;line-height:1.25;margin-bottom:18px}
.mrfield{display:flex;align-items:center;gap:8px;padding:14px 16px;border:1px solid var(--oi-line2);border-radius:14px}
.mrfield input{flex:1;min-width:0;border:0;background:none;color:var(--oi-text);font-size:var(--oi-fs-xl);font-weight:600;font-family:inherit;outline:0}
.mrfield span{color:var(--oi-sub);font-size:var(--oi-fs-md)}
.mrchips{display:flex;gap:8px;margin-top:12px;flex-wrap:wrap}.mrchips button{padding:6px 12px;border-radius:999px;
 border:1px solid var(--oi-line2);background:none;color:var(--oi-sub);font:inherit;font-size:var(--oi-fs-sm);cursor:pointer}
.mrchips button.on{border-color:var(--oi-up);color:var(--oi-text);background:rgba(61,214,140,.08)}
.mrhint{margin-top:14px;font-size:var(--oi-fs-md);color:var(--oi-sub)}.mrhint b{color:var(--oi-text);font-weight:600}
.mrisk section .btn.go{margin-top:auto}
/* PORTFOLIO'S TABS (UX-I2): the asset page's tabs as links, at the top of every Portfolio page */
.btabs a{padding:14px 0 12px;color:var(--oi-sub);font:500 var(--oi-fs-md) var(--oi-font);
 border-bottom:2px solid transparent;white-space:nowrap;text-decoration:none}.btabs a.on{color:var(--oi-text);border-bottom-color:var(--oi-up)}
/* ONE PLACE ON EVERY PORTFOLIO PAGE (review of the journeys, 2026-11-12: the tabs moved between pages): a direct
   child of the page, the width of Portfolio's own grid, never inside a page's column */
.btabs.pnav{display:flex!important;box-sizing:border-box;padding:0;margin:4px 16px 0}
.page:has(>.pnav){max-width:none}
/* ONE GRID ON A DESKTOP (framing 61, N1): the top bar, the tabs and every column under them on the same 24 px edges,
   whatever the window's width — tables put their first column on it */
@media (min-width:900px){.page:has(>.pnav){padding:0 24px}.btabs.pnav{margin:4px 0 0}
 .page:has(>.pnav)>.pf,.page:has(>.pnav)>.sbb{margin-left:0;margin-right:auto}.page:has(>.pnav)>.sbb{max-width:1232px}
 .page:has(>.pnav)>.oacct{margin-left:0;margin-right:auto}.page:has(>.pnav)>.oacct .mrisk{padding-left:0;padding-right:0}
 .page:has(>.pnav) .pf{padding-left:0;padding-right:0}
 .pfo .phead{padding-left:0;padding-right:0}.pfo .posx>.otabs{margin-left:0;margin-right:0}
 .pfo .posx .row,.pfo .posx .lh,.pfo .posx .empty{padding-left:0;padding-right:0}
 /* Markets' columns: their first words on the same edge, their own 16 px inside */
 .page.wide:has(>.rhead,>.board){padding:0 8px}}
@media(max-width:899px){.btabs.pnav{gap:14px}}
.btabs.pnav .pcount{font-style:normal;font-size:var(--oi-fs-xs);background:var(--oi-chip);color:var(--oi-sub);border-radius:6px;
 padding:1px 6px;margin-left:6px}@media(max-width:899px){.btabs.pnav .pcount{display:none}}
/* BALANCES (framing 61): a phone's one row under the positions, its sheet; a desktop's card beside them */
.pbrow{display:flex;align-items:center;gap:10px;width:calc(100% - 32px);margin:14px 16px 0;padding:14px 16px;border-radius:14px;
 border:1px solid var(--oi-line);background:var(--oi-panel);color:var(--oi-text);font:inherit;font-size:var(--oi-fs-md);cursor:pointer;text-align:left}
.pbrow span{flex:1;color:var(--oi-soft)}.pbrow b{font-weight:600;font-variant-numeric:tabular-nums}.pbrow i{font-style:normal;color:var(--oi-sub)}
.bwhen{font-size:var(--oi-fs-sm);color:var(--oi-sub);padding:2px 0 4px}
@media(min-width:900px){.pbrow{display:none}}
/* a task's page (Set my risk, no bottom bar): its tabs where every other Portfolio page has them */
body.detail .page>.btabs.pnav{margin-top:8px}@media(max-width:899px){body.detail .page>.btabs.pnav{margin-top:-4px}}
/* PORTFOLIO › SETTINGS (§1.8): one line each, its value at its end */
.col small{display:block;margin-top:2px;font-size:var(--oi-fs-sm);color:var(--oi-sub)}.col b{font-weight:500}
.cpop .mrow{display:flex;justify-content:space-between;align-items:center;width:100%;min-height:44px;padding:0 10px;
 border:0;border-radius:8px;background:none;font:inherit;font-size:var(--oi-fs-md);color:var(--oi-text);cursor:pointer;text-align:left}.cpop .mrow .odot{position:static}
@media(hover:hover){.cpop .mrow:hover{background:var(--oi-line)}}
@media(min-width:900px){
 .posx .col{width:104px}.posx .col.st{display:none}.posx .lh.d{gap:12px}
 body{padding-bottom:40px}
 nav.tabs{display:none}
 nav.desk{display:flex;gap:24px}
 nav.desk a{color:var(--oi-sub);font-size:var(--oi-fs-sm);font-feature-settings:"tnum" 0,"ss01" 1}
 nav.desk a.on{color:var(--oi-text)}
 /* THE TOP BAR STAYS (Vincent, 2026-11-10: « la navbar devrait être sticky, même quand je scrolle ») */
 .top{gap:24px;padding:0 16px 0 20px;position:sticky;top:0;z-index:40}.oilogo{margin-right:-4px}
 body.detail :not(.brow)>.backbtn{position:static;margin-top:12px;margin-bottom:0}
 .page{max-width:976px;margin:0;padding:0 12px}
 /* THE ACCOUNT'S PAGES ON A DESKTOP (Vincent, 2026-11-10): one centred column, Notifications' width; Set my risk's
    Continue under its field, never at the screen's foot (a phone's thumb) */
 .page:has(.oacct,.pf){max-width:none}.oacct{max-width:640px;margin:0 auto}
 .oacct .mrisk{max-width:none}.oacct .mrisk section{min-height:0}.oacct .mrisk section .btn.go{margin-top:28px}
 .stratrow{margin:16px 0 0;justify-content:flex-start}.strat{flex:none}
 .scanline,.lh,.row,.empty{padding-left:12px;padding-right:12px}
 .lh.m,.row .sub,.row .end,.row .name .pill:not(.side):not(.tag){display:none}
 .row .sub.named{display:block}.row .sub.named .vol{display:none}.row .sub.named .by::before{content:none}
 /* THE JOURNAL AND PERFORMANCE have no desktop columns: their line and their P&L stay (2026-10-13) */
 .row.ledger .sub,.row.ledger .end{display:block}
 .row.srch .sub,.row.srch .end{display:block}
 .row.watch .sub,.row.watch .end{display:block}
 .lh.d{display:flex}
 .col{display:block;width:130px;text-align:right;font-size:var(--oi-fs-md);font-variant-numeric:tabular-nums}
 .col.st{width:110px;text-align:left}
 /* MARKETS BY OPEN INTEREST (2026-10-13): seven figures beside the asset */
 .col.n{width:94px}
 .lh .col{font-size:var(--oi-fs-xs)}
 .row .logo{width:28px;height:28px}.row .name{font-size:var(--oi-fs-md)}
}
/* THE TOP BAR STAYS ON A PHONE TOO (framing 74, lot 1; Vincent, 2026-11-27: « la barre de navigation du haut fixe »):
   opaque, short, never animated (NN/g, sticky headers) — UNDER A SHEET'S SCRIM (`.cscrim`, 39), as when the bar was
   not sticky: a tap outside an open sheet closes it, never reaches the bar (proof 46191541804 on 195d20ea) */
@media (max-width:899px){.top{position:sticky;top:0;z-index:38}}
/* THE ACCOUNT IN THE TOP BAR (framing 74, §4.1): Available, then the positions button — their number and the sum of
   their P&L —, its list under it on a desktop, a bottom sheet on a phone. On a phone, an account's bar gives the page's
   title its place (the bottom bar names the section); a visitor's keeps it */
.oiacc{display:flex;align-items:center;gap:16px;min-width:0}.oiacc[hidden]{display:none}
.avl{display:flex;align-items:baseline;gap:6px;font-size:var(--oi-fs-xs);white-space:nowrap}
.avl i{font-style:normal;color:var(--oi-sub)}.avl b{font-weight:500}
.posb{display:inline-flex;align-items:center;gap:5px;height:32px;padding:0 6px 0 10px;border-radius:var(--oi-r-sm);border:1px solid var(--oi-line);
 background:none;color:var(--oi-text);font:inherit;font-size:var(--oi-fs-xs);cursor:pointer;white-space:nowrap}
.posb:hover{background:var(--oi-raise)}.posb b{font-weight:500}.posb i{font-style:normal;color:var(--oi-sub)}.posb span{margin-left:3px}
.posb .ich{width:14px;height:14px;fill:none;stroke:var(--oi-sub);stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.achip .aic{display:none;width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
@media (max-width:899px){html.oi-acc .top .ttl,html.oi-acc .top .grow{display:none}
 .oiacc{flex:1;gap:12px}.oiacc .avl{order:-1}
 .avl{flex-direction:column;gap:1px;line-height:17px;font-size:var(--oi-fs-phsm)}.avl i{font-size:var(--oi-fs-xxs);line-height:13px}
 .posb{height:36px;font-size:var(--oi-fs-phsm)}.posb b+i:not(.pbo){display:none}
 .achip.aconn{height:36px;font-size:var(--oi-fs-phsm)}
 /* THE ACCOUNT'S CHIP A SQUARE, ITS WALLET (framing 107): the bar's room to the button's figures */
 .achip[data-sheet=oiacct]{width:40px;height:36px;padding:0;justify-content:center}.achip .aad,.achip[data-sheet=oiacct]>.ich{display:none}
 .achip .aic{display:block}.achk{width:40px;height:36px;padding:0;overflow:hidden;color:transparent}}
/* THE BUTTON'S LIST (framing 107's drawing; framing 88, C21): the positions, then « Open orders », a line each, a link to its
   asset whole — its name, side and mark, then its P&L or its order's size and price; « Positions » said when both are there */
.cpop[data-of=oipos]{width:max-content;min-width:340px;max-height:calc(100vh - 80px);overflow:auto;padding:4px 0;border-radius:var(--oi-r-md);
 background:var(--oi-panel);box-shadow:var(--oi-shadow);font-size:var(--oi-fs-xs)}
.apk+.apk{margin-top:4px;padding-top:4px;border-top:1px solid var(--oi-line2)}
.apk:only-child>.aplp{display:none}
.aplh{padding:8px 12px 6px;font-size:var(--oi-fs-xxs);line-height:14px;color:var(--oi-sub)}
.apl{display:flex;align-items:center;gap:10px;height:32px;padding:0 12px;color:var(--oi-text);white-space:nowrap}
@media(hover:hover){.apl:hover{background:var(--oi-hover)}}
.apln{display:flex;align-items:center;gap:10px;min-width:0}.apln .logo{width:18px;height:18px;border-radius:50%}
.apln b{display:inline-flex;align-items:center;gap:6px;font-weight:500}.apln em{font-style:normal;font-size:var(--oi-fs-xxs);color:var(--oi-sub)}
.aplf{flex:1;display:flex;align-items:baseline;justify-content:flex-end;gap:10px;text-align:right}.aplf b{font-weight:500}.aplf i{font-style:normal;color:var(--oi-sub)}
.aplf small,.aplf i+b{min-width:52px;font-size:inherit}
.cpop.sheet[data-of=oipos]{width:auto;min-width:0;max-height:92vh;padding:0 0 calc(12px + env(safe-area-inset-bottom,0px));font-size:var(--oi-fs-ph)}
/* THE SHELL'S SHEETS, THEIR HANDLE: drawn by the sheet itself, never by its lines redrawn */
.cpop.sheet[data-of=oipos]::before,.cpop.sheet[data-of=oiacct]::before{content:"";display:block;width:36px;height:4px;border-radius:2px;
 background:var(--oi-field);margin:8px auto 4px}
.sheet .aplh{padding:14px 16px 6px;font-size:var(--oi-fs-sm);line-height:18px}.sheet .apl{height:48px;padding:0 16px;gap:6px}
/* a phone's row, 16 px: the mark alone leaves when it has no room (it wraps under a box one line high), no figure cut */
.sheet .apln{flex:1 1 0;flex-wrap:wrap;gap:0 5px;height:24px;line-height:24px;overflow:hidden}.sheet .apln b{gap:5px}
.sheet .apln .dex{padding:0 3px;font-size:var(--oi-fs-xxs)}
.sheet .apln .logo{width:24px;height:24px}.sheet .apln em,.sheet .aplf small{font-size:var(--oi-fs-sm)}
.sheet .aplf{flex:none;gap:5px}.sheet .aplf small{min-width:44px}.sheet .aplf i+b{min-width:0}
@media (prefers-reduced-motion:no-preference){.kpal,.cpop[data-of=oipos],.cpop[data-of=oiacct]{animation:oirise .12s ease-out}
 .cpop.sheet[data-of=oipos],.cpop.sheet[data-of=oiacct]{animation:oislide .12s ease-out}}
@keyframes oirise{from{opacity:0;transform:translateY(4px)}}@keyframes oislide{from{transform:translateY(100%)}}
.apr small{display:block;font-size:var(--oi-fs-sm)}
.pnm{display:inline-flex;align-items:center;gap:8px;color:var(--oi-text)}.pnm b{font-weight:600;display:inline-flex;align-items:center;gap:6px}
.pnm .logo{width:22px;height:22px}
.apr em{font-style:normal;font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.setstp{display:inline-flex;align-items:center;min-height:30px;padding:0 12px;border-radius:8px;border:1px solid rgba(233,180,76,.55);
 background:none;font:inherit;color:var(--oi-amber);font-weight:500;font-size:var(--oi-fs-sm);white-space:nowrap;cursor:pointer}
/* A LINE'S GESTURES (framing 74, lot 3; the mockup's `.lv`): a price that opens its window, its pencil beside it;
   « Reduce » and « Close » — each its size kept while it carries the wait (`.oiwait`) */
.lgv{display:inline-flex;align-items:center;gap:6px;min-height:28px;padding:0 8px;border-radius:8px;background:var(--oi-raise);
 border:1px solid var(--oi-line2);color:var(--oi-text);font:inherit;font-size:var(--oi-fs-sm);font-weight:500;
 font-variant-numeric:tabular-nums;white-space:nowrap;cursor:pointer}
.lgi{width:11px;height:11px;fill:none;stroke:var(--oi-sub);stroke-width:2;stroke-linejoin:round}
.lgb{min-height:28px;padding:0 10px;border-radius:8px;background:none;border:1px solid var(--oi-line2);color:var(--oi-text);
 font:inherit;font-size:var(--oi-fs-sm);font-weight:500;white-space:nowrap;cursor:pointer}
.lgb.lgc{border-color:rgba(240,97,109,.45);color:var(--oi-down)}.lgb[disabled]{opacity:.45;cursor:default}
.lga{display:flex;gap:6px;justify-content:flex-end}
.lgk{position:relative;display:inline-flex;align-items:center;justify-content:center;width:30px;min-width:30px;padding:0}
.lgk svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round}
.lgs{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
/* REDUCE AND CLOSE BEHIND ONE BUTTON, ITS MENU (Vincent, 2026-11-29: « éventuellement un bouton avec un menu déroulant »;
   the product design review: a « × » closing a position beside the windows' « × », never one click) */
.lgm{position:relative}.lgm>summary{list-style:none;min-height:28px;border-radius:8px;border:1px solid var(--oi-line2);
 color:var(--oi-text);background:none;cursor:pointer}.lgm>summary::-webkit-details-marker{display:none}
.lgmn{position:absolute;right:0;top:calc(100% + 4px);z-index:30;display:flex;flex-direction:column;gap:4px;padding:6px;
 min-width:120px;border-radius:10px;background:var(--oi-raise);border:1px solid var(--oi-line2);box-shadow:0 8px 24px rgba(0,0,0,.4)}
.lgmn .lgb{text-align:left;min-height:34px}
/* in the bar's list, which scrolls: the menu opens in the card's flow, never cut by its edge */
.cpop .lgmn{position:static;margin-top:6px;box-shadow:none}
/* A ROW'S MENU WHOLE, WHATEVER SCROLLS AROUND IT (Vincent, 2026-12-06: « menus de chaque ligne Positions entièrement
   visibles »; the audit of 071404ba: the last row's « Close » inside the tab's rectangle, under its edge — the menu a
   child of a table that scrolls, in a panel that scrolls): on a phone in its card's flow, as the bar's list; on a
   desktop placed on the screen by the page (`SIGNED_JS`: fixed, under its button, above it when the room is short) */
@media (max-width:899px){.lgmn{position:static;margin-top:6px;box-shadow:none}}
@media (max-width:899px){.lgk,.lgm>summary{width:40px;min-width:40px;min-height:40px}.lga{gap:10px}}
/* THE ALERT BANNER (DESIGN-SYSTEM.md §3, rule 7): one amber line under the top bar, a state that lasts */
.abnr{display:flex;align-items:center;gap:12px;min-height:44px;padding:0 24px;background:rgba(233,180,76,.10);
 border-bottom:1px solid rgba(233,180,76,.35);color:var(--oi-amber);font-size:var(--oi-fs-md)}
@media (max-width:899px){.abnr{padding:0 16px}}
.pm .pat{color:var(--oi-sub);font-size:var(--oi-fs-sm);margin:6px 2px 0}.pm .pat:empty{display:none}
.pm .prm{display:block;margin:8px 2px 0 auto;padding:0;background:none;border:0;color:var(--oi-sub);cursor:pointer;
 font:500 var(--oi-fs-sm) var(--oi-font);text-decoration:underline;text-underline-offset:3px}
/* AN ORDER READ AND REMOVED, NEVER MOVED (`price_window`, `fix`): its rows in the field's place */
.pm .frow{display:flex;align-items:center;justify-content:space-between;min-height:40px;border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-md);
 font-variant-numeric:tabular-nums}.pm .frow span{color:var(--oi-sub)}.pm .frow b{color:var(--oi-text);font-weight:500}.pm .frow i{font-style:normal}
/* AN ASSET'S POSITIONS TAB, THE ACCOUNT'S (§4.6): a line per position on a desktop, a card on a phone */
/* IN THE ASSET PAGE'S RIGHT COLUMN, TWO LINES A ROW (framing 90, C26, mock-ups `asset-*-after.png`; `account_bar.compact`,
   `asset_page.crow`): each a link to its asset, the table and the phone's cards not shown there */
.pcmp{display:none}
@media (min-width:900px){
 .tri .v6 .dpos .ptab,.tri .v6 .dpos .ptabm,.tri .v6 .dpos .apos{display:none}
 .tri .v6 .dpos .pcmp{display:block;padding:0 0 12px}
 .crow{display:flex;flex-direction:column;gap:3px;padding:10px 0;border-bottom:1px solid var(--oi-line);color:var(--oi-text);
  text-decoration:none;font-size:var(--oi-fs-sm);font-variant-numeric:tabular-nums}
 .crow:hover,.crow[aria-current]{background:var(--oi-raise)}
 .crow .c1,.crow .c2{display:flex;justify-content:space-between;align-items:baseline;gap:8px;min-width:0}
 .crow .c1>span,.crow .c2>span:first-child{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 .crow .c1>b,.crow .c2>span:last-child{flex:none;white-space:nowrap;font-weight:500}
 .crow .c2{color:var(--oi-sub);font-size:var(--oi-fs-xs)}
 .crow b.pos{color:var(--oi-up)}.crow b.neg{color:var(--oi-down)}.crow b.mute{color:var(--oi-sub)}
 .crow [data-r]:not(:empty)::before{content:" · "}.crow .dex{margin-left:4px}
 /* A POSITION'S ROW, ITS GESTURES BEHIND ITS « ⋯ » AT ITS RIGHT (framing 74, lot 3, kept by C26): the two lines its link */
 .crow.cpl{flex-direction:row;align-items:center;gap:8px}
 .crow.cpl>.crl{flex:1;min-width:0;display:flex;flex-direction:column;gap:3px;color:inherit;text-decoration:none}
 .crow.cpl .lgm>summary{width:28px;min-width:28px;min-height:28px}
}
/* ITS COLUMNS ONE GRID FOR EVERY LINE AND THE HEADER (subgrid), NONE NARROWER THAN ITS CONTENT (the built screens of lots 3
   and 4: « 1.91 AVAX$10.500 », the Target's button under « Reduce »); « asset · side » on one line, the titles on one
   line — the mockup's line (`mockup-1280-positions.png`): its leverage and its prices' pencil left to the position's
   block and to the bar's list, where they fit; too wide for the panel, the table scrolls in it. Its gaps 6px, its
   buttons' padding 6px: the line fits 1280 with a wider system font too (CI's Linux: 698 and 713 for 688, 8px gaps) */
.apos{font-variant-numeric:tabular-nums;display:grid;grid-template-columns:minmax(max-content,1.4fr)
 repeat(3,minmax(max-content,1fr)) repeat(3,minmax(max-content,.9fr)) max-content;column-gap:6px;overflow-x:auto}
.apos .aph .th{white-space:nowrap}
.apos .apr .an{flex-wrap:nowrap}.apos .apr .an em,.apos .apr .lgi{display:none}
.apos .apr .setstp{padding:0 6px}.apos .apr .lgb{padding:0 6px}.apos .apr .lgv{padding:0 6px}.apos .apr .lga{gap:4px}
.apos .apr .lgk{padding:0}
.bpanel .apos .apr .an .nm{display:none}
/* PORTFOLIO'S, WIDER: its leverage and « Not managed » said, as its rows said them */
.posx .apos .apr .an em{display:inline}
.apos .aph,.apos .apr{display:grid;grid-template-columns:subgrid;grid-column:1/-1;align-items:center}
.apos .aph{padding:6px 0;color:var(--oi-sub);font-size:var(--oi-fs-sm);border-bottom:1px solid var(--oi-line)}
.apos .apr{padding:6px 0;border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-sm);color:var(--oi-text)}
.apos .apr .td{min-width:0;white-space:nowrap}.apos .apr .an{display:flex;align-items:center;gap:2px 8px}
.apos .apr small{color:var(--oi-sub)}.apos .apr small.pos{color:var(--oi-up)}.apos .apr small.neg{color:var(--oi-down)}
.apos .apr b{font-weight:600}
@media (max-width:899px){.apos{padding:0 16px;display:block;overflow:visible}.apos .aph{display:none}
 .apos .apr{grid-template-columns:1fr 1fr;gap:6px 12px;padding:12px 0}.apos .apr .an,.apos .apr .lga{grid-column:1/-1}
 .apos .apr .td:not(.an):not(.lga)::before{content:attr(data-l);display:block;font-size:var(--oi-fs-xs);color:var(--oi-sub)}
 .apos .apr .an{flex-wrap:wrap}.apos .apr .an em,.apos .apr .lgi{display:inline}
 .apos .apr .setstp{padding:0 12px}.apos .apr .lgb{padding:0 10px}.apos .apr .lgv{padding:0 8px}.apos .apr .lga{gap:6px}.apos .apr .lgk{padding:0}}
"""

ICON_SEARCH = '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="6.5"></circle><path d="M20 20l-4.2-4.2"></path></svg>'
ICON_DOWN = '<svg class="ich" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10l5 5 5-5"></path></svg>'
ICON_NEXT = '<svg class="ich" viewBox="0 0 24 24" aria-hidden="true"><path d="M10 7l5 5-5 5"></path></svg>'
ICON_BACK = '<svg class="ich" viewBox="0 0 24 24" aria-hidden="true"><path d="M14 7l-5 5 5 5"></path></svg>'
ICON_OUT = '<svg class="ich" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 16L17 7M9.5 7H17v7.5"></path></svg>'
ICON_COPY = ('<svg class="ich" viewBox="0 0 24 24" aria-hidden="true"><rect x="8.5" y="8.5" width="11" height="11" rx="1.5"></rect>'
             '<path d="M5 15V6a1.5 1.5 0 0 1 1.5-1.5H15"></path></svg>')
ICON_WALLET = ('<svg class="aic" viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="6.5" width="17" height="12" rx="2"></rect>'
               '<path d="M15 12.5h2.5"></path></svg>')
ICON_INFO = '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"></circle><path d="M12 11v5.5M12 7.6v.1"></path></svg>'
TAB_ICONS = {
    #: AS FRAMING 107'S MOCK-UPS DRAW THEM (`107-app-pages/mockup/js/shell.js`)
    "Home": '<path d="M4 11l8-6.5 8 6.5V20h-5.5v-5.5h-5V20H4z"></path>',
    "Markets": '<path d="M4 20h16"></path><path d="M6 16v-4M10 16V8M14 16v-6M18 16V5"></path>',
    "Search": '<circle cx="11" cy="11" r="6.5"></circle><path d="M20 20l-4.2-4.2"></path>',
    "Watchlist": '<path d="M12 4.5l8 4-8 4-8-4z"></path><path d="M4 13l8 4 8-4"></path>',
    "Portfolio": '<path d="M12 3.5a8.5 8.5 0 1 0 8.5 8.5H12z"></path><path d="M15 3.9a8.5 8.5 0 0 1 5.1 5.1H15z"></path>',
}

#: LIVE PRICES, READ BY THE BROWSER (Vincent, 2026-10-05): Hyperliquid's public
#: WebSocket, `allMids`, Mainnet for the plans and Testnet for the positions; a
#: row keeps its last price if the stream stops. A plan's RR and a position's
#: P&L follow the price. The next-scan countdown follows the clock.
#: A PRICE THE DESK READ, SHOWN AT ONCE, IS WITHDRAWN THIS LONG AFTER ITS READ UNLESS THE STREAM CONFIRMS IT: two cycles of
#: the display (Vincent, 2026-11-21: refreshed every 15 s, a read served up to one cycle old — `service.TESTNET_FRESH_MS`):
#: a price served at the end of its cycle still has a whole cycle for the stream to confirm it. In `LIVE_JS` and
#: `SEED_GUARD` as written (`tests/test_display_every_15_s.py`)
SEED_MS = 30_000
LIVE_JS = r"""
//: THE SESSION IN THE BROWSER (plan A5, lot L3), before anything else of the page:
(function(){var H=document.documentElement,K=["oi.ideas","oi.ideas.at","oi.visit","oi.home.w"];
//: ARRIVED BY A LINK FROM ANOTHER SITE (I6): the session's cookie (SameSite=Strict) was not sent with the arrival, it is
//: with this page's own request — a session there: the same address loaded again, once within ten seconds; none: the
//: Connect window open over the page's frame (`connect_page`, mockup UX-B1 22) — Portfolio itself at zero under the bar's
//: Connect (framing 107), only once the server says nobody is signed in: a session not answered is never a zero —
//: NOR ONE THIS BROWSER NEVER SAW CLOSED (`oi.gen`, « s… »): the server's store unread answers « nobody » too, and the
//: account's page would read $0.00
//: SETTINGS AND NOTIFICATIONS UNDER THEIR OWN NAME, never Portfolio's empty frame (framing 107)
if(H.hasAttribute("data-oi-arrive")){var t=0,own={"/portfolio/settings/":"Settings","/profile/notifications/":"Notifications"}[location.pathname],
    ot=own&&document.getElementById("oiown");
  if(ot){document.querySelector(".page").replaceChildren(ot.content.cloneNode(true));document.querySelector(".acol h1").textContent=own;
    var tl=document.querySelector(".top .ttl");if(tl)tl.textContent=own;
    [].forEach.call(document.querySelectorAll("nav.desk a.on,nav.tabs a.on"),function(a){a.classList.remove("on");a.removeAttribute("aria-current");});}
  try{t=+sessionStorage.getItem("oi.arrive")||0;}catch(x){}
  if(Date.now()-t>10000)fetch("/api/account/me",{cache:"no-store"}).then(function(r){return r.ok?r.json():{no:r.status!==401};}).then(function(j){
    var z=!j.address&&!j.no&&gen().charAt(0)!=="s"&&location.pathname==="/portfolio/"&&document.getElementById("oizero");
    if(z){H.removeAttribute("data-oi-arrive");document.querySelector(".page").replaceChildren(z.content.cloneNode(true));return;}
    if(!j.address)return window.oiWalletLoad(function(){window.oiWallet.open();});
    try{sessionStorage.setItem("oi.arrive",String(Date.now()));}catch(x){}location.replace(location.href);})
    .catch(function(){});}
//: AN ACCOUNT'S CHOICES NEVER READ UNDER ANOTHER (B3): the keys that carry them are dropped when this browser's session
//: ends, or opens over another's (a visitor's follow the sign-in); a tab of an earlier session — restored, its
//: `sessionStorage` kept — drops its own at its next page. No address written: a session's mark is random
function gen(){try{return localStorage.getItem("oi.gen")||"v";}catch(x){return "v";}}
window.oiGen=function(kind){var g=gen();if(kind==="v"||g.charAt(0)==="s")K.forEach(function(k){try{localStorage.removeItem(k);
    sessionStorage.removeItem(k);}catch(x){}});
  var n=kind+Math.random().toString(36).slice(2);try{localStorage.setItem("oi.gen",n);sessionStorage.setItem("oi.gen",n);}catch(x){}};
try{var s=sessionStorage.getItem("oi.gen"),g=gen();if(s!==null&&s!==g)K.forEach(function(k){sessionStorage.removeItem(k);});
  sessionStorage.setItem("oi.gen",g);}catch(x){}
//: A PRESS SAYS THE ACCOUNT ITS PAGE WAS DRAWN FOR (Codex adversarial review of #1390): a tab left on A never acts under
//: the cookie of B another tab signed in — the server compares (`request.EXPECTED_HEADER`), 409
function drawn(){var a=H.getAttribute("data-account");if(a)return a;var T=document.getElementById("oiacct"),
  O=T&&T.content&&T.content.querySelector("[data-oi-signout][data-account]");return O?O.getAttribute("data-account"):null;}
window.oiDrawnFor=drawn;
var F=window.fetch;if(F)window.fetch=function(u,o){var a=drawn(),h=o&&o.headers;
  if(a&&h&&!(window.Headers&&h instanceof Headers)&&h["X-OI-Decide"])o=Object.assign({},o,{headers:Object.assign({"X-OI-Account":a},h)});
  return F.call(this,u,o);};})();
//: AN ASSET'S VISIT ENDS ON ANY OTHER PAGE SHOWN (Vincent's test, 2026-11-08: « à chaque fois que je change de page, il
//: faut reset »), restored from the browser's cache too: the asset's page, shown again, then starts a new one
window.addEventListener("pageshow",function(){try{if(!document.getElementById("oiprep"))sessionStorage.setItem("oi.visit","");}
  catch(e){}});
//: THE STRATEGIES LIST COMES BACK AT THE HEIGHT IT WAS LEFT (Strategies › Ideas mandate §5.1): left for an asset, given
//: back by the Watchlist tab or the browser's back at its scroll height — kept for the visit (`sessionStorage`); its
//: filters and its tab are the list's own
//: AND WITH THE FILTERS OF THE LIST LEFT (Vincent at UX-S2, 2026-11-14: an address's filters, given back as the device's
//: older choice): the address the list was left at — its filters in it, the page writes each choice there — is kept for
//: the visit, and the Watchlist tab leads back to it; the browser's back has it already. The device's choice untouched
(function(){try{var a=sessionStorage.getItem("oi.ideas.at");if(a&&/^\/watchlist\/\?/.test(a))
  [].forEach.call(document.querySelectorAll("nav.desk a,nav.tabs a"),function(x){
    if(x.textContent.trim()==="Watchlist")x.setAttribute("href",a);});}catch(e){}})();
(function(){if(location.pathname!=="/watchlist/")return;var k="oi.scroll"+location.pathname;
  window.addEventListener("pagehide",function(){try{sessionStorage.setItem(k,String(window.scrollY));
    sessionStorage.setItem("oi.ideas.at",location.pathname+location.search);}catch(e){}});
  window.addEventListener("pageshow",function(e){if(e.persisted)return;var y=0;try{y=+sessionStorage.getItem(k)||0;}catch(x){}
    if(y>0)window.scrollTo(0,y);});})();
//: NEVER A PANEL HIDDEN FOR GOOD: the asset's page's script failed, its visit undecided after 6 s — shown
setTimeout(function(){document.documentElement.classList.add("oi-visit");},6000);
//: A TAP SAYS AT ONCE THAT THE PAGE IS OPENING (Vincent, 2026-11-03: a page rendered on demand took seconds, the tap
//: showed nothing): the bar at the top, the link pressed — never on a new tab, a modifier, a link to the same page
document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("a[href]");
  if(!a||e.defaultPrevented||e.button||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||a.target||a.hasAttribute("download"))return;
  //: A BUTTON INSIDE A ROW'S LINK (⋯, a ⓘ: Portfolio mandate rev. 3) opens its own thing, never the page
  if(e.target.closest("button,[data-sheet],[data-palette]"))return;
  var u;try{u=new URL(a.href,location.href);}catch(x){return;}
  if(u.origin!==location.origin||(u.pathname===location.pathname&&u.search===location.search))return;
  document.documentElement.classList.add("oi-nav");a.classList.add("oi-pressed");});
window.addEventListener("pageshow",function(){document.documentElement.classList.remove("oi-nav");
  document.querySelectorAll(".oi-pressed").forEach(function(a){a.classList.remove("oi-pressed");});});
//: THE PRICES KEPT WARM WHILE THE TRADER BROWSES (Vincent, 2026-11-03: an asset's page waited a second on Testnet's
//: prices): a page with markets or an asset's panel asks the desk now and every 15 s while seen and used, never after
//: two idle minutes — the desk reads at most once in that time, in the background (Vincent, 2026-11-21: « un
//: rafraîchissement toutes les 15 secondes […] sans requêtes qui s'accumulent »): ONE ASK AT A TIME, the next only once the
//: last one answered or failed
(function(){var P=document.getElementById("oiprep");if(!P&&!document.querySelector('a[href^="/asset/"]'))return;
  var url="/api/warm"+(P&&P.dataset.coin?"?coin="+encodeURIComponent(P.dataset.coin):""),used=Date.now(),busy=false;
  ["touchstart","scroll","click","keydown"].forEach(function(k){addEventListener(k,function(){used=Date.now();},{passive:true});});
  function ask(){if(busy||document.visibilityState!=="visible"||Date.now()-used>120000)return;busy=true;
    fetch(url,{cache:"no-store"}).catch(function(){}).then(function(){busy=false;});}
  ask();setInterval(ask,15000);})();
//: AN ASSET READ AHEAD WHILE A POINTER RESTS ON ITS LINK (Vincent, 2026-11-15: « le préchargement borné »): after 80 ms
//: of rest, or at a touch — one asset at a time, each at most once in 10 s, never the asset already in view; the desk's
//: own pace bounds the rest (`warm_job`: a read at most every few seconds). Reads only
(function(){var seen={},busy=false,t=null,P=document.getElementById("oiprep"),here=P&&P.dataset.coin;
  function link(e){return e.target.closest&&e.target.closest('a[href^="/asset/"]');}
  function coin(a){var r=a.closest("[data-coin]");return r?r.dataset.coin:null;}
  function ask(c){if(!c||c===here||busy||Date.now()-(seen[c]||0)<10000)return;seen[c]=Date.now();busy=true;
    fetch("/api/warm?coin="+encodeURIComponent(c),{cache:"no-store"}).catch(function(){}).then(function(){busy=false;});}
  document.addEventListener("pointerover",function(e){var a=link(e);if(!a||e.pointerType==="touch")return;
    clearTimeout(t);var c=coin(a);t=setTimeout(function(){ask(c);},80);});
  document.addEventListener("pointerout",function(e){var a=link(e);if(a&&!(e.relatedTarget&&a.contains(e.relatedTarget)))clearTimeout(t);});
  document.addEventListener("touchstart",function(e){var a=link(e);if(a)ask(coin(a));},{passive:true});})();
//: A PRESS ON THE ASSET'S PANEL WORKS VISIBLY (Vincent, 2026-11-03: « Review order » showed nothing for seconds, and
//: its refusal was said in the panel, off the phone's screen): the panel's button and its twin at the bottom busy while
//: the desk answers; a refusal said above the bottom button too
(function(){var P=document.getElementById("oiprep");if(!P||!P.querySelector(".go"))return;
  //: THE PANEL'S BUTTON READ EACH TIME: the preparation's answers replace the panel in place (2026-11-03)
  function G(){return P.querySelector(".go");}
  var K=document.querySelector(".adock"),KB=K&&K.querySelector("button"),pressed=false;
  //: THE BLOCK'S OWN BUTTON ONLY: the bottom one is a navigation (manual trade mandate §0octies, A), never under way
  function mark(on){[G()].forEach(function(b){if(!b)return;if(on)b.setAttribute("aria-busy","true");else b.removeAttribute("aria-busy");});}
  document.addEventListener("click",function(e){var g=G();if(!g||g.disabled)return;
    if(e.target.closest&&e.target.closest("#oiprep .go")===g){pressed=true;mark(true);}},true);
  new MutationObserver(function(){var g=G();if(!pressed||!g||g.disabled)return;pressed=false;mark(false);
    var say=P.querySelector(".why"),t=say?say.textContent:"";if(!K)return;var k=K.querySelector(".why");
    if(!k){k=document.createElement("div");k.className="why";K.prepend(k);}k.textContent=t;})
    .observe(P,{attributes:true,childList:true,subtree:true,attributeFilter:["disabled"]});})();
//: THE SKELETON'S HELPER (the design system's, 2026-10-14): the value in place of its skeleton, or « — » on a failure
window.oiSk={done:function(e){e.classList.remove("oi-sk");e.removeAttribute("aria-busy");},
  fill:function(e,html,cls){oiSk.done(e);e.innerHTML=html;(cls||"").split(" ").forEach(function(c){if(c)e.classList.add(c);});},
  fail:function(e,text){oiSk.done(e);e.classList.add("abs");e.textContent=text||"\u2014";}};
//: POSITIONING THE SPOT CACHE DID NOT HOLD (2026-10-14): read here from the public venues, the server's definitions
//: (`spot.live`): CVD 24h, the six 4h candles closed, Σ (2 × taker buy quote − quote volume), its share of the volume;
//: OB depth ±5%, (bids − asks) ÷ (bids + asks) within 5% of each venue's own mid, the venues summed
(function(){
//: BINANCE'S DEEPEST BOOK (`spot.live.DEPTH`: weight 250, one a page opened, against 6,000 a minute an IP)
var H4=14400000,BOOK={"binance-spot":"https://data-api.binance.vision/api/v3/depth?symbol=%s&limit=5000",
  "coinbase":"https://api.exchange.coinbase.com/products/%s/book?level=2"};
function sg(x){return x<0?"\u2212":x>0?"+":"";}
function r0(x){return (x<0?-1:1)*Math.round(Math.abs(x));}
//: ONE DECIMAL, ROUNDED AS THE SERVER ROUNDS (Python's Decimal.quantize: half to even; Codex on 2e1727df: −1.95 read
//: −1.9 here, −2.0 there, two answers for one share) — the half judged within a float's noise
function qn(x,n){var k=Math.pow(10,n),y=x*k,f=Math.floor(y),d=y-f;return (Math.abs(d-0.5)<1e-9?(f%2===0?f:f+1):Math.round(y))/k;}
function q1(x){return qn(x,1);}
//: A CVD'S SHARE OF ITS VOLUME AS MARKETS WRITES IT (`columns.value_text`, « spot_cvd_pct »; audit of 2026-11-21):
//: signed, one decimal; under 0.05 two decimals, « 0.00% » without a sign once it rounds to nothing
//: ITS TWO DECIMALS HALF TO EVEN TOO (Codex review of a2a2fef9: 0.045 read +0.05 here, +0.04 there)
function shr(x){var q=q1(x);if(q===0&&x!==0){var r=qn(x,2);return r===0?"0.00%":sg(x)+Math.abs(r).toFixed(2)+"%";}
  return sg(x)+Math.abs(q).toFixed(1)+"%";}
function tone(x){return x>0?"pos":x<0?"neg":"";}
function msig(x){var a=Math.abs(x),u=[["B",1e9],["M",1e6],["K",1e3]];
  for(var i=0;i<3;i++)if(a>=u[i][1]){var q=Math.round(a/u[i][1]*10)/10;
    if(q>=1000&&i>0){i--;q=Math.round(a/u[i][1]*10)/10;}return sg(x)+"$"+q.toFixed(1)+u[i][0];}
  //: UNDER A THOUSAND, THE UNIT ON THE ROUNDED VALUE TOO, as `market.money_signed`: $999.5 is « $1.0K », never « $1000 »
  var r=Math.round(a);return sg(x)+"$"+(r>=1000?(Math.round(a/100)/10).toFixed(1)+"K":r);}
function getj(u){return fetch(u).then(function(r){if(!r.ok)throw r.status;return r.json();});}
function cvd(rows,now){var k=rows.filter(function(x){return +x[0]+H4<=now;}).slice(-6);
  if(k.length<6)return null;for(var i=1;i<6;i++)if(+k[i][0]-+k[i-1][0]!==H4)return null;
  var usd=0,vol=0;k.forEach(function(x){usd+=2*(+x[10])-(+x[7]);vol+=+x[7];});return {usd:usd,vol:vol,end:+k[5][0]+H4};}
//: A BOOK SHORT OF ±5 % ON EITHER SIDE: null, left out (`spot.live.band`) — never a narrower band read as ±5 %
function band(k){if(!k.bids.length||!k.asks.length)return null;var mid=(+k.bids[0][0]+ +k.asks[0][0])/2,b=0,a=0;
  if(Math.min.apply(null,k.bids.map(function(l){return +l[0];}))>mid*0.95||
     Math.max.apply(null,k.asks.map(function(l){return +l[0];}))<mid*1.05)return null;
  k.bids.forEach(function(l){if(+l[0]>=mid*0.95)b+=l[0]*l[1];});k.asks.forEach(function(l){if(+l[0]<=mid*1.05)a+=l[0]*l[1];});
  return [b,a];}
//: A QUESTION'S INTERPRETATION AT THE VALUE OF THE MOMENT (framing 61, §2): the words of each outcome written by the
//: server from the one rule (`readings`, `asset_page._live`), the one this value gives picked here — ≥ its cut « up »,
//: ≤ −cut « down », else « flat »; « fail » when the read failed (`x` null) or `ok` refuses this line's crossing — its
//: blurred placeholder until then, never « Not available » before
function oiIQ(kind,x,pick){document.querySelectorAll('[data-iq="'+kind+'"]').forEach(function(s){
  var c=+s.dataset.cut||0,o=pick?pick(s):null,
    k=x===null||x===undefined?"fail":o?o:x>0&&x>=c?"up":x<0&&x<=-c?"down":"flat",
    w=s.dataset[k],t=s.querySelector(".w");if(!w||!t)return;
  oiSk.done(t);t.textContent=w;s.classList.remove("na","usual","hot");s.classList.add(s.dataset[k+"Tone"]||"usual");
  //: « NOTHING UNUSUAL » WAITING FOR THIS READ (its period's, every period's for a fixed line): removed when the line
  //: turns notable or the read fails; else this read is done, and the line shows once none is left
  document.querySelectorAll(".dquiet"+(s.dataset.p?'[data-p="'+s.dataset.p+'"]':"")).forEach(function(q){
    if(s.dataset[k+"Tone"]==="hot"||k==="fail"||k==="thin"){q.remove();return;}
    if(!q.dataset.wait)return;var left=q.dataset.wait.split(" ").filter(function(x){return x&&x!==kind;});
    q.dataset.wait=left.join(" ");if(!left.length)q.hidden=false;});});}
//: A DOLLAR AMOUNT AS `msig` SHOWS IT: one decimal of its B, M or K, else whole
function money(x){var a=Math.abs(x),u=[1e9,1e6,1e3];for(var i=0;i<3;i++)if(a>=u[i])return (x<0?-1:1)*Math.round(a/u[i]*10)/10*u[i];
  return (x<0?-1:1)*Math.round(a);}
window.oiSpot={cvd:cvd,band:band,msig:msig,iq:oiIQ,money:money,share:shr,book:BOOK};
document.querySelectorAll('[data-sk="cvd"]').forEach(function(e){
  getj("https://data-api.binance.vision/api/v3/klines?symbol="+encodeURIComponent(e.dataset.pair)+"&interval=4h&limit=8").then(function(rows){
    var c=cvd(rows,Date.now());if(!c)throw 0;var sh=c.vol>0?c.usd/c.vol*100:null,s=sh===null?null:r0(sh);
    //: DATA'S DETAIL (`data-dq`) SAYS THE SHARE SIGNED IN THE GREY ASIDE BEFORE ITS SIGNED DOLLARS, as its server rows
    var dq=e.hasAttribute("data-dq"),as=e.previousElementSibling;
    //: ONE DECIMAL, AS THE SERVER WRITES IT (`columns.pct`; fourth review)
    if(dq&&as&&sh!==null)as.textContent=shr(sh)+" of vol.";
    oiSk.fill(e,msig(c.usd)+(s===null||dq?"":" <em>"+sg(s)+Math.abs(s)+"% of volume</em>"),tone(c.usd));
    //: THE VOLUME THE SHARE IS OF, ITS OWN (`asset_page`, `data-svol`; sixth review): one object, one figure
    document.querySelectorAll("[data-svol]").forEach(function(v){oiSk.fill(v,msig(c.vol).replace("+",""));});
    //: CROSSED WITH THE PERPS' SHARE ONLY OVER THE SAME WINDOW (its end, `data-end`) AND ABOVE THE SPOT FLOOR
    //: UNDER THE SPOT FLOOR « too thin to read » (read, usual); WINDOWS NOT ENDING TOGETHER, not crossed: « fail »
    //: THE SHARE AS SHOWN, one decimal (lot 2, fifth review: thresholds judge the figure read)
    //: THE SPOT FLOOR ON THE VOLUME AS SHOWN (`money`, msig's rounding; lot 2, seventh review), as the server judges it
    oiIQ("cvd",sh===null?null:q1(sh),function(q){return money(c.vol)<(+q.dataset.floor||0)?"thin":c.end!==+q.dataset.end?"fail":null;});
  }).catch(function(){oiSk.fail(e,e.dataset.fail||"\u2014 not read");oiIQ("cvd",null);
    document.querySelectorAll("[data-svol].oi-sk").forEach(function(v){oiSk.fail(v,v.dataset.fail);});});});
document.querySelectorAll('[data-sk="book"]').forEach(function(e){
  var v=e.dataset.books.split(" ").map(function(x){var i=x.indexOf(":");return [x.slice(0,i),x.slice(i+1)];});
  Promise.all(v.map(function(x){if(!BOOK[x[0]])throw 0;return getj(BOOK[x[0]].replace("%s",encodeURIComponent(x[1])));})).then(function(bs){
    var b=0,a=0;bs.forEach(function(k){var s=band(k);if(!s)return;b+=s[0];a+=s[1];});if(!(b+a>0))throw 0;
    var im=Math.round((b-a)/(b+a)*1e4)/1e4,p=r0(im*100);oiSk.fill(e,sg(p)+Math.abs(p)+"%",tone(im));
    //: THE BOOK'S SIDE IN WORDS, as its value shows it (the % said, its sign)
    oiIQ("book",p);
  }).catch(function(){oiSk.fail(e,e.dataset.fail||"\u2014 not read");oiIQ("book",null);});});
})();
(function(){
var last={main:null,test:null},tickAt={main:{},test:{}};
//: THE ORDER NETWORK'S PRICES AT ONCE (Vincent, 2026-11-15: « Le prix initial doit être récent, horodaté, issu du bon
//: réseau et conserver sa définition actuelle. Aucun repli silencieux vers Mainnet. »): the mids the desk read for this
//: page (`window.oiNow`, `ui.seed_script`), dated by their read (`seedAt`) until the stream confirms each; one never
//: confirmed is withdrawn 30 s after its read (« — »): two cycles of the display (`ui.SEED_MS`; Vincent, 2026-11-21:
//: refreshed every 15 s, a read served up to 15 s old). The desk's clock against the browser's (`skew`)
var seedAt={main:{},test:{}},skew=0,SEED_MS=30000,N=window.oiNow;
//: THE DESK'S « NOW » IS THE PAGE'S FIRST BYTE, NOT THIS SCRIPT'S RUN: the page's transfer never lengthens a price's life
//: AN EXPIRED PRICE NEVER PAINTED (Codex's adversarial review of 2fbbbf11: a script running past the deadline painted it)
if(N&&N.mids&&last.hasOwnProperty(N.net)){var nav=performance.getEntriesByType&&performance.getEntriesByType("navigation")[0],
    since=nav&&nav.responseStart>0?Math.max(0,performance.now()-nav.responseStart):0;
  skew=Date.now()-since-N.now;
  if(Date.now()-skew-N.at<=SEED_MS){last[N.net]=Object.assign({},N.mids);
    Object.keys(N.mids).forEach(function(c){seedAt[N.net][c]=N.at;});}}
//: A PART DRAWN AGAIN READS THE LAST PRICE AT ONCE (2026-11-03: the panel's Entry and the header never two prices)
window.oiRepaint=function(){aged();["main","test"].forEach(function(k){if(last[k])upd(k,last[k]);});};
function dec(x){x=Math.abs(x);if(!x)return 2;var e=Math.floor(Math.log10(x));return Math.max(0,Math.min(6,4-e));}
function money(x){var d=dec(x);return "$"+x.toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});}
//: A PRICE FOLLOWS ITS OWN BLOCK'S NETWORK (Vincent, 2026-11-14): an idea's Mainnet price sits inside the page's Testnet
//: block — the nearest block names its network, never an outer one
function own(r,sel){return [].filter.call(r.querySelectorAll(sel),function(e){return e.parentNode.closest("[data-net]")===r;});}
function upd(net,mids){document.querySelectorAll('[data-net="'+net+'"]').forEach(function(r){
  var v=mids[r.dataset.coin];if(v===undefined)return;var p=+v;
  var sa=seedAt[net][r.dataset.coin];
  own(r,"[data-px]").forEach(function(e){e.textContent=money(p);oiSk.done(e);e.classList.remove("abs");
    if(sa){e.setAttribute("data-seed","");e.setAttribute("data-at",sa);}else{e.removeAttribute("data-seed");e.removeAttribute("data-at");}});
  own(r,"[data-fig]").forEach(function(f){
  var sh=r.dataset.side==="short";
  if(r.dataset.kind==="plan"){var s=+r.dataset.stop,t=+r.dataset.target;
    var pre=f.hasAttribute("data-bare")?"":"RR ";
    f.textContent=sh?(p<s?pre+((p-t)/(s-p)).toFixed(1):pre+"—"):(p>s?pre+((t-p)/(p-s)).toFixed(1):pre+"—");}
  else if(r.dataset.kind==="position"){var e=+r.dataset.entry,c=(sh?-1:1)*(p/e-1)*100;
    f.textContent=(c>0?"+":c<0?"−":"")+Math.abs(c).toFixed(2)+"%";
    f.classList.toggle("pos",c>0);f.classList.toggle("neg",c<0);}});
  //: THE DISTANCE TO THE STOP FOLLOWS THE PRICE TOO (2026-10-13, the trade page's Signal line)
  if(r.dataset.kind==="plan")own(r,"[data-stopd]").forEach(function(e){var s=+r.dataset.stop,
    d=(r.dataset.side==="short"?s-p:p-s)/p;e.textContent=d>0?"stop −"+(d*100).toFixed(1)+"%":"stop —";});
});}
function held(net,mids){document.querySelectorAll('[data-kind="held"][data-net="'+net+'"]').forEach(function(b){
  var v=mids[b.dataset.coin];if(v===undefined)return;var pnl=(+v-b.dataset.entry)*b.dataset.size,k=+b.dataset.risk;
  var r=b.querySelector("[data-r]");
  //: EVERY P&L OF THE POSITION, toned, and its value at the price now (Portfolio mandate rev. 3 §1.3)
  //: ITS SIGN AND ITS COLOUR BY THE CENTS SHOWN (Vincent, 2026-11-10: « +$0.00 » in red): $0.00 is no gain, no loss;
  //: the figure's own tone, or the row's value that holds it
  var ct=Math.round(pnl*100);
  b.querySelectorAll("[data-pnl]").forEach(function(q){q.textContent=(ct>0?"+":ct<0?"−":"")+"$"+(Math.abs(ct)/100).toFixed(2);
    var tn=q.hasAttribute("data-tone")?q:(q.parentNode&&q.parentNode.tagName==="B"?q.parentNode:null);
    if(tn){tn.classList.toggle("pos",ct>0);tn.classList.toggle("neg",ct<0);}});
  b.querySelectorAll("[data-val]").forEach(function(e){e.textContent="$"+Math.abs(v*b.dataset.size).toLocaleString("en-US",
    {minimumFractionDigits:2,maximumFractionDigits:2});});
  if(r&&k>0){var x=pnl/k;r.textContent=(x>0?"+":x<0?"−":"")+Math.abs(x).toFixed(1)+"R";}
  //: THE PERCENT IS HYPERLIQUID'S ROE (Vincent, 2026-11-10): the price's move times the leverage; none without it
  var lv=+b.dataset.lev;if(lv)b.querySelectorAll("[data-pct]").forEach(function(g){var c=(+v/b.dataset.entry-1)*100*(b.dataset.size<0?-1:1)*lv;
    g.textContent=(c>0?"+":c<0?"−":"")+Math.abs(c).toFixed(1)+"%";
    if(g.hasAttribute("data-tone")){g.classList.toggle("pos",c>0);g.classList.toggle("neg",c<0);}});
  b.classList.toggle("loss",ct<0);});}
//: THE ASSET IN VIEW, ITS OWN TICKS (Vincent, 2026-11-15: « le prix immédiat et vivant »): beside `allMids` (a frame every
//: 5 s or so), its own context (`activeAssetCtx`, about one a second) on each network the page shows it on — its
//: `midPx`, the book's mid, `allMids`' definition; an `allMids` frame never takes a fresher tick of it back
function focus(net){var P=document.getElementById("oiprep"),c=P&&P.dataset.coin;
  return c&&document.querySelector('[data-net="'+net+'"][data-coin="'+c+'"]')?[c]:[];}
function got(net,mids){Object.keys(mids).forEach(function(c){delete seedAt[net][c];});upd(net,mids);held(net,mids);document.dispatchEvent(new CustomEvent("oi-mid",{detail:{net:net,mids:mids}}));}
//: A BUILDER'S MARKET'S PRICE FROM ITS OWN DEX (lot H3; scene S-A rehearsal, 2026-11-19: Portfolio's « Entry → Mark »
//: « — » for a `scpe:` position): Hyperliquid's `allMids` is per dex — Hyperliquid's own, then each builder's dex a row
//: of the page names (`{type:"allMids",dex:"scpe"}`), asked once each, a part drawn later asking its own; one dex's
//: frame never takes another's prices away
var WSO={},DX={main:{},test:{}};
//: A READ POSTED ON THE NETWORK'S STREAM (Hyperliquid's WebSocket `post`, « requests that you can normally post through
//: the HTTP API »; Fable's lever W, 2026-11-24: its HTTP API answers HTTP/1.1 only, the browser six connections a host —
//: the after-gesture round of N reads ⌈N/6⌉ waves, 1.0 s before « Cancelled »): one socket, every read in flight at
//: once, each answer matched by its id. Its answer the read's own `data`; an error answered (« 429 Too Many Requests »),
//: refused; not answered within `ms`, the socket not open or closed meanwhile, null or « late » — the caller reads it
//: by fetch, as before
var PEND={},PID=0;
window.oiWsPost=function(net,body,ms){var ws=WSO[net];if(!ws||!ws.oiOpen||ws.readyState!==1)return null;
  return new Promise(function(ok,ko){var id=++PID,t=setTimeout(function(){delete PEND[id];ko("late");},ms);
    PEND[id]={ok:ok,ko:ko,t:t,ws:ws};
    try{ws.send(JSON.stringify({method:"post",id:id,request:{type:"info",payload:body}}));}
    catch(e){clearTimeout(t);delete PEND[id];ko("closed");}});};
function posted(ws,d){var q=d&&PEND[d.id];if(!q||q.ws!==ws)return;delete PEND[d.id];clearTimeout(q.t);var r=d.response||{};
  if(r.type==="info"&&r.payload&&typeof r.payload==="object"&&"data" in r.payload)q.ok(r.payload.data);
  else q.ko(r.type==="error"?"refused "+String(r.payload):"unread");}
function dexes(net){var o={};[].forEach.call(document.querySelectorAll('[data-net="'+net+'"][data-coin*=":"]'),function(e){
  o[e.dataset.coin.split(":")[0]]=1;});return Object.keys(o);}
function subDex(net){var ws=WSO[net];if(!ws||!ws.oiOpen)return;dexes(net).forEach(function(x){if(DX[net][x])return;DX[net][x]=1;
  ws.send(JSON.stringify({method:"subscribe",subscription:{type:"allMids",dex:x}}));});}
function stream(net,url){var ws;try{ws=new WebSocket(url);}catch(e){return;}WSO[net]=ws;DX[net]={};
  ws.onopen=function(){ws.oiOpen=true;ws.send(JSON.stringify({method:"subscribe",subscription:{type:"allMids"}}));subDex(net);
    focus(net).forEach(function(c){ws.send(JSON.stringify({method:"subscribe",subscription:{type:"activeAssetCtx",coin:c}}));});};
  ws.onmessage=function(m){try{var d=JSON.parse(m.data);
    if(d.channel==="post"){posted(ws,d.data);return;}
    if(d.channel==="allMids"){var x=Object.assign({},d.data.mids),t=Date.now();
      Object.keys(tickAt[net]).forEach(function(c){if(x[c]!==undefined&&t-tickAt[net][c]<4000&&last[net]&&last[net][c]!==undefined)
        x[c]=last[net][c];});
      last[net]=Object.assign({},last[net]||{},x);got(net,x);}
    else if(d.channel==="activeAssetCtx"&&d.data&&d.data.ctx&&d.data.ctx.midPx!=null){var one={};one[d.data.coin]=d.data.ctx.midPx;
      tickAt[net][d.data.coin]=Date.now();last[net]=Object.assign({},last[net]||{},one);got(net,one);}}catch(e){}};
  ws.onclose=function(){Object.keys(PEND).forEach(function(id){var q=PEND[id];if(q.ws!==ws)return;delete PEND[id];
      clearTimeout(q.t);q.ko("closed");});
    setTimeout(function(){stream(net,url);},5000);};}
//: A PRICE READ BY THE DESK, NEVER CONFIRMED BY THE STREAM 30 s AFTER ITS READ: withdrawn, « — », and forgotten
function aged(){var now=Date.now()-skew;
  ["main","test"].forEach(function(net){Object.keys(seedAt[net]).forEach(function(c){
    if(now-seedAt[net][c]>SEED_MS){delete seedAt[net][c];if(last[net])delete last[net][c];}});});
  document.querySelectorAll("[data-px][data-seed]").forEach(function(e){if(now-(+e.getAttribute("data-at"))>SEED_MS){
    e.removeAttribute("data-seed");e.removeAttribute("data-at");oiSk.fail(e);}});}
setInterval(aged,1000);aged();
if(N&&last[N.net]){upd(N.net,last[N.net]);held(N.net,last[N.net]);}
//: A PRICE THE SERVER LACKED AND NO TICK BROUGHT within 15 s: « — », as before (2026-10-14)
//: EACH NETWORK'S STREAM OPENED ONCE ITS PRICES ARE ON THE PAGE — at load, and again for a part put in place later (an
//: asset's Markets column read apart; Codex's review: its other network's rows had no stream): `oiLive`, idempotent;
//: each call gives the skeletons then on the page their own 15 s
var ON={},WS={main:"wss://api.hyperliquid.xyz/ws",test:"wss://api.hyperliquid-testnet.xyz/ws"};
//: EACH SKELETON ITS OWN 15 s (Codex's review: a timer reading the page when it fired withdrew a column put in place at
//: 14 s a second later): those then on the page and not yet timed, each failed only if still waiting
function timed(){var mine=[].filter.call(document.querySelectorAll("[data-px].oi-sk"),function(e){if(e.oiTimed)return false;e.oiTimed=1;return true;});
  if(mine.length)setTimeout(function(){mine.forEach(function(e){if(e.isConnected&&e.classList.contains("oi-sk"))oiSk.fail(e);});},15000);}
function live(){["main","test"].forEach(function(n){if(!ON[n]&&document.querySelector('[data-net="'+n+'"]')){ON[n]=1;stream(n,WS[n]);}
  subDex(n);});timed();}
//: AND EVERY SKELETON A REDRAW BRINGS (Codex's review: a column sorted or scrolled drew new ones no timer held), once
var LATE=false;if(window.MutationObserver)new MutationObserver(function(){if(LATE)return;LATE=true;
  requestAnimationFrame(function(){LATE=false;timed();});}).observe(document.body,{childList:true,subtree:true});
window.oiLive=function(){live();window.oiRepaint();};
live();
function tick(){var n=document.getElementById("nextscan");if(!n)return;var at=+n.dataset.at,m=Math.max(0,Math.floor((at-Date.now())/60000));
  n.textContent="Next scan in "+(m>=60?Math.floor(m/60)+" h "+String(m%60).padStart(2,"0")+" min":m+" min");}
tick();setInterval(tick,30000);
//: THE NEXT CAPTURE'S COUNTDOWN on Markets (manual trade process, lot 0): « next in 2:41 », every second
function cap(){var n=document.getElementById("nextcap");if(!n)return;var s=Math.max(0,Math.floor((+n.dataset.at-Date.now())/1000));
  n.textContent=Math.floor(s/60)+":"+String(s%60).padStart(2,"0");}
cap();setInterval(cap,1000);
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
//: A PAGE THAT NAMES ITS VERSION (`data-served`, the Home) is compared by it: its scripts have changed it since
function sent(x){var m=x.querySelector("[data-served]");return m?m.dataset.served:x.innerHTML;}
var pg=document.querySelector(".page"),served=pg?sent(pg):null;
//: THE TAB IT WAS OPENED FROM (revue 52, 2026-11-10): an asset's page lights the last tab page seen, Markets or
//: Portfolio — never Markets for a position opened from Portfolio
try{var tn=document.querySelector("nav.desk a.on"),here=tn?tn.textContent.trim():"";
  if(/^\/asset\//.test(location.pathname)){var was=sessionStorage.getItem("oi.tab");
    if(was&&was!==here)[].forEach.call(document.querySelectorAll("nav.desk a,nav.tabs a"),function(a){
      a.classList.toggle("on",a.textContent.trim()===was);});}
  else if(here==="Home"||here==="Markets"||here==="Portfolio")sessionStorage.setItem("oi.tab",here);}catch(x){}
//: THE RISK PROFILE AS SAVED, NOW (Vincent, 2026-11-10: « il ne s'enlève pas automatiquement une fois que j'ai rempli
//: les trois étapes »): the page is the minute's render — its card « Risk profile · N of 3 » and its green dots are
//: read again from the Profile at once, and after each refresh in place; complete, they go
//: A DESKTOP'S TABS (the mockups validated by Vincent, 2026-11-10, § 1): the one chosen stays through the refresh in
//: place and the visit (`sessionStorage`), the first otherwise; a phone shows every section in its one list
function tabs(k){document.querySelectorAll("[data-tabs]").forEach(function(t){var n=t.dataset.tabs,w=k;
  if(!w)try{w=sessionStorage.getItem("oi."+n);}catch(e){}
  var bs=[].slice.call(t.querySelectorAll("[data-t]")),on=bs.some(function(b){return b.dataset.t===w;})?w:bs[0].dataset.t;
  bs.forEach(function(b){b.setAttribute("aria-selected",b.dataset.t===on?"true":"false");});
  [].forEach.call(t.parentNode.children,function(x){if(x.hasAttribute("data-"+n))x.classList.toggle("on",x.getAttribute("data-"+n)===on);});});}
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("[data-tabs] [data-t]");if(!b)return;
  try{sessionStorage.setItem("oi."+b.parentNode.dataset.tabs,b.dataset.t);}catch(x){}tabs(b.dataset.t);});
tabs();
//: THE RISK PROFILE'S DOTS ONLY: the history's « New » dots (`DOT_JS`, `[data-oi-new]`) keep their own logic
function steps(){var c=document.querySelector("a.rkal.jnal"),R=".odot:not([data-oi-new])",ds=[].slice.call(document.querySelectorAll(R));
  [].forEach.call(document.querySelectorAll("template"),function(t){ds=ds.concat([].slice.call(t.content.querySelectorAll(R)));});
  if(!c&&!ds.length)return;
  fetch("/api/profile/steps",{cache:"no-store"}).then(function(r){if(!r.ok)throw r.status;return r.json();}).then(function(j){
    var n=j&&j.steps;if(typeof n!=="number")return;
    //: THE ACCOUNT'S STATE ON THE SAME LINE STAYS
    if(n>=3){var st=c&&c.querySelector("[role=status]");if(st){var d=document.createElement("div");d.className=c.className;d.appendChild(st);c.replaceWith(d);}else if(c)c.remove();ds.forEach(function(d){d.remove();});return;}
    var s=c&&c.querySelector("i");if(s)s.textContent=n+" of 3";}).catch(function(){});}
steps();
//: A MENU OPEN HOLDS IT TOO (Vincent's test, 2026-11-03: a column being made, lost to the minute's reload): Markets'
//: menus and sheets (`.cpop`), whatever page holds them
//: NOR A LINE'S PRICE WINDOW OR REVIEW, NOR A GESTURE UNDER WAY (the review of framing 74's parts: Portfolio's lines
//: swapped from under an open window, its Confirm then on a line no longer drawn)
//: NOR WHILE A WALLET IS ASKED OR ABOUT TO BE (Connect's and Enable trading's windows, Disable's row)
function again(){if(document.querySelector("[data-still],.cpop,.cscrim,.oitip,.kpal,.em.pm,.wz,.oiconn,.arows.asked")
    ||document.documentElement.hasAttribute("data-oi-gesture"))return setTimeout(again,60000);
  fetch(location.href,{cache:"no-store"}).then(function(r){if(!r.ok)throw r.status;return r.text();}).then(function(t){
    var nw=new DOMParser().parseFromString(t,"text/html").querySelector(".page");
    if(!nw||!pg||sent(nw)===served)return;
    //: A PAGE THAT DRAWS ITS OWN NEW VERSION (Strategies › Ideas, mandate §3.4): it takes it, its filters and scroll kept
    try{if(window.oiInPlace&&window.oiInPlace(nw)){served=sent(nw);tabs();if(window.oiPfDraw)window.oiPfDraw();if(window.oiNewDraw)window.oiNewDraw();
      ["main","test"].forEach(function(k){if(last[k]){upd(k,last[k]);held(k,last[k]);}});return;}}catch(e){}
    //: MARKETS' NEW FIGURES DRAWN IN PLACE (Vincent's test, 2026-11-03): its columns' rows loaded and the scroll kept
    var od=nw.querySelector("#oidata");
    //: the capture's line only — the global filters are the page's own, drawn from the setting it holds (lot L3)
    if(od&&window.oiColumns&&window.oiColumns.refresh){served=nw.innerHTML;var rh=nw.querySelector(".rhead .cap"),mh=pg.querySelector(".rhead .cap");
      if(rh&&mh)mh.outerHTML=rh.outerHTML;try{window.oiColumns.refresh(JSON.parse(od.textContent));}catch(e){}
      ["main","test"].forEach(function(k){if(last[k])upd(k,last[k]);});tick();return;}
    if(nw.innerHTML.indexOf("<script")>=0){location.reload();return;}
    served=nw.innerHTML;pg.innerHTML=served;steps();tabs();if(window.oiPfDraw)window.oiPfDraw();if(window.oiNewDraw)window.oiNewDraw();
    ["main","test"].forEach(function(k){if(last[k]){upd(k,last[k]);held(k,last[k]);}});tick();fund();
  }).catch(function(){}).then(function(){setTimeout(again,60000);});}
//: AN ASSET'S PAGE NEVER RELOADS EITHER (independent review of 1616b18b): it reads its own view in place each minute
if(!document.querySelector("[data-still]")&&!document.getElementById("oidecide")&&!document.getElementById("oiprep")
   &&!/^\/trade\//.test(location.pathname))
  setTimeout(again,60000);
})();
//: ONE ⓘ, ONE SHEET, ONE TOAST (Portfolio mandate §0ter.4), Markets' grammar: a ⓘ (`ui.info`) says its one line under
//: it, closed by any tap outside; a button `data-sheet` opens its `<template>` (`ui.sheet`) — a bottom sheet on a phone,
//: a panel under the button on a desktop —, closed by its scrim, a tap outside or Escape; `oiUI.toast` the asset page's
(function(){var P=null,S=null,T=null;
//: A SHEET IS A MODAL DIALOG FOR THE KEYBOARD TOO (revue 52): focus inside when it opens, back on its button when it shuts
var FB=null;
function shut(){if(P){P.remove();P=null;if(FB&&document.contains(FB))FB.focus();FB=null;}if(S){S.remove();S=null;}if(T){T.remove();T=null;}}
function focusIn(){if(!P)return;var f=P.querySelector("input,select,textarea,button,a[href]");if(f)f.focus({preventScroll:true});}
function sheet(b){var t=document.getElementById(b.dataset.sheet);if(!t)return;shut();FB=b;P=document.createElement("div");
  P.className="cpop";P.dataset.of=b.dataset.sheet;P.setAttribute("role","dialog");P.setAttribute("aria-modal","true");P.setAttribute("aria-label",t.dataset.title||t.dataset.label||"");
  P.innerHTML=(t.dataset.title?'<div class="ph3">'+t.dataset.title+"</div>":"")+t.innerHTML;
  var F=document.fullscreenElement||document.webkitFullscreenElement,H=F||document.body;
  if(window.innerWidth<900&&!b.hasAttribute("data-anchor")){S=document.createElement("div");S.className="cscrim";H.appendChild(S);
    P.classList.add("sheet");H.appendChild(P);focusIn();return;}
  //: UNDER ITS BUTTON, ITS RIGHT EDGE ON THE BUTTON'S — ITS LEFT EDGE WITH `data-anchor="left"` (the chart bar's menus,
  //: TradingView's); IN THE ELEMENT SHOWN FULLSCREEN, fixed there (framing 106, lot 2: the chart's own fullscreen)
  var r=b.getBoundingClientRect(),
      sx=F?0:window.scrollX,sy=F?0:window.scrollY;H.appendChild(P);if(F)P.style.position="fixed";var w=P.offsetWidth;
  P.style.top=(sy+r.bottom+4)+"px";P.style.left=Math.max(8,Math.min(sx+(b.dataset.anchor==="left"||b.hasAttribute("data-left")||b.dataset.sheet==="oipos"?r.left:r.right-w),sx+innerWidth-w-8))+"px";focusIn();}
function tip(b){shut();T=document.createElement("div");T.className="oitip";T.setAttribute("role","tooltip");
  T.textContent=b.dataset.tip;document.body.appendChild(T);var r=b.getBoundingClientRect(),w=T.offsetWidth;
  T.style.top=(window.scrollY+r.bottom+6)+"px";T.style.left=Math.max(8,Math.min(window.scrollX+r.left+r.width/2-w/2,window.scrollX+innerWidth-w-8))+"px";}
document.addEventListener("click",function(e){var x=e.target.closest&&e.target.closest(".oii,[data-sheet]");
  if(x&&(x===(P&&P.oiFrom)||x===(T&&T.oiFrom))){e.preventDefault();return shut();}
  if(x){e.preventDefault();if(x.dataset.sheet)sheet(x);else tip(x);if(P||T)(P||T).oiFrom=x;return;}
  if((P&&P.contains(e.target)&&!e.target.closest("[data-close]"))||(T&&T.contains(e.target)))return;shut();});
document.addEventListener("keydown",function(e){if(e.key==="Escape")shut();});
function toast(ok,title,line){var t=document.createElement("div");t.className="oitoast"+(ok?"":" no");t.setAttribute("role","status");
  t.innerHTML="<i></i><div><b></b><span></span></div>";t.querySelector("b").textContent=title;t.querySelector("span").textContent=line||"";
  document.body.appendChild(t);setTimeout(function(){t.classList.add("out");setTimeout(function(){t.remove();},400);},ok?4000:7000);}
//: ONE TOAST CARRIES THE WAIT, THEN THE OUTCOME (Vincent, 2026-11-18: « faire comprendre à l'utilisateur qu'une action est
//: en cours »; Hyperliquid's own pattern): its spinner and its words at once, turned in place into the outcome — never a
//: second toast; `end(ok, said)` says it, `drop()` removes it
function waiting(title){var t=document.createElement("div");t.className="oitoast wait";t.setAttribute("role","status");
  t.innerHTML="<i></i><div><b></b><span></span></div>";t.querySelector("b").textContent=title;document.body.appendChild(t);
  return {end:function(ok,said){t.className="oitoast"+(ok?"":" no");t.querySelector("b").textContent=said;placed(t);
    setTimeout(function(){t.classList.add("out");setTimeout(function(){t.remove();},400);},ok?4000:7000);},
    drop:function(){t.remove();}};}
window.oiUI={toast:toast,close:shut,waiting:waiting};
//: A TOAST NEVER COVERS THE TICKET'S BUTTONS (the Testnet rehearsal of 2026-11-18: « Cancelled » over « Place order » for
//: its four seconds; Vincent: a message never shifts an element — nor masks the action just used): any page's toast,
//: fixed, placed before it is painted where none of them is — on a desktop always beside the ticket, at the bottom (never
//: over it, wherever its buttons are, and never moved when its words change); on a phone at the top, else at the bottom
//: above the tabs — placed again when it turns into the outcome, the ticket redrawn under it
function placed(t){var P=document.getElementById("oiprep"),S=t.style;
  //: THE ACCOUNT'S LIST OPEN ON A DESKTOP (framing 74, lot 3: its lines carry gestures, criterion 8): beside it, never over it
  var L=innerWidth>=900&&document.querySelector('.cpop[data-of="oipos"]:not(.sheet)'),l=L&&L.getBoundingClientRect();
  if(l&&l.width&&l.left>=t.offsetWidth+48){S.right=(innerWidth-l.left+24)+"px";return;}
  if(!P)return;var p=P.getBoundingClientRect();
  if(innerWidth>=900&&p.width&&p.left>=t.offsetWidth+48){S.right=(innerWidth-p.left+24)+"px";return;}
  S.top=S.bottom="";
  var B=[].map.call(P.querySelectorAll("button,[data-menu]"),function(b){return b.getBoundingClientRect();})
    .filter(function(r){return r.width&&r.height;});
  function clear(){var r=t.getBoundingClientRect();
    return !B.some(function(b){return b.left<r.right&&b.right>r.left&&b.top<r.bottom&&b.bottom>r.top;});}
  if(clear())return;
  if(innerWidth<900){var n=document.querySelector("nav.tabs");S.top="auto";
    S.bottom=((n?n.getBoundingClientRect().height:0)+12)+"px";}else{S.bottom="auto";S.top="80px";}
  if(!clear()){S.top="";S.bottom="";}}
if(window.MutationObserver)new MutationObserver(function(ms){ms.forEach(function(m){[].forEach.call(m.addedNodes,function(n){
  if(n.classList&&n.classList.contains("oitoast"))placed(n);});});}).observe(document.body,{childList:true});
//: A DETOUR COMES BACK TO THE PAGE AS IT WAS (Vincent, 2026-11-16: « retrouver exactement l'idée consultée, sans
//: substitution »): a link marked `data-back`, when followed, carries in its `from` the address of the page it is followed
//: from — its idea, its column; that page then opens that idea or says it ended or was not found, never another.
//: HELD BEFORE ANY CLICK (Codex's review of 7d217c56: a context menu's or the keyboard's « Open in new tab » had no click
//: to complete it): written when the page is read, and again whenever a link is reached — a redraw's too
function backTo(a){try{var u=new URL(a.getAttribute("href"),location.href);
  u.searchParams.set("from",location.pathname+location.search);a.setAttribute("href",u.pathname+u.search);}catch(x){}}
function detour(e){var a=e.target.closest&&e.target.closest("a[data-back]");if(a)backTo(a);}
["click","auxclick","contextmenu","focusin","pointerdown","touchstart","dragstart"].forEach(function(k){
  document.addEventListener(k,detour,true);});
[].forEach.call(document.querySelectorAll("a[data-back]"),backTo);
//: SAVED, WHERE SET MY RISK LANDS (Portfolio mandate rev. 3 §1.5; revue 52: the page it was opened from), said once
try{if(sessionStorage.getItem("oiSaved")){sessionStorage.removeItem("oiSaved");
  setTimeout(function(){toast(true,"Saved","");},50);}}catch(x){}
//: PORTFOLIO'S PERIOD (Portfolio mandate rev. 3 §1.2): a chip sets it on the document, which outlives the minute's reload;
//: the change, the curve and Stats show the period set — 24H on a phone, 7D on a desktop until one is chosen
document.addEventListener("click",function(e){var c=e.target.closest&&e.target.closest(".pper [data-c]");
  if(c)document.documentElement.dataset.period=c.dataset.c;});})();
//: A SIGNED ACCOUNT READ BY ITS OWN BROWSER (trading plan, lot L5; mandate §4.3): a view of it — an asset's, its top
//: bar's — is asked as before; when the desk names the reads of the account it lacks (`reads`), the page makes them at
//: Hyperliquid (`info`) and asks again with them — the server never reads the account for a display. The reads the
//: last answer used are made first the next time; any other answer handed back as it came
//: HYPERLIQUID'S MINUTE IS THE BROWSER'S ADDRESS'S, NOT THE SERVER'S (Testnet session of 2026-11-23: its 429 answered
//: to every read, the reads asked again every 2 s): A 429 HOLDS THIS PAGE'S READS 10 s — none sent meanwhile, the view
//: refused at once —; A READ UNANSWERED IN 8 s ENDS (aborted); a first batch that fails ends the view, never a second
(function(){var USED={},INFO=null,HOLD=0;
window.oiReadHold=function(){return Math.max(HOLD-Date.now(),0);};
function one(b){var ac=window.AbortController?new AbortController():null,t=ac&&setTimeout(function(){ac.abort();},8000);
  return fetch(INFO,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(b),
    signal:ac?ac.signal:undefined}).then(function(r){if(t)clearTimeout(t);if(r.status===429)HOLD=Date.now()+10000;
    if(!r.ok)throw r.status;return r.json();},function(e){if(t)clearTimeout(t);throw e;})
  .then(function(a){return [b,a];});}
//: AFTER A GESTURE (`fresh`), EACH READ POSTED ON THE NETWORK'S STREAM FIRST (`oiWsPost`, one wave whatever their
//: number): refused there (429), refused — the hold as by fetch, never a fact —; late, the socket shut, an answer
//: unread: that read by fetch, as before
var WS_MS=1000;
function sock(b){var p=window.oiWsPost&&window.oiWsPost(/testnet/.test(INFO)?"test":"main",b,WS_MS);if(!p)return one(b);
  return p.then(function(a){return [b,a];},function(e){
    if(/^refused .*429/.test(String(e))){HOLD=Date.now()+10000;throw 429;}
    //: THE HOLD FIRST (Codex adversarial review of 9892fb9c): another read refused meanwhile, no fetch sent
    if(Date.now()<HOLD)throw 429;
    return one(b);});}
function hl(bodies,fresh){if(Date.now()<HOLD)return Promise.reject(429);return Promise.all(bodies.map(fresh?sock:one));}
//: THE VIEW AFTER A GESTURE ASKED FIRST WITH NOTHING GIVEN (`oiFreshView`, set at its end by `run`; Testnet journey of
//: 2026-11-24: its page's reads made first, then 1 to 3 more rounds, 0.45–0.69 s each, before « Closed »): the desk names
//: at once every read it needs but the relay's read-back (`Trading.said`) — one round of this browser's reads, all now
//: THE CANDLES THE PRE-ORDER REVIEW LACKS (`candles`, `Worker.needs`), READ HERE, ON THIS BROWSER'S MINUTE, and given to
//: the desk (Vincent, 2026-12-23): Mainnet's, whatever the order's network; each request at most once a minute; one that
//: fails, or is not made, leaves the review to the desk's own reads. THE ACCOUNT'S READS NEVER PAY FOR THEM (adversarial
//: review of 72c37dea): one refused holds these alone (`CHOLD`), never the view; the browser's minute counted with the
//: chart's (its store's `candleW`, `chart.oiCandleSpend`), sent only while both stay within 900 of the 1 200, the chart's share
//: untouched (`oi.candleR`, their own count)
var CANDLES={},CHOLD=0,COWN=[];
function weighed(own,now){return (Array.isArray(own)?own:[]).filter(function(x){return x&&now-x[0]<60000&&now>=x[0];});}
function room(b,now){var q=b.req,s=q.interval==="1h"?3600000:q.interval==="15m"?900000:300000,mine=COWN,
    w=20+Math.ceil((q.endTime-q.startTime)/s/60),used=w;
  try{mine=JSON.parse(localStorage.getItem("oi.candleR"))||mine;}catch(x){}
  mine=weighed(mine,now);
  mine.concat(weighed(window.oiStoreGet?window.oiStoreGet("candleW",[]):[],now)).forEach(function(x){used+=+x[1]||0;});if(used>900)return false;
  mine.push([now,w]);COWN=mine;try{localStorage.setItem("oi.candleR",JSON.stringify(mine));}catch(x){}return true;}
function candles(coin,bodies){var now=Date.now();if(now<HOLD||now<CHOLD)return;
  bodies.filter(function(b){var k=JSON.stringify(b);if(now-(CANDLES[k]||0)<60000||!room(b,now))return false;CANDLES[k]=now;return true;})
  .forEach(function(b){var ac=window.AbortController?new AbortController():null,t=ac&&setTimeout(function(){ac.abort();},8000);
    fetch("https://api.hyperliquid.xyz/info",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify(b),signal:ac?ac.signal:undefined}).then(function(r){if(t)clearTimeout(t);
        if(r.status===429)CHOLD=Date.now()+10000;if(!r.ok)throw r.status;return r.json();})
    .then(function(x){return fetch("/api/asset/review",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
      body:JSON.stringify({coin:coin,candles:[[b,x.map(function(k){return [k.t,k.o,k.h,k.l,k.c,k.v];})]]})});})
    .catch(function(){});});}
window.oiOwnRead=function(url,init){var path=url.split("?")[0],got=[],n=0,fresh=window.oiFreshView===path;
  //: AND ASKED `after` (Fable's decision of 2026-11-24): no ideas, no list, nothing primed by the desk — the next
  //: ordinary view draws them
  if(fresh){window.oiFreshView=null;url=url.replace(/&(ideas|list)=1/g,"")+"&after=1";}
  //: WHOSE THE ANSWER IS (`who`, the account's own lines): another account's than the one this page shows — its session
  //: opened in another tab —, nothing of it drawn: every window closed, the page read anew. A read refused because the
  //: page is another account's (409) asked once without what was read, to be told whose
  var again=false;
  function other(j){var a=j&&j.who&&window.oiDrawnFor();if(!a||a.toLowerCase()===String(j.who).toLowerCase())return false;
    if(window.oiPriceWindow)window.oiPriceWindow.close();if(window.oiUI&&window.oiUI.close)window.oiUI.close();
    [].forEach.call(document.querySelectorAll(".wz,.pfscrim"),function(x){x.remove();});location.reload();return true;}
  function ask(){return fetch(url,got.length?{method:"POST",cache:"no-store",body:JSON.stringify({reads:got}),
      headers:{"Content-Type":"application/json","X-OI-Decide":"1"}}:init).then(function(r){
    if(r.status===409&&got.length&&!again){again=true;got=[];delete USED[path];return ask();}
    if(!r.ok||!/json/.test(r.headers.get("Content-Type")||""))return r;
    return r.clone().json().then(function(j){if(other(j))throw "another account";if(j&&j.used)USED[path]=j.used;
      if(j&&j.candles)candles(new URLSearchParams(url.split("?")[1]).get("coin"),j.candles);if(!j||!j.reads)return r;
      if(++n>3)throw "reads";INFO=j.info;return hl(j.reads,fresh).then(function(x){got=got.concat(x);return ask();});});});}
  return (USED[path]&&INFO&&!fresh?hl(USED[path]).then(function(x){got=x;}):Promise.resolve()).then(ask);};})();
(function(){var NS=0,FROZEN=false,UNREAD=false;
//: THE ACCOUNT ON EVERY PAGE (framing 74, lot 1; Vincent, 2026-11-27): its Available and its positions button in the top
//: bar, the button's list, an asset's Positions tab — read for an account trading here (`orders.relay.account_read`), by
//: a page of a session's part, an asset's page of a signed account (its view, `oiAccountDraw`), after each signed
//: gesture, each minute. THE BANNER « <COIN> POSITION HAS NO STOP » LEFT (decision of 2026-11-27): a position without a
//: stop says « Set stop » on its line. ITS LINES CARRY GESTURES (lot 3, `ui.SIGNED_JS`), SO WHAT THEY SHOW IS WHAT IS
//: READ (framing 74, §4.3; criterion 9): THE LIST READ AT ITS OPENING, after each gesture, then every LIST_MS while it is
//: open — the minute's own timer never reads under an open sheet —; A READ THAT FAILS GREYS THEM (`oiAccountUnread`),
//: no button of theirs pressed on figures no longer known, until a read is drawn; a line gone, or its gesture no longer
//: offered, takes its window or its review with it; NONE DRAWN WHILE A GESTURE RUNS (`oiAccountFreeze`): the line
//: pressed keeps its wait
var LIST_MS=window.oiListEvery||15000,HT=document.documentElement,
  SURF='.cpop[data-of="oipos"],.bpanel[data-panel="Positions"],.posx>[data-ptab="pos"].oipf',LASTA;
//: PORTFOLIO'S POSITIONS, WITH THEIR GESTURES (framing 74, §4.3; framing 107): for an account trading here, its lines as
//: read (`a.pf`), their count with them; an account not trading here, Portfolio's own as served — its count too. WHAT
//: THE READ DOES NOT SAY is kept from the line served: the idea's name, the last anomaly. Drawn again over each of the
//: minute's swaps (`oiPfDraw`)
function pfTab(a){var pp=document.querySelector('.posx>[data-ptab="pos"]');if(!pp)return;if(a!==LASTA)pp.oiAt=Date.now();LASTA=a;
  var b=document.querySelector('.posx .otabs [data-t="pos"]'),c=b&&b.querySelector("em"),n=a?a.n||null:null;
  if(pp.oiSrv===undefined){pp.oiSrv=pp.innerHTML;pp.oiSrvN=c?c.textContent:null;}
  pp.innerHTML=a?a.pf||"":pp.oiSrv;pp.classList.toggle("oipf",!!a);
  if(a){var was=document.createElement("template");was.innerHTML=pp.oiSrv;[].forEach.call(pp.querySelectorAll(".apr[data-coin]"),function(L){
    var o=[].filter.call(was.content.querySelectorAll(".apr[data-coin]"),function(x){return x.dataset.coin===L.dataset.coin;})[0];if(!o)return;
    [".by",".sn"].forEach(function(q){var f=o.querySelectorAll(q);[].forEach.call(L.querySelectorAll(q),function(e,i){if(f[i])e.innerHTML=f[i].innerHTML;});});});}
  else n=pp.oiSrvN;
  if(b){if(n===null){if(c)c.remove();}else{if(!c){c=document.createElement("em");b.appendChild(c);}c.textContent=n;}}
  if(window.oiPfRows)window.oiPfRows();}
window.oiPfDraw=function(){if(LASTA!==undefined)pfTab(LASTA);if(UNREAD)grey(true);};
//: NOTHING DARKENED NOR BLURRED (framing 88, C18, Vincent 2026-12-08: « c'est pas OK de rendre toute la page black ou
//: floutée. Ça doit rester tel quel. Quand le trading revient, ça sera actif tout seul »): the lines as last drawn,
//: their gestures held (`inert`) until a read is drawn — the server judges every order as before
function grey(on){[].forEach.call(document.querySelectorAll(SURF),function(e){
  if(on)e.setAttribute("inert","");else e.removeAttribute("inert");});}
//: A LINE'S GESTURE STILL OFFERED: its market's line drawn, readable, its button there and not greyed
function offered(coin,g){return [].some.call(document.querySelectorAll(".apr[data-coin],.apc[data-coin],.cpl[data-coin]"),function(L){
  return L.dataset.coin===coin&&!L.closest(".oi-view,[inert]")&&(!g||!!L.querySelector('[data-lg="'+g+'"]:not([disabled])'));});}
//: A LINE'S PRICE WINDOW NEVER CLOSED BY A READ (Vincent, 2026-12-06: « focus et brouillon stables même si lecture
//: compte échoue »; the audit of 071404ba: `view.catch → oiAccountUnread → grey → lines → close` destroyed the window
//: and the price typed): it reads what it acts on again (`price_window`, `check`; its context's `state`) — the account
//: not read, or its gesture no longer offered, its Confirm held with the reason beside it; the draft stays
function lines(){var W0=window.oiPriceWindow,m=W0&&W0.current();
  if(m&&m.hasAttribute("data-line"))W0.check();
  [].forEach.call(document.querySelectorAll(".wz[data-line]"),function(w){
    //: GONE UNDER THE FINGER, WHAT LAY UNDER IT TAKES NO PRESS (Portfolio's, as its sheet: `oiPfCalm`)
    if(!offered(w.getAttribute("data-line"),w.getAttribute("data-lg"))){w.remove();if(w.classList.contains("pf")&&window.oiPfCalm)oiPfCalm();}});}
//: THE ACCOUNT NOT READ: NO BANNER (framing 88, C18: « je veux pas qu'on affiche ça »), the page as it stood; it reads
//: again by itself
window.oiAccountUnread=function(){if(FROZEN)return;UNREAD=true;grey(true);lines();};
window.oiAccountFreeze=function(on){FROZEN=!!on;if(on)++NS;};
function read(fresh){var n=++NS;return window.oiOwnRead("/api/orders/nostop"+(fresh?"?fresh=1":""),{cache:"no-store"}).then(function(r){if(!r.ok)throw r.status;return r.json();})
  .then(function(j){if(n!==NS)return false;if(j&&j.account!==undefined){window.oiAccountDraw(j.account);return true;}
    window.oiAccountUnread();return false;})
  .catch(function(){if(n===NS)window.oiAccountUnread();return false;});}
window.oiNoStop=function(){if(window.oiNoStopByView)return;return read();};
//: THE ACCOUNT READ NOW, WHEREVER: an asset's page reads its view, which carries it (`oiViewRead`); any other its route
window.oiAccountRead=function(){if(window.oiNoStopByView)return window.oiViewRead?window.oiViewRead():Promise.resolve();return read(true);};
//: A LINE'S GESTURE ENDED OFF AN ASSET'S PAGE (`run`): the account read again and drawn, then its end said — or, unread
//: within END_MS, its lines greyed and its end said all the same (the relay's answer is its outcome)
window.oiAccountEnd=function(){return new Promise(function(ok){var over=false;function end(){if(!over){over=true;ok();}}
  var t=setTimeout(function(){if(!over){window.oiAccountUnread();end();}},4000);
  read(true).then(function(){clearTimeout(t);end();});});};
//: AN ASSET'S VIEW READ THE SAME ACCOUNT (`Desk.shown_view`): an older answer of the route outnumbered
window.oiNoStopDraw=function(){++NS;};
window.oiAccountDraw=function(a){if(FROZEN)return;var s=document.querySelector(".top [data-oi-acc]");
  //: AN ACCOUNT NOT TRADING HERE (none enabled, its agent expired): no bar, the page's title back on a phone
  if(a===null){if(s){s.hidden=true;s.innerHTML="";}document.documentElement.classList.remove("oi-acc");
    var q=document.querySelector('.cpop[data-of="oipos"]');if(q&&window.oiUI)window.oiUI.close();pfTab(null);UNREAD=false;grey(false);
    lines();return;}
  if(!a||typeof a.bar!=="string")return;
  //: A LINE'S MENU OPEN, OPEN AGAIN ON ITS LINE DRAWN AGAIN (CI run 46265812140: drawn again under the press, it closed)
  var MK=function(L){var w=L.closest(".cpop")?"c":L.closest(".pcmp")?"k":L.closest(".bpanel")?"b":L.closest(".posx")?"p":"o";return w+L.dataset.coin;},
    OPEN=[].map.call(document.querySelectorAll("details.lgm[open]"),function(m){var L=m.closest(".apr[data-coin],.apc[data-coin],.cpl[data-coin]");
      return L?MK(L):"";});
  if(s){s.innerHTML=a.bar;s.hidden=false;}
  document.documentElement.classList.add("oi-acc");
  var t=document.getElementById("oipos");if(t)t.innerHTML=a.list;
  //: THE LIST OPEN, DRAWN AGAIN IN PLACE; NO POSITION LEFT, CLOSED
  var o=document.querySelector('.cpop[data-of="oipos"]');
  if(o){if(!(a.k===undefined?a.n:a.k)&&window.oiUI)window.oiUI.close();else{var h=o.querySelector(".ph3");o.innerHTML=(h?h.outerHTML:"")+a.list;}}
  //: ITS LINES' MARKS AT ONCE, THE LAST PRICE THE PAGE HOLDS, A BUILDER'S DEX'S STREAM ASKED (an order's mark, read by
  //: no account read: C21)
  if(window.oiLive)window.oiLive();
  var pn=document.querySelector('.bpanel[data-panel="Positions"]');if(pn)pn.innerHTML=a.tab;pfTab(a);
  var b=document.querySelector('.btabs [data-tab="Positions"]');if(b){var c=b.querySelector(".tc");
    if(a.n){if(!c){c=document.createElement("span");c.className="tc";b.appendChild(c);}c.textContent=a.n;}else if(c)c.remove();}
  if(OPEN.length)[].forEach.call(document.querySelectorAll(".apr[data-coin],.apc[data-coin],.cpl[data-coin]"),function(L){
    var m=L.querySelector("details.lgm");if(m&&OPEN.indexOf(MK(L))>=0)m.open=true;});
  UNREAD=false;grey(false);lines();};
//: THE LIST OPENED: read at once — greyed meanwhile if its last read failed —, then every LIST_MS while it stays open
document.addEventListener("click",function(e){if(!(e.target.closest&&e.target.closest('[data-sheet="oipos"]')))return;
  setTimeout(function(){if(!document.querySelector('.cpop[data-of="oipos"]'))return;if(UNREAD)grey(true);window.oiAccountRead();},0);});
setInterval(function(){if(document.visibilityState==="visible"&&document.querySelector('.cpop[data-of="oipos"],.pfrow.open')&&!FROZEN
  &&!HT.hasAttribute("data-oi-gesture"))window.oiAccountRead();},LIST_MS);
//: A PAGE OF AN ACCOUNT THAT IS NOT A COMMON ONE (Portfolio, its pages): its account read at once, then each minute —
//: never while a menu or a sheet is open
if(!document.documentElement.hasAttribute("data-oi-part")&&!document.getElementById("oiprep")){
  var go=function(){if(document.querySelector(".top .achip")&&document.visibilityState==="visible"
    &&!document.querySelector("[data-still],.cpop,.cscrim,.oitip,.kpal"))window.oiNoStop();};
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",go,{once:true});else setTimeout(go,0);
  setInterval(go,60000);}})();
//: THE ACCOUNT'S PART OF A COMMON PAGE (plan A3, lot 2): Markets, Search, Ideas and Library are the same bytes for
//: everybody (`<html data-oi-part="wait">`), drawn blurred at the product's setting; the account's part comes by its own
//: request (`/api/account/part`) and is put in its place — the chip, Markets' setting and words, Ideas' follows, taken
//: ideas and words, Library's follows and own strategies (the page's `oiOwnPart`) —, then the blur falls. Kept in memory
//: only, never in the browser's storage; put back synchronously on each of the minute's swaps (`oiColumns.refresh`,
//: `oiInPlace`), then read again. No session (401, 403): a visitor's page — no chip, no Portfolio tab. No answer within
//: 3 s (the desk down, a 5xx, slow): the product's setting unblurred, the chip's place kept empty; asked again each
//: minute, as every page
//: AN ASSET'S PAGE WAITS FOR ITS ACCOUNT'S VIEW, NOT FOR THIS PART (`<html data-oi-view>`, plan A3, lot 3): its own
//: THE BROWSER A VISITOR, OR NO LONGER (`ui.VISITOR_JS`): one word in its storage, no account — its next page's Portfolio
//: tab hidden from the first paint, or shown
window.oiVisitor=function(on){document.documentElement.classList.toggle("oi-visitor",!!on);
  try{if(on)localStorage.setItem("oi.visitor","1");else localStorage.removeItem("oi.visitor");}catch(x){}};
(function(){var H=document.documentElement;if(H.getAttribute("data-oi-part")!=="wait"||H.hasAttribute("data-oi-view"))return;
var K=null,seq=0,first=true,took=false,NOBODY=false,WAIT=3000,O=window.oiColumns,PG=window.oiOwnPart,R0=O&&O.refresh;
function off(){H.removeAttribute("data-oi-part");[].forEach.call(document.querySelectorAll(".oi-part"),function(e){
  e.classList.remove("oi-part");e.removeAttribute("aria-busy");e.removeAttribute("inert");});}
function frag(html){var t=document.createElement("template");t.innerHTML=html||"";return t.content;}
//: THE CHIP IN ITS PLACE, ITS MENU WITH IT; read again, the chip as it now says (its risk dot)
function chip(html){var s=document.querySelector("[data-oi-chip]");if(s){s.replaceWith(frag(html));return;}
  var b=document.querySelector(".top .achip"),m=document.getElementById("oiacct");if(!b)return;
  if(m)m.remove();b.replaceWith(frag(html));}
//: MARKETS' DATA AS THE PAGE HOLDS IT — or as the minute's new version brings it —, the account's setting and words in
//: place of the product's; its pages are the assets' (Markets' rows open their asset)
function nd(p,d){var x=O.ctx(),src=d||x.D;
  return {facts:d?d.facts:x.F,states:p.markets.states||{},hrefs:src.hrefs||{},stale:src.stale,late_at:src.late_at,
    config:p.markets.config};}
//: THE SETTING IS THE PART'S ALONE ON A COMMON PAGE (Codex on 0f8a8f43): Markets' own read of it (`fresh`, at the opening
//: and back from the cache) never adopted — it may be another account's —; the part's adopted through the minute's
//: path (`refresh`), the bar's saves under way respected
var INPART=false,F=window.oiFilters,B0=F&&F.busy,C0=O&&O.config(),V0=C0?{v:C0.v,scope_v:C0.scope_v,views_v:C0.views_v,view:C0.view}:{};
if(B0)F.busy=function(){return INPART?B0():true;};
//: A VIEW CHOSEN HERE, SEEN AS IT IS DRAWN (Codex on 53d53abf: back to the opening's view is a choice too; a view is saved
//: without a version): any change of the view the bar draws outside the part's own adoption, before the first part
var NAV=false,LV=C0?C0.view:null,FD=F&&F.draw;
if(FD)F.draw=function(){var c=O.config();if(c&&c.view!==LV){if(!INPART&&!took)NAV=true;LV=c.view;}return FD.apply(this,arguments);};
function R(d){INPART=true;try{return R0(d);}finally{INPART=false;}}
//: MARKETS' SETTING SENT, NOT YET ANSWERED (Codex on 2e0d2770: a view chosen is sent unwatched by the page's own saves):
//: counted until each answers or fails, so that the page is never read anew before the server keeps it
var SENT=0,FX=window.fetch;
if(FX&&R0)window.fetch=function(u,o){var r=FX.apply(this,arguments);
  if(o&&o.method==="POST"&&/\/api\/markets\/(columns|scope)$/.test(String(u))){SENT++;
    var end=function(){SENT--;};r.then(end,end);}
  return r;};
function markets(p){if(!R0||!p.markets)return;
  //: THE FIRST PART TAKEN — at the opening, or a minute after a failed one —: the account's view and its phone's
  //: landing column, as the server drew them for the account, over whatever the page held (nothing changed here: `own`)
  if(!took){var C=O.config();if(!O.visiting()){C.view=p.markets.config.view||"levels";C.phone=null;}
    delete C.v;delete C.scope_v;delete C.views_v;
    took=true;}
  R(nd(p));}
//: A SETTING CHANGED HERE BEFORE ANY PART — a filter or columns saved or under way, a view chosen, back to the opening's
//: included (Codex on 3c0f8eb0, 657d96ea, 0ce42bdc, 53d53abf, 2e0d2770) — IS NEVER PUT BESIDE A PART (Codex on 442ef8c5,
//: 3dbab7eb: the account that changed it is unknown — another may have signed in meanwhile): nothing of the part is put
//: in place, neither its chip nor its words; once the saves are answered — 10 s at most — the page is read anew, its
//: setting and its part read after them
function changed(){if(!R0||took)return false;var C=O.config();return NAV||C.view!==V0.view||C.v!==V0.v||C.scope_v!==V0.scope_v
  ||C.views_v!==V0.views_v||(O.saving&&O.saving())||(B0&&B0())||SENT>0;}
var SETTLING=0;
function settle(){if(SETTLING)return;SETTLING=Date.now();(function wait(){
  if(((O.saving&&O.saving())||(B0&&B0())||SENT>0)&&Date.now()-SETTLING<10000)return setTimeout(wait,300);location.reload();})();}
if(R0)O.refresh=function(d){var r=R(K&&K.markets?nd(K,d):d);ask();return r;};
//: EVERY SWAP TOLD TO THE PAGE, A PART IN PLACE OR NOT (Codex on 3c86ba40): its common version kept the newest
if(window.oiInPlace){var IP=window.oiInPlace;window.oiInPlace=function(nw){if(PG&&PG.swap)PG.swap(K,nw);var r=IP(nw);ask();return r;};}
//: THE PAGE AS ITS SCRIPTS LEAVE IT: its prices the last read, its times in the device's (`oiTimes`)
//: A VISITOR'S PAGE SIGNED IN MEANWHILE (Codex on 87f2e196): read anew, its Portfolio tab and its chip with it
//: ANOTHER ACCOUNT'S PART THAN THE ONE IN PLACE (Codex on 3611a104: a sign-in from another tab between two minutes): never
//: put over what the page holds of the first — the page read anew
function own(p){if(NOBODY||(K&&K.account!==p.account)){location.reload();return;}if(p.markets&&changed())return settle();
  K=p;chip(p.chip);markets(p);if(PG&&PG.fill)PG.fill(p);first=false;off();if(window.oiRepaint)window.oiRepaint();
  window.oiVisitor(false);
  if(window.oiTimes)window.oiTimes();
  //: A PAGE OF A SESSION LISTENS TO ITS WALLET (plan A5 §5): another account, chain or a disconnect closes the session
  if(p.session){H.setAttribute("data-account",p.account);window.oiWalletLoad(function(){window.oiWallet.watch(p.account);});
    window.oiNoStop();}
  //: MARKETS' RECORD OF THE SESSION, NOW THAT WHOSE PAGE IT IS IS KNOWN — a session's account, or the single account's
  //: page without one (Testnet; code review of 8f8ee15a)
  if(O&&O.owner)O.owner(H.getAttribute("data-account")||"");}
//: A SESSION ENDED AFTER ITS PART WAS PUT IN PLACE (Codex on cda38df1): the page everybody's again, read anew — nothing of
//: the account stays, nor is put back by the minute
function nobody(){window.oiVisitor(true);if(K){K=null;if(O&&O.forget)O.forget();location.reload();return;}if(NOBODY)return;NOBODY=true;
  //: A VISITOR'S CHIP: « Connect », in the chip's place (plan A5 §6, mockup 00) — it opens the Connect window
  [].forEach.call(document.querySelectorAll("[data-oi-chip]"),function(s,i){if(i)return s.remove();
    s.replaceWith(frag('<button type="button" class="achip aconn" data-oi-connect>Connect</button>'));});
  [].forEach.call(document.querySelectorAll("nav.desk a,nav.tabs a"),function(a){if(a.textContent.trim()==="Portfolio")a.remove();});
  if(first&&PG&&PG.fill)PG.fill(null);first=false;off();
  //: A VISITOR'S OWN RECORD OF THE SESSION, ITS THEME AND ITS PLACE ON MARKETS (M2), now that it is a visitor's
  if(O&&O.visitor)O.visitor();}
function failed(){if(first){[].forEach.call(document.querySelectorAll("[data-oi-chip]"),function(s){s.style.visibility="hidden";});
    if(PG&&PG.fill)PG.fill(null);first=false;off();}}
function ask(){var n=++seq,ac=window.AbortController?new AbortController():null,over=false;
  var t=setTimeout(function(){over=true;if(ac)ac.abort();if(n===seq)failed();},WAIT);
  fetch("/api/account/part",{cache:"no-store",signal:ac?ac.signal:undefined}).then(function(r){
    if(over||n!==seq)return;
    if(r.status===401||r.status===403){clearTimeout(t);return nobody();}
    if(!r.ok)throw r.status;
    return r.json().then(function(j){if(over||n!==seq)return;clearTimeout(t);
      if(!K||JSON.stringify(j)!==JSON.stringify(K))own(j);});})
  .catch(function(){if(over||n!==seq)return;clearTimeout(t);failed();});}
ask();
//: READ AGAIN EACH MINUTE, AS THE MINUTE'S RENDER WROTE THE ACCOUNT'S PAGES BEFORE (a follow changed in another tab, a
//: position opened): the page everybody's may not change; never while a menu or a sheet is open, as the minute itself
setInterval(function(){if(!first&&document.visibilityState==="visible"&&!document.querySelector("[data-still],.cpop,.cscrim,.oitip,.kpal")){
  ask();if(K&&K.session)window.oiNoStop();}},60000);
//: BACK ON THE PAGE FROM THE BROWSER'S CACHE: read again
window.addEventListener("pageshow",function(e){if(e.persisted)ask();});
//: A SESSION OPENED OR CLOSED IN ANOTHER TAB (plan A5 §5): the part read again — another account's, or none, reloads.
//: NEVER THIS PAGE'S OWN WORD (`wallet.py`, `oiLeaving`; full proof of ff478203): the channel hears the page's own
//: « closed » too, and its reload aborted « Sign out »'s way to the Home
if(window.BroadcastChannel){try{new BroadcastChannel("oi.session").onmessage=function(){if(!window.oiLeaving)ask();};}catch(x){}}})();
//: THE WALLET'S MODULE, LOADED ON DEMAND (plan A5 §5, `wallet.py`): at a visitor's « Connect », on a page of a session;
//: « Connect » and « Sign out » pressed. NOT LOADED, `ko` CALLED (Codex adversarial review of 01481c05: a signed gesture's
//: press kept its block busy for good): the press given back, the next one loads it again
(function(){var Q=[],S=null;
window.oiWalletLoad=function(cb,ko){if(window.oiWallet)return cb();Q.push([cb,ko]);if(S)return;S=document.createElement("script");
  S.src="oi-wallet.js";S.onload=function(){var q=Q;Q=[];q.forEach(function(f){if(window.oiWallet)f[0]();else if(f[1])f[1]();});};
  S.onerror=function(){S.remove();S=null;var q=Q;Q=[];q.forEach(function(f){if(f[1])f[1]();});
    if(window.oiUI)window.oiUI.toast(false,"Not signed in","");};
  document.head.appendChild(S);};
//: SETTINGS' « RENEW » (« Enable trading » again, its sheet; the page read again once enabled) AND « DISABLE TRADING »
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest(
  "[data-oi-connect],[data-oi-signout],[data-oi-renew],[data-oi-disable]");
  if(!b)return;e.preventDefault();
  if(b.hasAttribute("data-oi-connect"))window.oiWalletLoad(function(){window.oiWallet.open();});
  else if(b.hasAttribute("data-oi-renew"))window.oiWalletLoad(function(){window.oiWallet.enable(null,function(){
    later(b.getAttribute("data-oi-renew"));location.reload();},b.textContent==="Renew");});
  else if(b.hasAttribute("data-oi-disable"))window.oiWalletLoad(function(){window.oiWallet.disable(disabling(b));});
  else window.oiWalletLoad(function(){window.oiWallet.signOut(b.getAttribute("data-account"));});});
//: DISABLE'S OWN ROW WHILE THE WALLET IS ASKED (framing 107): « Confirm in wallet » in place of its second line, what stays
//: dimmed and off, nothing moves; back as it was when refused or failed; done, said by the page that follows
function disabling(b){var R=b.closest(".arows"),s=b.closest(".arow").querySelector("small"),was=s.innerHTML,v=R.querySelector(".rvk");
  return function(what,ask){if(what==="done")return later("Trading disabled");var on=what==="asked";
    R.classList.toggle("asked",on);s.innerHTML=on?ask:was;[].forEach.call(R.querySelectorAll("button"),function(x){x.disabled=on;});
    if(v)v.inert=on;if(!on)b.focus({preventScroll:true});};}
//: ITS END SAID ONCE THE PAGE IS READ AGAIN: « Trading enabled », « Trading renewed », « Trading disabled »
function later(words){try{sessionStorage.setItem("oi.said",words);}catch(x){}}
try{var W=sessionStorage.getItem("oi.said");sessionStorage.removeItem("oi.said");if(W&&window.oiUI)window.oiUI.toast(true,W,"");}catch(x){}
//: A PAGE OF A SESSION, ITS MENU DRAWN BY THE SERVER (« Sign out » in it): its wallet listened to as well — a personal
//: page's at its load, an asset's once its account's view put the chip in place (`asset_page.SCRIPT`)
(window.oiWatchMenu=function(){var T=document.getElementById("oiacct"),
  O=T&&T.content&&T.content.querySelector("[data-oi-signout][data-account]");
  if(O)window.oiWalletLoad(function(){window.oiWallet.watch(O.getAttribute("data-account"));});})();})();
//: AN ASSET TRADED BY THIS BROWSER'S SIGNATURE (trading plan, lot L2): a beta account's ticket (`data-signed`) — « Enable
//: trading », « Place order », « Close position » — runs the account's own sequence (`oiWallet.run`): each step prepared
//: by our server, signed by this browser's key, relayed. NO LINE OF STEPS (Vincent, 2026-11-18: « Ça fait bricolage »;
//: Hyperliquid's own ticket has none — its button locked, a toast for the outcome): THE BUTTON CARRIES THE WAIT, its
//: spinner and « Placing order… » or « Closing… » in its own place — nothing added that moves an element. THE PAGE GOES
//: FROM THAT WAIT STRAIGHT TO WHAT HYPERLIQUID HOLDS (L3 + L4 scene, 2026-11-18: « le bloc initial est réapparu », the
//: old values seen as the window closed, the order still shown behind « Cancelled », « Closing » lost): no read drawn
//: while the gesture is under way (`asset_page`, `oiSigned`); at its end the view read and drawn in place, THEN its end
//: said by a toast, the product's own. Caught before the ticket's own presses, which are the trader's
(function(){
function again(){[0,2000,6000].forEach(function(ms){setTimeout(function(){
  try{window.dispatchEvent(new PageTransitionEvent("pageshow",{persisted:true}));}catch(x){}},ms);});}
//: THE ENDS SAID THAT ARE NO FAILURE (`orders.sequences`): their toast the success one
var DONE=["Order placed","Closed","Cancelled","Stop set","Target set","Stop updated","Target updated","Order updated","Reduced"];
//: ITS END SAID BY THE TOAST THAT CARRIED ITS WAIT (`oiUI.waiting`): an entry placed, « Order placed »; nothing to say,
//: the toast removed
function say(t,w){if(!t){if(w)w.drop();return;}var ok=DONE.indexOf(t)>=0;
  if(w)w.end(ok,t);else if(window.oiUI&&window.oiUI.toast)window.oiUI.toast(ok,t,"");}
var BUSY={enter:"Placing order…",close:"Closing…",cancel:"Cancelling…",stop:"Setting stop…"};
//: VINCENT'S WORDS (2026-11-19), the desk's `web_decide.NEW_PRICE`
var AGAIN="New price - confirm again";
//: THIS BROWSER'S KEY (trading plan rev. 2 §3: « a second browser enabling trading replaces the first browser's agent »;
//: mandate §5): the server records the account enabled, yet the key lives in ONE browser's signer. Asked when the ticket
//: is drawn — again at a redraw past 15 s, at the page's return —, and at every gesture before anything is prepared
//: (`oiWallet.keyed`, `run`): none here, or not the agent recorded — the ticket's « Place order » is « Enable trading »,
//: its sheet 03 approving a new key (as the server's own drawing, `asset_page`: the same button, in the same place).
//: UNKNOWN IS NEVER « PLACE ORDER » (Codex adversarial review of 4024ae92): the press unseen, its place kept, until the
//: first answer; unanswered, still unseen (Codex re-pass on e7eb28ce), asked again 3 s on at a redraw or at the page's
//: return. Only the latest answer counts
var NOKEY=null,SEQ=0,AT=0,INFL=0,HT=document.documentElement,PL='#oiprep[data-signed] [data-go="place"]';
(function(){var s=document.createElement("style");s.textContent="html:not(.oi-keyed) "+PL+"{visibility:hidden}";
  document.head.appendChild(s);})();
function enableShown(){[].forEach.call(document.querySelectorAll(PL),function(b){
  var w=b.closest(".decide"),y=w&&w.querySelector(".why");if(y)y.remove();b.setAttribute("data-go","enable");
  b.removeAttribute("data-quote");b.disabled=false;b.textContent="Enable trading";});}
function known(ok){if(ok!==null)NOKEY=!ok;else{AT=Date.now()-12000;setTimeout(drawn,3100);}
  if(NOKEY!==null)HT.classList.add("oi-keyed");
  if(NOKEY)enableShown();}
function keyed(){if(INFL===SEQ&&INFL)return;var my=INFL=++SEQ;AT=Date.now();
  function ans(ok){if(my!==SEQ)return;INFL=0;known(ok);}
  window.oiWalletLoad(function(){window.oiWallet.keyed().then(ans,function(){ans(null);});},function(){ans(null);});}
function drawn(){if(!document.querySelector(PL))return;if(NOKEY)enableShown();if(Date.now()-AT>15000)keyed();}
if(window.MutationObserver)new MutationObserver(drawn).observe(HT,{childList:true,subtree:true});
document.addEventListener("visibilitychange",function(){if(document.visibilityState==="visible"){AT=0;drawn();}});
window.addEventListener("pageshow",function(e){if(e.persisted){AT=0;drawn();}});
drawn();
//: ENABLED HERE: the ticket read again, « Place order » the server's; an answer asked before, outnumbered
function enabled(){SEQ++;INFL=0;AT=Date.now();known(true);again();}
//: A GESTURE REFUSED FOR WANT OF A KEY: nothing sent; the ticket's « Enable trading », its sheet opened
function toEnable(coin){SEQ++;INFL=0;AT=Date.now();known(false);window.oiWallet.enable(coin,enabled);}
//: ONE GESTURE AT A TIME ON THE PAGE TOO: none pressed while one is under way (the server refuses it as well) — THE
//: BLOCK'S OR A POSITION'S LINE'S, WHICHEVER (framing 74, lot 3, criterion 9: two gestures pressed on two surfaces, one
//: goes): the page marked while one runs (`data-oi-gesture`)
function busy(){var P=document.getElementById("oiprep");return HT.hasAttribute("data-oi-gesture")||!!P&&P.getAttribute("aria-busy")==="true";}
//: `row`: A PRICE CHANGED BY ITS WINDOW (« Move stop », « Move target », « Modify order »; Vincent: « Ça n'aide pas de
//: laisser la fenêtre du stop ouverte pendant le loading state »): the window closed at Confirm, the row's value carries
//: the wait — a spinner in its place, its size kept. `coin`: A POSITION'S LINE'S (framing 74, lot 3), the same gesture
//: and relay call on its market — the block's own never marked busy for it; OFF AN ASSET'S PAGE its end the account read
//: again and drawn (`oiAccountEnd`), as a block's is its view
function run(g,gesture,price,extra,row,coin){var P=document.getElementById("oiprep"),word=g.innerHTML,S=window.oiSigned,mine=!coin;
  coin=coin||P.dataset.coin;
  g.disabled=true;g.setAttribute("aria-busy","true");if(mine)P.setAttribute("aria-busy","true");HT.setAttribute("data-oi-gesture",coin);
  if(row)g.classList.add("oiwait");else g.innerHTML='<span class="oisp"></span>'+(BUSY[gesture]||word);
  var W=window.oiUI&&window.oiUI.waiting?window.oiUI.waiting("Sending to Hyperliquid…"):null;
  //: THE GESTURE TIMED IN THE CONSOLE (the Testnet rehearsal of 2026-11-18): its steps, then the view read and drawn
  var t0=performance.now(),t1=0,ms=function(a,b){return Math.round(b-a);};
  //: NO READ DRAWN FROM THE PRESS ON (lot L5: a position followed every five seconds, a read answered while the wallet's
  //: module loads drew the block over the button's wait); unloaded, nothing runs and the reads are drawn again — THE
  //: ACCOUNT'S LINES NEITHER (`oiAccountFreeze`): the line pressed keeps its wait
  var F=window.oiAccountFreeze;if(F)F(true);window.oiGestureEnd=null;
  if(S)S.start();
  //: NO TIMER EVER ENDS A GESTURE HERE (security review, 2026-12-22): its sequence may still be preparing, signing or
  //: relaying, and a page given back would take a second order. The lock ends when `oiWallet.run` settles, or at a page
  //: load, where the server's own sequence says what is under way
  window.oiWalletLoad(function(){window.oiWallet.run(coin,gesture,g.dataset.quote||null,price,extra)
    //: ITS FAILURE IN THE PRODUCT'S WORDS (the server's `say`), never a developer's text; no usable key: « Enable trading »
    .then(function(t){return t;},function(e){return e&&e.enable?{enable:true}:{no:e&&e.say||"Not done"};}).then(function(t){
      t1=performance.now();if(F)F(false);
      //: ITS END SAID ONCE THE VIEW READ AFTER IT IS DRAWN (`asset_page`, `oiSigned.end`) — the block it replaces gone;
      //: that view's reads named at once (`oiOwnRead`, `oiFreshView`)
      if(!S&&!mine&&window.oiAccountEnd)return window.oiAccountEnd().then(function(){return t;});
      if(!S){again();return t;}
      window.oiFreshView="/api/asset/view";
      return S.end().then(function(){return t;});}).then(function(t){var t2=performance.now();
        if(window.console)console.info("oi-timing "+gesture+": steps "+ms(t0,t1)+" ms · view "+ms(t1,t2)+" ms · press to end "+
          ms(t0,t2)+" ms");
        //: ITS OUTCOME KNOWN TO THE PAGE AT ITS END (framing 84: a stop dragged stays « pending » after a success only)
        window.oiGestureEnd={gesture:gesture,ok:!!t&&!t.no&&!t.enable&&t!==AGAIN};back();
        if(t&&t.enable){if(W)W.drop();return toEnable(coin);}
        //: A NEW PRICE AT THE PRESS (Vincent, 2026-11-19): nothing sent — the block drawn says it, its new figures and
        //: their one press (`Desk.entry_press`); no toast besides. AT THE ENTRY'S OWN STEP TOO (framing 66, revision 3:
        //: its protections removed, the gesture ended on those words, `Desk.entry_still`): the same block, no toast
        if(t&&(t.no===AGAIN||t===AGAIN)){if(W)W.drop();return;}
        say(t&&t.no?t.no:t||(gesture==="enter"?"Order placed":""),W);if(window.oiNoStop&&(S||mine))window.oiNoStop();});},
    function(){if(W)W.drop();if(F)F(false);back();if(S)S.end();});
  function back(){if(mine)P.removeAttribute("aria-busy");HT.removeAttribute("data-oi-gesture");
    if(g.isConnected){g.classList.remove("oiwait");if(!row)g.innerHTML=word;g.disabled=false;g.removeAttribute("aria-busy");}}}
//: CLOSE, ITS REVIEW FIRST, as today's (its rows the server's, `data-oi-close`)
function review(g){var t=g.parentNode.querySelector("template[data-oi-close]"),W=document.createElement("div");W.className="wz";
  W.innerHTML='<div class="scrim"></div><div class="wzbox" role="dialog"><div class="wzh"><h3>Close position</h3><button type="button" '+
    'class="x" aria-label="Close">×</button></div><div class="wzc"></div><div class="wzf"><button type="button" class="no">Cancel'+
    '</button><button type="button" class="cl">Confirm</button></div></div>';
  if(t)W.querySelector(".wzc").appendChild(t.content.cloneNode(true));document.body.appendChild(W);
  W.querySelector(".scrim").onclick=W.querySelector(".x").onclick=W.querySelector(".no").onclick=function(){W.remove();};
  W.querySelector(".cl").onclick=function(){W.remove();run(shown(g),"close");};}
//: « CANCEL » OF A NEW PRICE (Vincent, 2026-11-19; the trader's block's own « Cancel »): nothing sent to Hyperliquid —
//: the preparation saved as it stands, which forgets the new price (`Desk.prepare`), the ticket drawn back in place; the
//: button pressed carries the wait, no read drawn meanwhile (`oiSigned`)
function untie(g){var P=document.getElementById("oiprep"),S=window.oiSigned;
  g.disabled=true;g.setAttribute("aria-busy","true");P.setAttribute("aria-busy","true");if(S)S.start();
  function end(){P.removeAttribute("aria-busy");if(g.isConnected){g.disabled=false;g.removeAttribute("aria-busy");}
    return S?S.end():null;}
  fetch("/api/asset/prepare",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify({coin:P.dataset.coin,changes:{base:P.dataset.rev||"0",page:true}})}).then(end,end);}
//: THE BUTTON SHOWN, NEVER ONE DRAWN OVER (scene S-A rehearsal, 2026-11-19: Confirm pressed, the block's « Close position »
//: unchanged): a position followed every five seconds (lot L5) is drawn again while its sheet is open, the button pressed
//: replaced by its like — the wait goes on the one the block shows now, if any
function shown(g){if(g.isConnected)return g;var k=g.dataset.go?'[data-go="'+g.dataset.go+'"]':g.dataset.wz?'[data-wz="'+g.dataset.wz+'"]':null;
  return k&&document.querySelector("#oiprep[data-signed] "+k)||g;}
//: THE PRICE CONFIRMED IN A WINDOW (`asset_page`, its `.pm`) of a trade signed here — caught before the window's own
//: Confirm, which is the trader's. « SET STOP » (lot L3; UX-B1 10) on a position without one, its row's button carrying
//: the wait; « MOVE STOP », « MOVE TARGET » on a position, « MODIFY ORDER » on the order on the book (lot L4): the
//: window closed at Confirm, the row of the price changed carrying the wait in its value's place
//: A POSITION'S LINE'S WINDOW NEVER (`data-line`, framing 74, lot 3): its own Confirm sends its own market's gesture
document.addEventListener("click",function(e){var c=e.target.closest&&e.target.closest(".pm:not([data-line]) .pmt .pgo"),M=c&&c.closest(".pm"),
  P=c&&document.querySelector("#oiprep[data-signed]"),key=M&&(/^(Entry|Stop|Target)\b/.exec(M.querySelector("h3").textContent)||[])[1],
  held=P&&P.dataset.kind==="held",set=P&&P.querySelector('.set[data-menu="stop"]'),v=M&&M.querySelector(".pin").value.trim();
  if(!P||!key||!(held||P.querySelector('[data-go="cancel-order"]')))return;e.stopPropagation();e.preventDefault();
  var row=P.querySelector('[data-row="'+key.toLowerCase()+'"] [data-menu]');
  var setT=P&&P.querySelector('.set[data-menu="target"]');
  if(!v||c.disabled||busy()||!row)return;M.querySelector(".x").click();if(held&&set&&key==="Stop")return run(set,"stop",v);
  if(held&&setT&&key==="Target")return run(setT,"target",v);
  var o=shownOf(row.dataset.shown);
  if(held)return run(row,key==="Stop"?"move_stop":"move_target",v,o?{shown:o}:null,true);run(row,"modify",v,{key:key.toLowerCase()},true);},true);
//: « REDUCE » (lot L4): the part chosen in today's sheet (`asset_page`, `part`); its Next shows the review in the trader's
//: words — the position, the part, « Reduce N% » and « Keep the position » —; only « Reduce N% » sends it (Codex adversarial
//: review of 509f0bde: Next never sells), of the position shown
document.addEventListener("click",function(e){var c=e.target.closest&&e.target.closest(".wz:not([data-line]) .wzf .go"),W=c&&c.closest(".wz"),
  g=c&&document.querySelector('#oiprep[data-signed][data-kind="held"] [data-wz="reduce"]'),on=W&&W.querySelector(".wzp button.on");
  if(!g||W.querySelector("h3").textContent!=="Reduce")return;e.stopPropagation();e.preventDefault();
  var P=g.closest("#oiprep"),size=String(P.dataset.size).replace("-","");
  if(c.hasAttribute("data-oi-reduce")){W.remove();if(busy())return;return run(g,"reduce",null,{part:c.oiPart,shown:size});}
  var v=on?on.dataset.v:"0.5",pct=Math.round(+v*100)+"%";
  //: EVERY VALUE AS TEXT, NEVER AS MARKUP (security review of 509f0bde, DOM XSS): the nodes made, their text set
  function el(tag,cls,text){var x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x;}
  function row(k,v){var r=el("div","hr");r.append(el("span","",k),el("b","",v));return r;}
  var no=el("button","no","Keep the position"),go=el("button","go","Reduce "+pct);no.type=go.type="button";
  go.setAttribute("data-oi-reduce","");go.oiPart=v;no.onclick=function(){W.remove();};
  W.querySelector(".wzc").replaceChildren(row("Position",size+" "+P.dataset.coin+" · "+(P.dataset.dir==="short"?"Short":"Long")),
    row("Reduce",pct));
  W.querySelector(".wzf").replaceChildren(no,go);},true);
document.addEventListener("click",function(e){var g=e.target.closest&&e.target.closest("#oiprep[data-signed] [data-go],"+
  "#oiprep[data-signed] [data-wz]"),go=g&&(g.dataset.go||g.dataset.wz);
  if(!g||["enable","place","close","cancel-order","cancel-rest","cancel"].indexOf(go)<0)return;e.stopPropagation();e.preventDefault();
  if(g.disabled||g.hasAttribute("aria-busy")||go!=="enable"&&busy())return;
  if(go==="enable")return window.oiWalletLoad(function(){window.oiWallet.enable(g.closest("#oiprep").dataset.coin,enabled);});
  if(go==="cancel")return untie(g);
  //: « CANCEL ORDER », « CANCEL THE REST » (lot L3, §6.4): one gesture, the server's sequence decides by what is filled
  if(go==="close")return review(g);run(g,go==="place"?"enter":go.indexOf("cancel")===0?"cancel":go);},true);
//: A POSITION'S LINE, ITS GESTURES IN PLACE (framing 74, the trading screen, lot 3, « gérer en place »; Vincent's « ok »,
//: 2026-11-27): wherever the account's positions are listed — an asset's Positions tab, the top bar's list on every page —
//: « Set stop », « Move stop » where the relay permits it (`relay.line_gestures`), « Move Target », « Reduce », « Close »:
//: EACH TODAY'S GESTURE AND ITS RELAY CALL (`run`, `oiWallet.run`) ON THE LINE'S MARKET — the press the block makes for
//: the same position and the same price (criterion 7) —, today's window (`price_window.SCRIPT`) or review opened over
//: the line, which never moves; its preview on the chart only for the asset shown (`oiAssetWindow`). Never on a line
//: greyed (its read failed, `oiAccountUnread`), nor while a gesture runs (`busy`)
function lineOf(b){return b.closest(".apr[data-coin],.apc[data-coin],.cpl[data-coin]");}
//: A MARKET'S LINES ON A SURFACE, THE ONE SHOWN FIRST: an asset's tab draws its table and the right column's rows
//: (framing 90, C26), one hidden by the width
function lineVis(xs){return xs.filter(function(x){return x.offsetParent;}).concat(xs.filter(function(x){return !x.offsetParent;}));}
//: ITS BUTTON AS SHOWN NOW (the block's `shown`): its list drawn again while its window was open, the like of the one
//: pressed, on the same surface
function lineShown(b,coin,lg,list){if(b.isConnected)return b;
  var L=lineVis([].filter.call(document.querySelectorAll(list?'.cpop[data-of="oipos"] .apc[data-coin]':'.apos .apr[data-coin],.pcmp .cpl[data-coin],.posx .apr[data-coin]'),
    function(x){return x.dataset.coin===coin;}))[0];return L&&lineBtn(L,lg,b)||b;}
//: ITS BUTTON OF A GESTURE ON A LINE; OF SEVERAL, each naming its order (`data-shown`, Portfolio's stops and Targets), THE
//: ONE OF THE SAME ORDER, never another — a single one whatever its order now: its window's `state` says it changed
function lineBtn(L,lg,b){var xs=[].slice.call(L.querySelectorAll('[data-lg="'+lg+'"]')),o=shownOf(b.dataset.shown);
  if(!o)return lineVis(xs)[0]||null;
  return xs.filter(function(x){return (shownOf(x.dataset.shown)||{}).oid===o.oid;})[0]||(xs.length===1?xs[0]:null);}
function lineEl(tag,cls,text){var x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x;}
//: PORTFOLIO'S (`.wz.pf`, framing 107): a value's parts apart, never by « · », its side and its estimate in their tone
function lineRow(k,v,cls,pf){var r=lineEl("div","hr"),b=lineEl("b",pf?"":cls||"",pf?undefined:v);
  if(pf)v.replace(/^\d{4,}(?=[. ])/,function(n){return (+n).toLocaleString("en-US");}).split(" \u00b7 ").forEach(function(x,i){b.append(i?" ":"",lineEl("span",x==="Long"?"pos":x==="Short"?"neg":x==="excl. funding"?"sub":i?"":cls||"",x));});
  r.append(lineEl("span","",k),b);return r;}
//: A BUTTON THAT SENDS IS NOT READY UNDER THE PRESS THAT DREW IT: Portfolio's windows take the place of what was pressed
function lineArm(b){b.disabled=true;setTimeout(function(){b.disabled=false;},450);}
//: ITS REVIEW, TODAY'S SHEET (`review`), OVER THE LINE — NEVER CLOSING ITS LIST (the top bar's sheet closes at a tap
//: outside it); every value as text, never as markup (security review of 509f0bde)
function lineSheet(title,L,lg){var W=document.createElement("div");W.className=L.closest(".posx")?"wz pf":"wz";W.setAttribute("data-line",L.dataset.coin);
  W.setAttribute("data-lg",lg);
  W.innerHTML='<div class="scrim"></div><div class="wzbox" role="dialog"><div class="wzh"><h3></h3><button type="button" '+
    'class="x" aria-label="Close">×</button></div><div class="wzc"></div><div class="wzf"></div></div>';
  W.querySelector("h3").textContent=title;document.body.appendChild(W);
  //: ITS MARKET SAID WHOLE IN THE TITLE (Portfolio's): two namesakes of two DEXes never confused
  if(W.classList.contains("pf")){var c=L.dataset.coin.split(":"),h=W.querySelector("h3");h.append(" ",lineEl("span","",c[c.length-1]));if(c[1])h.append(" ",lineEl("span","dex",c[0]));}
  function shut(){W.remove();if(W.classList.contains("pf")&&window.oiPfCalm)oiPfCalm();}
  W.querySelector(".scrim").onclick=W.querySelector(".x").onclick=shut;W.addEventListener("click",function(e){e.stopPropagation();});
  return {c:W.querySelector(".wzc"),f:W.querySelector(".wzf"),shut:shut};}
function lineGo(b,L,lg,gesture,price,extra){var coin=L.dataset.coin,list=b.oiList;
  if(HT.hasAttribute("data-oi-gesture"))return;
  if(!busy())return run(lineShown(b,coin,lg,list),gesture,price,extra,true,coin);
  //: A TICKET'S CHANGE IN FLIGHT (the block `aria-busy`, no gesture): THE CONFIRM WAITS FOR IT, NEVER DROPPED IN SILENCE
  //: (second review of the integration of lots 3 and 4: Close's review shut, nothing sent, nothing said) — the page
  //: marked meanwhile, one gesture at a time still; still busy after 15 s, « Not done »
  var g=lineShown(b,coin,lg,list),t0=Date.now();HT.setAttribute("data-oi-gesture",coin);g.classList.add("oiwait");
  (function wait(){var P=document.getElementById("oiprep");
    if(P&&P.getAttribute("aria-busy")==="true"&&Date.now()-t0<15000)return setTimeout(wait,100);
    HT.removeAttribute("data-oi-gesture");var h=lineShown(b,coin,lg,list);g.classList.remove("oiwait");h.classList.remove("oiwait");
    if(busy())return say("Not done");run(h,gesture,price,extra,true,coin);})();}
//: « CLOSE »: ITS REVIEW (the block's rows, `data-review`; never `data-close`, which closes a sheet), then Confirm
function lineClose(b,L){var rows=[];try{rows=JSON.parse(L.dataset.review||"[]");}catch(x){}
  var S=lineSheet("Close position",L,"close"),pf=!!L.closest(".posx");
  rows.forEach(function(r){var m=pf&&/^(.*) \u00b7 limit (.*)$/.exec(r[1]);
    S.c.appendChild(lineRow(r[0],m?m[1]:r[1],r[2],pf));if(m)S.c.appendChild(lineRow("Limit",m[2],"",pf));});
  var no=lineEl("button","no","Cancel"),go=lineEl("button","cl","Confirm");no.type=go.type="button";
  no.onclick=S.shut;go.onclick=function(){S.shut();lineGo(b,L,"close","close");};S.f.append(no,go);if(pf)lineArm(go);}
//: « REDUCE »: ITS PART, TODAY'S (25, 50 or 75 %, `asset_page`, `part`), its Next the review in the trader's words — the
//: position, the part, « Reduce N% » and « Keep the position » —; only « Reduce N% » sends it, of the position shown
function lineReduce(b,L){var v="0.5",S=lineSheet("Reduce",L,"reduce"),size=String(L.dataset.size).replace("-",""),pf=!!L.closest(".posx"),EST={};
  try{EST=JSON.parse(L.dataset.est||"{}");}catch(x){}
  var seg=lineEl("div","seg wzp");[["0.25","25%"],["0.5","50%"],["0.75","75%"]].forEach(function(x){
    var p=lineEl("button",x[0]===v?"on":"",x[1]);p.type="button";p.dataset.v=x[0];p.onclick=function(){v=x[0];
      [].forEach.call(seg.children,function(y){y.classList.toggle("on",y===p);});};seg.appendChild(p);});
  S.c.appendChild(seg);
  var no=lineEl("button","no","Cancel"),next=lineEl("button","go","Next");no.type=next.type="button";no.onclick=S.shut;
  next.onclick=function(){var pct=Math.round(+v*100)+"%",keep=lineEl("button","no","Keep the position"),go=lineEl("button","go","Reduce "+pct);
    keep.type=go.type="button";keep.onclick=S.shut;go.setAttribute("data-oi-reduce","");
    go.onclick=function(){S.shut();lineGo(b,L,"reduce","reduce",null,{part:v,shown:size});};
    var e=pf&&EST[v];
    S.c.replaceChildren(lineRow("Position",size+" "+L.dataset.coin+" · "+(L.dataset.dir==="short"?"Short":"Long"),"",pf),lineRow("Reduce",pct,"",pf));
    if(e)S.c.appendChild(lineRow(e[0],e[1],e[2],true));
    S.f.replaceChildren(keep,go);if(pf)lineArm(go);};
  S.f.append(no,next);}
//: « SET STOP », « MOVE STOP », « MOVE TARGET »: TODAY'S WINDOW, ITS CONTEXT THE LINE'S — its side, its levels from the
//: price now, its RR on the position's own prices, what each level gives it —; CONFIRM AS THE BLOCK'S (above): the field
//: as typed, the window closed at once, the line's price carrying the wait
//: A MARKET'S LINE AS DRAWN NOW, ON THE SURFACE ITS BUTTON WAS PRESSED ON
function lineNow(coin,list){return lineVis([].filter.call(document.querySelectorAll(list?'.cpop[data-of="oipos"] .apc[data-coin]':
  '.apos .apr[data-coin],.pcmp .cpl[data-coin],.posx .apr[data-coin],.posx .apc[data-coin]'),function(x){return x.dataset.coin===coin;}))[0]||null;}
//: THE ORDER A STOP'S OR A TARGET'S PRICE IS (`relay.order_shown`: its id, price and size), named by its « Move » — the
//: relay moves that one or says « changed », never another —; its dollars on its own size, never above the position
function shownOf(j){try{return JSON.parse(j||"null");}catch(x){return null;}}
function named(j){var o=shownOf(j);return o?{shown:o}:null;}
//: ONE NEVER MOVED (a « Stop Limit », a « Take Profit Limit »: `limit`): its window reads it and removes it (`cx.fix`)
window.oiReadOnly=function(j){return !!(shownOf(j)||{}).limit;};
window.oiOrderSize=function(j,held){var o=shownOf(j),z=Math.abs(+held);return o&&+o.sz>0?Math.min(+o.sz,z):z;};
function lineCx(b,L,lg,gesture){var sh=L.dataset.dir==="short",W0=window.oiPriceWindow,coin0=L.dataset.coin,list0=b.oiList,
    //: ITS ORDER, the button's own where it names one, else the line's; its price
    k0=lg.replace("move_",""),on=b.dataset.shown||L.dataset[k0+"Shown"],px0=b.dataset.v||L.dataset[k0]||"",set={entry:L.dataset.entry,stop:L.dataset.stop,target:L.dataset.target};
  set[k0]=px0;
  function now(){var n=lineNow(coin0,list0);return n&&lineBtn(n,lg,b);}
  //: ITS TITLE NAMES THE ASSET (product design review, 2026-11-29: from the bar's list, which position is touched?)
  return {coin:L.dataset.coin,line:L.dataset.coin,side:(L.dataset.coin?L.dataset.coin+" \u00b7 ":"")+(sh?"Short":"Long"),
    mv:function(){return {direction:sh?"short":"long",reference:"price"};},
    set:set,shown:on,px:px0,held:L.dataset.size,cover:b.dataset.cover,fix:b.hasAttribute("data-fix")||oiReadOnly(on),
    at:function(o,k){if(!L.dataset.size||!L.dataset.entry)return "";
      var x=(sh?-1:1)*oiOrderSize(on,L.dataset.size)*(+o.price-(+L.dataset.entry));
      return "<small>At the "+(k==="target"?"Target":"stop")+" "+W0.money(x)+"</small>";},
    //: THE ESTIMATED P&L AT THE PRICE TYPED (Vincent, 2026-12-06): the position's average entry and its size left, its
    //: side — gross, whatever the field; nothing without them
    pnl:function(px,k){var e=+L.dataset.entry,z=oiOrderSize(on,L.dataset.size);
      return k==="entry"||!(e>0)||!(z>0)||!(px>0)?null:(sh?-1:1)*z*(px-e);},
    //: WHAT IT ACTS ON (`price_window`, `state`): its line greyed, the account not read; its line or its gesture gone;
    //: else the position's side, entry, size, stop and Target as its line says them now
    state:function(){var n=lineNow(coin0,list0);if(n&&n.closest(".oi-view,[inert]"))return "unread";
      var g=n&&lineBtn(n,lg,b);if(!g||g.disabled)return "gone";
      return [n.dataset.dir,n.dataset.entry,n.dataset.size,n.dataset.stop,n.dataset.target,n.dataset.stopShown,n.dataset.targetShown,
        g.dataset.v,g.dataset.shown,g.dataset.cover].join("|");},
    back:now,again:function(){var g=now();if(!g)return null;g.click();return W0.current();},
    confirm:function(a){if(!a.field||a.go.disabled||busy())return;W0.close();
      lineGo(b,L,lg,gesture,a.field,/^move_/.test(lg)?named(on):null);},
    //: ITS LEVEL REMOVED WHERE THE RELAY TAKES IT (Vincent, 2026-11-29; the line's `data-rm`, `relay.line_gestures`)
    remove:/^move_/.test(lg)&&(" "+(L.dataset.rm||"")+" ").indexOf(" "+lg.slice(5)+" ")>=0?{
      word:lg==="move_stop"?"Remove stop":"Remove Target",
      //: THE PRICE IT SHOWS NAMED (the review of these gestures, finding 5): of several, that one removed
      go:function(){if(busy())return;W0.close();lineGo(b,L,lg,"remove_"+k0,px0||null,named(on));}}:null};}
//: « SET TARGET » (framing 74, §4.3): the Target's window, its gesture `target` (`relay._set_target`)
var LG={stop:["stop","stop"],target:["target","target"],move_stop:["stop","move_stop"],move_target:["target","move_target"]};
//: THE BLOCK'S LEVEL REMOVED FROM ITS WINDOW (Vincent, 2026-11-29; `asset_page`'s `data-rm`): a position's « Remove stop »,
//: « Remove Target »; an order on the book's, its « Modify order » without it — its row carrying the wait
window.oiBlockRemove=function(key){var P=document.querySelector("#oiprep[data-signed]");if(!P||busy())return;
  var row=P.querySelector('[data-row="'+key+'"] [data-menu]'),o=row&&shownOf(row.dataset.shown);if(!row)return;
  if(window.oiPriceWindow)oiPriceWindow.close();
  if(P.dataset.kind==="held")return run(row,"remove_"+key,row.dataset.v||null,o?{shown:o}:null,true);
  run(row,"modify",null,{key:key,remove:true},true);};
//: A ROW'S MENU PLACED ON THE SCREEN, ON A DESKTOP (Vincent, 2026-12-06; `.lgmn`'s CSS): fixed under its button, its
//: right edge on the button's; above it when the room under is short; never cut by the table nor the panel that
//: scroll around it — placed again as they move. Still its row's child:
//: its buttons act on that row alone (`lineOf`). Escape closes it, the focus back on its button
function menuPlace(m){var n=m.querySelector(".lgmn");if(!n)return;n.style.cssText="";
  if(!m.open||m.closest(".cpop")||window.innerWidth<900)return;
  var r=m.querySelector("summary").getBoundingClientRect(),h=n.offsetHeight,w=n.offsetWidth,
    up=r.bottom+4+h>window.innerHeight-8&&r.top-4-h>=8;
  n.style.position="fixed";n.style.right="auto";n.style.left=Math.max(8,r.right-w)+"px";n.style.top=(up?r.top-4-h:r.bottom+4)+"px";}
document.addEventListener("toggle",function(e){var m=e.target;if(m&&m.matches&&m.matches("details.lgm"))menuPlace(m);},true);
function menusPlace(){[].forEach.call(document.querySelectorAll("details.lgm[open]"),menuPlace);}
document.addEventListener("scroll",menusPlace,true);window.addEventListener("resize",menusPlace);
document.addEventListener("keydown",function(e){if(e.key!=="Escape")return;var m=document.querySelector("details.lgm[open]");if(!m)return;
  m.open=false;var s=m.querySelector("summary");if(s)s.focus();});
//: A LINE'S MENU (Reduce, Close) CLOSED BY A PRESS ELSEWHERE, AND BY ITS OWN CHOICE
document.addEventListener("click",function(e){[].forEach.call(document.querySelectorAll("details.lgm[open]"),function(m){
  if(!m.contains(e.target)||e.target.closest("[data-lg]"))m.open=false;});},true);
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("[data-lg]"),L=b&&lineOf(b);if(!L)return;
  e.preventDefault();e.stopPropagation();
  //: ITS SURFACE KNOWN AT THE PRESS (review of lot 3, finding 2: drawn again meanwhile, the button pressed is no longer in it)
  b.oiList=!!b.closest(".cpop");
  //: ONLY A GESTURE UNDER WAY KEEPS IT CLOSED (review of the integration of lots 3 and 4, finding 1: a ticket's change in
  //: flight — lot 4's size, saved when its field is left by this very press — swallowed the press): opening sends
  //: nothing; its Confirm still waits for the block (`busy()`)
  if(b.disabled||b.hasAttribute("aria-busy")||L.closest(".oi-view,[inert]")||HT.hasAttribute("data-oi-gesture"))return;
  var lg=b.dataset.lg,W0=window.oiPriceWindow;
  if(lg==="close")return lineClose(b,L);
  if(lg==="reduce")return lineReduce(b,L);
  if(!LG[lg]||!W0)return;var key=LG[lg][0],cx=lineCx(b,L,lg,LG[lg][1]);
  //: THE CHART'S PREVIEW ON A COMPUTER ONLY (review of the integration, finding 3; criterion 8): on a phone the page's
  //: window puts the page on its chart, the line pressed off the screen — a line's is the sheet any other line opens
  //: — ON THE ASSET'S OWN PAGE AT EVERY WIDTH, WHICH OPENS ITS TICKET'S EDITOR FOR THE POSITION IT HOLDS (`oiAssetWindow`)
  //: PORTFOLIO DRAWS ITS OWN (`portfolio_page.PF_JS`), the same context
  if(window.oiPfSkin&&L.closest(".posx"))cx.skin=window.oiPfSkin(L,lg,cx);
  var m=window.oiAssetWindow&&window.oiAssetCoin===L.dataset.coin?window.oiAssetWindow(b,key,cx)
    :W0.open(b,key,cx);
  if(m){m.setAttribute("data-lg",lg);if(cx.skin)[].forEach.call(m.querySelectorAll(".prm"),lineArm);}});})();
"""


#: SEARCH, A PALETTE (framing 61, N4; its drawing framing 107's): opened by the top bar's Search, ⌘K or Ctrl+K, on every
#: page; the first markets of `search.json` by 24h volume, a market's name typed narrows them, ↑ ↓ move, ↵ opens
#: the market's page, Esc closes. THE ACCOUNT MENU'S COPY (N3): the whole address, said by a toast
PALETTE_JS = r"""
(function(){var K=null,S=null,rows=null,sel=0,shown=[],FROM=null;
var mac=/Mac|iPhone|iPad/.test(navigator.platform||navigator.userAgent||"");
[].forEach.call(document.querySelectorAll(".sfind kbd"),function(k){if(!mac)k.textContent="Ctrl K";});
function esc(t){return String(t).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
//: A FIGURE NO LONGER CURRENT IS NEVER SHOWN AS CURRENT (GPT's review of bb356467: a read refused after a minute left
//: the old prices standing): the markets stay, open as ever, their figures blurred, « Data delayed » in the field (framing 107)
var stale=false;
function row(r,i){var U=stale?' aria-hidden="true"':"",f=function(v){return v==null?'<span class="kna">N/A</span>':esc(v);};
  return '<a class="krow" role="option" id="kr'+i+'" href="'+esc(r.h)+'" aria-selected="'+(i===sel)+'">'
  +'<img class="logo" src="'+esc(r.l)+'" alt="" loading="lazy" onerror="this.style.visibility=\'hidden\'">'
  +'<span class="kn">'+esc(r.n)+(r.x?'<span class="dex">'+esc(r.x)+'</span>':'')+'</span>'
  +'<span class="klv"'+U+'>'+(!r.w?"":'<i>'+esc(r.w[0])+'</i> '+esc(r.w[1]))+'</span>'
  +'<span class="kp"'+U+'>'+f(r.p)+'</span><span class="kd '+r.t+'"'+U+'>'+f(r.d)+'</span></a>';}
function draw(){if(!K)return;var q=K.querySelector("input").value.trim().toLowerCase(),l=K.querySelector(".klist");
  K.classList.toggle("late",stale);
  if(!rows){shown=[];l.innerHTML=rows===false?'<div class="knr"><span>Not read</span><button type="button" class="abt">Try again</button></div>'
      :[3,3,4,5,3,4,3,5,4,3].map(function(n){return '<div class="krow kwt" aria-hidden="true"><i></i><span>'+"MARKETS".slice(0,n)
        +'</span><span class="kp">$00.000</span><span class="kd">+0.0%</span></div>';}).join("");
    var B=l.querySelector("button");if(B)B.onclick=function(){rows=null;draw();K.querySelector("input").focus();read();};return;}
  //: THE NAMES THAT BEGIN BY IT, THEN THOSE THAT HOLD IT, each by volume (framing 107); every market, scrolled
  var a=[],b=[];rows.forEach(function(r){var n=r.n.toLowerCase(),c=r.c.toLowerCase();
    if(!q||n.indexOf(q)===0||c.indexOf(q)===0)a.push(r);else if(n.indexOf(q)>0)b.push(r);});
  shown=a.concat(b);
  sel=Math.max(0,Math.min(sel,shown.length-1));
  l.innerHTML=shown.length?shown.map(row).join(""):'<div class="knone">No market</div>';
  K.querySelector("input").setAttribute("aria-activedescendant",shown.length?"kr"+sel:"");}
function move(d){if(!shown.length)return;sel=Math.max(0,Math.min(sel+d,shown.length-1));
  [].forEach.call(K.querySelectorAll(".krow"),function(a,i){a.setAttribute("aria-selected",i===sel?"true":"false");});
  K.querySelector("input").setAttribute("aria-activedescendant","kr"+sel);
  var a=K.querySelector("#kr"+sel);if(a)a.scrollIntoView({block:"nearest"});}
function close(){if(!K)return;K.remove();S.remove();K=S=null;document.documentElement.classList.remove("kopen");
  if(FROM&&document.contains(FROM))FROM.focus();FROM=null;}
function open(from){if(K)return close();FROM=from||document.activeElement;sel=0;
  S=document.createElement("div");S.className="kscrim";S.onclick=close;document.body.appendChild(S);
  K=document.createElement("div");K.className="kpal";K.setAttribute("role","dialog");K.setAttribute("aria-modal","true");
  K.setAttribute("aria-label","Search");
  K.innerHTML='<div class="khead"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"></circle><path d="M20 20l-4.2-4.2"></path></svg>'
   +'<input type="search" autocomplete="off" spellcheck="false" placeholder="Search" aria-label="Search" role="combobox" aria-controls="klist" aria-expanded="true">'
   +'<span class="kld">Data delayed</span><button type="button" class="kx" aria-label="Close"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 7l10 10M17 7L7 17"></path></svg></button></div>'
   +'<div class="klist" id="klist" role="listbox"></div>';
  document.body.appendChild(K);document.documentElement.classList.add("kopen");
  var i=K.querySelector("input");i.focus();K.querySelector(".kx").onclick=close;
  i.addEventListener("input",function(){sel=0;draw();});
  i.addEventListener("keydown",function(e){if(e.key==="ArrowDown"){e.preventDefault();move(1);}
    else if(e.key==="ArrowUp"){e.preventDefault();move(-1);}
    else if(e.key==="Enter"){e.preventDefault();var r=shown[sel];if(r)location.href=r.h;}});
  draw();
  //: READ AGAIN AT EACH OPENING ONCE A MINUTE OLD (Codex on 910530bc: a page left open showed the first read's prices as
  //: current) — the last rows stay shown while the new read answers, never stale ones presented as fresh
  if(!rows||Date.now()-(window.oiSearchAt||0)>=60000)read();}
function read(){fetch("search.json",{cache:"no-store"}).then(function(r){if(!r.ok)throw r.status;return r.json();})
    .then(function(j){rows=j.rows||[];stale=false;window.oiSearchAt=Date.now();draw();})
    .catch(function(){if(!rows)rows=false;else stale=true;draw();});}
document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("[data-palette]");
  if(a){e.preventDefault();open(a);return;}
  var c=e.target.closest&&e.target.closest("[data-copy]");if(!c)return;e.preventDefault();
  var v=c.dataset.copy,ok=function(){if(window.oiUI)oiUI.toast(true,"Address copied","");};
  if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(v).then(ok,function(){fall(v);ok();});
  else{fall(v);ok();}});
function fall(v){var t=document.createElement("textarea");t.value=v;t.style.position="fixed";t.style.opacity="0";
  document.body.appendChild(t);t.select();try{document.execCommand("copy");}catch(x){}t.remove();}
document.addEventListener("keydown",function(e){
  if((e.metaKey||e.ctrlKey)&&!e.altKey&&(e.key==="k"||e.key==="K")){e.preventDefault();open();return;}
  if(K&&e.key==="Escape"){e.preventDefault();e.stopPropagation();close();}},true);
window.oiSearch={open:open,close:close};})();
"""


def tabs(name: str, items) -> str:
    """A DESKTOP'S TABS (the mockups validated by Vincent, 2026-11-10, § 1), Hyperliquid's Portfolio's: `items`
    `(key, label, count)`, the count after its label; each section after carries `data-<name>="<key>"`. Hidden on a
    phone, where every section shows in the one list."""
    return (f'<div class="otabs" role="tablist" data-tabs="{h(name)}">' + "".join(
        f'<button type="button" role="tab" data-t="{h(k)}" aria-selected="{"true" if i == 0 else "false"}">{h(label)}'
        f'{f"<em>{n}</em>" if n else ""}</button>' for i, (k, label, n) in enumerate(items)) + "</div>")


def skeleton(tag: str = "b", *, cls: str = "", attrs: str = "") -> str:
    """THE SKELETON (the design system's, 2026-10-14): a value the page loads after it is served, a shimmering block
    of its width, no word — `window.oiSk` (`LIVE_JS`) puts the value in its place, or « — » on a real failure."""
    return f'<{tag} class="{(cls + " ") if cls else ""}oi-sk" aria-busy="true"{attrs}></{tag}>'


def seeded(now_px, coin: str, *, tag: str = "span", cls: str = "") -> str:
    """THE ORDER NETWORK'S PRICE AT ONCE (Vincent, 2026-11-15: « Le prix initial doit être récent, horodaté, issu du bon
    réseau et conserver sa définition actuelle »): the mid the desk has just read (`now_px`: `({coin: mid}, at_ms)`,
    `Service.display_mids`), dated by its read (`data-seed`, `data-at`) — the stream confirms it or `LIVE_JS` withdraws it
    30 s after its read; no such price, the skeleton, never another network's."""
    mid = (now_px or ({}, None))[0].get(coin)
    if mid is None:
        return skeleton(tag, cls=cls, attrs=" data-px")
    return (f'<{tag}{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} data-px data-seed data-at="{int(now_px[1])}">'
            f'{h(price_text(Decimal(mid)))}</{tag}>')


#: WITHDRAWN AT ITS DEADLINE BY THE PAGE ITSELF (Codex's adversarial review of 9a3fcfd1: only `oi.js`, loaded last,
#: withdrew it — late or failed, the price stayed): this script, at the page's top, withdraws every price of this read
#: still unconfirmed 30 s after it (`LIVE_JS`'s SEED_MS, two cycles of the display) — timed from the page's first byte,
#: checked every second, prices parsed later too
SEED_GUARD = ('(function(N){var n=performance.getEntriesByType&&performance.getEntriesByType("navigation")[0],'
              'end=(n&&n.responseStart>0?n.responseStart:performance.now())+30000-(N.now-N.at);'
              'setInterval(function(){if(performance.now()<end)return;'
              '[].forEach.call(document.querySelectorAll("[data-px][data-seed]"),function(e){'
              'if(+e.getAttribute("data-at")<=N.at){e.removeAttribute("data-seed");e.removeAttribute("data-at");'
              'e.classList.add("abs");e.textContent="\\u2014";}});},1000);})(window.oiNow);')


def seed_script(now_px, net: str, now_ms: int) -> str:
    """THE SAME READ FOR THE PAGE'S OTHER PRICES OF ITS NETWORK (its rows): `window.oiNow`, read by `LIVE_JS` — the
    network, the read's time, the desk's time now (the browser's clock against the desk's), the mids."""
    if not now_px:
        return ""
    doc = json.dumps({"net": net, "at": int(now_px[1]), "now": int(now_ms), "mids": now_px[0]}, separators=(",", ":"))
    return "<script>window.oiNow=" + doc.replace("</", "<\\/") + ";" + SEED_GUARD + "</script>"


def seed_now(page: str, now_ms: int) -> str:
    """THE DESK'S TIME AS THE PAGE LEAVES IT (Codex's adversarial review of 8f47c491: taken before the page's work, seconds
    of it made the browser's clock run behind and a price live past its 15 s): `window.oiNow`'s « now », set last."""
    return re.sub(r'(<script>window\.oiNow=\{[^<]*?"now":)-?\d+', lambda m: m.group(1) + str(int(now_ms)), page, count=1)


#: A MARKET'S IMAGE BY HYPERLIQUID'S OWN NAME FOR IT (Vincent, 2026-11-27: « beaucoup d'images d'assets manquent, notamment
#: sur la page Markets »): Hyperliquid names a thousand-unit market's icon after its token (its app: `kPEPE` drawn from
#: `PEPE.svg`, the `km:` dex's markets aside) — `kPEPE.svg` answers its app's HTML page. Every image a page draws, the
#: server's rows and its scripts' (Markets, the asset's pane, the lists), asked by the market's name and refused, is asked
#: again once by Hyperliquid's in the pages' shared script, and shown when it loads — every other image as before; the
#: pages and their scripts, pinned references, untouched
LOGO_JS = r"""
function oiLogoName(c){return c.charAt(0)==="k"&&c.indexOf("km:")!==0?c.slice(1):c;}
//: AND A BUILDER'S MARKET WHOSE ICON HYPERLIQUID DOES NOT SERVE, THE SAME TICKER'S ON ANOTHER DEX (Vincent, 2026-11-27
//: « ok go »: `io:NVDA` drawn from `xyz:NVDA.svg`): after its own, Hyperliquid's name for it, the builder `xyz`'s, its
//: own dex's — each asked once, in turn, as the one before is refused
function oiLogoNames(c){var out=[],n=oiLogoName(c),i=c.indexOf(":");if(n!==c)out.push(n);
  if(i>0){var t=c.slice(i+1);if(c.slice(0,i)!=="xyz")out.push("xyz:"+t);out.push(oiLogoName(t));}
  return out.filter(function(x,k){return x!==c&&out.indexOf(x)===k;});}
//: A MARKET WITHOUT A LOGO SHOWS ITS INITIAL (M2, Vincent's remark on MRNA, AVGO, BE: a hole read as missing), in the
//: logo's grey round — once every name was refused, never a blank
function oiLogoInitial(i,c){var t=c.slice(c.indexOf(":")+1),s=document.createElement("span");s.className=i.className+" lt";if(i.id)s.id=i.id;
  s.setAttribute("aria-hidden","true");s.textContent=(oiLogoName(t).charAt(0)||"?").toUpperCase();if(i.parentNode)i.parentNode.replaceChild(s,i);}
function oiLogoFix(i){if(!i||i.tagName!=="IMG"||!i.classList.contains("logo"))return;
  var m=/\/coins\/([^\/?#]+)\.svg$/.exec(i.src||"");if(!m)return;
  var first=i.dataset.oiFirst||decodeURIComponent(m[1]),k=+(i.dataset.oiTry||0),names=oiLogoNames(first);
  if(k>=names.length)return oiLogoInitial(i,first);i.dataset.oiFirst=first;i.dataset.oiTry=String(k+1);
  if(!i.dataset.oiLoad){i.dataset.oiLoad="1";i.addEventListener("load",function(){i.style.visibility="";});}
  i.src=i.src.slice(0,m.index)+"/coins/"+encodeURIComponent(names[k]).replace(/%3A/g,":")+".svg";}
document.addEventListener("error",function(e){oiLogoFix(e.target);},true);
//: AND THOSE THAT FAILED BEFORE THIS SCRIPT RAN
[].forEach.call(document.querySelectorAll("img.logo"),function(i){if(i.complete&&!i.naturalWidth)oiLogoFix(i);});
"""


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


def asset_href(coin: str, origin: "int | None" = None) -> str:
    """AN ASSET'S PAGE (manual trade process mandate, revision 6, §0quinquies.7): one per asset, whatever the way in;
    `origin`, the Markets column it was opened from — its left pane (`?from=`)."""
    return f"/asset/{slug(coin)}/" + (f"?from={int(origin)}" if origin is not None else "")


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


#: THE ACCOUNT A PAGE NAMES, CARRIED BY THE REQUEST OR THE RENDER THAT DRAWS IT, NEVER BY THE PROCESS (beta Mainnet
#: mandate rev. 3, §4.1; plan A2, lot L1): the account's public address — the desktop's account chip and Portfolio's
#: settings (Portfolio mandate rev. 3, §1.1) — and HOW MANY OF THE THREE RISK SETTINGS ARE SET (§1.2: fewer than three
#: puts a green dot on the menus' Risk). The decisions service answers on several threads at once: module globals
#: swapped by `account()` let one request render another's account; a context variable is each thread's own, and a
#: job a request starts carries it (`web_decide.Desk._background`). Unset, a page names no account — a visitor's page.
#: The same account names the files a page reads (`account_files`, lot L2).
from openinterests.account.files import _ACCOUNT, account  # noqa: E402,F401 — `ui.account(address, risk_steps)`, as before
DOT = '<i class="odot" aria-label="To set"></i>'


def __getattr__(name):
    """`ui.ACCOUNT` and `ui.RISK_STEPS`, read: the current request's, None outside one."""
    if name == "ACCOUNT":
        return _ACCOUNT.get()[0]
    if name == "RISK_STEPS":
        return _ACCOUNT.get()[1]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def risk_incomplete() -> bool:
    """Is the risk profile read and not complete (§1.2)? Unread is not incomplete: no dot on a guess."""
    steps = _ACCOUNT.get()[1]
    return steps is not None and steps < 3


def account_chip(network: "str | None") -> str:
    """THE ACCOUNT CHIP AT THE TOP RIGHT (framing 61, N3): the short address and ▾, opening the account menu — never
    Portfolio, already in the bar; a green dot while the risk profile is not complete. Nothing while the account is
    unread."""
    address = _ACCOUNT.get()[0]
    if not address:
        return ""
    from openinterests.account.profile import short_address
    dot = DOT if risk_incomplete() else ""
    #: ON A PHONE A SQUARE BUTTON, ITS WALLET (framing 107): its address on a desktop
    return (f'<button type="button" class="achip" data-sheet="oiacct" aria-haspopup="dialog" aria-label="Account">'
            f'<span class="aad">{h(short_address(address))}</span>{ICON_WALLET}{dot}{ICON_DOWN}</button>'
            + account_menu(network))


def account_menu(network: "str | None") -> str:
    """THE ACCOUNT MENU (N3): the address — its short form shown, Copy copies it whole — and the network, which left the
    top bar (Vincent, 2026-11-13); on Mainnet (`network` None) no network named — never « Mainnet » in a journey
    (Vincent, 2026-10-19). A panel under the chip on a desktop, a bottom sheet on a phone (`sheet`)."""
    from openinterests.account.profile import short_address
    address = _ACCOUNT.get()[0]
    rows = (f'<div class="srow aaddr"><span>{h(short_address(address))}</span>'
            f'<button type="button" class="acopy" data-copy="{h(address)}" data-close>{ICON_COPY}Copy</button></div>')
    if network:
        rows += f'<div class="srow anw"><span>Network</span><b class="anet">{h(network)}</b></div>'
    rows += "<hr>"
    #: THE CHIP'S GREEN DOT SAYS THE RISK PROFILE IS TO SET (independent review of lot 3): its menu leads there
    if risk_incomplete():
        rows += '<a class="srow arisk" href="portfolio/risk/set/"><span>Set my risk</span>' + DOT + '</a>'
    #: SETTINGS, THE ACCOUNT'S (Vincent, 2026-11-20: « dans le menu du profil dans le corner droit, plutôt que dans
    #: Portfolio »): one place, here
    #: NOTIFICATIONS, EVERY ACCOUNT'S, ITS ROW ABOVE SETTINGS (epic-spotting-notifications, story 7.4, SP-REQ-49;
    #: mock-ups `menu-account-*-menu` of framing 95), drawn as the menu's other rows (framing 107: no chevron)
    rows += '<a class="srow anot" href="profile/notifications/"><span>Notifications</span></a>'
    rows += '<a class="srow aset" href="portfolio/settings/"><span>Settings</span></a>'
    #: SIGN OUT, IN « SESSION » MODE ONLY (plan A5 §6, mockup 18): this browser's session closed (`wallet.py`)
    from openinterests.account import request
    if request.mode() == request.SESSION:
        rows += (f'<hr><button type="button" class="srow aout" data-oi-signout data-account="{h(address.lower())}" data-close>'
                 '<span>Sign out</span></button>')
    return sheet("oiacct", "Account", rows)


def info(text: str) -> str:
    """A ⓘ BESIDE A FIELD (Vincent, 2026-11-09: any secondary information behind a ⓘ): one line, said on a tap."""
    return f'<button type="button" class="oii" aria-label="More" data-tip="{h(text)}">{ICON_INFO}</button>'


def sheet(ident: str, title: str, body: str) -> str:
    """A SHEET'S CONTENT, opened by a button `data-sheet="<ident>"` (`LIVE_JS`, `oiUI`): its title, then `body`."""
    return f'<template id="{h(ident)}" data-title="{h(title)}">{body}</template>'


def search_field() -> str:
    """SEARCH IN THE TOP BAR (N4): a field and its shortcut on a desktop, an icon on a phone; either opens the palette
    (`PALETTE_JS`), ⌘K or Ctrl+K too — the Search page its address without the script."""
    return (f'<a class="sfind" href="search.html" data-palette aria-label="Search" aria-keyshortcuts="Meta+K Control+K">'
            f'{ICON_SEARCH}<span>Search</span><kbd>⌘K</kbd></a>')


#: THE CHIP'S PLACE ON A COMMON PAGE (plan A3, lot 2): a skeleton of a chip's width until the account's part puts the
#: account's chip there (`LIVE_JS`); a visitor's page removes it. Its width a short address's median (« 0x6a6a…6a6a »,
#: measured over 300 addresses): the search field beside it moves by the difference only, a few pixels
CHIP_SLOT = (f'<span class="oi-sk achk" data-oi-chip aria-busy="true">0x6a6a\u20266a6a{ICON_DOWN}</span>')


#: THE ACCOUNT'S PLACE IN THE TOP BAR (framing 74, lot 1; Vincent, 2026-11-27): Available and the positions button, put
#: there by the account's read (`LIVE_JS`, `oiAccountDraw`) — empty and hidden for a visitor and until it answers;
#: their list, the button's sheet (`account_bar`)
ACCOUNT_SLOT = '<span class="oiacc" data-oi-acc hidden></span>'
#: ITS TITLES ITS PARTS' (framing 88, C21: « Positions », « Open orders »), none above them
POSITIONS_SHEET = '<template id="oipos" data-label="Positions and orders"></template>'


CONNECT_FILE = "connect.html"


def account_page(title: str, rows: str, *, back: str = "", after: str = "") -> str:
    """A PAGE OF THE ACCOUNT MENU (framing 107, group 3): its title, its way back before it, its rows in one column."""
    way = f'<a href="{h(back)}" aria-label="Back to Settings">{ICON_BACK}</a>' if back else ""
    return (f'<div class="acol"><div class="atop">{way}<h1>{h(title)}</h1></div>'
            + (f'<div class="arows">{rows}</div>' if rows else "") + after + "</div>")


def account_row(name: str, end: str = "", *, second: str = "", cls: str = "", href: str = "", out: bool = False) -> str:
    """One of its rows: `name` and `end` as given, `second` under the name; `href`, the row a link (`out`, a new tab)."""
    k = f'<span class="k"><b>{name}</b><small>{second}</small></span>' if second else f'<span class="k">{name}</span>'
    cls = " ".join(x for x in ("arow", "two" if second or "<small>" in end else "", cls) if x)
    if href:
        tab = ' target="_blank" rel="noopener noreferrer"' if out else ""
        return f'<a class="{cls}" href="{h(href)}"{tab}>{k}<span class="e">{ICON_OUT if out else ICON_NEXT}</span></a>'
    return f'<div class="{cls}">{k}{end}</div>'


def connect_page() -> str:
    """A PERSONAL PAGE ASKED WITHOUT A SESSION (plan A5 §5, I6; mockup UX-B1 22): its frame, empty — never an empty
    portfolio —, the chip's place a visitor's « Connect » once the part says so, the Connect window opened once the
    session is asked (`LIVE_JS`, `data-oi-arrive`): arrived by a link from another site, a session there, the same
    address loaded again. PORTFOLIO'S OWN ADDRESS draws the page at zero instead (`portfolio_page.zero`, inert in its
    template until nobody is known to be signed in). Sent with its 401 by the dashboard (`CONNECT_FILE`) and by the desk."""
    from .portfolio_page import zero
    return shell("Portfolio", "Portfolio", f'<template id="oizero">{zero()}</template><template id="oiown">{account_page("", "")}</template>', common=True).replace(
        '<html lang="en" data-oi-part="wait">', '<html lang="en" data-oi-part="wait" data-oi-arrive>', 1)


#: A BROWSER THAT WAS A VISITOR AT ITS LAST PAGE (Vincent, 2026-11-21: « Quand j'utilise l'app en déconnecté, j'ai vu que
#: l'onglet portfolio s'affiche brièvement à chaque clic sur une page »): its next page hides the Portfolio tab before its
#: first paint — the common pages are everybody's bytes, the tab removed only once the account's part answers. One word
#: in its storage, `oi.visitor`, no account: set by a 401 (`LIVE_JS`, `asset_page`), removed by a session's part or a
#: sign-in (`wallet`). A first visit, or a session ended elsewhere, shows it until the part answers, as before
VISITOR_BODY = ('try{if(localStorage.getItem("oi.visitor")==="1")'
                'document.documentElement.classList.add("oi-visitor");}catch(e){}')
#: ALLOWED BY ITS HASH WHERE THE POLICY IS STRICT (`policy._static`; Codex review of 20d1edaf: the asset's page refused it)
VISITOR_JS = f"<script>{VISITOR_BODY}</script>"
#: THE BRAND'S MARK ON THE APP'S TAB (Vincent, 2026-11-25: the app's tab showed the browser's globe — « tu n'as pas
#: appliqué les assets de partout ? »): the landing's own icon (`web/landing/assets/favicon.svg`, pinned equal by
#: `tests/test_app_icon.py`), inline — no file to serve, allowed by every page's policy (`img-src … data:`)
ICON_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" '
            'fill="#0A0A0B"/><g transform="translate(4 4)" fill="none" stroke="#4ADE80" stroke-width="2.8" '
            'stroke-linecap="round"><path d="M18.55 7.41A8 8 0 1 0 18.55 16.59"/><path d="M12 12H22"/></g></svg>')
#: THE SAME MARK IN THE TOP BAR, WITHOUT ITS GROUND (framing 107)
ICON_LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><g transform="translate(4 4)" fill="none" stroke="var(--oi-logo)" '
             'stroke-width="2.8" stroke-linecap="round"><path d="M18.55 7.41A8 8 0 1 0 18.55 16.59"/><path d="M12 12H22"/></g></svg>')
ICON_LINK = ('<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,'
             + _url_quote(ICON_SVG, safe=" =:/,.") + '">')


#: THE BROWSER TAB'S TITLE (framing 88, C20, as Hyperliquid's « 659.41 | META (xyz) | Hyperliquid »): every page
#: « Open Interests »; an asset's page its price and its name before it (`asset_page.tab_title`)
TAB = "Open Interests"


def shell(title: str, active: str, body: str, *, network: "str | None" = None, tabs: bool = True,
          wide: bool = False, heading: bool = True, common: bool = False, tab: "str | None" = None) -> str:
    """A page of the frozen UX. A detail view (`tabs=False`) has its back button and
    its buttons held at the bottom, no tab bar (Vincent, 2026-10-05). ONE GRID (framing 61, N1): the top bar —
    Home · Markets · Portfolio (lot H1), Search, the account chip — on the content's left edge; the network in the account
    menu (N3), « Testnet », never Mainnet (Vincent, 2026-10-19). On a phone the bar names the page (`heading`), its
    search and its chip; the tabs at the bottom. A COMMON PAGE (`common`, plan A3, lot 2) — the same bytes for everybody
    — says it waits for its account's part (`data-oi-part`), the chip's place a skeleton."""
    if network is None:
        from openinterests.execution import network as net
        network = net.shown()
    names = [t for t, _ in TABS]
    #: SEARCH IS NO TAB: its page keeps Markets lit
    lit = "Markets" if active == "Search" else active
    bar = "".join(f'<a class="{"on" if t == lit else ""}"{" aria-current=" + chr(34) + "page" + chr(34) if t == lit else ""} href="{href}">'
                  f'<svg viewBox="0 0 24 24" aria-hidden="true">{TAB_ICONS[t]}</svg>{t}</a>'
                  for t, href in PHONE_TABS)
    desk = "".join(f'<a class="{"on" if t == lit else ""}"{" aria-current=" + chr(34) + "page" + chr(34) if t == lit else ""} href="{href}">{t}</a>' for t, href in TABS)
    named = f'<b class="ttl">{h(active)}</b>' if tabs and heading and active in names else ""
    return (f'<!doctype html><html lang="en"{" data-oi-part=" + chr(34) + "wait" + chr(34) if common else ""}>'
            f'<head><meta charset="utf-8">{VISITOR_JS}'
            f'<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            f'<base href="/"><title>{h(tab or TAB)}</title>{ICON_LINK}<link rel="stylesheet" href="{FONTS}">'
            f'<link rel="stylesheet" href="{STYLE_FILE}"></head><body{"" if tabs else " class=detail"}><div class="wrap">'
            f'<div class="top"><span class="oilogo">{ICON_LOGO}</span>{named}<nav class="desk">{desk}</nav><span class="grow"></span>{ACCOUNT_SLOT}'
            f'{search_field()}{CHIP_SLOT if common else account_chip(network)}</div>{TAPE}{POSITIONS_SHEET}'
            f'<div class="page{" wide" if wide else ""}">{body}</div></div>' + (f'<nav class="tabs">{bar}</nav>' if tabs else "")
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
    if f.get("idea_name"):                                   # a manual trade prepared from an idea (Trade Ideas §7)
        return f["idea_name"]
    spec = f.get("specialist") or "momentum-breakout-swing"
    return STRATEGY_NAMES.get(spec) or spec.replace("-", " ").capitalize()


def money_short(x) -> str:
    """« $82.3M », « $950.0K », « $12 »: a dollar amount in a list's cell."""
    return volume_text(x).replace(" Vol", "")


def signed_pct(x, places="0.1") -> str:
    """« −4.6 % », « +12.8 % »: a change already in percent, its sign spelled."""
    x = D(str(x)).quantize(D(places), rounding=ROUND_HALF_UP)
    return f'{"+" if x > 0 else "−" if x < 0 else ""}{abs(x)}%'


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


def market_states(fiches, *, held=None) -> "tuple[dict, dict]":
    """WHAT EACH MARKET HOLDS (mandate §1.5, revision 6 §0quinquies.1), `({coin: words}, {coin: href})`: its position
    — « Long », « Short », from its first fill —, else its order on the book — « Order » —, each
    opening its trade's page; a position the account holds (`held`, `{coin: {"size": …}}`) without a trade of ours,
    its side alone. A market absent holds nothing."""
    words, hrefs = {}, {}
    for f in fiches:
        coin = f["instrument"]
        #: LONG OR SHORT FROM THE FIRST FILL (Vincent, 2026-11-03, manual trade mandate §0septies.4: #323, partly
        #: filled, said « Limit »); « On the book » for an order resting without a position (Vincent, 2026-11-10: « juste
        #: Pending pour être plus court », Markets as Positions), never at Approve
        if is_open(f) or f.get("limit_order") and f.get("prepared_state") == "partly":
            words[coin] = "Short" if is_short(f) else "Long"
            hrefs[coin] = page_href(f)
        elif f.get("limit_order") and f.get("prepared_state") == "resting" and coin not in words:
            words[coin], hrefs[coin] = ON_BOOK, page_href(f)
    for coin, p in (held or {}).items():
        if coin not in words:
            words[coin] = "Short" if D(str(p["size"])) < 0 else "Long"
    #: NO TAG FOR A PREPARATION (Vincent, 2026-11-03: « Manual » said nothing worth a tag): a market's word is what it
    #: holds — a position, a limit resting
    return words, {c: x for c, x in hrefs.items() if x}


def search_body(fiches, *, capture, now_ms: "int | None" = None) -> str:
    """SEARCH, ITS OWN LIST (UX-M1 m7; Vincent, 2026-11-02: never a column's filter): every market of the latest
    capture, by 24h volume, filtered as one types; each opens its asset's page (manual trade process mandate, revision
    6, §0quinquies.7) — its trade, if any, followed there."""
    ctx = (capture or {}).get("ctx", {})
    rows = []
    for coin, values in sorted(ctx.items(), key=lambda kv: -D(kv[1][4])):
        href = asset_href(coin)
        tag = "a"
        rows.append(f'<{tag} class="row srch" data-name="{h(short(coin).lower())}"'
                    + (f' href="{h(href)}"' if href else "")
                    + f' data-net="main" data-coin="{h(coin)}">{logo(coin)}<div class="mid">'
                    f'<div class="name">{name(coin)}</div><div class="sub">{h(volume_text(values[4]))}</div>'
                    f'</div><div class="end"><div class="px" data-px>{h(price_text(values[1]))}</div></div>'
                    f'</{tag}>')
    return (f'<div class="sbar"><label class="sfield">{ICON_SEARCH}<input id="q" type="search" '
            f'autocomplete="off" placeholder="Search a market"></label>'
            f'<a class="scancel" href="{MARKETS}">Cancel</a></div>' + "".join(rows) + SEARCH_JS)


#: SEARCH'S FILTER, one constant: listed by the pages' policy (`policy._static`)
SEARCH_JS = ('<script>(function(){var i=document.getElementById("q");i.focus();i.addEventListener("input",'
             'function(){var q=i.value.trim().toLowerCase();document.querySelectorAll("[data-name]").forEach('
             'function(r){r.hidden=q&&r.dataset.name.indexOf(q)!==0;});});})();</script>')


#: ONE STYLE AND ONE SCRIPT FOR EVERY PAGE, served by the site: each page stays a
#: few kilobytes, rewritten every minute (331 market pages).
STYLE_FILE, SCRIPT_FILE = "oi.css", "oi.js"
#: THE SEARCH PALETTE'S MARKETS (N4), written with Markets each minute and read by the palette when it opens
SEARCH_FILE = "search.json"
#: THE MARKET BANNER ON EVERY PAGE (framing 93-markets-levels, lot 4; Vincent, 2026-12-14: « je veux bien que tu remettes le
#: bandeau […] pour qu'il soit affiché partout, y compris sur la Home »; « il faut qu'il soit défilant »): written with
#: Markets each minute in the minute's market file every page may read (`search.json`, its key `tape`: no address of its
#: own), read by every page's script. ITS FIRST STEP, HYPERLIQUID'S MARKETS (« sur les sources du bandeau,
#: oui, on peut faire en deux fois »): the references traded there, under the product's names — « S&P 500, Nasdaq. Gold
#: aussi » and the dollar's two —, then « le top 10 par open interest »; VIX, DXY, US10Y, BTC.D, USDT.D, TOTAL and OTHERS
#: wait for their source
TAPE_REFS = ("xyz:EUR", "xyz:JPY", "xyz:SP500", "xyz:XYZ100", "xyz:GOLD")
TAPE_TOP = 10
#: A RATE IS NOT DOLLARS (« JPY $159.61 », yen per dollar): the FX markets' price without « $ », never followed live
TAPE_FX = ("xyz:EUR", "xyz:JPY")
#: ITS PLACE HELD ON EVERY PAGE (a message never moves an element): 44 px, filled by the script
TAPE = ('<div class="tape" id="oitape" role="group" aria-label="Market"><div class="tl"><div class="trk"></div></div>'
        '</div>')


#: THE BANNER'S STYLE (chantier 92's mock-ups, the design system's tokens only; 44 px and its type framing 107's): one line; a computer: name, price,
#: change; a phone: name and change; a soft fade on the side where there is more
TAPE_CSS = """
.tape{position:relative;z-index:6;display:flex;align-items:center;height:var(--oi-tape);border-bottom:1px solid var(--oi-line);background:var(--oi-bg);font-size:var(--oi-fs-xs)}
.tape .tl{flex:1;min-width:0;display:flex;align-items:center;height:100%;padding:0 20px;white-space:nowrap;overflow-x:auto;overflow-y:hidden;scrollbar-width:none;overscroll-behavior-x:contain}
.tape .tl::-webkit-scrollbar{display:none}
.tape .trk,.tape .set{display:flex;align-items:center;gap:28px;height:100%}.tape .trk{width:max-content}
.tape .it{display:inline-flex;align-items:center;gap:6px;height:100%;color:var(--oi-sub);text-decoration:none}
.tape .it b{font-weight:500;color:var(--oi-text)}.tape .it em{font-style:normal}
.tape .it em.pos{color:var(--oi-up)}.tape .it em.neg{color:var(--oi-down)}.tape a.it:hover b{text-decoration:underline;text-underline-offset:3px}
.tape .it.per u{text-decoration:none}
.tape .gsep{flex:none;width:1px;height:16px;margin:0 -10px;background:var(--oi-div)}
.tape.more .tl{-webkit-mask-image:linear-gradient(90deg,black calc(100% - 40px),transparent);mask-image:linear-gradient(90deg,black calc(100% - 40px),transparent)}
.tape.back .tl{-webkit-mask-image:linear-gradient(90deg,transparent,black 40px);mask-image:linear-gradient(90deg,transparent,black 40px)}
.tape.back.more .tl{-webkit-mask-image:linear-gradient(90deg,transparent,black 40px,black calc(100% - 40px),transparent);mask-image:linear-gradient(90deg,transparent,black 40px,black calc(100% - 40px),transparent)}
.tape .tl{cursor:grab}.tape .tl.drag{cursor:grabbing;user-select:none}
@media (max-width:899px){.tape .tl{padding:0 16px}.tape .set,.tape .trk{gap:18px}.tape .tpx{display:none}}
"""
#: USAGE COUNTED (framing 93-markets-levels, lot 5; `app/usage.py`): a theme opened on Markets' tabs, a Levels row opened to
#: its asset; sent as the page leaves (`keepalive`), never waited for, never retried; a visitor's refused by the route (401),
#: nothing counted. The Home's cards are counted by its own script (`home_page.JS`)
USAGE_JS = r"""(function(){function use(what,v,where){try{fetch("/api/usage",{method:"POST",keepalive:true,
  headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify({what:what,v:v,where:where})}).catch(function(){});}catch(x){}}
document.addEventListener("click",function(e){var t=e.target.closest&&e.target.closest("a[data-lv][href],#oithemes [data-view]");if(!t)return;
  if(t.hasAttribute("data-lv"))return use("level",t.getAttribute("data-lv"),"markets");
  if(!t.classList.contains("on"))use("theme",t.getAttribute("data-view"),"markets");},true);})();
"""
#: THE GREEN DOT ON « PORTFOLIO » (history report S5, HR-REQ-100 to HR-REQ-104, HR-REQ-112; the validated mock-ups'
#: `nudged`, `idot`): the design system's `.odot`, spoken « New », appended in « Portfolio » of the top bar and the
#: bottom bar, and beside « Last month » on Portfolio, as the server decides (`/api/history/dot`, `usage.dot`) — never
#: from the browser's storage. Asked a second after the page has loaded — never among the reads before an asset's chart
#: (`tests/test_asset_page_load_budget.py`, #1745's full proof) —, then each minute and when the page shows again, only
#: where a Portfolio tab is
#: and the browser is no visitor; Portfolio itself (`/portfolio/`) OPENED says it was seen (POST), its first ask shown
#: alone — a dot raised while it stays open is drawn, and seen at its next opening (independent review of d4bc7153: the
#: history pass starts on Portfolio, so a clear at each minute counted the first read's dot seen before it was drawn); a
#: press on « Last month » says it at once, its dot gone. Drawn again after the minute's swap in place (`LIVE_JS`,
#: `oiNewDraw`)
DOT_JS = r"""(function(){var H=document.documentElement,S=null,U="/api/history/dot",AFTER=1000,
  NEW='<i class="odot" data-oi-new aria-label="New"></i>',PF=location.pathname==="/portfolio/";
function links(){return document.querySelectorAll('nav.desk a[href="portfolio/"],nav.tabs a[href="portfolio/"]');}
function mark(el,on){var d=el.querySelector("[data-oi-new]");if(on&&!d)el.insertAdjacentHTML("beforeend",NEW);else if(!on&&d)d.remove();}
function draw(){if(!S)return;[].forEach.call(links(),function(a){mark(a,S.portfolio);});
  var m=document.querySelector('#iyou [data-t="month"] .nm');if(m){m.classList.toggle("idot",S.month);mark(m,S.month);}}
function post(seen,keep){return fetch(U,{method:"POST",cache:"no-store",keepalive:!!keep,
  headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify({seen:seen})});}
function ask(){if(!links().length||H.classList.contains("oi-visitor")||document.hidden||!window.fetch)return;
  var o=PF;(o?post("portfolio"):fetch(U,{cache:"no-store"})).then(function(r){if(!r.ok)throw r.status;if(o)PF=false;return r.json();})
  .then(function(j){S={portfolio:!!(j&&j.portfolio),month:!!(j&&j.month)};draw();}).catch(function(){});}
window.oiNewDraw=draw;
document.addEventListener("click",function(e){var t=e.target.closest&&e.target.closest('#iyou [data-t="month"]');
  if(!t||!S||!S.month)return;S.month=false;draw();try{post("month",true).catch(function(){});}catch(x){}},true);
document.addEventListener("visibilitychange",function(){if(!document.hidden)ask();});
function first(){setTimeout(function(){ask();setInterval(ask,60000);},AFTER);}
if(document.readyState==="complete")first();else window.addEventListener("load",first,{once:true});})();
"""
#: THE BANNER'S SCRIPT: the minute's file read once, the line drawn twice (the second copy hidden from assistive
#: technology) so that it loops without a jump; IT SCROLLS BY ITSELF, 32 px a second, held under the mouse and the
#: finger, 2.5 s more after a hand moved it, still under reduced motion; a sideways gesture or a drag moves it, a vertical
#: wheel scrolls the page; a price followed live (`[data-px]`), an FX rate never
#: ONE LINE FROM PAGE TO PAGE (Vincent, 2026-12-14: « c'est possible de la voir en continu d'une page à l'autre »): its
#: place kept in the tab as a page is left, the next page going on from there plus the way run while it loaded; a page
#: the Back button restores from the browser's cache too (review of 2621f980); a line that never moves by itself (reduced
#: motion) starts at its beginning on every page
TAPE_JS = r"""(function(){var T=document.getElementById("oitape");if(!T||!window.fetch)return;
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#x27;"}[c];});}
function item(r,hid){return '<a class="it" href="'+esc(r.h)+'"'+(hid?' tabindex="-1"':"")+(r.fx?"":' data-net="main" data-coin="'+esc(r.c)+'"')+"><b>"+esc(r.n)+"</b>"
  +(r.x?'<span class="dex">'+esc(r.x)+"</span>":"")+'<span class="tpx"'+(r.fx?"":" data-px")+">"+esc(r.p)+'</span><em class="'+esc(r.t)+'">'+esc(r.d)+"</em></a>";}
fetch("search.json",{cache:"no-store"}).then(function(r){if(!r.ok)throw r.status;return r.json();}).then(function(j){j=j.tape||{};
  var gs=(j.groups||[]).filter(function(g){return g.length;});if(!gs.length)return;
  function line(hid){return '<span class="it per"><u>24h</u></span>'+gs.map(function(g){return g.map(function(r){return item(r,hid);}).join("");})
    .join('<i class="gsep" aria-hidden="true"></i>');}
  var trk=T.querySelector(".trk"),tl=T.querySelector(".tl"),copy='<div class="set" aria-hidden="true">'+line(true)+"</div>";
  trk.innerHTML='<div class="set">'+line(false)+"</div>"+copy;
  //: A LINE SHORTER THAN THE SCREEN (a wide screen, a few markets): copies enough that the loop never stalls nor jumps
  var w=trk.firstChild.offsetWidth+28,n=2;while(w>28&&n<8&&(n-1)*w<tl.clientWidth+w){trk.insertAdjacentHTML("beforeend",copy);n++;}
  if(window.oiLive)window.oiLive();run(T.querySelector(".tl"));}).catch(function(){});
function run(b){var DRAG=false;
 function edge(){var m=b.scrollWidth-b.clientWidth;T.classList.toggle("more",b.scrollLeft<m-1);T.classList.toggle("back",b.scrollLeft>1);}
 b.addEventListener("scroll",edge);
 b.addEventListener("wheel",function(ev){if(b.scrollWidth<=b.clientWidth||Math.abs(ev.deltaX)<=Math.abs(ev.deltaY))return;b.scrollLeft+=ev.deltaX;ev.preventDefault();},{passive:false});
 b.addEventListener("dragstart",function(ev){ev.preventDefault();});
 var x0=null,s0=0;b.addEventListener("pointerdown",function(ev){if(ev.pointerType==="mouse"){x0=ev.clientX;s0=b.scrollLeft;DRAG=false;}});
 addEventListener("pointermove",function(ev){if(x0===null)return;var dx=ev.clientX-x0;if(Math.abs(dx)>4){DRAG=true;b.classList.add("drag");b.scrollLeft=s0-dx;}});
 addEventListener("pointerup",function(){x0=null;b.classList.remove("drag");setTimeout(function(){DRAG=false;},0);});
 b.addEventListener("click",function(ev){if(DRAG){ev.preventDefault();DRAG=false;}},true);
 edge();addEventListener("resize",edge);
 var one=b.querySelector(".set"),pos=0,last=0,hold=false,until=0;
 function wait(){until=performance.now()+2500;}
 b.addEventListener("pointerenter",function(ev){if(ev.pointerType==="mouse")hold=true;});
 b.addEventListener("pointerleave",function(ev){if(ev.pointerType==="mouse"){hold=false;wait();}});
 b.addEventListener("touchstart",function(){hold=true;},{passive:true});
 b.addEventListener("touchend",function(){hold=false;wait();},{passive:true});
 b.addEventListener("wheel",wait,{passive:true});
 b.addEventListener("scroll",function(){if(Math.abs(b.scrollLeft-Math.round(pos))>1)pos=b.scrollLeft;});
 var KEEP="oiTape",SPEED=32,STILL=window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches;
 function wide(){return one.offsetWidth+parseFloat(getComputedStyle(one.parentNode).columnGap||0);}
 function resume(){if(STILL)return;try{var k=JSON.parse(sessionStorage.getItem(KEEP)||"null"),w0=wide();
  if(k&&w0>0&&Date.now()-k.t<600000){pos=(k.p+SPEED*Math.max(0,Date.now()-k.t)/1000)%w0;b.scrollLeft=Math.round(pos);}}catch(e){}}
 resume();
 addEventListener("pageshow",function(e){if(e.persisted){last=0;resume();}});
 addEventListener("pagehide",function(){if(!STILL)try{sessionStorage.setItem(KEEP,JSON.stringify({p:pos,t:Date.now()}));}catch(e){}});
 function step(t){var w=wide();
  if(last&&!hold&&!DRAG&&t>until&&b.scrollWidth>b.clientWidth){pos+=SPEED*Math.min(t-last,100)/1000;if(pos>=w)pos-=w;b.scrollLeft=Math.round(pos);}
  last=t;requestAnimationFrame(step);}
 if(!STILL)requestAnimationFrame(step);}
})();
"""


def tape_rows(capture, *, bases=None, extra=None, now_ms: "int | None" = None) -> dict:
    """THE BANNER'S MARKETS: the references read (`TAPE_REFS`), then the `TAPE_TOP` largest by open interest in dollars,
    one venue per underlying, a reference's underlying not twice; each its name, its dex, its price, its 24h change as
    Markets shows it (`columns.facts`); a market not read left out, never « 0 »."""
    from openinterests.app import columns
    #: A CAPTURE TOO OLD SHOWS NO BANNER (review of 2c3a3314): its prices never shown as current, the place kept empty
    if not capture or columns.is_stale(capture, now_ms):
        return {"t_ms": (capture or {}).get("t_ms"), "groups": [[], []]}
    facts = columns.facts(capture, bases=bases, extra=extra, now_ms=now_ms)

    def row(coin):
        f = facts[coin]
        ch = columns.value(f, "price_change", "24h")
        px = price_text(f["mark"])
        return {"c": coin, "n": short(coin), "x": coin.split(":")[0] if ":" in coin else "",
                "p": px.lstrip("$") if coin in TAPE_FX else px, "fx": coin in TAPE_FX,
                "d": "—" if ch is None else signed_pct(ch, "0.01"), "t": "" if ch is None else tone_of(ch),
                "h": asset_href(coin)}
    refs = [c for c in TAPE_REFS if (facts.get(c) or {}).get("mark") is not None]
    seen, top = {c.rpartition(":")[2] for c in refs}, []
    for coin, f in sorted(((c, f) for c, f in facts.items() if f.get("oi") is not None and f.get("mark") is not None),
                          key=lambda kv: (-kv[1]["oi"], kv[0])):
        tk = coin.rpartition(":")[2]
        if tk in seen:
            continue
        seen.add(tk)
        top.append(coin)
        if len(top) == TAPE_TOP:
            break
    return {"t_ms": (capture or {}).get("t_ms"), "groups": [[row(c) for c in refs], [row(c) for c in top]]}


#: A LEVEL'S PERIOD BEFORE IT, IN WORDS (framing 107: « Prev day High »); a quarter's or a year's names its own
LEVEL_PERIOD = {"day": "Prev day ", "week": "Prev week ", "month": "Prev month ", "qy": ""}


def level_words(f: dict) -> "list | None":
    """THE NEAREST LEVEL WITHIN 1 % (`columns.near_level`, `LEVEL_PCT`), the longer period on a tie: `["0.3% over", "Prev
    week High"]`, « At » for a distance written 0.0 %; None without one."""
    from openinterests.app import columns
    lvl, best = f.get("lvl") or {}, None
    for g in reversed(columns.LEVEL_GROUPS):
        x = lvl.get(g)
        if x and x["x"] <= D(columns.LEVEL_PCT) and (best is None or x["x"] < best[0]["x"]):
            best = (x, g)
    return best and ["At" if best[0]["x"] == 0 else best[0]["n"], LEVEL_PERIOD[best[1]] + best[0]["l"]]


def search_rows(capture, *, bases=None, extra=None, now_ms: "int | None" = None) -> dict:
    """THE PALETTE'S TABLE (N4): every market of the capture by 24h volume, as Markets shows it (`columns.facts`, one
    source) — its price, its 24h change, its nearest level within 1 %, its page; a value not read None, « N/A » on the
    screen, never 0."""
    from openinterests.app import columns
    facts = columns.facts(capture, bases=bases, extra=extra, now_ms=now_ms)
    rows = []
    for coin, f in sorted(facts.items(), key=lambda kv: -(kv[1].get("volume") or 0)):
        ch = columns.value(f, "price_change", "24h")
        rows.append({"c": coin, "n": short(coin), "x": coin.split(":")[0] if ":" in coin else "",
                     "p": price_text(f["mark"]) if f.get("mark") is not None else None,
                     "d": None if ch is None else signed_pct(ch), "t": "" if ch is None else tone_of(ch),
                     **({"w": lv} if (lv := level_words(f)) else {}), "h": asset_href(coin), "l": LOGO.format(coin)})
    return {"t_ms": (capture or {}).get("t_ms"), "rows": rows}


def tone_of(x) -> str:
    x = D(str(x))
    return "pos" if x > 0 else "neg" if x < 0 else ""


def assets() -> dict:
    from openinterests.app import typed
    from openinterests.app import columns, markets_filters
    from openinterests.app import market_page as market
    from openinterests.app import asset_page
    from openinterests.app import idea_card, idea_list, price_window, signal_card, wallet, your_trades
    return {STYLE_FILE: CSS + TAPE_CSS + market.CSS + columns.CSS + columns.POP_CSS + markets_filters.CSS + asset_page.CSS
            + idea_card.CSS + idea_list.CSS + signal_card.CSS + your_trades.CSS,
            SCRIPT_FILE: price_window.SCRIPT + TAPE_JS + USAGE_JS + DOT_JS + LIVE_JS + TIME_JS + PALETTE_JS + typed.PLAIN_JS + LOGO_JS,
            wallet.FILE: wallet.script()}


def pages(fiches, *, capture, now_ms: int, held=None, bases=None, config=None, extra=None, ideas=None,
          common: bool = False) -> dict:
    """MARKETS IN COLUMNS at its address, `/markets/` (manual trade process mandate, revision 6,
    §0quinquies.1 and .5, lots 0 and 5): every market of the latest capture in the user's columns (`config`, kept on
    the server; the product's default set without); no strategy's plan, no Watching (A4) — a recommendation lives in
    Telegram and its page. `bases`: the captures a window earlier (`capture.ctx_at`). And the search. Positions is
    `trades.pages`' — one source (2026-10-13). `common` (plan A3, lot 2): Markets and Search for everybody, at the
    product's setting, blurred until the account's part is in place."""
    from openinterests.app import columns
    words, hrefs = market_states(fiches, held=held)
    #: EVERY ROW OPENS ITS ASSET'S PAGE — a strategy's trade there too (arbitrages G and L): no other page from Markets
    home = shell("Markets", "Markets", columns.board(capture, bases=bases, states=words, hrefs={}, config=config,
                                                     now_ms=now_ms, extra=extra, common=common), wide=True, common=common)
    #: A PERSONAL ADDRESS ASKED WITHOUT A SESSION, ITS PAGE (`connect_page`): the dashboard sends it with its 401
    return {**assets(), MARKETS_FILE: home, **({CONNECT_FILE: connect_page()} if common else {}),
            "search.html": shell("Search", "Search", search_body(fiches, capture=capture, now_ms=now_ms), common=common),
            SEARCH_FILE: json.dumps({**search_rows(capture, bases=bases, extra=extra, now_ms=now_ms),
                                     "tape": tape_rows(capture, bases=bases, extra=extra, now_ms=now_ms)},
                                    separators=(",", ":"))}
