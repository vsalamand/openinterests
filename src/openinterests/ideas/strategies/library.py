"""STRATEGIES, THE LIBRARY (framing 61 §4, mockups S1–S2; Vincent, 2026-11-13, simplified 2026-11-18 on UX-B2: « juste le
titre, la direction, le time frame, le bouton follow »): the published strategies in a list — each its name, its side
and unit, « by 0x12ab…9f3c » when another account's, leading to that address's public profile, and Follow; « New
strategy »; the toggles « Followed n », « Mine », « Archived » (Strategies › Ideas mandate §4: « Followed » replaces
Portfolio's Playbook, whose address sends here). Followed (« Followed », notified) and published (here) never mixed;
no execution authorisation for a simple strategy (each order confirmed by the user).

A renderer: it reads the store, never an order or a position; the follow buttons post to the editor
(`/api/strategies/<id>/follow`), and the page corrects its rows from the editor's states (`/api/strategies`) since it is
written once a minute."""
from __future__ import annotations

import re
from decimal import Decimal as D
from html import escape as h

from openinterests.ideas.strategies import store

UNIT = {"4h": "4H", "Daily": "Daily"}
#: LIBRARY'S ADDRESS (mandate §2), and the Playbook's former one's destination: Library filtered on Followed (§4)
HREF = "watchlist/library/"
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
    from openinterests.account import files as account_files
    from openinterests.app import idea_list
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
    from openinterests.ideas import trade_ideas as ideas
    from openinterests.orders import manual
    #: EVER PRODUCED AN IDEA, A DURABLE HISTORY (lot 4 review; Delete said without ambiguity, 2026-11-21): the ideas'
    #: book keeps 30 days only — its first idea is kept for good (`ideas.ever_produced`), never its time in service: every
    #: new strategy is in service from its Save (decision 7)
    return {"ideas": sum(1 for i in ideas.load(root)["ideas"].values() if i.get("strategy") == ident),
            "trades": sum(1 for m in manual.read(root) if (m.get("idea") or {}).get("strategy") == ident),
            "produced": None if (ever := ideas.ever_produced(root)) is None else ident in ever}


def side_pill(d: dict) -> str:
    long = d["result"]["composition"]["direction"] == "long"
    return f'<span class="pill side{"" if long else " short"}">{"Long" if long else "Short"}</span>'


def unit_of(d: dict) -> str:
    return UNIT[d["result"]["composition"]["configuration"]["timeframe"]]


def follow_button(ident: str, on: bool, *, small: bool = False) -> str:
    return (f'<button type="button" class="btn fbtn{" sm" if small else ""}{"" if on else " pri"}" data-follow="{h(ident)}" '
            f'aria-pressed="{"true" if on else "false"}">{"✓ Following" if on else "Follow"}</button>')


#: AN ADDRESS'S PUBLIC PROFILE (UX-B1 mockup 13; mandate §1 bis point 2): `watchlist/by/<address>/`, the address in full
PROFILE = "watchlist/by/{}/"
ADDRESS = re.compile(r"0x[0-9a-f]{40}")


def address_of(text) -> "str | None":
    """An address as a profile's page names it — lower-cased —, None for anything else."""
    got = str(text or "").lower()
    return got if ADDRESS.fullmatch(got) else None


def by_link(root, ident) -> str:
    """WHOSE IT IS, WHEN ANOTHER ACCOUNT'S (UX-B1 mockups 14 and 16; Vincent, 2026-11-17: « le wallet identifie
    l'auteur »; 2026-11-18: « quitte à le mettre cliquable pour qu'on puisse aller voir son portfolio et follow »):
    « by 0x12ab…9f3c », leading to that address's public profile — none for the operator's catalogue, none for the
    reader's own (a common page cannot know whose: « by » hidden until the reader's part says which rows are its own,
    or the editor says a visitor — `JS`, `CSS`; Codex adversarial review of e4d02942: never shown on a failed part)."""
    from openinterests.account import profile
    who = store.owner(root, ident)
    if who == store.USER or store.owns(root, ident) or address_of(who) is None:
        return ""
    return f'<a href="{h(PROFILE.format(who))}">by {h(profile.short_address(who))}</a>'


