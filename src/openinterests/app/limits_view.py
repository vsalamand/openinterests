"""THE TWO DAY LIMITS ON SCREEN (epic-spotting-notifications, S3, « Quiet at the limits »; mock-ups of framing
95-spotting-notifications, COPY.md §3 and §4): Portfolio › Risk's two cards (a phone's two rows), their Edit sheet, and
the alert banner while alerts are quiet or held — on Risk, Notifications and the asset page, never the Home.

Shown to every signed-in account (story 7.4, SP-REQ-37, SP-REQ-76): each its own counters, read by the counters job
for every account with a limit (AD-10, AD-21). Every figure is a read's (`spotting.counters`), never computed here."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from . import ui

D = Decimal
LOSS, LOSS_I = "Daily loss limit", "Closed and open PnL since 00:00 UTC, fees and funding included"
TRADES, TRADES_I = "Trades per day", "Each position opened from zero, any market"
OFF, FROM = "Off", "From 00:00 UTC"
SUFFIX, SAVE, TURN_OFF = "% of trading capital", "Save", "Turn off"
QUIET = "No alerts until 00:00 UTC · {limit_name}"
HELD, HELD_2 = "No alerts since {time} UTC", "Limits can't be checked · retrying"
NAMES = {"day_loss": LOSS, "trades": TRADES}
RISK, NOTIFICATIONS = "portfolio/risk/", "profile/notifications/"


def utc(t_ms: int) -> str:
    return datetime.fromtimestamp(int(t_ms) / 1000, timezone.utc).strftime("%H:%M")


def usd(x) -> str:
    return f"${D(str(x)):,.2f}"


def pnl(x) -> str:
    """A P&L as Portfolio prints it: the sign, then the dollars; zero without a sign."""
    x = D(str(x))
    return ("−" if x < 0 else "") + usd(abs(x))


def _pct(x) -> str:
    return f"{D(str(x)).normalize():f}"


# -- what the page shows ------------------------------------------------------------------------------------------------

def view_of(root, address, now_ms: int) -> "dict | None":
    """THE COUNTERS' VIEW OF `address` (`counters.view`), every signed-in account's (story 7.4, SP-REQ-37, SP-REQ-76:
    the counters job reads each account with a limit); None for none, or unread."""
    from openinterests.account import files as account_files
    from openinterests.spotting import counters as ct
    if not address:
        return None
    try:
        return ct.view(account_files.account_root(root, str(address).lower()), now_ms)
    except (OSError, ValueError):
        return None


def figures(v: dict, latest_capital=None) -> list:
    """`(key, label, ⓘ, setting, bar, line, reached, rows)` of each limit: the setting large, today's bar against it and
    the line under it (`profile.day_loss.today`, `profile.trades.today`), « Reached » beside it, the row of a raise
    waiting for 00:00. Held: the last read's figures, its time after each."""
    from openinterests.spotting import counters as ct
    limits, capital, last, reached = v["limits"], v["capital"], v["last"], v["reached"]
    asof = f" · {utc(last['t_ms'])} UTC" if v["state"] == ct.HELD and last else ""
    hit = reached.get("reached") if reached else None
    at = f"Reached {utc(reached['t_ms'])} UTC" if reached else ""
    out = []
    pct = limits.get("day_loss_pct")
    big = OFF if pct is None else f"{_pct(pct)}% · {usd(capital * pct / 100)}" if capital else f"{_pct(pct)}%"
    bar = line = ""
    tip = LOSS_I
    if pct is not None and last and last.get("day_pnl_usd") is not None:
        loss = max(D(0), -D(last["day_pnl_usd"]))
        limit_usd = capital * pct / 100 if capital else None
        bar = (min(loss / limit_usd, D(1)) if limit_usd else D(0), hit == ct.DAY_LOSS)
        line = f'{pnl(last["day_pnl_usd"])} · {last.get("day_loss_pct") or "0.00"}%{asof}'
        if last.get("realized_usd") is not None:
            tip = f'Realized {pnl(last["realized_usd"])} · Open {pnl(last["open_usd"])}{asof}'
    rows = []
    if "day_loss_pct" in v["waiting"]:
        nxt = v["waiting"]["day_loss_pct"]
        cap = latest_capital if latest_capital is not None else capital
        rows.append((FROM, OFF if nxt is None else f"{_pct(nxt)}% · {usd(cap * nxt / 100)}" if cap else f"{_pct(nxt)}%"))
    out.append(("day_loss", LOSS, tip, big, bar, line, at if hit == ct.DAY_LOSS else "", rows))
    n = limits.get("trades_per_day")
    bar = line = ""
    if n is not None and last and last.get("trades") is not None:
        bar = (min(D(last["trades"]) / n, D(1)), hit == ct.TRADES)
        line = f'{last["trades"]} today{asof}'
    rows = []
    if "trades_per_day" in v["waiting"]:
        nxt = v["waiting"]["trades_per_day"]
        rows.append((FROM, OFF if nxt is None else str(nxt)))
    out.append(("trades", TRADES, TRADES_I, OFF if n is None else str(n), bar, line,
                at if hit == ct.TRADES else "", rows))
    return out


