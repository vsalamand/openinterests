"""PROFILE › NOTIFICATIONS, THE PAGE (Notifications framing, reviews 40-notifications rev 2.1; GO Vincent 2026-10-29):
reached from the account menu (`ui.account_menu`), a detail page at /profile/notifications beside Capital and risk.
Three blocks, no explanatory sentence: the opportunity recaps (At each close / At chosen times — the times, each
changed by tapping it, the weekdays, the summary), the strategies in the recaps (a switch each, never their
activation), and what stays immediate. Saved through `/api/profile/notifications` (`web_decide`) into `profile.json`."""
from __future__ import annotations

import json

from openinterests.research import recaps

from openinterests.research.momentum_breakout import profile_page, ui
from openinterests.research.momentum_breakout.portfolio_page import nav as _nav

HREF = "/profile/notifications"

CSS = """<style>
.ntime{display:flex;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid rgba(255,255,255,.06)}
.ntime .nt{flex:1;text-align:left;border:0;background:none;color:#F2F2F0;padding:6px 0;font-size:var(--oi-fs-lg);font-weight:600;
 font-family:inherit;font-variant-numeric:tabular-nums;cursor:pointer}
.ntime .nx{width:36px;height:36px;border-radius:10px;border:1px solid #2A2A2F;background:#141416;color:#9A9A96;font-size:var(--oi-fs-lg);
 cursor:pointer}
.ndays{display:flex;gap:6px;margin:6px 0 2px}.ndays button{flex:1;min-height:36px;border-radius:10px;padding:0;cursor:pointer;
 border:1px dashed #3A3A40;background:transparent;color:#9A9A96;font:500 var(--oi-fs-sm) inherit;font-family:inherit}
.ndays button[aria-pressed=true]{border:1px solid #4A4A52;background:#26262B;color:#F2F2F0}
.nsum{padding:12px 0 14px;font-size:var(--oi-fs-md);color:#9A9A96;font-variant-numeric:tabular-nums}.nadd{margin:12px 0 4px}
.pgh .nin{font-size:var(--oi-fs-sm);color:#C8C8C4}
.prow.sws{align-items:center}.prow .pk.off{color:#7A7A76}
.prow .pk small{display:block;margin-top:2px;color:var(--oi-sub);font-size:var(--oi-fs-sm)}
.sw{flex:none;width:44px;height:26px;border-radius:13px;border:0;background:#2A2A2F;position:relative;padding:0;cursor:pointer}
.sw::after{content:'';position:absolute;top:3px;left:3px;width:20px;height:20px;border-radius:10px;background:#9A9A96}
.sw[aria-checked=true]{background:#1E5C36}.sw[aria-checked=true]::after{left:21px;background:#4ADE80}
.nsave{margin-top:22px}.nsave button{width:100%;min-height:48px;border-radius:12px;border:0;background:#F2F2F0;color:#0B0B0D;
 font-size:var(--oi-fs-md);font-weight:600;font-family:inherit;cursor:pointer}.nsave button[disabled]{background:#1A1A1D;color:#7A7A76}
.nsave .neg{min-height:20px;margin-top:8px;font-size:var(--oi-fs-sm);color:#F87171}
</style>"""

