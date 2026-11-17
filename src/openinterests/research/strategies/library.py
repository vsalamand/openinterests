"""STRATEGIES, THE LIBRARY (framing 61 §4, mockups S1–S2; Vincent, 2026-11-13): the published strategies in a table on a
desktop, cards on a phone — each its name, side and unit, its first two conditions in their measures' words, its
trigger, its plan and its Stop, its live ideas, Follow; « New strategy »; the toggles « Followed n », « Mine »,
« Archived » (Strategies › Ideas mandate §4: « Followed » replaces Portfolio's Playbook, whose address sends here).
Four states, never mixed: published (here), followed (« Followed », notified), in service (its ideas,
`store.observed`), and no execution authorisation for a simple strategy (each order confirmed by the user).

A renderer: it reads the store, never an order or a position; the follow buttons post to the editor
(`/api/strategies/<id>/follow`), and the page corrects its rows from the editor's states (`/api/strategies`) since it is
written once a minute."""
from __future__ import annotations

from decimal import Decimal as D
from html import escape as h

from . import picker, store

UNIT = {"4h": "4H", "Daily": "Daily"}
#: LIBRARY'S ADDRESS (mandate §2), and the Playbook's former one's destination: Library filtered on Followed (§4)
HREF = "strategies/library/"
FOLLOWED = f"/{HREF}?followed=1"


def _latest(root, ident) -> "dict | None":
    vs = store.versions(root, ident)
    return vs[-1] if vs else store.draft(root, ident)


def published(root, *, archived: bool = False) -> list:
    """`[(identity, latest)]` of the simple strategies, by name — the library's, or the archived ones."""
    out = []
    for s in store.strategies(root):
        if ("archived_at" in s) != archived or not store.simple(root, s["id"]):
            continue
        d = _latest(root, s["id"])
        if d is not None:
            out.append((s, d))
    return sorted(out, key=lambda x: x[0]["name"].casefold())


def published_by(root, address) -> list:
    """THE SAVED STRATEGIES OF ONE ADDRESS (plan A6, lot 10; the public profile, mandate §1 bis point 2, kept by Vincent
    on 2026-11-17): `published`'s, of that owner — the operator's `"user"` ones for the operator's address."""
    from openinterests.research.momentum_breakout import account_files, idea_list
    who = str(address or "").lower()
    try:
        operator = account_files.operator(root)
    except ValueError:
        operator = None
    owner, public = idea_list.USER if who and who == operator else who, idea_list.public(root)
    return [(s, d) for s, d in published(root) if who and s["id"] in public and idea_list.owner_of(s) == owner]


def history(root, ident) -> dict:
    """WHAT A STRATEGY LEFT (Delete only without it, framing 61 §4): its ideas in the book (live or ended, kept 30 days)
    and the trades prepared from them — `{"ideas": n, "trades": n}`. Read only, outside the order path."""
    from openinterests.research import activations, ideas, manual
    #: EVER IN SERVICE, A DURABLE HISTORY (lot 4 review): the ideas' book keeps 30 days only — a strategy the register
    #: ever put in service may have produced ideas since forgotten, so it keeps Archive, never Delete
    return {"ideas": sum(1 for i in ideas.load(root)["ideas"].values() if i.get("strategy") == ident),
            "trades": sum(1 for m in manual.read(root) if (m.get("idea") or {}).get("strategy") == ident),
            "served": any(e.get("strategy") == ident and e.get("event") in ("activate", "observe")
                          for e in [*activations.entries(root), *store.observation_entries(root)])}


def side_pill(d: dict) -> str:
    long = d["result"]["composition"]["direction"] == "long"
    return f'<span class="pill side{"" if long else " short"}">{"Long" if long else "Short"}</span>'


def unit_of(d: dict) -> str:
    return UNIT[d["result"]["composition"]["configuration"]["timeframe"]]


def trigger_words(d: dict) -> str:
    from .playbook import parts
    return next(w for k, w, _ in parts(d) if k == "Trigger")


