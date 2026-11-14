"""STRATEGIES, THE LIBRARY (framing 61 §4, mockups S1–S2; Vincent, 2026-11-13): the published strategies in a table on a
desktop, cards on a phone — each its name, side and unit, its first two conditions in their measures' words, its
trigger, its plan, Follow; « New strategy »; Library · Archived. The Playbook (Portfolio › Playbook) keeps only the
strategies followed. Four states, never mixed: published (here), followed (the Playbook, notified), in service (its
ideas, `store.observed`), and no execution authorisation for a simple strategy (each order confirmed by the user).

A renderer: it reads the store, never an order or a position; the follow buttons post to the editor
(`/api/strategies/<id>/follow`), and the page corrects its rows from the editor's states (`/api/strategies`) since it is
written once a minute."""
from __future__ import annotations

from decimal import Decimal as D
from html import escape as h

from . import picker, store

UNIT = {"4h": "4H", "Daily": "Daily"}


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


def history(root, ident) -> dict:
    """WHAT A STRATEGY LEFT (Delete only without it, framing 61 §4): its ideas in the book (live or ended, kept 30 days)
    and the trades prepared from them — `{"ideas": n, "trades": n}`. Read only, outside the order path."""
    from openinterests.research import activations, ideas, manual
    #: EVER IN SERVICE, A DURABLE HISTORY (lot 4 review): the ideas' book keeps 30 days only — a strategy the register
    #: ever put in service may have produced ideas since forgotten, so it keeps Archive, never Delete
    return {"ideas": sum(1 for i in ideas.load(root)["ideas"].values() if i.get("strategy") == ident),
            "trades": sum(1 for m in manual.read(root) if (m.get("idea") or {}).get("strategy") == ident),
            "served": any(e.get("strategy") == ident and e.get("event") in ("activate", "observe")
                          for e in activations.entries(root))}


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


def state_words(root, ident) -> str:
    """« Not evaluated »: its economic interest is not established (its service is `idle`'s)."""
    return "Not evaluated"


#: NOT IN SERVICE, ONE WORDING, ONE TONE (lot 4 review): the library, the Playbook and the strategy's page alike
IDLE = '<em class="pbin">Inactive · no ideas</em>'


def idle(root, ident) -> str:
    return "" if ident in store.observed(root) else IDLE


def row(root, s: dict, d: dict, on: bool) -> str:
    import re
    first, second, full = conditions_cell(d)
    ident = s["id"]
    #: « +3 conditions » NEVER CUT (400 px)
    more = re.sub(r"(\+\d+ conditions?)$", r'<span class="nw">\1</span>', h(second))
    return (f'<div class="slr" data-sid="{h(ident)}" data-href="strategies/{h(ident)}/">'
            f'<span class="sln"><a href="strategies/{h(ident)}/">{h(s["name"])}</a>'
            f'<small>{side_pill(d)} {h(unit_of(d))} · {h(state_words(root, ident))}</small>{idle(root, ident)}</span>'
            f'<span class="slc" title="{h(full)}">{h(first)}<small>{more}</small></span>'
            f'<span class="slt">{h(trigger_words(d))}</span><span class="slp">{h(plan_words(d))}</span>'
            f'<span class="slf">{follow_button(ident, on, small=True)}</span></div>')


def former(root) -> str:
    """THE STRATEGIES OF BEFORE (paused in the journey since 2026-11-03), after the library's, greyed: their former
    Builder still reached — as the Playbook listed them until lot 4 —, never followed, never a simple strategy's page."""
    out = ""
    for s in sorted(store.strategies(root), key=lambda x: x["name"].casefold()):
        if "archived_at" in s or store.simple(root, s["id"]) or _latest(root, s["id"]) is None:
            continue
        out += (f'<div class="slr old" data-sid="{h(s["id"])}" data-href="strategies/{h(s["id"])}/edit/">'
                f'<span class="sln"><a href="strategies/{h(s["id"])}/edit/">{h(s["name"])}</a>'
                '<small>Former strategy · Paused</small></span><span class="slc"></span><span class="slt"></span>'
                '<span class="slp"></span><span class="slf"></span></div>')
    return out


