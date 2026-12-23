"""MARKETS' CONDITIONS AND ITS MENUS (framing 107, `openinterests-reviews/107-app-pages`, validated by Vincent on
2026-12-22; the page's filters since framing 50, D1 to D5 of 2026-11-09).

Everything that narrows the open list is a pill beside it: the list's own conditions, then the page's filters — the asset
types, the $5M of 24h volume it opens with, any other figure. A pill opens its limits, its × removes it; a choice applies
at once. The page's filters are saved on the server (`/api/markets/scope`), a list's in its theme
(`/api/markets/columns`), each with the version it changes: refused as older, the page takes the setting kept; not saved,
it goes back to what is saved and says so.

The server writes the pills (`conditions`, `pills`); the page's script draws the same from the same setting (`SCRIPT`)."""
from __future__ import annotations

import json
from decimal import Decimal

from . import columns as cl
from openinterests.app.ui import h

DOLLARS = ("oi", "volume_usd", "volume_spot", "spot_cvd", "cvd_perps")
#: ONE PAIR OF WORDS FOR A FIGURE THAT HAS A SIGN (« above », « below »), « from » and « up to » for any other
SIGNED = ("price_change", "oi_change", "funding", "volume_change", "spot_volume_change", "spot_cvd", "cvd_perps",
          "spot_cvd_pct", "cvd_perps_pct")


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
            return f"{'−' if q < 0 else ''}${abs(q):f}{word}"
    return str(text)


def amount(metric: str, text) -> str:
    if metric in DOLLARS:
        return money(text)
    x = cl.number(text)
    s = f"{x.normalize():f}" if x is not None else str(text)
    #: VOLUME × A MULTIPLE (lot 2, fifth review: « Volume × ≥ 2% » was wrong)
    return s.replace("-", "−") + ("" if metric in ("rsi", "adx") else "×" if metric == "volume_x" else "%")


def in_year(c: dict) -> dict:
    """A FUNDING CONDITION SAID PER YEAR, as every figure of the page: 0.0038 %/h is 33.3 %."""
    k = {"%/h": 8760, "%/8h": 1095}.get(c.get("window") or c.get("unit")) if c["metric"] == "funding" else None
    if not k or any(cl.number(x) is None for x in c["v"]):
        return c
    return dict(c, v=[f"{(cl.number(x) * k).quantize(Decimal('0.1')).normalize():f}" for x in c["v"]])


def limits(c: dict) -> str:
    """« above 33.3% », « from $5M », « −2% to 2% »."""
    c = in_year(c)
    v = [amount(c["metric"], x) for x in c["v"]]
    if c["op"] == "between":
        return f"{'long ' if c['metric'] in cl.HELD else ''}{v[0]} to {v[1]}"
    #: A GROUP'S SIDE (framing 110), in the words of its figure: « short from 60% » is 40 % long at most
    if c["metric"] in cl.HELD and c["op"] in ("at_least", "above"):
        return f"long from {v[0]}"
    if c["metric"] in cl.HELD:
        return f"short from {amount(c['metric'], 100 - (cl.number(c['v'][0]) or 0))}"
    signed = c["metric"] in SIGNED
    return {"at_least": "above " if signed else "from ", "at_most": "below " if signed else "up to "}.get(c["op"], c["op"] + " ") + v[0]


def subject(c: dict, scope: dict, *, own: bool) -> str:
    """What a condition is on: « 24h volume » for the page's floor, always over 24 hours; an indicator with its candles."""
    m = c["metric"]
    if m == "volume_usd" and not own:
        return "24h volume"
    if m == "oi":
        return "OI"
    if m in ("rsi", "adx"):
        w = c.get("window") if own and scope.get("fixed") else cl.tf_window(m, "24h" if scope.get("fixed") else scope.get("tf") or "24h")
        return f"{cl.FIGURES[m]} {w.lower()}"
    return cl.FIGURES[m]


def own(spec: dict) -> list:
    """A LIST'S CONDITIONS, a filter saved on its own figure among them (the former header's funnel)."""
    f = spec.get("filter")
    return ([dict(f, metric=spec["metric"], **({"window": spec["window"]} if spec.get("window") else {}))] if f else []) \
        + [dict(c) for c in spec.get("where") or ()]


def _implied(c: dict, page: dict, scope: dict) -> bool:
    """« OI from $20M » is not said twice when the page asks for as much, on the same candles: an RSI of 1D says nothing of
    one of 4h."""
    m, tf = c["metric"], "24h" if scope.get("fixed") else scope.get("tf") or "24h"
    return (m == page["metric"] and m not in ("volume_usd", "funding") and c["op"] == page["op"] == "at_least"
            and cl.number(page["v"][0]) >= cl.number(c["v"][0])
            and (c.get("window") if scope.get("fixed") else cl.tf_window(m, tf)) == cl.tf_window(m, tf))


def conditions(lists: list, at: int, scope: "dict | None", *, view: str, fixed: bool = False) -> list:
    """`[(id, words, removable)]`: the open list's conditions (`at`, its place; −1, « All »: what every list of the theme
    asks, in Levels whose All is its lists' markets; Movers' is every market the page admits, no list's condition is said),
    then the page's filters. LEVELS' « WITHIN 1% » IS NEVER REMOVED: « any distance » cannot be kept yet."""
    scope = dict(scope or {}, **({"fixed": True} if fixed else {}))
    where, open_ = scope.get("where") or [], lists[at:at + 1] if at >= 0 else lists if view == "levels" else []
    out, same = [], (lambda f: all(f(x) == f(open_[0]) for x in open_))
    if open_:
        s = open_[0]
        if s.get("level") and same(lambda x: x.get("pct")):
            out.append(("level", f'Within {s.get("pct") or cl.LEVEL_PCT}%', view != "levels"))
        if s.get("trend") and same(lambda x: x.get("trend")):
            out.append(("trend", f'Trend 1d {s["trend"]}', True))
        if s.get("type", "All") != "All" and same(lambda x: x.get("type")):
            out.append(("type", s["type"], True))
        for i, c in enumerate(own(s)):
            if all(c in own(x) for x in open_) and not any(_implied(c, p, scope) for p in where):
                out.append((f"own:{i}", f"{subject(c, scope, own=True)} {limits(c)}", True))
    return out + [(f"page:{i}", f"{subject(c, scope, own=False)} {limits(c)}", True) for i, c in enumerate(where)]


