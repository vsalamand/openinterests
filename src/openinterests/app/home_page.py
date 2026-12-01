"""THE HOME (lot H1): Trade Ideas and the Market Outlook, as Vincent validated them — framing
`openinterests-reviews/81-trading-intelligence/DECISIONS-2026-11-30.md` (« Vivante n'est pas exécutable », the D7 brief,
« D7 — GO WITH CONDITIONS »: O62, O63, O64, O59, R8), the mockups `77-trade-like-a-machine/v2/build/D7/` (`gen_d7.py`:
composition, figures, labels), the Retail language of `81-trading-intelligence/SPEC-HYPOTHESES.md` §7.

A COMMON PAGE (plan A3, lot 2): rendered once for everybody by the minute's common pass (`pages.common_pages`), nothing
of an account in it — its chip put in place by the account's part. Fed by what that pass already holds:
- TRADE IDEAS: the Break / Bounce registry's lines (`ideas/home_ideas.read`) on each market's price and universe —
  ONE SET: the Ready first (in their zone before out of it; one or two a list, from three a carousel on a phone with its
  « 1 / N », never scrolled by itself, the card viewed kept through the page's refreshes — O63; two per row on a
  computer), the Watching filling the set otherwise, five then « See all »; a discreet status « Updated · next close »;
  O62 the Ready confirmed against those in their zone (« 4 Ready · 0 in zone »). A Ready out of its zone is muted, says
  its distance to the zone and stays a link to its asset's page — only « Copy trade » goes, never the idea (D6, O59; the
  asset's page is the next lot's). Prices not current: never « In zone » — « Not checked since ». No idea: the design
  system's empty line, never an invented idea;
- THE MARKET OUTLOOK (`outlook_section`, ONE FUNCTION, fed only by `market_reading.outlook` and `reading` on the rows of
  Markets' facts: its composition may change without touching Trade Ideas): the two references' lines, the breadth of
  every universe's liquid markets (Down · Up · No trend · Not read, which sum to « Markets · N »), each universe's own
  breadth in the Data tab's expandable rows (`asset_page.DATA_ROWS_CSS`) — O64: native disclosure, keyboard and screen
  reader, rows at least the touch height.

The design system unchanged (`docs/DESIGN-SYSTEM.md`): tokens, type scale, radii, spacing; the product's components (side
pill, logo, ⓘ, « Data delayed », empty line, Data's rows); the one new pattern, the phone's carousel, Vincent's (D7)."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from openinterests.app import ui
from openinterests.app.asset_page import DATA_ROWS_CSS, DQ_CHEV
from openinterests.app.columns import DELAYED, TYPES
from openinterests.ideas import home_ideas
from openinterests.market import market_reading
from .ui import h

D = Decimal
H4 = 4 * 3_600_000
#: FIVE WATCHING, THEN « SEE ALL » (Vincent, D6: « Cinq Watching sur la Home, puis See all »; the rules file's
#: `home_watching`, read by the caller)
WATCHING_SHOWN = 5
#: « IN ZONE »'S ⓘ (D7, O59): the price it is read on, and who decides a send
IN_ZONE_I = "Live price · the server's check decides before sending"
#: « RR »'S ⓘ (ergonomics review of faff0cc0): the one figure a trader would compute otherwise — from the zone's worst
#: price, net of the taker fee each way (`hypotheses.net_rr`, O58)
RR_I = "Net of fees, from the worst entry price"
#: THE REFERENCES' NAMES (D7's Market Outlook)
REF_NAME = {"BTC": "Bitcoin", "xyz:SP500": "S&P 500"}
#: THE DAILY STATES' WORDS (D7), in the order the breadth says them
LABEL = (("down", "Down"), ("up", "Up"), ("none", "No trend"), ("not_read", "Not read"))


def _when(ms: int, fmt: str) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime(fmt)


def _pct(x) -> str:
    return f"{D(str(x)):.1f} %"


def _px(x) -> str:
    return "—" if x is None else ui.price_text(x)


def _side(x) -> str:
    return ('<span class="pill side short">Short</span>' if x["side"] == "short"
            else '<span class="pill side">Long</span>')


def _logo(coin: str) -> str:
    return ui.logo(coin)


# -- Trade Ideas ----------------------------------------------------------------------------------------------------

def _zone_word(x, checked_ms) -> str:
    """« In zone » (ⓘ: the price it is read on; the server's pre-send check decides, O59) · « Out of zone · 0.9 % » (the
    distance to the zone) · « Not checked since 09:42 » when the price is not current — never « In zone »."""
    z = x["zone"]
    if z["state"] == home_ideas.IN:
        return f'<span class="z7 in">In zone{ui.info(IN_ZONE_I)}</span>'
    if z["state"] == home_ideas.OUT:
        return f'<span class="z7 out">Out of zone · {_pct(z["gap"])}</span>'
    since = f" since {_when(checked_ms, '%H:%M')}" if checked_ms else ""
    return f'<span class="z7 out">Not checked{since}</span>'


def _plan_line(x) -> str:
    p = x["plan"]
    lo, hi = sorted((p["close"], p["worst"]))
    rr = p.get("net_rr")
    cells = (("Entry", f"{ui.price_text(lo)}–{ui.price_text(hi)}"), ("Stop", _px(p.get("stop"))),
             ("Target", _px(p.get("target"))), ("RR", "—" if rr is None else f"{D(str(rr)):.1f}"))
    label = {"RR": "RR" + ui.info(RR_I)}
    return ('<div class="pl7">' + "".join(f"<span><em>{label.get(a, a)}</em><b>{h(b)}</b></span>" for a, b in cells)
            + "</div>")


def ready_item(x, checked_ms) -> str:
    """A Ready: name, side and scenario first; its price and zone on the right; its plan aligned. Out of its zone or
    not checked: muted, still a link to its asset's page (D6: only « Copy trade » goes, never access to the idea)."""
    live = x["zone"]["state"] == home_ideas.IN
    return (f'<a class="rd7{"" if live else " mute"}" href="{h(ui.asset_href(x["coin"]))}" data-id="{h(x["identity"])}">'
            f'{_logo(x["coin"])}<span class="nm7"><b>{h(ui.short(x["coin"]))}{_side(x)}</b>'
            f'<em>{h(home_ideas.ready_words(x, ui.price_text))}</em></span>'
            f'<span class="px7"><b>{_px(x["price"])}</b>{_zone_word(x, checked_ms)}</span>{_plan_line(x)}</a>')


