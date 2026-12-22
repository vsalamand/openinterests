"""THE CONNECT WINDOW AND THE WALLET'S WATCH — plan A5 (wallet connection), lot L2, variant (a) `wagmi`; beta Mainnet
mandate rev. 3 §4.2, §5; mockups UX-B1 v3 02b (Connect) and 02c (no wallet).

One file, `oi-wallet.js`, public, loaded on demand by `oi.js` (`ui.LIVE_JS`): at a visitor's first « Connect », and on
every page of a session (the wallet is listened to). Its head is the wagmi library built once and committed
(`vendor/wagmi.js`, `scripts/wallet/build.sh`); its tail is this module's script:

- **Connect** — our dialog (`.psheet`): the wallets the browser announces (EIP-6963), else « Browser wallet » for a lone
  `window.ethereum`, else the three « Install ↗ ». A wallet chosen: connect (its account prompt), the wallet's chain if
  the sign-in accepts it — else a switch to Ethereum asked —; THIS BROWSER'S SESSION PAUSED for that address and chain
  resumed, no signature (`resume`, Vincent 2026-11-19: « un sign out sur Hyperliquid ne conduit pas à une nouvelle
  signature lors de la reconnexion suivante ») — else the server's EIP-4361 message signed (`personal_sign`), the
  server verifies and opens the session; the same address is loaded again. Refused (4001): the row comes back, nothing
  said; any other failure: « Not signed in ».
- **The watch**, on a page of a session: another account, another chain, the wallet's disconnect, the wallet retained
  gone — the page is masked at once, then the session paused (`signout` with the address the page showed, its answer
  awaited under the mask; a failure stays masked, never reloads), then the same address loaded again. A locked wallet
  (no account, the site's permission kept) stays masked and inert until the same address comes back, without a new
  signature — when the wallet says it is locked: MetaMask's lock is invisible to the site (trial of 2026-11-17: its
  account still returned, no event), the page stays as it is and any signature asks the wallet's password.
- **Sign out**, the account menu's row and Settings': the same ordered pause, then the Home (the default page, Vincent
  2026-12-02) — never the page again, an account's page opening Connect by itself for a visitor (scene S-A,
  2026-11-19). **« Disable trading »**, Settings' row (trading plan, lot L6): the agent replaced by the main wallet, this browser's key erased, then the session CLOSED
  (`close`): the next connection signs.
- **The session in the browser** (lot L3): told by another tab that a session opened or closed (`BroadcastChannel`), or
  restored from the browser's cache, a page is masked and asks the session — another account's, or none: reloaded.
  Only the page on top listens; a frame of ours is masked with it. At a page's start, the wallet's chain is compared
  with the session's. Each press says the account its page was drawn for (`ui.LIVE_JS`): the server refuses another's.

Nothing of an address is written in the browser's storage: only the wallet's id (`oi.wallet`, its EIP-6963 rdns)."""
from __future__ import annotations

import functools
from pathlib import Path

FILE = "oi-wallet.js"
VENDOR = Path(__file__).with_name("vendor") / "wagmi.js"