def row(root, s: dict, d: dict, on: bool, *, by: bool = True) -> str:
    """ONE STRATEGY (Vincent, 2026-11-18): its name, its side and unit, « by » when another account's, Follow — nothing
    else; `by` False on its author's own profile, which names the author once."""
    ident = s["id"]
    author = by_link(root, ident) if by else ""
    #: WHAT THE TOGGLES READ (§4): followed, and the user's own (« Mine »)
    return (f'<div class="slr" data-sid="{h(ident)}" data-followed="{int(on)}" data-mine="{int(store.owns(root, ident))}" '
            f'data-href="watchlist/{h(ident)}/"><span class="sln"><a href="watchlist/{h(ident)}/">{h(s["name"])}</a>'
            f'<small>{side_pill(d)} {h(unit_of(d))}' + (f'<span class="slby"> · {author}</span>' if author else "")
            + f'</small></span><span class="slf">{follow_button(ident, on, small=True)}</span></div>')


def former(root) -> str:
    """THE STRATEGIES OF BEFORE (paused in the journey since 2026-11-03), after the library's, greyed: their former
    Builder still reached — as the Playbook listed them until lot 4 —, never followed, never a simple strategy's page;
    no state said (Vincent, 2026-11-18: no service note on a strategy's row)."""
    return "".join(_former_row(s) for s in sorted(store.strategies(root), key=lambda x: x["name"].casefold())
                   if "archived_at" not in s and not store.simple(root, s["id"]) and _latest(root, s["id"]) is not None)


def _former_row(s: dict) -> str:
    return (f'<div class="slr old" data-sid="{h(s["id"])}" data-href="watchlist/{h(s["id"])}/edit/">'
            f'<span class="sln"><a href="watchlist/{h(s["id"])}/edit/">{h(s["name"])}</a>'
            '<small>Former strategy</small></span><span class="slf"></span></div>')


def own_rows(root) -> dict:
    """THE OWNER'S STRATEGIES NEVER SAVED, AND ITS ARCHIVED ONES (plan A3, lot 2; amendment 3.3: a draft, an archived
    strategy, are their owner's alone; plan A6, lot 5): not in the library everybody reads; given to their owner by the
    editor (`/api/strategies`, `rows`) and put in their place by the page — `{"library": …, "archived": …}`: a simple
    one's row from its draft or its latest version (archived ones in their list: Codex on 68a5b9aa), a former one's
    greyed row. None for any other account."""
    out = {"library": "", "archived": ""}
    on = store.following(root)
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
            out["library"] += _former_row(s)
    return out


def page(root, now_ms: "int | None" = None) -> str:
    """THE LIBRARY (S1; mandate §2, §4) at `/watchlist/library/`: « Watchlist », « Ideas · Library » beside it,
    « New strategy », the toggles « Followed n », « Mine », « Archived » — off at first, the address's (`?followed=1`,
    `?mine=1`, `?archived=1`) applied by the page; the list — both written, « Archived » shows the second."""
    from openinterests.account.files import nobody
    on, lib = store.following(root), published(root)
    #: NOBODY'S PAGE (plan A3, lot 2): its toggles and tables blurred and inert until the account's part is in place
    wait = ' oi-part" inert="' if nobody() else ""

    def table(items, which):
        rows = "".join(row(root, s, d, s["id"] in on) for s, d in items) + (former(root) if which == "library" else "")
        empty = "No strategy" if which == "library" else "No strategy archived"
        return (f'<div class="slib{wait}" data-list="{which}"{" hidden" if which == "archived" else ""}>{rows}'
                f'<div class="slnone" data-none="{empty}"{" hidden" if items else ""}>{empty}</div></div>')
    from .ideas_page import selector
    #: « IDEAS · LIBRARY » BESIDE THE TITLE (§2); THE TOGGLES (§4) in Ideas' filters' bar, its chips: one design for both
    chip = '<button type="button" class="gch" data-lf="{}" aria-pressed="false">{}</button>'
    return ('<div class="spg"><div class="stop"><h1>Watchlist</h1>' + selector("Library")
            + '<a class="btn pri snew" href="watchlist/new/">+ New strategy</a></div>'
            f'<div class="ibar sltg{wait}" role="group" aria-label="Strategies">'
            + chip.format("followed", f"Followed <em data-lfn>{sum(1 for s, _ in lib if s['id'] in on)}</em>")
            + chip.format("mine", "Mine") + chip.format("archived", "Archived") + "</div>"
            #: AN ARCHIVED STRATEGY IS ITS OWNER'S ALONE (amendment 3.3; plan A6, lot 5): never in the page everybody
            #: reads — there its owner's archived rows come with its part (`own_rows`)
            + table(lib, "library") + table([(s, d) for s, d in published(root, archived=True)
                                             if store.owns(root, s["id"])], "archived") + "</div>" + JS)


