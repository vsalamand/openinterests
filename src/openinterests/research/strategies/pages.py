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
from . import momentum, store, words

h = ui.h
CSS = ("<style>.vsum{margin:12px 0 4px;display:grid;gap:6px;font-size:14px}.vsum div{display:grid;grid-template-columns:80px minmax(0,1fr);gap:8px}.vsum dt{color:#9A9A96}.vsum dd{margin:0;line-height:1.45}.row .sub,.row .end{display:block}.sgroup{margin:18px 16px 6px;font-size:12px;letter-spacing:.06em;text-transform:uppercase;"
       "color:#9A9A96}.crit{display:flex;gap:10px;align-items:baseline;padding:9px 16px;border-top:1px solid #1E1E22}"
       ".crit .dot{width:7px;height:7px;border-radius:50%;background:#4ADE80;font-size:0;flex:none}.crit b{font-weight:500;min-width:104px}.crit .where{color:#6E6E6A;"
       "font-size:12.5px;min-width:44px}.crit .rule{margin-left:auto;text-align:right;color:#D6D6D2}"
       ".prose{margin:6px 16px 0;color:#D6D6D2;line-height:1.5}.vhead{margin:14px 16px 0}.vhead h1{margin:6px 0 4px;"
       "font-size:22px;font-weight:600}.vhead .sub{color:#9A9A96;font-size:13.5px}.acts{display:flex;gap:10px;"
       "margin:22px 16px}.acts a{flex:1;text-align:center;padding:12px;border:1px solid #2A2A2F;border-radius:12px;"
       "color:#F2F2F0;text-decoration:none}.chg{font-size:12px;min-width:64px;color:#9A9A96}.chg.changed,.chg.added"
       "{color:#58A6FF}.chg.removed{color:#FB7185}.was{color:#6E6E6A;font-size:12.5px}"
       "@media(hover:hover){.acts a:hover{border-color:#4A4A52}}</style>")
#: THE DETAIL PAGES' BACK BUTTON, the plan and trade pages' own
BACK = f'<a class="backbtn" href="strategies/" aria-label="Back">{market.BACK}</a>'
NOTE = "A strategy runs only after a separate decision. Drafts and previews change nothing on Testnet."


def _day(iso: str) -> str:
    return datetime.fromtimestamp(rec.ms(iso) / 1000, timezone.utc).astimezone(ui.PARIS).strftime("%-d %b")


def _versions(root, ident) -> list:
    """The strategy's versions: the store's, else (Momentum, before the store is written) the code's."""
    try:
        got = store.versions(root, ident) if root else []
    except store.StoreRefusal:
        got = []
    return got or (momentum.versions() if ident == momentum.ID else [])


def _status(ident, n) -> str:
    running = store.RUNNING.get(ident)
    return "running" if running == n else "kept" if running and n < running else "saved"


def _plans(fiches, versions, n) -> int:
    """The plans issued while version `n` was the strategy's latest (by date)."""
    starts = {v["version"]: v["created_at"] for v in versions}
    end = starts.get(n + 1)
    return sum(1 for f in fiches if f.get("scan_at") and starts[n] <= f["scan_at"] and (end is None or f["scan_at"] < end))


def _crit(label, where, rule, *, cls="dot", mark="") -> str:
    return (f'<div class="crit"><span class="{cls}">{mark}</span><b>{h(label)}</b>'
            f'<span class="where">{h(where)}</span><span class="rule">{h(rule)}</span></div>')