def plan_words(d: dict) -> str:
    """« ≤ 1% · 2 R · 6 candles »: the entry's bound, the Target, the validity — the plan as it is today."""
    from .playbook import target_words
    comp = d["result"]["composition"]
    return f"≤ {float(comp['entry']['max_over']) * 100:g}% · {target_words(comp['target'])} · {comp['validity']['n']} candles"


def stop_line(d: dict) -> str:
    """« Stop above the trigger candle »: the plan's Stop under it (§4), the strategy's page's words."""
    from .playbook import stop_words
    comp = d["result"]["composition"]
    return f"Stop {stop_words(comp['stop'], comp['direction'] == 'long')}"


def live_ids(root, now_ms: "int | None" = None) -> dict:
    """`{strategy: [idea ids]}` of the ideas Ideas lists (`live_ideas`' own reading): an account's page subtracts those
    it took (plan A3, lot 2: the library everybody's, the account's part says its taken ideas)."""
    import time
    from .ideas_page import listed
    out = {}
    for i in listed(root, int(time.time() * 1000) if now_ms is None else now_ms)[0]:
        out.setdefault(i["strategy"], []).append(i["id"])
    return out


def live_ideas(root, now_ms: "int | None" = None) -> dict:
    """LIVE IDEAS, BY STRATEGY (§4): EXACTLY THE IDEAS IDEAS LISTS — its own reading (`ideas_page.listed`), its listing's
    freshness and its exclusions; one object, the same figures."""
    import time
    from collections import Counter
    from .ideas_page import listed
    return dict(Counter(i["strategy"] for i in listed(root, int(time.time() * 1000) if now_ms is None else now_ms)[0]))


def live_cell(ident: str, n: "int | None", ids=None) -> str:
    """« 2 › » to Ideas filtered on the strategy (« 2 live ideas › » on a phone); « 0 », dim and nothing to open; unread
    (None), nothing — never a 0 guessed."""
    if n is None:
        return '<span class="sli"></span>'
    #: ITS IDEAS NAMED (plan A3, lot 2): the page subtracts those the account took, drawn as here (`JS`, `count`)
    said = f' data-ideas="{h(" ".join(ids))}"' if ids is not None else ""
    if not n:
        return f'<span class="sli"{said}><em>0</em></span>'
    return (f'<span class="sli"{said}><a href="strategies/?strategy={h(ident)}">{n}<span> live idea{"s" if n > 1 else ""}'
            '</span> ›</a></span>')


def conditions_cell(d: dict) -> tuple:
    """(first, second line, full list): the first two conditions IN THE QUESTIONS' ORDER — the one Data and the
    strategy's page use (`readings.by_family`; mockup S1's note: « l'ordre fixe des questions ») —, then « +N
    conditions »; the whole list in its title, and by question on its page."""
    from openinterests.research.momentum_breakout import readings
    from .playbook import CONDITION_ROLES
    kept = [c for c in d["selection"]["criteria"] if c.get("role") in CONDITION_ROLES and c.get("enabled") is not False]
    words = [picker.words(c) for _name, group in readings.by_family(kept) for c in group]
    more = len(words) - 2
    #: THE SEPARATOR HELD TO WHAT IT FOLLOWS (lot 4 review: « · +3 conditions » began a line at 400 px)
    second = " · ".join(words[1:2] + ([f"+{more} condition{'s' if more > 1 else ''}"] if more > 0 else []))
    return (words[0] if words else ""), second, "\n".join(words)


def follow_button(ident: str, on: bool, *, small: bool = False) -> str:
    return (f'<button type="button" class="btn fbtn{" sm" if small else ""}{"" if on else " pri"}" data-follow="{h(ident)}" '
            f'aria-pressed="{"true" if on else "false"}">{"✓ Following" if on else "Follow"}</button>')


def by_words(root, ident) -> str:
    """WHOSE IT IS, WHEN ANOTHER ACCOUNT'S (UX-B1 mockups 14 and 16; Vincent, 2026-11-17: « le wallet identifie
    l'auteur »): « by 0x12ab…9f3c » — none for the operator's catalogue, none for the reader's own."""
    from openinterests.research.momentum_breakout import profile
    who = store.owner(root, ident)
    return "" if who == store.USER or store.owns(root, ident) else f"by {profile.short_address(who)}"


