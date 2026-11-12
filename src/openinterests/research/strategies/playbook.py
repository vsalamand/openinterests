"""THE PLAYBOOK OF THE FOUR PARTS (`docs/machine/IDEAS-MANDATE.md` §6; maquettes parcours 7): under Portfolio, one page
lists, switches on and changes the strategies.

- THE LIST: « Active » then « Inactive »; each row its name and, in grey, its side and unit (« Short · 4H »), its switch;
  the strategies of before listed « Inactive », readable, their switch greyed — they are no simple strategy; « + New
  strategy » at the bottom. No versions on screen.
- THE FICHE: its name and switch; its four parts in lines; « Size · Your risk settings »; « Evaluation · Not evaluated »;
  « Your trades », their number; « Edit » and « Duplicate ».
- THE BUILDER: Context · Setup · Trigger · Plan, the card's words; its name written from its reading and trigger until
  the user writes one; « Save », which serves the next ideas — never an idea born, an order or a position.

A renderer: it reads the store and the trades, never the ideas' folder; it decides nothing (the editor writes)."""
from __future__ import annotations

import json
from html import escape as h

from openinterests.research.momentum_breakout import readings, ui

from . import document as doc
from . import starting, store

UNIT = {"4h": "4H", "Daily": "Daily"}
SYMBOL = {"above": ">", "below": "<", "at_least": "≥", "at_most": "≤"}


def _latest(root, ident) -> "dict | None":
    vs = store.versions(root, ident)
    return vs[-1] if vs else store.draft(root, ident)


def sub(d: dict) -> str:
    comp = d["result"]["composition"]
    return f"{comp['direction'].capitalize()} · {UNIT[comp['configuration']['timeframe']]}"


def switch(ident: str, on: bool, *, disabled: bool = False) -> str:
    return (f'<button type="button" role="switch" class="pbsw{" on" if on else ""}" data-sw="{h(ident)}" '
            f'aria-checked="{"true" if on else "false"}"{" disabled" if disabled else ""} aria-label="Active"></button>')


def listing(root) -> str:
    """THE LIST (§6.1): the simple strategies, Active then Inactive; those of before after them, greyed."""
    on = set(store.observed(root))
    simple, before = [], []
    for s in store.strategies(root):
        if "archived_at" in s:
            continue
        d = _latest(root, s["id"])
        if d is None:
            continue
        (simple if store.simple(root, s["id"]) else before).append((s, d))

    def row(s, d, href, end, words):
        return (f'<a class="row" data-sid="{h(s["id"])}" href="{h(href)}"><div class="mid"><div class="name">{h(s["name"])}'
                f'</div><div class="sub">{h(words)}</div></div><div class="end">{end}</div></a>')
    active = [row(s, d, f"strategies/{s['id']}/", switch(s["id"], True), sub(d)) for s, d in simple if s["id"] in on]
    rest = [row(s, d, f"strategies/{s['id']}/", switch(s["id"], False), sub(d)) for s, d in simple if s["id"] not in on]
    rest += [row(s, d, f"strategies/{s['id']}/edit/", switch(s["id"], False, disabled=True), "")
             for s, d in sorted(before, key=lambda x: x[0]["name"].lower())]
    return ('<div class="sgroup">Active</div>' + ("".join(active) or '<div class="row"><div class="mid sub">—</div></div>')
            + '<div class="sgroup">Inactive</div>' + "".join(rest)
            + '<a class="row" href="strategies/new/"><div class="mid"><div class="name">+ New strategy</div></div></a>'
            + JS)


def _part(c: dict) -> str:
    p = c["params"]
    if c["element"] == "m.reading":
        return f"{p['reading']} · {p['window']}"
    from openinterests.research.momentum_breakout import columns
    return f"{columns.METRICS[p['metric']]['name']} · {p['window']} {SYMBOL[c['comparison']]} {c['values'][0]}"


def parts(d: dict) -> list:
    """THE FOUR PARTS IN LINES (§6.2), the card's words: `[(part, words)]`."""
    comp, crit = d["result"]["composition"], d["selection"]["criteria"]
    long = comp["direction"] == "long"
    out = [("Context", _part(c)) for c in crit if c.get("role") == "context"]
    out += [("Setup", _part(c)) for c in crit if c.get("role") == "precondition"]
    t = next(c for c in crit if c.get("role") == "setup")
    out.append(("Trigger", f"{UNIT[comp['configuration']['timeframe']]} close {'above' if long else 'below'} the "
                           f"{t['params'].get('n', '20')}-candle {'high' if long else 'low'}"))
    pct = f"{float(comp['entry']['max_over']) * 100:g} %"
    out.append(("Plan", f"Entry up to {pct} {'above' if long else 'below'} the trigger close · Stop beyond the trigger "
                        f"candle · Target {comp['target']['r']} R · valid {comp['validity']['n']} candles"))
    return out


