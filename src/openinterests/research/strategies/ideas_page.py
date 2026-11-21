"""STRATEGIES › IDEAS (`docs/machine/STRATEGIES-IDEAS-MANDATE.md` rev. 1, §2, §3; lot A; maquette « 1 bis »): the live
ideas of the strategies in service, as Markets and the asset read them (`momentum_breakout.pages.trade_ideas`), in two
columns on a desktop — Long, Short —, two tabs on a phone; a row the market and its price, live, Markets' tag of what
it holds, the strategy, the reason as the idea's card says it, the signal's age and its validity's end — never an RR, no
button: the whole row opens the asset on this idea. It shows the strategies followed; the strategies' menu narrows it
in the page: the address's choice first, else the device's last, else the strategies followed (Vincent, 2026-11-15). The minute's render writes it; the shell's
minute swaps its columns in place (`window.oiInPlace`), the filters and the scroll kept.

A renderer: it reads the ideas, the capture, the follows and Markets' states; it writes nothing, orders nothing."""
from __future__ import annotations

import json
from html import escape as h
from pathlib import Path

from openinterests.research.momentum_breakout import network
from openinterests.app import ui

from . import store

H4 = 4 * 3_600_000
#: THE ENDED IDEAS' WINDOW (§3.5)
DAY = 24 * 3_600_000
SIDES = (("long", "Long", "pos"), ("short", "Short", "neg"))


def selector(on: str) -> str:
    """« Ideas · Library » beside « Watchlist » (§2; the section, formerly « Strategies », Vincent 2026-11-18): two addresses, the one shown marked."""
    current = ' aria-current="page"'
    return ('<nav class="sview" aria-label="Watchlist">' + "".join(
        f'<a href="{href}"{current if name == on else ""}>{name}</a>'
        for name, href in (("Ideas", "watchlist/"), ("Library", "watchlist/library/"))) + "</nav>")


def reason(idea: dict) -> str:
    """THE REASON AS THE IDEA'S CARD SAYS IT (§3.2; `idea_card._trigger_words` without the age, which the row says
    apart): « 4H close below $0.14189 »."""
    long = idea["direction"] == "long"
    return f"{ui.UNIT_WORDS[idea['unit']]} close {'above' if long else 'below'} {ui.price_text(idea['trigger']['level'])}"


def _states(root) -> dict:
    """What Markets says each market holds (« Long », « Short », « On the book »), as the minute's render wrote it."""
    from openinterests.account.files import MARKET_STATES, mine, nobody, signs
    if nobody():                                        # nobody's page: none (plan A3, lot 2)
        return {}
    if signs(root):                                     # a signed session's: none of the trader's render
        return {}
    try:
        return dict(json.loads((mine(root) / MARKET_STATES).read_text()).get("words") or {})
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def _listing(root, now_ms: int) -> "frozenset | None":
    """TESTNET'S LISTING AS ITS ONE WRITER KEEPS IT (`pages.LISTING_FILE`, read hourly by the notifier's minute): read
    only — this page never fetches nor writes it; absent, stale or unread, None: unknown is never « not traded »."""
    from openinterests.app import pages as mb_pages
    try:
        kept = json.loads((Path(root) / mb_pages.LISTING_FILE).read_text())
        fresh = int(now_ms) - int(kept["at_ms"]) < 2 * mb_pages.LISTING_MS
        return frozenset(kept["markets"]) if fresh and kept["markets"] is not None else None
    except (OSError, ValueError, TypeError, KeyError):
        return None


def listed(root, now_ms: int) -> tuple:
    """THE LIVE IDEAS THIS PAGE LISTS, ONE READING — Library's « Live ideas » counts these (§4): `(listed, off,
    strategies in service)`, Markets' and the asset's ideas (`pages.trade_ideas`) under Testnet's listing as the
    minute's render keeps it, fresh (`_listing`): a market it does not trade off the list."""
    from openinterests.app import pages as mb_pages
    live, strategies, untraded = mb_pages.trade_ideas(root, now_ms, listing=_listing)
    return [i for i in live if i["coin"] not in untraded], [i for i in live if i["coin"] in untraded], strategies