def state_words(root, ident) -> str:
    """« Not evaluated »: its economic interest is not established (its service is `idle`'s)."""
    return "Not evaluated"


#: NOT IN SERVICE, ONE WORDING, ONE TONE (lot 4 review): the library, the Playbook and the strategy's page alike
IDLE = '<em class="pbin">Inactive · no ideas</em>'


def idle(root, ident) -> str:
    return "" if ident in store.observed(root) else IDLE


def row(root, s: dict, d: dict, on: bool, live: "int | None" = None, ids=None) -> str:
    import re
    first, second, full = conditions_cell(d)
    ident = s["id"]
    #: « +3 conditions » NEVER CUT (400 px)
    more = re.sub(r"(\+\d+ conditions?)$", r'<span class="nw">\1</span>', h(second))
    #: WHAT THE TOGGLES READ (§4): followed, and the user's own (« Mine »)
    return (f'<div class="slr" data-sid="{h(ident)}" data-followed="{int(on)}" data-mine="{int(store.owns(root, ident))}" '
            f'data-href="strategies/{h(ident)}/"><span class="sln"><a href="strategies/{h(ident)}/">{h(s["name"])}</a>'
            f'<small>{side_pill(d)} {h(unit_of(d))} · {h(state_words(root, ident))}</small>'
            + (f'<small>{h(by)}</small>' if (by := by_words(root, ident)) else "") + f'{idle(root, ident)}</span>'
            f'<span class="slc" title="{h(full)}">{h(first)}<small>{more}</small></span>'
            f'<span class="slt">{h(trigger_words(d))}</span><span class="slp">{h(plan_words(d))}'
            f'<small>{h(stop_line(d))}</small></span>{live_cell(ident, live, ids)}'
            f'<span class="slf">{follow_button(ident, on, small=True)}</span></div>')


def former(root) -> str:
    """THE STRATEGIES OF BEFORE (paused in the journey since 2026-11-03), after the library's, greyed: their former
    Builder still reached — as the Playbook listed them until lot 4 —, never followed, never a simple strategy's page.
    Each says its state as that Builder says it — « Active » in service, « Inactive » otherwise —, never « Paused » over
    a strategy in service."""
    on = store.running(root)
    return "".join(_former_row(s, on) for s in sorted(store.strategies(root), key=lambda x: x["name"].casefold())
                   if "archived_at" not in s and not store.simple(root, s["id"]) and _latest(root, s["id"]) is not None)


def _former_row(s: dict, on) -> str:
    return (f'<div class="slr old" data-sid="{h(s["id"])}" data-href="strategies/{h(s["id"])}/edit/">'
            f'<span class="sln"><a href="strategies/{h(s["id"])}/edit/">{h(s["name"])}</a>'
            f'<small>Former strategy · {"Active" if s["id"] in on else "Inactive"}</small></span>'
            '<span class="slc"></span><span class="slt"></span>'
            '<span class="slp"></span><span class="sli"></span><span class="slf"></span></div>')


def own_rows(root) -> dict:
    """THE OWNER'S STRATEGIES NEVER SAVED, AND ITS ARCHIVED ONES (plan A3, lot 2; amendment 3.3: a draft, an archived
    strategy, are their owner's alone; plan A6, lot 5): not in the library everybody reads; given to their owner by the
    editor (`/api/strategies`, `rows`) and put in their place by the page — `{"library": …, "archived": …}`: a simple
    one's row from its draft or its latest version (archived ones in their list: Codex on 68a5b9aa), a former one's
    greyed row. None for any other account."""
    out = {"library": "", "archived": ""}
    on, live = store.following(root), store.running(root)
    for s in sorted(store.strategies(root), key=lambda x: x["name"].casefold()):
        if store.versions(root, s["id"]):
            #: ITS ARCHIVED ONES, SAVED (plan A6, lot 5): its own alone, in their list
            if "archived_at" in s and store.simple(root, s["id"]) and store.owns(root, s["id"]):
                out["archived"] += row(root, s, _latest(root, s["id"]), s["id"] in on)
            continue
        d = store.draft(root, s["id"])
        if d is None:
            continue
        if store.simple(root, s["id"]):
            out["archived" if "archived_at" in s else "library"] += row(root, s, d, s["id"] in on)
        elif "archived_at" not in s:
            out["library"] += _former_row(s, live)
    return out


