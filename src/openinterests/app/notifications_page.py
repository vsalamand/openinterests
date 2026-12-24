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
.pf.nrec{padding-top:24px}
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


def page(*, prefs: "dict | None", immediate: bool = True, card: str = "") -> str:
    """The page, from the saved preference — the first paint server-side (`recaps.summary`), the edits in the page;
    « Orders and alerts » unless `immediate` is False. `card`: the account's Telegram card first (story 7.4); without
    `prefs`, the card alone (no recaps: every account but the operator's)."""
    back = "portfolio/settings/"
    if prefs is None:
        return ui.shell("Notifications", "Settings", ui.account_page("Notifications", card, back=back) + FIRST + CARD_JS)
    state = {k: prefs[k] for k in ("mode", "times", "days")}
    #: THE OPERATOR'S RECAPS UNDER IT, as served (not drawn by framing 107: nobody has them on Mainnet)
    after = (f'<div class="pf nrec"><div id="nfstate" hidden data-prefs="{ui.h(json.dumps(state))}"></div>'
             '<div class="pgh"><span>Opportunity recaps</span></div>'
             f'<section class="pcard" id="nfrec"><div class="nsum">{ui.h(recaps.summary(prefs))}</div></section>'
             + (IMMEDIATE_BLOCK if immediate else "") +
             '<div class="nsave"><button id="nfsave" disabled>Saved</button><div class="neg" id="nfsaysave"></div></div></div>')
    body = (profile_page.CSS + CSS + ui.account_page("Notifications", card, back=back, after=after)
            + '<div id="nflayer"></div>' + JS + (FIRST + CARD_JS if card else ""))
    #: A PAGE OF SETTINGS, THE ACCOUNT MENU'S (Vincent, 2026-11-20): its way back to Settings, no Portfolio tab
    return ui.shell("Notifications", "Settings", body)


# -- the Telegram card (epic-spotting-notifications, story 7.4; mock-ups of framing 95, `notif-*`; COPY.md §3) ----------
TELEGRAM, CONNECT, CONNECTED, RECONNECT = "Telegram", "Connect Telegram", "Connected", "Reconnect"
ALERTS, LAST, REFUSED = "Watchlist alerts", "Last alert", "Refused {time} UTC"
#: THE ALERTS DURING A TRADE, on until switched off (framing 114-trade-alerts; Vincent, 2026-12-24)
TRADES = "Trade alerts"
#: WHICH ALERTS ARE SENT FIRST (`notif.alerts.info`): its title, then the five sort keys
FIRST_TITLE, FIRST_WHAT = "Sent first", "Which alerts are sent first"
FIRST_LINES = ("1. Event types you traded most", "2. Your most profitable markets", "3. Markets you open most",
               "4. Spot moving with the event", "5. Highest open interest")
FIRST = ui.sheet("nfirst", FIRST_TITLE, "".join(f"<p>{ui.h(x)}</p>" for x in FIRST_LINES))
#: THE ALERTS' SWITCH, WRITTEN BY THE DESK (`web_decide.ALERTS_PATH`)
ALERTS_PATH = "/api/profile/alerts"
TG_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="#2AA1F2"/><path d="M6.2 11.7l9.6-3.8'
           'c.5-.2.9.1.8.8l-1.6 7.6c-.1.5-.5.7-.9.4l-2.5-1.8-1.2 1.2c-.1.1-.3.2-.5.2l.2-2.6 4.6-4.2c.2-.2 0-.3-.3-.1l-5.7 3.6'
           '-2.4-.8c-.5-.2-.5-.5.1-.7z" fill="#fff"/></svg>')

#: ONE TAP (SP-REQ-51): the switch written at once, as the answer says; refused, as it was. A switch counts the last alert
#: from now: its line goes, a refusal's stays. BACK FROM TELEGRAM, its rows are read again as the page is seen (framing 107:
#: linked there, the page offered « Connect Telegram » for up to a minute), never over a tap written
#: at any time since the read left: it may have been rendered before that write
CARD_JS = r"""<script>(function(){
var R=document.querySelector(".acol>.arows"),taps=0,busy=0,asked=false;if(!R)return;
R.addEventListener("click",function(e){var g=e.target.closest(".asw");if(!g||g.disabled||busy)return;
  var on=g.getAttribute("aria-checked")!=="true",k=g.dataset.k,l=k==="on"?R.querySelector("[data-last]"):null,was=l&&l.hidden;taps++;busy++;
  function show(v){g.setAttribute("aria-checked",String(v));if(l)l.hidden=was||v===on;}
  show(on);
  fetch("/api/profile/alerts",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify(k==="on"?{on:on}:{trades:on})})
    .then(function(r){return r.json();}).then(function(j){if(!j.ok)show(!on);}).catch(function(){show(!on);}).then(function(){busy--;});});
document.addEventListener("visibilitychange",function(){if(document.visibilityState!=="visible"||asked)return;asked=true;var n=busy?-1:taps;
  fetch(location.href,{cache:"no-store"}).then(function(r){if(!r.ok)throw r.status;return r.text();}).then(function(t){
    var w=new DOMParser().parseFromString(t,"text/html").querySelector(".acol>.arows");
    if(!w||n!==taps||busy||document.querySelector(".cpop")||w.innerHTML===R.innerHTML)return;
    var f=R.contains(document.activeElement);R.innerHTML=w.innerHTML;
    if(f){var b=R.querySelector("a.abt,.asw:enabled");if(b)b.focus({preventScroll:true});}
  }).catch(function(){}).then(function(){asked=false;});});
})();</script>"""