def watch_item(x, hidden: bool, current: bool = True) -> str:
    """A Watching: name, side, scenario; its price and its distance to the trigger in % — muted on a price not
    current, as the Ready's zone (ergonomics review of faff0cc0, finding 4)."""
    away = "—" if x["pct"] is None else f"{_pct(x['pct'])} away"
    return (f'<a class="wt7{"" if current else " mute"}" href="{h(ui.asset_href(x["coin"]))}"'
            f'{" hidden" if hidden else ""}>{_logo(x["coin"])}'
            f'<span class="nm7"><b>{h(ui.short(x["coin"]))}{_side(x)}</b>'
            f'<em>{h(home_ideas.watch_words(x, ui.price_text))}</em></span>'
            f'<span class="px7"><b>{_px(x["price"])}</b><em>{away}</em></span></a>')


def trade_ideas(got: dict, *, updated_ms, checked_ms, now_ms: int, current: bool) -> str:
    """THE ONE SET « Trade Ideas » (D7): its status, the Ready, the Watching; the empty line when there is none."""
    ready, watching = got["ready"], got["watching"]
    current = current and not got.get("late")
    #: ITS DAY SAID WHEN IT IS NOT TODAY'S (correctness review of 3dada4b0): never an old close read as today's
    same_day = updated_ms and _when(updated_ms, "%Y-%m-%d") == _when(now_ms, "%Y-%m-%d")
    updated = (f"Updated {_when(updated_ms, '%H:%M' if same_day else '%-d %b %H:%M')} · " if updated_ms else "")
    shown = got.get("shown", WATCHING_SHOWN)
    #: NO PASS READ: no « next » promised by a pass that is not running (ergonomics review of faff0cc0, finding 2)
    nxt = "" if got.get("unread") else f'{updated}next {_when((now_ms // H4 + 1) * H4, "%H:%M")} UTC'
    status = f'<span class="st7">{nxt}</span>' if nxt else ""
    out = f'<div class="hd7"><h2 id="h7ti">Trade Signals</h2>{status}</div>'
    if ready:
        n = got["counts"]["ready"]
        #: O62: CONFIRMED AGAINST EXECUTABLE — not counted on prices not current (the page's script removes it when the
        #: prices age past `data-late`, `JS`)
        said = f"{n} Ready" + (f'<span data-inzone> · {got["counts"]["executable"]} in zone</span>' if current else "")
        car = len(ready) >= 3
        out += (f'<div class="sb7"><span>{said}</span>'
                + (f'<span class="grow"></span><em class="cnt7" id="cnt7" aria-live="polite">1 / {len(ready)}</em>'
                   if car else "")
                + f'</div><div class="rg7{" car" if car else ""}"{" data-car" if car else ""}>'
                + "".join(ready_item(x, checked_ms) for x in ready) + "</div>")
    if watching:
        out += ('<div class="sb7"><span>Watching</span></div><div class="ls7">'
                + "".join(watch_item(x, i >= shown, current) for i, x in enumerate(watching))
                + (f'<button type="button" class="all7" data-all>See all {len(watching)}<i>›</i></button>'
                   if len(watching) > shown else "") + "</div>")
    if not ready and not watching:
        #: UNKNOWN IS NEVER « NOTHING »: no pass read says so; a pass read with nothing qualified, « No signals »
        word = "Signals unavailable" if got.get("unread") else "No signals"
        out += f'<div class="ls7"><div class="empty">{word}</div></div>'
    return f'<section class="ti7" aria-labelledby="h7ti">{out}</section>'