def page(root, now_ms: "int | None" = None) -> str:
    """THE LIBRARY (S1; mandate §2, §4) at `/strategies/library/`: « Strategies », « Ideas · Library » beside it,
    « New strategy », the toggles « Followed n », « Mine », « Archived » — off at first, the address's (`?followed=1`,
    `?mine=1`, `?archived=1`) applied by the page; the table — both lists written, « Archived » shows the second."""
    from openinterests.research.momentum_breakout.account_files import nobody
    on, lib = store.following(root), published(root)
    #: NOBODY'S PAGE (plan A3, lot 2): its toggles and tables blurred and inert until the account's part is in place
    wait = ' oi-part" inert="' if nobody() else ""
    try:
        ids = live_ids(root, now_ms)
        live = {k: len(v) for k, v in ids.items()}
    except Exception:                                   # noqa: BLE001 — the library without its counts, never a 0
        live = ids = None
    head = ('<div class="slh"><span>Strategy</span><span>Conditions</span><span>Trigger</span><span>Plan</span>'
            '<span class="slh-l">Live ideas</span><span></span></div>')

    def table(items, which):
        rows = ("".join(row(root, s, d, s["id"] in on, None if live is None else live.get(s["id"], 0),
                            None if ids is None else ids.get(s["id"], [])) for s, d in items)
                + (former(root) if which == "library" else ""))
        empty = "No strategy" if which == "library" else "No strategy archived"
        return (f'<div class="slib{wait}" data-list="{which}"{" hidden" if which == "archived" else ""}>{head}{rows}'
                f'<div class="slnone" data-none="{empty}"{" hidden" if items else ""}>{empty}</div></div>')
    from .ideas_page import selector
    #: « IDEAS · LIBRARY » BESIDE THE TITLE (§2); THE TOGGLES (§4) in Ideas' filters' bar, its chips: one design for both
    chip = '<button type="button" class="gch" data-lf="{}" aria-pressed="false">{}</button>'
    return ('<div class="spg"><div class="stop"><h1>Strategies</h1>' + selector("Library")
            + '<a class="btn pri snew" href="strategies/new/">+ New strategy</a></div>'
            f'<div class="ibar sltg{wait}" role="group" aria-label="Strategies">'
            + chip.format("followed", f"Followed <em data-lfn>{sum(1 for s, _ in lib if s['id'] in on)}</em>")
            + chip.format("mine", "Mine") + chip.format("archived", "Archived") + "</div>"
            #: AN ARCHIVED STRATEGY IS ITS OWNER'S ALONE (amendment 3.3; plan A6, lot 5): never in the page everybody
            #: reads — there its owner's archived rows come with its part (`own_rows`)
            + table(lib, "library") + table([(s, d) for s, d in published(root, archived=True)
                                             if store.owns(root, s["id"])], "archived") + "</div>" + JS)


def size_words(root) -> str:
    """THE SIZE AN IDEA'S TRADE TAKES TODAY (mockup S2, « Profile · $9.65 »): the Profile's max loss per trade, in
    dollars — the only size rule built (`profile.manual_budget`'s cap); unset, « Your risk settings »."""
    from openinterests.research.momentum_breakout import profile
    r, p = profile.read_risk(root), profile.read_profile(root)
    if r is None or (r["mode"] != "usd" and p is None):
        return "Your risk settings"
    return f"Profile · {profile.money(profile.max_usd(r, p['allocated_usd'] if p else 0).quantize(D('0.01')))}"