def _when(t_ms: int, now_ms: int) -> str:
    """`notif.last`: « 15:02 », the date before it on another day: « 15 Dec, 15:02 »."""
    from datetime import datetime, timezone
    at = datetime.fromtimestamp(t_ms / 1000, timezone.utc)
    day = "" if at.date() == datetime.fromtimestamp(now_ms / 1000, timezone.utc).date() else f"{at.day} {at:%b}, "
    return f"{day}{at:%H:%M}"


def card(*, linked: "dict | None", on: bool, trades: bool = True, last: "dict | None", href: "str | None", now_ms: int) -> str:
    """TELEGRAM'S ROWS (SP-REQ-49 to SP-REQ-52, SP-REQ-17; drawn by framing 107, group 3): not linked, « Connect
    Telegram », the deep link (`href`; None: no bot name known, the button disabled, never a guessed name); linked,
    « Connected »; the last alert refused, « Reconnect », a new link, in its place; Watchlist alerts, one switch, off and
    dimmed while no chat is linked, Trade alerts another, its own; Last alert, sent or refused, none before the first nor while alerts are off."""
    refused = linked is not None and bool(last) and last["fate"] == "refused"
    if linked is None or refused:
        label, cls = (CONNECT, "abt go") if linked is None else (RECONNECT, "abt")
        act = (f'<a class="{cls}" href="{ui.h(href)}" target="_blank" rel="noopener noreferrer">{ui.h(label)}</a>' if href
               else f'<button type="button" class="{cls}" disabled>{ui.h(label)}</button>')
        act = f'<span class="e">{act}</span>'
    else:
        act = f'<span class="e q">{ui.h(CONNECTED)}</span>'
    on = bool(on) and linked is not None
    info = (f'<button type="button" class="oii" data-sheet="nfirst" data-left aria-label="{ui.h(FIRST_WHAT)}">{ui.ICON_INFO}</button>')

    ids = {"on": ' id="nfal"', "trades": ' id="nftr"'}

    def switch(name, key, value, info=""):
        return ui.account_row(ui.h(name) + info, f'<span class="e"><button type="button" class="asw"{ids.get(key, "")} data-k="{key}" role="switch" '
                              f'aria-label="{ui.h(name)}" aria-checked="{str(value).lower()}"{"" if linked is not None else " disabled"}>'
                              '</button></span>', cls="" if linked is not None else "off")
    rows = (ui.account_row(f'<span class="tgn">{TG_ICON}{ui.h(TELEGRAM)}</span>', act)
            + switch(ALERTS, "on", on, info))
    if refused:
        rows += ui.account_row(ui.h(LAST), f'<span class="e"><b class="neg">{ui.h(REFUSED.format(time=_when(last["t_ms"], now_ms)))}</b>'
                                           f'<small>{ui.h("Telegram: " + last["words"])}</small></span>')
    elif on and last:
        rows += ui.account_row(ui.h(LAST), f'<span class="e">{ui.h(_when(last["t_ms"], now_ms))} UTC</span>').replace(
            '<div class="arow"', '<div class="arow" data-last', 1)
    return rows + switch(TRADES, "trades", bool(trades) and linked is not None)


def card_of(root, address, now_ms: int) -> str:
    """THE ACCOUNT'S CARD FROM ITS OWN FILES (AD-11: the link learnt from `profile.json`, never from Telegram): a new
    link token issued whenever the card offers one (« Connect Telegram », « Reconnect »), the pending one replaced."""
    from openinterests.account import files as account_files
    from openinterests.spotting import limits as lm, link
    folder = account_files.account_root(root, address)
    doc = lm.profile_doc(folder)
    linked = link.linked(root, address, doc)
    last = link.last_of(folder, doc, now_ms) if linked is not None else None
    href = None
    if linked is None or (last and last["fate"] == "refused"):
        bot = link.bot(root)
        href = link.url(bot, link.issue(folder, now_ms)) if bot else None
    followed = str(address).lower() == (lm.followed(root) or "")
    return card(linked=linked, on=link.on(doc, followed=followed), trades=link.trades(doc), last=last, href=href, now_ms=now_ms)


def render(root) -> dict:
    """The page's file, at its address, for the every-minute render."""
    return {ui.file_of(HREF): page(prefs=recaps.read(root))}


def for_session(root, *, now_ms: "int | None" = None) -> "str | None":
    """NOTIFICATIONS, RENDERED NOW FOR THE REQUEST'S ACCOUNT (Testnet switch, lot B), by the strategy editor's process —
    this package's, which no page of the order path imports: only without a trader (`request.no_trader`; with one, the
    minute's file, the trader's, as before). EVERY SIGNED-IN ACCOUNT (story 7.4, SP-REQ-49): its Telegram card; the
    operator's, whose Telegram the recaps leave to (`profile_page.telegram_s`), its recaps under it, as served — None
    for a visitor or with a trader. Its chip and risk dot the account's."""
    from openinterests.account import request
    from openinterests.account import files as account_files, profile
    if not request.no_trader():
        return None
    who = account_files.asking(root)
    if not who:
        return None
    import time
    from . import limits_view
    now_ms = int(time.time() * 1000) if now_ms is None else int(now_ms)
    with ui.account(who, lambda: profile.risk_steps(root)):
        mine = card_of(root, who, now_ms)
        prefs = recaps.read(root) if profile_page.telegram_s(root, who) else None
        #: QUIET OR HELD (epic-spotting-notifications, S3): the alert line under the market banner
        return limits_view.with_notice(page(prefs=prefs, immediate=False, card=mine), root, who, now_ms)