WALLET_JS = r"""
(function(){if(window.oiWallet||!window.oiWagmi)return;
var W=window.oiWagmi,C=null,KEY="oi.wallet",ACCEPTED=[1,42161,999,8453],H=document.documentElement;
var CH=window.BroadcastChannel?new BroadcastChannel("oi.session"):null;
var INSTALL=[["Rabby","https://rabby.io/","#7084FF"],["MetaMask","https://metamask.io/download/","#F6851B"],
  ["Phantom","https://phantom.com/download","#AB9FF2"]];
function cfg(){return C||(C=W.config());}
(function(){var s=document.createElement("style");s.textContent=
  ".psheet.oiconn .scrim{z-index:200;background:rgba(0,0,0,.6);-webkit-backdrop-filter:blur(2px);backdrop-filter:blur(2px)}"+
  ".psheet.oiconn .pbox{z-index:201;padding:20px 24px 24px;box-shadow:0 24px 60px rgba(0,0,0,.6);color:var(--oi-text)}"+
  "@media (min-width:900px){.psheet.oiconn .pbox{width:440px;box-sizing:border-box}}"+
  ".oiconn .whd{display:flex;align-items:center;justify-content:center;position:relative;min-height:32px;margin-bottom:14px}"+
  ".oiconn .whd b{font-size:var(--oi-fs-lg);font-weight:600}"+
  ".oiconn .x{position:absolute;right:-6px;top:0;width:32px;height:32px;border:0;background:none;color:var(--oi-sub);font-size:20px;line-height:1;cursor:pointer}"+
  ".oiconn .wrow{display:flex;align-items:center;gap:12px;width:100%;min-height:52px;margin-top:8px;padding:0 14px;box-sizing:border-box;"+
  "border:1px solid var(--oi-line2);border-radius:12px;background:var(--oi-panel);color:var(--oi-text);font:500 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;"+
  "text-align:left;text-decoration:none;cursor:pointer}"+
  ".oiconn .wrow:disabled{cursor:default}.oiconn .wrow:active{opacity:.65}"+
  ".oiconn .wrow i,.oiconn .wrow img{flex:none;width:26px;height:26px;border-radius:8px}"+
  ".oiconn .wrow .wn{flex:1}.oiconn .wrow .wi{color:var(--oi-sub);font-size:var(--oi-fs-sm)}"+
  ".oiconn .wrow .oisp{margin:0}"+
  "html.oi-closed .page,html.oi-closed .top .achip,html.oi-closed .cpop,html.oi-closed .cscrim,html.oi-closed body>iframe{visibility:hidden}"+
  ".oien .erows{border-top:1px solid var(--oi-line)}.oien .erows div{display:flex;justify-content:space-between;align-items:center;"+
  "gap:12px;min-height:44px;border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-md)}.oien .erows b{font-weight:600}"+
  ".oien .ebtn{display:flex;gap:10px;margin-top:18px}.oien .ebtn .btn{flex:1}"+
  "@media (max-width:899px){.psheet.oien .pbox{padding-left:16px;padding-right:16px}}"+
  ".oien .erev{display:block;margin-top:14px;text-align:center;color:var(--oi-soft);font-size:var(--oi-fs-sm);text-decoration:none}";
  document.head.appendChild(s);})();
function toast(t){if(window.oiUI&&window.oiUI.toast)window.oiUI.toast(false,t,"");}
function post(path,body){return fetch(path,{method:"POST",cache:"no-store",credentials:"same-origin",
  headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify(body)});}
//: A WALLET'S ERROR CODE, wherever wagmi or viem put it (the error, its cause)
function code(e){for(var i=0;e&&i<5;i++,e=e.cause){if(typeof e.code==="number")return e.code;}return null;}
function keep(id){try{localStorage.setItem(KEY,id);}catch(x){}}
function kept(){try{return localStorage.getItem(KEY);}catch(x){return null;}}
//: THE KEYS' MARK (`oi.gen`, `ui.LIVE_JS`) as it stands, and put back as it stood
function marks(){try{return [localStorage.getItem("oi.gen"),sessionStorage.getItem("oi.gen")];}catch(x){return null;}}
function unmark(m){if(!m)return;try{[localStorage,sessionStorage].forEach(function(st,i){
  if(m[i]===null)st.removeItem("oi.gen");else st.setItem("oi.gen",m[i]);});}catch(x){}}

// -- Connect ---------------------------------------------------------------------------------------------------------
var M=null,BUSY=false,UNW=null;
//: CLOSED OVER A PERSONAL PAGE'S EMPTY FRAME (`ui.connect_page`, `data-oi-arrive`; the whole-product review of
//: 2026-11-21: an empty black page left): nothing to show without a session — the Home, the default page
function shut(){if(!M||BUSY)return;M.remove();M=null;if(UNW){UNW();UNW=null;}document.removeEventListener("keydown",esc);
  if(H.hasAttribute("data-oi-arrive"))location.replace("/home/");}
function esc(e){if(e.key==="Escape")shut();}
//: THE WALLETS TO LIST: those announced (EIP-6963, one row per rdns, the first), else the lone window.ethereum as
//: « Browser wallet », else none
function wallets(){var seen={},out=[],plain=null;W.getConnectors(cfg()).forEach(function(c){
    if(c.id==="injected"){plain=c;return;}
    if(c.type!=="injected"||seen[c.id])return;seen[c.id]=1;out.push(c);});
  if(!out.length&&plain&&window.ethereum)out.push({oiPlain:true,c:plain,id:"injected",name:"Browser wallet"});
  return out;}
function icon(src){if(typeof src==="string"&&/^data:image\//.test(src)){var g=document.createElement("img");g.alt="";g.src=src;return g;}
  var i=document.createElement("i");i.style.background="var(--oi-chip)";return i;}
function draw(){if(!M||BUSY)return;var L=M.querySelector(".wlist");L.textContent="";var ws=wallets();
  if(!ws.length){INSTALL.forEach(function(w){var a=document.createElement("a");a.className="wrow";a.href=w[1];a.target="_blank";
      a.rel="noopener noreferrer";var i=document.createElement("i");i.style.background=w[2];a.appendChild(i);
      var n=document.createElement("span");n.className="wn";n.textContent=w[0];a.appendChild(n);
      var t=document.createElement("span");t.className="wi";t.textContent="Install ↗";a.appendChild(t);L.appendChild(a);});return;}
  ws.forEach(function(w){var c=w.oiPlain?w.c:w,b=document.createElement("button");b.type="button";b.className="wrow";
    b.setAttribute("data-wallet",w.id);b.appendChild(icon(w.oiPlain?null:c.icon));
    var n=document.createElement("span");n.className="wn";n.textContent=String(w.name||c.name||"");b.appendChild(n);
    b.onclick=function(){pick(c,w.id,b);};L.appendChild(b);});}
function open(){if(M)return;M=document.createElement("div");M.className="psheet oiconn";
  M.innerHTML='<div class="scrim"></div><div class="pbox" role="dialog" aria-modal="true" aria-label="Connect">'+
    '<div class="whd"><b>Connect</b><button type="button" class="x" aria-label="Close">✕</button></div><div class="wlist"></div></div>';
  M.querySelector(".scrim").onclick=shut;M.querySelector(".x").onclick=shut;document.addEventListener("keydown",esc);
  document.body.appendChild(M);draw();UNW=W.watchConnectors(cfg(),{onChange:draw});
  //: THE ANNOUNCEMENTS ARRIVE ON THEIR OWN TIME: drawn again as they come, and once after a second
  setTimeout(draw,1000);}
function settle(b,say){BUSY=false;[].forEach.call(M?M.querySelectorAll(".wrow"):[],function(r){r.disabled=false;});
  var s=b.querySelector(".oisp");if(s)s.remove();var i=b.oiIcon;if(i&&!i.parentNode)b.insertBefore(i,b.firstChild);
  if(say)toast("Not signed in");draw();}
function pick(c,id,b){if(BUSY)return;BUSY=true;[].forEach.call(M.querySelectorAll(".wrow"),function(r){r.disabled=true;});
  var sp=document.createElement("span");sp.className="oisp";b.oiIcon=b.firstChild;b.replaceChild(sp,b.firstChild);
  var addr=null,connected=false;
  W.connect(cfg(),{connector:c}).then(function(r){connected=true;addr=r.accounts[0];var chain=r.chainId;
    if(ACCEPTED.indexOf(chain)>=0)return chain;
    //: NO CHAIN IMPOSED (plan A5 §4.2, I5): the wallet's if accepted, else Ethereum asked
    return c.switchChain({chainId:1}).then(function(){return 1;});})
  .then(function(chain){
    //: THIS BROWSER'S SESSION RESUMED, NO SIGNATURE (Vincent, 2026-11-19): the one its cookie names, if paused for this
    //: address and chain — the server's to judge. THE KEYS' MARK TURNED BEFORE, as before a verify (Codex adversarial
    //: review of 1987e26a), and put back when nothing was resumed: the sign-in that follows turns it itself
    var was=marks();if(window.oiGen)window.oiGen("s");
    return post("/api/account/resume",{address:addr,chainId:chain}).then(function(r){return r.ok?r:null;},function(){return null;})
    .then(function(r){if(r)return r;unmark(was);return post("/api/account/challenge",{address:addr,chainId:chain})
      .then(function(r){if(!r.ok)throw new Error("challenge "+r.status);return r.json();})
      .then(function(j){var msg=j.message;return W.signMessage(cfg(),{connector:c,account:addr,message:msg}).then(function(sig){
        //: THE KEYS' MARK TURNED BEFORE THE COOKIE CAN ARRIVE (Codex adversarial review of 1987e26a): a tab closed between
        //: the two never leaves the new session under the former mark
        if(window.oiGen)window.oiGen("s");return post("/api/account/verify",{message:msg,signature:sig});});});});})
  .then(function(r){if(!r.ok)throw new Error("verify "+r.status);keep(id);
    window.oiLeaving=true;if(CH)CH.postMessage("opened");if(window.oiVisitor)window.oiVisitor(false);
    H.classList.add("oi-closed");location.replace(location.href);})
  .catch(function(e){var k=code(e);if(window.console)console.info("oi-wallet: not signed in",k,e&&e.message);
    //: WAGMI'S CONNECTION UNDONE, for a next try (a connector connected twice is refused by wagmi)
    if(connected)W.disconnect(cfg(),{connector:c}).catch(function(){});
    settle(b,k!==4001);});}

// -- the session: the watch, the ordered close -----------------------------------------------------------------------
var SHOWN=null,NOW=null,P=null,ENDING=false,FAILED=false,LK=false,PR=null,PW=new Promise(function(r){PR=r;}),TO=null,
  HARD=false;
function mask(){H.classList.add("oi-closed");[].forEach.call(document.querySelectorAll(".page"),function(p){p.setAttribute("inert","");});}
function unmask(){H.classList.remove("oi-closed");[].forEach.call(document.querySelectorAll(".page"),function(p){p.removeAttribute("inert");});}
//: CLOSE, IN ORDER (plan A5 §5, B1, B2): masked first; the session asked — another tab may have opened the wallet's own
//: already: then only reloaded —; else signed out with the address shown — PAUSED (Vincent, 2026-11-19), the wallet
//: connected again resumes it without a signature; CLOSED after « Disable trading » (`HARD`) —, its answer awaited
//: under the mask; a failure stays masked, never reloads (a reload would show the account still open), tried again on the next event. Closed by
//: « Sign out » or « Disable trading » (`TO`): the Home, never the page again (scene S-A, Vincent 2026-11-19: an
//: account's page loaded again for a visitor opened the Connect window by itself)
function out(hard){return post("/api/account/signout",hard?{address:SHOWN,close:true}:{address:SHOWN});}
function end(){if(ENDING)return;ENDING=true;FAILED=false;mask();var sent=false;
  function send(){sent=HARD;return out(sent);}
  //: A CLOSE ARMED WHILE A PAUSE WAS UNDER WAY (« Disable trading » pressed, then a wallet's event; Codex adversarial
  //: reviews of 72b277e1 and a834d040): sent, its answer awaited, before the page is left — judged and left in one tick,
  //: never a session left resumable after « Disable trading »
  function leave(r){if(r.status!==204&&r.status!==409)throw r.status;
    if(r.status===204&&HARD&&!sent)return send().then(leave);
    if(r.status===204&&window.oiGen)window.oiGen("v");if(r.status===204&&window.oiVisitor)window.oiVisitor(true);
    window.oiLeaving=true;if(CH)CH.postMessage("closed");location.replace(TO||location.href);}
  fetch("/api/account/me",{cache:"no-store",credentials:"same-origin"}).then(function(r){if(!r.ok)throw r.status;return r.json();})
  .then(function(me){if(me.address&&NOW&&me.address===NOW&&me.address!==SHOWN){location.replace(location.href);return;}
    return send().then(leave);})
  .catch(function(e){ENDING=false;FAILED=true;if(window.console)console.info("oi-wallet: session not closed yet",e);});}
function seen(accts){var a=accts&&accts[0]?String(accts[0]).toLowerCase():null;
  if(!a)return locked();NOW=a;LK=false;if(a===SHOWN){if(!ENDING&&!FAILED)unmask();return;}end();}
//: LOCKED IS NO DISCONNECT (plan A5 §5, I1): no account and the site's permission kept — masked and inert until the
//: same address comes back; the permission gone, or no way to ask it: closed
function locked(){LK=true;mask();if(!P)return end();P.request({method:"wallet_getPermissions"}).then(function(ps){
    var has=(ps||[]).some(function(p){return p&&p.parentCapability==="eth_accounts";});if(!has)end();})
  .catch(function(){end();});}
//: ANOTHER TAB OPENED OR CLOSED A SESSION, OR THE PAGE CAME BACK FROM THE BROWSER'S CACHE (plan A5 §5, lot L3): masked,
//: the session asked — still the address shown, the mask falls; another or none, the same address loaded again, never
//: a sign-out (the session there is another tab's); unanswered, masked
function recheck(){if(ENDING)return;mask();fetch("/api/account/me",{cache:"no-store",credentials:"same-origin"})
  .then(function(r){if(!r.ok)throw r.status;return r.json();})
  .then(function(me){if(me.address!==SHOWN)return location.replace(location.href);if(!ENDING&&!FAILED&&!LK)unmask();})
  .catch(function(){});}
//: ONLY THE PAGE ON TOP LISTENS (plan A5 §5, I7): a frame of ours (Strategies' sheet) is masked and reloaded with it
//: RESTORED BY THE BROWSER ONLY (`isTrusted`; Testnet journey of 2026-11-23): the `pageshow` the page dispatches itself
//: to read its parts again (`ui.SIGNED_JS`, `again`: 0, 2 and 6 s after « Enable trading ») restores nothing — it
//: masked the whole page three times, the session unchanged
function watch(address){if(SHOWN||window!==window.top)return;SHOWN=String(address||"").toLowerCase();if(!SHOWN)return;
  if(CH)CH.onmessage=recheck;window.addEventListener("pageshow",function(e){if(e.persisted&&e.isTrusted)recheck();});
  //: THE WALLET RETAINED, LOOKED FOR EACH HALF SECOND AMONG THE ANNOUNCEMENTS; still gone after three: the session closed
  var tries=0;cfg();setTimeout(function look(){var id=kept(),c=W.getConnectors(cfg()).filter(function(x){return x.id===id;})[0];
    if(!c&&++tries<6)return setTimeout(look,500);
    if(!c){if(window.console)console.info("oi-wallet: the wallet retained is not announced",id);return end();}
    c.getProvider().then(function(p){if(!p)return end();P=p;PR(p);
      //: WHAT THE WALLET SAYS, IN THE CONSOLE: the trial with real wallets reads it (plan A5 §3.2)
      p.on("accountsChanged",function(a){if(window.console)console.info("oi-wallet: accountsChanged",a);seen(a);});
      p.on("chainChanged",function(c){if(window.console)console.info("oi-wallet: chainChanged",c);end();});
      p.on("disconnect",function(e){if(window.console)console.info("oi-wallet: disconnect",e&&e.code);end();});
      //: THE CHAIN AT THE PAGE'S START (Codex adversarial review of #1390): changed while no page was open, closed now
      return Promise.all([p.request({method:"eth_accounts"}),p.request({method:"eth_chainId"}),
        fetch("/api/account/me",{cache:"no-store"}).then(function(r){return r.ok?r.json():{};},function(){return {};})])
      .then(function(r){if(r[2].chainId&&parseInt(r[1],16)!==r[2].chainId){
          if(window.console)console.info("oi-wallet: another chain than the session's",r[1]);return end();}seen(r[0]);});})
    .catch(function(){end();});},1000);
  document.addEventListener("visibilitychange",function(){if(document.visibilityState==="visible"&&FAILED)end();});}
function signOut(a,hard){if(!SHOWN){a=a||H.getAttribute("data-account");if(!a)return;SHOWN=String(a).toLowerCase();}NOW=null;
  TO="/home/";if(hard)HARD=true;end();}

// -- trading (trading plan, lots L1, L2): the signer, « Enable trading » (sheet 03), the signed gestures -------------
//: THE SIGNER, an invisible frame of its own origin (`orders/signer`): asked by message, answered to this origin only
var SG=null,SO=null,SQ={},SN=0,J=null,JP=null,COIN=null,EM=null,EB=false,DONE=null;
function signer(o){if(SG)return SG;SO=o;window.addEventListener("message",function(e){
    if(e.origin!==SO||!e.data)return;var f=SQ[e.data.id];if(f){delete SQ[e.data.id];f(e.data);}});
  return SG=new Promise(function(ok){var f=document.createElement("iframe");f.hidden=true;f.title="signer";
    f.onload=function(){ok(f.contentWindow);};f.src=o+"/";document.body.appendChild(f);});}
function ask(m){return SG.then(function(w){return new Promise(function(ok,ko){var id=++SN,t=setTimeout(function(){
    delete SQ[id];ko(new Error("signer"));},10000);
  SQ[id]=function(r){clearTimeout(t);if(r.ok)ok(r.result);else ko(new Error(r.error));};
  w.postMessage(Object.assign({},m,{id:id}),SO);});});}
function json(r){if(!r.ok)throw new Error("status "+r.status);return r.json();}
//: THE MAIN WALLET'S SECOND SIGNATURE (mandate §5): an approval of Hyperliquid, typed data the server built, on the
//: session's chain; then sent back to be checked, relayed and read back
function approve(x){return PW.then(function(p){return p.request({method:"eth_signTypedData_v4",params:[J.account,JSON.stringify(x.typed)]});})
  .then(function(sig){return post("/api/orders/agent/approve",{id:x.id,signature:sig});}).then(json);}
//: THE ACCOUNT'S TRADING, read once: its signer's origin, its agent, its end; its wallet listened to (plan A5 §5)
function agent(){return JP||(JP=fetch("/api/orders/agent",{cache:"no-store"}).then(json).then(function(j){J=j;signer(j.signer);
  watch(j.account);return j;}).catch(function(e){JP=null;throw e;}));}
//: « ENABLE TRADING » PRESSED (the ticket's, lot L2): its sheet; enabled, `done` — the page reads its ticket again
function enableIn(coin,done){COIN=coin;DONE=done;agent().then(sheet).catch(function(){toast("Trading not enabled");});}
function day(ms){return new Date(ms).toLocaleDateString("en-GB",{day:"numeric",month:"short",year:"numeric"});}
function sheet(){if(EM)return;EM=document.createElement("div");EM.className="psheet oiconn oien";
  EM.innerHTML='<div class="scrim"></div><div class="pbox" role="dialog" aria-modal="true" aria-label="Enable trading">'+
    '<div class="whd"><b>Enable trading</b><button type="button" class="x" aria-label="Close">✕</button></div><div class="erows">'+
    '<div>Trades on your whole account and its sub-accounts</div><div>Cannot withdraw or transfer</div>'+
    '<div>Key kept in this browser</div><div><span>Valid until</span><b></b></div></div><div class="ebtn">'+
    '<button type="button" class="btn ex">Cancel</button><button type="button" class="btn go eg">Enable trading</button></div>'+
    '<a class="erev" target="_blank" rel="noopener noreferrer">Revoke on Hyperliquid ↗</a></div>';
  EM.querySelector(".erows b").textContent=day(J.until);EM.querySelector(".erev").href=J.revoke;
  [".scrim",".x",".ex"].forEach(function(s){EM.querySelector(s).onclick=unsheet;});
  EM.querySelector(".eg").onclick=enable;document.body.appendChild(EM);}
function unsheet(){if(EM&&!EB){EM.remove();EM=null;}}
//: « ENABLE TRADING »: A NEW KEY made in the signer, the one in use kept until the new agent is recorded (2026-12-22: a
//: « Renew » refused left this browser unable to trade), then replaced (trading plan rev. 2 §3: a second
//: browser enabling trading replaces the first one's agent, under the same name; an agent's address never approved again
//: once replaced), its approval signed by the wallet, read back at Hyperliquid — then enabled, said at once (Codex
//: adversarial review of 567ebbce: an approved agent is never hidden by what follows).
//: Refused in the wallet (4001): the sheet stays, nothing said; any other failure: « Trading not enabled »
function enable(){if(EB)return;EB=true;var g=EM.querySelector(".eg"),sp=document.createElement("span");sp.className="oisp";
  g.disabled=true;g.insertBefore(sp,g.firstChild);
  //: THE NEW KEY'S ADDRESS NEVER CARRIED BY THIS PAGE (security review 2026-11-18, I3): the signer registers it with our
  //: server itself, from its own origin with the session's cookie; the approval asked is of that agent alone
  ask({type:"renew",account:J.account}).then(function(){return post("/api/orders/agent/approval",{});})
  .then(json).then(approve).then(function(x){J.agent=x.agent;EB=false;unsheet();if(DONE)DONE();if(COIN)first();})
  .catch(function(e){EB=false;sp.remove();g.disabled=false;if(window.console)console.info("oi-wallet: trading not enabled",e&&e.message);
    if(code(e)!==4001)toast("Trading not enabled");});}
//: « DISABLE TRADING » (lot L6; mandate §5, three gestures never confused): the main wallet approves, under the agent's
//: name, an address our server made and no key exists for — the agent replaced, read back at Hyperliquid —; then this
//: browser's key erased, then the session closed — never paused: the next connection signs. Refused in the wallet:
//: nothing; failed: « Trading not disabled », nothing erased, the session kept. THE CLOSE ARMED FROM THE PRESS (Codex
//: adversarial review of a834d040): a wallet's event while the approval or the erasure is awaited closes — never pauses
//: — and leads to the Home; disarmed if « Disable trading » fails with no close under way
var DB=false;
function disable(){if(DB)return;DB=true;HARD=true;TO="/home/";
  agent().then(function(){return post("/api/orders/agent/disable",{});}).then(json)
  .then(approve).then(function(){return ask({type:"erase",account:J.account}).catch(function(){});})
  .then(function(){signOut(J.account,true);})
  .catch(function(e){DB=false;if(!ENDING){HARD=false;TO=null;}
    if(window.console)console.info("oi-wallet: trading not disabled",e&&e.message);
    if(code(e)!==4001)toast("Trading not disabled");});}
//: THE FIRST SIGNED ACTION: the market's leverage as Hyperliquid holds it, re-sent unchanged — the new key proved end to
//: end; refused, changed meanwhile or unanswered: « Signed action not confirmed »
function first(){var id;post("/api/orders/prepare",{coin:COIN}).then(json)
  .then(function(x){id=x.id;return ask({type:"sign",account:J.account,prep:x.id,shown:x.shown});})
  .then(function(sig){return post("/api/orders/relay",{id:id,signature:sig});}).then(json)
  .catch(function(e){if(window.console)console.info("oi-wallet: first signed action",e&&e.message);toast("Signed action not confirmed");});}
//: A GESTURE SIGNED HERE (trading plan, lot L2): the account's sequence until it ends — each step prepared by our
//: server, its action fetched and checked by the signer, signed, relayed; an answer unread waits for its expiry. Its end
//: said (« Not filled », « Closed »…), nothing when the position is open
//: THIS BROWSER'S KEY, USABLE (trading plan rev. 2 §3; mandate §5: erasing it here never revokes it): the agent
//: the server records — read anew, never the one kept — is one whose key its signer holds — asked, never made. None
//: held, or another (another browser enabled since): false — « Enable trading »
function keyed(){JP=null;return agent().then(function(j){var a=j.agent&&j.agent.address;if(!a)return false;
  a=String(a).toLowerCase();return ask({type:"address",account:j.account,agent:a}).then(function(k){return k===a;});});}
//: A GESTURE WITHOUT A USABLE KEY: refused, the page offers « Enable trading » — never the signer's words
function nokey(){var e=new Error("Enable trading");e.enable=true;return e;}
//: WHAT THE PAGE MAY SAY OF A GESTURE'S FAILURE: the server's words (`say`), else « Not done » — never a developer's text
function said(t){var e=new Error(t);e.say=t;return e;}
function sleep(ms){return new Promise(function(ok){setTimeout(ok,Math.min(Math.max(ms,0),31000));});}
function answer(r){return r.json().catch(function(){return {};}).then(function(j){if(r.ok)return j;
  var e=j.enable?nokey():said(j.say||"Not done");e.status=r.status;throw e;});}
//: EACH STEP TIMED IN THE CONSOLE, ONE LINE (the Testnet rehearsal of 2026-11-18: 10.7 s a limit placed): its prepare,
//: its signature — the signer's fetch of the action and its signing —, its relay; the key's check before the first
function since(t){return Math.round(performance.now()-t);}
function timing(t){if(window.console)console.info("oi-timing "+t);}
function run(coin,gesture,quote,price,extra){var n=0,gid=Array.prototype.map.call(crypto.getRandomValues(new Uint8Array(16)),function(b){
  return (b<16?"0":"")+b.toString(16);}).join("");
  function step(){if(++n>24)throw said("Not done");var t0=performance.now();
  return post("/api/orders/prepare",Object.assign({coin:coin,gesture:gesture,quote:quote,price:price,gid:gid},extra||{}))
    .then(answer).then(function(x){var tp="prepare "+since(t0)+" ms";
    if(x.done){timing(gesture+" #"+n+" "+tp+" → done");return x.say||"";}
    if(x.wait){timing(gesture+" #"+n+" "+tp+" → wait "+x.wait+" ms");return sleep(x.wait).then(step);}
    return relay(x,tp+" · ");});}
  //: THE NEXT STEP AS THE RELAY THAT ANSWERS PREPARED IT (the Testnet rehearsal of 2026-11-18: a preparation asked
  //: between two relays), signed and relayed at once — its relay reads it again before sending it
  function relay(x,tp){var t1=performance.now(),k=gesture+" #"+n+" "+x.step+": "+tp,t2=0;
    return ask({type:"sign",account:J.account,prep:x.id,shown:x.shown}).catch(function(e){
      //: THE KEY GONE OR REPLACED SINCE THE PRESS (another browser enabled meanwhile): nothing signed — « Enable trading »
      if(/^(no key|another agent)$/.test(e&&e.message))throw nokey();
      //: NOT GIVEN TO SIGN (security review 2026-11-18, I1): the step's checks, run when the signer fetches it, refused
      //: it — what was placed removed —, or another step is due: nothing signed, the next step asked of the server
      //: HALF A SECOND LATER (Testnet session of 2026-11-23: six rounds of reads in four seconds, each refused)
      if((e&&e.message)==="not prepared")return null;
      throw e;}).then(function(sig){if(sig===null){timing(k+"not given → asked again");return sleep(500).then(step);}t2=performance.now();
      k+="sign "+since(t1)+" ms · relay ";
      return post("/api/orders/relay",{id:x.id,signature:sig}).then(answer).then(function(r){
        timing(k+since(t2)+" ms → "+(r.done?"done":r.wait?"wait "+r.wait+" ms":r.id?"next prepared":"next"));
        if(r.done)return r.say||"";if(r.wait)return sleep(r.wait).then(step);
        if(!r.id)return step();if(++n>24)throw said("Not done");return relay(r,"");},
        //: A RELAY UNANSWERED OR REFUSED: the next step is the server's to decide, never assumed
        function(){timing(k+since(t2)+" ms → unanswered or refused");return sleep(1000).then(step);});});}
  //: THE KEY CHECKED BEFORE ANYTHING IS PREPARED (trading plan rev. 2 §3): none usable here, nothing asked of the server
  var tk=performance.now();
  return keyed().then(function(ok){timing(gesture+" key checked "+since(tk)+" ms");if(!ok)throw nokey();return step();});}
window.oiWallet={open:open,watch:watch,signOut:signOut,enable:enableIn,run:run,keyed:keyed,disable:disable};})();
"""


@functools.lru_cache(maxsize=1)
def _vendor() -> str:
    return VENDOR.read_text()


def script() -> str:
    """`oi-wallet.js`: the wagmi library committed, then the page's module."""
    return _vendor() + "\n" + WALLET_JS
