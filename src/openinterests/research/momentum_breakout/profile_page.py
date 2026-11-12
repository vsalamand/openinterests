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

from decimal import Decimal

from . import ui
from .profile import max_usd

D = Decimal
HREF = "/portfolio/risk"

CSS = """<style>
.pf{padding:0 16px 32px}.pf .ptitle{padding:14px 0 0}
.pf>.back{display:inline-block;margin:8px 0 0}.pf>.back+.ptitle{padding-top:0}
.pcard{margin-top:12px;padding:4px 16px;border-radius:14px;background:var(--oi-panel);border:1px solid var(--oi-line)}
.pcard.hero{padding:16px}.pcard.hero i{display:block;font-style:normal;font-size:var(--oi-fs-xs);letter-spacing:.06em;
 text-transform:uppercase;color:var(--oi-sub)}
.pbig{display:flex;align-items:center;gap:10px;margin-top:6px;font-size:var(--oi-fs-xxl);font-weight:600;font-variant-numeric:tabular-nums}
.psub{margin-top:4px;font-size:var(--oi-fs-md);color:var(--oi-sub);font-variant-numeric:tabular-nums}
.pgh{display:flex;justify-content:space-between;gap:12px;margin:22px 0 0;font-size:var(--oi-fs-xs);letter-spacing:.08em;
 text-transform:uppercase;color:#7A7A76}.pgh span+span{letter-spacing:0;text-transform:none;font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.prow{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;padding:12px 0;
 border-bottom:1px solid rgba(255,255,255,.06)}.prow:last-child{border-bottom:0}
.prow .pk{font-size:var(--oi-fs-md)}.prow .pv{text-align:right;font-size:var(--oi-fs-md);font-weight:600;font-variant-numeric:tabular-nums}
.prow small{display:block;margin-top:3px;font-size:var(--oi-fs-sm);font-weight:400;color:var(--oi-sub)}
.prow.tot .pk,.prow.tot .pv{font-weight:600}
.tg{display:inline-block;margin-top:5px;font-size:var(--oi-fs-xs);font-weight:600;letter-spacing:.06em;padding:2px 7px;border-radius:5px;
 vertical-align:middle;background:#2A2110;color:#FBBF24}.tg[hidden]{display:none}
.pbtn{display:flex;align-items:center;justify-content:center;width:100%;min-height:46px;margin:4px 0 12px;border-radius:12px;
 border:1px solid var(--oi-line2);background:var(--oi-raise);color:var(--oi-text);font:500 var(--oi-fs-md) inherit;font-family:inherit;cursor:pointer}
.pcard.hero .pbtn{margin:14px 0 0}
.scrim{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:55}
.sheet{position:fixed;z-index:60;background:#131316;border:1px solid var(--oi-line2);display:flex;flex-direction:column;right:0;
 top:0;bottom:0;width:420px;max-width:100%}
.sheeth{display:flex;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid var(--oi-line)}
.sheeth h3{margin:0;flex:1;font-size:var(--oi-fs-lg)}.sheeth button{width:40px;height:40px;border-radius:12px;border:1px solid var(--oi-line2);
 background:var(--oi-raise);color:var(--oi-text);font-size:var(--oi-fs-xl);cursor:pointer}
.sheetb{flex:1;overflow:auto;padding:16px}.sheetb label{display:block;font-size:var(--oi-fs-sm);color:var(--oi-sub);margin-bottom:6px}
.sheetb input{width:100%;min-height:46px;border-radius:10px;border:1px solid var(--oi-line2);background:#0E0E10;color:var(--oi-text);
 padding:0 12px;font:var(--oi-fs-lg) inherit;font-family:inherit}
.sheetb .neg{min-height:20px;margin-top:8px;font-size:var(--oi-fs-sm)}
/* NOTIFICATIONS' SEGMENTED CHOICE, ITS OWN NAME (overall review 52): it took Markets' « .pseg » and both restyled
   each other; the declarations it received from Markets' sheet are written here, so its look is unchanged */
.nseg{display:flex;gap:4px;margin-bottom:14px;padding:4px;border-radius:12px;background:#0E0E10;border:1px solid var(--oi-line)}
.nseg button{min-height:38px;padding:0 12px;border-radius:10px;border:1px solid var(--oi-line2);background:none;color:var(--oi-text);
 font:500 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}.nseg button{border:0}
.nseg button{flex:1;min-height:38px;border:0;border-radius:9px;background:transparent;color:var(--oi-sub);font:500 var(--oi-fs-md) inherit;
 font-family:inherit;cursor:pointer}.nseg button[aria-pressed=true]{background:var(--oi-chip);color:var(--oi-text)}
.sheetf{padding:12px 16px calc(12px + env(safe-area-inset-bottom,0px));border-top:1px solid var(--oi-line)}
.sheetf button{width:100%;min-height:46px;border-radius:12px;border:0;background:var(--oi-text);color:#0B0B0D;font:600 var(--oi-fs-md) inherit;
 font-family:inherit;cursor:pointer}
@media(max-width:800px){.sheet{top:auto;left:0;width:100%;max-height:88vh;border-radius:18px 18px 0 0}}
@media(min-width:900px){.pf{max-width:640px;margin:0 auto;padding:0 0 40px}}
</style>"""

