"""MARKETS' GLOBAL FILTERS, THE BAR (cadrage `openinterests-reviews/50-markets-global-filters`, maquettes v7 and D1 – D5
validated by Vincent on 2026-11-09; lot L3).

On a desktop, one row of menus on the line the search held: the asset types (several at once), the columns'
timeframe, the two usual criteria — Volume Perps $ 24h and Open interest $ —, « + Filter » for any other metric,
« Clear »; a criterion's menu is Fomo's « Market Cap ▾ » — All, presets, Min – Max, its period, its source. On a phone,
one « Filters (n) » button and the timeframe; under them, a tag per active filter, removed by its ×; the button opens
one sheet, a draft applied by « Show N markets » — the count live. Every criterion keeps its own period, said in its
chip; the timeframe changes the columns only. Saved on the server (`/api/markets/scope`) with the version it changes;
refused as older, the page takes the setting kept and a toast says « Not saved ».

The server writes the bar (`bar`); the page's script redraws it exactly (`SCRIPT`) from the same scope."""
from __future__ import annotations

from decimal import Decimal

from . import columns as cl
from openinterests.app.ui import h

#: THE USUAL CRITERIA, ALWAYS SHOWN, and their presets (D3, validated): shortcuts, never defaults — the default is All
STANDING = ("volume_usd", "oi")
PRESETS = {"volume_usd": ("1M", "5M", "20M", "100M"), "oi": ("5M", "20M", "100M", "500M")}
DOLLARS = ("oi", "volume_usd", "volume_spot", "spot_cvd", "cvd_perps")
#: A CHIP'S THRESHOLD IN WORDS (M2: « Volume 24h from $5M »; « chiffre exact ou rien » — never « ≥ » before a figure)
SYMBOL = {"at_least": "from ", "above": "above ", "at_most": "up to ", "below": "below "}
CHEV = cl.CHEV
FUNNEL = cl.FUNNEL


def present_types(table: dict) -> list:
    """The asset types the capture holds, Hyperliquid's order: the type menu lists those only."""
    got = {f.get("type") for f in table.values()}
    return [t for t in cl.TYPES[1:] if t in got]


def money(text) -> str:
    """« $5M », « $1.5B »: a typed amount as a chip says it."""
    x = cl.number(text)
    if x is None:
        return str(text)
    #: THE UNIT CHOSEN ON THE ROUNDED VALUE (framing 61, Vincent's small items): never « $1000K »
    units = ((10 ** 12, "T"), (10 ** 9, "B"), (10 ** 6, "M"), (10 ** 3, "K"), (1, ""))
    for i, (unit, word) in enumerate(units):
        if abs(x) >= unit or unit == 1:
            q = (x / unit).quantize(Decimal("0.1"))
            if abs(q) >= 1000 and i:
                unit, word = units[i - 1]
                q = (x / unit).quantize(Decimal("0.1"))
            q = q.normalize()
            return f"${'−' if q < 0 else ''}{abs(q):f}{word}"
    return str(text)


def amount(metric: str, text) -> str:
    if metric in DOLLARS:
        return money(text)
    x = cl.number(text)
    s = f"{x.normalize():f}" if x is not None else str(text)
    #: VOLUME × A MULTIPLE (lot 2, fifth review: « Volume × ≥ 2% » was wrong)
    return s.replace("-", "−") + ("" if metric in ("rsi", "adx") else "×" if metric == "volume_x" else "%")


def label(c: dict, tf: str = "24h") -> str:
    """A criterion's name and THE PERIOD IT IS MEASURED ON, the timeframe chosen above (Vincent, 2026-11-09; metrics
    mandate §0quater.4, 2026-11-11: « sa période doit rester explicite »): « Volume Perps $ 24h », « RSI 14 · 1D »;
    Funding with its unit, a rate's, not a period: « Funding rate %/8h »; a metric without a period, its name alone."""
    m = c["metric"]
    if m == "funding":
        return f'Funding rate {c.get("unit") or "%/yr"}'
    if m == "volume_usd":
        #: THE FLOOR'S MEASURE, ALWAYS 24 HOURS (M2, `columns.crit_window`): « Volume 24h »
        return "Volume 24h"
    w = cl.tf_window(m, tf)
    return cl.METRICS[m]["name"] + ("" if not w else f" · {w}" if m in cl.INDICATORS else f" {w}")