def _bar(bar) -> str:
    if not bar:
        return ""
    share, hot = bar
    return f'<div class="dlbar{" hot" if hot else ""}"><i style="width:{float(share) * 100:.1f}%"></i></div>'


def _line(line, reached) -> str:
    if not line:
        return ""
    return (f'<div class="dlln"><span>{ui.h(line)}</span>'
            + (f'<span class="amb">{ui.h(reached)}</span>' if reached else "") + "</div>")


def _edit_data(key, v) -> str:
    """The sheet's data: which limit, its value as set last (what « Save » replaces)."""
    from openinterests.spotting import limits as lm
    now = lm.latest(v.get("history") or [])["day_loss_pct" if key == "day_loss" else "trades_per_day"]
    return f' data-limit="{key}" data-value="{"" if now is None else _pct(now)}"'


def desk(v: dict, latest_capital=None, more: str = "") -> str:
    """TWO CARDS IN THE SERVED CARDS' FORMAT (`profile_page.risk_cards`): the label and its ⓘ, « Edit »; the setting;
    the bar; the line; the raise waiting. `more`: a card after them on their row (the Profile's Style, S5)."""
    out = ""
    for key, label, tip, big, bar, line, reached, rows in figures(v, latest_capital):
        lines = "".join(f'<div class="prow"><span class="pk">{ui.h(k)}</span><span class="pv">{ui.h(x)}</span></div>'
                        for k, x in rows)
        out += (f'<section class="pcard rkc"><div class="rkh"><span>{ui.h(label)}{ui.info(tip)}</span>'
                f'<button type="button" class="rked"{_edit_data(key, v)}>Edit</button></div>'
                f'<div class="pbig">{ui.h(big)}</div>{_bar(bar)}{_line(line, reached)}{lines}</section>')
    return f'<div class="rkgrid rkdl">{out}{more}</div>'


def phone(v: dict, latest_capital=None) -> str:
    """A PHONE'S CARD PER LIMIT (`profile_page.risk_rows`' line): the limit opening its sheet, the bar and its line, the
    raise waiting."""
    out = ""
    for key, label, tip, big, bar, line, reached, rows in figures(v, latest_capital):
        body = (f'<div class="pset rk"><span>{ui.h(label)}{ui.info(tip)}</span>'
                f'<a href="{RISK}" role="button"{_edit_data(key, v)}><b>{ui.h(big)}</b><i>›</i></a></div>')
        if line:
            body += f'<div class="pset dlt">{_bar(bar)}{_line(line, reached)}</div>'
        body += "".join(f'<div class="pset"><span>{ui.h(k)}</span><b>{ui.h(x)}</b></div>' for k, x in rows)
        out += f'<div class="psets pcard rkdlp">{body}</div>'
    return out


# -- the banner ---------------------------------------------------------------------------------------------------------

