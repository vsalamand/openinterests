"""THE STRATEGIES PAGES (mandate §1.1, §1.2, §1.6; mock-ups 10-strategy-editor, screens 1,
2 and 13): the catalogue, one version read in the editor's words, and the versions with
their differences. Static pages, rendered with the dashboard's own shell and read-only:
the store is read, never written (before the editor process has written it, Momentum's
versions come from the code). The fifth tab joins the other pages only after Vincent's
visual validation; until then these pages are reached at their address.
"""
from __future__ import annotations

from datetime import datetime, timezone

from decimal import Decimal as D

from openinterests.app import market_page as market
from openinterests.orders import record as rec
from openinterests.app import ui

from openinterests.ideas.strategies import document as doc
from openinterests.ideas.strategies import composition, store, words

h = ui.h
#: ⋯'S RENAME AND ARCHIVE (§1.8): the editor answers; the list read again
MORE_JS = ('<script>(function(){function call(id,verb,body){return fetch("/api/strategies/"+id+"/"+verb,{method:"POST",'
           'headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify(body||{})}).then(function(r){'
           'return r.json().then(function(j){if(r.status!==200)throw j.say||"Not saved";location.reload();});}).catch(function(e){'
           'oiUI.toast(false,typeof e==="string"?e:"The strategy editor is not running","");});}'
           'document.addEventListener("click",function(e){if(!e.target.closest)return;var r=e.target.closest(".cpop [data-pbrn]");'
           'if(r){var n=r.closest(".cpop").querySelector(".pbname").value.trim();call(r.dataset.pbrn,"rename",{name:n});return;}'
           'var a=e.target.closest(".cpop [data-pbar]");if(a)call(a.dataset.pbar,"archive");});})();</script>')
CSS = ("<style>"
       #: THE PLAYBOOK'S PAUSE, ITS ⋯ AND ITS SHEET (Portfolio mandate rev. 3 §1.8)
       ".pbp{margin:10px 16px 4px}.row .pbmore{flex:none;width:34px;height:34px;margin-left:6px;border-radius:50%;border:0;"
       "background:var(--oi-line);color:var(--oi-text);font-size:var(--oi-fs-lg);cursor:pointer}.row .end .px.mut{color:var(--oi-dim)}"
       ".cpop .pbf input{width:100%;min-height:44px}.cpop .pbgo{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px}"
       ".cpop .pbgo button{min-height:44px;border-radius:12px;border:1px solid var(--oi-line2);background:none;color:var(--oi-text);"
       "font:inherit;font-size:var(--oi-fs-md);cursor:pointer}.cpop .pbgo .pbar{color:var(--oi-down);border-color:#3A2026}"
       #: THE ACTIVE / INACTIVE SWITCH, one look on the Builder and on the list (Builder lot A, 2026-11-01)
       ".sw{flex:none;width:44px;height:26px;border-radius:13px;border:0;background:var(--oi-line2);position:relative;padding:0;cursor:pointer}"
       ".sw::after{content:'';position:absolute;top:3px;left:3px;width:20px;height:20px;border-radius:10px;background:var(--oi-sub);transition:left .15s}"
       ".sw[aria-checked=true]{background:#1E5C36}.sw[aria-checked=true]::after{left:21px;background:var(--oi-up)}"
       ".actsw{display:inline-flex;align-items:center;gap:8px;border:1px solid var(--oi-line2);background:var(--oi-raise);color:var(--oi-sub);border-radius:999px;"
       "padding:3px 10px 3px 4px;font:inherit;font-size:var(--oi-fs-sm);font-weight:600;cursor:pointer}.actsw .sw{width:34px;height:20px;pointer-events:none}"
       ".actsw .sw::after{width:14px;height:14px}.actsw.on{color:var(--oi-up);border-color:#24432F}.actsw.on .sw{background:#1E5C36}"
       ".actsw.on .sw::after{left:17px;background:var(--oi-up)}"
       "iframe.oisheet{position:fixed;inset:0;width:100%;height:100%;border:0;z-index:80;background:transparent}"
       ".row .pill.draft{background:#2A2210;color:var(--oi-amber)}.row .pill.obs{background:#0F1D33;color:#58A6FF}.row .pill:not(.on):not(.draft):not(.obs){background:var(--oi-chip);color:var(--oi-sub)}.vsum{margin:12px 0 4px;display:grid;gap:6px;font-size:var(--oi-fs-md)}.vsum div{display:grid;grid-template-columns:80px minmax(0,1fr);gap:8px}.vsum dt{color:var(--oi-sub)}.vsum dd{margin:0;line-height:1.45}.row .sub,.row .end{display:block}.sgroup{margin:18px 16px 6px;font-size:var(--oi-fs-xs);letter-spacing:.06em;text-transform:uppercase;"
       "color:var(--oi-sub)}"
       ".prose{margin:6px 16px 0;color:var(--oi-soft);line-height:1.5}.vhead{margin:14px 16px 0}.vhead h1{margin:6px 0 4px;"
       "font-size:var(--oi-fs-xl);font-weight:600}.vhead .sub{color:var(--oi-sub);font-size:var(--oi-fs-sm)}.acts{display:flex;gap:10px;"
       "margin:22px 16px}.acts a{flex:1;text-align:center;padding:12px;border:1px solid var(--oi-line2);border-radius:12px;"
       "color:var(--oi-text);text-decoration:none}.chg{font-size:var(--oi-fs-xs);min-width:64px;color:var(--oi-sub)}.chg.changed,.chg.added"
       "{color:#58A6FF}.chg.removed{color:var(--oi-down)}.was{color:var(--oi-dim);font-size:var(--oi-fs-sm)}"
       "@media(hover:hover){.acts a:hover{border-color:var(--oi-check)}}"
       "@media(min-width:900px){.shead{display:flex;align-items:flex-end;justify-content:space-between}"
       ".shead #oinew{flex:none;border:0}}</style>")
