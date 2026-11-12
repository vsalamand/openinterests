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
from openinterests.research.momentum_breakout.portfolio_page import nav as _nav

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


def page(root) -> str:
    """The Playbook's page: its way back to Portfolio, its title and its list, in the column of its fiche and Builder."""
    return ('<div class="pf">' + _nav("Playbook")
            + listing(root) + "</div>")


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
        #: THE ROWS OF THE ACCOUNT'S PAGES (Notifications' strategies): a card's row, the switch at its end
        return (f'<div class="prow pbrow" data-sid="{h(s["id"])}"><a class="pk" href="{h(href)}">{h(s["name"])}'
                + (f'<small>{h(words)}</small>' if words else "") + f'</a>{end}</div>')
    active = [row(s, d, f"strategies/{s['id']}/", switch(s["id"], True), sub(d)) for s, d in simple if s["id"] in on]
    rest = [row(s, d, f"strategies/{s['id']}/", switch(s["id"], False), sub(d)) for s, d in simple if s["id"] not in on]
    rest += [row(s, d, f"strategies/{s['id']}/edit/", switch(s["id"], False, disabled=True), "")
             for s, d in sorted(before, key=lambda x: x[0]["name"].lower())]
    def group(name, rows):
        return f'<div class="pgh"><span>{name}</span></div><section class="pcard">{"".join(rows)}</section>' if rows else ""
    return ('<div class="pbl">' + group("Active", active) + group("Inactive", rest)
            + '<a class="btn wide pbnew" href="strategies/new/">+ New strategy</a></div>' + JS)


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
            ("Plan", "Stop " + stop_words(comp["stop"], long), ""),
            ("Plan", "Target " + target_words(comp["target"]), ""), ("Plan", f"Valid {comp['validity']['n']} candles", "")]
    return out


def stop_words(s: dict, long: bool) -> str:
    """§6.4's stop in the validated Builder's words."""
    from .levels import NAMES
    side = "under" if long else "above"
    return {"signal_extreme": f"{side} the trigger candle",
            "extreme_n": f"{side} the {s.get('n')}-candle {'low' if long else 'high'}",
            "level": f"{side} {s.get('period')} · {NAMES.get(s.get('level'), s.get('level'))}",
            "share": f"{float(s.get('share') or 0) * 100:g} % {'below' if long else 'above'} the entry"}[s["kind"]]


def target_words(t: dict) -> str:
    from .levels import NAMES
    return f"{t['r']} R" if t["kind"] == "r_multiple" else f"{t['period']} · {NAMES.get(t['level'], t['level'])}"


def fiche(root, ident) -> str:
    """THE FICHE (§6.2)."""
    d = _latest(root, ident)
    name = store.name(root, ident)
    from openinterests.research import manual
    trades = sum(1 for m in manual.read(root) if (m.get("idea") or {}).get("strategy") == ident)
    groups = {}
    for k, v, under in parts(d):
        groups.setdefault(k, []).append(f'<div class="prow"><span class="pk">{h(v)}'
                                         + (f'<small>{h(under)}</small>' if under else "") + "</span></div>")
    lines = "".join(f'<div class="pgh"><span>{h(k)}</span></div><section class="pcard">{"".join(rows)}</section>'
                    for k, rows in groups.items())
    lines += ('<div class="pgh"><span>Size</span></div><section class="pcard"><div class="prow"><span class="pk">'
              'Your risk settings</span></div></section><section class="pcard"><div class="prow"><span class="pk">'
              'Evaluation</span><span class="pv">Not evaluated</span></div>'
              f'<a class="prow" href="/portfolio/journal/?strategy={h(ident)}"><span class="pk">Your trades</span>'
              f'<span class="pv">{trades} ›</span></a></section>')
    head = (f'{_nav("Playbook")}<div class="pbh"><div class="ptitle">{h(name)}</div>'
            f'{switch(ident, ident in store.observed(root))}</div>'
            f'<div class="pbsub">{h(sub(d))}</div>')
    acts = (f'<div class="pbact"><a class="btn wide" href="strategies/{h(ident)}/simple/">Edit</a>'
            f'<a class="btn wide" href="strategies/{h(ident)}/duplicate/">Duplicate</a></div>')
    return f'<div class="pf">{head}{lines}{acts}</div>' + JS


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
    return (f'<div class="pf" id="oisb">'
            f'{_nav("Playbook")}<div class="pbh"><input id="sbname" class="pbname" maxlength="32" placeholder="Name" value="{h(name)}"'
            f' aria-label="Name">{sw}</div>'
            '<div id="sbform"></div><div id="sbsay" class="neg"></div>'
            '<button type="button" class="btn go pbsave" id="sbsave">Save</button></div>'
            f'<script id="sbdata" type="application/json">{payload}</script>{BUILDER_JS}')