#: FOLLOW / UNFOLLOW IN PLACE, THE TOGGLES (§4: « Followed n », « Mine », « Archived », the address saying them — the
#: Playbook's former address lands on `?followed=1`), and the rows corrected from the editor's states
JS = r"""<script>(function(){if(window.__slib)return;window.__slib=1;
var F={followed:0,mine:0,archived:0},Q=new URLSearchParams(location.search),each=function(q,f){Array.prototype.forEach.call(document.querySelectorAll(q),f);};
function post(id,verb){return fetch("/api/strategies/"+id+"/"+verb,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:"{}"})
 .then(function(r){return r.json().then(function(j){if(r.status!==200)throw j.say||"Not changed";return j;});});}
function paint(b,on){b.setAttribute("aria-pressed",on?"true":"false");b.classList.toggle("pri",!on);b.textContent=on?"✓ Following":"Follow";
 var r=b.closest(".slr");if(r)r.dataset.followed=on?"1":"0";}
function apply(){each("[data-lf]",function(c){var on=!!F[c.dataset.lf];c.setAttribute("aria-pressed",on?"true":"false");c.classList.toggle("on",on);});
 each('.slib[data-list="library"],.slib[data-list="archived"]',function(l){l.hidden=(l.dataset.list==="archived")!==!!F.archived;
  var n=0;Array.prototype.forEach.call(l.querySelectorAll(".slr"),function(r){var old=r.classList.contains("old");
   r.hidden=r.hasAttribute("data-gone")||(F.followed&&(old||r.dataset.followed!=="1"))||(F.mine&&(old||r.dataset.mine!=="1"));if(!r.hidden)n++;});
  var e=l.querySelector(".slnone");if(e){e.hidden=n>0;e.textContent=F.followed?"No strategy followed":e.dataset.none;}});
 var k=0;each('.slib[data-list="library"] .slr[data-followed="1"]:not([data-gone])',function(){k++;});each("[data-lfn]",function(x){x.textContent=k;});}
function address(){var q=["followed","mine","archived"].filter(function(k){return F[k];}).map(function(k){return k+"=1";}).join("&");
 history.replaceState(null,"",location.pathname+(q?"?"+q:""));}
document.addEventListener("click",function(e){if(!e.target.closest)return;var b=e.target.closest("[data-follow]");
 if(b){e.preventDefault();e.stopPropagation();if(b.disabled)return;var on=b.getAttribute("aria-pressed")==="true";b.disabled=true;
  post(b.dataset.follow,on?"unfollow":"follow").then(function(j){b.disabled=false;paint(b,!!j.followed);apply();
  if(j.followed&&j.active===false&&window.oiUI&&oiUI.toast)oiUI.toast(true,"Following","Inactive · no ideas until it is switched on");})
  .catch(function(m){b.disabled=false;if(window.oiUI&&oiUI.toast)oiUI.toast(false,typeof m==="string"?m:"The strategy editor is not running","");});return;}
 var c=e.target.closest("[data-lf]");if(c){F[c.dataset.lf]=F[c.dataset.lf]?0:1;apply();address();return;}
 var r=e.target.closest(".slr[data-href]");if(r&&!e.target.closest("a"))location.href="/"+r.dataset.href;},true);
Object.keys(F).forEach(function(k){F[k]=Q.get(k)==="1"?1:0;});if(location.hash==="#archived")F.archived=1;apply();
//: THE ACCOUNT'S PART PUT IN PLACE (plan A3, lot 2, `ui.LIVE_JS`): its follows and its own strategies on the rows — the
//: page's content written anew (new rows: nothing moves), its counts and toggles applied
//: ITS LIVE IDEAS LESS THOSE THE ACCOUNT TOOK (Codex on 08879627), as `live_cell` draws them
function count(c,t){var ids=(c.dataset.ideas||"").split(" ").filter(Boolean),n=ids.filter(function(x){return t.indexOf(x)<0;}).length,
  id=c.closest(".slr").dataset.sid;c.innerHTML=n?'<a href="strategies/?strategy='+id+'">'+n+"<span> live idea"+(n>1?"s":"")+"</span> ›</a>":"<em>0</em>";}
function own(p,root){var f=(p.strategies||{}).followed||[],m=(p.strategies||{}).mine||[],t=(p.ideas||{}).taken||[];
 [].forEach.call(root.querySelectorAll(".sli[data-ideas]"),function(c){count(c,t);});
 Array.prototype.forEach.call(root.querySelectorAll(".slr[data-sid]:not(.old)"),function(r){var id=r.dataset.sid,b=r.querySelector("[data-follow]");
  r.dataset.mine=m.indexOf(id)>=0?"1":"0";if(b)paint(b,f.indexOf(id)>=0);else r.dataset.followed=f.indexOf(id)>=0?"1":"0";});}
var SPG=document.querySelector(".spg"),SRC=SPG?SPG.innerHTML:"",EXTRA="",CAT=null,ACC=null,CACC=null,LAST=null;
//: THE OWNER'S STRATEGIES NEVER SAVED (`library.own_rows`, from the editor): each in its place by its name, simple first
function place(root){if(!EXTRA)return;["library","archived"].forEach(function(name){var L=root.querySelector('.slib[data-list="'+name+'"]');
 if(!L||!EXTRA[name])return;var t=document.createElement("div");t.innerHTML=EXTRA[name];
 [].slice.call(t.children).forEach(function(r){if(L.querySelector('.slr[data-sid="'+r.dataset.sid+'"]'))return;var old=r.classList.contains("old"),
  n=r.querySelector(".sln a").textContent.toLowerCase(),b=[].filter.call(L.querySelectorAll(".slr"),function(x){var o=x.classList.contains("old");
   return o&&!old||o===old&&x.querySelector(".sln a").textContent.toLowerCase()>n;})[0];L.insertBefore(r,b||L.querySelector(".slnone"));});
 var e=L.querySelector(".slnone");if(e)e.hidden=true;});}
window.oiOwnPart={fill:function(p){LAST=p;ACC=p&&p.account||null;if(SPG){var n=document.createElement("div");n.innerHTML=SRC;
 if(mine())place(n);if(p)own(p,n);correct(n,false);
 //: A NEW VERSION SWAPPED ONCE THE PAGE NO LONGER WAITS (Codex on 702ffd4c): never blurred nor inert again
 if(document.documentElement.getAttribute("data-oi-part")!=="wait")[].forEach.call(n.querySelectorAll(".oi-part"),function(e){
  e.classList.remove("oi-part");e.removeAttribute("aria-busy");e.removeAttribute("inert");});SPG.innerHTML=n.innerHTML;}apply();}};
//: THE MINUTE IN PLACE (Codex on 6b309af5: a reload lost the part when the next read failed): the new version swapped,
//: the part last put in place applied to it at once — then read again (`ui.LIVE_JS`)
//: THE OWNER'S ROWS KEPT UNTIL A NEWER ANSWER OF THE SAME ACCOUNT (Codex's twelfth pass: an editor down lost them)
window.oiInPlace=function(nw){var n=nw.querySelector(".spg");if(!n||!SPG)return false;SRC=n.innerHTML;CAT=null;
 window.oiOwnPart.fill(LAST);catalogue();return true;};
//: THE EDITOR'S STATES, KEPT (Codex on cda38df1): which strategy left the library or came back, applied whenever the
//: page is written again — the account's part may come after them; ITS FOLLOWS ONLY UNTIL A PART SAYS THEM (Codex on
//: 87f2e196: the latest part's, read each minute, never this first answer's)
function correct(root,follows){if(!CAT)return;[].forEach.call(root.querySelectorAll(".slib .slr"),function(r){var st=CAT[r.dataset.sid],
  list=r.closest(".slib").dataset.list;if(r.classList.contains("old"))return;
  var gone=!st||(list==="archived")!==!!st.archived;if(gone)r.setAttribute("data-gone","");else r.removeAttribute("data-gone");
  var b=r.querySelector("[data-follow]");if(follows&&b&&st)paint(b,st.followed);});}
//: THE EDITOR'S ANSWER IS ITS ACCOUNT'S (Codex on 3611a104, 62c58e7c): its owner's rows and its follows only beside that
//: account's part, in place — never before it, never beside another account's or a visitor's; what left the library
//: (archived, deleted: the store's, nobody's) marked at once
function mine(){return !!ACC&&ACC===CACC;}
//: READ AT THE OPENING AND AGAIN WITH EACH NEW VERSION SWAPPED (Codex on e6498d04): never an older answer over a newer page
var CSEQ=0;
function catalogue(){var n=++CSEQ;fetch("/api/strategies",{headers:{"X-OI-Decide":"1"}}).then(function(r){return r.ok?r.json():null;}).then(function(j){
 if(!j||!j.library||n!==CSEQ)return;CAT=j.library;CACC=j.account||null;EXTRA=j.rows||"";
 if(mine())place(document);correct(document,false);apply();}).catch(function(){});}
catalogue();
})();</script>"""

