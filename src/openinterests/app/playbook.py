"""STRATEGIES' PAGES (`docs/machine/IDEAS-MANDATE.md` §6; framing 61 §4, mockups S2–S3): Ideas, the library, a simple
strategy's page and its Builder.

- IDEAS (`ideas_page.page`) at the top bar's `/watchlist/`; THE LIBRARY (`library.page`) at `/watchlist/library/`
  (Strategies › Ideas mandate §2, §4): Portfolio's Playbook is its « Followed » toggle now, its former address sent
  there; every way back from a strategy (its page's « Watchlist › », a new strategy's Cancel, Archive, Delete,
  Restore, an address no page answers) lands on the library.
- THE STRATEGY'S PAGE: « Watchlist › », its name, side, unit, evaluation and trades; its actions at the top by
  ownership — the owner Follow · Edit · Duplicate · Archive · Delete, anyone else Follow · Duplicate —, Archive and
  Delete confirmed in the page; its Conditions by question, its Trigger, its Plan. No action reads or touches an order or
  a position.
- THE BUILDER: Conditions · Trigger · Plan (`builder_simple`), one Cancel and one Save for the whole edit.

A renderer: it reads the store, the trades and — for the library's live ideas — the ideas' book; it decides nothing
(the editor writes)."""
from __future__ import annotations

import re
from urllib.parse import quote
from html import escape as h

from openinterests.research.momentum_breakout import readings
from openinterests.app import ui

from openinterests.research.strategies import store

UNIT = {"4h": "4H", "Daily": "Daily"}
SYMBOL = {"above": ">", "below": "<", "at_least": "≥", "at_most": "≤"}


def _latest(root, ident) -> "dict | None":
    vs = store.versions(root, ident)
    return vs[-1] if vs else store.draft(root, ident)


def sub(d: dict) -> str:
    comp = d["result"]["composition"]
    return f"{comp['direction'].capitalize()} · {UNIT[comp['configuration']['timeframe']]}"


def _part(c: dict) -> tuple:
    """A criterion as the card says it: `(words, under)` — a reading by its name and period, its measures under it; a
    measure by its name, period and comparison."""
    p = c["params"]
    if c["element"] == "m.reading":
        return f"{p['reading']} · {p['window']}", readings.FACTS[p["reading"]]
    if c["element"] == "m.level":
        return f"Price vs {p['level']} {SYMBOL[c['comparison']]} {c['values'][0]} %", ""
    from openinterests.research.momentum_breakout import columns
    unit = readings.unit_of(p["metric"], p["window"])
    return (f"{columns.METRICS[p['metric']]['name']}{' · ' + unit if unit else ''} {SYMBOL[c['comparison']]} "
            f"{c['values'][0]}"), ""


#: THE CONDITIONS' ROLES (Vincent, 2026-11-13): the former Context and Setup, judged alike, said as one part
CONDITION_ROLES = ("context", "precondition")


def parts_grouped(d: dict) -> list:
    """THE THREE PARTS IN LINES, the Conditions by Data's family (`readings.by_family`, framing 61 §2):
    `[(part, question or "", words, under)]`."""
    from openinterests.research.strategies import picker
    conds = [c for c in d["selection"]["criteria"] if c.get("role") in CONDITION_ROLES]
    out = [("Conditions", q, picker.words(c), "") for q, cs in picker.by_question(conds) for c in cs]
    return out + [(k, "", v, under) for k, v, under in parts(d) if k != "Conditions"]


def parts(d: dict) -> list:
    """THE THREE PARTS IN LINES (§6.2; Conditions, Trigger, Plan since 2026-11-13), the card's words: `[(part, words)]`."""
    comp, crit = d["result"]["composition"], d["selection"]["criteria"]
    long = comp["direction"] == "long"
    out = [("Conditions", *_part(c)) for c in crit if c.get("role") in CONDITION_ROLES]
    t = next(c for c in crit if c.get("role") == "setup")
    out.append(("Trigger", f"{UNIT[comp['configuration']['timeframe']]} close {'above' if long else 'below'} the "
                           f"{t['params'].get('n', '20')}-candle {'high' if long else 'low'}", ""))
    pct = f"{float(comp['entry']['max_over']) * 100:g} %"
    out += [("Plan", f"Entry up to {pct} {'above' if long else 'below'} the trigger close", ""),
            ("Plan", "Stop " + stop_words(comp["stop"], long), ""),
            ("Plan", "Target " + target_words(comp["target"]), ""), ("Plan", f"Valid {comp['validity']['n']} candles", "")]
    return out


