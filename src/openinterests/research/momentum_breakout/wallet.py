"""THE CONNECT WINDOW AND THE WALLET'S WATCH — plan A5 (wallet connection), lot L2, variant (a) `wagmi`; beta Mainnet
mandate rev. 3 §4.2, §5; mockups UX-B1 v3 02b (Connect) and 02c (no wallet).

One file, `oi-wallet.js`, public, loaded on demand by `oi.js` (`ui.LIVE_JS`): at a visitor's first « Connect », and on
every page of a session (the wallet is listened to). Its head is the wagmi library built once and committed
(`vendor/wagmi.js`, `scripts/wallet/build.sh`); its tail is this module's script:

- **Connect** — our dialog (`.psheet`): the wallets the browser announces (EIP-6963), else « Browser wallet » for a lone
  `window.ethereum`, else the three « Install ↗ ». A wallet chosen: connect (its account prompt), the wallet's chain if
  the sign-in accepts it — else a switch to Ethereum asked —, the server's EIP-4361 message signed (`personal_sign`), the
  server verifies and opens the session; the same address is loaded again. Refused (4001): the row comes back, nothing
  said; any other failure: « Not signed in ».
- **The watch**, on a page of a session: another account, another chain, the wallet's disconnect, the wallet retained
  gone — the page is masked at once, then the session closed (`signout` with the address the page showed, its answer
  awaited under the mask; a failure stays masked, never reloads), then the same address loaded again. A locked wallet
  (no account, the site's permission kept) stays masked and inert until the same address comes back, without a new
  signature — when the wallet says it is locked: MetaMask's lock is invisible to the site (trial of 2026-11-17: its
  account still returned, no event), the page stays as it is and any signature asks the wallet's password.
- **Sign out**, the account menu's row: the same ordered close.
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
  "html.oi-closed .page,html.oi-closed .top .achip,html.oi-closed .cpop,html.oi-closed .cscrim,html.oi-closed body>iframe{visibility:hidden}";
  document.head.appendChild(s);})();
function toast(t){if(window.oiUI&&window.oiUI.toast)window.oiUI.toast(false,t,"");}
function post(path,body){return fetch(path,{method:"POST",cache:"no-store",credentials:"same-origin",
  headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify(body)});}
//: A WALLET'S ERROR CODE, wherever wagmi or viem put it (the error, its cause)
function code(e){for(var i=0;e&&i<5;i++,e=e.cause){if(typeof e.code==="number")return e.code;}return null;}
function keep(id){try{localStorage.setItem(KEY,id);}catch(x){}}
function kept(){try{return localStorage.getItem(KEY);}catch(x){return null;}}

// -- Connect ---------------------------------------------------------------------------------------------------------
var M=null,BUSY=false,UNW=null;
function shut(){if(!M||BUSY)return;M.remove();M=null;if(UNW){UNW();UNW=null;}document.removeEventListener("keydown",esc);}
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
  .then(function(chain){return post("/api/account/challenge",{address:addr,chainId:chain});})
  .then(function(r){if(!r.ok)throw new Error("challenge "+r.status);return r.json();})
  .then(function(j){var msg=j.message;return W.signMessage(cfg(),{connector:c,account:addr,message:msg}).then(function(sig){
      //: THE KEYS' MARK TURNED BEFORE THE COOKIE CAN ARRIVE (Codex adversarial review of 1987e26a): a tab closed between
      //: the two never leaves the new session under the former mark
      if(window.oiGen)window.oiGen("s");return post("/api/account/verify",{message:msg,signature:sig});});})
  .then(function(r){if(!r.ok)throw new Error("verify "+r.status);keep(id);
    if(CH)CH.postMessage("opened");
    H.classList.add("oi-closed");location.replace(location.href);})
  .catch(function(e){var k=code(e);if(window.console)console.info("oi-wallet: not signed in",k,e&&e.message);
    //: WAGMI'S CONNECTION UNDONE, for a next try (a connector connected twice is refused by wagmi)
    if(connected)W.disconnect(cfg(),{connector:c}).catch(function(){});
    settle(b,k!==4001);});}

// -- the session: the watch, the ordered close -----------------------------------------------------------------------
var SHOWN=null,NOW=null,P=null,ENDING=false,FAILED=false,LK=false;
function mask(){H.classList.add("oi-closed");[].forEach.call(document.querySelectorAll(".page"),function(p){p.setAttribute("inert","");});}
function unmask(){H.classList.remove("oi-closed");[].forEach.call(document.querySelectorAll(".page"),function(p){p.removeAttribute("inert");});}
//: CLOSE, IN ORDER (plan A5 §5, B1, B2): masked first; the session asked — another tab may have opened the wallet's own
//: already: then only reloaded —; else signed out with the address shown, its answer awaited under the mask; a failure
//: stays masked, never reloads (a reload would show the account still open), tried again on the next event
function end(){if(ENDING)return;ENDING=true;FAILED=false;mask();
  fetch("/api/account/me",{cache:"no-store",credentials:"same-origin"}).then(function(r){if(!r.ok)throw r.status;return r.json();})
  .then(function(me){if(me.address&&NOW&&me.address===NOW&&me.address!==SHOWN){location.replace(location.href);return "done";}
    return post("/api/account/signout",{address:SHOWN});})
  .then(function(r){if(r==="done")return;if(r.status===204||r.status===409){
      if(r.status===204&&window.oiGen)window.oiGen("v");if(CH)CH.postMessage("closed");
      location.replace(location.href);return;}throw r.status;})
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
function watch(address){if(SHOWN||window!==window.top)return;SHOWN=String(address||"").toLowerCase();if(!SHOWN)return;
  if(CH)CH.onmessage=recheck;window.addEventListener("pageshow",function(e){if(e.persisted)recheck();});
  //: THE WALLET RETAINED, LOOKED FOR EACH HALF SECOND AMONG THE ANNOUNCEMENTS; still gone after three: the session closed
  var tries=0;cfg();setTimeout(function look(){var id=kept(),c=W.getConnectors(cfg()).filter(function(x){return x.id===id;})[0];
    if(!c&&++tries<6)return setTimeout(look,500);
    if(!c){if(window.console)console.info("oi-wallet: the wallet retained is not announced",id);return end();}
    c.getProvider().then(function(p){if(!p)return end();P=p;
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
function signOut(a){if(!SHOWN){a=a||H.getAttribute("data-account");if(!a)return;SHOWN=String(a).toLowerCase();}NOW=null;end();}
window.oiWallet={open:open,watch:watch,signOut:signOut};})();
"""


@functools.lru_cache(maxsize=1)
def _vendor() -> str:
    return VENDOR.read_text()


def script() -> str:
    """`oi-wallet.js`: the wagmi library committed, then the page's module."""
    return _vendor() + "\n" + WALLET_JS