def files(root) -> dict:
    """The fiche and the Builder of each simple strategy, and the new strategy's Builder, at their addresses."""
    from .pages import CSS as LIST_CSS
    from openinterests.research.momentum_breakout import profile_page
    LIST_CSS = LIST_CSS + profile_page.CSS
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
function item(part,c,i){var key=c.reading?"r:"+c.reading:"m:"+c.metric,row='<div class="prow sbi" data-part="'+part+'" data-i="'+i+'">'
  +'<div class="sbl">'+sel("what",WHAT,key,"wide")+'<button type="button" class="sbx" data-del="1" aria-label="Remove">×</button></div>'
  +'<div class="sbl">'+sel("window",D.windows,c.window);
  if(!c.reading)row+=sel("op",Object.keys(D.ops).map(function(o){return [o,D.ops[o]];}),c.op)+'<input data-k="value" inputmode="decimal" value="'+esc(c.value)+'">';
  return row+"</div></div>";}
function auto(){if(T)return;var c=(F.context.filter(function(x){return x.reading;})[0]||{}).reading;
  N.value=(c?c+" · ":"")+(F.direction==="long"?"Breakout":"Breakdown");}
function card(rows){return '<section class="pcard">'+rows+"</section>";}
function kv(k,v){return '<div class="prow sbr"><span class="pk">'+k+'</span><span class="sbv">'+v+"</span></div>";}
function draw(){var lo=F.direction==="long",h=card(kv("Side",sel("direction",[["long","Long"],["short","Short"]],F.direction))
    +kv("Unit",sel("unit",[["4h","4H"],["Daily","Daily"]],F.unit)));
  ["context","setup"].forEach(function(part){h+='<div class="pgh"><span>'+(part==="context"?"Context":"Setup")
    +'</span><button type="button" class="sbadd" data-add="'+part+'">+ Add</button></div>'
    +card(F[part].length?F[part].map(function(c,i){return item(part,c,i);}).join("")
      :'<div class="prow"><span class="pk sbnone">'+(part==="context"?"At least one reading or measure":"None")+"</span></div>");});
  h+='<div class="pgh"><span>Trigger</span></div>'+card(kv((F.unit==="4h"?"4H":"Daily")+" close "+(lo?"above the high":"below the low")+" of",
     sel("n",[["20","20 candles"],["55","55 candles"]],F.n)))
   +'<div class="pgh"><span>Plan</span></div>'+card(kv("Entry up to, % "+(lo?"above":"below")+" the close",'<input data-k="entry_pct" inputmode="decimal" value="'+esc(F.entry_pct)+'">')
   +kv("Stop",'<b>'+(lo?"Under":"Above")+" the trigger candle</b>")
   +kv("Target, R",'<input data-k="r" inputmode="decimal" value="'+esc(F.r)+'">')
   +kv("Valid, candles",'<input data-k="candles" inputmode="numeric" value="'+esc(F.candles)+'">')
   +kv("Size","<b>Your risk settings</b>"))
   //: THE PREVIEW (§6.4): the ideas these rules would give at their last close, on the latest data — nothing saved
   +'<div class="pgh"><span>Preview</span><button type="button" class="sbadd" data-preview="1">Show ideas now</button></div>'
   +'<section class="pcard" id="sbprev" hidden></section>';
  Q.innerHTML=h;auto();}
function hm(ms){try{return new Date(ms).toLocaleTimeString("en-GB",{hour:"2-digit",minute:"2-digit",hour12:false});}catch(x){return "";}}
function preview(){var P=document.getElementById("sbprev");P.hidden=false;P.innerHTML='<div class="prow"><span class="pk oi-sk"> </span></div>';
  fetch("/api/strategies/ideas-preview",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
   body:JSON.stringify({fields:F})}).then(function(r){return r.json();}).then(function(j){
   if(j.say){P.innerHTML='<div class="prow"><span class="pk neg">'+esc(j.say)+"</span></div>";return;}
   var u=j.unit==="4h"?"4H":"Daily",at=u+" close "+hm(j.close_ms);
   P.innerHTML=(j.ideas.length?j.ideas.map(function(i){var lo=i.direction==="long";return '<div class="prow"><span class="pk">'+esc(i.coin.replace(/^[a-z]+:/,""))
     +"<small>"+esc(at)+" · "+(lo?"above ":"below ")+esc(i.level_text)+'</small></span><span class="pv '+(lo?"pos":"neg")+'">'+(lo?"Long":"Short")+"</span></div>";}).join("")
     :'<div class="prow"><span class="pk">'+(j.late&&!j.no_signal&&!j.undecided
       ?"The "+esc(at)+" is past its pass<small>Next: "+u+" close "+hm(j.close_ms+(j.unit==="4h"?4:24)*3600000)+"</small>"
       :"No idea at the "+esc(at))+"</span></div>")
     //: ITS COVERAGE (GPT review of UX-I2): each market in one of an idea, no signal, data missing, past its close's pass
     +'<div class="prow"><span class="pk"><small>'+[j.markets+" markets",j.ideas.length+(j.ideas.length===1?" idea":" ideas"),
       j.no_signal+" no signal",j.undecided+" data missing"].concat(j.late?[j.late+" past the close's pass"]:[]).join(" · ")
     +"</small></span></div>";})
  .catch(function(){P.innerHTML='<div class="prow"><span class="pk neg">Not read</span></div>';});}