def stop_words(s: dict, long: bool) -> str:
    """§6.4's stop in the validated Builder's words."""
    from openinterests.research.strategies.levels import NAMES
    side = "under" if long else "above"
    return {"signal_extreme": f"{side} the trigger candle",
            "extreme_n": f"{side} the {s.get('n')}-candle {'low' if long else 'high'}",
            "level": f"{side} {s.get('period')} · {NAMES.get(s.get('level'), s.get('level'))}",
            #: A SHARE OF THE TRIGGER'S CLOSE, the plan's reference (`composer.stop_of`), never of the entry (GPT review)
            "share": f"{float(s.get('share') or 0) * 100:g} % {'below' if long else 'above'} the trigger close",
            #: FROM THE ENTRY BOUND, the option's own label (framing 61 §5.4, P1)
            "atr": f"{s.get('mult')} × ATR 14 · 1D"}[s["kind"]]


def target_words(t: dict) -> str:
    from openinterests.research.strategies.levels import NAMES
    return f"{t['r']} R" if t["kind"] == "r_multiple" else f"{t['period']} · {NAMES.get(t['level'], t['level'])}"


def actions(root, ident) -> str:
    """THE PAGE'S ACTIONS BY OWNERSHIP (Vincent, 2026-11-13: « seul le owner de la stratégie peut edit ou archive /
    delete. Un user peut follow ou duplicate »), compact, at the top (aesthetic review of lot 1)."""
    from openinterests.research.strategies import library
    name, archived = store.name(root, ident), store.archived(root, ident)
    out = [] if archived else [library.follow_button(ident, ident in store.following(root))]
    mine = store.owns(root, ident)
    if mine and not archived:
        out.append(f'<a class="btn" href="watchlist/{h(ident)}/simple/">Edit</a>')
    if not archived:
        out.append(f'<a class="btn" href="watchlist/{h(ident)}/duplicate/">Duplicate</a>')
    if mine and not archived:
        #: « PAUSE » STOPS IT, « RESUME » PUTS IT BACK (decision 7, Vincent, 2026-11-21): its owner's, at once — an edit
        #: never does either
        on = ident in store.observed(root)
        out.append(f'<button type="button" class="btn" data-act="{"pause" if on else "resume"}" data-id="{h(ident)}">'
                   f'{"Pause" if on else "Resume"}</button>')
    if mine:
        out.append(f'<button type="button" class="btn" data-act="restore" data-id="{h(ident)}">Restore</button>' if archived
                   else f'<button type="button" class="btn" data-act="archive" data-id="{h(ident)}" '
                        f'data-name="{h(name)}">Archive</button>')
        #: DELETE ONLY WITHOUT HISTORY (framing 61 §4, S3): greyed otherwise, its reason said
        why = store.why_not_deleted(root, ident, library.history(root, ident))
        out.append(f'<button type="button" class="btn" data-act="delete" data-id="{h(ident)}" data-name="{h(name)}"'
                   + (f' disabled title="{h(why.capitalize())}" aria-label="Delete · {h(why)}"' if why else "")
                   + ">Delete</button>")
    #: THE REASON SEEN, NOT HOVERED (lot 4 review: a title is never seen on a phone)
    seen = (f'<div class="pbwhy">Delete · {h(why)}</div>' if mine and not archived and why else "")
    return (f'<div class="pbwrap"><div class="pbact">{"".join(out)}</div>{seen}'
            '<div class="sconf" id="sconf" role="dialog" hidden></div></div>')


