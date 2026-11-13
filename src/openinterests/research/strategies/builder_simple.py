"""THE BUILDER OF THE FOUR PARTS (Trade Ideas mandate §6.4; Vincent's GO of 2026-11-12: « en reprenant les composants du
Builder déjà validé »): the validated Builder's components (`builder_page`, mockups 42 rev. 4) on a simple strategy —
its top bar (the name, Active, Save), its rail, its sections each with its colour, its cards with their « On » switch,
its « + Add » sheet, its Plan's rows and their sheets, its Check and « Run ». Its Conditions read Data's families,
measures, readings and levels (`readings.MEASURES`, `readings.LEVELS`); the Trigger, a close beyond N candles; the Plan,
§6.4's (`composition`'s kinds). The page posts its fields to the editor (`/api/strategies/<id>/simple`) and its preview
to `/api/strategies/ideas-preview` — the Check (D4): Conditions → Trigger now on what the hourly pass kept, and the ideas
the rules in service produced at the last close."""
from __future__ import annotations

import json
from html import escape as h

from openinterests.research.momentum_breakout import columns, metrics, readings
from openinterests.research.momentum_breakout.portfolio_page import nav

from . import store
from .composition import LEVEL_PERIODS
from .levels import NAMES as LEVEL_NAMES

#: DATA'S FAMILIES, AS DATA SHOWS THEM: each its readings first, then its measures, Price its levels
def families() -> list:
    out = []
    #: IN DATA'S ORDER, PRICE LAST (the asset page's Data, UX-I2): the sheet and the Conditions' groups alike
    for f in sorted(metrics.FAMILIES, key=lambda x: x["id"] == "price"):
        if f["id"] not in readings.MEASURES:
            continue
        out.append({"id": f["id"], "name": f["name"],
                    "readings": [n for n, v in readings.READINGS.items() if v[0] == f["id"]],
                    "measures": [{"id": m, "name": columns.METRICS[m]["name"], "fixed": m in readings.FIXED,
                                  "unit": readings.FIXED.get(m) or ""} for m in readings.MEASURES[f["id"]]],
                    "levels": list(readings.LEVELS) if f["id"] == "price" else []})
    return out


def fields_of(base: "dict | None") -> dict:
    """The Builder's fields from a simple strategy's rules — or the defaults of a new one, its parts empty."""
    out = {"direction": "long", "unit": "4h", "context": [], "setup": [], "n": "20", "entry_pct": "1",
           "stop": {"kind": "signal_extreme"}, "target": {"kind": "r_multiple", "r": "2"}, "candles": "6"}
    if base is None:
        return out
    comp, crit = base["result"]["composition"], base["selection"]["criteria"]

    def item(c):
        on = {} if c.get("enabled") is not False else {"on": False}
        if c["element"] == "m.reading":
            return dict(c["params"], **on)
        if c["element"] == "m.level":
            return dict(level=c["params"]["level"], op=c["comparison"], value=c["values"][0], **on)
        return dict(c["params"], op=c["comparison"], value=c["values"][0], **on)
    s = dict(comp["stop"])
    if s["kind"] == "share":
        s["share"] = f"{float(s['share']) * 100:g}"
    return dict(out, direction=comp["direction"], unit=comp["configuration"]["timeframe"],
                context=[item(c) for c in crit if c.get("role") == "context"],
                setup=[item(c) for c in crit if c.get("role") == "precondition"],
                n=next(c for c in crit if c.get("role") == "setup")["params"].get("n", "20"),
                entry_pct=f"{float(comp['entry']['max_over']) * 100:g}", stop=s, target=dict(comp["target"]),
                candles=comp["validity"]["n"])