def page(root) -> str:
    """THE LIBRARY (S1) at `/strategies/library/`: « Strategies », « Ideas · Library », « New strategy », « Archived »;
    the table — both lists written, the toggle shows one (`#archived`)."""
    on = store.following(root)
    head = ('<div class="slh"><span>Strategy</span><span>Conditions</span><span>Trigger</span><span>Plan</span>'
            '<span></span></div>')

    def table(items, which):
        rows = "".join(row(root, s, d, s["id"] in on) for s, d in items) + (former(root) if which == "library" else "")
        empty = "No strategy" if which == "library" else "No strategy archived"
        return (f'<div class="slib" data-list="{which}"{" hidden" if which == "archived" else ""}>{head}{rows}'
                f'<div class="slnone"{" hidden" if items else ""}>{empty}</div></div>')
    from .ideas_page import ARCHIVED_JS, selector
    #: « IDEAS · LIBRARY » BESIDE THE TITLE (Strategies › Ideas mandate §2); « Archived » a toggle under it (§4)
    return ('<div class="spg"><div class="stop"><h1>Strategies</h1>' + selector("Library")
            + '<a class="btn pri snew" href="strategies/new/">+ New strategy</a></div>'
            '<div class="ibar"><button type="button" class="gch" data-archived aria-pressed="false">Archived</button></div>'
            + table(published(root), "library") + table(published(root, archived=True), "archived") + "</div>" + JS
            + ARCHIVED_JS)


def size_words(root) -> str:
    """THE SIZE AN IDEA'S TRADE TAKES TODAY (mockup S2, « Profile · $9.65 »): the Profile's max loss per trade, in
    dollars — the only size rule built (`profile.manual_budget`'s cap); unset, « Your risk settings »."""
    from openinterests.research.momentum_breakout import profile
    r, p = profile.read_risk(root), profile.read_profile(root)
    if r is None or (r["mode"] != "usd" and p is None):
        return "Your risk settings"
    return f"Profile · {profile.money(profile.max_usd(r, p['allocated_usd'] if p else 0).quantize(D('0.01')))}"


def playbook(root) -> str:
    """PORTFOLIO › PLAYBOOK (S2): the strategies followed, their plans side by side, Unfollow; none created here — the
    library is one link away."""
    from .playbook import stop_words, target_words
    on, served, size = store.following(root), store.observed(root), size_words(root)
    rows = ""
    for s, d in published(root):
        if s["id"] not in on:
            continue
        comp, long = d["result"]["composition"], d["result"]["composition"]["direction"] == "long"
        pct = f"{float(comp['entry']['max_over']) * 100:g}%"
        #: FOLLOWED BUT NOT IN SERVICE (lot 4 review, IMPORTANT 5): said, it gives no idea
        idle = "" if s["id"] in served else IDLE
        rows += (f'<div class="slr" data-sid="{h(s["id"])}" data-href="strategies/{h(s["id"])}/">'
                 f'<span class="sln"><a href="strategies/{h(s["id"])}/">{h(s["name"])}</a>'
                 f'<small>{side_pill(d)} {h(unit_of(d))} · {h(target_words(comp["target"]))} · '
                 f'{h(comp["validity"]["n"])} candles</small>{idle}</span>'
                 f'<span class="pbx">{side_pill(d)} <span class="sec">{h(unit_of(d))}</span></span>'
                 f'<span class="pbx">Up to {pct} {"above" if long else "below"} the close</span>'
                 f'<span class="pbx">{h((lambda w: w[:1].upper() + w[1:])(stop_words(comp["stop"], long)))}</span>'
                 f'<span class="pbx">{h(target_words(comp["target"]))}</span>'
                 f'<span class="pbx">{h(comp["validity"]["n"])} candles</span>'
                 f'<span class="pbx sec">{h(size)}</span>'
                 f'<span class="slf"><button type="button" class="btn fbtn sm" data-follow="{h(s["id"])}" data-drop '
                 f'aria-pressed="true">Unfollow</button></span></div>')
    head = ('<div class="slh"><span>Followed strategy</span><span>Side · unit</span><span>Entry</span><span>Stop</span>'
            '<span>Target</span><span>Validity</span><span>Size</span><span></span></div>')
    return (f'<div class="slib spb" data-list="playbook">{head}{rows}'
            f'<div class="slnone"{" hidden" if rows else ""}>No strategy followed</div></div>'
            '<a class="slgo" href="strategies/">Strategies<span>›</span></a>' + JS)