# -- the Market Outlook: ONE FUNCTION, fed by `market_reading` alone ----------------------------------------------------

def _strip(k: dict) -> str:
    """The breadth as Data's label / value strip (`.mr .strip`): Down · Up · No trend, and Not read when any."""
    return ('<span class="strip">' + "".join(f"<span><em>{w}</em>{k[s]}</span>" for s, w in LABEL
                                              if k[s] or s != "not_read") + "</span>")


def _dominant(k: dict, n: int) -> str:
    """A universe's own reading (D7): its dominant Daily state and its count, « Mixed » on a tie, « Not read » when
    none was."""
    top = sorted(((k[s], s) for s in ("down", "up", "none")), reverse=True)
    if top[0][0] == 0:
        return "Not read"
    if top[0][0] == top[1][0]:
        return "Mixed"
    return f"{dict(LABEL)[top[0][1]]} · {top[0][0]} of {n}"


def outlook_counts(rows: dict) -> dict:
    """THE BREADTH, `market_reading.outlook` per universe (`columns.TYPES`): `{"universes": [(universe, counts, n)],
    "all": (counts, n)}` — a universe's markets whose liquidity was not read counted « Not read » (they are its markets,
    unread), the rows whose universe was not read counted at the top only; every count sums to its « Markets · N »."""
    unis, total = [], {s: 0 for s, _ in LABEL}
    rows_not_read = 0
    for u in TYPES[1:]:
        o = market_reading.outlook(rows, u)
        rows_not_read = o["rows_not_read"]
        k = dict(o["counts"], not_read=o["counts"]["not_read"] + o["liquidity_not_read"])
        n = o["n"] + o["liquidity_not_read"]
        assert sum(k.values()) == n, u
        if n:
            unis.append((u, k, n))
        for s in total:
            total[s] += k[s]
    total["not_read"] += rows_not_read
    return {"universes": unis, "all": (total, sum(total.values()))}