def chip_text(c: dict, tf: str = "24h") -> str:
    v = c["v"]
    said = (f"{amount(c['metric'], v[0])}–{amount(c['metric'], v[1])}" if c["op"] == "between"
            else SYMBOL[c["op"]] + amount(c["metric"], v[0]))
    return f"{label(c, tf)} {said}"


def type_word(types: list) -> str:
    #: « ALL MARKETS » (Vincent, 2026-12-14: « La puce « all », […] tu peux changer le texte pour que ce soit plus explicite »)
    return "All markets" if not types else ", ".join(types) if len(types) <= 2 else f"{types[0]} +{len(types) - 1}"


def bar(scope: dict, fixed: bool = False) -> str:
    """THE BAR, AS THE SCRIPT DRAWS IT (`SCRIPT`, `draw`): the desktop's row and the phone's line — the style shows one or
    the other. The themes are tabs above it (M2, `columns.theme_tabs`); a theme without a timeframe (`fixed`, Trend)
    shows none. A type chosen says itself on a phone too (an Outlook tile's universe seen, not only counted)."""
    scope = scope or {"tf": "24h", "types": [], "where": []}
    types, where, tf = scope.get("types") or [], scope.get("where") or [], scope.get("tf") or "24h"
    by = {c["metric"]: c for c in where}
    #: IN A THEME WITHOUT A TIMEFRAME THE CRITERIA ARE READ ON 24 HOURS (`columns.admit`): their chips say it
    tf = "24h" if fixed else tf
    #: « CLEAR » GIVES THE OPENING'S BAR BACK — the floor (M2) —, offered only when the bar is another
    active = bool(types) or [(c["metric"], c["op"], list(c["v"])) for c in where] != [
        (cl.FLOOR["metric"], cl.FLOOR["op"], list(cl.FLOOR["v"]))]
    tfc = "" if fixed else f'<button type="button" class="gch gtfc" data-g="tf">{h(tf)}{CHEV}</button>'
    typ = f'<button type="button" class="gch{" on" if types else ""}" data-g="types">{h(type_word(types))}{CHEV}</button>'
    row = (typ + tfc + '<span class="gsep"></span>'
           + "".join(f'<button type="button" class="gch{" on" if m in by else ""}" data-g="ed" data-m="{m}">'
                     f'{h(chip_text(by[m], tf) if m in by else label({"metric": m}, tf))}{CHEV}</button>' for m in STANDING)
           + "".join(f'<button type="button" class="gch on" data-g="ed" data-m="{c["metric"]}">{h(chip_text(c, tf))}{CHEV}</button>'
                     for c in where if c["metric"] not in STANDING)
           + '<button type="button" class="gch gadd" data-g="add">+ Filter</button>'
           + ('<button type="button" class="gclr" data-g="clear">Clear</button>' if active else ""))
    n = (1 if types else 0) + len(where)
    #: ON A PHONE, ONE LINE (Trade Ideas mandate §4.1, Vincent 2026-11-12: « on devrait arriver à tenir sur 1 seule
    #: ligne »): the period, the type chosen, the filters as an icon with their number — read and removed in their sheet
    phone = (f'<div class="gfr">{tfc}{typ if types else ""}<button type="button" class="gch gfil{" on" if n else ""}" '
             f'data-g="sheet" aria-label="Filters">{FUNNEL}' + (f"{n}" if n else "") + "</button></div>")
    return f'<div class="gfd">{row}</div><div class="gfm">{phone}</div>'