def profile(root, address: str) -> str:
    """AN ADDRESS'S PUBLIC PROFILE (UX-B1 mockup 13, kept by Vincent on 2026-11-17, mandate §1 bis point 2; « by » leads
    here, Vincent 2026-11-18): read only, for any account and a visitor — the address, « Copy », its saved strategies not
    archived (`published_by`) as Library's rows, Follow on each. EVERYBODY'S BYTES (plan A6, lot 10): rendered for nobody
    — no value of its owner's account, neither trades, size nor follow state —, the reader's follows put in place by the
    reader's own part (plan A3), « Connect to follow » for a visitor (`JS`). An address that saved nothing reads
    « No strategy », as one that never was."""
    from openinterests.account import profile as mb_profile
    from openinterests.account.files import nobody
    wait = ' oi-part" inert="' if nobody() else ""
    items = published_by(root, address)
    rows = "".join(row(root, s, d, False, by=False) for s, d in items)
    return (f'<div class="spg sprof"><div class="stop"><h1 title="{h(address)}">{h(mb_profile.short_address(address))}'
            f'</h1><button type="button" class="btn sm scopy" data-copy="{h(address)}">Copy</button></div>'
            '<h2 class="sprh">Published strategies</h2>'
            f'<div class="slib{wait}" data-list="profile">{rows}'
            f'<div class="slnone" data-none="No strategy"{" hidden" if items else ""}>No strategy</div></div></div>' + JS)


def size_words(root) -> str:
    """THE SIZE AN IDEA'S TRADE TAKES TODAY (mockup S2, « Profile · $9.65 »): the Profile's max loss per trade, in
    dollars — the only size rule built (`profile.manual_budget`'s cap); unset, « Your risk settings »."""
    from openinterests.account import files as account_files, profile
    #: FOR NOBODY (the minute's render, `playbook.files`): no Profile is asked, none is anybody's
    if account_files.nobody():
        return "Your risk settings"
    r, p = profile.read_risk(root), profile.read_profile(root)
    if r is None or (r["mode"] != "usd" and p is None):
        return "Your risk settings"
    return f"Profile · {profile.money(profile.max_usd(r, p['allocated_usd'] if p else 0).quantize(D('0.01')))}"