def fiche(root, ident) -> str:
    """THE STRATEGY'S PAGE (S3)."""
    from openinterests.research import manual
    from openinterests.research.strategies import library
    d = _latest(root, ident)
    name = store.name(root, ident)
    from openinterests.account.files import nobody
    #: THE READER'S TRADES, NOBODY'S NONE (plan A6, lot 10): never a personal file asked for a visitor
    trades = 0 if nobody() else sum(1 for m in manual.read(root) if (m.get("idea") or {}).get("strategy") == ident)
    #: ITS TRADES, ONLY THEIRS (review of the journeys, 2026-11-12): the Journal filtered by its name; none, nothing to open
    said = (f'<a href="/portfolio/journal/?origin={quote(name)}">{trades} trade{"s" if trades != 1 else ""} ›</a>'
            if trades else "0 trades")
    archived = store.archived(root, ident)
    #: NO EVALUATION NOR SERVICE NOTE (Vincent, 2026-11-18: « cette feature n'existe pas »): its side, unit, its state —
    #: Archived, else Active or Paused (decision 7, Vincent, 2026-11-21) —, its trades, « by » when another's — leading to
    #: its author's profile
    state = "Archived" if archived else "Active" if ident in store.observed(root) else "Paused"
    head = (f'<a class="scrumb" href="watchlist/library/">Watchlist ›</a><div class="pbh"><div class="ptitle">{h(name)}</div></div>'
            f'<div class="pbsub">{library.side_pill(d)} {h(library.unit_of(d))} · {state} · {said}'
            + (f" · {by}" if (by := library.by_link(root, ident)) else "") + '</div>')
    comp = d["result"]["composition"]
    long = comp["direction"] == "long"
    trig = next(w for k, w, _ in parts(d) if k == "Trigger").split(" ", 1)[1]
    groups = {"Conditions": [(q, v) for k, q, v, _ in parts_grouped(d) if k == "Conditions"],
              "Trigger": [("Unit", library.unit_of(d)), ("Breakout" if long else "Breakdown", trig)],
              "Plan": [("Entry", f"Up to {float(comp['entry']['max_over']) * 100:g} % {'above' if long else 'below'} "
                                 "the trigger close"),
                       ("Stop", stop_words(comp["stop"], long)), ("Target", target_words(comp["target"])),
                       ("Validity", f"{comp['validity']['n']} candles"), ("Size", library.size_words(root))]}
    cards = "".join(f'<section class="pcard scard s{k[:4].lower()}"><div class="sch">{h(k)}</div>'
                    + "".join(f'<div class="prow"><span class="pk">{h(a)}</span><span class="pv">{h(b[:1].upper() + b[1:])}'
                              f'</span></div>' for a, b in rows) + "</section>" for k, rows in groups.items())
    return f'<div class="pf sfi">{head}{actions(root, ident)}<div class="sgrid">{cards}</div></div>' + FICHE_JS


def builder(root, ident: "str | None", *, copy_of: "str | None" = None) -> str:
    """THE BUILDER OF THE FOUR PARTS (§6.4), the validated Builder's components (`builder_simple`): its fields from the
    strategy, a copy — named « <name> (copy) », the user's —, or the defaults of a new one, its parts empty."""
    from openinterests.research.strategies import builder_simple
    src = ident or copy_of
    base = _latest(root, src) if src and store.simple(root, src) else None
    name = store.name(root, ident) if ident else store.copy_name(root, copy_of) if copy_of else ""
    back = f"watchlist/{ident or copy_of}/" if src else "watchlist/library/"
    #: THE VERSION THE EDIT STARTS FROM (lot 4 review, IMPORTANT 4): a Save over a newer one is refused, never written
    version = (base or {}).get("version") if ident else None
    return builder_simple.page(root, ident, base, name=name, back=back, version=version)


def _css() -> tuple:
    from openinterests.app.strategy_pages import CSS as PAGES_CSS
    from openinterests.app import profile_page
    from openinterests.app import builder_page
    from openinterests.research.strategies import builder_simple, library
    #: THE VALIDATED BUILDER'S STYLES, ITS OWN STACK (`builder_page`): never the account pages' rows over its rows
    return PAGES_CSS + profile_page.CSS + library.CSS, PAGES_CSS + builder_page.CSS + builder_simple.CSS


