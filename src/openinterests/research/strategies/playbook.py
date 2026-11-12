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


def _part(c: dict) -> tuple:
    """A criterion as the card says it: `(words, under)` — a reading by its name and period, its measures under it; a
    measure by its name, period and comparison."""
    p = c["params"]
    if c["element"] == "m.reading":
        return f"{p['reading']} · {p['window']}", readings.FACTS[p["reading"]]
    from openinterests.research.momentum_breakout import columns
    return f"{columns.METRICS[p['metric']]['name']} · {p['window']} {SYMBOL[c['comparison']]} {c['values'][0]}", ""


def parts(d: dict) -> list:
    """THE FOUR PARTS IN LINES (§6.2), the card's words: `[(part, words)]`."""
    comp, crit = d["result"]["composition"], d["selection"]["criteria"]
    long = comp["direction"] == "long"
    out = [("Context", *_part(c)) for c in crit if c.get("role") == "context"]
    out += [("Setup", *_part(c)) for c in crit if c.get("role") == "precondition"]
    t = next(c for c in crit if c.get("role") == "setup")
    out.append(("Trigger", f"{UNIT[comp['configuration']['timeframe']]} close {'above' if long else 'below'} the "
                           f"{t['params'].get('n', '20')}-candle {'high' if long else 'low'}", ""))
    pct = f"{float(comp['entry']['max_over']) * 100:g} %"
    out += [("Plan", f"Entry up to {pct} {'above' if long else 'below'} the trigger close", ""),
            ("Plan", f"Stop {'under' if long else 'above'} the trigger candle", ""),
            ("Plan", f"Target {comp['target']['r']} R", ""), ("Plan", f"Valid {comp['validity']['n']} candles", "")]
    return out


def fiche(root, ident) -> str:
    """THE FICHE (§6.2)."""
    d = _latest(root, ident)
    name = store.name(root, ident)
    from openinterests.research import manual
    trades = sum(1 for m in manual.read(root) if (m.get("idea") or {}).get("strategy") == ident)
    lines, last = "", None
    for k, v, under in parts(d):
        if k != last:
            lines += f'<div class="pbg">{h(k)}</div>'
            last = k
        lines += f'<div class="pbr"><b>{h(v)}</b>' + (f'<small>{h(under)}</small>' if under else "") + "</div>"
    lines += ('<div class="pbg">Size</div><div class="pbr"><b>Your risk settings</b></div>'
              '<div class="pbkv"><span>Evaluation</span><b>Not evaluated</b></div>'
              f'<a class="pbkv" href="/portfolio/journal/?strategy={h(ident)}"><span>Your trades</span><b>{trades} ›</b></a>')
    head = (f'<div class="pbh"><h1>{h(name)}</h1>{switch(ident, ident in store.observed(root))}</div>'
            f'<div class="sub">{h(sub(d))}</div>')
    acts = (f'<div class="pbact"><a class="btn" href="strategies/{h(ident)}/simple/">Edit</a>'
            f'<a class="btn" href="strategies/{h(ident)}/duplicate/">Duplicate</a></div>')
    return (f'<a class="backbtn" href="portfolio/playbook/" aria-label="Back">‹</a>'
            f'<div class="pbf">{head}<section class="pbcard">{lines}</section>{acts}</div>' + JS)


