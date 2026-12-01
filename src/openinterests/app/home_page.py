"""THE HOME (lot H1): the Market Outlook and the Trade Signals, as Vincent validated them — framing
`openinterests-reviews/81-trading-intelligence/DECISIONS-2026-11-30.md` (« Vivante n'est pas exécutable », the D7 brief,
« D7 — GO WITH CONDITIONS »: O62, O63, O64, O59, R8; « Trade Signals » for « Trade Ideas »; « Market Outlook, GO »:
O75 to O77), the mockups `77-trade-like-a-machine/v2/build/D7/` (the Trade Signals) and `…/O2/` (format G, revision 21,
without its sentence: the Home's composition and the Outlook), the Retail language of `SPEC-HYPOTHESES.md` §7.

A COMMON PAGE (plan A3, lot 2): rendered once for everybody by the minute's common pass (`pages.common_pages`), nothing
of an account in it — its chip put in place by the account's part. One column, in Vincent's order:
- THE MARKET OUTLOOK (`outlook_section`, ONE FUNCTION over the interpretation brick's document — `OUTLOOK_FILE`, written
  by its pass, `market/interpretation.py` —, never a word recomputed here): « Overall » on its line, then one cell per
  class — Crypto, Stocks (actions and US indices, one class: « C'est la même chose »), Commodities, FX —, a small class
  named by its fixed market (« FX · EUR »); each a target that opens Markets (`markets_href`); the ⓘ says the instant
  and the scope: our liquid universe, not the global macro context (O76). The document absent: « Not read »; not
  recomputed for `OUTLOOK_STALE_MS`: « — » everywhere, nothing opens, the ⓘ dates the last computation;
- THE TRADE SIGNALS: the Break / Bounce engine's selection (`ideas/home_ideas.read`) — the Ready first (in their zone
  before out of it; on a phone, from three, a carousel with its « 1 / N », never scrolled by itself, the card viewed kept
  through the page's refreshes — O63), the Watching beside them on a computer (below on a phone), five then « See all »;
  a discreet status « Updated · next close »; O62 the Ready confirmed against those in their zone (« 4 Ready · 0 in
  zone »). A Ready out of its zone is muted, says its distance to the zone and stays a link to its asset's page — only
  « Copy trade » goes, never the idea (D6, O59); the Home decides no end. Prices not current: never « In zone » — « Not
  checked since ». No pass read: « Signals unavailable »; a pass with nothing qualified: « No signals ».

The design system unchanged (`docs/DESIGN-SYSTEM.md`): tokens, type scale, radii, spacing; the product's components (side
pill, logo, ⓘ, « Data delayed », empty line); the one new pattern, the phone's carousel, Vincent's (D7)."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from urllib.parse import urlencode

from openinterests.app import ui
from openinterests.app.columns import DELAYED
from openinterests.ideas import home_ideas
from .ui import h

D = Decimal
H, H4 = 3_600_000, 4 * 3_600_000
#: FIVE WATCHING, THEN « SEE ALL » (Vincent, D6: « Cinq Watching sur la Home, puis See all »; the rules file's
#: `home_watching`, read by the caller)
WATCHING_SHOWN = 5
#: « IN ZONE »'S ⓘ (D7, O59): the price it is read on, and who decides a send
#: WHAT THE HOME KNOWS, NEVER A CHECK NOT WIRED YET (ergonomics review of dde90165: no order path calls
#: `hypotheses.send_check` before the asset page's lot) — D7's « the server's check decides » returns with that lot
IN_ZONE_I = "On the price of the minute"
#: « RR »'S ⓘ (ergonomics review of faff0cc0): the one figure a trader would compute otherwise — from the zone's worst
#: price, net of the taker fee each way (`hypotheses.net_rr`, O58)
RR_I = "Net of fees, from the worst entry price"

#: THE INTERPRETATION BRICK'S DOCUMENT, under the state root (framing `84-interpretation-marche/`, its lot 1; Vincent,
#: « Market Outlook, GO »: the reading is a brick common to the product, never the Home's logic), as announced:
#:   {"at_ms": <the reading's instant>, "overall": {"word": …},
#:    "classes": {"Crypto": {"word": …, "lead": <the fixed market of a small class, or null>}, "Stocks": …, …}}
#: ITS NAME AND SHAPE ARE THE BRICK'S (`feat/interpretation-brick`, not pushed when this was written): one constant and
#: one reader (`pages.home`) to align when it lands
OUTLOOK_FILE = "market-interpretation/outlook.json"
#: THE FOUR CLASSES, in their order (« Market Outlook, GO »: Indices and Stocks one class, « C'est la même chose »)
CLASSES = ("Crypto", "Stocks", "Commodities", "FX")
#: NOT RECOMPUTED 25 HOURS AFTER ITS INSTANT, THE OUTLOOK IS STALE (framing 84, §4.6: computed once a day, 05:00 UTC)
OUTLOOK_STALE_MS = 25 * H
#: A WORD'S TONE BY ITS MEANING (O2, revision 21): weakness and a downtrend down, strength and an uptrend up, any other
#: word no direction, « Not read » apart — never alike
DOWN_WORDS, UP_WORDS = ("Downtrend", "Broad weakness", "Breakdown"), ("Uptrend", "Broad strength", "Breakout")
#: THE ⓘ OF THE OUTLOOK: its instant and its scope — our liquid universe, not the global macro context (O76)
SCOPE_I = "liquid markets of Hyperliquid, volume 24h above $5M · not the global macro context"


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


# -- the Market Outlook: ONE FUNCTION, fed by the interpretation brick's document alone ------------------------------

def markets_href(word: "str | None", cls: "str | None" = None) -> str:
    """WHERE A CELL LEADS (O2, « Où mène un clic »), Markets' entry point `?theme=&type=&col=` (`feat/markets-m2`): a
    direction — Downtrend, Uptrend — opens Trend filtered on the class, on its column; any other word Overview filtered
    on the class, on « Most traded »; Overall, the same on every class."""
    direction = {"Downtrend": "downtrend", "Uptrend": "uptrend"}.get(word or "")
    q = {"theme": "trend" if direction else "overview", **({"type": cls} if cls else {}),
         "col": direction or "most-traded"}
    return "/markets/?" + urlencode(q)


def _tone(word: str) -> str:
    if word in DOWN_WORDS:
        return "w9dn"
    if word in UP_WORDS:
        return "w9up"
    return "w9nr" if word == "Not read" else "w9nt"


def _cell(cls: str, word: str, lead, *, stale: bool) -> str:
    """ONE CLASS, one target: its name — a small class's fixed market after it —, a discreet chevron, its word. Stale:
    « — », opening nothing."""
    name = f"{cls} · {ui.short(lead)}" if lead else cls
    if word == "Not read" and not stale:
        #: NOT READ OPENS NOTHING (ergonomics review of ef08d7e3): no list of Markets unrelated to the word
        return (f'<div class="gc9" data-u="{h(cls)}"><span class="pn9"><span>{h(name)}</span></span>'
                f'<b class="pw9 w9nr">Not read</b></div>')
    if stale:
        return (f'<div class="gc9" data-u="{h(cls)}"><span class="pn9"><span>{h(name)}</span></span>'
                f'<b class="pw9 w9off">—</b></div>')
    return (f'<a class="gc9" href="{h(markets_href(word, cls))}" data-u="{h(cls)}"><span class="pn9"><span>{h(name)}</span>'
            f'<i class="cv9" aria-hidden="true">›</i></span><b class="pw9 {_tone(word)}">{h(word)}</b></a>')


def outlook_section(doc: "dict | None", *, now_ms: int) -> str:
    """THE MARKET OUTLOOK (O2, format G, revision 21, without its sentence; « Market Outlook, GO »): `doc` the brick's
    document (`OUTLOOK_FILE`), None when it was not read."""
    doc = doc if isinstance(doc, dict) else None
    at = (doc or {}).get("at_ms")
    stale = bool(at) and now_ms - int(at) > OUTLOOK_STALE_MS
    if doc is None or not at:
        tip, overall, classes = f"Not read · {SCOPE_I}", "Not read", {}
    else:
        tip = f"Daily · {_when(int(at), '%-d %b %H:%M')} UTC · {SCOPE_I}"
        overall = ((doc.get("overall") or {}).get("word")) or "Not read"
        classes = doc.get("classes") or {}
    if stale or overall == "Not read":
        word, tone = ("—", "w9off") if stale else ("Not read", "w9nr")
        ov = f'<div class="ov9"><span class="pn9">Overall</span><b class="ow9 {tone}">{word}</b></div>'
    else:
        ov = (f'<a class="ov9" href="{h(markets_href(overall))}"><span class="pn9">Overall</span>'
              f'<b class="ow9 {_tone(overall)}">{h(overall)}</b><i class="cv9" aria-hidden="true">›</i></a>')
    cells = "".join(_cell(c, (classes.get(c) or {}).get("word") or "Not read", (classes.get(c) or {}).get("lead"),
                          stale=stale) for c in CLASSES)
    return (f'<section class="ol9" aria-labelledby="h7ol"><div class="hd7 oh9"><h2 id="h7ol">Market Outlook</h2>'
            f'{ui.info(tip)}</div>{ov}<div class="g9">{cells}</div></section>')


# -- the Trade Signals ------------------------------------------------------------------------------------------------

def _zone_word(x, checked_ms) -> str:
    """« In zone » (ⓘ: the price it is read on; the server's pre-send check decides, O59) · « Out of zone · 0.9 % » (the
    distance to the zone) · « Not checked since 09:42 » when the price is not current — never « In zone »."""
    z = x["zone"]
    if z["state"] == home_ideas.IN:
        return f'<span class="z7 in">In zone{ui.info(IN_ZONE_I)}</span>'
    if z["state"] == home_ideas.OUT:
        #: ITS SIDE BEHIND ITS ⓘ (coordinator, 2026-12-01: « par une précision derrière un ⓘ, sans règle nouvelle »)
        above = (z["toward"] == "stop") == (x["side"] == "short")
        return (f'<span class="z7 out">Out of zone · {_pct(z["gap"])}'
                f'{ui.info("Price above the zone" if above else "Price below the zone")}</span>')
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
    away = "—" if x["pct"] is None else ("At level" if x.get("at_level") else f"{_pct(x['pct'])} away")
    return (f'<a class="wt7{"" if current else " mute"}" href="{h(ui.asset_href(x["coin"]))}"'
            f'{" hidden" if hidden else ""}>{_logo(x["coin"])}'
            f'<span class="nm7"><b>{h(ui.short(x["coin"]))}{_side(x)}</b>'
            f'<em>{h(home_ideas.watch_words(x, ui.price_text))}</em></span>'
            f'<span class="px7"><b>{_px(x["price"])}</b><em>{away}</em></span></a>')


def trade_ideas(got: dict, *, updated_ms, checked_ms, now_ms: int, current: bool) -> str:
    """THE ONE SET « Trade Signals » (D7, O2): its status, the Ready (`.tr7`), the Watching (`.tw7`) — side by side on a
    computer —; the empty line when there is none."""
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
        out += (f'<div class="tr7"><div class="sb7"><span>{said}</span>'
                + (f'<span class="grow"></span><em class="cnt7" id="cnt7" aria-live="polite">1 / {len(ready)}</em>'
                   if car else "")
                + f'</div><div class="rg7{" car" if car else ""}"{" data-car" if car else ""}>'
                + "".join(ready_item(x, checked_ms) for x in ready) + "</div></div>")
    elif watching and not got.get("unread"):
        #: ZERO READY SAID AT ITS PLACE (O62; ergonomics review of ef08d7e3, IMPORTANT 2): never only an absence
        out += '<div class="sb7 z9"><span>0 Ready</span></div>'
    if watching:
        out += ('<div class="tw7"><div class="sb7"><span>Watching</span></div><div class="ls7">'
                + "".join(watch_item(x, i >= shown, current) for i, x in enumerate(watching))
                + (f'<button type="button" class="all7" data-all>See all {len(watching)}<i>›</i></button>'
                   if len(watching) > shown else "") + "</div></div>")
    if not ready and not watching:
        #: UNKNOWN IS NEVER « NOTHING »: no pass read says so; a pass read with nothing qualified, « No signals »
        word = "Signals unavailable" if got.get("unread") else "No signals"
        out += f'<div class="tw7"><div class="ls7"><div class="empty">{word}</div></div></div>'
    return f'<section class="ti7" aria-labelledby="h7ti">{out}</section>'


# -- the page -------------------------------------------------------------------------------------------------------

def late_at(got: dict, *, updated_ms, checked_ms) -> "int | None":
    """THE INSTANT THE PAGE'S « In zone » STOPS BEING TRUE whether or not the server writes the page again (Markets' own
    rule, `columns`' `late_at`; correctness review of 3dada4b0, finding 2): the capture's age past
    `columns.CAPTURE_STALE_MS`, or the views' past `home_ideas.VIEWS_CURRENT_MS` — the earlier."""
    from openinterests.app.columns import CAPTURE_STALE_MS
    out = [t for t in ((checked_ms + CAPTURE_STALE_MS) if checked_ms else None,
                       (int(updated_ms) + home_ideas.VIEWS_CURRENT_MS) if updated_ms else None) if t]
    return min(out) if out else None


