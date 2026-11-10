"""PROFILE › CAPITAL AND RISK, THE PAGE (Vincent's validated design, 2026-10-12): Portfolio › Risk since the Portfolio
mandate (§1.1, lot A), at /portfolio/risk — its former address /profile/capital sends on. Short labels and values —
never an explanatory sentence (Vincent, 2026-10-09).

1. The hero: the max risk per trade (Vincent, 2026-10-12) — a fixed amount or a share of the allocated capital —,
   the cap every order's risk is held under (`profile.budget`).
2. Budget: the allocated capital (`profile.json`), the base every order's risk is taken on; above the account it
   reads « $A > $V », ABOVE ACCOUNT.
3. Hyperliquid: the account mode and the read's time, amounts only, one row per balance where trading can
   happen — the main perp dex, the HIP-3 dexes the active strategies can trade (the only dexes read), the spot
   USDC — and the total of the perp dexes shown. A failed read is
   « Unknown », never 0.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from . import ui
from .profile import MODES, SPOT_TRADES, max_usd

D = Decimal
HREF = "/portfolio/risk"
UNKNOWN = "Unknown"

CSS = """<style>
.pf{padding:0 16px 32px}.pf .ptitle{padding:14px 0 0}
.pcard{margin-top:12px;padding:4px 16px;border-radius:14px;background:#111113;border:1px solid #1F1F24}
.pcard.hero{padding:16px}.pcard.hero i{display:block;font-style:normal;font-size:12px;letter-spacing:.06em;
 text-transform:uppercase;color:#8C8C88}
.pbig{display:flex;align-items:center;gap:10px;margin-top:6px;font-size:34px;font-weight:600;font-variant-numeric:tabular-nums}
.psub{margin-top:4px;font-size:14px;color:#9A9A96;font-variant-numeric:tabular-nums}
.pgh{display:flex;justify-content:space-between;gap:12px;margin:22px 0 0;font-size:11.5px;letter-spacing:.08em;
 text-transform:uppercase;color:#7A7A76}.pgh span+span{letter-spacing:0;text-transform:none;font-size:13px;color:#9A9A96}
.prow{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;padding:12px 0;
 border-bottom:1px solid rgba(255,255,255,.06)}.prow:last-child{border-bottom:0}
.prow .pk{font-size:15px}.prow .pv{text-align:right;font-size:15px;font-weight:600;font-variant-numeric:tabular-nums}
.prow small{display:block;margin-top:3px;font-size:13px;font-weight:400;color:#9A9A96}
.prow.tot .pk,.prow.tot .pv{font-weight:600}
.tg{display:inline-block;margin-top:5px;font-size:11px;font-weight:600;letter-spacing:.06em;padding:2px 7px;border-radius:5px;
 vertical-align:middle;background:#2A2110;color:#FBBF24}.tg[hidden]{display:none}
.pbtn{display:flex;align-items:center;justify-content:center;width:100%;min-height:46px;margin:4px 0 12px;border-radius:12px;
 border:1px solid #2A2A2F;background:#141416;color:#F2F2F0;font:500 15px inherit;font-family:inherit;cursor:pointer}
.pcard.hero .pbtn{margin:14px 0 0}
.scrim{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:55}
.sheet{position:fixed;z-index:60;background:#131316;border:1px solid #2A2A2F;display:flex;flex-direction:column;right:0;
 top:0;bottom:0;width:420px;max-width:100%}
.sheeth{display:flex;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid #1F1F24}
.sheeth h3{margin:0;flex:1;font-size:17px}.sheeth button{width:40px;height:40px;border-radius:12px;border:1px solid #2A2A2F;
 background:#141416;color:#F2F2F0;font-size:20px;cursor:pointer}
.sheetb{flex:1;overflow:auto;padding:16px}.sheetb label{display:block;font-size:12.5px;color:#9A9A96;margin-bottom:6px}
.sheetb input{width:100%;min-height:46px;border-radius:10px;border:1px solid #2A2A2F;background:#0E0E10;color:#F2F2F0;
 padding:0 12px;font:16px inherit;font-family:inherit}
.sheetb .neg{min-height:20px;margin-top:8px;font-size:13.5px}
.pseg{display:flex;gap:4px;margin-bottom:14px;padding:4px;border-radius:12px;background:#0E0E10;border:1px solid #1F1F24}
.pseg button{flex:1;min-height:38px;border:0;border-radius:9px;background:transparent;color:#9A9A96;font:500 15px inherit;
 font-family:inherit;cursor:pointer}.pseg button[aria-pressed=true]{background:#232327;color:#F2F2F0}
.sheetf{padding:12px 16px calc(12px + env(safe-area-inset-bottom,0px));border-top:1px solid #1F1F24}
.sheetf button{width:100%;min-height:46px;border-radius:12px;border:0;background:#F2F2F0;color:#0B0B0D;font:600 15px inherit;
 font-family:inherit;cursor:pointer}
@media(max-width:800px){.sheet{top:auto;left:0;width:100%;max-height:88vh;border-radius:18px 18px 0 0}}
@media(min-width:900px){.pf{max-width:640px;margin:0 auto;padding:0 0 40px}}
</style>"""

#: THE TWO SHEETS: the allocated capital (one amount), the max risk ($ or %, one value); each posted where the
#: dashboard already posts (`web_decide`, its header) and painted at once, as the next render will show it.
JS = r"""<script>(function(){
var L=document.getElementById("pflayer"),B=document.getElementById("pfstate");
function money(x){return "$"+x.toLocaleString("en-US",{minimumFractionDigits:x%1?2:0,maximumFractionDigits:2});}
function cents(x){return "$"+x.toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});}
function close(){L.innerHTML="";document.body.removeAttribute("data-still");}
function paint(){var d=B.dataset,acct=d.account===""?null:+d.account,a=d.allocated===""?null:+d.allocated;
  var above=acct!==null&&a!==null&&a>acct;
  document.getElementById("pfalloc").textContent=a===null?"—":money(a)+(above?" > "+cents(acct):"");
  document.getElementById("pftag").hidden=!above;
  var m=document.getElementById("pfmax"),sub=document.getElementById("pfmaxsub");
  if(!d.mode){m.textContent="—";sub.textContent="";return;}
  if(d.mode==="usd"){m.textContent=money(+d.value);sub.textContent="Fixed";}
  else{m.textContent=a===null?"—":money(Math.round(a*d.value)/100);sub.textContent=d.value+"% of allocated capital";}}
function sheet(title,inner,save){document.body.setAttribute("data-still","");
  L.innerHTML='<div class="scrim" id="pfscrim"></div><div class="sheet" role="dialog" aria-modal="true" aria-label="'+title+'">'+
    '<div class="sheeth"><h3>'+title+'</h3><button id="pfx" aria-label="Close">×</button></div>'+
    '<div class="sheetb">'+inner+'<div class="neg" id="pfsay"></div></div>'+
    '<div class="sheetf"><button id="pfsave">Save</button></div></div>';
  document.getElementById("pfscrim").onclick=close;document.getElementById("pfx").onclick=close;
  var i=document.getElementById("pfamt");i.focus();
  document.getElementById("pfsave").onclick=function(){var s=document.getElementById("pfsay"),b=save(i.value.trim());
    fetch(b[0],{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify(b[1])})
      .then(function(r){return r.json();}).then(function(j){if(!j.ok){s.textContent=j.say||"Not saved";return;}
        b[2](j);paint();close();}).catch(function(){s.textContent="Not saved";});};}
document.getElementById("pfchange").onclick=function(){
  sheet("Allocated capital",'<label for="pfamt">Amount · $</label><input id="pfamt" inputmode="decimal" autocomplete="off" value="'+
    B.dataset.allocated+'">',function(v){return ["/api/profile/allocated",{amount:v},function(j){B.dataset.allocated=j.allocated_usd;}];});};
document.getElementById("pfrisk").onclick=function(){var mode=B.dataset.mode||"pct";
  sheet("Max risk per trade",'<div class="pseg" role="group"><button type="button" data-m="usd">$</button>'+
    '<button type="button" data-m="pct">%</button></div><label for="pfamt" id="pflab"></label>'+
    '<input id="pfamt" inputmode="decimal" autocomplete="off" value="'+(B.dataset.mode?B.dataset.value:"")+'">',
    function(v){return ["/api/profile/risk",{mode:mode,value:v},function(j){B.dataset.mode=j.risk.mode;B.dataset.value=j.risk.value;}];});
  function seg(){document.querySelectorAll(".pseg button").forEach(function(b){b.setAttribute("aria-pressed",b.dataset.m===mode);});
    document.getElementById("pflab").textContent=mode==="usd"?"Amount · $":"Allocated capital · %";}
  document.querySelectorAll(".pseg button").forEach(function(b){b.onclick=function(){mode=b.dataset.m;seg();};});seg();};
document.addEventListener("keydown",function(e){if(e.key==="Escape")close();});
})();</script>"""


def money(x) -> str:
    """$400, $400.50 — a typed amount, its decimals only when it has some."""
    x = D(str(x))
    return f"${x:,.0f}" if x == x.to_integral() else f"${x:,.2f}"


def cents(x) -> str:
    return f"${D(str(x)):,.2f}"


def _paris(ms_: int):
    return datetime.fromtimestamp(ms_ / 1000, timezone.utc).astimezone(ui.PARIS)


def day(ms_: int) -> str:
    return f"{_paris(ms_).day} {_paris(ms_):%b}"


def day_time(ms_: int) -> str:
    return f"{day(ms_)} {_paris(ms_):%H:%M}"


def row(label: str, value: str, *, sub: str = "", tg: str = "", cls: str = "", vid: str = "") -> str:
    return (f'<div class="prow{" " + cls if cls else ""}"><div><div class="pk">{ui.h(label)}</div>{tg}</div>'
            f'<div class="pv"{f" id={chr(34)}{vid}{chr(34)}" if vid else ""}>{value}'
            f'{f"<small>{sub}</small>" if sub else ""}</div></div>')


def balances(account: dict, strategy_dexes: set) -> dict:
    """What the Hyperliquid block shows: `{"ok", "mode", "at_ms", "rows": [(label, value|None, usable|None,
    kind)], "total", "account"}` — `None` for every figure when the read failed (never 0)."""
    read, ok = account.get("read"), bool(account.get("ok"))
    perps = (read or {}).get("perps") or {"": None}
    shown = [""] + sorted(d for d, b in perps.items() if d and (
        d in strategy_dexes or (b and (D(b["value"]) > 0 or D(b["usable"]) > 0))))
    shown += sorted(d for d in strategy_dexes if d not in shown and not read)
    mode = (read or {}).get("mode")
    rows = []
    for d in shown:
        b = perps.get(d) if ok else None
        rows.append((f"Perps · {d or 'Hyperliquid'}", b and D(b["value"]), b and D(b["usable"]), "perp"))
    spot_trades = ok and mode in SPOT_TRADES
    spot = D(read["spot_usdc"]) if ok else None
    rows.append(("Spot · trading" if spot_trades else "Spot", spot, None, "spot"))
    total = sum((r[1] for r in rows if r[3] == "perp"), D(0)) if ok else None
    return {"ok": ok, "mode": MODES.get(mode, UNKNOWN) if ok else UNKNOWN, "at_ms": (read or {}).get("at_ms"),
            "rows": rows, "total": total, "account": (spot if spot_trades else total) if ok else None}


def capital_page(*, profile, risk, account: dict, strategy_dexes: set) -> str:
    """Portfolio › Risk, from `profile.json` (the allocated capital, the max risk) and the account's read."""
    from . import portfolio_page
    return ui.shell("Risk", "Portfolio", portfolio_page.frame("Risk", capital_body(
        profile=profile, risk=risk, account=account, strategy_dexes=strategy_dexes)))


def capital_body(*, profile, risk, account: dict, strategy_dexes: set) -> str:
    """The view's body: no title, no way back — Portfolio's views bar names it and leads elsewhere."""
    alloc = D(str(profile["allocated_usd"])) if profile else None
    # -- 1. the hero: the max risk per trade, the cap every order's risk is held under
    if risk is None:
        big, sub = "—", ""
    elif risk["mode"] == "usd":
        big, sub = money(risk["value"]), "Fixed"
    else:
        big = "—" if alloc is None else money(max_usd(risk, alloc).quantize(D("0.01")))
        sub = f"{D(risk['value']).normalize():f}% of allocated capital"
    hero = (f'<div class="pbig" id="pfmax">{big}</div><div class="psub" id="pfmaxsub">{ui.h(sub)}</div>'
            f'<button class="pbtn" id="pfrisk">Change max risk</button>')
    # -- 2. the budget: the allocated capital, the base every order's risk is taken on
    hl = balances(account, strategy_dexes)
    acct = hl["account"]
    above = alloc is not None and acct is not None and alloc > acct
    a_val = "—" if alloc is None else f"{money(alloc)} &gt; {cents(acct)}" if above else money(alloc)
    a_tag = f'<span class="tg" id="pftag"{"" if above else " hidden"}>ABOVE ACCOUNT</span>'
    state = (f'<div id="pfstate" hidden data-account="{"" if acct is None else acct}" '
             f'data-allocated="{"" if alloc is None else alloc}" data-mode="{risk["mode"] if risk else ""}" '
             f'data-value="{risk["value"] if risk else ""}"></div>')
    budget = (f'<section class="pcard">{row("Allocated capital", a_val, tg=a_tag, vid="pfalloc")}'
              f'<button class="pbtn" id="pfchange">Change allocated capital</button></section>')
    # -- 3. Hyperliquid: amounts only
    when = (f'{hl["mode"]} · {day_time(hl["at_ms"])}' if hl["ok"] else
            f'{UNKNOWN} · last {day_time(hl["at_ms"])}' if hl["at_ms"] else UNKNOWN)
    lines = [row(label, UNKNOWN) if value is None else
             row(label, cents(value), sub=f"usable {cents(usable)}" if usable is not None else "")
             for label, value, usable, _kind in hl["rows"]]
    lines.append(row("Total perps", UNKNOWN if hl["total"] is None else cents(hl["total"]), cls="tot"))
    return (CSS + f'<div class="pf">{state}'
            f'<section class="pcard hero"><i>Max risk per trade</i>{hero}</section>'
            f'<div class="pgh"><span>Budget</span></div>{budget}'
            f'<div class="pgh"><span>Hyperliquid</span><span>{ui.h(when)}</span></div>'
            f'<section class="pcard">{"".join(lines)}</section></div><div id="pflayer"></div>' + JS)


#: PORTFOLIO › SETTINGS (Portfolio mandate rev. 3 §1.8): Notifications, the account, the network — never the risk
SETTINGS = "/portfolio/settings"


def settings_page(*, address) -> str:
    """Settings: « Notifications › » (its page), the account's short address, the network as a label."""
    from . import network
    from .profile import short_address
    rows = ('<a class="pset" href="profile/notifications/"><span>Notifications</span><b>›</b></a>'
            + (f'<div class="pset"><span>Account</span><b>{ui.h(short_address(address))}</b></div>' if address else "")
            + (f'<div class="pset"><span>Network</span><b>{ui.h(network.shown())}</b></div>' if network.shown() else ""))
    from . import portfolio_page
    return ui.shell("Settings", "Portfolio", portfolio_page.frame("Settings", f'<div class="psets">{rows}</div>'))


# -- Portfolio › Risk and Set my risk (Portfolio mandate rev. 3 §1.5, the v9 mockups) -------------------------------
SET = "/portfolio/risk/set"
#: THE PRODUCT'S CHOICES IN ONE GESTURE (§1.5, outside the capital contract): the drawdown's and the max loss's
DD_CHIPS, DD_PICKED = ("10", "20", "30"), "20"
LOSS_CHIPS, LOSS_PICKED = ("0.5", "1", "2"), "1"
DD_TIP = "Sizes each trade. Not a limit on your account."


def _pct(x) -> str:
    return f"{D(str(x)).normalize():f}%"


def _share(loss, account) -> "str | None":
    """The max loss as a share of the account, to the tenth of a percent (§1.5); unknown without the account."""
    if loss is None or not account:
        return None
    return f"{(D(str(loss)) / D(str(account)) * 100).quantize(D('0.1'))}%"


def risk_rows(*, alloc, dd, risk, account) -> str:
    """THE THREE SETTINGS (§1.5): each its value and what it gives, each reopening its question; « — » for one not set."""
    from . import profile
    target = profile.daily_target(alloc, dd) if alloc is not None and dd is not None else None
    loss = max_usd(risk, alloc) if risk is not None and alloc is not None else None
    loss_text = ("—" if risk is None else f"{_pct(risk['value'])} · {money(loss.quantize(D('0.01')))}"
                 if risk["mode"] == "pct" and loss is not None else money(risk["value"]))
    share = _share(loss, account)

    def line(q, label, value, *, tip="", sub=""):
        return (f'<div class="pset rk"><span>{label}{tip}</span><a href="{SET.lstrip("/")}/?q={q}">'
                f'<b>{value}</b><i>›</i>{f"<small>{sub}</small>" if sub else ""}</a></div>')
    return (line(1, "Trading capital", "—" if alloc is None else money(alloc))
            + line(2, "Max drawdown", "—" if dd is None else
                   f"{_pct(dd)} · {money(target.quantize(D(1)))} daily swing", tip=ui.info(DD_TIP))
            + line(3, "Max loss per trade", loss_text, sub=f"{share} of account" if share else ""))


def risk_page(*, alloc, dd, risk, account) -> str:
    """Portfolio › Risk (§1.5): three lines; while one is missing, « Set my risk » opens the first missing question."""
    from . import portfolio_page
    body = f'<div class="psets">{risk_rows(alloc=alloc, dd=dd, risk=risk, account=account)}</div>'
    missing = next((q for q, x in ((1, alloc), (2, dd), (3, risk)) if x is None), None)
    if missing:
        body += f'<div class="psets"><a class="btn go" href="{SET.lstrip("/")}/?q={missing}">Set my risk</a></div>'
    return ui.shell("Risk", "Portfolio", portfolio_page.frame("Risk", body))


def _field(name, value, unit) -> str:
    return (f'<div class="mrfield"><input name="{name}" inputmode="decimal" autocomplete="off" value="{ui.h(value)}">'
            f'<span>{unit}</span></div>')


def _chips(name, values, picked) -> str:
    return '<div class="mrchips">' + "".join(
        f'<button type="button" data-fill="{v}" data-for="{name}"{" class=on" if v == picked else ""}>{v}%</button>'
        for v in values) + "</div>"


def set_page(*, alloc, dd, risk, account) -> str:
    """SET MY RISK (§1.5): three full screens, one figure each — the trading capital (« Account $x » fills it), the
    tolerated drawdown (10 · 20 · 30 %, its daily swing per trade and its ⓘ), the max loss per trade (0.5 · 1 · 2 %, its
    amount and its share of the account); each Continue saves its answer, Save the last, then Portfolio says « Saved ».
    Opened on the question asked (`?q=`), else the first missing."""
    first = next((q for q, x in ((1, alloc), (2, dd), (3, risk)) if x is None), 1)
    #: A MAX LOSS SET IN DOLLARS reopens as its share of the capital, never on a default (independent review of UX-P2)
    loss = (risk["value"] if risk and risk["mode"] == "pct" else
            f"{(D(str(risk['value'])) / alloc * 100).quantize(D('0.01')).normalize():f}" if risk and alloc else LOSS_PICKED)
    acct = (f'<div class="mrchips"><button type="button" data-fill="{D(str(account)).quantize(D("0.01"))}" '
            f'data-for="capital">Account {cents(account)}</button></div>' if account else "")
    steps = (
        f'<section data-q="1"><div class="mrstep">Set my risk · 1 of 3</div><div class="mrq">What is your trading capital?'
        f'</div>{_field("capital", "" if alloc is None else f"{D(str(alloc)).normalize():f}", "$")}{acct}'
        f'<button type="button" class="btn go" data-save="1">Continue</button></section>'
        f'<section data-q="2" hidden><div class="mrstep">Set my risk · 2 of 3</div><div class="mrq">How far can your trading '
        f'capital fall from its peak?</div>{_field("drawdown", f"{dd.normalize():f}" if dd is not None else DD_PICKED, "%")}'
        f'{_chips("drawdown", DD_CHIPS, f"{dd.normalize():f}" if dd is not None else DD_PICKED)}'
        f'<div class="mrhint"><b data-dt></b> daily swing per trade{ui.info(DD_TIP)}</div>'
        f'<button type="button" class="btn go" data-save="2">Continue</button></section>'
        f'<section data-q="3" hidden><div class="mrstep">Set my risk · 3 of 3</div><div class="mrq">The most you accept '
        f'to lose on one trade?</div>{_field("loss", loss, "%")}'
        f'{_chips("loss", LOSS_CHIPS, loss)}'
        f'<div class="mrhint"><b data-ml></b> per trade<span data-share></span></div>'
        f'<button type="button" class="btn go" data-save="3">Save</button></section>')
    data = (f' data-first="{first}" data-account="{"" if not account else D(str(account))}"'
            f' data-capital="{"" if alloc is None else D(str(alloc))}"')
    back = '<a class="back sec mrback" href="portfolio/risk/">‹ Back</a>'
    return ui.shell("Set my risk", "Portfolio", f'{back}<div class="mrisk"{data}>{steps}</div>' + SET_JS, tabs=False)


SET_JS = r"""<script>(function(){
var R=document.querySelector(".mrisk");if(!R)return;
var q=+(new URLSearchParams(location.search).get("q")||R.dataset.first)||1,acct=+R.dataset.account||0;
function show(n){q=n;R.querySelectorAll("section").forEach(function(s){s.hidden=+s.dataset.q!==n;});hint();}
function val(n){var i=R.querySelector('input[name="'+n+'"]');return i?i.value.trim().replace(/[$,%\s]/g,""):"";}
function cap(){return +val("capital")||+R.dataset.capital||0;}
function usd(x,d){return "$"+x.toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});}
//: THE AMOUNTS EACH ANSWER GIVES (§1.5): the daily swing per trade, capital × drawdown ÷ 2.5 ÷ √365; the max loss and
//: its share of the account
function hint(){var c=cap(),dd=+val("drawdown"),l=+val("loss"),dt=R.querySelector("[data-dt]"),
  ml=R.querySelector("[data-ml]"),sh=R.querySelector("[data-share]");
  if(dt)dt.textContent=c&&dd?usd(Math.round(c*dd/100/2.5/Math.sqrt(365)),0):"—";
  if(ml)ml.textContent=c&&l?usd(c*l/100,c*l%100?2:0):"—";
  if(sh)sh.textContent=c&&l&&acct?" · "+(c*l/acct).toFixed(1)+"% of account":"";}
R.addEventListener("input",hint);
R.addEventListener("click",function(e){var c=e.target.closest("[data-fill]");if(c){
    var i=R.querySelector('input[name="'+c.dataset.for+'"]');i.value=c.dataset.fill;
    c.parentNode.querySelectorAll("button").forEach(function(b){b.classList.toggle("on",b===c);});hint();return;}
  var s=e.target.closest("[data-save]");if(!s)return;var n=+s.dataset.save;
  var call=n===1?["/api/profile/allocated",{amount:val("capital")}]:n===2?["/api/profile/drawdown",{value:val("drawdown")}]
    :["/api/profile/risk",{mode:"pct",value:val("loss")}];
  s.disabled=true;fetch(call[0],{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify(call[1])}).then(function(r){return r.json();}).then(function(j){s.disabled=false;
    if(!j.ok)return oiUI.toast(false,j.say||"Not saved","");
    if(n<3)return show(n+1);
    try{sessionStorage.setItem("oiSaved","1");}catch(x){}location.href="/portfolio/";})
  .catch(function(){s.disabled=false;oiUI.toast(false,"Not saved","");});});
show(q);})();</script>"""


def render(root, *, address, strategy_dexes, now_ms: int) -> dict:
    """Risk and Set my risk at their addresses, for the every-minute render; the former address sending on; Settings."""
    from . import portfolio_page, profile
    p = profile.read_profile(root)
    alloc = D(str(p["allocated_usd"])) if p else None
    figures = dict(alloc=alloc, dd=profile.read_max_drawdown(root), risk=profile.read_risk(root),
                   account=portfolio_page.VALUE)
    return {ui.file_of(HREF): risk_page(**figures), ui.file_of(SET): set_page(**figures),
            "profile/capital/index.html": portfolio_page.former("profile/capital/index.html"),
            ui.file_of(SETTINGS): settings_page(address=address)}