def catalogue(root, *, fiches=()) -> str:
    rows = []
    known = store.strategies(root) if root else []
    #: ARCHIVED, never erased (Builder v3 §8.1): out of the list, grouped below, pages kept
    shelved = [s for s in known if "archived_at" in s]
    idents = [s["id"] for s in known if "archived_at" not in s] or ([] if known else [momentum.ID])
    for ident in idents:
        vs = _versions(root, ident)
        if not vs:                                          # created, never saved: its draft only
            d = store.draft(root, ident) if root else None
            if d:
                rows.append(f'<a class="row" href="strategies/{h(ident)}/edit/"><div class="mid"><div class="name">{h(d["name"])}'
                            f'</div><div class="sub">Draft · new · not activated · {len(d["selection"]["criteria"])} criteria'
                            f'</div></div><div class="end"><span class="pill">Draft</span></div></a>')
            continue
        shown = next((v for v in vs if v["version"] == store.RUNNING.get(ident)), vs[-1])
        state = _status(ident, shown["version"]) if ident in store.RUNNING else "not activated"
        sub = (f"v{shown['version']} · {state} · {len(shown['selection']['criteria'])} criteria · "
               f"{words.KINDS[shown['result']['kind']]}")
        if shown["result"]["kind"] == "plan:composed":
            sub += " · produces plans in preview only"
        #: THE LAST PREVIEW, with whether it is still current (Strategy Builder v2 §2.3)
        pv = store.preview_state(root, ident) if root and store.strategies(root) else {"preview": None}
        if pv["preview"]:
            sub += f" · last preview {ui.paris(pv['preview']['at_ms'])}" + ("" if pv["fresh"] else " · outdated")
        rows.append(f'<a class="row" href="strategies/{h(ident)}/v{shown["version"]}/"><div class="mid">'
                    f'<div class="name">{h(shown["name"])}</div><div class="sub">{h(sub)}</div></div>'
                    f'<div class="end"><span class="pill">{h(state.capitalize())}</span></div></a>')
        d = store.draft(root, ident) if root and store.strategies(root) else None
        if d:
            rows.append(f'<a class="row" href="strategies/{h(ident)}/edit/"><div class="mid"><div class="name">'
                        f'Draft · {"from v" + str(d["from_version"]) if d["from_version"] else "new"}</div>'
                        f'<div class="sub">{h(shown["name"])} · unsaved changes · edited {h(_day(d["created_at"]))}</div></div>'
                        f'<div class="end"><span class="pill">Draft</span></div></a>')
    new = ('<div class="row" id="oinew" tabindex="0" style="cursor:pointer"><div class="mid"><div class="name">+ New strategy'
           '</div><div class="sub">a draft that aims at a trade plan — plans in preview only</div></div></div><div id="oinewform" hidden '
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
    archive = "".join(
        f'<a class="row" href="strategies/{h(s["id"])}/edit/"><div class="mid"><div class="name">{h(s["name"])}</div>'
        f'<div class="sub">Archived {h(_day(s["archived_at"]))} · its versions and pages kept · open it to restore</div>'
        f'</div><div class="end"><span class="pill">Archived</span></div></a>' for s in shelved)
    body = (CSS + '<div class="ptitle">Strategies</div>' + "".join(rows) + new
            + (f'<div class="sgroup">Archived</div>{archive}' if archive else "")
            + f'<p class="note">{h(NOTE)}</p>')
    return ui.shell("Strategies", "Strategies", body)


def _summary(v, capital) -> str:
    """The strategy's summary (UX review 2026-10-09); the conditions and the Trade (« Result ») are below."""
    rows = [r for r in words.summary(v, capital=(capital or {}).get("reference_usd")) if r["label"] != "Trade"]
    return ('<dl class="vsum">' + "".join(f'<div><dt>{h(r["label"])}</dt><dd>{h(r["text"])}</dd></div>' for r in rows)
            + "</dl>")


def version_page(root, ident, n, *, fiches=(), capital=None) -> str:
    vs = _versions(root, ident)
    v = next(x for x in vs if x["version"] == n)
    state = _status(ident, n)
    issued = _plans(fiches, vs, n)
    daily = [c for c in v["selection"]["criteria"] if c["element"].startswith("daily.")]
    rest = [c for c in v["selection"]["criteria"] if not c["element"].startswith("daily.")]
    head = (f'<div class="vhead"><span class="pill">v{n} · {h(state)}</span><h1>{h(v["name"])}</h1>'
            f'<div class="sub">v{n} since {h(_day(v["created_at"]))} · {issued} plan{"s" if issued != 1 else ""} issued'
            f'{" · detection after each 4h close" if v["clock"] == "4h-close" else " · scans at the session openings"}'
            f'</div>{_summary(v, capital)}</div>')
    groups = (f'<div class="sgroup">Selection · Daily</div>' + "".join(_crit(*words.criterion(c)) for c in daily)
              + f'<div class="sgroup">Selection · 4h and at the detection</div>'
              + _crit(*words.universe(v)) + "".join(_crit(*words.criterion(c)) for c in rest))
    result = (f'<div class="sgroup">Result · {h(words.KINDS[v["result"]["kind"]])}</div>'
              f'<p class="prose">{h(words.result(v))}</p>')
    risk = (f'<div class="sgroup">Risk</div>'
            f'<p class="prose">{h(words.risk(v, capital=(capital or {}).get("reference_usd")))}</p>')
    acts = (f'<div class="acts"><a href="strategies/{h(ident)}/versions/">Versions</a>'
            f'<a href="strategies/preview/?id={h(ident)}&amp;v={n}">Preview</a>'
            f'<a href="strategies/{h(ident)}/edit/">Edit</a></div>')
    back = BACK
    return ui.shell(f"{v['name']} v{n}", "Strategies", CSS + back + head + groups + result + risk + acts, tabs=False)


def versions_page(root, ident, *, fiches=()) -> str:
    vs = _versions(root, ident)
    rows = []
    for v in reversed(vs):
        n, state = v["version"], _status(ident, v["version"])
        sub = f"{_day(v['created_at'])}" + (f" · from v{v['from_version']}" if v["from_version"] else "")
        k = _plans(fiches, vs, n)
        rows.append(f'<a class="row" href="strategies/{h(ident)}/v{n}/"><div class="mid"><div class="name">v{n}</div>'
                    f'<div class="sub">{h(sub)} · {k} plan{"s" if k != 1 else ""}</div></div>'
                    f'<div class="end"><span class="pill">{h(state)}</span></div></a>')
    diffs = []
    for a, b in zip(reversed(vs[:-1]), reversed(vs[1:])):
        lines = words.diff(a, b)
        moved = [r for r in lines if r["change"] != "same"]
        same = len(lines) - len(moved)
        diffs.append(f'<div class="sgroup">v{a["version"]} → v{b["version"]}</div>' + "".join(
            _crit(r["label"], r["where"], r["after"] if r["after"] is not None else r["before"],
                  cls=f"chg {r['change']}", mark=r["change"])
            + (f'<div class="crit"><span class="chg"></span><span class="was">was {h(r["before"])}</span></div>'
               if r["change"] == "changed" else "")
            for r in moved) + f'<div class="crit"><span class="chg">same</span><span class="was">{same} other lines</span></div>'
            f'<div class="crit"><a href="strategies/preview/?id={h(ident)}&amp;v={b["version"]}&amp;base={a["version"]}" '
            f'style="color:#58A6FF">The same instant under v{a["version"]} and v{b["version"]} ›</a></div>')
    name = vs[-1]["name"] if vs else ident
    body = (CSS + BACK
            + f'<div class="vhead"><span class="pill">Versions</span><h1>{h(name)}</h1></div>' + "".join(rows)
            + "".join(diffs) + '<p class="note">Every plan keeps the version that produced '
            'it. A version saved here runs nowhere until a separate decision.</p>')
    return ui.shell(f"{name} versions", "Strategies", body, tabs=False)


def render(root, *, fiches=(), now_ms: "int | None" = None) -> dict:
    """{path: html} for the catalogue, every version and every versions page."""
    from . import builder_page, preview_page
    capital = rec.read_capital(root) if root else None
    files = {"strategies/index.html": catalogue(root, fiches=fiches),
             #: THE GENERIC DRAFT PAGE, for a strategy created since the last render
             "strategies/edit/index.html": builder_page.builder_page("", "New strategy"),
             "strategies/preview/index.html": preview_page.preview_page()}
    idents = [s["id"] for s in (store.strategies(root) if root else [])] or [momentum.ID]
    for ident in idents:
        vs = _versions(root, ident)
        for v in vs:
            doc.check({k: x for k, x in v.items() if k != "sha256"})
            files[f"strategies/{ident}/v{v['version']}/index.html"] = version_page(
                root, ident, v["version"], fiches=fiches, capital=capital)
        if vs:
            files[f"strategies/{ident}/versions/index.html"] = versions_page(root, ident, fiches=fiches)
            files[f"strategies/{ident}/edit/index.html"] = builder_page.builder_page(ident, vs[-1]["name"])
        elif root is not None and store.draft(root, ident):  # created, never saved: its draft only
            files[f"strategies/{ident}/edit/index.html"] = builder_page.builder_page(
                ident, store.draft(root, ident)["name"])
    return files