def body(got: dict, outlook: "dict | None", *, updated_ms, checked_ms, now_ms: int, current: bool) -> str:
    delayed = "" if current and not got.get("late") else f'<div class="dl7">{DELAYED}</div>'
    ideas = trade_ideas(got, updated_ms=updated_ms, checked_ms=checked_ms, now_ms=now_ms, current=current)
    late = late_at(got, updated_ms=updated_ms, checked_ms=checked_ms)
    since = _when(checked_ms, "%H:%M") if checked_ms else ""
    return (CSS + delayed + f'<div class="home7"{f" data-late={chr(34)}{late}{chr(34)}" if late else ""}'
            f' data-since="{since}"><main>{outlook_section(outlook, now_ms=now_ms)}{ideas}</main></div>' + JS)


def page(got: dict, outlook: "dict | None", *, updated_ms, checked_ms, now_ms: int, current: bool) -> str:
    """THE HOME, for everybody (`common`): `got`, `home_ideas.read`'s; `outlook`, the interpretation brick's document
    (None, not read); `updated_ms`, the close the engine's views judged (None, none); `checked_ms`, the capture's instant
    (None, none); `current`, whether that capture is current at `now_ms`."""
    html = body(got, outlook, updated_ms=updated_ms, checked_ms=checked_ms, now_ms=now_ms, current=current)
    return ui.shell("Home", "Home", html, wide=True, common=True)