#: THE DETAIL PAGES' BACK BUTTON, the plan and trade pages' own
BACK = f'<a class="backbtn" href="watchlist/library/" aria-label="Back">{market.BACK}</a>'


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


def paused_since(root) -> "str | None":
    """STRATEGIES PAUSED (Vincent, 2026-11-03; Portfolio mandate rev. 3 §1.8), as the register states it: nothing in
    service, and the day the last one left — « 3 Nov »; None while one is in service, or none ever was."""
    from openinterests.ideas import activations
    if not root or activations.running(root):
        return None
    out = [e.get("at") for e in activations.entries(root) if e.get("event") == "deactivate" and e.get("at")]
    return _day(out[-1]) if out else None


def references(fiches) -> dict:
    """{strategy name: (net, count, unknown)} of its plans NOT TAKEN whose reference follow ended (`trades.reference_net`,
    after taker fees and funding): the Journal's « Not taken », the Playbook's since the v9 (§1.8)."""
    from openinterests.app import trades
    out = {}
    for f in fiches or ():
        if (f.get("execution") or {}).get("declared"):
            continue
        got = trades.reference_net(f)
        if got is None:
            continue
        net, n, unknown = out.get(ui.strategy_name(f), (D(0), 0, 0))
        out[ui.strategy_name(f)] = (net + (got[0] or D(0)), n + 1, unknown + (got[0] is None))
    return out


def _more(ident: str, title: str) -> str:
    """⋯ ON A ROW (§1.8): Rename · Archive, in a sheet — the editor's own (`/api/strategies/<id>/rename`, `/archive`;
    an archived strategy is restored from the Builder, never erased)."""
    sheet = ui.sheet(f"oipb-{ident}", title, (
        f'<div class="pbf"><input class="pbname" value="{h(title)}" maxlength="60"></div>'
        f'<div class="pbgo"><button type="button" data-pbrn="{h(ident)}">Rename</button>'
        f'<button type="button" class="pbar" data-pbar="{h(ident)}">Archive</button></div>'))
    return f'<button type="button" class="pbmore" aria-label="More" data-sheet="oipb-{h(ident)}">⋯</button>{sheet}'