Q.addEventListener("change",function(e){var k=e.target.dataset.k,v=e.target.value,r=e.target.closest("[data-part]");if(!k)return;
  if(r){var c=F[r.dataset.part][+r.dataset.i];
    if(k==="what"){var w=c.window||"24h";F[r.dataset.part][+r.dataset.i]=v.slice(0,2)==="r:"?{reading:v.slice(2),window:w}
      :{metric:v.slice(2),window:w,op:"above",value:"0"};}else c[k]=v;}else F[k]=v;draw();});
Q.addEventListener("click",function(e){var a=e.target.dataset.add,d=e.target.dataset.del,r=e.target.closest("[data-part]");
  if(e.target.dataset.preview)return preview();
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
.pbsw{flex:none;width:44px;height:26px;border-radius:13px;border:1px solid var(--oi-line2);background:var(--oi-raise);position:relative;cursor:pointer}
.pbsw::after{content:"";position:absolute;top:3px;left:3px;width:18px;height:18px;border-radius:50%;background:var(--oi-sub)}
.pbsw.on{background:rgba(74,222,128,.25);border-color:var(--oi-up)}.pbsw.on::after{left:21px;background:var(--oi-up)}
.pbsw[disabled]{opacity:.4;cursor:default}
.pbh{display:flex;align-items:center;gap:12px;padding-top:12px}.pbh .ptitle{flex:1;min-width:0;padding:0}

.pbsub{margin-top:2px;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.pbname{flex:1;min-width:0;min-height:46px;padding:0 12px;border-radius:10px;border:1px solid var(--oi-line2);background:#0E0E10;
 color:var(--oi-text);font:inherit;font-size:var(--oi-fs-xl);font-weight:600;letter-spacing:-.01em}
.pf .pgh{display:flex;justify-content:space-between;align-items:center}
.pbact{display:flex;gap:8px;margin-top:16px}.pbsave{width:100%;margin-top:16px}#sbsay:not(:empty){margin-top:12px}
.pf a.prow{color:inherit;text-decoration:none}
.pbl .pbrow{align-items:center}.pbl .pbrow a.pk{flex:1;min-width:0;color:inherit;text-decoration:none}
.pbl .pbnew{display:flex;align-items:center;justify-content:center;width:100%;margin-top:16px}.sbnone{color:var(--oi-sub)}
.sbr{align-items:center}.sbr .sbv{display:flex;justify-content:flex-end;flex:none}.sbr .sbv b{font-weight:600}
.sbi{flex-direction:column;align-items:stretch;gap:8px}.sbl{display:flex;gap:8px;align-items:center;min-width:0}
.pf select,.pf .sbv input,.sbl input{min-height:40px;min-width:0;padding:0 34px 0 12px;border-radius:10px;border:1px solid var(--oi-line2);
 background:#0E0E10 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%239A9AA0' stroke-width='2'%3E%3Cpath d='M7 10l5 5 5-5'/%3E%3C/svg%3E") no-repeat right 10px center/16px;
 color:var(--oi-text);font:inherit;font-size:var(--oi-fs-md);-webkit-appearance:none;appearance:none}
.pf .sbv input,.sbl input{width:96px;padding-right:12px;background-image:none;text-align:right;font-variant-numeric:tabular-nums}
.sbl select.wide{flex:1}.sbl select{flex:0 0 auto}
.sbadd,.sbx{flex:none;border:0;background:none;font:inherit;cursor:pointer}.sbadd{color:var(--oi-up);font-size:var(--oi-fs-sm);padding:0}
.sbx{width:40px;height:40px;color:var(--oi-sub);font-size:20px;line-height:1}
</style>"""