def outlook_section(rows: dict, *, at_ms) -> str:
    """THE MARKET OUTLOOK (D7; O61, O64), on the rows of Markets' facts: the references' Price lines
    (`market_reading.reading`), the breadth of every market, each universe's own in the Data tab's expandable rows."""
    got = outlook_counts(rows)
    refs = "".join(f'<div class="mr"><span class="mn">{h(REF_NAME[c])}</span><span class="mv"><b>'
                   f'{h(market_reading.reading(rows[c])["words"])}</b></span></div>'
                   for c in REF_NAME if c in rows)
    k, n = got["all"]
    top = f'<div class="mr"><span class="mn">Markets · {n}</span><span class="mv">{_strip(k)}</span></div>'
    unis = "".join(f'<details class="dq" data-u="{h(u)}"><summary><span class="q">{h(u)}</span>'
                   f'<span class="s">{_dominant(ku, nu)}</span>{DQ_CHEV}</summary>'
                   f'<div class="dm"><div class="mr"><span class="mn">Markets · {nu}</span>'
                   f'<span class="mv">{_strip(ku)}</span></div></div></details>' for u, ku, nu in got["universes"])
    date = f'<span class="st7">Daily trend · {_when(at_ms, "%-d %b %H:%M")} UTC</span>' if at_ms else ""
    return (f'<section class="ol7" aria-labelledby="h7ol"><div class="hd7"><h2 id="h7ol">Market Outlook</h2>{date}</div>'
            f'<div class="bx7">{refs}{top}</div>' + (f'<div class="bx7 un">{unis}</div>' if unis else "") + "</section>")


# -- the page -------------------------------------------------------------------------------------------------------

def late_at(got: dict, *, updated_ms, checked_ms) -> "int | None":
    """THE INSTANT THE PAGE'S « In zone » STOPS BEING TRUE whether or not the server writes the page again (Markets' own
    rule, `columns`' `late_at`; correctness review of 3dada4b0, finding 2): the capture's age past
    `columns.CAPTURE_STALE_MS`, or the views' past `home_ideas.VIEWS_CURRENT_MS` — the earlier."""
    from openinterests.app.columns import CAPTURE_STALE_MS
    out = [t for t in ((checked_ms + CAPTURE_STALE_MS) if checked_ms else None,
                       (int(updated_ms) + home_ideas.VIEWS_CURRENT_MS) if updated_ms else None) if t]
    return min(out) if out else None


def body(got: dict, rows: dict, *, updated_ms, checked_ms, now_ms: int, current: bool) -> str:
    delayed = "" if current and not got.get("late") else f'<div class="dl7">{DELAYED}</div>'
    ideas = trade_ideas(got, updated_ms=updated_ms, checked_ms=checked_ms, now_ms=now_ms, current=current)
    late = late_at(got, updated_ms=updated_ms, checked_ms=checked_ms)
    since = _when(checked_ms, "%H:%M") if checked_ms else ""
    return (CSS + delayed + f'<div class="home7"{f" data-late={chr(34)}{late}{chr(34)}" if late else ""}'
            f' data-since="{since}"><main>{ideas}</main>'
            f'<aside>{outlook_section(rows, at_ms=checked_ms)}</aside></div>' + JS)


def page(got: dict, rows: dict, *, updated_ms, checked_ms, now_ms: int, current: bool) -> str:
    """THE HOME, for everybody (`common`): `got`, `home_ideas.read`'s; `rows`, Markets' facts at the capture's instant;
    `updated_ms`, the close the engine's views judged (None, none); `checked_ms`, the capture's instant (None, none);
    `current`, whether that capture is current at `now_ms`."""
    html = body(got, rows, updated_ms=updated_ms, checked_ms=checked_ms, now_ms=now_ms, current=current)
    return ui.shell("Home", "Home", html, wide=True, common=True)