def read(root, now_ms: int) -> dict:
    """The live ideas listed (Testnet trades their market) in each column's order (§3.4) — the newest close, then the
    highest 24h volume, then the name; never what moves with the price —, those out of the list, the strategies in
    service, those followed, each market's price and state; the ideas ended within 24 hours (§3.5) — never one taken by
    a trade (the asset shows the trade), never on a market the order's network does not trade (never listed)."""
    import os
    from openinterests.research import ideas
    from openinterests.market import capture
    from openinterests.research.momentum_breakout import columns, network
    from openinterests.app import pages as mb_pages
    listed_, off, strategies = listed(root, now_ms)
    try:
        got, gone = (_listing(root, now_ms) if network.shown() else None), ideas.taken(root, os.environ.get("OI_APPROVAL_DIR"))
        book, on = ideas.load(root), {s["id"] for s in strategies}
        #: ITS STRATEGY SWITCHED OFF, NOT YET WRITTEN BY A PASS: « Strategy off » at the register's moment
        off_now = [mb_pages.end_known(root, i) for i in book["ideas"].values() if not i.get("end") and i["strategy"] not in on
                   and ideas.receivable(i["close_ms"], i.get("judged_at_ms") or i["close_ms"])]
        #: AN ARCHIVED OR DELETED STRATEGY'S IDEAS LEAVE WITH IT (amendment 3.3; plan A6, lot 4): ended ones too
        from openinterests.research.momentum_breakout import idea_list
        public = idea_list.public(root)
        ended = sorted([i for i in ideas.ended(book, since_ms=int(now_ms) - DAY)
                        + [i for i in off_now if (i["end"]["at_ms"] or -1) >= int(now_ms) - DAY]
                        if i["id"] not in gone and (got is None or i["coin"] in got) and i["strategy"] in public],
                       key=lambda i: (-int(i["end"]["at_ms"]), i["coin"], i["strategy"]))
    except Exception:                                   # noqa: BLE001 — unread: no section, never a false end
        ended = []
    try:
        table = columns.facts(capture.latest(root, now_ms=now_ms), now_ms=now_ms)
    except Exception:                                   # noqa: BLE001 — no price read: the skeleton, never no page
        table = {}

    def volume(coin):
        v = (table.get(coin) or {}).get("volume")
        return -1 if v is None else v
    listed_.sort(key=lambda i: (-int(i["close_ms"]), -volume(i["coin"]), i["coin"].casefold(), i["name"]))
    #: THE FOLLOWED STRATEGIES LIBRARY COUNTS (« Followed n »): the published ones followed — one object, one figure
    from . import library
    on, published = store.following(root), sorted(s["id"] for s, _ in library.published(root))
    return {"listed": listed_, "off": off, "strategies": strategies, "published": published,
            "followed": [x for x in published if x in on],
            "next": _next_closes(root, now_ms), "table": table, "states": _states(root), "ended": ended}


