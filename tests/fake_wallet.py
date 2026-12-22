"""A FAKE BROWSER WALLET — TEST CODE ONLY (plan A5, lot L2, §8): an EIP-1193 provider announced by EIP-6963, whose
state a test sets (`window.__fw`) and whose signatures the test signs (`window.oiFakeSign`, exposed by the test: the
strict table of `tests/account_signin_table.py`). It calls back as a real wallet would and refuses as one does: 4001
when the user refuses, -32002 when a request is already pending, 4902 for a chain it does not know; `personal_sign`
only as [hex of the UTF-8 message, address] — inverted or non-hex parameters are refused, so the module must call it as
a real wallet. Its state outlives a reload (`localStorage["fw"]`, the test's own key)."""

FAKE_WALLET_JS = r"""
(function(){
var D={accounts:[],authorized:[],chainId:1,refuse:{},known:[1,42161,999,8453,10],rdns:"io.oi.fake",name:"Fake Wallet",locked:false};
function st(){try{return Object.assign({},D,JSON.parse(localStorage.getItem("fw")||"{}"));}catch(x){return Object.assign({},D);}}
function save(s){try{localStorage.setItem("fw",JSON.stringify(s));}catch(x){}}
var L={},calls=[];
function emit(n,v){(L[n]||[]).slice().forEach(function(f){try{f(v);}catch(x){}});}
function err(code,msg){var e=new Error(msg||("code "+code));e.code=code;return e;}
function hex(n){return "0x"+n.toString(16);}
var P={isMetaMask:false,
  on:function(n,f){(L[n]=L[n]||[]).push(f);return P;},
  removeListener:function(n,f){L[n]=(L[n]||[]).filter(function(g){return g!==f;});return P;},
  request:function(a){var s=st(),m=a.method,p=a.params||[];calls.push({method:m,params:p});
    window.__fwCalls=calls;
    if(s.refuse[m]==="reject")return Promise.reject(err(4001,"User rejected the request."));
    if(s.refuse[m]==="pending")return Promise.reject(err(-32002,"Request already pending."));
    if(s.refuse[m]==="open")return new Promise(function(){}); // its pop-up left open: never answered
    var visible=s.locked?[]:s.authorized;
    switch(m){
      case "eth_chainId":return Promise.resolve(hex(s.chainId));
      case "eth_accounts":return Promise.resolve(visible.slice());
      case "eth_requestAccounts":case "wallet_requestPermissions":
        s.authorized=s.accounts.slice();save(s);
        if(m==="eth_requestAccounts")return Promise.resolve(s.authorized.slice());
        return Promise.resolve([{parentCapability:"eth_accounts",caveats:[{type:"restrictReturnedAccounts",value:s.authorized.slice()}]}]);
      case "wallet_getPermissions":
        if(s.refuse[m]==="absent")return Promise.reject(err(-32601,"Method not found"));
        return Promise.resolve(s.authorized.length?[{parentCapability:"eth_accounts"}]:[]);
      case "wallet_revokePermissions":s.authorized=[];save(s);return Promise.resolve(null);
      case "wallet_switchEthereumChain":var id=parseInt(p[0].chainId,16);
        if(s.known.indexOf(id)<0)return Promise.reject(err(4902,"Unrecognized chain"));
        s.chainId=id;save(s);setTimeout(function(){emit("chainChanged",hex(id));},0);return Promise.resolve(null);
      case "wallet_addEthereumChain":return Promise.reject(err(4001,"User rejected the request."));
      case "personal_sign":var msg=p[0],addr=p[1];
        if(typeof msg!=="string"||!/^0x([0-9a-f]{2})*$/i.test(msg)||typeof addr!=="string"||!/^0x[0-9a-fA-F]{40}$/.test(addr))
          return Promise.reject(err(-32602,"Invalid parameters"));
        if(visible.map(function(x){return x.toLowerCase();}).indexOf(addr.toLowerCase())<0)
          return Promise.reject(err(4100,"Unauthorized"));
        var bytes=new Uint8Array(msg.slice(2).match(/../g).map(function(h){return parseInt(h,16);}));
        var text=new TextDecoder("utf-8",{fatal:true}).decode(bytes);
        return window.oiFakeSign(text,addr);
      //: TYPED DATA (trading plan, lot L1: the agent's approval) as a real wallet takes it: [address, JSON], the domain's
      //: chain the wallet's own — signed by the test (`window.oiFakeSignTyped`)
      case "eth_signTypedData_v4":
        if(typeof p[1]!=="string"||visible.map(function(x){return x.toLowerCase();}).indexOf(String(p[0]).toLowerCase())<0)
          return Promise.reject(err(4100,"Unauthorized"));
        if(JSON.parse(p[1]).domain.chainId!==s.chainId)return Promise.reject(err(-32602,"Provided chainId must match the active chainId"));
        return window.oiFakeSignTyped(p[1],p[0]);
    }
    return Promise.reject(err(4200,"Unsupported method "+m));}};
window.__fw={state:st,set:function(o){var s=Object.assign(st(),o);save(s);return s;},emit:emit,provider:P};
var info={uuid:"6b1c3e2a-0000-4000-8000-000000000001",name:st().name,icon:"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1 1'%3E%3Crect width='1' height='1' fill='%23888'/%3E%3C/svg%3E",rdns:st().rdns};
function announce(){if(st().none)return;window.dispatchEvent(new CustomEvent("eip6963:announceProvider",{detail:Object.freeze({info:info,provider:P})}));}
window.addEventListener("eip6963:requestProvider",announce);announce();
})();
"""