def catalogue(root, *, fiches=()) -> str:
    """TWO SECTIONS (Vincent, 2026-10-15): « Strategies » — a saved version exists — Active, then Observed, then
    Inactive; « Drafts · N » — a draft only. A saved strategy with unsaved changes stays under « Strategies » at its
    version's state; an active one's row describes its version in service (review 2026-11-01)."""
    rows, drafts = {0: [], 1: [], 2: []}, []
    known = store.strategies(root) if root else []
    since, refs = paused_since(root), references(fiches)
    #: ARCHIVED, never erased (Builder v3 §8.1): pages kept, NOT LISTED (Vincent, 2026-10-15)
    #: NO STRATEGY SHOWN WITHOUT ITS IDENTITY IN THE STORE (timeframe mandate §5, lot 6): the fallback on Momentum is gone
    #: A SIMPLE STRATEGY IS NOT LISTED HERE YET: the Playbook of the four parts lists it (Trade Ideas mandate §6, lot F)
    idents = [s["id"] for s in known if "archived_at" not in s and not store.simple(root, s["id"])]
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
        #: ITS VERSION, the one shown (§1.8): a draft never saved has none
        version = (served or (vs[-1] if vs else None) or {}).get("version")
        sub += f" · v{version}" if version else ""
        #: OBSERVED (swing product mandate, lot 3): listed after the active ones, before the inactive
        watched = bool(root) and ident in store.observed(root)
        title = next((s["name"] for s in known if s["id"] == ident), shown["name"])
        #: AN ACTIVE / INACTIVE SWITCH ON EVERY ROW, NO LABEL (Builder lot A; Vincent, 2026-11-01: « je ne veux pas de
        #: label comme Observed et Draft »): it opens the Builder's own Activate / Deactivate sheet over the list
        #: WHILE THE STRATEGIES ARE PAUSED, NO SWITCH (§1.8): the plans not taken, their reference net — « — » without one
        if since:
            net, n, unknown = refs.get(title, (None, 0, 0))
            end = (f'<div class="px {"neg" if net < 0 else "pos" if net > 0 else ""}">{h(market.money(net))}</div>'
                   f'<div class="sub">{n} not taken</div>' if n and not unknown else '<div class="px mut">—</div>')
        else:
            end = switch(bool(live))
        (rows[0 if live else 1 if watched else 2] if vs else drafts).append(f'<a class="row" data-sid="{h(ident)}" href="watchlist/{h(ident)}/edit/"><div class="mid"><div class="name">{h(title)}</div>'
                    f'<div class="sub">{h(sub)}</div></div><div class="end">{end}</div>{_more(ident, title)}</a>')
    #: « + NEW STRATEGY » AT THE VERY TOP (Vincent, 2026-10-15): beside the title on a desktop, right under it on a phone
    #: PORTFOLIO › PLAYBOOK (Portfolio mandate §1.1, lot A): the views' bar names it, no title
    new = ('<div class="shead"><div class="row" id="oinew" tabindex="0" '
           'style="cursor:pointer"><div class="mid"><div class="name">+ New strategy'
           '</div></div></div></div><div id="oinewform" hidden '
           'style="margin:8px 16px"><input id="oiname" placeholder="Name" style="width:100%;padding:10px;border-radius:10px;'
           'border:1px solid var(--oi-line2);background:var(--oi-bg);color:var(--oi-text);font:inherit"><p class="say" id="oinewsay"></p></div>'
           '<script>(function(){var b=document.getElementById("oinew"),f=document.getElementById("oinewform"),'
           'i=document.getElementById("oiname");b.onclick=function(){f.hidden=false;i.focus();};i.onkeydown=function(e){'
           'if(e.key!=="Enter")return;var n=i.value.trim(),id=n.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"");'
           'fetch("/api/strategies/new",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},'
           'body:JSON.stringify({id:id,name:n})}).then(function(r){return r.json().then(function(j){if(r.status!==200){'
           'document.getElementById("oinewsay").textContent=j.say||"Not created.";return;}location.href="watchlist/edit/?id="+id;'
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
               'if(w){w.className="actsw"+(on?" on":"");w.setAttribute("aria-checked",on?"true":"false");w.lastChild.textContent=on?"Active":"Inactive";}'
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
               'f.className="oisheet";f.title="Activate";f.src="watchlist/"+a.dataset.sid+"/edit/?sheet=switch";document.body.appendChild(f);}'
               'document.addEventListener("click",function(e){var t=e.target.closest(\'.row [role="switch"]\');if(!t)return;e.preventDefault();e.stopPropagation();open(t);},true);'
               'document.addEventListener("keydown",function(e){var t=e.target.closest&&e.target.closest(\'.row [role="switch"]\');'
               'if(t&&(e.key==="Enter"||e.key===" ")){e.preventDefault();open(t);}},true);'
               'window.addEventListener("message",function(e){if(e.origin!==location.origin||e.data!=="oi-sheet-closed")return;'
               'var f=document.querySelector("iframe.oisheet");if(f)f.remove();go();});'
               '})();</script>')
    listed = ('<div id="oisaved">' + "".join(rows[0] + rows[1] + rows[2]) + '</div><div id="oidh">'
              + (f'<div class="sgroup">Drafts · {len(drafts)}</div>' if drafts else "") + '</div><div id="oidrafts">'
              + "".join(drafts) + "</div>")
    pill = f'<div class="ppill pbp"><i></i>Strategies paused since {h(since)}</div>' if since else ""
    from openinterests.app import portfolio_page
    #: THE V9'S ORDER (§1.8): the pause, the strategies, the drafts, then « + New strategy »
    return ui.shell("Playbook", "Portfolio", portfolio_page.frame("Playbook", CSS + pill + listed + new + live_js
                                                                   + MORE_JS))