#: O63: THE CAROUSEL NEVER SCROLLS BY ITSELF; THE CARD VIEWED IS KEPT (`sessionStorage`, by the idea's identity) and
#: shown again, without animation, after a reload or the page's own refresh in place (`oiInPlace`, `ui.LIVE_JS`'s
#: `again`: the page draws its new version itself, « See all » kept); « See all » shows the Watching beyond five, in the
#: same block. « IN ZONE » AGES IN THE BROWSER (correctness review of 3dada4b0): past the page's `data-late` (`late_at`),
#: whether or not a new version comes, every « In zone » says « Not checked since » and the count of those in zone goes
#: — the render stopped or the network lost, never a stale « In zone »
JS = """<script>(function(){var K="oi.home.card",ALL=false;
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
  pg.innerHTML=nw.innerHTML;if(ALL)all();back();aged();return true;};
back();aged();setInterval(aged,30000);})();</script>"""

#: D7 AND O2 (format G) ON THE DESIGN SYSTEM'S TOKENS ONLY: colours var(--oi-*), sizes var(--oi-fs-*), radii 12 / 16 /
#: 999, spacing 4 – 24, rows 44 – 48; the one breakpoint, 900 px
CSS = """<style>
.home7{display:block;max-width:1104px;margin:0 auto;padding:24px 16px 48px}
.dl7{max-width:1104px;margin:0 auto;padding:0 16px}
.hd7{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;margin:0 0 12px}.hd7 h2{margin:0;font-size:var(--oi-fs-lg);font-weight:600}
.st7{color:var(--oi-dim);font-size:var(--oi-fs-xs);font-variant-numeric:tabular-nums}
/* the Market Outlook (O2, format G): Overall on its line, one cell per class, each a target */
.ol9{margin:0 0 24px}.ol9 .oh9{align-items:center;gap:4px;margin-bottom:8px}
.ov9{display:flex;align-items:center;gap:12px;min-height:44px;margin:0 -12px 4px;padding:0 12px;border-radius:12px;color:var(--oi-text);text-decoration:none}
a.ov9:hover,a.ov9:active,a.gc9:hover,a.gc9:active{background:var(--oi-raise)}
.ov9 .pn9{display:inline;color:var(--oi-sub);font-size:var(--oi-fs-sm)}.ow9{font-size:var(--oi-fs-lg);font-weight:600}.ov9 .cv9{margin-left:auto}
.g9{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));background:var(--oi-panel);border-radius:16px;overflow:hidden}
.gc9{display:flex;flex-direction:column;gap:4px;padding:12px;min-height:44px;color:var(--oi-text);text-decoration:none}
.gc9+.gc9{border-left:1px solid var(--oi-line)}
.pn9{display:flex;align-items:center;justify-content:space-between;gap:8px;color:var(--oi-sub);font-size:var(--oi-fs-sm);line-height:20px}
.cv9{font-style:normal;color:var(--oi-dim)}
.pw9{font-size:var(--oi-fs-md);font-weight:600;line-height:20px;white-space:nowrap}
.w9dn{color:var(--oi-down)}.w9up{color:var(--oi-up)}.w9nt{color:var(--oi-soft)}.w9nr{color:var(--oi-sub)}.w9off{color:var(--oi-dim)}
/* the Trade Signals: the Ready beside the Watching on a computer */
.ti7{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:0 24px;align-items:start}.ti7 .hd7{grid-column:1/3}
.ti7:not(:has(.tr7)) .tw7,.ti7>.z9{grid-column:1/3}
.sb7{display:flex;align-items:center;gap:8px;margin:0 0 8px;color:var(--oi-sub);font-size:var(--oi-fs-sm);font-weight:500}
.sb7 em{font-style:normal;color:var(--oi-sub);font-variant-numeric:tabular-nums}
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
.rg7{display:grid;grid-template-columns:minmax(0,1fr);gap:12px}
.rg7 .rd7{border-radius:16px;background:var(--oi-panel);border-bottom:0}
.cnt7{display:none}
.rd7.mute .nm7 b,.rd7.mute .px7 b,.rd7.mute .pl7 b{color:var(--oi-soft);font-weight:500}.rd7.mute .nm7 em,.rd7.mute .pl7 em{color:var(--oi-dim)}
.rd7.mute .pill.side{opacity:.6}
@media (max-width:899px){
 .home7{padding:16px}
 .ol9{margin:0 0 16px}
 .g9{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;background:none;border-radius:0;overflow:visible}
 .gc9{padding:8px 12px;gap:2px;background:var(--oi-panel);border-radius:12px}.gc9+.gc9{border-left:0}
 .gc9 .pn9{font-size:var(--oi-fs-xs);line-height:16px}.pw9{white-space:normal}
 .ti7{display:block}.tw7{margin-top:16px}.hd7+.tw7,.z9+.tw7{margin-top:0}
 .rg7.car{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none}.rg7.car::-webkit-scrollbar{display:none}
 .rg7.car .rd7{flex:0 0 84%;min-width:0;max-width:84%;scroll-snap-align:start}
 .cnt7{display:inline}.hd7 .st7{flex-basis:100%}
 .pl7{grid-column:1/4;grid-template-columns:repeat(3,minmax(0,1fr))}
}
</style>"""