def pills(conds: list, scope: "dict | None", *, full: bool = False) -> str:
    types = (scope or {}).get("types") or []
    return "".join(f'<span class="mf set"><button type="button" data-edit="{i}">{h(w)}</button>'
                   + (f'<button type="button" class="cx" data-cut="{i}" aria-label="Remove {h(w)}">{cl.ICONS["x"]}</button>' if cut else "")
                   + "</span>" for i, w, cut in conds) \
        + (f'<button type="button" class="mf{" set" if types else ""}" data-g="types">{h(type_word(types))}{cl.ICONS["chev"]}</button>') \
        + ("" if full else f'<button type="button" class="mf add" data-g="add">{cl.ICONS["plus"]}Filter</button>')


def type_word(types: list) -> str:
    #: « ALL MARKETS » (Vincent, 2026-12-14: « La puce « all », […] tu peux changer le texte pour que ce soit plus explicite »)
    return "All markets" if not types else ", ".join(types) if len(types) <= 2 else f"{types[0]} +{len(types) - 1}"


def narrowed(scope: "dict | None") -> bool:
    """Is the page's filter another than the one it opens with (`columns.FLOOR`)?"""
    scope = scope or {}
    return bool(scope.get("types")) or [(c["metric"], c["op"], list(c["v"])) for c in scope.get("where") or ()] != [
        (cl.FLOOR["metric"], cl.FLOOR["op"], list(cl.FLOOR["v"]))]


#: THE FIGURES UNDER THEIR FAMILY, for a rank or a filter
GROUPS = (("Price", ("price_change", "rsi", "adx", "volatility")), ("Positioning", ("oi", "oi_change", "funding", "top_long", "whales_long", "retail_long")),
          ("Volume", ("volume_usd", "volume_x", "volume_change", "volume_spot", "spot_volume_change")),
          ("Flows", ("spot_cvd_pct", "cvd_perps_pct", "spot_cvd", "cvd_perps")))
#: THE READY LIMITS: « < », up to or below; else from or above
PRESETS = {"volume_usd": ("1M", "5M", "20M", "100M"), "oi": ("5M", "20M", "100M", "500M"),
           "volume_spot": ("1M", "5M", "20M", "100M"), "rsi": (">50", ">70", "<50", "<30"), "adx": (">20", ">25", ">40"),
           "volume_x": ("1.5", "2", "3"), "volatility": ("2", "5", "10"), "funding": (">10", ">30", "<-10", "<-30"),
           **dict.fromkeys(cl.HELD, (">60", ">70", ">80", "<40", "<30", "<20")),
           "spot_cvd": (">1M", ">5M", "<-1M", "<-5M"), "cvd_perps": (">1M", ">5M", "<-1M", "<-5M")}
#: THE VENUES A FLOW SUMS, behind its ⓘ (Vincent, 2026-12-01: « cache les toujours derrière des i »): what, where, a limit
SOURCES = {"spot_cvd_pct": ("Spot bought by market orders minus spot sold by them, as a share of the spot volume on the same venues.",
                            "Binance spot, Coinbase", "Coinbase is added when both hold every hour of the period. It stands alone "
                            "where Binance has no pair."),
           "cvd_perps_pct": ("Perps bought by market orders minus perps sold by them, as a share of the perps volume on Binance.",
                             "Binance perps", "It is not Hyperliquid's flow.")}

#: WHO THE COLUMNS' GROUPS ARE, behind the first one's ⓘ (framing 110, `markets-tip-1280`)
WHO = ("<p><b>Top traders</b> $100K+ all-time closed PnL</p><p><b>Retail</b> $10K to $100K in positions</p>"
       "<p>% of dollars in this market</p><p>Excludes market makers, not hedges</p><p>N/A: too few accounts</p>")