def builder(root, ident: "str | None", *, copy_of: "str | None" = None) -> str:
    """THE BUILDER OF THE FOUR PARTS (§6.4): its fields from the strategy, a copy, or the defaults; the page's script
    posts them to the editor (`/api/strategies/<id>/simple`)."""
    base = _latest(root, ident or copy_of) if (ident or copy_of) else None
    #: « + NEW STRATEGY » OPENS THE BUILDER EMPTY (§6.4): its parts chosen by « + Add »; the plan's defaults the Builder's
    fields = {"direction": "long", "unit": "4h", "context": [], "setup": [], "n": "20", "entry_pct": "1", "r": "2",
              "candles": "6"}
    if base is not None and store.simple(root, ident or copy_of):
        comp, crit = base["result"]["composition"], base["selection"]["criteria"]
        item = (lambda c: dict(c["params"]) if c["element"] == "m.reading"
                else dict(c["params"], op=c["comparison"], value=c["values"][0]))
        fields = {"direction": comp["direction"], "unit": comp["configuration"]["timeframe"],
                  "context": [item(c) for c in crit if c.get("role") == "context"],
                  "setup": [item(c) for c in crit if c.get("role") == "precondition"],
                  "n": next(c for c in crit if c.get("role") == "setup")["params"].get("n", "20"),
                  "entry_pct": f"{float(comp['entry']['max_over']) * 100:g}", "r": comp["target"]["r"],
                  "candles": comp["validity"]["n"]}
    name = store.name(root, ident) if ident else ""
    data = {"id": ident, "name": name, "fields": fields, "readings": list(readings.NAMES), "windows": list(readings.WINDOWS),
            "metrics": {m: __import__("openinterests.research.momentum_breakout.columns", fromlist=["x"]).METRICS[m]["name"]
                        for m in doc.DATA_METRICS}, "ops": SYMBOL}
    payload = json.dumps(data).replace("</", "<\\/")
    sw = switch(ident, ident in store.observed(root)) if ident else ""
    return (f'<a class="backbtn" href="portfolio/playbook/" aria-label="Back">‹</a><div class="pbf" id="oisb">'
            f'<div class="pbh"><input id="sbname" maxlength="32" placeholder="Name" value="{h(name)}">{sw}</div>'
            '<div id="sbform"></div><div id="sbsay" class="say"></div>'
            '<button type="button" class="btn go pbsave" id="sbsave">Save</button></div>'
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
N=document.getElementById("sbname"),T=!!D.name,say=document.getElementById("sbsay"),Q=document.getElementById("sbform");
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
function sel(k,list,on,cls){return '<select data-k="'+k+'"'+(cls?' class="'+cls+'"':"")+">"+list.map(function(x){var a=Array.isArray(x),v=a?x[0]:x,t=a?x[1]:x;
  return '<option value="'+esc(v)+'"'+(String(v)===String(on)?" selected":"")+">"+esc(t)+"</option>";}).join("")+"</select>";}
//: ONE ITEM, ONE LINE: a reading or a measure of Data, its period; a measure its comparison and value
var WHAT=D.readings.map(function(r){return ["r:"+r,r];}).concat(Object.keys(D.metrics).map(function(m){return ["m:"+m,D.metrics[m]];}));
function item(part,c,i){var key=c.reading?"r:"+c.reading:"m:"+c.metric,row='<div class="sbr" data-part="'+part+'" data-i="'+i+'">'
  +sel("what",WHAT,key,"wide")+sel("window",D.windows,c.window);
  if(!c.reading)row+=sel("op",Object.keys(D.ops).map(function(o){return [o,D.ops[o]];}),c.op)+'<input data-k="value" inputmode="decimal" value="'+esc(c.value)+'">';
  return row+'<button type="button" class="sbx" data-del="1" aria-label="Remove">×</button></div>';}
function auto(){if(T)return;var c=(F.context.filter(function(x){return x.reading;})[0]||{}).reading;
  N.value=(c?c+" · ":"")+(F.direction==="long"?"Breakout":"Breakdown");}
function draw(){var h='<div class="sbr">'+sel("direction",[["long","Long"],["short","Short"]],F.direction)+sel("unit",[["4h","4H"],["Daily","Daily"]],F.unit)+"</div>";
  ["context","setup"].forEach(function(part){h+='<div class="pbg">'+(part==="context"?"Context":"Setup")
    +'<button type="button" class="sbadd" data-add="'+part+'">+ Add</button></div>'+F[part].map(function(c,i){return item(part,c,i);}).join("");});
  h+='<div class="pbg">Trigger</div><div class="sbr"><span>'+(F.unit==="4h"?"4H":"Daily")+" close "+(F.direction==="long"?"above":"below")
   +" the</span>"+sel("n",["20","55"],F.n)+"<span>-candle "+(F.direction==="long"?"high":"low")+"</span></div>"
   +'<div class="pbg">Plan</div><div class="sbr"><span>Entry up to</span><input data-k="entry_pct" inputmode="decimal" value="'+esc(F.entry_pct)
   +'"><span>% '+(F.direction==="long"?"above":"below")+" the close</span></div>"
   +'<div class="sbr"><span>Stop '+(F.direction==="long"?"under":"above")+' the trigger candle</span></div>'
   +'<div class="sbr"><span>Target</span><input data-k="r" inputmode="decimal" value="'+esc(F.r)+'"><span>R</span></div>'
   +'<div class="sbr"><span>Valid</span><input data-k="candles" inputmode="numeric" value="'+esc(F.candles)+'"><span>candles</span></div>'
   +'<div class="sbr"><span>Size · Your risk settings</span></div>';
  Q.innerHTML=h;auto();}
Q.addEventListener("change",function(e){var k=e.target.dataset.k,v=e.target.value,r=e.target.closest("[data-part]");if(!k)return;
  if(r){var c=F[r.dataset.part][+r.dataset.i];
    if(k==="what"){var w=c.window||"24h";F[r.dataset.part][+r.dataset.i]=v.slice(0,2)==="r:"?{reading:v.slice(2),window:w}
      :{metric:v.slice(2),window:w,op:"above",value:"0"};}else c[k]=v;}else F[k]=v;draw();});
Q.addEventListener("click",function(e){var a=e.target.dataset.add,d=e.target.dataset.del,r=e.target.closest("[data-part]");
  if(a){F[a].push(a==="context"?{reading:D.readings[0],window:"24h"}:{metric:"price_change",window:"24h",op:"above",value:"0"});draw();}
  else if(d&&r){F[r.dataset.part].splice(+r.dataset.i,1);draw();}});
N.addEventListener("input",function(){T=!!N.value.trim();});
document.getElementById("sbsave").addEventListener("click",function(){var name=N.value.trim(),
  id=D.id||name.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"").slice(0,40);say.textContent="";
  fetch("/api/strategies/"+id+"/simple",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
   body:JSON.stringify({name:name,fields:F,"new":!D.id,auto:!T})}).then(function(r){return r.json().then(function(j){
   if(r.status!==200){say.textContent=j.say||"Not saved";return;}location.href="/strategies/"+j.id+"/";});})
  .catch(function(){say.textContent="Not saved";});});