def addresses(root) -> list:
    """Every address `page_at` answers: Ideas, the library (Strategies › Ideas mandate §2), the new strategy's Builder,
    each simple strategy's page, its owner's Builder and its copy's."""
    from openinterests.account.files import nobody
    #: A PAGE OF ANOTHER'S STRATEGY, THE EXPLICIT LIST (plan A6, lot 10): a saved one's page, not archived — an archived
    #: one, its Builder, are its owner's alone; a visitor makes nothing, neither new nor copy
    visitor = nobody()
    out = ["watchlist/", "watchlist/library/", *([] if visitor else ["watchlist/new/"])]
    for s in store.strategies(root):
        if not store.simple(root, s["id"]) or _latest(root, s["id"]) is None:
            continue
        mine = store.owns(root, s["id"])
        if "archived_at" in s:
            if mine:
                out.append(f"watchlist/{s['id']}/")
            continue
        out.append(f"watchlist/{s['id']}/")
        if mine:
            out.append(f"watchlist/{s['id']}/simple/")
        if not visitor:
            out.append(f"watchlist/{s['id']}/duplicate/")
    return out


#: AN ADDRESS OF STRATEGIES: the library, a strategy's page, its Builder, its copy's, the new one's
_ADDRESS = re.compile(r"^watchlist/(?:(?P<id>[a-z0-9-]+)/(?:(?P<kind>simple|duplicate)/)?)?$")
#: AN ADDRESS'S PUBLIC PROFILE (`library.profile`): `watchlist/by/<address>/`, any case
_PROFILE = re.compile(r"^watchlist/by/(?P<address>[^/]+)/$")


def rel_of(address: str) -> str:
    """`/watchlist/library/index.html?x` → `watchlist/library/`."""
    rel = address.split("?", 1)[0].split("#", 1)[0].lstrip("/")
    rel = rel[:-len("index.html")] if rel.endswith("index.html") else rel
    return rel if rel.endswith("/") else rel + "/"


def page_at(root, address: str) -> "str | None":
    """THE PAGE AT AN ADDRESS, NOW (lot 4 review, BLOCKER 1: a copy saved, an archive, a restore were missing from the
    minute's pages until its next render): the editor answers it at once (`/api/strategies/page`), the minute's render
    writes the same (`files`). None when the address is no page of a simple strategy."""
    rel = rel_of(address)
    if (m := _PROFILE.match(rel)) is not None:
        return profile_page(root, m["address"])
    if _ADDRESS.match(rel) is None or rel not in addresses(root):
        return None
    return files(root, only=rel)[rel + "index.html"]


def profile_page(root, address: str) -> "str | None":
    """AN ADDRESS'S PUBLIC PROFILE, EVERYBODY'S BYTES (plan A6, lot 10; UX-B1 mockup 13): rendered for nobody, whoever
    asks — its reader's follows come with its own part. An address that saved nothing is an empty profile; anything
    that is no address, None — answered as a strategy that never was (`missing`)."""
    from openinterests.account import files as account_files
    from openinterests.research.strategies import ideas_page, library
    who = library.address_of(address)
    if who is None:
        return None
    list_css, _ = _css()
    with account_files.common():
        return ui.shell("Profile", "Watchlist", list_css + ideas_page.CSS + library.profile(root, who), heading=False,
                        common=True)


def missing(root, address: str) -> tuple:
    """WHERE AN ADDRESS NO PAGE ANSWERS SENDS (lot 4 review: a deleted copy stayed served, an archived one's Builder
    too): `(410, its page)` for an archived strategy's Builder or copy; `(410, the library)` for a strategy deleted;
    `(404, the library)` otherwise — another's archived one, a deleted one (plan A6, lot 10: the same answer as for one
    that never was) — never the minute's old file."""
    rel = address.split("?", 1)[0].split("#", 1)[0].lstrip("/")
    rel = rel[:-len("index.html")] if rel.endswith("index.html") else rel
    m = _ADDRESS.match(rel if rel.endswith("/") else rel + "/")
    ident = m["id"] if m else None
    if not ident or ident == "new":
        return 404, "/watchlist/library/"
    try:
        #: ITS OWNER'S ARCHIVED ONE ONLY: another's, a deleted one, answer as one that never was (plan A6, lot 10)
        if store.archived(root, ident) and store.owns(root, ident):
            return 410, f"/watchlist/{ident}/"
    except store.StoreRefusal:
        pass
    return 404, "/watchlist/library/"