#: FOLLOW / UNFOLLOW IN PLACE, THE TOGGLES (§4: « Followed n », « Mine », « Archived », the address saying them — the
#: Playbook's former address lands on `?followed=1`), and the rows corrected from the editor's states; a visitor's
#: Follow reads « Connect to follow » and opens the Connect window (UX-B1 mockup 13); a profile's « Copy »
JS = r"""<script>(function(){if(window.__slib)return;window.__slib=1;
var VIS=0,F={followed:0,mine:0,archived:0},Q=new URLSearchParams(location.search),each=function(q,f){Array.prototype.forEach.call(document.querySelectorAll(q),f);};
function post(id,verb){return fetch("/api/strategies/"+id+"/"+verb,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:"{}"})
 .then(function(r){if(r.status===401)throw {connect:1};return r.json().then(function(j){if(r.status!==200)throw j.say||"Not changed";return j;});});}
function paint(b,on){on=on&&!VIS;b.setAttribute("aria-pressed",on?"true":"false");b.classList.toggle("pri",!on);
 b.textContent=VIS?"Connect to follow":on?"✓ Following":"Follow";var r=b.closest(".slr");if(r)r.dataset.followed=on?"1":"0";}
//: NO SESSION, A VISITOR (the editor's 401): each Follow says « Connect to follow », and opens the Connect window
//: — and owns nothing: « by » on every other account's row
function visitor(root){if(!VIS)return;[].forEach.call(root.querySelectorAll("[data-follow]"),function(b){paint(b,false);});
 [].forEach.call(root.querySelectorAll(".slr[data-sid]"),function(r){r.dataset.by="1";});}
function connect(){if(window.oiWalletLoad)window.oiWalletLoad(function(){window.oiWallet.open();});}
function apply(){each("[data-lf]",function(c){var on=!!F[c.dataset.lf];c.setAttribute("aria-pressed",on?"true":"false");c.classList.toggle("on",on);});
 each('.slib[data-list="library"],.slib[data-list="archived"],.slib[data-list="profile"]',function(l){l.hidden=(l.dataset.list==="archived")!==!!F.archived;
  var n=0;Array.prototype.forEach.call(l.querySelectorAll(".slr"),function(r){var old=r.classList.contains("old");
   r.hidden=r.hasAttribute("data-gone")||(F.followed&&(old||r.dataset.followed!=="1"))||(F.mine&&(old||r.dataset.mine!=="1"));if(!r.hidden)n++;});
  var e=l.querySelector(".slnone");if(e){e.hidden=n>0;e.textContent=F.followed?"No strategy followed":e.dataset.none;}});
 var k=0;each('.slib[data-list="library"] .slr[data-followed="1"]:not([data-gone])',function(){k++;});each("[data-lfn]",function(x){x.textContent=k;});}
function address(){var q=["followed","mine","archived"].filter(function(k){return F[k];}).map(function(k){return k+"=1";}).join("&");
 history.replaceState(null,"",location.pathname+(q?"?"+q:""));}
document.addEventListener("click",function(e){if(!e.target.closest)return;
 //: « + NEW STRATEGY » FOR A VISITOR (the whole-product review of 2026-11-21: its page answered 404 and bounced back to
 //: Library): the Connect window, as « Connect to follow »
 if(VIS&&e.target.closest(".snew")){e.preventDefault();return connect();}
 var b=e.target.closest("[data-follow]");
 if(b){e.preventDefault();e.stopPropagation();if(b.disabled)return;if(VIS)return connect();var on=b.getAttribute("aria-pressed")==="true";b.disabled=true;
  post(b.dataset.follow,on?"unfollow":"follow").then(function(j){b.disabled=false;paint(b,!!j.followed);apply();})
  .catch(function(m){b.disabled=false;if(m&&m.connect){VIS=1;visitor(document);return connect();}
   if(window.oiUI&&oiUI.toast)oiUI.toast(false,typeof m==="string"?m:"The strategy editor is not running","");});return;}
 var y=e.target.closest("[data-copy]");if(y){var t=y.dataset.copy,ok=function(){if(window.oiUI&&oiUI.toast)oiUI.toast(true,"Copied","");};
  if(navigator.clipboard)navigator.clipboard.writeText(t).then(ok,function(){});return;}
 var c=e.target.closest("[data-lf]");if(c){F[c.dataset.lf]=F[c.dataset.lf]?0:1;apply();address();return;}
 var r=e.target.closest(".slr[data-href]");if(r&&!e.target.closest("a"))location.href="/"+r.dataset.href;},true);
Object.keys(F).forEach(function(k){F[k]=Q.get(k)==="1"?1:0;});if(location.hash==="#archived")F.archived=1;apply();
//: THE ACCOUNT'S PART PUT IN PLACE (plan A3, lot 2, `ui.LIVE_JS`): its follows and its own strategies on the rows — the
//: page's content written anew (new rows: nothing moves), its count and toggles applied
function own(p,root){var f=(p.strategies||{}).followed||[],m=(p.strategies||{}).mine||[];
 Array.prototype.forEach.call(root.querySelectorAll(".slr[data-sid]:not(.old)"),function(r){var id=r.dataset.sid,b=r.querySelector("[data-follow]");
  r.dataset.mine=m.indexOf(id)>=0?"1":"0";r.dataset.by=m.indexOf(id)>=0?"0":"1";if(b)paint(b,f.indexOf(id)>=0);else r.dataset.followed=f.indexOf(id)>=0?"1":"0";});}
var SPG=document.querySelector(".spg"),SRC=SPG?SPG.innerHTML:"",EXTRA="",CAT=null,ACC=null,CACC=null,LAST=null;
//: THE OWNER'S STRATEGIES NEVER SAVED (`library.own_rows`, from the editor): each in its place by its name, simple first
function place(root){if(!EXTRA)return;["library","archived"].forEach(function(name){var L=root.querySelector('.slib[data-list="'+name+'"]');
 if(!L||!EXTRA[name])return;var t=document.createElement("div");t.innerHTML=EXTRA[name];
 [].slice.call(t.children).forEach(function(r){if(L.querySelector('.slr[data-sid="'+r.dataset.sid+'"]'))return;var old=r.classList.contains("old"),
  n=r.querySelector(".sln a").textContent.toLowerCase(),b=[].filter.call(L.querySelectorAll(".slr"),function(x){var o=x.classList.contains("old");
   return o&&!old||o===old&&x.querySelector(".sln a").textContent.toLowerCase()>n;})[0];L.insertBefore(r,b||L.querySelector(".slnone"));});
 var e=L.querySelector(".slnone");if(e)e.hidden=true;});}
//: A VISITOR ONLY ON A 401 (`ui.oiVisitor`'s mark): a part that did not answer within 3 s is no visitor
window.oiOwnPart={fill:function(p){LAST=p;ACC=p&&p.account||null;VIS=p?0:document.documentElement.classList.contains("oi-visitor")?1:VIS;if(SPG){var n=document.createElement("div");n.innerHTML=SRC;
 if(mine())place(n);if(p)own(p,n);correct(n,false);visitor(n);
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
function catalogue(){var n=++CSEQ;fetch("/api/strategies",{headers:{"X-OI-Decide":"1"}}).then(function(r){
 if(r.status===401&&n===CSEQ&&!LAST){VIS=1;visitor(document);}return r.ok?r.json():null;}).then(function(j){
 if(!j||!j.library||n!==CSEQ)return;CAT=j.library;CACC=j.account||null;EXTRA=j.rows||"";
 if(mine())place(document);correct(document,false);apply();}).catch(function(){});}
catalogue();
})();</script>"""