def banner_html(text: str, href: str = "", second: str = "") -> str:
    """THE ALERT BANNER (design system §3, rule 7): one line under the navigation bar, amber, two when a cause follows;
    the whole line its one action."""
    body = (f"<span>{ui.h(text)}</span>" if not second
            else f'<span class="two">{ui.h(text)}<small>{ui.h(second)}</small></span>')
    inner = body + ('<b aria-hidden="true">›</b>' if href else "")
    if href:
        return f'<a class="oiban" role="status" href="{ui.h(href)}">{inner}</a>'
    return f'<div class="oiban" role="status">{inner}</div>'


def banner(v: "dict | None", *, notifications: bool = False) -> str:
    """QUIET (`notif.quiet`): until 00:00 UTC, its limit named, to Risk. HELD (`notif.held`): since when, why, to
    Notifications where the account has that page, else Risk. Else nothing."""
    from openinterests.spotting import counters as ct
    if not v:
        return ""
    if v["state"] == ct.QUIET:
        return banner_html(QUIET.format(limit_name=NAMES.get(v["reached"].get("reached"), LOSS)), RISK)
    if v["state"] == ct.HELD:
        return banner_html(HELD.format(time=utc(v["since"])), NOTIFICATIONS if notifications else RISK, HELD_2)
    return ""


def with_banner(html: str, ban: str) -> str:
    """The banner under the navigation bar: before the shell's positions sheet, the first thing after it."""
    if not ban:
        return html
    block = ban if ban.startswith(CSS) else CSS + ban
    if '<template id="oipos"' in html:
        return html.replace('<template id="oipos"', block + '<template id="oipos"', 1)
    return html


def for_page(root, address, now_ms: int, *, notifications: bool = False) -> str:
    """The banner of `address` now, or "" (the asset page's view, Notifications)."""
    try:
        ban = banner(view_of(root, address, now_ms), notifications=notifications)
    except Exception:                                   # noqa: BLE001 — a banner unread is no banner, never a page lost
        return ""
    return CSS + ban if ban else ""


#: THE ASSEMBLY'S CSS (the mock-ups' spot.css, its Risk and banner parts): design-system tokens only
CSS = """<style data-oiban>
.oiban{display:flex;align-items:center;gap:12px;min-height:44px;padding:0 16px;border-bottom:1px solid var(--oi-line);
 background:var(--oi-panel);color:var(--oi-amber);font-size:var(--oi-fs-sm);font-variant-numeric:tabular-nums}
a.oiban{text-decoration:none}.oiban b{margin-left:auto;color:var(--oi-sub);font-weight:400}
.oiban span{flex:0 1 auto;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.oiban span.two{display:flex;flex-direction:column;white-space:normal;padding:6px 0;line-height:1.3}
.oiban span.two small{font-size:var(--oi-fs-sm);color:var(--oi-sub)}
@media(min-width:900px){.oiban{padding:0 24px}}
</style>"""

