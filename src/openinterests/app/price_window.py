"""THE PRICE WINDOW, ONE MECHANISM WHEREVER A PRICE IS CHOSEN (framing 74, the trading screen, lot 3, §4.3: « sa géométrie
est aujourd'hui calculée sur le bloc de droite […] un mécanisme à sortir du bloc, pas du câblage »).

Today's window of the ticket and of the right-hand blocks (manual trade mandate §1.3, lot 2b; reviews/47 R1–R10): its
name and side, « Type a price » and Confirm on top, the field's distance and RR, the proposed levels of the strategy
editor's process (`/api/strategies/assisted`: Fib and its moves, EMA 20/50/200, the period's levels, swings), the
unusable ones folded by their reason; on a phone the unit chosen in it. What it was made of on the right-hand block
alone is now its context (`cx`), given by whoever opens it:

- `coin`, `side` (its title's word), `mv()` (what its levels are measured from), `set` (the prices its RR is computed
  with — else the answer's), `at(o, key)` (what a level gives the position there);
- `unit()` and `onUnit(u)` when a chart chooses its unit (the asset's page) — none, the window chooses its own, its
  unit chips at every width;
- `draw` (`move(f)`, `line(px, name, colour)`) — ITS PREVIEW ON THE CHART, given only when the price is the displayed
  asset's: a position of another market, in the Positions tab or the top bar's list on Markets or Portfolio, opens it
  without one;
- `place(win, phone)` — its geometry: over the trade column of the asset's page, the page on its chart on a phone;
  none, centred on a desktop and a bottom sheet on a phone (`asset_page.CSS`, `.em.pm.full`);
- `confirm(a)` — what Confirm does (`a`: its key, the price — a level's own when one is taken —, the field as typed, the
  level taken, whether typed, the move in use, the button, its line for a refusal, the window); `picked(key, v)` and
  `typed(key, v)` after a level is taken or a price typed; `closed(win)` once it is closed;
- `skin` — ITS DRAWING, the page's own (Portfolio's, framing 107, `portfolio_page.PF_JS`): `cls` its class, `html(o)` its
  parts under the same names, `tag(o)` what its lines say of the price typed, `rows(st, o)` its levels. The draft, the
  levels, the hold and Confirm stay this mechanism's.

A window `line` is a position's line's (`data-line`): the block's own Confirm handlers (`ui.SIGNED_JS`) never take it.
In every page's script (`ui.assets`), beside the signed gestures that use it."""
from __future__ import annotations

