"""THE IDEAS ON AN ASSET'S LEFT (`docs/machine/STRATEGIES-IDEAS-MANDATE.md` rev. 1, §5.1, lot C): opened from Strategies ›
Ideas (`?from=ideas`), the asset shows from 1 180 px, in place of a Markets column, the one list of live ideas in Ideas'
order (§3.4) — a row the market and its price, Long or Short, the strategy's name, the signal's age; the open idea
marked; the whole row opens the asset on its idea, the list kept. Under the user's filters, the Ideas page's own: the
address's first, else the device's last choice (`oi.ideas`), else every idea. A market the order's network does not
trade is counted at the foot, as Ideas does.

A renderer: it reads the ideas, the capture's table and the follows it is given; it writes nothing, orders nothing. The
follows are read as the store writes them (`strategies/following.json`): nothing here imports the strategies package
(`tests/test_strategies_guard.py`)."""
from __future__ import annotations

import json
from pathlib import Path

from openinterests.research.momentum_breakout import columns
from openinterests.app import ui
from openinterests.account.files import mine

h = ui.h
H4 = 4 * 3_600_000
#: THE STORE'S LIST OF THE STRATEGIES FOLLOWED (`strategies.store.FOLLOWING`), read as a file
FOLLOWING_FILE = ("strategies", "following.json")      # under the account's folder (`account_files`)


def followed(root) -> "list | None":
    """THE STRATEGIES THE USER FOLLOWS, as `store.following` reads them once a choice is written; None before — every
    strategy in service is followed then — or unread: no filter, never « none followed »."""
    try:
        return sorted(set(json.loads(mine(root).joinpath(*FOLLOWING_FILE).read_text())["following"]) & allowed(root))
    except (OSError, ValueError, TypeError, KeyError):
        return None


# -- THE STORE'S ACCOUNT READINGS, READ AS FILES, ONE SOURCE (plan A3, lot 1): the store (`strategies.store`) answers by
# -- these, and the account's part of a common page (`pages.account_part`) reads them without importing the package
#: THE OWNER OF A STRATEGY IS ALWAYS A USER (`store.USER`): `"user"` — or none, one written before the field — is the
#: operator's (plan A6, lot 1); any other account's strategy names its address, lower-cased
USER = "user"


def identities(root) -> list:
    """Every strategy's identity in the store (`<root>/strategies/<id>/strategy.json`), by id."""
    base = Path(root) / FOLLOWING_FILE[0]
    return [json.loads(p.read_text()) for p in sorted(base.glob("*/strategy.json"))] if base.exists() else []


def owner_of(identity: dict) -> str:
    """`USER` for the operator's, else the owning account's address, lower-cased."""
    got = identity.get("owner") or USER
    return got if got == USER else str(got).lower()


def owner_asks(root) -> bool:
    """THE ACCOUNT ASKING IS THE OPERATOR (plan A6, lot 1; `account_files.operator`): in « single » mode, always — the
    configured account's, as today; in « session » mode, only the account `operator.json` names. Nobody asking — a
    visitor, the common pages' pass (plan A3, lot 2) — is no one's, in « single » mode too."""
    from openinterests.account import request
    from openinterests.account import files as account_files
    if account_files.nobody():
        return False
    if request.mode() == request.SINGLE:
        return True
    who = account_files.asking(root)
    try:
        operator = account_files.operator(root)
    except ValueError:                                  # a misconfiguration: nobody is the operator
        return False
    return isinstance(who, str) and operator is not None and who.lower() == operator


def owns(root, identity: dict) -> bool:
    """THE ACCOUNT ASKING OWNS THIS STRATEGY (plan A6, lot 1): the operator its `"user"` ones, any other account those
    naming its address — nobody asking, none."""
    got = owner_of(identity)
    if got == USER:
        return owner_asks(root)
    from openinterests.account import files as account_files
    if account_files.nobody():
        return False
    who = account_files.asking(root)
    return isinstance(who, str) and who.lower() == got