RISK_CSS = """<style>
.rkgrid.rkdl{margin-top:16px}.rkdl .rkc .pbig{margin:6px 0 10px;font-size:var(--oi-fs-xl)}
.rkdlp{margin:0 0 12px}.rkdlp .amb,.rkdl .amb{color:var(--oi-amber)}
.dlbar{height:4px;margin:0 0 12px;border-radius:2px;background:var(--oi-line);overflow:hidden}
.dlbar i{display:block;height:100%;background:var(--oi-sub)}.dlbar.hot i{background:var(--oi-amber)}
.rkdlp .pset.dlt{display:block;min-height:0;padding:12px 0}.rkdlp .pset.dlt .dlbar{margin:0 0 8px}
.dlln{display:flex;justify-content:space-between;align-items:center;gap:12px;font-size:var(--oi-fs-md);color:var(--oi-text)}
.rkdl .dlln{padding:0 0 4px}.dlln .amb{white-space:nowrap}
button.rked{background:none;font:inherit;cursor:pointer}
.psheet .scrim{position:fixed;inset:0;z-index:50;background:rgba(0,0,0,.5)}
.psheet .pbox{position:fixed;z-index:51;left:50%;top:50%;transform:translate(-50%,-50%);width:360px;max-width:calc(100vw - 32px);
 padding:18px;border-radius:16px;background:var(--oi-raise);border:1px solid var(--oi-line2)}
.psheet h3{margin:0 0 12px;font-size:var(--oi-fs-lg);color:var(--oi-text)}
.psheet .psay{color:var(--oi-down);font-size:var(--oi-fs-sm);margin-top:8px}.psheet .psay:empty{display:none}
.psheet .pfoot{display:flex;justify-content:space-between;margin-top:16px;padding-top:12px;border-top:1px solid var(--oi-line)}
.psheet .pno{min-height:44px;padding:0 12px;border:0;background:none;color:var(--oi-text);font:500 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.psheet .pgo{min-height:44px;padding:0 22px;border:0;border-radius:12px;background:var(--oi-up);color:#06210F;font:600 var(--oi-fs-md) 'IBM Plex Sans',system-ui,sans-serif;cursor:pointer}
.psheet .pno[hidden]{display:none}
@media(max-width:899px){.psheet .pbox{top:auto;bottom:0;transform:translateX(-50%);width:100%;max-width:none;border-radius:16px 16px 0 0}}
</style>"""

#: THE EDIT SHEET (`profile.edit.day_loss`, `profile.edit.trades`): the value typed, « Turn off » when one is set,
#: « Save »; the answer read again from the page (a lower limit applies at once, a higher one from 00:00 UTC)
JS = r"""<script>(function(){
var T={day_loss:["Daily loss limit","% of trading capital"],trades:["Trades per day",""]},M=null;
function close(){if(M){M.remove();M=null;}}
function open(b){close();var k=b.dataset.limit,t=T[k];if(!t)return;
  M=document.createElement("div");M.className="psheet";M.setAttribute("role","dialog");
  M.innerHTML='<div class="scrim"></div><div class="pbox"><h3></h3><div class="mrfield"><input inputmode="'
   +(k==="trades"?"numeric":"decimal")+'" autocomplete="off"><span></span></div><div class="psay" aria-live="polite"></div>'
   +'<div class="pfoot"><button type="button" class="pno">Turn off</button><button type="button" class="pgo">Save</button></div></div>';
  M.querySelector("h3").textContent=t[0];M.querySelector(".mrfield span").textContent=t[1];
  var i=M.querySelector("input");i.value=b.dataset.value||"";M.querySelector(".pno").hidden=!b.dataset.value;
  document.body.appendChild(M);i.focus();
  function send(v){var say=M.querySelector(".psay");
    fetch("/api/profile/limits",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
      body:JSON.stringify({which:k,value:v})}).then(function(r){return r.json();}).then(function(j){
      if(!j.ok){say.textContent=j.say||"Not saved";return;}
      try{sessionStorage.setItem("oiSaved","1");}catch(x){}location.reload();})
    .catch(function(){say.textContent="Not saved";});}
  M.addEventListener("click",function(e){if(e.target.closest(".pno"))return send(null);
    if(e.target.classList.contains("scrim"))return close();
    //: THE NUMBER AS TYPED, READ BY THE SITE'S ONE RULE (`typed.PLAIN_JS`): « 1,5 » is 1.5, never 15
    if(e.target.closest(".pgo")){var r=i.value.replace(/[%\s]/g,""),p=(window.oiPlain||String)(r),v=p===null?r:p;
      if(v)send(v);}});
  i.addEventListener("keydown",function(e){if(e.key==="Enter")M.querySelector(".pgo").click();if(e.key==="Escape")close();});}
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("[data-limit]");if(b){e.preventDefault();open(b);}});
})();</script>"""


def latest_capital(root) -> "D | None":
    from openinterests.account import profile
    p = profile.read_profile(root)
    return D(str(p["allocated_usd"])) if p else None