def page(root, ident: "str | None", base: "dict | None", *, name: str = "", active: bool = False) -> str:
    data = {"id": ident, "name": name, "active": active, "fields": fields_of(base), "families": families(),
            "windows": list(readings.WINDOWS), "facts": readings.FACTS,
            "levels": LEVEL_NAMES, "periods": list(LEVEL_PERIODS)}
    payload = json.dumps(data).replace("</", "<\\/")
    #: BEING EDITED, NEVER RELOADED BY THE MINUTE (Vincent, 2026-11-13: « le builder saute et ça m'efface la fenêtre de
    #: sélection des conditions »): the marker the site's refresh reads (`builder_page.STILL`)
    from .builder_page import STILL
    return (f'{nav("Playbook")}{STILL}<div class="sbb">'
            '<div class="btop"><div class="brow"><h1 id="bname" role="button" tabindex="0"></h1><div class="bst" id="bstates"></div>'
            '<button class="bbtn pri" id="bsave">Save</button></div>'
            '<p class="bstatus" id="bstatus" role="status" aria-live="polite"></p></div>'
            '<div class="bbody"><nav class="brail" id="brail"></nav><main class="bmain"><div id="bcrit"></div></main>'
            '<aside class="bpv" id="bpv"></aside></div>'
            '<div id="blayer"></div><button class="bsheetbtn" id="bsheet"><span>Check</span><span>⌃</span></button></div>'
            f'<script id="sbdata" type="application/json">{payload}</script>{SCRIPT}')