#: IDEAS AND LIBRARY, EVERYBODY'S (plan A3, lot 2): rendered for nobody, the account's part put in place by the page
COMMON = ("watchlist/", "watchlist/library/")


def common_files(root, *, now_ms: "int | None" = None) -> dict:
    """Ideas and Library as everybody reads them — the minute's (`files`) and the editor's (`page_at`) alike."""
    out = {}
    for rel in COMMON:
        out.update(files(root, only=rel, now_ms=now_ms))
    return out


def files(root, *, only: "str | None" = None, now_ms: "int | None" = None) -> dict:
    """Ideas, the library, each simple strategy's page, its owner's Builder and its copy's, and the new strategy's
    Builder — the minute's render; `only`, one of them, the editor's at once (`page_at`)."""
    import time
    from openinterests.account import files as account_files
    from openinterests.research.strategies import ideas_page, library
    LIST_CSS, BUILDER_CSS = _css()
    out = {}
    for rel in ([only] if only else addresses(root)):
        m = _ADDRESS.match(rel)
        ident, kind = m["id"], m["kind"]
        if ident is None:
            #: IDEAS AT THE TOP BAR'S « Watchlist » (Strategies › Ideas mandate §2): its own title, none in a phone's bar
            #: FOR NOBODY (plan A3, lot 2): the same bytes for every account and every visitor
            with account_files.common():
                html = ui.shell("Watchlist", "Watchlist", LIST_CSS + ideas_page.CSS + ideas_page.page(
                    root, now_ms=int(time.time() * 1000) if now_ms is None else now_ms), heading=False, common=True)
        elif ident == "library":
            #: THE LIBRARY AT ITS OWN ADDRESS (§2), « Ideas · Library » beside the title
            #: ITS « LIVE IDEAS » READ AT THE SAME INSTANT AS IDEAS: the same ideas, the same figures
            with account_files.common():
                html = ui.shell("Library", "Watchlist", LIST_CSS + ideas_page.CSS + library.page(
                    root, now_ms=int(time.time() * 1000) if now_ms is None else now_ms), heading=False, common=True)
        elif ident == "new":
            html = ui.shell("New strategy", "Watchlist", BUILDER_CSS + builder(root, None), heading=False)
        elif kind == "simple":
            html = ui.shell(store.name(root, ident), "Watchlist", BUILDER_CSS + builder(root, ident), heading=False)
        elif kind == "duplicate":
            html = ui.shell("New strategy", "Watchlist", BUILDER_CSS + builder(root, None, copy_of=ident), heading=False)
        else:
            html = ui.shell(store.name(root, ident), "Watchlist", LIST_CSS + CSS + fiche(root, ident), heading=False)
        out[rel + "index.html"] = html
    return out