def maker(root) -> "str | None":
    """WHAT A STRATEGY THE ACCOUNT ASKING CREATES NAMES AS ITS OWNER: `USER` for the operator, else its address; None
    when nobody asks — nothing is created then."""
    if owner_asks(root):
        return USER
    from openinterests.account import files as account_files
    who = None if account_files.nobody() else account_files.asking(root)
    return who.lower() if isinstance(who, str) and who else None


def following(root) -> set:
    """THE STRATEGIES THE ACCOUNT FOLLOWS: its choice once written; before it, for the store's account, those in service
    then — the Playbook's « Active » of before, whose ideas were notified —, so that nothing changes unasked; for any
    other account none (security review of 5fb6f0ce: the register says what the trader put in service)."""
    from openinterests.account import files as account_files
    if account_files.nobody():                          # nobody asking follows nothing (plan A3, lot 2)
        return set()
    p = mine(root).joinpath(*FOLLOWING_FILE)
    if not p.exists():
        from openinterests.research import activations
        return set(activations.observed(root)) if owner_asks(root) else set()
    #: WHAT IT MAY FOLLOW ONLY (plan A4, lot 1): one followed, then archived or deleted by its owner, is followed no more
    return set(json.loads(p.read_text())["following"]) & allowed(root)


def public(root) -> set:
    """EVERY SAVED STRATEGY IS PUBLIC (beta Mainnet mandate, §1 ter point 1; plan A4, lot 1): every owner's, saved once
    and not archived — Library lists the simple ones (`strategies.library.published`, read for nobody). A draft, and a
    strategy never saved, are their owner's alone."""
    base = Path(root) / FOLLOWING_FILE[0]
    return {s["id"] for s in identities(root) if "archived_at" not in s and any((base / s["id"]).glob("v[0-9]*.json"))}


def allowed(root) -> set:
    """WHAT THE ACCOUNT ASKING MAY FOLLOW, AND IS TOLD IT FOLLOWS (plan A4, lot 1): the public strategies and its own;
    any other id — never saved, another's archived, none — is answered as a strategy that does not exist."""
    return public(root) | set(owned(root))


def owned(root) -> list:
    """THE STORE'S STRATEGIES THE ACCOUNT ASKING OWNS (`owns`)."""
    return sorted(s["id"] for s in identities(root) if owns(root, s))


def order(ideas, table: dict) -> list:
    """IDEAS' ORDER (§3.4): the newest close first; at equal close the highest 24h volume, then the market's name, then
    the strategy's — never what moves with the price."""
    def volume(coin):
        v = (table.get(coin) or {}).get("volume")
        return -1 if v is None else v
    return sorted(ideas or (), key=lambda i: (-int(i["close_ms"]), -volume(i["coin"]), i["coin"].casefold(), i["name"]))


def href(idea: dict) -> str:
    """The asset on this idea, opened from Ideas: its list on the left — Ideas' rows and this list's, one address."""
    return f"{ui.asset_href(idea['coin'])}?idea={idea['id']}&from=ideas"


def _row(idea: dict, f: "dict | None", *, state: str, here: bool) -> str:
    long = idea["direction"] == "long"
    mark = (f or {}).get("mark")
    px = (f'<div class="sub cp" data-px>{h(ui.price_text(mark))}</div>' if mark is not None
          else ui.skeleton("div", cls="sub cp", attrs=" data-px"))
    return (f'<a class="row cr irow{" here" if here else ""}" href="{h(href(idea))}" data-net="main" '
            f'data-coin="{h(idea["coin"])}" data-idea="{h(idea["id"])}" data-s="{h(idea["strategy"])}" '
            f'data-d="{h(idea["direction"])}">{ui.logo(idea["coin"])}<div class="mid"><div class="name">{ui.name(idea["coin"])}{columns.tag(state)}</div>'
            f'{px}</div><div class="end"><div class="px cv {"pos" if long else "neg"}">{"Long" if long else "Short"}</div>'
            f'<div class="sub lv">{ui.ago(idea["close_ms"])}</div></div>'
            f'<div class="ist">{h(idea["name"])}</div></a>')


