"""THE STRATEGIES PAGES (mandate §1.1, §1.2, §1.6; mock-ups 10-strategy-editor, screens 1,
2 and 13): the catalogue, one version read in the editor's words, and the versions with
their differences. Static pages, rendered with the dashboard's own shell and read-only:
the store is read, never written (before the editor process has written it, Momentum's
versions come from the code). The fifth tab joins the other pages only after Vincent's
visual validation; until then these pages are reached at their address.
"""
from __future__ import annotations

from datetime import datetime, timezone

from openinterests.research.momentum_breakout import market
from openinterests.research.momentum_breakout import record as rec
from openinterests.research.momentum_breakout import ui

from . import document as doc
from . import composition, store, words

h = ui.h
CSS = ("<style>"
       #: THE ACTIVE / INACTIVE SWITCH, one look on the Builder and on the list (Builder lot A, 2026-11-01)
       ".sw{flex:none;width:44px;height:26px;border-radius:13px;border:0;background:#2A2A2F;position:relative;padding:0;cursor:pointer}"
       ".sw::after{content:'';position:absolute;top:3px;left:3px;width:20px;height:20px;border-radius:10px;background:#8C8C88;transition:left .15s}"
       ".sw[aria-checked=true]{background:#1E5C36}.sw[aria-checked=true]::after{left:21px;background:#4ADE80}"
       ".actsw{display:inline-flex;align-items:center;gap:8px;border:1px solid #2A2A2F;background:#141416;color:#9A9A96;border-radius:999px;"
       "padding:3px 10px 3px 4px;font:inherit;font-size:12.5px;font-weight:600;cursor:pointer}.actsw .sw{width:34px;height:20px;pointer-events:none}"
       ".actsw .sw::after{width:14px;height:14px}.actsw.on{color:#4ADE80;border-color:#24432F}.actsw.on .sw{background:#1E5C36}"
       ".actsw.on .sw::after{left:17px;background:#4ADE80}"
       "iframe.oisheet{position:fixed;inset:0;width:100%;height:100%;border:0;z-index:80;background:transparent}"
       ".row .pill.draft{background:#2A2210;color:#FBBF24}.row .pill.obs{background:#0F1D33;color:#58A6FF}.row .pill:not(.on):not(.draft):not(.obs){background:#1C1C20;color:#9A9A96}.vsum{margin:12px 0 4px;display:grid;gap:6px;font-size:14px}.vsum div{display:grid;grid-template-columns:80px minmax(0,1fr);gap:8px}.vsum dt{color:#9A9A96}.vsum dd{margin:0;line-height:1.45}.row .sub,.row .end{display:block}.sgroup{margin:18px 16px 6px;font-size:12px;letter-spacing:.06em;text-transform:uppercase;"
       "color:#9A9A96}.crit{display:flex;gap:10px;align-items:baseline;padding:9px 16px;border-top:1px solid #1E1E22}"
       ".crit .dot{width:7px;height:7px;border-radius:50%;background:#4ADE80;font-size:0;flex:none}.crit b{font-weight:500;min-width:104px}.crit .where{color:#6E6E6A;"
       "font-size:12.5px;min-width:44px}.crit .rule{margin-left:auto;text-align:right;color:#D6D6D2}"
       ".prose{margin:6px 16px 0;color:#D6D6D2;line-height:1.5}.vhead{margin:14px 16px 0}.vhead h1{margin:6px 0 4px;"
       "font-size:22px;font-weight:600}.vhead .sub{color:#9A9A96;font-size:13.5px}.acts{display:flex;gap:10px;"
       "margin:22px 16px}.acts a{flex:1;text-align:center;padding:12px;border:1px solid #2A2A2F;border-radius:12px;"
       "color:#F2F2F0;text-decoration:none}.chg{font-size:12px;min-width:64px;color:#9A9A96}.chg.changed,.chg.added"
       "{color:#58A6FF}.chg.removed{color:#FB7185}.was{color:#6E6E6A;font-size:12.5px}"
       "@media(hover:hover){.acts a:hover{border-color:#4A4A52}}"
       "@media(min-width:900px){.shead{display:flex;align-items:flex-end;justify-content:space-between}"
       ".shead #oinew{flex:none;border:0}}</style>")
#: THE DETAIL PAGES' BACK BUTTON, the plan and trade pages' own
BACK = f'<a class="backbtn" href="portfolio/playbook/" aria-label="Back">{market.BACK}</a>'


def _day(iso: str) -> str:
    return datetime.fromtimestamp(rec.ms(iso) / 1000, timezone.utc).astimezone(ui.PARIS).strftime("%-d %b")


def _versions(root, ident) -> list:
    """The strategy's versions, the store's — never the code's (timeframe mandate §5, lot 6: Momentum's are in it)."""
    try:
        return store.versions(root, ident) if root else []
    except store.StoreRefusal:
        return []