CSS = """
/* the chips and the ticked lists of the strategy pages, not reached today (playbook.LAUNCH) */
.gch{flex:none;display:inline-flex;align-items:center;gap:4px;min-height:34px;padding:0 8px 0 12px;border-radius:10px;
 border:1px solid var(--oi-line2);background:var(--oi-raise);color:var(--oi-soft);font:500 var(--oi-fs-sm) var(--oi-font);cursor:pointer;
 white-space:nowrap}
.gch.on{border-color:var(--oi-up);color:var(--oi-up);background:rgba(61,214,140,.08)}
.gck button{display:flex;align-items:center;justify-content:space-between;gap:12px}
.gck .ck{color:var(--oi-up);font-weight:600;min-width:14px;text-align:right}
"""
CSS += cl.scoped("""
/* MARKETS' MENUS: one panel under its button, a phone's sheet (framing 107); the toast of a change not saved */
.cpop.mpop{width:316px;max-width:calc(100vw - 16px);padding:4px 0;overflow-y:auto;font-size:var(--oi-fs-xs);animation:mrise 120ms ease-out}
.mpop button{border:0;background:none;color:inherit;font:inherit;cursor:pointer}
.mit,.mtwo{width:100%;height:32px;display:flex;align-items:center;gap:10px;padding:0 12px;text-align:left;white-space:nowrap}
.mtwo .mit{flex:1;height:100%;padding:0}.mtwo .cx{width:24px;height:24px;margin-right:-5px}.mtwo .mit:hover{background:none}
.mpop .mit:hover,.mtwo:hover{background:var(--oi-hover)}.mpop .mtwo .mit:hover{background:none}
.mit .end{margin-left:auto;display:inline-flex;align-items:center;gap:6px;color:var(--oi-sub)}.mit .end b{font-weight:500;color:var(--oi-text)}.mit .end .mi{width:14px;height:14px}
.mpop hr{height:1px;margin:4px 0;border:0;background:var(--oi-line2)}.mh{padding:8px 12px 6px;font-size:var(--oi-fs-xxs);color:var(--oi-sub)}
.mti{height:34px;display:flex;align-items:center;gap:4px;padding:0 12px}.mti b{font-weight:600}.mti .mbk{width:24px;height:24px;margin-left:-8px;padding:0;display:inline-flex;align-items:center;justify-content:center;color:var(--oi-sub)}.mti .mbk:hover{color:var(--oi-text)}
.mcols{columns:2;column-gap:0}.mfam{break-inside:avoid}
.mmm{display:grid;grid-template-columns:1fr 1fr;gap:6px;padding:8px 8px 6px}.mmm.one{grid-template-columns:1fr}
.mmm label{display:flex;align-items:center;gap:8px;height:32px;padding:0 10px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-sm);color:var(--oi-sub)}
.mmm label:focus-within{border-color:var(--oi-text)}.mmm label:has([aria-invalid=true]){border-color:var(--oi-down)}
.cpop .mmm input{flex:1;width:100%;min-width:0;min-height:0;padding:0;border:0;outline:0;background:none;color:var(--oi-text);font:inherit;text-align:right}.cpop .mmm.nm input{text-align:left}
.mnt{padding:4px 12px 10px;line-height:18px}.mnt p{margin:4px 0 0}.mnt b{font-weight:600}
.mtoast{position:fixed;z-index:60;right:20px;bottom:20px;display:flex;align-items:center;gap:12px;min-height:44px;padding:10px 14px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-md);background:var(--oi-panel);box-shadow:var(--oi-shadow);font-size:var(--oi-fs-sm);animation:mrise 120ms ease-out}
.mtoast button{border:0;padding:0;background:none;color:var(--oi-text);font:inherit;cursor:pointer}
@keyframes mrise{from{opacity:0;transform:translateY(4px)}}@keyframes mslide{from{transform:translateY(100%)}}
.mhd,.msf{display:none}
@media(max-width:899px){
 .cpop.mpop.sheet{width:auto;max-width:none;max-height:92vh;padding:0 0 calc(12px + env(safe-area-inset-bottom));animation:mslide 120ms ease-out}
 .mhd{display:block;width:36px;height:4px;margin:8px auto 4px;border-radius:2px;background:var(--oi-field)}
 .mpop .mit,.mtwo{height:48px;padding:0 16px;font-size:var(--oi-fs-ph)}.mpop .mtwo .mit{padding:0}.mit .mi,.mit .end .mi{width:18px;height:18px}.mpop .mar .mi{width:11px;height:11px}.mpop .mtwo .cx .mi{width:18px;height:18px}.mtwo .cx{width:44px;height:44px;margin-right:-12px}
 .mti{height:48px;padding:0 16px;font-size:var(--oi-fs-ph)}.mti .mbk{width:40px;height:44px}.mh{padding:14px 16px 6px;font-size:var(--oi-fs-sm)}
 .mmm{padding:8px 16px}.mmm label{height:48px;font-size:var(--oi-fs-ph)}.mnt{padding:4px 16px 8px;font-size:var(--oi-fs-phsm);line-height:21px}
 .msf{display:grid;grid-template-columns:110px 1fr;gap:8px;margin-top:4px;padding:12px 16px 4px;border-top:1px solid var(--oi-line2)}
 .msf .mit{justify-content:center;border-radius:var(--oi-r-md)}.mpop .msf .go,.mpop .msf .go:hover{background:var(--oi-up);color:var(--oi-bg);font-weight:600}
 .mtoast{left:16px;right:16px;bottom:calc(76px + env(safe-area-inset-bottom));font-size:var(--oi-fs-phsm)}.mtoast button{margin-left:auto}
}
@media(prefers-reduced-motion:reduce){.mpop,.mtoast{animation:none!important}}
""", *cl.ROOTS)