#: FOLLOW / UNFOLLOW IN PLACE, the toggle of the lists, and the rows corrected from the editor's states
JS = r"""<script>(function(){if(window.__slib)return;window.__slib=1;
function post(id,verb){return fetch("/api/strategies/"+id+"/"+verb,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:"{}"})
 .then(function(r){return r.json().then(function(j){if(r.status!==200)throw j.say||"Not changed";return j;});});}
function paint(b,on){if(b.hasAttribute("data-drop"))return;b.setAttribute("aria-pressed",on?"true":"false");b.classList.toggle("pri",!on);b.textContent=on?"✓ Following":"Follow";}
function empty(){Array.prototype.forEach.call(document.querySelectorAll(".slib"),function(l){var n=l.querySelectorAll(".slr:not([hidden])").length,e=l.querySelector(".slnone");if(e)e.hidden=n>0;});}
document.addEventListener("click",function(e){if(!e.target.closest)return;var b=e.target.closest("[data-follow]");
 if(b){e.preventDefault();e.stopPropagation();if(b.disabled)return;var on=b.getAttribute("aria-pressed")==="true";b.disabled=true;
  post(b.dataset.follow,on?"unfollow":"follow").then(function(j){b.disabled=false;if(b.hasAttribute("data-drop")){var r=b.closest(".slr");if(r)r.hidden=true;empty();return;}paint(b,!!j.followed);
  if(j.followed&&j.active===false&&window.oiUI&&oiUI.toast)oiUI.toast(true,"Following","Inactive · no ideas until it is switched on");})
  .catch(function(m){b.disabled=false;if(window.oiUI&&oiUI.toast)oiUI.toast(false,typeof m==="string"?m:"The strategy editor is not running","");});return;}
 var s=e.target.closest("[data-show]");if(s){show(s.dataset.show);history.replaceState(null,"",s.dataset.show==="archived"?"#archived":location.pathname);return;}
 var r=e.target.closest(".slr[data-href]");if(r&&!e.target.closest("a"))location.href="/"+r.dataset.href;},true);
function show(w){Array.prototype.forEach.call(document.querySelectorAll("[data-show]"),function(x){x.setAttribute("aria-pressed",x.dataset.show===w?"true":"false");});
 Array.prototype.forEach.call(document.querySelectorAll('.slib[data-list="library"],.slib[data-list="archived"]'),function(l){l.hidden=l.dataset.list!==w;});}
if(location.hash==="#archived")show("archived");
fetch("/api/strategies",{headers:{"X-OI-Decide":"1"}}).then(function(r){return r.ok?r.json():null;}).then(function(j){if(!j||!j.library)return;var L=j.library;
 Array.prototype.forEach.call(document.querySelectorAll(".slib .slr"),function(r){var st=L[r.dataset.sid],list=r.closest(".slib").dataset.list;
  if(r.classList.contains("old"))return;if(!st){r.hidden=true;return;}
  if(list==="playbook"){r.hidden=!st.followed||st.archived;return;}
  r.hidden=(list==="archived")!==!!st.archived;var b=r.querySelector("[data-follow]");if(b)paint(b,st.followed);});empty();}).catch(function(){});
})();</script>"""