#: O63: THE CAROUSEL NEVER SCROLLS BY ITSELF; THE CARD VIEWED IS KEPT (`sessionStorage`, by the idea's identity) and
#: shown again, without animation, after a reload or the page's own refresh in place (`oiInPlace`, `ui.LIVE_JS`'s
#: `again`: the page draws its new version itself, the Outlook's rows opened and « See all » kept); « See all » shows
#: the Watching beyond five, in the same block. « IN ZONE » AGES IN THE BROWSER (correctness review of 3dada4b0): past the
#: page's `data-late` (`late_at`), whether or not a new version comes, every « In zone » says « Not checked since » and
#: the count of those in zone goes — the render stopped or the network lost, never a stale « In zone »
JS ="""<script>(function(){var K="oi.home.card",ALL=false;
function car(){return document.querySelector("[data-car]");}
function at(t){var f=t.firstElementChild;if(!f)return 0;var w=f.getBoundingClientRect().width+12;return Math.max(0,Math.min(t.children.length-1,Math.round(t.scrollLeft/w)));}
function count(t){var c=document.getElementById("cnt7");if(c)c.textContent=(at(t)+1)+" / "+t.children.length;}
function back(){var t=car();if(!t)return;var id=null;try{id=sessionStorage.getItem(K);}catch(e){}
  var x=null;[].forEach.call(t.children,function(c){if(c.dataset.id===id)x=c;});
  t.scrollLeft=x?x.offsetLeft-t.firstElementChild.offsetLeft:0;count(t);}
function all(){ALL=true;[].forEach.call(document.querySelectorAll(".ls7 .wt7[hidden]"),function(r){r.hidden=false;});
  var b=document.querySelector("[data-all]");if(b)b.remove();}
document.addEventListener("scroll",function(e){var t=e.target;if(!t||!t.matches||!t.matches("[data-car]"))return;count(t);
  var x=t.children[at(t)];try{if(x)sessionStorage.setItem(K,x.dataset.id);}catch(y){}},true);
document.addEventListener("click",function(e){if(e.target.closest&&e.target.closest("[data-all]"))all();});
function aged(){var r=document.querySelector(".home7");if(!r||!r.dataset.late||Date.now()<+r.dataset.late)return;
  [].forEach.call(r.querySelectorAll(".z7.in"),function(z){z.className="z7 out";
    z.textContent="Not checked"+(r.dataset.since?" since "+r.dataset.since:"");var c=z.closest(".rd7");if(c)c.classList.add("mute");});
  var n=r.querySelector("[data-inzone]");if(n)n.remove();
  [].forEach.call(r.querySelectorAll(".wt7"),function(w){w.classList.add("mute");});}
window.oiInPlace=function(nw){var pg=document.querySelector(".page");if(!pg)return false;
  var open=[].map.call(pg.querySelectorAll("details[open][data-u]"),function(d){return d.dataset.u;});
  pg.innerHTML=nw.innerHTML;[].forEach.call(pg.querySelectorAll("details[data-u]"),function(d){if(open.indexOf(d.dataset.u)>=0)d.open=true;});
  if(ALL)all();back();aged();return true;};
back();aged();setInterval(aged,30000);})();</script>"""