#: ARCHIVE AND DELETE, CONFIRMED IN THE PAGE (S3; never a browser dialog): what it does to ideas, and that open positions
#: and orders are not touched; Restore at once. The minute's pages follow; the library corrects its rows meanwhile
FICHE_JS = r"""<script>(function(){var box=document.getElementById("sconf");
//: OPEN, IT HOLDS THE MINUTE'S REFRESH (`data-still`, lot 4 review): a reload never closes a confirmation
function show(on){box.hidden=!on;if(on)box.setAttribute("data-still","");else box.removeAttribute("data-still");}
function esc(t){return String(t).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
function post(id,verb){return fetch("/api/strategies/"+id+"/"+verb,{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:"{}"})
 .then(function(r){return r.json().then(function(j){if(r.status!==200)throw j.say||"Not changed";return j;});});}
function fail(m){if(window.oiUI&&oiUI.toast)oiUI.toast(false,typeof m==="string"?m:"The strategy editor is not running","");}
var SAY={archive:["Archive","It stops producing ideas. Open positions and orders are not touched."],
 delete:["Delete","It is removed with its versions. Open positions and orders are not touched."]};
//: PAUSE AND RESUME AT ONCE (decision 7): the editor's own verbs, the page read again — what the store holds then
var SERVE={pause:"unobserve",resume:"observe"};
document.addEventListener("click",function(e){if(!e.target.closest)return;var b=e.target.closest("[data-act]");
 if(b&&SERVE[b.dataset.act]){b.disabled=true;post(b.dataset.id,SERVE[b.dataset.act]).then(function(){location.reload();}).catch(function(m){b.disabled=false;fail(m);});return;}
 if(b){var a=b.dataset.act,id=b.dataset.id;if(a==="restore"){b.disabled=true;post(id,"restore").then(function(){location.href="/watchlist/library/";}).catch(function(m){b.disabled=false;fail(m);});return;}
  var s=SAY[a];box.innerHTML="<b>"+s[0]+" "+esc(b.dataset.name)+"?</b><p>"+s[1]+'</p><div class="sca"><button type="button" class="btn ghost" data-no>Cancel</button>'+
   '<button type="button" class="btn pri" data-yes="'+a+'" data-id="'+esc(id)+'">'+s[0]+"</button></div>";show(true);box.querySelector("[data-yes]").focus();return;}
 if(e.target.closest("[data-no]")){show(false);return;}
 var y=e.target.closest("[data-yes]");if(y){y.disabled=true;post(y.dataset.id,y.dataset.yes).then(function(){location.href="/watchlist/library/";}).catch(function(m){y.disabled=false;show(false);fail(m);});}});
document.addEventListener("keydown",function(e){if(e.key==="Escape"&&box)show(false);});})();</script>"""

CSS = """<style>
.sfi .scrumb{display:inline-block;margin-top:14px;color:var(--oi-sub);font-size:var(--oi-fs-sm);text-decoration:none}
.pbh{display:flex;align-items:center;gap:12px;padding-top:4px}.pbh .ptitle{flex:1;min-width:0;padding:0}
.pbsub{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-top:4px;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.pbsub .pill{margin:0}.pbsub a{color:var(--oi-soft);text-decoration:none}
.pbact{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}.pbact .btn{width:auto;min-height:36px;padding:0 16px;font-size:var(--oi-fs-sm)}
.pbact .btn[disabled]{opacity:.4;cursor:default}.pbwhy{margin-top:6px;font-size:var(--oi-fs-xs);color:var(--oi-sub);text-align:right}
.sconf{position:relative;z-index:5;max-width:420px;margin-top:10px;padding:16px 18px;border-radius:14px;background:var(--oi-raise);
 border:1px solid var(--oi-line2);box-shadow:0 12px 32px rgba(0,0,0,.45)}.sconf[hidden]{display:none}
.sconf p{margin:6px 0 0;color:var(--oi-soft);font-size:var(--oi-fs-sm)}.sconf .sca{display:flex;gap:8px;justify-content:flex-end;margin-top:14px}
.sconf .btn{min-height:36px;padding:0 16px}
.sgrid{display:grid;gap:12px;margin-top:18px}.sgrid .pcard{margin:0}.scard .sch{padding:12px 0 4px;font-weight:600}
.scard .prow .pv{text-align:right}
@media(max-width:899px){.scond .prow{display:block}.scond .prow .pk{display:block;font-size:var(--oi-fs-xs);color:var(--oi-sub)}
 .scond .prow .pv{display:block;text-align:left;margin-top:2px}}
.pbwrap{position:relative}
@media(max-width:899px){.pbact .btn{flex:1 1 0;padding:0 8px}.pbact .fbtn{flex-basis:100%;min-height:40px}}
@media(min-width:900px){.page:has(.sfi){max-width:none}.sfi{max-width:1232px;margin:0 auto}.sgrid{grid-template-columns:1.35fr 1fr 1.15fr;align-items:start}
 .sfi{display:grid;grid-template-columns:minmax(0,1fr) auto;column-gap:16px}.sfi>.scrumb{grid-column:1/-1;justify-self:start}
 .sfi .pbh,.sfi .pbsub{grid-column:1}.sfi .pbwrap{grid-column:2;grid-row:2/4;align-self:end}.sfi .pbact{margin:0}
 .sfi .sconf{position:absolute;right:0;top:calc(100% + 8px);width:380px;margin:0}.sfi .sgrid{grid-column:1/-1}}
.spf{max-width:1232px}
</style>"""