JS = r"""<script>(function(){
var B=document.getElementById("nfstate"),L=document.getElementById("nflayer"),S=JSON.parse(B.dataset.prefs),
  N=JSON.parse(B.dataset.strategies),D=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"],saved=JSON.stringify(S),
  el=function(i){return document.getElementById(i);};
function esc(x){return String(x).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];});}
function summary(){if(S.mode!=="times")return "After each close · every day · Paris";
  var n=S.times.length,ix=S.days.map(function(d){return D.indexOf(d);}),days="";
  if(ix.length<7)days=ix.length>2&&ix[ix.length-1]-ix[0]===ix.length-1?D[ix[0]]+"–"+D[ix[ix.length-1]]:S.days.join(", ");
  return ["Up to "+n+" recap"+(n===1?"":"s")+" a day",days,S.times.join(", "),"Paris"].filter(Boolean).join(" · ");}
function paint(){
  var h='<div class="nseg" role="group"><button type="button" data-m="close" aria-pressed="'+(S.mode==="close")+'">At each close</button>'+
    '<button type="button" data-m="times" aria-pressed="'+(S.mode==="times")+'">At chosen times</button></div>';
  if(S.mode==="times"){h+=S.times.map(function(t,i){return '<div class="ntime"><button class="nt" data-i="'+i+'">'+t+
      '</button><button class="nx" data-x="'+i+'" aria-label="Remove '+t+'">×</button></div>';}).join("")+
    (S.times.length<12?'<button class="pbtn nadd" id="nfadd">+ Add a time</button>':"")+
    '<div class="ndays" role="group">'+D.map(function(d){return '<button type="button" data-d="'+d+'" aria-pressed="'+
      (S.days.indexOf(d)>=0)+'">'+d+'</button>';}).join("")+'</div>';}
  el("nfrec").innerHTML=h+'<div class="nsum">'+esc(summary())+'</div>';
  el("nfstr").innerHTML=N.length?N.map(function(s){var off=S.excluded.indexOf(s.id)>=0;return '<div class="prow sws"><span class="pk'+
    (off?" off":"")+'">'+esc(s.name)+(s.sub?'<small>'+esc(s.sub)+'</small>':"")+'</span><button class="sw" role="switch" data-s="'+esc(s.id)+'" aria-checked="'+!off+
    '" aria-label="'+esc(s.name)+'"></button></div>';}).join(""):'<div class="prow"><span class="pk off">—</span></div>';
  var dirty=JSON.stringify(S)!==saved,ok=S.mode==="close"||(S.times.length>0&&S.days.length>0),b=el("nfsave");
  b.disabled=!dirty||!ok;b.textContent=dirty?"Save":"Saved";
  document.querySelectorAll(".nseg button").forEach(function(x){x.onclick=function(){S.mode=x.dataset.m;
    if(S.mode==="times"&&!S.times.length)S.times=["08:00","18:00"];paint();};});
  document.querySelectorAll(".nt").forEach(function(x){x.onclick=function(){time(+x.dataset.i);};});
  document.querySelectorAll(".nx").forEach(function(x){x.onclick=function(){S.times.splice(+x.dataset.x,1);paint();};});
  document.querySelectorAll(".ndays button").forEach(function(x){x.onclick=function(){var d=x.dataset.d,i=S.days.indexOf(d);
    if(i>=0)S.days.splice(i,1);else S.days=D.filter(function(y){return y===d||S.days.indexOf(y)>=0;});paint();};});
  document.querySelectorAll(".sw").forEach(function(x){x.onclick=function(){var id=x.dataset.s,i=S.excluded.indexOf(id);
    if(i>=0)S.excluded.splice(i,1);else S.excluded.push(id);paint();};});
  if(el("nfadd"))el("nfadd").onclick=function(){time(-1);};}
function close(){L.innerHTML="";document.body.removeAttribute("data-still");}
function time(i){var v=i<0?"":S.times[i];document.body.setAttribute("data-still","");
  L.innerHTML='<div class="scrim" id="nfscrim"></div><div class="sheet" role="dialog" aria-modal="true"><div class="sheeth"><h3>'+
    (i<0?"Add a time":"Change time")+'</h3><button id="nfx" aria-label="Close">×</button></div><div class="sheetb">'+
    '<label for="nft">Paris</label><input id="nft" type="time" step="300" value="'+v+'"><div class="neg" id="nfsay"></div></div>'+
    '<div class="sheetf"><button id="nfok">'+(i<0?"Add":"Change")+'</button></div></div>';
  el("nfscrim").onclick=close;el("nfx").onclick=close;el("nft").focus();
  el("nfok").onclick=function(){var t=el("nft").value,m=/^([01]\d|2[0-3]):([0-5]\d)$/.exec(t),rest=S.times.filter(function(x,j){return j!==i;});
    if(!m||+m[2]%5){el("nfsay").textContent="5-minute steps";return;}
    if(rest.indexOf(t)>=0){el("nfsay").textContent="Already there";return;}
    S.times=rest.concat([t]).sort();close();paint();};}
//: SAVED IS WHAT WAS SENT AND STORED (review of the built Notifications): the request's own snapshot, never the page's
//: state when the answer comes — an edit made meanwhile stays to save
el("nfsave").onclick=function(){var say=el("nfsaysave"),sent=JSON.stringify(S);say.textContent="";
  fetch("/api/profile/notifications",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:sent})
    .then(function(r){return r.json();}).then(function(j){if(!j.ok){say.textContent=j.say||"Not saved";return;}
      saved=sent;paint();}).catch(function(){say.textContent="Not saved";});};
document.addEventListener("keydown",function(e){if(e.key==="Escape")close();});paint();
})();</script>"""