SCRIPT = r"""
(function(){
function esc(t){return String(t).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
var UW={"1h":"1H","4h":"4H","1d":"1D"};
//: A PRICE AS EVERY SURFACE WRITES IT (`ui.price_text`) — the chart's own (`market/chart.py`, `oiPrice`); A PAGE WITHOUT A
//: CHART (Markets, Portfolio: a position's line, framing 74, lot 3) the same five significant figures
function price(x){x=+x;var a=Math.abs(x),dec=a?Math.max(0,Math.min(6,4-Math.floor(Math.log10(a)))):2;
  return (x<0?"−":"")+"$"+Math.abs(x).toLocaleString("en-US",{minimumFractionDigits:dec,maximumFractionDigits:dec});}
function pxw(x){return window.oiPrice?oiPrice(x):price(x);}
//: A DAY AS THE CHART'S AXIS READS IT (UTC)
function day(ms){return new Date(+ms).toLocaleDateString("en-US",{month:"short",day:"numeric",timeZone:"UTC"});}
function pctw(v,ref){var x=(+v/(+ref)-1)*100;return (x>0?"+":x<0?"−":"")+Math.abs(x).toFixed(1)+"%";}
//: AN RR ONLY WHILE THE ENTRY LIES BETWEEN THE STOP AND THE TARGET: a stop at or past the entry risks nothing any more, and
//: a ratio there read « RR 6.6 » on a locked gain (found on a position's window, 2026-12-22)
function rrw(e,s,t){if([e,s,t].some(function(x){return x===null||x===undefined||x===""||!isFinite(+x);})||!((+t-(+e))*(+e-(+s))>0))return "";
  return ((+t-(+e))/(+e-(+s))).toFixed(1);}
var INFO='<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"></circle><path d="M12 11v5.5M12 7.6v.1"></path></svg>';
function money(x){var a=Math.abs(x).toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});return (a==="0.00"?"":x<0?"−":"+")+"$"+a;}
//: THE EDITOR'S PROPOSED PRICES, ONE REQUEST FOR THE OPTIONS AND THE REFRESH OF THOSE TAKEN. DEFERRED (`wait`: the
//: pages' share spent — Codex adversarial review of fbefbab2, its request no longer held until the proxy's deadline):
//: asked again after the wait, the series the editor read kept there, until it is answered (a deferred refresh was never
//: asked again: a price taken left unjudged at its unit's close)
function assisted(body){return fetch("/api/strategies/assisted",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
  body:JSON.stringify(body)}).then(function(r){if(!r.ok)throw r.status;return r.json();})
  .then(function(j){return j&&typeof j.wait==="number"?new Promise(function(ok){
    setTimeout(ok,1000*Math.min(60,Math.max(1,j.wait)));}).then(function(){return assisted(body);}):j;});}
//: THE PROPOSED PRICES READ ONCE, SHOWN AT ONCE (Vincent's test, 2026-11-06: « on avait dit de les charger pendant
//: l'ouverture de la page, pas au moment d'afficher la fenêtre »): kept a minute, BY MARKET (framing 74, lot 3: a
//: position of another market opens its own), forgotten at each change of the preparation (`forget`)
var LV={};
function lv(coin,u,mv){var k=coin+"|"+u+"|"+(mv.direction||"")+"|"+(mv.reference||"")+"|"+(mv.entry||"")+"|"+(mv.stop||"")+"|"+(mv.target||""),h=LV[k];
  //: A POSITION'S LEVELS ARE JUDGED FROM THE PRICE NOW: kept a few seconds only (independent review, 2026-11-07)
  if(h&&Date.now()-h.t<(mv.reference==="price"?5000:60000))return h.p;
  var q=assisted(Object.assign({coin:coin,unit:u},mv))
    //: A FAILURE IS NEVER KEPT: the next window asks again
    .then(function(j){if(j&&j.unknown&&j.unknown["*"]&&LV[k]&&LV[k].p===q)delete LV[k];return j;});
  q.catch(function(){if(LV[k]&&LV[k].p===q)delete LV[k];});LV[k]={t:Date.now(),p:q};return q;}
var M=null,CX=null;
//: CLOSED, THE FOCUS BACK ON WHAT OPENED IT (the audit of 2026-12-06: « pas de transfert/restitution explicite du focus ») —
//: its button as drawn now (`back`: the block and the lines are drawn again under an open window), only while the focus
//: is still the window's: never taken from where the trader went meanwhile
function close(){var m=M,c=CX;M=null;CX=null;if(!m)return;var had=m.contains(document.activeElement)||document.activeElement===document.body;
  if(m.oiOff)m.oiOff();m.remove();if(c&&c.closed)c.closed(m);
  var b=had&&m.oiBack&&m.oiBack();if(b&&b.focus)try{b.focus({preventScroll:true});}catch(x){}}
//: A PRICE'S WINDOW (lot 2b): « Type a price », the level chosen, then the assisted prices on its unit — the admissible
//: by proximity, the others greyed with their reason; a choice sets this price alone. ON A PHONE, A SHEET OVER THE LOWER
//: HALF (reviews/47: the chart seen above it, the price drawn on it): its name and × on top, the price typed there with
//: Confirm, the levels under it
function open(btn,key,cx){close();var me=document.createElement("div"),phone=window.innerWidth<900;M=me;CX=cx;
  var K=cx.skin||null;me.className="em pm "+(K?K.cls:"full");me.dataset.key=key;me.setAttribute("role","dialog");if(cx.line)me.setAttribute("data-line",cx.line);
  var label={entry:"Entry",stop:"Stop",target:"Target"}[key],role={entry:"Entry",stop:"Stop loss",target:"Target"}[key];
  //: ITS UNIT: the chart's when a chart chooses it; else its own, the chart's last choice to begin with
  var OWN=null;if(!cx.unit){try{OWN={"15m":"1h","1w":"1d"}[localStorage.getItem("oi.tf")]||localStorage.getItem("oi.tf");}catch(x){}
    if(!UW[OWN])OWN=K&&K.unit||"4h";}
  function unit(){return cx.unit?cx.unit():OWN;}
  //: ON A PHONE THE UNIT IS CHOSEN HERE (D2): the chart's, the same control; on a computer the chart's tabs, beside it —
  //: NO CHART, here at every width
  var chips=phone||!cx.unit?'<div class="seg lvu">'+["1h","4h","1d"].map(function(x){return '<button type="button" data-lu="'+x+'"'
    +(x===unit()?' class="on"':"")+">"+UW[x]+"</button>";}).join("")+"</div>":"";
  //: ONE STANDARD BUTTON (R10, Vincent 2026-11-07: « un standard comme confirm ou Validate »)
  //: THE TITLE, THE FIELD AND CONFIRM STAY ON TOP WHILE THE LIST SCROLLS (Vincent's test, 2026-11-08: « quand je
  //: scrolle vers le bas dans la liste de prix, je n'ai plus accès au bouton Confirm »)
  //: THE PRICE TYPED, DIRECTLY (Vincent, 2026-12-06: « saisie directe Entry/Stop/Target dans ticket avec chart visible,
  //: grand champ décimal […] validation/annulation explicites, suggestions weekly/Fib derrière option »; the audit of
  //: 071404ba: the field left 0 px to its digits under its own « +111.6% · RR 20.4 »): its name, THE FIELD ON ITS OWN
  //: LINE, WHOLE WIDTH; its distance, its RR and what the position gives there on the line under it, never in it;
  //: Cancel and Confirm under them; the proposed levels behind « Levels », closed until asked
  //: AN ORDER NEVER MOVED (`cx.fix`: a « Stop Limit », a « Take Profit Limit »), READ AND REMOVED: its size, its price, how
  //: far it lies from the mark, « Keep » and « Remove » — the field, Confirm and the levels never shown, nothing sent by them
  function frow(k,v){return '<div class="frow"><span>'+k+"</span><b>"+v+"</b></div>";}
  function fixed(){var o={},z,n=function(x){return x.toLocaleString("en-US",{maximumFractionDigits:8});},held=Math.abs(+cx.held||0),v=btn&&btn.dataset.v;
    try{o=JSON.parse(cx.shown||"{}");}catch(x){}z=Math.min(+o.sz||0,held);
    return '<div class="pmtop"><div class="pmh"><h3>'+label+" <em>"+esc(cx.side||"")+'</em></h3><button type="button" class="x" aria-label="Close">×</button></div>'
      +(z?frow("Size",n(z)+" of "+n(held)+" "+esc(String(cx.coin).split(":").pop())):"")+frow(label,esc(pxw(v)))+frow("From mark",'<i class="tz"></i>')
      +'<div class="phold" role="status" hidden><span></span><button type="button" class="pag" hidden>Check again</button></div>'
      +'<div class="pmt"><button type="button" class="pno">Keep '+esc(pxw(v))+"</button></div>"
      +(cx.remove?'<button type="button" class="prm">'+esc(cx.remove.word)+"</button>":"")
      +'</div><div hidden><input class="pin" tabindex="-1"><i class="psay"></i><button type="button" class="pgo" disabled></button>'
      +'<button type="button" class="plv"><i></i></button><div class="plb"><div class="lvl"><div class="g oi-sk"></div></div></div></div>';}
  me.innerHTML=K?K.html({label:label,chips:chips}):cx.fix?fixed():'<div class="pmtop"><div class="pmh"><h3>'+label+" <em>"+esc(cx.side||"")+'</em></h3><button type="button" class="x" aria-label="Close">×</button></div>'
    +'<span class="pfield"><input class="pin" inputmode="decimal" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="done" placeholder="Price" aria-label="'+label+' price"></span>'
    //: TWO LINES UNDER THE FIELD, AS DRAWN (mock-up 1796555864-7b22, GO of 2026-12-06): its distance and RR, then « At
    //: the Target +$x » — each kept even empty, so that a figure come never moves Cancel and Confirm; none of the second
    //: for an Entry
    +'<div class="pinf"><i class="tz"></i></div>'+(key!=="entry"?'<div class="pat"></div>':"")
    +'<div class="psay" aria-live="polite"></div><div class="phold" role="status" hidden><span></span><button type="button" class="pag" hidden>Check again</button></div>'
    +'<div class="pmt"><button type="button" class="pno">Cancel</button><button type="button" class="pgo">Confirm</button></div>'
    //: ITS LEVEL REMOVED (Vincent, 2026-11-29): a discreet link under Confirm, no word beside it — given by whoever
    //: opens it where the relay takes it (`cx.remove`: its word, what it does)
    +(cx.remove?'<button type="button" class="prm">'+esc(cx.remove.word)+'</button>':'')
    //: « LEVELS », A WHOLE ROW, ITS STATE IN WORDS (Vincent on the mock-up, 2026-12-06: « Je ne veux jamais voir ce petit
    //: signe-là de déplier/plier »): « Show » or « Hide » on its right, no chevron
    +'</div><button type="button" class="plv" aria-expanded="false"><span>Levels</span><i>Show</i></button>'
    +'<div class="plb" hidden>'+chips+'<div class="lvl"><div class="g oi-sk blk"></div></div></div>';
  document.body.appendChild(me);
  if(cx.place)cx.place(me,phone,btn);
  var i=me.querySelector(".pin"),tz=me.querySelector(".tz"),D=cx.draw||null,V0="",LVS=false;
  function levels(){return LVS;}
  //: THE FIELD WRITES A PRICE AS THE LIST DOES (« 9.0260 »), without its $ and separators
  function plain(x){return String(pxw(x)).replace(/[$,]/g,"");}
  //: THE WINDOW'S STATE: the answer read, the move in use, the moves' list open, the row taken, the folds open
  var ST={j:null,mi:0,open:false,sel:null,folds:{},rows:[]};
  if(btn&&btn.dataset.v)i.value=plain(btn.dataset.v);V0=i.value;
  //: ITS DRAFT: the field no longer as it opened — what no tap outside, no read failed and no redraw may take away
  function draft(){return i.value!==V0;}me.oiDraft=draft;
  me.oiBack=function(){return btn&&btn.isConnected?btn:cx.back?cx.back():null;};
  function ref(){var j=ST.j||{};return key==="entry"?j.price:(j.ref||j.price);}
  function set(k){var j=ST.j||{},v=(cx.set||j.set||{})[k];return v===undefined||v===null||v===""?null:v;}
  //: THE FIELD SAYS ITS PRICE'S DISTANCE, AND ITS RR ONCE THE TWO OTHER PRICES ARE SET, WHATEVER ITS SOURCE (R5)
  function tag(){var v=((window.oiPlain||String)(i.value)||"").trim();
    if(K)return K.tag({v:v,ok:/^\d*\.?\d+$/.test(v)&&+v>0,win:me,held:!!HOLD});
    //: AND WHAT THE POSITION GIVES THERE (« At the stop −$x »: the loss at a new stop shown before Confirm — R8 §2.1
    //: corrected; Vincent, 2026-11-29), its context's own figure (`at`) when it has one — its levels read or not —, on
    //: its own line under the field (never in it: a long figure covered Confirm)
    //: THE ESTIMATED P&L AT THE PRICE TYPED (Vincent, 2026-12-06: « le P&L estimé au prix saisi, avec signe et devise,
    //: actualisé pendant la saisie […] sans supposer un signe selon le type de champ […] Valeur absente ou invalide : pas
    //: de chiffre trompeur »): its context's own figure (`cx.pnl(price, key)`: a position's average entry and size left,
    //: a ticket's estimated entry and size — a number, or nothing known), gross, said so; a field empty, not a price,
    //: or zero says none
    //: SAID AS THE TICKET SAYS IT (brief of 2026-12-06, C7; R8 §2.1 corrected): « At the Target +$x », « At the stop
    //: −$x », in the window's grey, the exact figure, no phrase beside it; an estimate (its entry the price now, a
    //: Market preparation's) says so by the ⓘ beside its name, never by a word or a sign before the figure
    var pat=me.querySelector(".pat"),ok=!!v&&/^\d*\.?\d+$/.test(v)&&+v>0,x=ok&&key!=="entry"&&cx.pnl?cx.pnl(+v,key):null;
    if(pat){if(x===null||x===undefined||!isFinite(x))pat.textContent="";
      else pat.innerHTML="At the "+(key==="target"?"Target":"stop")+(cx.pnlEst&&cx.pnlEst()?' <button type="button" class="oii" aria-label="More" data-tip="Estimated at the price now">'+INFO+"</button>":"")
        +" <b>"+esc(money(x))+"</b>";}
    if(!ok||!ST.j){tz.textContent="";return;}
    var e=key==="entry"?v:(set("entry")||ST.j.price),rr=key==="entry"?rrw(v,set("stop"),set("target")):key==="stop"?rrw(e,v,set("target")):rrw(e,set("stop"),v);
    tz.textContent=pctw(v,ref())+(rr&&!cx.fix?" · RR "+rr:"");}
  function chartName(o){return o.words.split(" · ").slice(0,2).join(" · ");}
  function mvOf(){var ms=(ST.j||{}).moves||[];return ms[ST.mi]||null;}
  function rowsOf(){var j=ST.j||{},xs=(j[key]||[]).filter(function(o){return !o.fib;});
    if(key==="entry"&&mvOf())xs=xs.concat(mvOf().levels||[]);
    //: ONE ROW PER PRICE (R7: one name, one price), every name at that price on it
    var by=[],seen={};xs.forEach(function(o){var k=o.price+"|"+(o.why||"");if(!seen[k]){seen[k]={o:o,names:[]};by.push(seen[k]);}
      seen[k].names.push(o.label||o.name);});
    var r=+ref();by.sort(function(a,b){return Math.abs(+a.o.price-r)-Math.abs(+b.o.price-r);});return by;}
  //: A ROW TICKED ONLY AT THE PRICE IN THE FIELD (independent review: reopened after its level moved, a level was
  //: ticked by its origin alone — not the price set)
  function chosen(x){if(ST.sel)return ST.sel.o===x.o;var c=((ST.j||{}).chosen||{})[key],v=i.value.trim();
    return !!c&&x.o.words===c&&!x.o.why&&!!v&&+x.o.price===+v;}
  function mvRow(m,k,o){var sh=(ST.j||{}).dir==="short",a=sh?m.high:m.low,b=sh?m.low:m.high,ta=sh?m.t_high:m.t_low,tb=sh?m.t_low:m.t_high;
    return '<button type="button" class="mv'+(o.on?" on":"")+'" data-mi="'+k+'"><span class="mt"><span class="m1">'+esc(pxw(a))+" → "+esc(pxw(b))
      +(m.unit!==unit()?'<span class="tag">'+esc(UW[m.unit]||m.unit)+"</span>":m.latest?'<span class="tag">Latest</span>':"")
      +'</span><span class="m2">'+esc(day(ta))+" → "+esc(day(tb))+'</span></span><span class="sz">'+esc(pctw(b,a))+"</span>"
      +'<span class="cv">'+(o.on&&!o.chev?"✓":o.chev||"")+"</span></button>";}
  function at(o){return cx.at?cx.at(o,key):"";}
  function render(){var L=me.querySelector(".lvl"),j=ST.j||{},html="",why=(j.unknown||{})["*"],ms=j.moves||[];
    if(why)html+='<div class="o off"><span>'+esc(why)+"</span></div>";
    //: THE MOVE ON TOP, ITS LEVELS IN THE ONE LIST (R1, R9); NO MOVE, NO FIB CATEGORY (Vincent's comments, 2026-11-07);
    //: the move in use ticked, its row the press that lists the others — no fold sign (2026-12-06)
    if(key==="entry"&&ms.length){html+='<div class="g">Fib'+(phone?"":" · "+esc(UW[mvOf().unit]||""))+"</div>";
      if(ST.open)html+='<div class="mvl">'+ms.map(function(m,k){return mvRow(m,k,{on:k===ST.mi,chev:""});}).join("")+"</div>";
      else html+=mvRow(mvOf(),ST.mi,{chev:"✓"});}
    ST.rows=rowsOf();var ok=ST.rows.filter(function(x){return !x.o.why;}),off=ST.rows.filter(function(x){return x.o.why;});
    function row(x,k){var on=chosen(x),o=x.o,under=o.why?"":o.rr?"RR "+o.rr:pctw(o.price,ref());
      return '<div class="o lv'+(o.why?" off":"")+(on?" on":"")+'" role="option" data-i="'+k+'" data-pr="'+esc(o.price)+'" data-n="'+esc(o.name)+'"><span>'
        +(on?"✓ ":"")+esc(x.names.join(" · "))+(o.why?"":at(o))+'</span><span class="pc"><b>'+esc(pxw(o.price))+"</b>"
        +(under?'<i class="dz">'+esc(under)+"</i>":"")+"</span></div>";}
    if(K){L.innerHTML=K.rows(ST,{ok:ok,off:off,chosen:chosen});tag();return redraw();}
    if(ok.length||off.length)html+='<div class="g">Levels</div>';
    ok.forEach(function(x){html+=row(x,ST.rows.indexOf(x));});
    //: ONE FOLD PER REASON, ITS REASON ITS TITLE (Vincent's comment, 2026-11-07: « Under/above entry ici, plutôt que
    //: répété de partout »): opened on demand — its state in words, « Show » or « Hide », never a fold sign (Vincent,
    //: 2026-12-06: « Je ne veux jamais voir ce petit signe-là de déplier/plier »)
    var whys=[];off.forEach(function(x){if(whys.indexOf(x.o.why)<0)whys.push(x.o.why);});
    whys.forEach(function(w){var xs=off.filter(function(x){return x.o.why===w;}),open=!!ST.folds[w];
      html+='<div class="os'+(open?" open":"")+'" data-why="'+esc(w)+'"><span>'+esc(w.charAt(0).toUpperCase()+w.slice(1))+" · "+xs.length
        +"</span><span>"+(open?"Hide":"Show")+"</span></div>";if(open)xs.forEach(function(x){html+=row(x,ST.rows.indexOf(x));});});
    L.innerHTML=html;tag();
    //: AT REOPENING, THE LIST ON THE LINE TAKEN (independent review of R9: on a phone, under the half-height sheet's fold)
    var on=L.querySelector(".o.on");if(on&&phone)me.scrollTop+=on.getBoundingClientRect().top-me.getBoundingClientRect().top-me.clientHeight/2;
    redraw();}
  //: WHAT THE CHART SHOWS — ITS CHART ONLY (framing 74, lot 3): the move in use, and the price taken or typed in its
  //: role's colour; THE PRICE ALREADY SET IS ITS OWN LINE ON THE CHART: never drawn twice
  var RC={entry:"#58a6ff",stop:"#F0616D",target:"#3DD68C"};
  function redraw(){if(M!==me||!D)return;var m=mvOf();D.move(LVS?m:null);var v=((window.oiPlain||String)(i.value)||"").trim(),x=ST.sel;
    if(btn&&btn.dataset.v&&+btn.dataset.v===+v)return D.line(null);
    D.line(v,x&&+x.o.price===+v?role+" · "+chartName(x.o):role,RC[key]);}
  me.oiRedraw=function(){if(ST.j)redraw();};me.oiTag=tag;
  i.addEventListener("keydown",function(e){if(e.key==="Enter")me.querySelector(".pgo").click();});
  //: A PRICE TYPED IS DRAWN WHILE IT IS TYPED (R5)
  //: THE FRAME WIDENED AFTER A PAUSE IN THE TYPING (independent review of #1223: « 1 », « 10 », « 100 » jolted it)
  var typing=null;
  i.addEventListener("input",function(){ST.sel=null;ST.typed=true;me.querySelectorAll(".lvl .o.on").forEach(function(o){o.classList.remove("on");});tag();
    clearTimeout(typing);typing=setTimeout(function(){redraw();if(cx.typed)cx.typed(key,i.value.trim());},350);});
  //: POINTED ON A COMPUTER, DRAWN BEFORE IT IS TAKEN (R3, R5); a move pointed drawn, the list left: the move in use again
  me.addEventListener("mouseover",function(e){if(phone||!ST.j||!D)return;var mv=e.target.closest(".mvl [data-mi]");
    if(mv){me.querySelectorAll(".mv.hot").forEach(function(x){x.classList.remove("hot");});mv.classList.add("hot");return D.move(ST.j.moves[+mv.dataset.mi]);}
    var r=e.target.closest(".lv[data-i]:not(.off)");me.querySelectorAll(".lv.pt").forEach(function(x){if(x!==r)x.classList.remove("pt");});
    if(r){r.classList.add("pt");var x=ST.rows[+r.dataset.i];D.line(x.o.price,chartName(x.o),RC[key]);}});
  me.addEventListener("mouseleave",function(){if(ST.j)redraw();});
  me.addEventListener("mouseout",function(e){if(phone||!ST.j||!D)return;var l=e.target.closest(".mvl");
    if(l&&!l.contains(e.relatedTarget)){me.querySelectorAll(".mv.hot").forEach(function(x){x.classList.remove("hot");});D.move(mvOf());}
    var r=e.target.closest(".lv.pt");if(r&&!r.contains(e.relatedTarget)){r.classList.remove("pt");redraw();}});
  //: — ITS ⓘ ANSWERED BY THE PAGE'S OWN TIP (`ui`, the document's click), the window's other presses kept to itself
  me.addEventListener("click",function(e){if(e.target.closest(".oii"))return;e.stopPropagation();
    if(e.target.closest(".pmh .x")||e.target.closest(".pmt .pno"))return close();
    //: THE PROPOSED LEVELS, ASKED (`.plv`): the list, its unit, its move on the chart — closed, the chart keeps the
    //: price typed alone
    var pl=e.target.closest(".plv");if(pl){LVS=!LVS;pl.setAttribute("aria-expanded",LVS?"true":"false");pl.querySelector("i").textContent=LVS?"Hide":"Show";
      me.querySelector(".plb").hidden=!LVS;me.classList.toggle("lvs",LVS);if(cx.place)cx.place(me,phone,btn);if(ST.j)redraw();return;}
    //: « CHECK AGAIN » (`hold`): the window of the same price opened anew on what is shown now, the draft carried
    if(e.target.closest(".pag")){var kept=i.value,again=me.oiAgain;if(!again)return;var w2=again();
      var f2=w2&&w2!==me&&w2.querySelector(".pin");if(f2){f2.value=kept;f2.dispatchEvent(new Event("input",{bubbles:true}));}return;}
    var lu=e.target.closest("[data-lu]");if(lu){if(cx.onUnit)cx.onUnit(lu.dataset.lu);else OWN=lu.dataset.lu;
      me.querySelectorAll("[data-lu]").forEach(function(x){x.classList.toggle("on",x===lu);});return fill(lu.dataset.lu);}
    var mv=e.target.closest("[data-mi]");if(mv){var k=+mv.dataset.mi;
      //: THE MOVES' LIST OPENED ON ITS LINE; A MOVE CHOSEN CLOSES IT, ITS LEVELS IN THE LIST (R1)
      if(!ST.open){ST.open=(ST.j.moves||[]).length>1;return render();}
      if(k!==ST.mi&&ST.sel&&ST.sel.o.fib){ST.sel=null;}ST.mi=k;ST.open=false;return render();}
    var f=e.target.closest(".os[data-why]");if(f){ST.folds[f.dataset.why]=!ST.folds[f.dataset.why];return render();}
    //: A LEVEL TOUCHED IS TAKEN — in the field, ticked, drawn —; Confirm sets it (R5, R10)
    var o=e.target.closest(".lv[data-i]");
    if(o&&!o.classList.contains("off")){ST.sel=ST.rows[+o.dataset.i];i.value=plain(ST.sel.o.price);render();
      if(cx.picked)cx.picked(key,i.value);return;}
    if(e.target.closest(".prm")&&cx.remove)return cx.remove.go(me);
    var go=e.target.closest(".pmt .pgo");if(!go||go.disabled||cx.fix)return;var field=i.value.trim(),v=field;
    //: A LEVEL TAKEN SENDS ITS OWN PRICE
    if(ST.sel&&+ST.sel.o.price===+v)v=ST.sel.o.price;
    return cx.confirm({key:key,value:v,field:field,sel:ST.sel,typed:!!ST.typed,move:mvOf(),go:go,say:me.querySelector(".psay"),win:me});});
  //: THE ANSWER FILLS THE MENU THAT ASKED IT (review of aae5a2a4: Stop's levels filled Target's menu, opened before they
  //: came, and were sent as the Target) — never another, even the same price's menu opened again
  //: THE LAST READ ASKED FILLS THE WINDOW (independent review: 1H then 1D touched on a phone, 1H's answer arriving
  //: last filled the window under 1D)
  var asked=0;
  function fill(u){var L=me.querySelector(".lvl"),my=++asked;L.innerHTML='<div class="g oi-sk blk"></div>';
    lv(cx.coin,u,cx.mv?cx.mv():{}).then(function(j){
    if(M!==me||my!==asked||u!==unit()&&!phone&&!!cx.unit)return;if(!L.querySelector(".oi-sk"))return;
    ST.j=j;ST.mi=0;ST.open=false;ST.folds={};
    //: THE PRICE SET, ITS ROW TICKED (its origin, the move it was taken on first)
    var c=(j.chosen||{})[key];ST.sel=null;render();if(c&&i.value)ST.sel=ST.rows.filter(function(x){return x.o.words===c&&+x.o.price===(window.oiNum||Number)(i.value);})[0]||null;
    if(ST.sel)render();})
    //: AN OLDER READ'S FAILURE NEVER TOUCHES THE WINDOW EITHER (GPT review of bad4cbd5: 1H failing late wrote « Not
    //: read » over 1D's read, whose levels were then ignored)
    .catch(function(){if(my!==asked)return;if(cx.fix&&!K)tz.textContent="N/A";var sk=M===me&&L.querySelector(".oi-sk");if(sk)sk.outerHTML='<div class="o off"><span>Not read</span></div>';});}
  if(K)tag();
  fill(unit());
  //: THE FIELD FOCUSED AT ONCE, ITS PRICE SELECTED (direct typing: the first key replaces it) — not after a drag's
  //: release (`cx.quiet`: a finger lifted from the chart raises no keyboard over it)
  if(!cx.quiet){try{i.focus({preventScroll:true});i.select();}catch(x){}}
  //: CONFIRM HELD WHILE WHAT IT WOULD ACT ON IS NOT KNOWN (the audit of 2026-12-06: a read failed closed the window and
  //: took the draft; « Tant que l'état est inconnu, afficher le motif à proximité et interdire la confirmation. Si la
  //: position, le côté ou le prix de référence changent réellement, désactiver la confirmation et demander une nouvelle
  //: vérification explicite »): `cx.state()` says « unread », « gone », or what the price acts on (its side, its
  //: prices, its size) — read at the opening, then at each `check` (a view or the account drawn, or not read). The
  //: window and its draft stay; the reason beside Confirm, greyed; changed, « Check again » opens it anew
  var S0=cx.state?cx.state():null,HOLD=null;
  //: — THE ACCOUNT NOT READ YET SAYS NO WORD (rule 9: never « not read »; brief of 2026-12-06, §7.4): Confirm greyed at
  //: its place while the page's own loading blur says the state, the draft kept; a reason in words only for a change
  function hold(why,again){HOLD=why;var h=me.querySelector(".phold"),go=me.querySelector(".pgo"),say=why==="unread"?"":why;
    h.hidden=!say;h.firstChild.textContent=say||"";h.querySelector(".pag").hidden=!again;go.disabled=!!why;if(K)tag();
    me.oiAgain=again||null;if(cx.place)cx.place(me,phone,btn);}
  me.oiHeld=function(){return HOLD;};
  me.oiCheck=function(){if(!cx.state)return;var s=cx.state();
    if(s==="unread")return hold("unread");
    if(s==="gone")return hold("No longer available");
    if(S0==="unread"||S0==="gone")S0=s;
    if(s!==S0)return hold(key==="entry"?"Order changed":"Position changed",cx.again||null);
    if(HOLD)hold(null);};
  if(S0==="unread")hold("unread");
  //: A PHONE'S KEYBOARD NEVER COVERS THE FIELD: the sheet sits on the visible part of the screen
  var vv=window.visualViewport;
  function lift(){if(!phone||!vv)return;me.style.bottom=Math.max(0,window.innerHeight-vv.height-vv.offsetTop)+"px";}
  if(vv&&phone){vv.addEventListener("resize",lift);vv.addEventListener("scroll",lift);lift();}
  me.oiOff=function(){if(vv&&phone){vv.removeEventListener("resize",lift);vv.removeEventListener("scroll",lift);}};
  return me;}
//: A REAL TAP OUTSIDE CLOSES IT — never a click a chart's redraw makes itself (its unit's button). CAUGHT FIRST (framing
//: 74, lot 3): the window open is closed before the tap that opens another is handled
//: — NEVER A WINDOW HOLDING A DRAFT, NOR A TAP ON THE CHART (the audit of 2026-12-06: « ferme aussi sur tout clic réel
//: extérieur, y compris si l'on revient au chart pour le manipuler »; Vincent: « brouillon stables », « annulation
//: explicite »): a price typed leaves by Cancel, ×, Escape or its Confirm only; the chart is panned and zoomed under an
//: open window. A window that opens another closes the first (`open`)
function outside(e){if(!M||!e.isTrusted||M.contains(e.target))return false;
  if(e.target.closest&&e.target.closest(".chartbox,#oichart,#oitf,.tfrow"))return false;
  if(M.oiDraft&&M.oiDraft())return false;return true;}
document.addEventListener("click",function(e){if(outside(e))close();},true);
document.addEventListener("keydown",function(e){if(e.key==="Escape"&&M){e.stopPropagation();close();}});
window.oiPriceWindow={open:open,close:close,current:function(){return M;},levels:lv,assisted:assisted,forget:function(){LV={};},money:money,esc:esc,rr:rrw,pct:pctw,price:pxw,
  check:function(){if(M&&M.oiCheck)M.oiCheck();},outside:outside};
})();
"""