def pane(live, table: dict, **k) -> str:
    """THE LEFT PANE (§5.1), the list and its script: written unfiltered, the script applies the filters at once."""
    return section(live, table, **k) + f"<script>{SCRIPT}</script>"


def section(live, table: dict, *, strategies, states: dict, untraded=frozenset(), opened: "str | None" = None,
            follows: "list | None" = None, now_ms: int) -> str:
    """THE LIST (§5.1): « Ideas », the filters said under it, the rows; « No ideas » and the next close when none is live,
    « No ideas match » when the filters leave none; the ideas the order's network does not trade at the foot. Its
    `data-sig`, what it lists — its ideas, the one open, those not traded —: the page's minute redraws it only when
    that changes (`asset_page.SCRIPT`)."""
    listed = order([i for i in live or () if i["coin"] not in untraded], table)
    off = [[i["strategy"], i["direction"]] for i in live or () if i["coin"] in untraded]
    rows = "".join(_row(i, table.get(i["coin"]), state=states.get(i["coin"], ""), here=i["id"] == opened) for i in listed)
    nxt = (int(now_ms) // H4 + 1) * H4
    data = {"strategies": [{"id": s["id"], "name": s["name"], "d": (s.get("sub") or "").split(" · ")[0].strip().lower()}
                           for s in strategies or ()], "followed": follows,
            "off": off}
    blob = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    #: AND THE FOLLOWS ITS FILTERS READ: a change of them alone redraws it, its filters applied again
    sig = ("|".join(i["id"] for i in listed) + f"/{opened or ''}/{len(off)}"
           + ("/f:*" if follows is None else "/f:" + ",".join(sorted(follows))))
    #: ITS PRICES ARE MAINNET'S, NAMED ON TESTNET WHEN IT LISTS ANY (Vincent, 2026-11-14), beside the page's Testnet chart and ticket
    from . import network
    net = '<span class="grow"></span><span class="cnet">Mainnet prices</span>' if listed and network.two_networks() else ""
    return (f'<section class="rd ilist" id="oilist" data-sig="{h(sig)}"><div class="chd"><span class="ctitle"><span class="ctn">Ideas</span>'
            f'</span>{net}</div><div class="cdsc" data-said>Followed</div>'
            f'<div class="irows">{rows}</div>'
            f'<div class="cempty" data-empty="none"{"" if not listed else " hidden"}><b>No ideas</b>'
            f'<span class="sub">Next close {ui.at(nxt)}</span></div>'
            '<div class="cempty" data-empty="match" hidden><b>No ideas match</b>'
            '<button type="button" class="btn" data-iclear>Clear filters</button></div>'
            f'<div class="rfoot" data-off{"" if off else " hidden"}><span data-n>{len(off)}</span> not traded on Testnet</div>'
            f'<script type="application/json" class="oild">{blob}</script></section>')


#: THE USER'S FILTERS, THE IDEAS PAGE'S (§3.4): each side its column's, `long=a,b`, `short=c` — `strategy=a` both — in
#: the address first, else the device's last choice (`oi.ideas`), else the strategies followed (Vincent, 2026-11-15); a strategy no longer in service is no choice. The address's filters carried
#: by every row, so that the next asset keeps them
SCRIPT = r"""window.oiIdeaList=function(){var R=document.getElementById("oilist");if(!R)return;
var D;try{D=JSON.parse(R.querySelector(".oild").textContent);}catch(e){return;}
function ids_(v){return (v||"").split(",").filter(Boolean);}
function sd(id){var s=D.strategies.filter(function(x){return x.id===id;})[0];return s?s.d:"";}
function fromUrl(){var q=new URLSearchParams(location.search);if(!q.has("long")&&!q.has("short")&&!q.has("strategy"))return null;
  var b=ids_(q.get("strategy")),of=function(d){return b.filter(function(x){return sd(x)===d;});};
  return {url:true,long:q.has("long")?ids_(q.get("long")):of("long"),short:q.has("short")?ids_(q.get("short")):of("short")};}
//: THE DEVICE'S, AMONG THOSE FOLLOWED ONLY: an Unfollow is never undone by a choice kept; the former single choice is none
function kept(){try{var k=JSON.parse(localStorage.getItem("oi.ideas")||"null");if(k&&typeof k==="object"&&(Array.isArray(k.long)||Array.isArray(k.short))){
  var f=function(a){return (Array.isArray(a)?a:[]).filter(function(x){return D.followed===null||D.followed.indexOf(x)>=0;});};
  return {long:f(k.long),short:f(k.short)};}}catch(e){}return null;}
var F=fromUrl()||kept()||{long:[],short:[]},ids=D.strategies.map(function(s){return s.id;});
["long","short"].forEach(function(d){F[d]=F[d].filter(function(x){return ids.indexOf(x)>=0;});});
//: EACH SIDE ITS COLUMN'S CHOICE; NONE CHOSEN, THE STRATEGIES FOLLOWED — every one in service before any choice
//: (`followed` None)
function on(d){return ids.filter(function(x){return F[d].length?F[d].indexOf(x)>=0:(D.followed===null||D.followed.indexOf(x)>=0);});}
var n=0,rows=R.querySelectorAll(".irow"),chosen=F.long.length||F.short.length;
[].forEach.call(rows,function(r){r.hidden=on(r.dataset.d).indexOf(r.dataset.s)<0;if(!r.hidden)n++;
  var u=new URL(r.href);["followed","strategy","long","short"].forEach(function(k){u.searchParams.delete(k);});
  if(F.url)["long","short"].forEach(function(d){if(F[d].length)u.searchParams.set(d,F[d].join(","));});
  r.href=u.pathname+u.search;});
//: NONE SHOWN: « No ideas match » for a choice; the follows alone, « No ideas » (Codex on fef4c809), never an empty pane
var match=!!(chosen&&rows.length&&!n);R.querySelector('[data-empty="match"]').hidden=!match;
R.querySelector('[data-empty="none"]').hidden=n>0||match;
var off=D.off.filter(function(o){return on(o[1]).indexOf(o[0])>=0;}).length,ft=R.querySelector("[data-off]");
ft.hidden=!off;ft.querySelector("[data-n]").textContent=off;
var pick=D.strategies.filter(function(s){return F.long.indexOf(s.id)>=0||F.short.indexOf(s.id)>=0;});
R.querySelector("[data-said]").textContent=!pick.length?"Followed":pick.length===1?pick[0].name:pick.length+" strategies";};window.oiIdeaList();
//: « CLEAR FILTERS », IDEAS' OWN (§3.6): no filter in the address nor on the device, every idea listed again
if(!window.__oiIL){window.__oiIL=1;document.addEventListener("click",function(e){if(!e.target.closest||!e.target.closest("[data-iclear]"))return;
  try{localStorage.setItem("oi.ideas",JSON.stringify({long:[],short:[]}));}catch(x){}
  var u=new URL(location.href);["followed","strategy","long","short"].forEach(function(k){u.searchParams.delete(k);});
  try{history.replaceState(null,"",u.pathname+u.search);}catch(x){}window.oiIdeaList();});}"""

CSS = """
.lp .ilist .chd .ctitle{cursor:default}.lp .ilist .chd .cnet{color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.lp .irow{flex-wrap:wrap;row-gap:2px}.lp .irow[hidden]{display:none}
.lp .irow .ist{flex-basis:100%;padding-left:40px;font-size:var(--oi-fs-sm);color:var(--oi-sub);white-space:nowrap;
 overflow:hidden;text-overflow:ellipsis}
.lp .ilist .cempty[hidden],.lp .ilist .rfoot[hidden]{display:none}.lp .ilist .cempty .btn{width:auto;padding:0 14px}
"""