def _title(root, ident, fallback: str) -> str:
    try:
        return store.name(root, ident) if root else fallback
    except store.StoreRefusal:
        return fallback


#: THE PAGES OF STRATEGIES THIS RENDER OWNS (lot 4 review): a strategy's page, its Builder, its copy's — and the generic
#: pages (`new`, `edit`, `preview`) it writes each time; one it no longer writes is removed (`paper.write_site(owned=)`).
#: Never the former Builders' (`<id>/edit/`) nor anything outside them — AND EVERY PAGE AN EARLIER RENDER LEFT UNDER THE
#: SECTION'S FORMER FOLDER (`strategies/`, until 2026-11-18: the Watchlist's pages are under `watchlist/` since): its
#: addresses redirect (`dashboard_server`), its files are written no more and are removed
OWNED = ("watchlist/*/index.html", "watchlist/*/simple/index.html", "watchlist/*/duplicate/index.html",
         "strategies/**/*.html")


def render(root, *, fiches=(), now_ms: "int | None" = None) -> dict:
    """{path: html} for the list and each strategy's builder — one page per strategy (Vincent, 2026-10-09)."""
    from . import builder_page, preview_page
    #: THE LIBRARY OF THE FOUR PARTS (Trade Ideas mandate §6): the list, each simple strategy's fiche and Builder
    from openinterests.ideas.strategies import library
    from openinterests.app import playbook
    #: PORTFOLIO'S PLAYBOOK IS LIBRARY'S « FOLLOWED » (Strategies › Ideas mandate §4): its former page sends there
    files = {"portfolio/playbook/index.html": ui.redirect(library.FOLLOWED),
             **(playbook.files(root, now_ms=now_ms) if root is not None else {}),
             #: THE GENERIC DRAFT PAGE, for a strategy created since the last render
             "watchlist/edit/index.html": builder_page.builder_page("", "New strategy"),
             "watchlist/preview/index.html": preview_page.preview_page()}
    from openinterests.account import files as account_files
    #: PROFILE › NOTIFICATIONS: when the recaps leave (rev 2.1) — an account's, none in nobody's render (a fresh root, no
    #: trader: Mainnet's first install, 2026-11-25)
    if root is not None and not account_files.nobody():
        from . import notifications_page
        files.update(notifications_page.render(root))
    idents = [s["id"] for s in (store.strategies(root) if root else []) if not store.simple(root, s["id"])]
    for ident in idents:
        vs = _versions(root, ident)
        for v in vs:
            doc.check({k: x for k, x in v.items() if k != "sha256"})
        if vs:
            files[f"watchlist/{ident}/edit/index.html"] = builder_page.builder_page(ident, _title(root, ident, vs[-1]["name"]))
        elif root is not None and store.draft(root, ident):  # created, never saved: its draft only
            files[f"watchlist/{ident}/edit/index.html"] = builder_page.builder_page(
                ident, store.draft(root, ident)["name"])
    return files