CSS = """<style>
.page:has(.spg){max-width:none}@media(min-width:900px){.page:has(.spg){padding:0 24px}.spg{max-width:none;margin:0}}
.spg .stop{display:flex;align-items:center;gap:16px;flex-wrap:wrap;padding-top:14px}.spg .stop h1{margin:0;font-size:var(--oi-fs-xl);font-weight:600}
.spg .snew{margin-left:auto;min-height:38px}.btn.pri{background:var(--oi-text);border-color:var(--oi-text);color:#0A0A0B;font-weight:600}
.sseg{display:inline-flex;padding:3px;border-radius:10px;background:var(--oi-raise);border:1px solid var(--oi-line2)}
.sseg button{border:0;background:none;color:var(--oi-sub);font:inherit;font-size:var(--oi-fs-sm);padding:5px 12px;border-radius:7px;cursor:pointer}
.sseg button[aria-pressed=true]{background:var(--oi-chip);color:var(--oi-text)}
.slib{margin-top:16px;border:1px solid var(--oi-line);border-radius:14px;overflow:hidden;background:var(--oi-panel)}
.slh,.slr{display:grid;grid-template-columns:minmax(200px,1.3fr) minmax(200px,1.4fr) minmax(170px,1.2fr) minmax(130px,.8fr) 128px;
 gap:16px;align-items:center;padding:12px 16px}
.slh{font-size:var(--oi-fs-sm);color:var(--oi-sub);padding-top:10px;padding-bottom:10px}
.slr{border-top:1px solid var(--oi-line);cursor:pointer}.slr:hover{background:var(--oi-raise)}.slr[hidden]{display:none}
.sln a{color:var(--oi-text);font-weight:600;text-decoration:none}.slr small{display:flex;align-items:center;gap:6px;margin-top:3px;
 color:var(--oi-sub);font-size:var(--oi-fs-sm)}.slr .pill{margin:0}
.slc,.slt{min-width:0}.slc small{display:block}.slp{color:var(--oi-sub)}.slf{display:flex;justify-content:flex-end}
.slr.old .sln a{color:var(--oi-sub);font-weight:500}
.pbin{display:block;margin-top:3px;font-style:normal;font-size:var(--oi-fs-sm);color:var(--oi-amber);white-space:nowrap}.nw{white-space:nowrap}
.fbtn.sm{min-height:34px;padding:0 14px;font-size:var(--oi-fs-sm)}.slnone{padding:18px 16px;color:var(--oi-sub)}
.spb .slh,.spb .slr{grid-template-columns:minmax(170px,1.4fr) 100px minmax(140px,1.2fr) minmax(140px,1.2fr) 56px 80px minmax(120px,.9fr) 100px}
.spb .pbx{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.spb .sln small{display:none}
.slgo{display:flex;justify-content:space-between;align-items:center;margin-top:14px;padding:12px 16px;border-radius:12px;
 border:1px solid var(--oi-line);color:var(--oi-text);text-decoration:none}.slgo span{color:var(--oi-sub)}
@media(max-width:899px){.slh{display:none}.slib{border:0;background:none;display:grid;gap:10px}
 .slr{grid-template-columns:minmax(0,1fr) auto;gap:6px 12px;padding:14px 16px;border:1px solid var(--oi-line);border-radius:14px;background:var(--oi-panel)}
 .slr .sln{grid-column:1}.slr .slf{grid-column:2;grid-row:1}.slr .slc,.slr .slt{grid-column:1/-1;color:var(--oi-soft);font-size:var(--oi-fs-sm)}
 .slr .slc small{display:inline;color:var(--oi-sub)}.slr .slc small:not(:empty)::before{content:" · "}.slr .slp{display:none}
 .spb .slr{grid-template-columns:minmax(0,1fr) auto}.spb .sln small{display:flex}.spb .pbx{display:none}.spg{padding:0 16px 24px}.spg .stop{gap:12px}
 .spg .snew{min-height:36px;padding:0 12px}.spg .sseg{order:3;flex-basis:100%;max-width:max-content}}
</style>"""