def switch(on: bool) -> str:
    """The Active / Inactive switch of a list row: the Builder's own look (`.actsw`), a span inside the row's link."""
    return (f'<span class="actsw{" on" if on else ""}" role="switch" tabindex="0" aria-checked="{"true" if on else "false"}">'
            f'<span class="sw" aria-hidden="true"></span>{"Active" if on else "Inactive"}</span>')


def catalogue(root, *, fiches=()) -> str:
    """TWO SECTIONS (Vincent, 2026-10-15): « Strategies » — a saved version exists — Active, then Observed, then
    Inactive; « Drafts · N » — a draft only. A saved strategy with unsaved changes stays under « Strategies » at its
    version's state; an active one's row describes its version in service (review 2026-11-01)."""
    rows, drafts = {0: [], 1: [], 2: []}, []
    known = store.strategies(root) if root else []
    #: ARCHIVED, never erased (Builder v3 §8.1): pages kept, NOT LISTED (Vincent, 2026-10-15)
    #: NO STRATEGY SHOWN WITHOUT ITS IDENTITY IN THE STORE (timeframe mandate §5, lot 6): the fallback on Momentum is gone
    idents = [s["id"] for s in known if "archived_at" not in s]
    for ident in idents:
        vs = _versions(root, ident)
        d = store.draft(root, ident) if root and store.strategies(root) else None
        live = store.running(root).get(ident) if root else None
        #: THE ROW OF AN ACTIVE STRATEGY SAYS WHAT RUNS (independent review, 2026-11-01): with « Update » and « Draft »
        #: gone from the list, its conditions are the version in service's, never its draft's nor a newer version's —
        #: that newer work is the Builder's « Draft » / « Not live »
        served = next((v for v in vs if v["version"] == live), None) if live else None
        shown = served or d or (vs[-1] if vs else None)
        if shown is None:
            continue
        #: ONE ROW PER STRATEGY, OPENING ITS BUILDER (Vincent, 2026-10-09): its conditions, its side, one state
        on = sum(1 for c in shown["selection"]["criteria"] if c.get("enabled") is not False)
        comp = composition.read(shown)
        sub = f"{on} condition{'s' if on != 1 else ''}" + (f" · {comp['direction'].capitalize()}" if comp else "")
        #: OBSERVED (swing product mandate, lot 3): listed after the active ones, before the inactive
        watched = bool(root) and ident in store.observed(root)
        title = next((s["name"] for s in known if s["id"] == ident), shown["name"])
        #: AN ACTIVE / INACTIVE SWITCH ON EVERY ROW, NO LABEL (Builder lot A; Vincent, 2026-11-01: « je ne veux pas de
        #: label comme Observed et Draft »): it opens the Builder's own Activate / Deactivate sheet over the list
        (rows[0 if live else 1 if watched else 2] if vs else drafts).append(f'<a class="row" data-sid="{h(ident)}" href="strategies/{h(ident)}/edit/"><div class="mid"><div class="name">{h(title)}</div>'
                    f'<div class="sub">{h(sub)}</div></div><div class="end">{switch(bool(live))}</div></a>')
    #: « + NEW STRATEGY » AT THE VERY TOP (Vincent, 2026-10-15): beside the title on a desktop, right under it on a phone
    #: PORTFOLIO › PLAYBOOK (Portfolio mandate §1.1, lot A): the views' bar names it, no title
    new = ('<div class="shead"><div class="row" id="oinew" tabindex="0" '
           'style="cursor:pointer"><div class="mid"><div class="name">+ New strategy'
           '</div></div></div></div><div id="oinewform" hidden '
           'style="margin:8px 16px"><input id="oiname" placeholder="Name" style="width:100%;padding:10px;border-radius:10px;'
           'border:1px solid #2A2A2F;background:#0B0B0D;color:#F2F2F0;font:inherit"><p class="say" id="oinewsay"></p></div>'
           '<script>(function(){var b=document.getElementById("oinew"),f=document.getElementById("oinewform"),'
           'i=document.getElementById("oiname");b.onclick=function(){f.hidden=false;i.focus();};i.onkeydown=function(e){'
           'if(e.key!=="Enter")return;var n=i.value.trim(),id=n.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"");'
           'fetch("/api/strategies/new",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},'
           'body:JSON.stringify({id:id,name:n})}).then(function(r){return r.json().then(function(j){if(r.status!==200){'
           'document.getElementById("oinewsay").textContent=j.say||"Not created.";return;}location.href="strategies/edit/?id="+id;'
           '});}).catch(function(){document.getElementById("oinewsay").textContent="The strategy editor is not running.";});};})();'
           '</script>')
    #: THE STATES AS THEY ARE NOW (Vincent, 2026-10-10): the rows re-read from the editor at each visit
    #: THE LIST FOLLOWS EVERY GESTURE (Vincent, 2026-10-15): at each visit and on a return from the history,
    #: each row moves to its section from the editor's live states, an archived strategy leaves, the count follows
    live_js = ('<script>(function(){function go(){fetch("/api/strategies",{cache:"no-store"}).then(function(r){return r.json();}).then(function(j){'
               'var S=document.getElementById("oisaved"),D=document.getElementById("oidrafts"),H=document.getElementById("oidh"),g=[[],[],[]],d=[];'
               '(j.strategies||[]).forEach(function(s){var a=document.querySelector(\'[data-sid="\'+s.id+\'"]\');if(!a)return;'
               'if(s.archived){a.remove();return;}'
               'a.querySelector(".name").textContent=s.name;var n=s.versions||[],on=!!s.running,w=a.querySelector(\'[role="switch"]\');'
               'w.className="actsw"+(on?" on":"");w.setAttribute("aria-checked",on?"true":"false");w.lastChild.textContent=on?"Active":"Inactive";'
               '(n.length?g[s.running?0:s.observed?1:2]:d).push(a);});'
               'g[0].concat(g[1],g[2]).forEach(function(a){S.appendChild(a);});d.forEach(function(a){D.appendChild(a);});'
               'H.textContent="";if(d.length){var e=document.createElement("div");e.className="sgroup";e.textContent="Drafts · "+d.length;H.appendChild(e);}'
               '}).catch(function(){});}go();window.addEventListener("pageshow",function(e){if(e.persisted)go();});'
               #: THE SWITCH OPENS THE BUILDER'S OWN SHEET OVER THE LIST (lot A): its page, only the sheet shown
               #: (`builder_page`, ?sheet=switch); closed, the list re-reads its states
               #: A DRAFT, NO VERSION SAVED (review of #1118): Activate could only answer « Save first » — its switch
               #: opens its Builder, where Save then Activate are done; never a sheet that can only fail
               'function open(t){var a=t.closest(".row");if(!a||document.querySelector("iframe.oisheet"))return;'
               'if(a.closest("#oidrafts")){location.href=a.href;return;}var f=document.createElement("iframe");'
               'f.className="oisheet";f.title="Activate";f.src="strategies/"+a.dataset.sid+"/edit/?sheet=switch";document.body.appendChild(f);}'
               'document.addEventListener("click",function(e){var t=e.target.closest(\'.row [role="switch"]\');if(!t)return;e.preventDefault();e.stopPropagation();open(t);},true);'
               'document.addEventListener("keydown",function(e){var t=e.target.closest&&e.target.closest(\'.row [role="switch"]\');'
               'if(t&&(e.key==="Enter"||e.key===" ")){e.preventDefault();open(t);}},true);'
               'window.addEventListener("message",function(e){if(e.origin!==location.origin||e.data!=="oi-sheet-closed")return;'
               'var f=document.querySelector("iframe.oisheet");if(f)f.remove();go();});'
               '})();</script>')
    listed = ('<div id="oisaved">' + "".join(rows[0] + rows[1] + rows[2]) + '</div><div id="oidh">'
              + (f'<div class="sgroup">Drafts · {len(drafts)}</div>' if drafts else "") + '</div><div id="oidrafts">'
              + "".join(drafts) + "</div>")
    from openinterests.research.momentum_breakout import portfolio_page
    return ui.shell("Playbook", "Portfolio", portfolio_page.frame("Playbook", CSS + new + listed + live_js))


