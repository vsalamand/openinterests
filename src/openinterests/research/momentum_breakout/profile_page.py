"""PROFILE › CAPITAL AND RISK, THE PAGE (Vincent's validated design, 2026-10-12): display only, reached from the
account menu (`ui.shell`), a detail page at /profile/capital. Short labels, values and coloured tags — never an
explanatory sentence (Vincent, 2026-10-09).

1. The hero: the max risk per trade IN USE — 1 % of the reference capital (`capital.json`), the current global
   cap, not each trade's risk.
2. Budget: the allocated capital (`profile.json`) — above the account it reads « $A > $V », ABOVE ACCOUNT;
   otherwise NOT IN USE —, and the risk base min(allocated, account), a FUTURE RULE, with no 1R value.
3. Hyperliquid: the account mode and the read's time, one row per balance where trading can happen — the main
   perp dex, the HIP-3 dexes the active strategies can trade or that hold a balance (never Testnet's empty test
   dexes), the spot USDC — and the total of the perp dexes shown. A failed read is « Unknown », never 0.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from . import market, testnet, ui
from .profile import MODES, SPOT_TRADES
from .record import ms

D = Decimal
HREF = "/profile/capital"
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
 background:#1C1C20;color:#9A9A96;vertical-align:middle}.pbig .tg{margin-top:0}
.tg[hidden]{display:none}.tg.ok{background:#13241A;color:#4ADE80}.tg.warn{background:#2A2110;color:#FBBF24}.tg.bad{background:#2A1418;color:#FB7185}
.pbtn{display:flex;align-items:center;justify-content:center;width:100%;min-height:46px;margin:4px 0 12px;border-radius:12px;
 border:1px solid #2A2A2F;background:#141416;color:#F2F2F0;font:500 15px inherit;font-family:inherit;cursor:pointer}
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
.sheetf{padding:12px 16px calc(12px + env(safe-area-inset-bottom,0px));border-top:1px solid #1F1F24}
.sheetf button{width:100%;min-height:46px;border-radius:12px;border:0;background:#F2F2F0;color:#0B0B0D;font:600 15px inherit;
 font-family:inherit;cursor:pointer}
@media(max-width:800px){.sheet{top:auto;left:0;width:100%;max-height:88vh;border-radius:18px 18px 0 0}}
@media(min-width:900px){.pf{max-width:640px;margin:0 auto;padding:0 0 40px}}
</style>"""

#: THE SHEET: one amount, Save, posted where the dashboard already posts (`web_decide`, its header). The page is
#: rendered every minute: the saved amount is painted at once, as the next render will show it.
JS = r"""<script>(function(){
var L=document.getElementById("pflayer"),B=document.getElementById("pfbudget");
function money(x){return "$"+x.toLocaleString("en-US",{minimumFractionDigits:x%1?2:0,maximumFractionDigits:2});}
function close(){L.innerHTML="";document.body.removeAttribute("data-still");}
function paint(a){var acct=B.dataset.account===""?null:+B.dataset.account,v=document.getElementById("pfalloc"),
  r=document.getElementById("pfbase");var above=acct!==null&&a>acct;
  v.textContent=money(a)+(above?" > $"+acct.toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2}):"");
  document.getElementById("pftag").outerHTML=above?'<span class="tg warn" id="pftag">ABOVE ACCOUNT</span>':
    '<span class="tg" id="pftag">NOT IN USE</span>';
  r.textContent=acct===null?"Unknown":money(Math.min(a,acct));}
document.getElementById("pfchange").onclick=function(){
  document.body.setAttribute("data-still","");
  L.innerHTML='<div class="scrim" id="pfscrim"></div><div class="sheet" role="dialog" aria-modal="true" aria-label="Allocated capital">'+
    '<div class="sheeth"><h3>Allocated capital</h3><button id="pfx" aria-label="Close">×</button></div>'+
    '<div class="sheetb"><label for="pfamt">Amount · $</label><input id="pfamt" inputmode="decimal" autocomplete="off" value="'+
    (B.dataset.allocated||"")+'"><div class="neg" id="pfsay"></div></div>'+
    '<div class="sheetf"><button id="pfsave">Save</button></div></div>';
  document.getElementById("pfscrim").onclick=close;document.getElementById("pfx").onclick=close;
  var i=document.getElementById("pfamt");i.focus();
  document.getElementById("pfsave").onclick=function(){var s=document.getElementById("pfsay");
    fetch("/api/profile/allocated",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
      body:JSON.stringify({amount:i.value.trim()})}).then(function(r){return r.json();}).then(function(j){
      if(!j.ok){s.textContent=j.say||"Not saved";return;}
      B.dataset.allocated=j.allocated_usd;paint(+j.allocated_usd);close();
    }).catch(function(){s.textContent="Not saved";});};};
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


def set_ms(text: str) -> int:
    """`capital.json`'s date, with or without its milliseconds (the admin form writes either)."""
    try:
        return ms(text)
    except ValueError:
        return int(datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp() * 1000)