#: THE TWO SHEETS: the allocated capital (one amount), the max risk ($ or %, one value); each posted where the
#: dashboard already posts (`web_decide`, its header) and painted at once, as the next render will show it.
def money(x) -> str:
    """$400, $400.50 — a typed amount, its decimals only when it has some."""
    x = D(str(x))
    return f"${x:,.0f}" if x == x.to_integral() else f"${x:,.2f}"


def cents(x) -> str:
    return f"${D(str(x)):,.2f}"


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


def risk_rows(*, alloc, dd, risk, account, back="/portfolio/risk/") -> str:
    """THE THREE SETTINGS (§1.5): each its value and what it gives, each reopening its question; « — » for one not set."""
    from . import profile
    target = profile.daily_target(alloc, dd) if alloc is not None and dd is not None else None
    loss = max_usd(risk, alloc) if risk is not None and alloc is not None else None
    loss_text = ("—" if risk is None else f"{_pct(risk['value'])} · {money(loss.quantize(D('0.01')))}"
                 if risk["mode"] == "pct" and loss is not None else money(risk["value"]))
    share = _share(loss, account)

    def line(q, label, value, *, tip="", sub=""):
        return (f'<div class="pset rk"><span>{label}{tip}</span><a href="{SET.lstrip("/")}/?q={q}&amp;from={back}">'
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
        body += f'<div class="psets"><a class="btn go" href="{SET.lstrip("/")}/?q={missing}&amp;from=/portfolio/risk/">Set my risk</a></div>'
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
    from .market import back as _back
    back = _back("portfolio/risk/", cls="mrback", attrs=" data-from")
    return ui.shell("Set my risk", "Portfolio", f'<div class="oacct">{back}<div class="mrisk"{data}>{steps}</div></div>' + SET_JS,
                    tabs=False)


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
    try{sessionStorage.setItem("oiSaved","1");}catch(x){}location.href=from();})
  .catch(function(){s.disabled=false;oiUI.toast(false,"Not saved","");});});
//: BACK WHERE IT WAS OPENED FROM (revue 52, 2026-11-10: from the trade block, the asset and its preparation; from Risk,
//: Risk), « from » a path of this site only — else Portfolio
function from(){var f=new URLSearchParams(location.search).get("from")||"";return /^\/(?!\/)[\w\/.?=&-]*$/.test(f)?f:"/portfolio/";}
var bk=document.querySelector("[data-from]");if(bk&&new URLSearchParams(location.search).get("from"))bk.href=from();
show(q);})();</script>"""


def now(root, which: str, *, address, now_ms: int) -> str:
    """RISK, OR SET MY RISK (`which` « set »), RENDERED NOW for the desk (Vincent, 2026-11-10: the Profile saved shows
    at once): the Profile read now; the account's value as Portfolio's render last read it (`account_history`'s kept
    answer, no read here), its share unsaid when that read is old or failed."""
    from . import account_history, network, portfolio_page as pf, profile
    try:
        got = account_history.portfolio(root, network.current(), None, now_ms=now_ms)
        value = pf._points(got["periods"]["week"]["accountValueHistory"])[-1][1] if got and pf._known(got, now_ms) else None
    except Exception:                                   # noqa: BLE001 — unread: no share said
        value = None
    p = profile.read_profile(root)
    figures = dict(alloc=D(str(p["allocated_usd"])) if p else None, dd=profile.read_max_drawdown(root),
                   risk=profile.read_risk(root), account=value)
    with ui.account(address, profile.risk_steps(root)):
        return (set_page if which == "set" else risk_page)(**figures)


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