CSS = """<style>
.page:has(.spg){max-width:none}@media(min-width:900px){.page:has(.spg){padding:0 24px}.spg{max-width:none;margin:0}}
.spg .stop{display:flex;align-items:center;gap:16px;flex-wrap:wrap;padding-top:14px}.spg .stop h1{margin:0;font-size:var(--oi-fs-xl);font-weight:600}
.spg .snew{margin-left:auto;min-height:36px}.btn.pri{background:var(--oi-text);border-color:var(--oi-text);color:var(--oi-bg);font-weight:600}
.slib{margin-top:16px;border:1px solid var(--oi-line);border-radius:14px;overflow:hidden;background:var(--oi-panel)}
.slr{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:16px;align-items:center;padding:12px 16px}
.slr{border-top:1px solid var(--oi-line);cursor:pointer}.slib>.slr:first-child{border-top:0}.slr:hover{background:var(--oi-raise)}
.slr[hidden]{display:none}
.sln{min-width:0}.sln a{color:var(--oi-text);font-weight:600;text-decoration:none}.slr small{display:flex;align-items:center;gap:6px;
 margin-top:3px;color:var(--oi-sub);font-size:var(--oi-fs-sm)}.slr .pill{margin:0}
.slr .slby a{color:var(--oi-sub);font-weight:400;text-decoration:none}.slr .slby a:hover{color:var(--oi-text)}
.slby{display:none}.slr[data-by="1"] .slby{display:inline}
.slf{display:flex;justify-content:flex-end}.slr.old .sln a{color:var(--oi-sub);font-weight:500}
.fbtn.sm{min-height:34px;padding:0 14px;font-size:var(--oi-fs-sm)}.slnone{padding:18px 16px;color:var(--oi-sub)}
.spg .sltg{margin:14px 0 0}.sltg .gch{cursor:pointer;padding-right:12px}
.sprof .stop{gap:10px}.sprof .scopy{min-height:32px;padding:0 10px;font-size:var(--oi-fs-sm)}
.sprof .sprh{margin:22px 0 0;font-size:var(--oi-fs-md);font-weight:600}
@media(max-width:899px){.slib{border:0;background:none;display:grid;gap:10px}
 .slr{gap:6px 12px;padding:14px 16px;border:1px solid var(--oi-line);border-radius:14px;background:var(--oi-panel)}
 .slib>.slr:first-child{border-top:1px solid var(--oi-line)}
 .spg{padding:0 16px 24px}.spg .stop{gap:12px}
 .spg .snew{min-height:36px;padding:0 12px}}
</style>"""