#: THE BAR'S STYLE, from the product's own components: the type and timeframe menus are the header's drop-down (.dd),
#: active in the column filter's green (.cbtn.on); the menus are the columns' (.cpop), a sheet on a phone
CSS = """
.rhead.gfh{flex-wrap:wrap;align-items:flex-start;gap:10px 12px}.rhead .cap{margin-left:auto;padding-top:8px;white-space:nowrap}
.rhead .cap.late{color:#F0C541}
.gf{flex:1;min-width:0}.gfr,.gfd{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.gfm{display:none}
.gq{flex:none;display:inline-flex;align-items:center;gap:6px;height:34px;width:132px;padding:0 10px;border-radius:10px;
 border:1px solid var(--oi-line2);background:var(--oi-raise);margin-left:auto}
.gq svg{width:15px;height:15px;flex:none;fill:none;stroke:var(--oi-sub);stroke-width:2;stroke-linecap:round}
.gq input{flex:1;min-width:0;background:none;border:0;outline:0;color:var(--oi-text);font:500 var(--oi-fs-sm) 'IBM Plex Sans',system-ui,sans-serif}
.gq input::placeholder{color:var(--oi-dim)}.gq input::-webkit-search-cancel-button{filter:invert(.6)}
.gq:focus-within{border-color:var(--oi-line2)}.rhead .gq+.cap{margin-left:0}
@media(max-width:899px){.rhead.gfh{flex-wrap:wrap;align-items:center;row-gap:6px}.rhead.gfh .gf{flex:0 1 auto;min-width:0}
 .rhead.gfh .gfr{flex-wrap:nowrap}
 .rhead.gfh .cap{order:1;padding-top:0;margin-left:auto}.gfd{display:none}.gfm{display:block}
 /* ONE SEARCH ON A PHONE (M2): the top bar's, which opens any market */
 .rhead.gfh .gq{display:none}}
.gch{flex:none;display:inline-flex;align-items:center;gap:4px;min-height:34px;padding:0 8px 0 12px;border-radius:10px;
 border:1px solid #2A2A30;background:var(--oi-raise);color:var(--oi-soft);font:500 var(--oi-fs-sm) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer;
 white-space:nowrap}
.gch.on{border-color:var(--oi-up);color:var(--oi-up);background:rgba(74,222,128,.08)}.gch.on .chev{stroke:var(--oi-up)}
.gch.gadd{border-style:dashed;background:none;padding:0 12px}
.gch.gview{color:var(--oi-text);border-color:#3A3A40;background:var(--oi-chip)}
.plist .pgrp{margin:8px 0 2px;color:var(--oi-sub);font-size:var(--oi-fs-sm)}.plist .pgrp:first-child{margin-top:0}
.gfil{gap:6px;padding:0 12px}.gfil svg{width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linejoin:round}
.gsep{flex:none;width:1px;height:22px;background:#2A2A30}
.gclr{flex:none;min-height:34px;padding:0 6px;border:0;background:none;color:var(--oi-sub);font:500 var(--oi-fs-sm) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.gtags{display:flex;gap:8px;overflow-x:auto;scrollbar-width:none;margin-top:10px}.gtags::-webkit-scrollbar{display:none}
.gtag{flex:none;display:inline-flex;align-items:center;gap:2px;min-height:32px;padding:0 4px 0 12px;border-radius:16px;
 background:rgba(74,222,128,.10);color:var(--oi-up);font:500 var(--oi-fs-sm) 'IBM Plex Sans',system-ui,sans-serif;white-space:nowrap}
.gtag button{width:28px;height:28px;border:0;background:none;color:var(--oi-up);font-size:var(--oi-fs-lg);line-height:1;cursor:pointer}
.gck button{display:flex;align-items:center;justify-content:space-between;gap:12px}
.gck .ck{color:var(--oi-up);font-weight:600;min-width:14px;text-align:right}
.gsec{padding:4px 0 10px;border-bottom:1px solid var(--oi-chip)}.gsec .pseg{margin-bottom:10px}
.gsec .pseg button{min-height:32px;padding:0 12px}
.gempty{margin:16px;padding:26px 16px;text-align:center;border:1px dashed #2A2A30;border-radius:14px}
.gempty:has(>.ppill){margin:0;padding:10px 16px;border:0;text-align:left}.gempty>.ppill{margin-top:0}
.gempty b{display:block;font-size:var(--oi-fs-lg);font-weight:600;color:var(--oi-text)}
.gempty button{margin-top:12px;min-height:40px;padding:0 16px;border-radius:12px;border:1px solid var(--oi-line2);background:none;color:var(--oi-text);
 font:500 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.chd2 .cmeta{color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.top .nsearch{width:36px;height:36px;border:0;background:none}.top .nsearch svg{width:21px;height:21px}
"""