def _next_closes(root, now_ms: int) -> dict:
    """{side: the earliest next close of that side's strategies in service} — a Daily strategy's is the day's, never the
    4H's (§3.6); a side without a strategy in service, none."""
    from openinterests.research import ideas
    out = {}
    try:
        for d in ideas.active(root):
            comp = d["result"]["composition"]
            step = ideas.STEP[comp["configuration"]["timeframe"]]
            at = (int(now_ms) // step + 1) * step
            out[comp["direction"]] = min(out.get(comp["direction"], at), at)
    except Exception:                                   # noqa: BLE001 — unread: no close said, never a guessed one
        return {}
    return out


def row(idea: dict, *, mark, state: str) -> str:
    """ONE IDEA (§3.2, §3.3): the market, its price — live, Mainnet's, as Markets —, its tag; the strategy and the
    reason; the age and the validity's end, as the card says them. A phone keeps the market, the price, the strategy
    and the age."""
    from openinterests.research.momentum_breakout import columns, idea_card, idea_list
    px = (f'<div class="ipx sub" data-px>{h(ui.price_text(mark))}</div>' if mark is not None
          else ui.skeleton("div", cls="ipx sub", attrs=" data-px"))
    #: THE ASSET OPENED FROM IDEAS (§5.1): its own list of ideas on its left — the filters added by the script
    return (f'<a class="irow" href="{h(idea_list.href(idea))}" data-base="{h(idea_list.href(idea))}" data-net="main" '
            f'data-coin="{h(idea["coin"])}" data-idea="{h(idea["id"])}" data-s="{h(idea["strategy"])}">'
            f'{ui.logo(idea["coin"])}<div class="inm name">{ui.name(idea["coin"])}{columns.tag(state)}</div>{px}'
            f'<div class="ist">{h(idea["name"])}</div><div class="iwy sub">{h(reason(idea))}</div>'
            f'<div class="iag sub">{ui.ago(idea["close_ms"])}</div><div class="ivu sub">{ui.left(idea["valid_until_ms"])}</div></a>')


def ended_row(idea: dict) -> str:
    """AN IDEA ENDED (§3.5): the market, its side, its strategy, the end's reason, its result in R as its card says it
    (Vincent, 2026-11-15), and its hour; the whole row opens the asset on this idea, its « Ended » card (§5.2)."""
    from openinterests.research.momentum_breakout import idea_card, idea_list
    words, at = idea_card.end_of(idea)
    #: ITS RESULT IN R, AS ITS CARD SAYS IT (Vincent, 2026-11-15)
    r = idea_card.result_of(idea)
    res = f' · <span class="{r[1]}">{r[0]}</span>' if r else ""
    return (f'<a class="erow" href="{h(idea_list.href(idea))}" data-base="{h(idea_list.href(idea))}" data-d="{h(idea["direction"])}" '
            f'data-coin="{h(idea["coin"])}" data-idea="{h(idea["id"])}" data-s="{h(idea["strategy"])}">'
            f'{ui.logo(idea["coin"])}<div class="enm name">{ui.name(idea["coin"])}'
            f'<span class="sub">{"Long" if idea["direction"] == "long" else "Short"}</span></div>'
            f'<div class="ist">{h(idea["name"])}</div><div class="ewy">{h(words)}{res}</div><div class="eat sub">{at}</div></a>')


def side_of(strategy: dict) -> str:
    """A strategy's side, from its summary's « Long · 4H » (`ideas.summaries`)."""
    return (strategy.get("sub") or "").split(" · ")[0].strip().lower()


def page(root, *, now_ms: int) -> str:
    """THE PAGE (§2, §3): « Watchlist », the selector, the filters' bar, the phone's tabs, the two columns — each its
    header « Long · n », its rows, « No ideas » and the next close when it shows none, its foot the ideas Testnet does
    not trade —; in their place « You follow no strategy » with none followed, « No ideas match » and
    « Clear filters » when the filters leave nothing (§3.6); « Browse Library » when no idea is live. Written
    unfiltered: the script applies the filters at once."""
    from openinterests.account.files import nobody
    got = read(root, now_ms)
    #: NOBODY'S PAGE (plan A3, lot 2): its columns blurred and inert until the account's part is in place
    wait = ' class="oi-part" aria-busy="true" inert' if nobody() else ""
    cols = tabs = ""
    for side, word, tone in SIDES:
        mine = [i for i in got["listed"] if i["direction"] == side]
        off = sum(1 for i in got["off"] if i["direction"] == side)
        rows = "".join(row(i, mark=(got["table"].get(i["coin"]) or {}).get("mark"),
                           state=got["states"].get(i["coin"], "")) for i in mine)
        cols += (f'<section class="icol" data-side="{side}">'
                 #: ITS HEADER, MARKETS' COLUMN'S (Vincent, 2026-11-15: « pourquoi ne restes-tu pas sur le même modèle que les
                 #: colonnes de Markets ? Cela permettrait d'introduire des filtres par métriques ultérieurement »): its title
                 #: opens its strategies' menu, its line says the choice; on a phone, the tab says the side, the title
                 #: « Strategies »
                 f'<div class="ich"><div class="chd"><button type="button" class="ctitle" data-f="{side}" aria-haspopup="dialog">'
                 f'<span class="ctn"><span class="idk"><b class="{tone}">{word}</b> · <span data-n>{len(mine)}</span></span>'
                 f'<span class="iph">Strategies</span></span>{CHEV}</button></div><div class="cdsc" data-said>Followed</div></div>'
                 f'<div class="irows">{rows}</div>'
                 f'<div class="cempty" data-empty="none"{"" if not mine else " hidden"}><b>No ideas</b>'
                 + (f'<span class="sub">Next close {ui.at(got["next"][side])}</span>' if side in got["next"] else "")
                 + '</div>'
                 '<div class="cempty" data-empty="match" hidden><b>No ideas match</b>'
                 '<button type="button" class="btn" data-clear>Clear filter</button></div>'
                 f'<div class="rfoot" data-off{"" if off else " hidden"}><span data-n>{off}</span> not traded on Testnet</div>'
                 "</section>")
        tabs += (f'<button type="button" role="tab" data-tab="{side}" aria-selected="false">{word} · '
                 f'<span data-n>{len(mine)}</span></button>')
    #: EACH STRATEGY ITS SIDE (« Short · 4H »): a column's menu offers its side's only (independent review of fef4c809)
    #: THE PUBLISHED STRATEGIES (plan A3, lot 2): the account's follows the page takes are among them, as `followed`
    data = {"strategies": [{"id": s["id"], "name": s["name"], "d": side_of(s)} for s in got["strategies"]],
            "followed": got["followed"], "off": [[i["strategy"], i["direction"]] for i in got["off"]],
            "published": got["published"]}
    #: RAW TEXT IN A SCRIPT ELEMENT: never a « </script> » inside it
    blob = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    #: « ENDED · 24h », FOLDED, UNDER THE COLUMNS (§3.5, §3.6): only with rows; none and no idea live, « Browse Library »
    ended = (f'<details class="iend"><summary><b>Ended · 24h</b> <span data-n>{len(got["ended"])}</span>{CHEV}</summary>'
             f'<div class="erows">{"".join(ended_row(i) for i in got["ended"])}</div></details>' if got["ended"] else "")
    #: WRITTEN ALWAYS, SHOWN WITHOUT ROWS (plan A3, lot 2): the account's taken ideas leave the list in the page
    browse = (f'<div class="ibrowse"{" hidden" if got["listed"] or got["ended"] else ""}>'
              '<a class="btn" href="watchlist/library/">Browse Library</a></div>')
    #: NO FILTERS' BAR (Vincent, 2026-11-15: « c'est chargé en terme d'UI, 2 blocs de filtres »): each column's own; its
    #: caption on the title's line
    return ('<div class="spg sideas"><div class="stop"><h1>Watchlist</h1>' + selector("Ideas") +
            #: ITS PRICES ARE MAINNET'S, NAMED ON TESTNET WHEN IT LISTS ANY (Vincent, 2026-11-14) — on a phone too, without the hour
            f'<span class="icap">{"<span class=inet>Mainnet prices<i> · </i></span>" if got["listed"] and network.two_networks() else ""}'
            f'<span class="iupd">Updated {ui.at(now_ms)}</span></span></div>'
            f'<div id="sideas"{wait}><div class="itabs" role="tablist">{tabs}</div><div class="icols">{cols}</div>'
            '<div class="inone" data-state="none" hidden><b>You follow no strategy</b>'
            '<a class="btn" href="watchlist/library/">Browse Library</a></div>'
            f'{ended}{browse}'
            f'<script type="application/json" id="sidata">{blob}</script>'
            f"</div></div><script>{JS}</script>")


CHEV = '<svg class="chev" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>'

#: THE FILTERS, THE TABS AND THE MINUTE IN PLACE (§3.3, §3.4): the address's filters first, else the device's last
#: choice (`oi.ideas`), else everything; a choice made written in the address and on the device; a phone's tab the last
#: chosen (`oi.ideas.tab`), else the first holding ideas — decided at the opening, never moved by a refresh. The menu
#: is Markets' (`.cpop`, held through the minute); the follows corrected from the editor's states, as the library does
JS = r"""(function(){
var R=document.getElementById("sideas");if(!R)return;
function data(){try{return JSON.parse(document.getElementById("sidata").textContent);}catch(e){return {strategies:[],followed:[],off:[]};}}
var SIDES=["long","short"],D=data(),F={long:[],short:[]},URLF=false,TAB=null,P=null,PS=null,SC=null,VISITOR=false;
//: A VISITOR'S IDEAS ARE EVERY PUBLISHED STRATEGY'S, « All » (beta Mainnet mandate, amendment 3.2 §1: « « All » par
//: défaut pour un visiteur, « Followed » pour un compte »; the whole-product review of 2026-11-21: a visitor's Ideas
//: always said « You follow no strategy »): set once its part says no session, kept through the minute's versions
function seen(){if(VISITOR)D.followed=(D.published||[]).slice();}
//: A COMMON PAGE WAITS FOR ITS ACCOUNT'S PART (plan A3, lot 2, `ui.LIVE_JS`): nothing filtered, no tab chosen, before it
var WAIT=document.documentElement.getAttribute("data-oi-part")==="wait",COMMON=WAIT;
//: ON A COMMON PAGE THE FOLLOWS ARE THE PART'S ALONE (Codex on 0f8a8f43): never the editor's, maybe another account's
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
function ids(v){return (v||"").split(",").filter(Boolean);}
function side(id){var s=D.strategies.filter(function(x){return x.id===id;})[0];return s?s.d:"";}
//: THE ADDRESS: « long= », « short= », each its column's; « strategy= » (Library's « live ideas »), each strategy in
//: its own side's column
function fromUrl(){var q=new URLSearchParams(location.search);if(!q.has("long")&&!q.has("short")&&!q.has("strategy"))return null;
  var b=ids(q.get("strategy")),of=function(d){return b.filter(function(x){return side(x)===d;});};
  return {long:q.has("long")?ids(q.get("long")):of("long"),short:q.has("short")?ids(q.get("short")):of("short")};}
//: THE DEVICE'S LAST CHOICE (`oi.ideas`), each column's; the former single choice is none
function kept(){try{var k=JSON.parse(localStorage.getItem("oi.ideas")||"null");if(k&&typeof k==="object"&&(Array.isArray(k.long)||Array.isArray(k.short)))
  return {long:Array.isArray(k.long)?k.long:[],short:Array.isArray(k.short)?k.short:[]};}catch(e){}return null;}
var U=fromUrl();URLF=!!U;F=U||kept()||F;
//: A STRATEGY NO LONGER IN SERVICE (switched off, an old link) is no choice: never « 1 strategies » over nothing
function known(){return D.strategies.map(function(s){return s.id;});}
SIDES.forEach(function(s){F[s]=F[s].filter(function(x){return known().indexOf(x)>=0;});});
function query(){return SIDES.filter(function(s){return choice(s).length;}).map(function(s){
  return s+"="+choice(s).map(encodeURIComponent).join(",");}).join("&");}
function choose(side,v){SIDES.forEach(function(d){F[d]=choice(d);});F[side]=v;try{localStorage.setItem("oi.ideas",JSON.stringify(F));}catch(e){}
  var q=query();try{history.replaceState(null,"",location.pathname+(q?"?"+q:""));}catch(e){}apply();}
//: A COLUMN'S CHOICE: the address's as it says it — a link from Library may name a strategy not followed —; the
//: device's, among those followed only, so that an Unfollow is never undone by a choice kept (independent review of
//: fef4c809)
function choice(d){return URLF?F[d]:F[d].filter(function(x){return D.followed.indexOf(x)>=0;});}
//: A COLUMN'S STRATEGIES: its choice, none chosen, those followed (Vincent, 2026-11-15: « j'ai unfollow les 3
//: strategies et pourtant la page Ideas n'a pas bougé »)
function admitted(d){var c=choice(d),of=c.length?c:D.followed;return known().filter(function(x){return of.indexOf(x)>=0;});}
function offered(d){var c=choice(d);return D.strategies.filter(function(s){return s.d===d&&(D.followed.indexOf(s.id)>=0||c.indexOf(s.id)>=0);});}
function count(side,id){var n=0;[].forEach.call(R.querySelectorAll('.icol[data-side="'+side+'"] .irow'),function(r){if(r.dataset.s===id)n++;});return n;}
function said(side){var c=choice(side),pick=D.strategies.filter(function(s){return c.indexOf(s.id)>=0;});
  return !pick.length?(VISITOR?"All":"Followed"):pick.length===1?pick[0].name:pick.length+" strategies";}
function apply(){var none=!choice("long").length&&!choice("short").length&&!D.followed.length,shown={};
  SIDES.forEach(function(side){var c=R.querySelector('.icol[data-side="'+side+'"]');if(!c)return;var in_=admitted(side);
    var rs=c.querySelectorAll(".irow"),n=0;[].forEach.call(rs,function(r){var on=in_.indexOf(r.dataset.s)>=0;r.hidden=!on;if(on)n++;});
    shown[side]=n;c.querySelector(".ich [data-n]").textContent=n;
    //: A CHOICE THAT EMPTIES ITS COLUMN says so and undoes itself there; a column empty by itself, « No ideas »
    var match=choice(side).length>0&&!n&&rs.length>0;
    c.querySelector('[data-empty="none"]').hidden=n>0||match;c.querySelector('[data-empty="match"]').hidden=!match;
    var off=D.off.filter(function(o){return o[1]===side&&in_.indexOf(o[0])>=0;}).length,f=c.querySelector("[data-off]");
    f.hidden=!off;f.querySelector("[data-n]").textContent=off;
    var b=c.querySelector("[data-f]");c.querySelector("[data-said]").textContent=said(side);b.classList.toggle("on",choice(side).length>0);
    var t=R.querySelector('.itabs [data-tab="'+side+'"] [data-n]');if(t)t.textContent=n;});
  //: ITS PRICES NAMED ONLY OVER PRICES SHOWN
  var nt=document.querySelector(".icap .inet");if(nt)nt.hidden=none;
  R.querySelector(".icols").hidden=none;R.querySelector(".itabs").hidden=none;R.querySelector('[data-state="none"]').hidden=!none;
  //: AN END, ITS STRATEGY MAYBE SWITCHED OFF SINCE (« Strategy off », Codex on fef4c809): the column's choice or the
  //: follows, never the strategies in service
  var E=R.querySelector(".iend"),en=0;if(E){[].forEach.call(E.querySelectorAll(".erow"),function(r){var d=r.dataset.d;
    var c=choice(d);r.hidden=(c.length?c:D.followed).indexOf(r.dataset.s)<0;if(!r.hidden)en++;});
    E.hidden=none||!en;E.querySelector("summary [data-n]").textContent=en;}
  if(TAB===null){try{TAB=localStorage.getItem("oi.ideas.tab");}catch(e){}if(TAB!=="long"&&TAB!=="short")TAB=shown.long||!shown.short?"long":"short";}
  //: EACH ROW CARRIES THE FILTERS (§5.1): the asset's list on the left shows what this page shows
  var q=query();[].forEach.call(R.querySelectorAll("[data-base]"),function(r){r.setAttribute("href",r.dataset.base+(q?"&"+q:""));});
  tab(TAB);if(P)menu(PS);}
function tab(side){[].forEach.call(R.querySelectorAll(".itabs [data-tab]"),function(b){b.setAttribute("aria-selected",b.dataset.tab===side?"true":"false");});
  [].forEach.call(R.querySelectorAll(".icol"),function(c){c.classList.toggle("on",c.dataset.side===side);});}
function shut(){if(P){P.remove();P=null;PS=null;}if(SC){SC.remove();SC=null;}}
//: A COLUMN'S MENU, UNDER ITS HEADER, AS MARKETS' COLUMNS (Vincent, 2026-11-15: « le filtre de stratégie affiché comme
//: les filtres des colonnes. Ex: colonne Long = filtre de strategie Long »): « All followed », then each strategy, each
//: its count in this column
function menu(side){var a=R.querySelector('.icol[data-side="'+side+'"] [data-f]'),c=choice(side),all=!c.length,fresh=!P;PS=side;
  var list=offered(side),total=0;D.followed.forEach(function(x){total+=count(side,x);});
  var html='<div class="ph3">'+(side==="long"?"Long":"Short")+' · strategies</div><div class="plist gck">'
    +'<button type="button" data-st="" class="'+(all?"on":"")+'">'+(VISITOR?"All":"All followed")+'<span class="n">'+total
    +'</span><span class="ck">'+(all?"✓":"")+"</span></button>"+list.map(function(s){var on=c.indexOf(s.id)>=0;
    return '<button type="button" data-st="'+esc(s.id)+'" class="'+(on?"on":"")+'">'+esc(s.name)+'<span class="n">'+count(side,s.id)
      +'</span><span class="ck">'+(on?"✓":"")+"</span></button>";}).join("")+"</div>";
  if(!fresh){P.innerHTML=html;return;}
  P=document.createElement("div");P.className="cpop";P.setAttribute("role","dialog");P.setAttribute("aria-label",side+" strategies");P.innerHTML=html;
  if(window.innerWidth<900){SC=document.createElement("div");SC.className="cscrim";SC.onclick=shut;document.body.appendChild(SC);P.classList.add("sheet");document.body.appendChild(P);}
  else{var r=a.getBoundingClientRect();document.body.appendChild(P);var w=P.offsetWidth;P.style.top=(window.scrollY+r.bottom+6)+"px";
    P.style.left=Math.max(8,Math.min(window.scrollX+r.left,window.scrollX+innerWidth-w-8))+"px";}
  P.onclick=function(e){e.stopPropagation();var b=e.target.closest("[data-st]");if(!b)return;var id=b.dataset.st,s=choice(PS).slice(),i=s.indexOf(id);
    if(!id)s=[];else if(i>=0)s.splice(i,1);else s.push(id);choose(PS,s);};}
document.addEventListener("click",function(e){if(!e.target.closest)return;
  var f=e.target.closest("[data-f]");
  if(f){e.preventDefault();var side=f.dataset.f,same=P&&PS===side;shut();if(!same)menu(side);return;}
  var c=e.target.closest("[data-clear]");if(c){shut();choose(c.closest(".icol").dataset.side,[]);return;}
  var t=e.target.closest(".itabs [data-tab]");if(t){TAB=t.dataset.tab;try{localStorage.setItem("oi.ideas.tab",TAB);}catch(x){}tab(TAB);return;}
  if(P&&!P.contains(e.target))shut();});
document.addEventListener("keydown",function(e){if(e.key==="Escape")shut();});
//: THE FOLLOWS NOW (the library's own source, `/api/strategies`): a Follow made in the library counts at once
fetch("/api/strategies",{headers:{"X-OI-Decide":"1"}}).then(function(r){return r.ok?r.json():null;}).then(function(j){
  if(!j||!j.library||COMMON)return;D.followed=Object.keys(j.library).filter(function(k){return j.library[k].followed&&!j.library[k].archived;});apply();}).catch(function(){});
//: THE ACCOUNT'S PART PUT IN PLACE (plan A3, lot 2): its taken ideas out of the lists, Markets' words as tags, its follows
//: among the published strategies — on the page's columns at once (new rows: nothing moves), and on each of the minute's
//: new versions before they are shown (`swap`, called by `ui.LIVE_JS`'s `oiInPlace`)
function tagOf(w){if(!w||w==="On the book")return "";return '<span class="'+({Short:"pill side short","On the book":"pill tag opill"}[w]||"pill side")+'">'+esc(w)+"</span>";}
function own(p,root){var t=(p.ideas||{}).taken||[],st=(p.markets||{}).states||{},s=root.querySelector("#sidata");
  [].forEach.call(root.querySelectorAll(".irow[data-idea],.erow[data-idea]"),function(r){if(t.indexOf(r.dataset.idea)>=0)r.remove();});
  [].forEach.call(root.querySelectorAll(".irow"),function(r){var w=st[r.dataset.coin],n=r.querySelector(".inm");if(w&&n)n.insertAdjacentHTML("beforeend",tagOf(w));});
  try{var d=JSON.parse(s.textContent);d.followed=((p.strategies||{}).followed||[]).filter(function(x){return (d.published||[]).indexOf(x)>=0;});
    s.textContent=JSON.stringify(d).replace(/</g,"\\u003c");}catch(e){}
  var b=root.querySelector(".ibrowse");if(b)b.hidden=!!root.querySelector(".irow,.erow");}
//: ALWAYS FROM THE COMMON VERSION LAST SERVED (`SRC`), never from the page as an earlier part left it
var SRC=R.innerHTML;
window.oiOwnPart={fill:function(p){if(p){var n=document.createElement("div"),e=R.querySelector(".iend[open]");n.innerHTML=SRC;own(p,n);
    R.innerHTML=n.innerHTML;if(e&&R.querySelector(".iend"))R.querySelector(".iend").open=true;D=data();}
  //: A VISITOR ONLY ON A 401 (`ui.oiVisitor`'s mark): a part that did not answer within 3 s is no visitor
  else if(document.documentElement.classList.contains("oi-visitor")){VISITOR=true;seen();}WAIT=false;apply();},
  swap:function(p,nw){var n=nw.querySelector("#sideas");if(n){SRC=n.innerHTML;if(p)own(p,n);}}};
//: THE MINUTE IN PLACE (`ui.LIVE_JS`, `again`): the columns and their data swapped — the follows the server renders now
//: included —, the filters, the tab, the scroll kept
window.oiInPlace=function(nw){var n=nw.querySelector("#sideas");if(!n)return false;var e=R.querySelector(".iend[open]");
  R.innerHTML=n.innerHTML;if(e&&R.querySelector(".iend"))R.querySelector(".iend").open=true;D=data();seen();var c=nw.querySelector(".icap"),m=document.querySelector(".icap");
  if(c&&m)m.innerHTML=c.innerHTML;apply();if(window.oiTimes)window.oiTimes();return true;};
if(!WAIT)apply();})();"""

CSS = """<style>
.sideas .stop{display:flex;align-items:center;gap:16px;flex-wrap:wrap;padding-top:14px}
.sview{display:inline-flex;padding:3px;border-radius:10px;background:var(--oi-raise);border:1px solid var(--oi-line2)}
.sview a{color:var(--oi-sub);font-size:var(--oi-fs-sm);padding:5px 12px;border-radius:7px}
.sview a[aria-current=page]{background:var(--oi-chip);color:var(--oi-text)}
.ibar{display:flex;align-items:center;gap:8px;margin-top:14px}.ibar .gch .chev{width:14px;height:14px;fill:none;stroke:var(--oi-sub);stroke-width:2}
.ibar .gch.on .chev{stroke:var(--oi-up)}.ibar .gch em{font-style:normal;margin-left:4px;color:var(--oi-sub)}.ibar .gch.on em{color:inherit}
.ich .ctitle.on .chev{stroke:var(--oi-up)}.ich .iph{display:none}.ich .ctn b{font-weight:600}
.icol .cempty[hidden]{display:none}.icol .cempty .btn{display:inline-flex;width:auto;margin-top:10px;padding:0 14px}
.icap{margin-left:auto;font-size:var(--oi-fs-sm);color:var(--oi-sub);white-space:nowrap}.icap .inet i{font-style:normal}
.icols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px;align-items:start;margin-top:12px}
.icol{border:1px solid var(--oi-line);border-radius:14px;background:var(--oi-panel);overflow:hidden}
.irow{display:grid;grid-template-columns:32px minmax(0,.75fr) minmax(0,1.5fr) 120px;column-gap:12px;align-items:center}
.cpop [data-st] .n{margin-left:auto;color:var(--oi-sub);font-weight:400}.cpop [data-st] .ck{min-width:14px}
.irow{grid-template-areas:"lg nm st ag" "lg px wy vu";row-gap:2px;padding:11px 16px}
.irows .irow:not([hidden])~.irow:not([hidden]){border-top:1px solid var(--oi-line)}.irow:hover{background:var(--oi-raise)}
.irow .ipx.oi-sk{justify-self:start;width:6em;max-width:6em}
.ibrowse{margin-top:14px}.ibrowse .btn{display:inline-flex;width:auto;padding:0 16px}
.irow .logo{grid-area:lg;width:32px;height:32px}.irow .inm{grid-area:nm;font-size:var(--oi-fs-md);min-width:0;flex-wrap:wrap;row-gap:2px}.irow .inm .pill{white-space:nowrap}
.irow .ipx{grid-area:px}.irow .ist{grid-area:st;min-width:0;align-self:end}
.irow .iwy{grid-area:wy;min-width:0;align-self:start}
.irow .iag{grid-area:ag;text-align:right}.irow .ivu{grid-area:vu;text-align:right;white-space:nowrap}
.icol .rfoot{padding:10px 16px}.icol .cempty{padding:18px 16px}
.itabs{display:none}
.iend{margin-top:14px;border:1px solid var(--oi-line);border-radius:14px;background:var(--oi-panel);overflow:hidden}.iend[hidden]{display:none}
.iend summary{display:flex;align-items:center;gap:8px;padding:12px 16px;cursor:pointer;list-style:none;color:var(--oi-sub)}
.iend summary::-webkit-details-marker{display:none}.iend summary b{font-weight:600;color:var(--oi-text)}
.iend .chev{width:14px;height:14px;fill:none;stroke:var(--oi-sub);stroke-width:2;margin-left:auto}.iend[open] .chev{transform:rotate(180deg)}
.erow{display:grid;grid-template-columns:32px calc(100%/6 - 70.67px) calc(100%/3 - 141.33px) minmax(0,1fr) 110px;
 grid-template-areas:"lg nm st wy at";column-gap:12px;align-items:center;padding:10px 16px;border-top:1px solid var(--oi-line);
 color:var(--oi-text)}
.erow[hidden]{display:none}.erow:hover{background:var(--oi-raise)}.erow .logo{grid-area:lg;width:32px;height:32px}
.erow .enm{grid-area:nm;gap:8px;font-size:var(--oi-fs-md)}.erow .ist{grid-area:st;min-width:0}.erow .ewy{grid-area:wy}.erow .eat{grid-area:at;text-align:right;white-space:nowrap}
.inone{margin-top:12px;padding:30px 16px;text-align:center;border:1px dashed var(--oi-line2);border-radius:14px}
.inone b{display:block;font-size:var(--oi-fs-lg);font-weight:600}.inone .btn{display:inline-flex;margin-top:12px;width:auto;padding:0 16px}
@media(max-width:899px){.spg .sview{order:3}.spg .stop{row-gap:12px}.spg .stop h1{line-height:38px}.spg .stop::after{content:"";order:2;flex-basis:100%;height:0}
 .sideas{padding:0 0 24px}.sideas .stop,.sideas .ibar{padding-left:16px;padding-right:16px}.icap .iupd,.icap .inet i{display:none}
 .itabs{display:flex;gap:16px;margin:12px 0 0;padding:0 16px;border-bottom:1px solid var(--oi-line)}
 .itabs button{flex:none;min-height:40px;padding:0;border:0;border-bottom:2px solid transparent;background:none;color:var(--oi-sub);
  font:500 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
 .itabs button[aria-selected=true]{color:var(--oi-text);border-bottom-color:var(--oi-up)}
 .icols{display:block;margin-top:0}.icol{display:none;border:0;border-radius:0;background:none}.icol.on{display:block}
 .ich .idk{display:none}.ich .iph{display:inline}
 .irow{grid-template-columns:36px minmax(0,1fr) auto;grid-template-areas:"lg nm ag" "lg px vu" "lg st st";padding:12px 16px}
 .irow .logo{width:36px;height:36px;align-self:start;margin-top:2px}.irow .ist{font-size:var(--oi-fs-sm);color:var(--oi-sub)}
 .irow .iwy{display:none}.ibrowse,.inone,.iend{margin:14px 16px 0}
 .erow{grid-template-columns:36px minmax(0,1fr) auto;grid-template-areas:"lg nm at" "lg st wy";row-gap:2px}
 .erow .logo{width:36px;height:36px;align-self:start;margin-top:2px}.erow .ist,.erow .ewy{font-size:var(--oi-fs-sm);color:var(--oi-sub)}.erow .ewy{text-align:right}}
</style>"""