def tag(word: str, kind: str = "", ident: str = "") -> str:
    return f'<span class="tg{" " + kind if kind else ""}"{f" id={chr(34)}{ident}{chr(34)}" if ident else ""}>{ui.h(word)}</span>'


def row(label: str, value: str, *, sub: str = "", tg: str = "", cls: str = "", vid: str = "") -> str:
    return (f'<div class="prow{" " + cls if cls else ""}"><div><div class="pk">{ui.h(label)}</div>{tg}</div>'
            f'<div class="pv"{f" id={chr(34)}{vid}{chr(34)}" if vid else ""}>{value}'
            f'{f"<small>{sub}</small>" if sub else ""}</div></div>')


def balances(account: dict, strategy_dexes: set) -> dict:
    """What the Hyperliquid block shows: `{"ok", "mode", "at_ms", "rows": [(label, value|None, usable|None,
    trading)], "total", "account"}` — `None` for every figure when the read failed (never 0)."""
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
    rows.append(("Spot · trading" if spot_trades else "Spot", spot, None, "spot" if spot_trades else "idle"))
    total = sum((r[1] for r in rows if r[3] == "perp"), D(0)) if ok else None
    return {"ok": ok, "mode": MODES.get(mode, UNKNOWN) if ok else UNKNOWN, "at_ms": (read or {}).get("at_ms"),
            "rows": rows, "total": total, "account": (spot if spot_trades else total) if ok else None}


def capital_page(*, capital, profile, account: dict, strategy_dexes: set) -> str:
    """The page, from `capital.json`, `profile.json` and the account's read (`profile.account`)."""
    # -- 1. the hero: the cap in use
    if capital:
        ref = D(str(capital["reference_usd"]))
        hero = (f'<div class="pbig">{money(ref * testnet.RISK_FRACTION)}{tag("IN USE", "ok")}</div>'
                f'<div class="psub">{testnet.RISK_FRACTION * 100:.0f} % · reference {money(ref)} · '
                f'{day(set_ms(capital["set_at"]))}</div>')
    else:
        hero = '<div class="pbig">—</div>'
    # -- 2. the budget
    hl = balances(account, strategy_dexes)
    acct = hl["account"]
    alloc = D(str(profile["allocated_usd"])) if profile else None
    if alloc is None:
        a_val, a_tag = "—", '<span class="tg" id="pftag" hidden></span>'
    elif acct is not None and alloc > acct:
        a_val, a_tag = f"{money(alloc)} &gt; {cents(acct)}", tag("ABOVE ACCOUNT", "warn", "pftag")
    else:
        a_val, a_tag = money(alloc), tag("NOT IN USE", ident="pftag")
    base = UNKNOWN if acct is None else "—" if alloc is None else (
        money(alloc) if alloc <= acct else cents(acct))
    budget = (f'<section class="pcard" id="pfbudget" data-account="{"" if acct is None else acct}" '
              f'data-allocated="{"" if alloc is None else alloc}">'
              f'{row("Allocated capital", a_val, tg=a_tag, vid="pfalloc")}'
              f'{row("Risk base", f"<span id=pfbase>{base}</span>", tg=tag("FUTURE RULE"))}'
              f'<button class="pbtn" id="pfchange">Change allocated capital</button></section>')
    # -- 3. Hyperliquid
    when = (f'{hl["mode"]} · {day_time(hl["at_ms"])}' if hl["ok"] else
            f'{UNKNOWN} · last {day_time(hl["at_ms"])}' if hl["at_ms"] else UNKNOWN)
    lines = []
    for label, value, usable, kind in hl["rows"]:
        if value is None:
            lines.append(row(label, UNKNOWN))
        elif kind == "idle":
            lines.append(row(label, cents(value), tg=tag("NOT TRADING")))
        else:
            ready = (usable if usable is not None else value) > 0
            lines.append(row(label, cents(value), sub=f"usable {cents(usable)}" if usable is not None else "",
                             tg=tag("READY", "ok") if ready else tag("EMPTY", "bad")))
    lines.append(row("Total perps", UNKNOWN if hl["total"] is None else cents(hl["total"]), cls="tot"))
    body = (CSS + f'<a class="backbtn" href="index.html" aria-label="Back" '
            f'onclick="if(history.length&gt;1){{history.back();return false}}">{market.BACK}</a>'
            f'<div class="pf"><div class="ptitle">Capital and risk</div>'
            f'<section class="pcard hero"><i>Max risk per trade</i>{hero}</section>'
            f'<div class="pgh"><span>Budget</span></div>{budget}'
            f'<div class="pgh"><span>Hyperliquid</span><span>{ui.h(when)}</span></div>'
            f'<section class="pcard">{"".join(lines)}</section></div><div id="pflayer"></div>' + JS)
    return ui.shell("Capital and risk", "", body, tabs=False)


def render(root, *, address, strategy_dexes, now_ms: int) -> dict:
    """The page's file, at its address, for the every-minute render."""
    from . import profile, record
    page = capital_page(capital=record.read_capital(root), profile=profile.read_profile(root),
                        account=profile.account(root, address, now_ms=now_ms),
                        strategy_dexes=set(strategy_dexes or ()))
    return {ui.file_of(HREF): page}