def fiche(root, ident) -> str:
    """THE FICHE (§6.2)."""
    d = _latest(root, ident)
    name = store.name(root, ident)
    from openinterests.research import manual
    trades = sum(1 for m in manual.read(root) if (m.get("idea") or {}).get("strategy") == ident)
    lines = "".join(f'<div class="hr"><span>{h(k)}</span><b>{h(v)}</b></div>' for k, v in parts(d))
    lines += ('<div class="hr"><span>Size</span><b>Your risk settings</b></div>'
              '<div class="hr"><span>Evaluation</span><b>Not evaluated</b></div>'
              f'<a class="hr" href="/portfolio/journal/?strategy={h(ident)}"><span>Your trades</span><b>{trades} ›</b></a>')
    head = (f'<div class="pbh"><h1>{h(name)}</h1>{switch(ident, ident in store.observed(root))}</div>'
            f'<div class="sub">{h(sub(d))}</div>')
    acts = (f'<div class="pbact"><a class="btn" href="strategies/{h(ident)}/simple/">Edit</a>'
            f'<a class="btn" href="strategies/{h(ident)}/duplicate/">Duplicate</a></div>')
    return (f'<a class="backbtn" href="portfolio/playbook/" aria-label="Back">‹</a>'
            f'<div class="pbf">{head}<section class="tb">{lines}</section>{acts}</div>' + JS)


def builder(root, ident: "str | None", *, copy_of: "str | None" = None) -> str:
    """THE BUILDER OF THE FOUR PARTS (§6.4): its fields from the strategy, a copy, or the defaults; the page's script
    posts them to the editor (`/api/strategies/<id>/simple`)."""
    base = _latest(root, ident or copy_of) if (ident or copy_of) else None
    fields = {"direction": "long", "unit": "4h", "context": [{"reading": "Spot bid", "window": "24h"}],
              "setup": [{"metric": "price_change", "window": "24h", "op": "above", "value": "0"}], "n": "20",
              "entry_pct": "1", "r": "2", "candles": "6"}
    if base is not None and store.simple(root, ident or copy_of):
        comp, crit = base["result"]["composition"], base["selection"]["criteria"]
        fields = {"direction": comp["direction"], "unit": comp["configuration"]["timeframe"],
                  "context": [c["params"] for c in crit if c.get("role") == "context"],
                  "setup": [dict(c["params"], op=c["comparison"], value=c["values"][0]) for c in crit
                            if c.get("role") == "precondition"],
                  "n": next(c for c in crit if c.get("role") == "setup")["params"].get("n", "20"),
                  "entry_pct": f"{float(comp['entry']['max_over']) * 100:g}", "r": comp["target"]["r"],
                  "candles": comp["validity"]["n"]}
    name = store.name(root, ident) if ident else ""
    data = {"id": ident, "name": name, "fields": fields, "readings": list(readings.NAMES), "windows": list(readings.WINDOWS),
            "metrics": {m: __import__("openinterests.research.momentum_breakout.columns", fromlist=["x"]).METRICS[m]["name"]
                        for m in doc.DATA_METRICS}, "ops": SYMBOL}
    payload = json.dumps(data).replace("</", "<\\/")
    return (f'<a class="backbtn" href="portfolio/playbook/" aria-label="Back">‹</a><div class="pbf" id="oisb">'
            f'<div class="pbh"><input id="sbname" maxlength="32" placeholder="Name" value="{h(name)}">'
            '<button type="button" class="btn go" id="sbsave">Save</button></div><div id="sbsay" class="say"></div>'
            '<div id="sbform"></div></div>'
            f'<script id="sbdata" type="application/json">{payload}</script>{BUILDER_JS}')


def files(root) -> dict:
    """The fiche and the Builder of each simple strategy, and the new strategy's Builder, at their addresses."""
    from .pages import CSS as LIST_CSS
    out = {"strategies/new/index.html": ui.shell("New strategy", "Portfolio", LIST_CSS + CSS + builder(root, None))}
    for s in store.strategies(root):
        if "archived_at" in s or not store.simple(root, s["id"]) or _latest(root, s["id"]) is None:
            continue
        out[f"strategies/{s['id']}/index.html"] = ui.shell(s["name"], "Portfolio", LIST_CSS + CSS + fiche(root, s["id"]))
        out[f"strategies/{s['id']}/simple/index.html"] = ui.shell(s["name"], "Portfolio",
                                                                  LIST_CSS + CSS + builder(root, s["id"]))
        out[f"strategies/{s['id']}/duplicate/index.html"] = ui.shell("New strategy", "Portfolio",
                                                                     LIST_CSS + CSS + builder(root, None, copy_of=s["id"]))
    return out


#: THE SWITCH: Active is observed — ideas, never a proposal (§6.3); the row re-reads its state from the answer
JS = """<script>(function(){document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("[data-sw]");
if(!b||b.disabled)return;e.preventDefault();e.stopPropagation();var on=b.getAttribute("aria-checked")==="true";
b.disabled=true;fetch("/api/strategies/"+b.dataset.sw+"/"+(on?"unobserve":"observe"),{method:"POST",
headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:"{}"}).then(function(r){return r.json().then(function(j){
b.disabled=false;if(r.status!==200)return;var now=!!j.observed;b.classList.toggle("on",now);
b.setAttribute("aria-checked",now?"true":"false");});}).catch(function(){b.disabled=false;});},true);})();</script>"""