draw();})();</script>"""

CSS = """<style>
.pbsw{width:44px;height:26px;border-radius:13px;border:1px solid var(--oi-line2);background:var(--oi-raise);position:relative}
.pbsw::after{content:"";position:absolute;top:3px;left:3px;width:18px;height:18px;border-radius:50%;background:var(--oi-sub)}
.pbsw.on{background:rgba(74,222,128,.25);border-color:var(--oi-up)}.pbsw.on::after{left:21px;background:var(--oi-up)}
.pbsw[disabled]{opacity:.4}.pbh{display:flex;align-items:center;justify-content:space-between;gap:10px}
.pbf{padding:0 16px;max-width:720px}.pbact{display:flex;gap:8px;margin-top:12px}
.pbh h1{font-size:var(--oi-fs-xl,22px);margin:6px 0}.pbh input{flex:1;min-width:0;font:600 18px inherit;padding:10px 12px;border-radius:10px;
 border:1px solid var(--oi-line2);background:var(--oi-raise);color:var(--oi-text)}
.pbcard{margin-top:10px}.pbg{display:flex;justify-content:space-between;align-items:center;margin-top:16px;padding-bottom:6px;
 border-bottom:1px solid var(--oi-line);color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.pbr{padding:10px 0;border-bottom:1px solid var(--oi-line)}.pbr b{font-weight:500}.pbr small{display:block;color:var(--oi-sub);margin-top:2px}
.pbkv{display:flex;justify-content:space-between;gap:12px;padding:12px 0;border-bottom:1px solid var(--oi-line);color:inherit;text-decoration:none}
.pbkv span{color:var(--oi-sub)}.pbkv b{font-weight:500}
.sbr{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid var(--oi-line)}
.sbr select,.sbr input{min-width:0;max-width:100%;padding:8px 10px;border-radius:10px;border:1px solid var(--oi-line2);
 background:var(--oi-raise);color:var(--oi-text);font:inherit}.sbr input{width:84px}.sbr select{flex:0 0 auto;min-width:76px}
.sbr select.wide{flex:1 1 180px}
.sbr span{color:var(--oi-sub)}.sbadd,.sbx{border:0;background:none;color:var(--oi-up);font:inherit;cursor:pointer;padding:4px 6px}
.sbx{color:var(--oi-sub);font-size:18px}.pbsave{width:100%;margin-top:16px}
</style>"""