def page(*, prefs: dict, strategies: list) -> str:
    """The page, from the saved preference and the active strategies `[{"id", "name"}]` — the first paint server-side
    (`recaps.summary`), the edits in the page."""
    state = {k: prefs[k] for k in ("mode", "times", "days", "excluded")}
    data = (f'<div id="nfstate" hidden data-prefs="{ui.h(json.dumps(state))}" '
            f'data-strategies="{ui.h(json.dumps(strategies))}"></div>')
    #: REACHED FROM PORTFOLIO › SETTINGS (Portfolio mandate rev. 3 §1.8): its way back there
    #: SETTINGS' FRAME (overall review 52, an ordinary correction authorised by Vincent on 2026-11-10): « ‹ Back » and
    #: the title, as Settings', Risk's and Set my risk's
    body = (profile_page.CSS + CSS + _nav("Settings") + '<div class="pf">'
            f'<div class="ptitle">Notifications</div>{data}'
            '<div class="pgh"><span>Opportunity recaps</span></div>'
            f'<section class="pcard" id="nfrec"><div class="nsum">{ui.h(recaps.summary(prefs))}</div></section>'
            '<div class="pgh"><span>Strategies</span><span class="nin">In recaps</span></div>'
            '<section class="pcard" id="nfstr"></section>'
            '<div class="pgh"><span>Orders and alerts</span></div>'
            '<section class="pcard"><div class="prow"><span class="pk">Orders, fills, protections, alerts</span>'
            '<span class="pv">Immediate</span></div></section>'
            '<div class="nsave"><button id="nfsave" disabled>Saved</button><div class="neg" id="nfsaysave"></div></div>'
            '</div><div id="nflayer"></div>' + JS)
    #: A PAGE OF PORTFOLIO (review of the journeys, 2026-11-12): Portfolio lit, its bottom bar, its tabs at their place
    return ui.shell("Notifications", "Portfolio", body)


def render(root) -> dict:
    """The page's file, at its address, for the every-minute render: the strategies in service, by name — the active
    simple strategies, with their side and unit (Trade Ideas mandate §5.6: their ideas are the recaps' lines), then any
    version still active in the former sense."""
    from openinterests.research import activations, ideas
    from . import store
    try:
        #: THE STRATEGIES FOLLOWED (lot 4): only theirs are notified (`ideas.notify`)
        on = store.following(root)
        strategies = [dict(x) for x in ideas.summaries(root) if x["id"] in on]
    except Exception:                                   # noqa: BLE001 — unread: none listed, the page still served
        strategies = []
    for sid, version in sorted(activations.running(root).items()):
        name = sid
        for read in (lambda: store.name(root, sid), lambda: store.load(root, sid, version)["name"]):
            try:                                        # its name now, else its version's, else its id
                name = read()
                break
            except Exception:                           # noqa: BLE001
                continue
        strategies.append({"id": sid, "name": name})
    return {ui.file_of(HREF): page(prefs=recaps.read(root), strategies=sorted(strategies, key=lambda s: s["name"]))}