#: THE BUILDER'S SCRIPT: Context, Setup, Trigger, Plan from the fields; the name written from the reading and the trigger
#: until typed; « Save » posts the fields, the editor builds and checks the rules
BUILDER_JS = r"""<script>(function(){var D=JSON.parse(document.getElementById("sbdata").textContent),F=D.fields,
N=document.getElementById("sbname"),T=!!D.name,say=document.getElementById("sbsay");
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
function sel(k,list,on){return '<select data-k="'+k+'">'+list.map(function(x){var v=x[0]!=null?x[0]:x,t=x[1]!=null?x[1]:x;
  return '<option value="'+esc(v)+'"'+(String(v)===String(on)?" selected":"")+">"+esc(t)+"</option>";}).join("")+"</select>";}
function auto(){if(T)return;var c=(F.context[0]||{}).reading;N.value=(c?c+" · ":"")+(F.direction==="long"?"Breakout":"Breakdown");}
function draw(){var c=F.context[0]||{reading:D.readings[0],window:"24h"},s=F.setup[0];
  var html='<div class="sgroup">Context</div><div class="hr">'+sel("reading",D.readings,c.reading)+sel("cwindow",D.windows,c.window)+"</div>"
   +'<div class="sgroup">Setup</div>'+(s?'<div class="hr">'+sel("metric",Object.keys(D.metrics).map(function(m){return [m,D.metrics[m]];}),s.metric)
   +sel("swindow",D.windows,s.window)+sel("op",Object.keys(D.ops).map(function(o){return [o,D.ops[o]];}),s.op)
   +'<input data-k="value" inputmode="decimal" value="'+esc(s.value)+'"></div>':'<div class="hr"><button type="button" data-add="setup">+ Setup</button></div>')
   +'<div class="sgroup">Trigger</div><div class="hr">'+sel("unit",[["4h","4H"],["Daily","Daily"]],F.unit)+"<span>close</span>"
   +sel("direction",[["long","above the"],["short","below the"]],F.direction)+sel("n",["20","55"],F.n)
   +"<span>-candle "+(F.direction==="long"?"high":"low")+"</span></div>"
   +'<div class="sgroup">Plan</div><div class="hr"><span>Entry up to</span><input data-k="entry_pct" inputmode="decimal" value="'+esc(F.entry_pct)+'"><span>%</span></div>'
   +'<div class="hr"><span>Stop</span><b>beyond the trigger candle</b></div>'
   +'<div class="hr"><span>Target</span><input data-k="r" inputmode="decimal" value="'+esc(F.r)+'"><span>R</span></div>'
   +'<div class="hr"><span>Valid</span><input data-k="candles" inputmode="numeric" value="'+esc(F.candles)+'"><span>candles</span></div>';
  document.getElementById("sbform").innerHTML=html;auto();}
document.getElementById("sbform").addEventListener("change",function(e){var k=e.target.dataset.k,v=e.target.value;if(!k)return;
  var c=F.context[0]||(F.context[0]={reading:D.readings[0],window:"24h"}),s=F.setup[0];
  if(k==="reading")c.reading=v;else if(k==="cwindow")c.window=v;else if(k==="metric")s.metric=v;else if(k==="swindow")s.window=v;
  else if(k==="op")s.op=v;else if(k==="value")s.value=v;else F[k]=v;draw();});
document.getElementById("sbform").addEventListener("click",function(e){if(e.target.dataset.add==="setup"){
  F.setup=[{metric:"price_change",window:"24h",op:"above",value:"0"}];draw();}});
N.addEventListener("input",function(){T=!!N.value.trim();});
document.getElementById("sbsave").addEventListener("click",function(){var name=N.value.trim(),
  id=D.id||name.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"").slice(0,40);say.textContent="";
  fetch("/api/strategies/"+id+"/simple",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
   body:JSON.stringify({name:name,fields:F})}).then(function(r){return r.json().then(function(j){
   if(r.status!==200){say.textContent=j.say||"Not saved";return;}location.href="/strategies/"+j.id+"/";});})
  .catch(function(){say.textContent="Not saved";});});
draw();})();</script>"""

CSS = """<style>
.pbsw{width:44px;height:26px;border-radius:13px;border:1px solid var(--oi-line2);background:var(--oi-raise);position:relative}
.pbsw::after{content:"";position:absolute;top:3px;left:3px;width:18px;height:18px;border-radius:50%;background:var(--oi-sub)}
.pbsw.on{background:rgba(74,222,128,.25);border-color:var(--oi-up)}.pbsw.on::after{left:21px;background:var(--oi-up)}
.pbsw[disabled]{opacity:.4}.pbh{display:flex;align-items:center;justify-content:space-between;gap:10px}
.pbf{padding:0 16px}.pbact{display:flex;gap:8px;margin-top:12px}
</style>"""
