"""PROFILE › NOTIFICATIONS, THE PAGE (Notifications framing, reviews 40-notifications rev 2.1; GO Vincent 2026-10-29):
reached from the account menu (`ui.account_menu`), a detail page at /profile/notifications beside Capital and risk.
Two blocks, no explanatory sentence: the opportunity recaps (At each close / At chosen times — the times, each
changed by tapping it, the weekdays, the summary) and what stays immediate. Saved through `/api/profile/notifications`
(`web_decide`) into `profile.json`.

WHICH STRATEGIES ARE IN THE RECAPS: those followed, nothing else (Vincent, 2026-11-14: « un seul réglage Follow, qui
inclut les récapitulatifs selon les préférences globales. Unfollow retire du Playbook et coupe les notifications, sans
effet sur les idées dans Markets, les ordres ou les positions. ») — the per-strategy « In recaps » switch is gone."""
from __future__ import annotations

import json

from openinterests.ideas import recaps

from openinterests.app import profile_page, ui

HREF = "/profile/notifications"

CSS = """<style>
.ntime{display:flex;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid rgba(255,255,255,.06)}
.ntime .nt{flex:1;text-align:left;border:0;background:none;color:var(--oi-text);padding:6px 0;font-size:var(--oi-fs-lg);font-weight:600;
 font-family:inherit;font-variant-numeric:tabular-nums;cursor:pointer}
.ntime .nx{width:36px;height:36px;border-radius:10px;border:1px solid var(--oi-line2);background:var(--oi-raise);color:var(--oi-sub);font-size:var(--oi-fs-lg);
 cursor:pointer}
.ndays{display:flex;gap:6px;margin:6px 0 2px}.ndays button{flex:1;min-height:36px;border-radius:10px;padding:0;cursor:pointer;
 border:1px dashed var(--oi-field);background:transparent;color:var(--oi-sub);font:500 var(--oi-fs-sm) inherit;font-family:inherit}
.ndays button[aria-pressed=true]{border:1px solid var(--oi-check);background:var(--oi-line2);color:var(--oi-text)}
.nsum{padding:12px 0 14px;font-size:var(--oi-fs-md);color:var(--oi-sub);font-variant-numeric:tabular-nums}.nadd{margin:12px 0 4px}
.nsave{margin-top:22px}.nsave button{width:100%;min-height:48px;border-radius:12px;border:0;background:var(--oi-text);color:var(--oi-bg);
 font-size:var(--oi-fs-md);font-weight:600;font-family:inherit;cursor:pointer}.nsave button[disabled]{background:var(--oi-chip);color:var(--oi-sub)}
.nsave .neg{min-height:20px;margin-top:8px;font-size:var(--oi-fs-sm);color:var(--oi-down)}
</style>"""

JS = r"""<script>(function(){
var B=document.getElementById("nfstate"),L=document.getElementById("nflayer"),S=JSON.parse(B.dataset.prefs),
  D=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"],saved=JSON.stringify(S),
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
  var dirty=JSON.stringify(S)!==saved,ok=S.mode==="close"||(S.times.length>0&&S.days.length>0),b=el("nfsave");
  b.disabled=!dirty||!ok;b.textContent=dirty?"Save":"Saved";
  document.querySelectorAll(".nseg button").forEach(function(x){x.onclick=function(){S.mode=x.dataset.m;
    if(S.mode==="times"&&!S.times.length)S.times=["08:00","18:00"];paint();};});
  document.querySelectorAll(".nt").forEach(function(x){x.onclick=function(){time(+x.dataset.i);};});
  document.querySelectorAll(".nx").forEach(function(x){x.onclick=function(){S.times.splice(+x.dataset.x,1);paint();};});
  document.querySelectorAll(".ndays button").forEach(function(x){x.onclick=function(){var d=x.dataset.d,i=S.days.indexOf(d);
    if(i>=0)S.days.splice(i,1);else S.days=D.filter(function(y){return y===d||S.days.indexOf(y)>=0;});paint();};});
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


#: WHAT STAYS IMMEDIATE — the trader's messages of orders and fills (decision 13 of the Testnet switch, Vincent's: false
#: once no trader sends them, §6.7 — absent from the page served by session without a trader, `for_session`)
IMMEDIATE_BLOCK = ('<div class="pgh"><span>Orders and alerts</span></div>'
                   '<section class="pcard"><div class="prow"><span class="pk">Orders, fills, protections, alerts</span>'
                   '<span class="pv">Immediate</span></div></section>')


def page(*, prefs: dict, immediate: bool = True) -> str:
    """The page, from the saved preference — the first paint server-side (`recaps.summary`), the edits in the page;
    « Orders and alerts » unless `immediate` is False."""
    state = {k: prefs[k] for k in ("mode", "times", "days")}
    data = f'<div id="nfstate" hidden data-prefs="{ui.h(json.dumps(state))}"></div>'
    #: REACHED FROM PORTFOLIO › SETTINGS (Portfolio mandate rev. 3 §1.8): its way back there
    #: SETTINGS' FRAME (overall review 52, an ordinary correction authorised by Vincent on 2026-11-10): « ‹ Back » and
    #: the title, as Settings', Risk's and Set my risk's
    body = (profile_page.CSS + CSS + '<div class="pf"><a class="back" href="portfolio/settings/">‹ Settings</a>'
            f'<div class="ptitle">Notifications</div>{data}'
            '<div class="pgh"><span>Opportunity recaps</span></div>'
            f'<section class="pcard" id="nfrec"><div class="nsum">{ui.h(recaps.summary(prefs))}</div></section>'
            + (IMMEDIATE_BLOCK if immediate else "") +
            '<div class="nsave"><button id="nfsave" disabled>Saved</button><div class="neg" id="nfsaysave"></div></div>'
            '</div><div id="nflayer"></div>' + JS)
    #: A PAGE OF SETTINGS, THE ACCOUNT MENU'S (Vincent, 2026-11-20): its way back to Settings, no Portfolio tab
    return ui.shell("Notifications", "Settings", body)


def render(root) -> dict:
    """The page's file, at its address, for the every-minute render."""
    return {ui.file_of(HREF): page(prefs=recaps.read(root))}


def for_session(root) -> "str | None":
    """NOTIFICATIONS, RENDERED NOW FOR THE REQUEST'S ACCOUNT (Testnet switch, lot B), by the strategy editor's process —
    this package's, which no page of the order path imports: only without a trader (`request.no_trader`; with one, the
    minute's file, the trader's, as before), only for the operator's account, the one whose Telegram the recaps leave to
    (`profile_page.telegram_s`) — None for any other, a visitor, or with a trader. Its chip and risk dot the account's."""
    from openinterests.account import request
    from openinterests.account import files as account_files, profile
    if not request.no_trader():
        return None
    who = account_files.asking(root)
    if not who or not profile_page.telegram_s(root, who):
        return None
    import time
    from . import limits_view
    with ui.account(who, lambda: profile.risk_steps(root)):
        #: QUIET OR HELD (epic-spotting-notifications, S3): the alert banner under the navigation bar
        return limits_view.with_banner(page(prefs=recaps.read(root), immediate=False),
                                       limits_view.for_page(root, who, int(time.time() * 1000), notifications=True))