#: D7'S COMPOSITION ON THE DESIGN SYSTEM'S TOKENS ONLY: colours var(--oi-*), sizes var(--oi-fs-*), radii 12 / 16 / 999,
#: spacing 4 – 24, rows 48; the Data tab's rows as served (`DATA_ROWS_CSS`); the one breakpoint, 900 px
CSS = "<style>" + DATA_ROWS_CSS + """
.home7{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:24px;align-items:start;max-width:1104px;margin:0 auto;padding:24px 16px 48px}
.dl7{max-width:1104px;margin:0 auto;padding:0 16px}
.hd7{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;margin:0 0 12px}.hd7 h2{margin:0;font-size:var(--oi-fs-lg);font-weight:600}
.st7{color:var(--oi-dim);font-size:var(--oi-fs-xs);font-variant-numeric:tabular-nums}
.sb7{display:flex;align-items:center;gap:8px;margin:16px 0 8px;color:var(--oi-sub);font-size:var(--oi-fs-sm);font-weight:500}
.sb7 em{font-style:normal;color:var(--oi-sub);font-variant-numeric:tabular-nums}.hd7+.sb7{margin-top:0}
.ls7{border-radius:16px;background:var(--oi-panel);overflow:hidden}
.rd7,.wt7{display:grid;grid-template-columns:32px minmax(0,1fr) auto;gap:4px 12px;align-items:center;padding:12px 16px;border-bottom:1px solid var(--oi-line);color:var(--oi-text);text-decoration:none}
.wt7{min-height:48px;padding:8px 16px}.ls7>a:last-of-type{border-bottom:0}.wt7[hidden]{display:none}
.rd7 .logo,.wt7 .logo{width:32px;height:32px}
.nm7{display:flex;flex-direction:column;min-width:0}.nm7 b{display:flex;align-items:center;gap:8px;font-weight:600;font-size:var(--oi-fs-md)}
.nm7 em{font-style:normal;color:var(--oi-soft);font-size:var(--oi-fs-sm);white-space:normal}
.px7{display:flex;flex-direction:column;align-items:flex-end;text-align:right;font-variant-numeric:tabular-nums}.px7 b{font-weight:600;font-size:var(--oi-fs-md)}
.px7 em{font-style:normal;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.z7{display:inline-flex;align-items:center;gap:2px;font-size:var(--oi-fs-sm)}.z7.in{color:var(--oi-text);font-weight:600}.z7.out{color:var(--oi-dim)}
.wt7.mute .px7 b{color:var(--oi-soft);font-weight:500}.wt7.mute .px7 em{color:var(--oi-dim)}
.pl7 em{display:inline-flex;align-items:center;gap:2px}
.pl7{grid-column:2/4;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px 12px;margin-top:4px}
.pl7 span{display:flex;flex-direction:column;min-width:0}.pl7 span:first-child{grid-column:1/4}.pl7 em{font-style:normal;color:var(--oi-sub);font-size:var(--oi-fs-xs)}
.pl7 b{font-weight:500;font-size:var(--oi-fs-sm);font-variant-numeric:tabular-nums;white-space:nowrap}
.all7{display:flex;width:100%;justify-content:space-between;align-items:center;min-height:48px;padding:0 16px;border:0;border-top:1px solid var(--oi-line);background:none;color:var(--oi-soft);font:inherit;font-size:var(--oi-fs-sm);cursor:pointer}
.all7 i{font-style:normal;color:var(--oi-sub)}
.rg7{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.rg7 .rd7{border-radius:16px;background:var(--oi-panel);border-bottom:0}
.rg7:has(>:only-child){grid-template-columns:minmax(0,1fr)}
.cnt7{display:none}
.rd7.mute .nm7 b,.rd7.mute .px7 b,.rd7.mute .pl7 b{color:var(--oi-soft);font-weight:500}.rd7.mute .nm7 em,.rd7.mute .pl7 em{color:var(--oi-dim)}
.rd7.mute .pill.side{opacity:.6}
.ol7 .bx7{border-radius:16px;background:var(--oi-panel);padding:4px 16px;margin:0 0 12px}
.bx7.un .dq:last-child{border-bottom:0}.bx7.un .dq .s{color:var(--oi-text)}.bx7.un .dq>summary{min-height:48px}
@media (max-width:899px){
 .home7{display:flex;flex-direction:column;gap:24px;padding:16px}.home7>main,.home7>aside{min-width:0;width:100%}
 .rg7.car{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none}.rg7.car::-webkit-scrollbar{display:none}
 .rg7.car .rd7{flex:0 0 84%;min-width:0;max-width:84%;scroll-snap-align:start}.rg7:not(.car){grid-template-columns:minmax(0,1fr)}
 .cnt7{display:inline}.hd7 .st7{flex-basis:100%}
 .pl7{grid-column:1/4;grid-template-columns:repeat(3,minmax(0,1fr))}
}
</style>"""