SCRIPT = r"""<script>(function(){
var D=JSON.parse(document.getElementById("sbdata").textContent),F=D.fields,el=function(x){return document.getElementById(x);};
var NAME=D.name,TYPED=!!D.id,ACTIVE=!!D.active,DIRTY=!D.id,PV=null,BUSY=false;
var C={conditions:"#2DD4BF",context:"#2DD4BF",setup:"#2DD4BF",trigger:"#A78BFA",plan:"#C9C9C4"},T={conditions:"Conditions",context:"Conditions",setup:"Conditions",trigger:"Trigger",plan:"Plan"};
//: THE CONDITIONS BY DATA'S FAMILY (Vincent, 2026-11-13: « Conditions : ce qui doit être vrai, regroupé selon les familles
//: de Data »), Price last as Data shows them; a condition's family, `readings.family_of`'s
var FID={},FNAME={},FORD=[];D.families.forEach(function(f){FNAME[f.id]=f.name;(f.readings||[]).forEach(function(r){FID["r:"+r]=f.id;});
  (f.measures||[]).forEach(function(m){FID["m:"+m.id]=f.id;});});
FORD=D.families.map(function(f){return f.id;}).sort(function(a,b){return (a==="price")-(b==="price");});
function famOf(c){return c.reading?FID["r:"+c.reading]:c.level?"price":FID["m:"+c.metric]||"price";}
var U={"4h":"4H",Daily:"Daily"},SY={above:">",below:"<",at_least:"≥",at_most:"≤"};
var MEAS={},FAM={};D.families.forEach(function(f){f.measures.forEach(function(m){MEAS[m.id]=m;FAM[m.id]=f.name;});f.readings.forEach(function(r){FAM["r:"+r]=f.name;});});
function esc(t){return String(t==null?"":t).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
function lo(){return F.direction==="long";}
function status(t,no){var s=el("bstatus");s.textContent=t||"";s.className="bstatus"+(no?" no":"");}
function changed(){DIRTY=true;PV&&(PV.fresh=false);render();}
function auto(){if(TYPED)return;var c=(F.context.filter(function(x){return x.reading&&x.on!==false;})[0]||{}).reading;
  NAME=(c?c+" · ":"")+(lo()?"Breakout":"Breakdown");}
// ---- the words of a card, of a row --------------------------------------------------------------------------------
function cardWords(c){
  if(c.reading)return [c.reading,c.window+" · "+(D.facts[c.reading]||"")];
  if(c.level)return ["Price vs "+c.level,(c.op==="above"?"above":"below")+" · "+SY[c.op]+" "+c.value+" %"];
  var m=MEAS[c.metric]||{name:c.metric};return [m.name,(m.fixed?(m.unit||"now"):c.window)+" · "+SY[c.op]+" "+c.value];}
function stopWords(){var s=F.stop,side=lo()?"Under":"Above";
  return {signal_extreme:side+" the trigger candle",extreme_n:side+" the "+s.n+"-candle "+(lo()?"low":"high"),
    level:side+" "+s.period+" · "+(D.levels[s.level]||s.level),share:s.share+" % "+(lo()?"below":"above")+" the trigger close"}[s.kind];}
function targetWords(){var t=F.target;return t.kind==="r_multiple"?t.r+" R":t.period+" · "+(D.levels[t.level]||t.level);}
// ---- the sheet, the validated Builder's -----------------------------------------------------------------------------
function sheet(title,body,actions){
  el("blayer").innerHTML='<div class="scrim" id="bscrim"></div><div class="sheet" role="dialog" aria-modal="true" aria-label="'+esc(title)+'">'+
    '<div class="sheeth"><h3>'+esc(title)+'</h3><button class="icon" id="bsx" aria-label="Close">×</button></div><div class="sheetb">'+body+"</div>"+
    (actions?'<div class="sheetf">'+actions.map(function(a,i){return '<button class="bbtn'+(a[2]?" pri":"")+'" data-sa="'+i+'">'+a[0]+"</button>";}).join("")+"</div>":"")+"</div>";
  el("bscrim").onclick=close;el("bsx").onclick=close;
  if(actions)Array.prototype.forEach.call(document.querySelectorAll("[data-sa]"),function(b){b.onclick=actions[+b.dataset.sa][1];});}
function close(){el("blayer").innerHTML="";}
document.addEventListener("keydown",function(e){if(e.key==="Escape")close();});
function seg(name,opts,cur){return '<div class="seg'+(opts.length>3?" many":"")+'" role="group" data-seg="'+name+'">'+opts.map(function(o){
  return '<button type="button" data-v="'+esc(o[0])+'" aria-pressed="'+(String(o[0])===String(cur))+'">'+esc(o[1])+"</button>";}).join("")+"</div>";}
function field(label,inner){return '<div class="field"><label>'+esc(label)+"</label>"+inner+"</div>";}
function segVal(n){var g=document.querySelector('#blayer [data-seg="'+n+'"] [aria-pressed="true"]');return g?g.dataset.v:null;}
function wireSegs(on){Array.prototype.forEach.call(document.querySelectorAll("#blayer [data-seg] button"),function(b){b.onclick=function(){
  Array.prototype.forEach.call(b.parentNode.children,function(x){x.setAttribute("aria-pressed",x===b?"true":"false");});if(on)on();};});}
function num(id){var i=el(id);return i?i.value.trim().replace(",","."):"";}
// ---- a condition: its sheet ----------------------------------------------------------------------------------------
function editCard(part,i,isNew){var c=F[part][i],w=cardWords(c),body="";
  if(c.reading)body=field("Period",seg("w",D.windows.map(function(x){return [x,x];}),c.window));
  else{if(!c.level&&!(MEAS[c.metric]||{}).fixed)body+=field("Period",seg("w",D.windows.map(function(x){return [x,x];}),c.window));
    body+=field("Comparison",seg("op",(c.level?["above","below"]:["above","below","at_least","at_most"]).map(function(o){return [o,SY[o]];}),c.op));
    body+=field(c.level?"Distance, %":"Value",'<input id="bval" class="search" inputmode="decimal" value="'+esc(c.value)+'">');}
  sheet(w[0],body,[["Remove",function(){F[part].splice(i,1);close();auto();changed();}],["Done",function(){
    var v=num("bval");if(!c.reading&&(v===""||isNaN(+v)))return status("Not saved: a number",true);
    var ww=segVal("w"),op=segVal("op");if(ww)c.window=ww;if(op)c.op=op;if(!c.reading)c.value=v;close();auto();changed();},true]]);
  wireSegs();}
// ---- « + Add »: Data's families, each its readings, its measures, its levels -------------------------------------------
function addTo(part){
  var h='<input class="search" id="bq" placeholder="Search" aria-label="Search">';
  D.families.forEach(function(f){var rows="";
    f.readings.forEach(function(r){rows+='<button class="prow" data-add="r:'+esc(r)+'"><span class="pk">'+esc(r)+'</span><span class="pv"><small>'+esc(D.facts[r]||"")+"</small></span></button>";});
    f.measures.forEach(function(m){rows+='<button class="prow" data-add="m:'+m.id+'"><span class="pk">'+esc(m.name)+'</span><span class="pv"><small>'+esc(m.unit||"")+"</small></span></button>";});
    f.levels.forEach(function(l){rows+='<button class="prow" data-add="l:'+esc(l)+'"><span class="pk">Price vs '+esc(l)+"</span></button>";});
    h+='<div class="rsub" data-fam>'+esc(f.name)+'</div><div class="kcardlist rrows">'+rows+"</div>";});
  sheet("Add to "+T[part],h);
  el("bq").oninput=function(){var q=el("bq").value.toLowerCase();Array.prototype.forEach.call(document.querySelectorAll("#blayer [data-add]"),function(b){
    b.hidden=q&&b.textContent.toLowerCase().indexOf(q)<0;});};
  Array.prototype.forEach.call(document.querySelectorAll("#blayer [data-add]"),function(b){b.onclick=function(){var k=b.dataset.add,v=k.slice(2),c;
    c=k[0]==="r"?{reading:v,window:"24h"}:k[0]==="l"?{level:v,op:"above",value:"0"}:{metric:v,window:"24h",op:"above",value:"0"};
    F[part].push(c);close();auto();changed();if(k[0]!=="r")editCard(part,F[part].length-1,true);};});}
// ---- the Plan's sheets ---------------------------------------------------------------------------------------------
function levelFields(x){return field("Period",seg("per",D.periods.map(function(p){return [p,p];}),x.period||"Weekly"))+
  field("Level",seg("lvl",Object.keys(D.levels).map(function(k){return [k,D.levels[k]];}),x.level||(lo()?"prev_low":"prev_high")));}
function editPlan(k){
  if(k==="entry")return sheet("Entry",field("Limit up to, % "+(lo()?"above":"below")+" the trigger's close",'<input id="bval" class="search" inputmode="decimal" value="'+esc(F.entry_pct)+'">'),
    [["Cancel",close],["Done",function(){var v=num("bval");if(v===""||isNaN(+v))return status("Not saved: a number",true);F.entry_pct=v;close();changed();},true]]);
  if(k==="validity")return sheet("Validity",field("Candles of "+U[F.unit],'<input id="bval" class="search" inputmode="numeric" value="'+esc(F.candles)+'">'),
    [["Cancel",close],["Done",function(){var v=num("bval");if(!/^\d+$/.test(v))return status("Not saved: a whole number",true);F.candles=v;close();changed();},true]]);
  if(k==="stop"){var s=F.stop,body=function(kind){return field("Stop",seg("kind",[["signal_extreme","Trigger candle"],["extreme_n","N candles"],["level","Key level"],["share","%"]],kind))+
      (kind==="extreme_n"?field("N candles",'<input id="bval" class="search" inputmode="numeric" value="'+esc(s.n||"10")+'">'):kind==="share"?field("% from the trigger close",'<input id="bval" class="search" inputmode="decimal" value="'+esc(s.share||"3")+'">'):kind==="level"?levelFields(s):"");};
    var draw=function(kind){sheet("Stop",body(kind),[["Cancel",close],["Done",function(){var kk=segVal("kind"),n={kind:kk};
      if(kk==="extreme_n"||kk==="share"){var v=num("bval");if(v===""||isNaN(+v))return status("Not saved: a number",true);n[kk==="share"?"share":"n"]=v;}
      if(kk==="level"){n.level=segVal("lvl");n.period=segVal("per");}F.stop=n;close();changed();},true]]);wireSegs(function(){draw(segVal("kind"));});};
    return draw(s.kind);}
  if(k==="target"){var t=F.target,tb=function(kind){return field("Target",seg("kind",[["r_multiple","R"],["level","Key level"]],kind))+
      (kind==="r_multiple"?field("R",'<input id="bval" class="search" inputmode="decimal" value="'+esc(t.r||"2")+'">'):levelFields(t));};
    var tdraw=function(kind){sheet("Target",tb(kind),[["Cancel",close],["Done",function(){var kk=segVal("kind"),n={kind:kk};
      if(kk==="r_multiple"){var v=num("bval");if(v===""||isNaN(+v))return status("Not saved: a number",true);n.r=v;}else{n.level=segVal("lvl");n.period=segVal("per");}
      F.target=n;close();changed();},true]]);wireSegs(function(){tdraw(segVal("kind"));});};
    return tdraw(t.kind);}
  if(k==="trigger")return sheet("Trigger",field("Close "+(lo()?"above the high":"below the low")+" of",seg("n",[["20","20 candles"],["55","55 candles"]],F.n)),
    [["Cancel",close],["Done",function(){F.n=segVal("n");close();changed();},true]]),wireSegs();}
// ---- the page ------------------------------------------------------------------------------------------------------
function head(sec,n,add){return '<div class="rsech"><h3><i style="background:'+C[sec]+'"></i>'+T[sec]+(n==null?"":' <span class="rn">'+n+"</span>")+"</h3>"+
  (add?'<button class="radd" data-addto="'+sec+'" style="color:'+C[sec]+";border-color:"+C[sec]+'66">+ Add</button>':"")+"</div>";}
function card(part,c,i){var w=cardWords(c),on=c.on!==false;
  return '<div class="kcard r-context'+(on?"":" off")+'" data-card="'+part+":"+i+'" role="button" tabindex="0"><div class="kmid"><div class="knm">'+esc(w[0])+
    '</div><div class="kval">'+esc(w[1])+'</div></div><span class="kstate '+(on?"on":"off")+'">'+(on?"On":"Paused")+
    '</span><button class="sw" role="switch" aria-checked="'+on+'" aria-label="'+esc(w[0])+'" data-cw="'+part+":"+i+'"></button></div>';}
function row(k,label,v,sub,nochev){return '<button class="prow" data-plan="'+k+'"'+(nochev?" disabled":"")+'><span class="pk">'+label+'</span><span class="pv">'+esc(v)+(sub?"<small>"+esc(sub)+"</small>":"")+"</span>"+(nochev?"":'<span class="chev">›</span>')+"</button>";}
function render(){
  el("bname").textContent=NAME||"New strategy";document.title=NAME||"New strategy";
  el("bstates").innerHTML=D.id?'<button class="actsw'+(ACTIVE?" on":"")+'" id="bact" role="switch" aria-checked="'+ACTIVE+'"><span class="sw" aria-hidden="true"></span>'+(ACTIVE?"Active":"Inactive")+"</button>":"";
  el("bsave").disabled=!DIRTY;el("bsave").textContent=DIRTY?"Save":"Saved";el("bsave").className="bbtn"+(DIRTY?" pri":"");
  el("brail").innerHTML=["conditions","trigger","plan"].map(function(s){return '<button data-sec="'+s+'">'+T[s]+"</button>";}).join("");
  var h='<div class="rtf"><span class="rk">Direction</span>'+'<div class="seg rseg" role="group">'+[["long","Long"],["short","Short"]].map(function(o){
    return '<button type="button" data-dir="'+o[0]+'" aria-pressed="'+(F.direction===o[0])+'">'+o[1]+"</button>";}).join("")+"</div></div>";
  //: ONE PART, « CONDITIONS »: the former Context and Setup cards, each kept in its own list (its role unchanged), shown
  //: together under their families; a condition added joins the first
  var all=F.context.map(function(c,i){return ["context",c,i];}).concat(F.setup.map(function(c,i){return ["setup",c,i];}));
  h+='<div class="rsec" id="rsec-conditions">'+head("conditions",all.length,true).replace('data-addto="conditions"','data-addto="context"')+'<div class="rsub">Must be true</div>'+
    (all.length?FORD.map(function(f){var g=all.filter(function(x){return famOf(x[1])===f;});return g.length?'<div class="rfam">'+esc(FNAME[f]||f)+"</div>"+
      g.map(function(x){return card(x[0],x[1],x[2]);}).join(""):"";}).join(""):'<div class="kcard r-context off"><div class="kmid"><div class="kval">At least one reading or measure</div></div></div>')+"</div>";
  h+='<div class="rsec" id="rsec-trigger">'+head("trigger",null,false)+'<div class="rtf"><span class="rk">Timeframe</span><div class="seg rseg" role="group">'+
    ["4h","Daily"].map(function(x){return '<button type="button" data-unit="'+x+'" aria-pressed="'+(F.unit===x)+'">'+U[x]+"</button>";}).join("")+"</div></div>"+
    '<div class="kcardlist rrows r-entry">'+row("trigger",(lo()?"Breakout":"Breakdown"),U[F.unit]+" close "+(lo()?"above the high":"below the low")+" of "+F.n+" candles")+"</div></div>";
  h+='<div class="rsec" id="rsec-plan">'+head("plan",null,false)+'<div class="rsub">Exits and size</div><div class="kcardlist rrows r-plan">'+
    row("entry","Entry","Limit up to "+F.entry_pct+" % "+(lo()?"above":"below")+" the close")+row("stop","Stop",stopWords())+row("target","Target",targetWords())+
    row("validity","Validity",F.candles+" candles")+row("size","Size","Your risk settings",null,true)+'</div></div>';
  el("bcrit").innerHTML=h;panel();wire();}
function wire(){var box=el("bcrit"),each=function(q,f){Array.prototype.forEach.call(box.querySelectorAll(q),f);};
  each("[data-dir]",function(b){b.onclick=function(){if(F.direction!==b.dataset.dir){F.direction=b.dataset.dir;auto();changed();}};});
  each("[data-unit]",function(b){b.onclick=function(){if(F.unit!==b.dataset.unit){F.unit=b.dataset.unit;changed();}};});
  each("[data-addto]",function(b){b.onclick=function(){addTo(b.dataset.addto);};});
  each("[data-cw]",function(b){b.onclick=function(e){e.stopPropagation();var p=b.dataset.cw.split(":"),c=F[p[0]][+p[1]];c.on=c.on===false?true:false;if(c.on)delete c.on;auto();changed();};});
  each("[data-card]",function(r){r.onclick=function(){var p=r.dataset.card.split(":");editCard(p[0],+p[1]);};});
  each("[data-plan]",function(r){r.onclick=function(){editPlan(r.dataset.plan);};});
  Array.prototype.forEach.call(el("brail").querySelectorAll("[data-sec]"),function(b){b.onclick=function(){var t=el("rsec-"+b.dataset.sec);if(t)t.scrollIntoView({behavior:"smooth"});};});}
// ---- the check (D4, Vincent 2026-11-13): Conditions → Trigger now, the markets, the instants; apart, the ideas the rules
// ---- in service really produced at the last close — never presented as the draft's -----------------------------------
function hm(ms){try{return new Date(ms).toLocaleTimeString("en-GB",{hour:"2-digit",minute:"2-digit",hour12:false});}catch(x){return "";}}
var ALL=false;
function nums(o){return '<span class="pass">'+o.hold+' hold</span><span>'+o.no+" don't</span><span class=\"undecidable\">"+o.no_data+" no data</span>";}
function slugOf(c){return c.toLowerCase().replace(/:/g,"-");}
function hmd(ms){var d=new Date(ms),n=new Date();if(d.toDateString()===n.toDateString())return hm(ms);
  try{return d.toLocaleDateString("en-GB",{day:"numeric",month:"short"})+" "+hm(ms);}catch(x){return hm(ms);}}
function produced(P){if(!D.id)return '<small>Not saved: no idea comes from these rules yet</small>';if(!P)return "";
  //: ITS OWN UNIT, THE RULES IN SERVICE'S (independent review of 536b91b2), never the draft's
  var u=P.unit==="4h"?"4H":"Daily",at=u+" close "+hm(P.close_ms),n=(P.ideas||[]).length,
    list=n?n+(n===1?" idea":" ideas")+" · "+P.ideas.map(function(c){return c.replace(/^[a-z]+:/,"");}).join(", "):"no idea",
    lat=P.late?" · "+P.late+(P.late===1?" market":" markets")+" not judged, data late":"";
  var say=!P.active&&P.state==="pending"?"":P.state==="judged"?"Judged at "+hm(P.at_ms)+" · "+list+lat:
    P.state==="judging"?"Judging · "+P.judged+(P.judged===1?" market":" markets")+" so far · "+list+lat+" · until "+hm(P.until_ms):
    P.state==="late"?"Not judged · the data came after "+hm(P.close_ms+75*60000):
    P.state==="pending"?"Judged by "+hm(P.until_ms):"No idea can come from it now · next close "+hm(P.next_ms);
  //: THE OBJECTION (Vincent, 2026-11-13): an idea of the past is the rules' in service then, never the draft's
  var who=(P.version&&P.version!==P.saved)?"From version "+P.version+", before your last save":DIRTY?"From the saved rules, not your changes":"";
  return '<div class="bres bprod"><div class="brh"><b>Ideas of the '+esc(at)+'</b></div>'+(say?"<small>"+esc(say)+"</small>":"")+(who?"<small>"+esc(who)+"</small>":"")+
    (P.active?"":"<small>Inactive: its rules produce no idea</small>")+"</div>";}
function panel(){var h='<div class="bpvh"><h3>Check</h3>'+(PV&&!PV.fresh?'<span class="dir d-wait">Outdated</span>':"")+
  '<button class="bbtn'+(PV&&PV.fresh&&!BUSY?"":" pri")+'" id="brun"'+(BUSY?" disabled":"")+">"+(BUSY?'<span class="spin" aria-hidden="true"></span>Running…':"Run")+"</button>"+
  '<button class="bbtn" id="bpvclose" aria-label="Close the check">×</button></div>';
  if(PV&&PV.say)h+='<p class="bstatus no">'+esc(PV.say)+"</p>";
  else if(PV){var u=PV.unit==="4h"?"4H":"Daily",d=PV.data_ms,c=PV.conditions,t=PV.trigger,close=hm(PV.close_ms);
    h+='<p class="bstatus">Now · data of '+(d?hmd(d[0])+(hmd(d[0])!==hmd(d[1])?"–"+hmd(d[1]):""):"—")+"</p>";
    h+='<div class="bres bstep"><div class="brh"><b>Conditions</b><small>'+PV.markets+" markets over its volume</small></div><div class=\"bnums\">"+nums(c)+"</div></div>";
    h+='<div class="bres bstep"><div class="brh"><b>Trigger</b><small>of the '+c.hold+" · "+u+" close "+esc(close)+'</small></div><div class="bnums">'+nums(t)+"</div></div>";
    if(PV.list.length){var l=ALL?PV.list:PV.list.slice(0,6);
      h+='<div class="blist"><div class="blt">Conditions hold · '+PV.list.length+"</div>"+l.map(function(m){
        var w=m.trigger==="hold"?'<small class="pass">Trigger at '+esc(close)+"</small>":m.trigger==="no"?"<small>No trigger at "+esc(close)+"</small>":'<small class="undecidable">No data at '+esc(close)+"</small>";
        return '<a class="brow2" href="/asset/'+esc(slugOf(m.coin))+'/"><span>'+esc(m.coin.replace(/^[a-z]+:/,""))+"</span>"+w+"</a>";}).join("")+
        (PV.list.length>6&&!ALL?'<button class="bmore" id="bmore">All '+PV.list.length+"</button>":"")+"</div>";}
    h+=produced(PV.produced);}
  el("bpv").innerHTML=h;el("brun").onclick=run;el("bpvclose").onclick=function(){el("bpv").classList.remove("open");};
  if(el("bmore"))el("bmore").onclick=function(){ALL=true;panel();};}
function run(){BUSY=true;panel();fetch("/api/strategies/ideas-preview",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
  body:JSON.stringify({fields:F,id:D.id})}).then(function(r){return r.json();}).then(function(j){BUSY=false;PV=j;PV.fresh=true;ALL=false;panel();})
  .catch(function(){BUSY=false;PV={say:"Not read"};panel();});}
el("bsheet").onclick=function(){el("bpv").classList.add("open");};
// ---- the top bar: the name, Active, Save -----------------------------------------------------------------------------
el("bname").onclick=function(){sheet("Name",field("Name",'<input id="bnamein" class="search" maxlength="32" value="'+esc(NAME)+'">'),[["Cancel",close],["Done",function(){
  var v=el("bnamein").value.trim();if(!v)return;NAME=v;TYPED=true;close();changed();},true]]);};
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("#bact");if(!b)return;var on=ACTIVE;b.disabled=true;
  fetch("/api/strategies/"+D.id+"/"+(on?"unobserve":"observe"),{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:"{}"})
  .then(function(r){return r.json().then(function(j){b.disabled=false;if(r.status!==200)return status(j.say||"Not changed",true);ACTIVE=!!j.observed;render();});})
  .catch(function(){b.disabled=false;status("Not changed",true);});});
el("bsave").onclick=function(){var id=D.id||NAME.toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"").slice(0,40);status("Saving…");
  fetch("/api/strategies/"+id+"/simple",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
   body:JSON.stringify({name:NAME,fields:F,"new":!D.id,auto:!TYPED})}).then(function(r){return r.json().then(function(j){
   if(r.status!==200)return status("Not saved: "+(j.say||"nothing written"),true);location.href="/strategies/"+j.id+"/";});})
  .catch(function(){status("Not saved",true);});};
auto();render();})();</script>"""