#: THE BAR'S SCRIPT: it draws the bar exactly as `bar` writes it, opens its menus — the desktop's anchored, the phone's
#: sheet a draft —, applies at once and keeps the scope on the server; a reply older than the last change is dropped
SCRIPT = r"""(function(){
var O=window.oiColumns,G=document.getElementById("oifilters");if(!O||!G)return;
var X=O.ctx(),M=X.M,TF=["1h","4h","24h","7d"],STANDING=["volume_usd","oi"],DOLLARS={oi:1,volume_usd:1,volume_spot:1,spot_cvd:1,cvd_perps:1},
  PRESETS={volume_usd:["1M","5M","20M","100M"],oi:["5M","20M","100M","500M"]},SYM={at_least:"from ",above:"above ",at_most:"up to ",below:"below "},
  CHEV='@CHEV@',FUN='@FUN@',CANDLE={"24h":"1D","7d":"1W"},seq=0;
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#x27;"}[c];});}
function num(t){var s=String(t==null?"":t).trim().replace(/−/g,"-").replace(/[,$%]/g,"");
  var m=/^(-?\d+(?:\.\d+)?)\s*([KMBkmb]?)$/.exec(s);if(!m)return null;return +m[1]*({"":1,K:1e3,M:1e6,B:1e9})[m[2].toUpperCase()];}
function trim(x){var s=(Math.round(x*10)/10).toFixed(1);return s.replace(/\.0$/,"");}
function money(t){var x=num(t);if(x==null)return String(t);var a=Math.abs(x),us=[[1e12,"T"],[1e9,"B"],[1e6,"M"],[1e3,"K"],[1,""]],i=0;
  while(i<4&&a<us[i][0])i++;if(i>0&&Math.round(a/us[i][0]*10)/10>=1000)i--;var u=us[i];
  return "$"+(x<0?"−":"")+trim(a/u[0])+u[1];}
function amount(m,t){if(DOLLARS[m])return money(t);var x=num(t),s=x==null?String(t):String(x);return s.replace("-","−")+(m==="rsi"||m==="adx"?"":m==="volume_x"?"×":"%");}

//: A CRITERION IS MEASURED ON THE TIMEFRAME CHOSEN ABOVE (Vincent, 2026-11-09: « ce qui est mesuré, c'est en fonction
//: du time frame qui est choisi »): its name alone; Funding its unit, a rate's, not a period
function label(c){var m=c.metric;if(m==="funding")return "Funding rate "+(c.unit||"%/yr");if(m==="volume_usd")return "Volume 24h";
  var tf=fixed()?"24h":(S().tf||"24h"),w=!M[m].windows.length?null:m==="volatility"?"1D":(m==="rsi"||m==="adx")?(CANDLE[tf]||tf):tf;
  return M[m].name+(!w?"":(m==="rsi"||m==="adx"||m==="volatility")?" · "+w:" "+w);}
//: A THEME WITHOUT A TIMEFRAME (M2's Trend, `columns.FIXED_VIEWS`): no timeframe chip
function fixed(){return (X.D.fixed||[]).indexOf(O.config().view)>=0;}
//: THE OPENING'S BAR, THE FLOOR ALONE (M2, `columns.FLOOR`): what « Clear » gives back
function floor(){return [JSON.parse(JSON.stringify(X.D.floor))];}
function initial(sc){var w=sc.where||[],f=X.D.floor;return !(sc.types||[]).length&&w.length===1&&w[0].metric===f.metric&&w[0].op===f.op
  &&JSON.stringify(w[0].v)===JSON.stringify(f.v);}
//: THE METRICS UNDER THEIR FAMILY'S NAME, as the column's editor
function grouped(list,attr){var at={};list.forEach(function(m){at[m]=1;});return (X.D.fams||[{name:"",metrics:list}]).map(function(f){
  var ms=f.metrics.filter(function(m){return at[m];});if(!ms.length)return "";return (f.name?'<div class="pgrp">'+esc(f.name)+"</div>":"")
  +ms.map(function(m){return '<button type="button" '+attr+'="'+m+'">'+esc(M[m].name)+"</button>";}).join("");}).join("");}
function chip(c){var v=c.v;return label(c)+" "+(c.op==="between"?amount(c.metric,v[0])+"–"+amount(c.metric,v[1]):SYM[c.op]+amount(c.metric,v[0]));}
function tword(t){return !t.length?"All markets":t.length<=2?t.join(", "):t[0]+" +"+(t.length-1);}
function S(){var c=O.config();return c.scope||{tf:"24h",types:[],where:[]};}
function draw(){var sc=S(),ty=sc.types||[],wh=sc.where||[],tf=sc.tf||"24h",by={},n=(ty.length?1:0)+wh.length;
  wh.forEach(function(c){by[c.metric]=c;});
  var tfc=fixed()?"":'<button type="button" class="gch gtfc" data-g="tf">'+esc(tf)+CHEV+"</button>";
  var typ='<button type="button" class="gch'+(ty.length?" on":"")+'" data-g="types">'+esc(tword(ty))+CHEV+"</button>";
  var row=typ+tfc+'<span class="gsep"></span>'
   +STANDING.map(function(m){return '<button type="button" class="gch'+(by[m]?" on":"")+'" data-g="ed" data-m="'+m+'">'+esc(by[m]?chip(by[m]):label({metric:m}))+CHEV+"</button>";}).join("")
   +wh.filter(function(c){return STANDING.indexOf(c.metric)<0;}).map(function(c){return '<button type="button" class="gch on" data-g="ed" data-m="'+c.metric+'">'+esc(chip(c))+CHEV+"</button>";}).join("")
   +'<button type="button" class="gch gadd" data-g="add">+ Filter</button>'+(!initial(sc)?'<button type="button" class="gclr" data-g="clear">Clear</button>':"");
  G.innerHTML='<div class="gfd">'+row+'</div><div class="gfm"><div class="gfr">'+tfc+(ty.length?typ:"")+'<button type="button" class="gch gfil'+(n?" on":"")+'" data-g="sheet" aria-label="Filters">'+FUN+(n?String(n):"")+"</button></div></div>";}
//: THE TOAST, the asset page's (Vincent, 2026-11-08: the web's standard)
function toast(title,line){var t=document.createElement("div");t.className="oitoast no";t.setAttribute("role","status");
  t.innerHTML="<i></i><div><b>"+esc(title)+"</b><span>"+esc(line||"")+"</span></div>";document.body.appendChild(t);
  setTimeout(function(){t.classList.add("out");setTimeout(function(){t.remove();},400);},7000);}
//: APPLIED AT ONCE, KEPT ON THE SERVER, ONE SAVE AT A TIME (independent review of L3: two quick taps sent the same
//: version, the second refused as « changed elsewhere »): the page shows the last change at once; one request in
//: flight, the next sent with the version the previous one returned — the latest change wins, never lost; refused
//: by another device's newer setting, the kept one is taken back and said; failed, the last kept one
var KEPT=JSON.parse(JSON.stringify(S())),WANT=null,BUSY=false;
//: the setting to come back to is the one shown when a series of saves starts — another device's, brought by the
//: minute's render, included (counter-review of L3: a refusal went back to the page's load, then erased it)
function save(next){if(!BUSY&&!WANT)KEPT=copy();O.setScope(next);draw();WANT=next;if(!BUSY)flush();}
function back(sc,v,title,line){WANT=null;BUSY=false;O.setScope(sc,v);draw();toast(title,line);}
function flush(){var mine=WANT;WANT=null;BUSY=true;
  fetch("/api/markets/scope",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify({tf:mine.tf,types:mine.types,where:mine.where,v:O.config().scope_v})})
  .then(function(r){return r.status===401?null:r.json();})
  //: A VISITOR'S CHANGE ASKS « CONNECT » (UX-B1 decision 14, mockup 00b): the setting kept back, the window opened
  //: AN ACCOUNT'S PAGE WHOSE SESSION ENDED (Codex on 8128e40f): read anew, nothing of the account kept
  .then(function(j){if(!j&&document.documentElement.hasAttribute("data-account"))return location.reload();
    if(!j){WANT=null;BUSY=false;O.setScope(KEPT);draw();close();
      return window.oiWalletLoad(function(){window.oiWallet.open();});}
    if(j.ok){KEPT=j.scope;BUSY=false;if(WANT){O.config().scope_v=j.scope_v;return flush();}O.setScope(j.scope,j.scope_v);draw();return;}
    if(j.stale){KEPT=j.scope;return back(j.scope,j.scope_v,"Not saved","Changed on another page; the setting kept is shown.");}
    back(KEPT,null,"Not saved",j.say||"");})
  .catch(function(){back(KEPT,null,"Not saved","No answer. Try again.");});}
function copy(){return JSON.parse(JSON.stringify(S()));}
var P=null,SC=null;
function close(){if(P){P.remove();P=null;}if(SC){SC.remove();SC=null;}}
function open(anchor,html){close();P=document.createElement("div");P.className="cpop";P.setAttribute("role","dialog");P.innerHTML=html;
  if(window.innerWidth<900||!anchor){SC=document.createElement("div");SC.className="cscrim";SC.onclick=close;document.body.appendChild(SC);
    P.classList.add("sheet");document.body.appendChild(P);return P;}
  var r=anchor.getBoundingClientRect();
  document.body.appendChild(P);var w=P.offsetWidth;
  P.style.top=(window.scrollY+r.bottom+6)+"px";P.style.left=Math.max(8,Math.min(window.scrollX+r.left,window.scrollX+innerWidth-w-8))+"px";return P;}
//: THE TYPES OFFERED: the capture's, and those chosen even when absent from it (independent review of L3: never one
//: dropped without a word)
function present(){var got={},F=O.ctx().F;Object.keys(F).forEach(function(c){if(F[c].type)got[F[c].type]=1;});
  (S().types||[]).forEach(function(t){got[t]=1;});
  return ["Crypto","Stocks","Commodities","Indices","FX","Pre-IPO","Rates"].filter(function(t){return got[t];});}
function typeMenu(a){var ty=S().types||[],all=present();
  var p=open(a,'<div class="ph3">Asset type</div><div class="plist gck">'+["All"].concat(all).map(function(t){var on=t==="All"?!ty.length:ty.indexOf(t)>=0;
    return '<button type="button" data-ty="'+esc(t)+'" class="'+(on?"on":"")+'">'+esc(t)+'<span class="ck">'+(on?"✓":"")+"</span></button>";}).join("")+"</div>");
  p.onclick=function(e){var b=e.target.closest("[data-ty]");if(!b)return;var n=copy(),t=b.dataset.ty,i=(n.types||[]).indexOf(t);n.types=n.types||[];
    if(t==="All")n.types=[];else if(i>=0)n.types.splice(i,1);else n.types.push(t);
    //: every type ticked stays every type ticked — All lets in the markets Hyperliquid does not classify
    n.types=all.filter(function(x){return n.types.indexOf(x)>=0;});save(n);typeMenu(G.querySelector('.gfd [data-g="types"]'));};}
function tfMenu(a){var tf=S().tf||"24h";
  var p=open(a,'<div class="ph3">Timeframe</div><div class="plist gck">'+TF.map(function(t){return '<button type="button" data-tf="'+t+'" class="'+(t===tf?"on":"")+'">'
    +t+'<span class="ck">'+(t===tf?"✓":"")+"</span></button>";}).join("")+"</div>");
  p.onclick=function(e){var b=e.target.closest("[data-tf]");if(!b)return;var n=copy();n.tf=b.dataset.tf;close();save(n);};}
function find(sc,m){var w=sc.where||[];for(var i=0;i<w.length;i++)if(w[i].metric===m)return w[i];return null;}
function seg(m,c){
  if(m==="funding")return '<div class="pl">Unit</div><div class="pseg">'+["%/h","%/8h","%/yr"].map(function(u){return '<button type="button" data-unit="'+u+'" class="'+(u===(c.unit||"%/yr")?"on":"")+'">'+u+"</button>";}).join("")+"</div>";
  return "";}
function vals(m,c){var lo=c.op&&c.op!=="at_most"&&c.op!=="below"?(c.v||[])[0]:"",hi=c.op==="at_most"||c.op==="below"?(c.v||[])[0]:c.op==="between"?(c.v||[])[1]:"",cur=DOLLARS[m]?"$ ":"";
  return '<div class="pvals"><input class="pv" data-m="'+m+'" data-k="lo" inputmode="decimal" placeholder="'+cur+'Min" value="'+esc(lo||"")+'"><span>–</span>'
   +'<input class="pv" data-m="'+m+'" data-k="hi" inputmode="decimal" placeholder="'+cur+'Max" value="'+esc(hi||"")+'"></div>';}
//: THE PRESETS: chips in the phone's sheet; on a desktop a list, All first (maquette s03, validated)
function pre(m,c,has,list){var ps=PRESETS[m]||[];return '<div class="'+(list?"plist gpre":"pchips")+'"><button type="button" data-pre="" data-m="'+m+'" class="'+(has?"":"on")+'">All</button>'
  +ps.map(function(x){var on=has&&c.op==="at_least"&&num(c.v[0])===num(x);return '<button type="button" data-pre="'+x+'" data-m="'+m+'" class="'+(on?"on":"")+'">From '+money(x)+"</button>";}).join("")+"</div>";}
function read(p,m,keep){var lo=p.querySelector('.pv[data-m="'+m+'"][data-k=lo]').value.trim(),hi=p.querySelector('.pv[data-m="'+m+'"][data-k=hi]').value.trim();
  var c=lo&&hi?{metric:m,op:"between",v:[lo,hi]}:lo?{metric:m,op:"at_least",v:[lo]}:hi?{metric:m,op:"at_most",v:[hi]}:null;
  if(c&&keep.unit)c.unit=keep.unit;return c;}
function keepOf(m,c){var o={};if(m==="funding")o.unit=(c&&c.unit)||"%/yr";return o;}
function put(sc,m,c){sc.where=(sc.where||[]).filter(function(x){return x.metric!==m;});if(c)sc.where.push(c);
  sc.where.sort(function(a,b){var ia=STANDING.indexOf(a.metric),ib=STANDING.indexOf(b.metric);return (ia<0?9:ia)-(ib<0?9:ib);});return sc;}
//: A CRITERION'S MENU (desktop): its period or unit, All and the presets applied at once, Min – Max then Save; its source said
function editor(a,m,draft){var c=draft||find(S(),m)||{metric:m},keep=keepOf(m,c),has=!!find(S(),m);
  //: NO SOURCE SAID (Vincent, 2026-12-01: « cache les toujours derrière des i »; the column editor's rule, flow coverage):
  //: a global filter reads the metric's own source — no choice, nothing shown
  var srcs="";
  var p=open(a,'<div class="ph3">'+esc(label(Object.assign({metric:m},keep)))+"</div>"+seg(m,keep)+pre(m,c,has&&!draft,true)+vals(m,c)+srcs
    +'<div class="pfoot"><button type="button" class="pno">Cancel</button><button type="button" class="pgo">Save</button></div>');
  p.oninput=function(){p.querySelectorAll("[data-pre]").forEach(function(b){b.classList.remove("on");});};
  p.onclick=function(e){var b=e.target.closest("[data-pre]");if(b){var c2=b.dataset.pre?Object.assign({metric:m,op:"at_least",v:[b.dataset.pre]},keep):null;close();save(put(copy(),m,c2));return;}
    var u=e.target.closest("[data-unit]");if(u){var d=read(p,m,keep)||{metric:m};d.unit=u.dataset.unit;editor(a,m,d);return;}
    if(e.target.closest(".pno"))return close();if(e.target.closest(".pgo")){var c3=read(p,m,keep);close();save(put(copy(),m,c3));}};}
function adder(a){var used={};(S().where||[]).forEach(function(c){used[c.metric]=1;});
  var list=Object.keys(M).filter(function(m){return STANDING.indexOf(m)<0&&!used[m];});
  var p=open(a,'<div class="ph3">Filter</div><div class="plist">'+grouped(list,"data-pick")+"</div>");
  p.onclick=function(e){var b=e.target.closest("[data-pick]");if(b)editor(a,b.dataset.pick,{metric:b.dataset.pick});};}
//: THE PHONE'S SHEET: every filter in one place, a draft — nothing applied before « Show N markets », the count live
var DR=null;
function sheet(focus){DR={tf:S().tf||"24h",types:(S().types||[]).slice(),where:JSON.parse(JSON.stringify(S().where||[])),keep:{},extra:[]};paint(focus);}
function dcond(m){for(var i=0;i<DR.where.length;i++)if(DR.where[i].metric===m)return DR.where[i];return null;}
function count(){return O.count({tf:S().tf,types:DR.types,where:DR.where});}
function sec(m){var c=dcond(m),k=Object.assign(keepOf(m,c),DR.keep[m]||{});
  return '<div class="gsec" data-sec="'+m+'"><div class="pl">'+esc(label(Object.assign({metric:m},k)))+"</div>"+seg(m,k).replace('<div class="pl">Period</div>',"").replace('<div class="pl">Unit</div>',"")
   +pre(m,c||{},!!c)+vals(m,c||{})+"</div>";}
function paint(focus){var all=present();
  var types='<div class="gsec"><div class="pl">Asset type</div><div class="pchips">'+["All"].concat(all).map(function(t){
    var on=t==="All"?!DR.types.length:DR.types.indexOf(t)>=0;return '<button type="button" data-dty="'+esc(t)+'" class="'+(on?"on":"")+'">'+esc(t)+"</button>";}).join("")+"</div></div>";
  var ms=STANDING.concat(DR.where.map(function(c){return c.metric;}).filter(function(m){return STANDING.indexOf(m)<0;}))
    .concat(DR.extra.filter(function(m){return STANDING.indexOf(m)<0&&!dcond(m);}));
  //: in an asset's pane, the timeframe too — the bar is not there
  var tfs="";
  var p=open(null,'<div class="ph3">Filters</div>'+tfs+types+ms.map(sec).join("")+'<button type="button" class="padd" data-dadd="1">+ Filter</button>'
    +'<div class="pfoot"><button type="button" class="pno" data-dclear="1">Clear</button><button type="button" class="pgo" data-show="1">Show '+count()+" markets</button></div>");
  if(focus){var f=p.querySelector('[data-sec="'+focus+'"]');if(f)p.scrollTop=f.offsetTop-60;}
  p.oninput=function(e){var i=e.target.closest(".pv");if(!i)return;var m=i.dataset.m,c=read(p,m,Object.assign(keepOf(m,dcond(m)),DR.keep[m]||{}));
    put(DR,m,c);p.querySelector("[data-show]").textContent="Show "+count()+" markets";p.querySelectorAll('[data-pre][data-m="'+m+'"]').forEach(function(b){b.classList.remove("on");});};
  p.onclick=function(e){var t=e.target,b=t.closest("[data-dty]");
    if(b){var ty=b.dataset.dty,i=DR.types.indexOf(ty);if(ty==="All")DR.types=[];else if(i>=0)DR.types.splice(i,1);else DR.types.push(ty);paint();return;}
    b=t.closest("[data-pre]");if(b){var m=b.dataset.m,k=Object.assign(keepOf(m,dcond(m)),DR.keep[m]||{});put(DR,m,b.dataset.pre?Object.assign({metric:m,op:"at_least",v:[b.dataset.pre]},k):null);paint(m);return;}
    b=t.closest("[data-unit]");if(b){var m2=b.closest("[data-sec]").dataset.sec,c2=dcond(m2);DR.keep[m2]=DR.keep[m2]||{};
      DR.keep[m2].unit=b.dataset.unit;if(c2)c2.unit=b.dataset.unit;paint(m2);return;}
    if(t.closest("[data-dadd]")){var used={};DR.where.forEach(function(c){used[c.metric]=1;});DR.extra.forEach(function(x){used[x]=1;});
      var list=Object.keys(M).filter(function(m){return STANDING.indexOf(m)<0&&!used[m];});
      var q=open(null,'<div class="ph3">Filter</div><div class="plist">'+grouped(list,"data-dpick")+"</div>");
      q.onclick=function(e2){var z=e2.target.closest("[data-dpick]");if(z){DR.extra.push(z.dataset.dpick);paint(z.dataset.dpick);}};
      //: closing the list goes back to the sheet, its draft kept (independent review of L3)
      if(SC)SC.onclick=function(){paint();};return;}
    if(t.closest("[data-dclear]")){DR.types=[];DR.where=floor();paint();return;}
    b=t.closest("[data-dtf]");if(b){DR.tf=b.dataset.dtf;paint();return;}
    if(t.closest("[data-show]")){var n=copy();n.tf=DR.tf;n.types=DR.types;n.where=DR.where;close();save(n);}};}
G.addEventListener("click",function(e){var b=e.target.closest("[data-g]");if(!b)return;var g=b.dataset.g,n;
  if(g==="types")return typeMenu(b);if(g==="tf")return tfMenu(b);if(g==="ed")return window.innerWidth<900?sheet(b.dataset.m):editor(b,b.dataset.m);
  if(g==="add")return adder(b);if(g==="sheet")return sheet();
  if(g==="clear"){n=copy();n.types=[];n.where=floor();return save(n);}
  if(g==="untype"){n=copy();n.types=[];return save(n);}
  if(g==="unwhere"){return save(put(copy(),b.dataset.m,null));}});
document.addEventListener("keydown",function(e){if(e.key==="Escape")close();});
var Z=document.getElementById("oiempty");if(Z)Z.addEventListener("click",function(e){if(e.target.closest("[data-clear]")){var n=copy();n.types=[];n.where=floor();save(n);}});
//: a tap that redrew a menu left its button detached: never a tap outside
document.addEventListener("click",function(e){if(P&&e.target.isConnected&&!P.contains(e.target)&&!e.target.closest("#oifilters"))close();});
window.oiFilters={draw:draw,sheet:sheet,busy:function(){return BUSY||!!WANT;},
  //: AN OUTLOOK TILE'S UNIVERSE (M2): the asset type chosen as the type menu chooses it, kept
  types:function(t){var n=copy();n.types=t.slice();save(n);},editor:function(m){return editor(G.querySelector('.gfd [data-m="'+m+'"]')||G.querySelector('.gfd [data-g="add"]'),m);},
  typeMenu:function(){return typeMenu(G.querySelector('.gfd [data-g="types"]'));},tfMenu:function(){return tfMenu(G.querySelector('.gfd [data-g="tf"]'));},
  adder:function(){return adder(G.querySelector('.gfd [data-g="add"]'));}};
draw();
})();""".replace("@CHEV@", CHEV.replace("'", "\\'")).replace("@FUN@", FUNNEL)