CSS = """<style>
.page:has(.spg){max-width:none}@media(min-width:900px){.page:has(.spg){padding:0 24px}.spg{max-width:none;margin:0}}
.spg .stop{display:flex;align-items:center;gap:16px;flex-wrap:wrap;padding-top:14px}.spg .stop h1{margin:0;font-size:var(--oi-fs-xl);font-weight:600}
.spg .snew{margin-left:auto;min-height:36px}.btn.pri{background:var(--oi-text);border-color:var(--oi-text);color:#0A0A0B;font-weight:600}
.slib{margin-top:16px;border:1px solid var(--oi-line);border-radius:14px;overflow:hidden;background:var(--oi-panel)}
.slh,.slr{display:grid;grid-template-columns:minmax(190px,1.2fr) minmax(190px,1.2fr) minmax(190px,1.3fr) minmax(180px,1fr) 72px 128px;
 gap:16px;align-items:center;padding:12px 16px}
.slh{font-size:var(--oi-fs-sm);color:var(--oi-sub);padding-top:10px;padding-bottom:10px}
.slr{border-top:1px solid var(--oi-line);cursor:pointer}.slr:hover{background:var(--oi-raise)}.slr[hidden]{display:none}
.sln a{color:var(--oi-text);font-weight:600;text-decoration:none}.slr small{display:flex;align-items:center;gap:6px;margin-top:3px;
 color:var(--oi-sub);font-size:var(--oi-fs-sm)}.slr .pill{margin:0}
.slc,.slt{min-width:0}.slc small{display:block}.slp{color:var(--oi-sub)}.slf{display:flex;justify-content:flex-end}
.slr.old .sln a{color:var(--oi-sub);font-weight:500}
.pbin{display:block;margin-top:3px;font-style:normal;font-size:var(--oi-fs-sm);color:var(--oi-amber);white-space:nowrap}.nw{white-space:nowrap}
.fbtn.sm{min-height:34px;padding:0 14px;font-size:var(--oi-fs-sm)}.slnone{padding:18px 16px;color:var(--oi-sub)}
.spg .sltg{margin:14px 0 0}.sltg .gch{cursor:pointer;padding-right:12px}
.slh-l,.sli{text-align:right}.sli a{color:var(--oi-text);text-decoration:none;font-variant-numeric:tabular-nums}.sli a span{display:none}
.sli em{font-style:normal;color:var(--oi-sub)}.slp small{display:block;margin-top:3px}
@media(max-width:899px){.slh{display:none}.slib{border:0;background:none;display:grid;gap:10px}
 .slr{grid-template-columns:minmax(0,1fr) auto;gap:6px 12px;padding:14px 16px;border:1px solid var(--oi-line);border-radius:14px;background:var(--oi-panel)}
 .slr .sln{grid-column:1}.slr .slf{grid-column:2;grid-row:1}.slr .slc,.slr .slt{grid-column:1/-1;color:var(--oi-soft);font-size:var(--oi-fs-sm)}
 .slr .slc small{display:inline;color:var(--oi-sub)}.slr .slc small:not(:empty)::before{content:" · "}
 .slr .slp{grid-column:1/-1;color:var(--oi-soft);font-size:var(--oi-fs-sm)}.slr .slp small{display:inline;margin:0}
 .slr .slp small::before{content:" · "}
 .slr .sli{grid-column:1/-1;text-align:left;font-size:var(--oi-fs-sm)}.slr .sli a span{display:inline}.slr .sli:has(em){display:none}
 .spg{padding:0 16px 24px}.spg .stop{gap:12px}
 .spg .snew{min-height:36px;padding:0 12px}}
</style>"""