CSS = """<style>
.sbb .bstep .brh{display:flex;justify-content:space-between;align-items:baseline;gap:8px}.sbb .bstep .brh small{display:inline;text-align:right}
.sbb .bnums{display:flex;flex-wrap:wrap;gap:12px;margin-top:4px;font-size:var(--oi-fs-sm)}
.sbb .blist{border:1px solid var(--oi-line);border-radius:10px;margin:10px 0;overflow:hidden}
.sbb .blt{padding:8px 12px;font-size:var(--oi-fs-xs);color:var(--oi-sub);border-bottom:1px solid var(--oi-line)}
.sbb .brow2{display:flex;justify-content:space-between;align-items:center;padding:8px 12px;border-bottom:1px solid var(--oi-line);
 color:var(--oi-text);text-decoration:none;font-size:var(--oi-fs-sm)}.sbb .brow2:last-child{border-bottom:0}.sbb .brow2 small{color:var(--oi-sub)}
.sbb .bmore{display:block;width:100%;background:none;border:0;padding:8px 12px;text-align:left;color:var(--oi-blue);font:inherit;
 font-size:var(--oi-fs-xs);cursor:pointer}.sbb .bprod small{margin-top:2px}
.sbb .rfam{font-size:var(--oi-fs-xs);color:var(--oi-sub);margin:12px 0 6px}
.sbb .btop{position:static}.sbb #bname{cursor:pointer}
/* CENTRED ON A DESKTOP, as the account's pages; the name whole, on two lines if it must (never cut) */
.page:has(.sbb){max-width:none}.sbb{max-width:1180px;margin:0 auto}
.sbb .brow{flex-wrap:wrap}.sbb .brow h1{white-space:normal;overflow:visible;text-overflow:clip;flex:1 1 200px}
@media(max-width:899px){.sbb .brow h1{flex-basis:100%}.sbb .brow .bst{margin-left:auto}}
.sbb .prow[disabled]{opacity:1;cursor:default}
.sbb .bpvh h3{flex:1}
.sbb #blayer [data-add] .pk{flex:1 1 auto;width:auto;min-width:0;white-space:nowrap;color:var(--oi-text)}.sbb #blayer [data-add] .pv{flex:0 1 auto}
</style>"""