_W = {"held": list(cl.HELD), "dollars": DOLLARS, "signed": SIGNED, "groups": GROUPS, "pre": PRESETS, "source": SOURCES, "who": WHO, "max": cl.MAX_SCOPE}
#: THE PILLS AND THE MENUS: drawn as `pills` writes them, applied at once, kept on the server; a reply older than the last
#: change is dropped
SCRIPT = r"""(function(){
var O=window.oiColumns,G=document.getElementById("oifilters"),PG=document.querySelector(".oi-markets");if(!O||!G||!PG)return;
var K=O.K,I=K.icons,W=@W@,D=O.ctx().D,M=D.metrics,esc=O.esc,num=O.num,cp=O.cp;
function S(){return O.config().scope||{tf:"24h",types:[],where:[]};}
//: A CONDITION IN WORDS, as `markets_filters.limits` and `subject` write it
function trim(x){return (Math.round(x*10)/10).toFixed(1).replace(/\.0$/,"");}
function money(t){var x=num(t);if(x==null)return String(t);var a=Math.abs(x),us=[[1e12,"T"],[1e9,"B"],[1e6,"M"],[1e3,"K"],[1,""]],i=0;
  while(i<4&&a<us[i][0])i++;if(i>0&&Math.round(a/us[i][0]*10)/10>=1000)i--;return (x<0?"−$":"$")+trim(a/us[i][0])+us[i][1];}
function amount(m,t){if(W.dollars.indexOf(m)>=0)return money(t);var x=num(t),s=x==null?String(t):String(x);
  return s.replace("-","−")+(m==="rsi"||m==="adx"?"":m==="volume_x"?"×":"%");}
function inYear(c){var k=c.metric==="funding"&&{"%/h":8760,"%/8h":1095}[c.window||c.unit];
  if(!k||c.v.some(function(x){return num(x)==null;}))return c;return Object.assign({},c,{v:c.v.map(function(x){return trim(num(x)*k);})});}
function HL(m){return W.held.indexOf(m)>=0;}
function limits(c){c=inYear(c);var v=c.v.map(function(x){return amount(c.metric,x);}),sg=W.signed.indexOf(c.metric)>=0;if(c.op==="between")return (HL(c.metric)?"long ":"")+v[0]+" to "+v[1];
  if(HL(c.metric))return c.op==="at_least"||c.op==="above"?"long from "+v[0]:"short from "+amount(c.metric,String(100-num(c.v[0])));
  return ({at_least:sg?"above ":"from ",at_most:sg?"below ":"up to "}[c.op]||c.op+" ")+v[0];}
function subject(c,own){var m=c.metric;if(m==="volume_usd"&&!own)return "24h volume";if(m==="oi")return "OI";
  if(m!=="rsi"&&m!=="adx")return K.fn[m];return K.fn[m]+" "+String(own&&O.fixed()&&c.window||cw(m)).toLowerCase();}
function cw(m){var tf=O.fixed()?"24h":S().tf||"24h";return m==="volatility"?"1D":m==="rsi"||m==="adx"?{"24h":"1D","7d":"1W"}[tf]||tf:tf;}
//: THE OPEN LIST'S CONDITIONS (`markets_filters.conditions`), a filter saved on its own figure among them
function own(s){return (s.filter?[Object.assign({},s.filter,{metric:s.metric},s.window?{window:s.window}:{})]:[]).concat(s.where||[]);}
function same(a,b){return a.metric===b.metric&&a.op===b.op&&JSON.stringify(a.v)===JSON.stringify(b.v)&&(a.window||"")===(b.window||"");}
function implied(c,p){return c.metric===p.metric&&c.metric!=="volume_usd"&&c.metric!=="funding"&&c.op==="at_least"&&p.op==="at_least"&&num(p.v[0])>=num(c.v[0])
  &&(!M[c.metric].windows.length||!O.fixed()||c.window===cw(c.metric));}
function open_(){var c=O.config();return c.phone===-1?c.columns.filter(O.real):[c.columns[c.phone]].filter(O.real);}
function ownConds(){var ls=open_(),s=ls[0],o=[],wh=S().where||[],lv=O.config().view==="levels";if(!s||(O.config().phone===-1&&!lv))return o;function ev(k){return ls.every(function(x){return x[k]===s[k];});}
  if(s.level&&ev("pct"))o.push(["level","Within "+(s.pct||D.lpct)+"%",!lv]);
  if(s.trend&&ev("trend"))o.push(["trend","Trend 1d "+s.trend,true]);
  if((s.type||"All")!=="All"&&ev("type"))o.push(["type",s.type,true]);
  own(s).forEach(function(c,i){if(ls.every(function(x){return own(x).some(function(y){return same(y,c);});})&&!wh.some(function(p){return implied(c,p);}))
    o.push(["own:"+i,subject(c,true)+" "+limits(c),true]);});return o;}
function conds(){return ownConds().concat((S().where||[]).map(function(c,i){return ["page:"+i,subject(c,false)+" "+limits(c),true];}));}
function tword(t){return !t.length?"All markets":t.length<=2?t.join(", "):t[0]+" +"+(t.length-1);}
function draw(){var ty=S().types||[],h=conds().map(function(c){return '<span class="mf set"><button type="button" data-edit="'+c[0]+'">'+esc(c[1])+"</button>"
    +(c[2]?'<button type="button" class="cx" data-cut="'+c[0]+'" aria-label="Remove '+esc(c[1])+'">'+I.x+"</button>":"")+"</span>";}).join("")
    +'<button type="button" class="mf'+(ty.length?" set":"")+'" data-g="types">'+esc(tword(ty))+I.chev+"</button>"
    +((S().where||[]).length>=W.max?"":'<button type="button" class="mf add" data-g="add">'+I.plus+"Filter</button>");
  var a=document.activeElement,q=a&&G.contains(a)?a.dataset.edit?'[data-edit="'+a.dataset.edit+'"]':a.dataset.g?'[data-g="'+a.dataset.g+'"]':'[data-g="add"]':null;
  if(G.innerHTML!==h)G.innerHTML=h;if(q&&!P){a=G.querySelector(q);if(a)a.focus({preventScroll:true});}}
//: APPLIED AT ONCE, KEPT ON THE SERVER, ONE SAVE AT A TIME (independent review of L3): the page shows the last change; one
//: request in flight, the next sent with the version the previous one returned; refused by a newer setting or failed, what
//: is kept comes back and it is said, « Try again » asking for the change again, only on the setting it was made on.
//: THE WHOLE SETTING IS SENT: the last one the server confirmed (`KEPT`) with what changed (`ch`: tf, types, where), so that
//: a period or types visited from an address stay the visit's
//: ACCEPTED LIMIT: two filter changes in flight, the first failing, « Try again » replays the first alone
var KEPT=null,WANT=null,BUSY=false,VIS=null;
function base(){return O.config().base||{};}
function save(ch){if(!BUSY&&!WANT){KEPT=cp(base());VIS=O.visit();}O.setScope(Object.assign({},base(),ch),null,"types" in ch?null:undefined,"tf" in ch?null:undefined);
  WANT=Object.assign(WANT||{},ch);if(!BUSY)flush();}
function flush(){var mine=WANT;WANT=null;BUSY=true;
  function back(sc,v){WANT=null;BUSY=false;O.setScope(sc,v,VIS[0],VIS[1]);}
  function failed(){back(KEPT,null);var on=O.config().scope_v;O.toast("Not saved",function(){if(O.config().scope_v!==on)return O.toast(K.changed);save(mine);});}
  O.post("/api/markets/scope",Object.assign({tf:"24h",types:[],where:[]},KEPT,mine,{v:O.config().scope_v})).then(function(r){return r.status===401?null:r.json();})
  //: A VISITOR'S CHANGE ASKS « CONNECT » (UX-B1 decision 14), the setting kept back; an account whose session ended, the page anew
  .then(function(j){if(!j&&document.documentElement.hasAttribute("data-account"))return location.reload();
    if(!j){back(KEPT,null);return O.connect();}
    if(j.ok){KEPT=j.scope;BUSY=false;if(WANT){O.config().scope_v=j.scope_v;return flush();}O.setScope(j.scope,j.scope_v);return;}
    if(j.stale){back(j.scope,j.scope_v);return O.toast(K.changed);}failed();})
  .catch(failed);}
function scope(f){var n=cp(S());n.types=n.types||[];n.where=n.where||[];f(n);
  var ch={},was=S();["tf","types","where"].forEach(function(k){if(JSON.stringify(n[k])!==JSON.stringify(was[k]||(k==="tf"?"24h":[])))ch[k]=n[k];});if(Object.keys(ch).length)save(ch);}
function clear(){scope(function(n){n.types=[];n.where=[cp(D.floor)];});}
//: A LIST CHANGED, or every list of the theme in « All », in one save; its own filter read among its conditions, and
//: put back in its place when they are more than a list holds (a former head's filter beside four)
//: ACCEPTED LIMIT: a funding list with an hourly head filter and four conditions, its head filter edited, is refused
function lists(f){var c=O.config(),cs=cp(c.columns);cs.forEach(function(s,i){if(!O.real(s)||(c.phone>=0&&i!==c.phone))return;
  s.where=own(s);delete s.filter;f(s,i,cs);
  if(s.where.length>D.max[1]){var j=s.where.findIndex(function(x){return x.metric===s.metric&&(x.window||"")===(s.window||"");});if(j>=0){var g=s.where.splice(j,1)[0];s.filter={op:g.op,v:g.v};}}
  if(!s.where.length)delete s.where;});O.save(cs);}
//: A CONDITION CHANGED (`f` gives the new one) OR CUT
function change(id,f){var a=id.split(":"),i=+a[1],ref=a[0]==="own"?cp(own(open_()[0])[i]):null;
  if(a[0]==="page")return scope(function(n){if(f)n.where[i]=f(n.where[i]);else n.where.splice(i,1);});
  lists(function(s){if(ref){for(var j=0;j<s.where.length;j++)if(same(s.where[j],ref)){if(f)s.where[j]=f(s.where[j]);else s.where.splice(j,1);return;}}
    else if(f)f(s);else{delete s[a[0]];if(a[0]==="level")delete s.pct;}});}
//: ONE PANEL UNDER ITS BUTTON, a sheet on a phone, its second levels drawn in the same place; Escape and a tap outside close
//: it, the focus back on its button
var P=null,SC=null,AN=null,H=[],EV=null;
function close(back){if(!P)return;var had=P.contains(document.activeElement);P.remove();P=null;if(SC){SC.remove();SC=null;}
  var b=AN&&PG.querySelector(AN);AN=null;if((had||back===true)&&b)b.focus({preventScroll:true});}
function at(b){var k=["g","edit","l"].filter(function(x){return b.dataset[x]!=null;})[0];
  return (b.closest(".mcb")?".mcb ":b.closest("#oitable")?"#oitable ":"")+"[data-"+k+'="'+b.dataset[k]+'"]'+(b.dataset.m?'[data-m="'+b.dataset.m+'"]':"");}
function show(b,title,html,back,cls){var had=P&&P.contains(document.activeElement),ph=innerWidth<900,h=H;
  if(!P){AN=at(b);P=document.createElement("div");P.setAttribute("role","dialog");had=EV&&EV.detail===0;
    if(ph){SC=document.createElement("div");SC.className="cscrim";SC.onclick=close;document.body.appendChild(SC);}document.body.appendChild(P);}
  P.className="cpop mpop"+(ph?" sheet":"")+(cls?" "+cls:"");P.setAttribute("aria-label",title||"Filter");
  P.innerHTML=(ph?'<span class="mhd"></span>':"")+(title&&(ph||back||cls)?'<div class="mti">'+(back?'<button type="button" class="mbk" aria-label="Back">'+I.chevl+"</button>":"")+"<b>"+esc(title)+"</b></div>":"")+html;
  P.onclick=function(e){if(e.target.closest(".mbk"))return back();var k=e.target.closest("[data-k]");if(k){EV=e;h[+k.dataset.k](k);}};
  if(!ph){var a=PG.querySelector(AN)||b,r=a.getBoundingClientRect(),w=P.offsetWidth,right=!!a.closest("#oifilters");
    P.style.left=Math.max(8,Math.min(right?r.right-w:r.left,innerWidth-w-8))+scrollX+"px";P.style.top=r.bottom+4+scrollY+"px";P.style.maxHeight=Math.max(200,innerHeight-r.bottom-16)+"px";}
  var f=P.querySelector("[autofocus]");if(f&&!ph){f.focus();f.select();}else if(had){f=P.querySelector("button,input");if(f)f.focus({preventScroll:true});}}
function it(w,end,f,cls,ti){H.push(f);return '<button type="button" class="mit'+(cls?" "+cls:"")+'" data-k="'+(H.length-1)+'"'+(ti?' title="'+esc(ti)+'"':"")+">"+w+(end==null?"":'<span class="end">'+end+"</span>")+"</button>";}
function two(w,f,cut){var x=it(esc(w),null,f);H.push(cut);return '<div class="mtwo">'+x+'<button type="button" class="cx" data-k="'+(H.length-1)+'" aria-label="Remove '+esc(w)+'">'+I.x+"</button></div>";}
//: A CONDITION'S LINE in a menu, its × when it can be removed
function line(b,x,back){var f=function(){edit(b,x[0],back);};return x[2]?two(x[1],f,function(){change(x[0]);back();}):it(esc(x[1]),null,f);}
function ck(x){return x?I.check:"";}
function done(back){if(back)back();else close();}
function choice(b,title,items,now,pick,back){H=[];show(b,title,items.map(function(x){return it(esc(x[1]),ck(x[0]===now),function(){pick(x[0]);done(back);});}).join(""),back);}
//: A FIGURE AMONG ALL, under its family; what it measures on hover (`metrics.REGISTRY`)
function figures(b,title,now,pick,back,extra){H=[];show(b,title,'<div class="mcols">'+W.groups.map(function(g){return '<div class="mfam"><div class="mh">'+g[0]+"</div>"
    +g[1].map(function(m){return it(esc(K.fn[m]),ck(m===now),function(){pick(m);},"",M[m].desc);}).join("")+"</div>";}).join("")
  +(extra?'<div class="mfam"><div class="mh">Market</div>'+extra.map(function(x){return it(x[1],null,function(){pick(x[0]);});}).join("")+"</div>":"")+"</div>",back,"wide");}
//: WHAT A FIGURE MUST BE: ready limits, or a least and a most typed, applied on Enter or on leaving the field; a number not
//: understood is marked and nothing applied (`typed.plain`: « 1,5 » is 1.5)
function typed(t){t=String(t).trim();if(!t)return "";var m=/^(.*?)\s*([KMBkmb]?)$/.exec(t.replace(/−/g,"-").replace(/[%×]/g,"")),p=window.oiPlain?window.oiPlain(m[1].replace(/^-\$/,"$-")):m[1];
  p=p==null?null:p.replace(/\s/g,"")+m[2].toUpperCase();return p!=null&&num(p)!=null?p:null;}
//: « ABOVE 0% » IS ABOVE, as Gainers: 0 itself is neither side
function side(m,lo,v){return W.signed.indexOf(m)>=0&&num(v)===0?lo?"below":"above":lo?"at_most":"at_least";}
function editor(b,m,now,apply,back,title){now=now&&inYear(now);H=[];var u=function(c){if(m==="funding")c.window="%/yr";return c;},
    pre=(W.pre[m]||[">0",">5","<0","<-5"]).map(function(x){return {metric:m,op:side(m,x.charAt(0)==="<",x.replace(/^[<>]/,"")),v:[x.replace(/^[<>]/,"")]};}),
    lo=now&&/at_least|above|between/.test(now.op)?now.v[0]:"",hi=!now?"":/at_most|below/.test(now.op)?now.v[0]:now.op==="between"?now.v[1]:"";
  show(b,title,pre.map(function(p){var w=limits(p);return it(esc(w.charAt(0).toUpperCase()+w.slice(1)),ck(now&&limits(now)===w),function(){apply(u(cp(p)));done(back);});}).join("")
    +'<div class="mmm"><label><span>'+(HL(m)?"Longs min":"Min")+'</span><input inputmode="decimal" value="'+esc(lo)+'"></label><label><span>'+(HL(m)?"Longs max":"Max")+'</span><input inputmode="decimal" value="'+esc(hi)+'"></label></div>',back||null,"ed");
  var F=[].slice.call(P.querySelectorAll("input"));
  function read(){var v=F.map(function(x){return typed(x.value);});F.forEach(function(x,n){x.setAttribute("aria-invalid",v[n]===null);});
    if(v[0]===null||v[1]===null||(!v[0]&&!v[1]))return false;var c={metric:m,op:v[0]&&v[1]?"between":side(m,!v[0],v[0]||v[1]),v:v.filter(Boolean)};
    if(!now||now.op!==c.op||JSON.stringify(now.v)!==JSON.stringify(c.v)){now=c;apply(u(cp(c)));}return true;}
  F.forEach(function(x){x.onchange=read;x.onkeydown=function(e){if(e.key==="Enter"&&read())done(back);};});}
//: NEAR A LEVEL: which period, in a list; within how much of it, typed too (0.1 to 10)
function levelEditor(b,back){var s=open_()[0],one=O.config().phone>=0;H=[];function put(k,v){lists(function(x){if(k==="level"){if(!x.name||lname(x.name))x.name=nameOf(v);if(!x.pct)x.pct=D.lpct;}x[k]=v;});levelEditor(b,back);}
  show(b,"Level",(one?K.groups.map(function(g){return it(esc(O.name({name:nameOf(g)})),ck(s.level===g),function(){put("level",g);});}).join("")+"<hr>":"")
    +["0.5","1","2"].map(function(p){return it("Within "+p+"%",ck(num(s.pct||D.lpct)===+p),function(){put("pct",p);});}).join("")
    +'<div class="mmm one"><label><span>Within %</span><input inputmode="decimal" value="'+esc(s.pct||D.lpct)+'"></label></div>',back||null,"ed");
  var i=P.querySelector("input");function read(){var v=typed(i.value),ok=v&&num(v)>=.1&&num(v)<=10;i.setAttribute("aria-invalid",!ok);if(ok&&num(v)!==num(s.pct||D.lpct))put("pct",v);return ok;}
  i.onchange=read;i.onkeydown=function(e){if(e.key==="Enter"&&read())done(back);};}
function nameOf(g){return D.proposed.levels.filter(function(x){return x.level===g;})[0].name;}
function lname(n){return D.proposed.levels.some(function(x){return x.name===n;});}
function product(n){return Object.keys(D.proposed).some(function(v){return D.proposed[v].some(function(x){return x.name===n;});})||!!D.readings[n];}
//: THE TYPES OFFERED: the capture's, and those chosen even when absent from it (independent review of L3)
function present(){var got={},F=O.ctx().F;Object.keys(F).forEach(function(c){if(F[c].type)got[F[c].type]=1;});(S().types||[]).forEach(function(t){got[t]=1;});return D.types.slice(1).filter(function(t){return got[t];});}
function types(b,back){var now=S().types||[],all=present();H=[];
  show(b,"Type",it("All markets",ck(!now.length),function(){scope(function(n){n.types=[];});types(b,back);})+all.map(function(t){return it(esc(t),ck(now.indexOf(t)>=0),function(){
    scope(function(n){var i=n.types.indexOf(t);if(i>=0)n.types.splice(i,1);else n.types.push(t);n.types=D.types.filter(function(x){return n.types.indexOf(x)>=0;});});types(b,back);});}).join(""),back);}
function edit(b,id,back){var a=id.split(":"),s=open_()[0],c;
  if(id==="level")return levelEditor(b,back);
  if(id==="trend")return choice(b,"Trend 1d",[["up","Up"],["down","Down"]],s.trend,function(v){change(id,function(x){x.trend=v;});},back);
  if(id==="type")return choice(b,"Type",D.types.slice(1).map(function(t){return [t,t];}),s.type,function(v){change(id,function(x){x.type=v;});},back);
  c=a[0]==="page"?(S().where||[])[+a[1]]:own(s)[+a[1]];if(!c)return;
  //: A LIMIT CHANGED AGAIN WHILE ITS PANEL IS OPEN: the one it became, not the one it was
  editor(b,c.metric,c,function(n){change(id,function(x){return a[0]==="page"?asPage(n):asOwn(n,x);});},back,subject(c,a[0]==="own"));}
function asPage(n){if(n.window){n.unit=n.window;delete n.window;}return n;}
function asOwn(n,x){var w=n.window||x&&x.window||O.win(n.metric);if(w)n.window=w;return n;}
function put(l,c){for(var i=0;i<l.length;i++)if(l[i].metric===c.metric){l[i]=c;return;}l.push(c);}
//: « + FILTER », THE PAGE'S: a figure, then its limits
function add(b,back){figures(b,back?"Filter":"",null,function(m){var c=(S().where||[]).filter(function(x){return x.metric===m;})[0];
  editor(b,m,c,function(n){scope(function(s){put(s.where,asPage(n));});if(!back)return;},back||function(){close();},subject({metric:m},false));},back);}
//: THE OPEN LIST'S OWN MENU: what it ranks by, its order, its source, its signal, its conditions, its name
function listMenu(b,sub){var c=O.config(),s=c.columns[c.phone],back=function(){listMenu(b);},src=M[s.metric].sources,chev=I.chevr;if(!O.real(s))return close();
  if(sub==="rank")return figures(b,"Ranked by",s.metric,function(m){O.unsort();lists(function(x){x.metric=m;delete x.reading;delete x.source;var w=O.win(m);if(w)x.window=w;else delete x.window;});back();},back);
  if(sub==="order")return choice(b,"Order",Object.keys(D.ordw).map(function(o){return [o,D.ordw[o]];}),s.order||"highest",function(v){O.unsort();lists(function(x){x.order=v;});},back);
  if(sub==="source")return choice(b,"Source",src.map(function(x){return [x,x];}),s.source||M[s.metric].source,function(v){lists(function(x){if(v===M[x.metric].source)delete x.source;else x.source=v;});},back);
  if(sub==="signal")return choice(b,"Signal",[["","None"]].concat(Object.keys(D.readings).map(function(r){return [r,O.name({name:r})];})),s.reading||"",function(v){O.unsort();lists(function(x){
    if(!v)return delete x.reading;var r=cp(D.readings[v]),n=x.name;["filter","trend","level","pct","type","source"].forEach(function(k){delete x[k];});Object.assign(x,r,{where:r.where||[]});if(n&&!product(n))x.name=n;});},back);
  if(sub==="cond")return figures(b,"Filter",null,function(m){
      if(m==="level"){if(!s.level)lists(function(x){x.level="day";x.pct=D.lpct;});return levelEditor(b,back);}
      if(m==="trend")return choice(b,"Trend 1d",[["up","Up"],["down","Down"]],s.trend,function(v){lists(function(x){x.trend=v;});},back);
      if(m==="type")return choice(b,"Type",D.types.slice(1).map(function(t){return [t,t];}),s.type,function(v){lists(function(x){x.type=v;});},back);
      editor(b,m,own(s).filter(function(x){return x.metric===m;})[0],function(n){lists(function(x){put(x.where,asOwn(n));});},back,subject({metric:m,window:O.win(m)},true));},
    back,[["level","Level"],["trend","Trend 1d"],["type","Type"]]);
  if(sub==="rename"){H=[];show(b,"Rename",'<div class="mmm one nm"><label><input autofocus maxlength="'+D.max[2]+'" aria-label="Name" value="'+esc(O.name(s))+'"></label></div>',back);
    var i=P.querySelector("input"),was=i.value,set=function(){var v=i.value.trim();if(v&&v!==was){was=v;lists(function(x){x.name=v;});}};i.onchange=set;i.onkeydown=function(e){if(e.key==="Enter"){set();back();}};return;}
  var o=O.origin(s),n=c.columns.filter(O.real).length;H=[];
  show(b,innerWidth<900?O.name(s):"",(own(s).length>D.max[1]?"":it("Ranked by","<b>"+esc(K.fn[s.metric])+"</b>"+chev,function(){listMenu(b,"rank");}))+it("Order","<b>"+esc(D.ordw[s.order||"highest"])+"</b>"+chev,function(){listMenu(b,"order");})
    +(src.length>1?it("Source","<b>"+esc(s.source||M[s.metric].source)+"</b>"+chev,function(){listMenu(b,"source");}):"")
    +it("Signal","<b>"+esc(s.reading?O.name({name:s.reading}):"None")+"</b>"+chev,function(){listMenu(b,"signal");})+'<hr><div class="mh">Filters</div>'
    +ownConds().map(function(x){return line(b,x,back);}).join("")
    +(own(s).length<D.max[1]?it(I.plus+"Filter",null,function(){listMenu(b,"cond");}):"")+"<hr>"+it(I.pencil+"Rename",null,function(){listMenu(b,"rename");})
    +(o?it(I.undo+"Reset",null,function(){var cs=cp(c.columns);cs[c.phone]=cp(o);O.unsort();O.save(cs);back();}):"")
    +(n>1?it(I.trash+"Remove",null,function(){var cs=cp(c.columns),k=c.phone;cs.splice(k,1);close();var f=cs.findIndex(O.real);O.save(cs,K.all[c.view]?-1:Math.max(0,f));}):""));}
//: A NEW LIST: one the theme had, or a figure to rank by; it opens at once
function newList(b,by){var c=O.config();function put(s){var cs=cp(c.columns);cs.push(s);close();O.save(cs,cs.length-1);}
  if(by)return figures(b,"Ranked by",null,function(m){var w=O.win(m),s={metric:m,order:"highest"};if(w)s.window=w;put(s);},function(){newList(b);});
  var had=c.columns.filter(O.real).map(function(s){return (O.origin(s)||{}).name;}),gone=D.proposed[c.view].filter(function(p){return had.indexOf(p.name)<0;});H=[];
  show(b,innerWidth<900?"New list":"",gone.map(function(p){return it(esc(O.name(p)),null,function(){put(cp(p));});}).join("")+(gone.length?"<hr>":"")+it("Ranked by",I.chevr,function(){newList(b,true);}));}
//: A PHONE: the sort, then the filters, each in its sheet
function sortSheet(b){var v=O.config().view,s=O.spec(),o=O.order(),ms=[s.metric].concat({levels:["level"],movers:["volume_x"],trend:["adx","rsi"],flows:["spot_cvd_pct","cvd_perps_pct"],positioning:["top_long","retail_long"]}[v]||[],["price_change","volume_usd","oi","oi_change","funding"])
    .filter(function(x,i,a){return a.indexOf(x)===i;});H=[];
  show(b,"Sort",ms.map(function(m){return it(esc(O.named(m)),m===o.m?O.arrow(o.o):"",function(){O.turn(m);close();},m===o.m?"on":"");}).join(""));}
function sheet(b){b=b||PG.querySelector('[data-g="sheet"]');var back=function(){sheet(b);},ty=S().types||[],c=O.config();H=[];
  var h=it("Type","<b>"+esc(tword(ty))+"</b>"+I.chevr,function(){types(b,back);})+conds().map(function(x){return line(b,x,back);}).join("")
    +((S().where||[]).length>=W.max?"":it(I.plus+"Filter",null,function(){add(b,back);}));
  h+='<div class="msf">'+it("Clear",null,function(){clear();back();},"clr")+it("Show "+O.rows(c.phone).length,null,close,"go")+"</div>";show(b,"Filters",h);}
//: A FLOW'S VENUES (Vincent, 2026-12-01: « cache les toujours derrière des i »)
function sources(b){var m=b.dataset.m,x=W.source[m];H=[];if(HL(m))return show(b,"",'<div class="mnt">'+W.who+"</div>",null,"about");show(b,K.fn[m],'<div class="mnt"><p>'+x[0]+"</p><p><b>"+x[1]+"</b>, every hour</p><p>"+x[2]+"</p></div>",null,"about");}
PG.addEventListener("click",function(e){var b=e.target.closest("button");if(!b)return;var d=b.dataset,g=d.g;
  if(d.cut!=null){close();return change(d.cut);}
  if(d.tf!=null){if(d.tf!==((S().tf)||"24h"))scope(function(n){n.tf=d.tf;});return;}
  if(g==="clear"){close();return clear();}
  if(!(d.edit!=null||(g&&g!=="more")||(d.l!=null&&+d.l>=0&&b.getAttribute("aria-pressed")==="true"&&b===OPEN)))return;
  EV=e;var was=AN,q=at(b);if(P){close();if(was===q)return;}
  if(d.edit!=null)return edit(b,d.edit);if(d.l!=null)return listMenu(b);
  ({types:types,add:add,sheet:sheet,sort:sortSheet,"new":newList,source:sources}[g]||function(){})(b);});
//: THE OPEN LIST'S PILL OPENS ITS MENU; one just chosen by this tap only opens the list
var OPEN=null;PG.addEventListener("click",function(e){var b=e.target.closest("[data-l]");OPEN=b&&b.getAttribute("aria-pressed")==="true"?b:null;},true);
document.addEventListener("keydown",function(e){if(e.key==="Escape"&&P){e.stopPropagation();close(true);}});
document.addEventListener("click",function(e){if(P&&e!==EV&&e.target.isConnected&&!P.contains(e.target)&&!e.target.closest(".oi-markets [data-g],.oi-markets [data-edit],.oi-markets [data-l]"))close();});
window.oiFilters={draw:draw,count:function(){return conds().length+((S().types||[]).length?1:0);},busy:function(){return BUSY||!!WANT;},close:close,sheet:sheet,
  //: AN OUTLOOK TILE'S UNIVERSE (M2): the asset type chosen as the menu chooses it, kept
  types:function(t){scope(function(n){n.types=t.slice();});}};
O.draw();
})();""".replace("@W@", json.dumps(_W, separators=(",", ":"), ensure_ascii=False))