def _title(root, ident, fallback: str) -> str:
    try:
        return store.name(root, ident) if root else fallback
    except store.StoreRefusal:
        return fallback


def render(root, *, fiches=(), now_ms: "int | None" = None) -> dict:
    """{path: html} for the list and each strategy's builder — one page per strategy (Vincent, 2026-10-09)."""
    from . import builder_page, preview_page
    from openinterests.research.momentum_breakout import portfolio_page
    files = {portfolio_page.file_of("Playbook"): catalogue(root, fiches=fiches),
             "strategies/index.html": portfolio_page.former("strategies/index.html"),
             #: THE GENERIC DRAFT PAGE, for a strategy created since the last render
             "strategies/edit/index.html": builder_page.builder_page("", "New strategy"),
             "strategies/preview/index.html": preview_page.preview_page()}
    if root is not None:                                # PROFILE › NOTIFICATIONS: when the recaps leave (rev 2.1)
        from . import notifications_page
        files.update(notifications_page.render(root))
    idents = [s["id"] for s in (store.strategies(root) if root else [])]
    for ident in idents:
        vs = _versions(root, ident)
        for v in vs:
            doc.check({k: x for k, x in v.items() if k != "sha256"})
        if vs:
            files[f"strategies/{ident}/edit/index.html"] = builder_page.builder_page(ident, _title(root, ident, vs[-1]["name"]))
        elif root is not None and store.draft(root, ident):  # created, never saved: its draft only
            files[f"strategies/{ident}/edit/index.html"] = builder_page.builder_page(
                ident, store.draft(root, ident)["name"])
    return files
