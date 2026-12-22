"""THE TWO DAY LIMITS ON SCREEN (epic-spotting-notifications, S3, « Quiet at the limits »; words of framing
95-spotting-notifications, COPY.md §3 and §4; drawn by framing 107-app-pages, validated by Vincent on 2026-12-22):
Portfolio › Risk's « Today » — each limit's amount of the day, its limit, what is left or the hour it was reached — and
the alert line while alerts are quiet or held: on Risk (`line`), and the banner of Notifications and the asset page
(`banner`), never the Home.

Shown to every signed-in account (story 7.4, SP-REQ-37, SP-REQ-76): each its own counters, read by the counters job
for every account with a limit (AD-10, AD-21). Every figure is a read's (`spotting.counters`); what is left is the
limit less it, both to the cent as shown."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from . import ui

D = Decimal
CENT = D("0.01")
LOSS = "Daily loss limit"
LOSS_I = "Closed and open P&L since 00:00 UTC, fees and funding included.\n% of the trading capital."
TRADES, TRADES_I = "Trades per day", "Each position opened from zero, any market."
OFF, FROM, UNREAD = "Off", "From 00:00 UTC", "N/A"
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
        return dict(ct.view(account_files.account_root(root, str(address).lower()), now_ms), now_ms=int(now_ms))
    except (OSError, ValueError):
        return None


def _limit_usd(capital, pct) -> "D | None":
    """To the cent, by `usd`'s own rounding: the limit, what is left of it and the dialog's say one cent."""
    return (capital * pct / 100).quantize(CENT) if capital and pct is not None else None


def _limit_words(capital, pct) -> list:
    """A daily loss limit's words, its share then its dollars; « Off »."""
    if pct is None:
        return [OFF]
    return [f"{_pct(pct)}%"] + ([usd(_limit_usd(capital, pct))] if capital else [])


def figures(v: dict, latest_capital=None) -> list:
    """EACH LIMIT AGAINST ITS DAY, from the last successful read: `figure` the day's amount (None: not read — never a
    zero), `tone`, `share` its part of the capital; `limit` the words of the limit in force; `bar` 0 to 1 (None: no limit
    or not read); `left` what is left, or `reached` in its place; `parts` the words under the bar — realized and
    open, the read's hour once it is no longer now's, the raise waiting for 00:00."""
    from openinterests.spotting import counters as ct
    limits, capital, last, reached = v["limits"], v["capital"], v["last"], v["reached"]
    hit = reached.get("reached") if reached else None

    def said(key, over) -> str:
        """REACHED, EACH LIMIT BY ITS OWN FIGURES: the day's record names the first one alone (`counters.view`), and its
        hour is that one's, never the other's. The one recorded stays reached for the day whatever the P&L becomes; the
        other follows its figures, by the rule that quiets the alerts (`counters.judge`)."""
        return f"Reached {utc(reached['t_ms'])} UTC" if hit == key else "Reached" if over else ""
    #: A READ THAT NO LONGER SERVES SAYS ITS HOUR, whatever the state: once a limit is reached it stays « quiet » all day,
    #: its counters read or not
    old = bool(last) and (v["state"] == ct.HELD or v.get("now_ms") is not None
                          and v["now_ms"] - last["t_ms"] >= ct.SERVES_MS)
    asof = [(f"{utc(last['t_ms'])} UTC", [])] if old else []

    def one(key, name, tip, value, *, figure, tone, share, limit, ratio, left, over, parts, wait):
        at = said(key, over)
        return {"key": key, "name": name, "tip": f"{name}\n{tip}", "figure": figure, "tone": tone, "share": share,
                "limit": limit, "bar": ratio, "left": "" if at else left, "reached": at,
                "parts": parts + (asof if figure is not None else []) + ([(FROM, wait)] if wait else []), "value": value}
    pct = limits.get("day_loss_pct")
    pnl_now = D(str(last["day_pnl_usd"])) if last and last.get("day_pnl_usd") is not None else None
    cap_usd = _limit_usd(capital, pct)
    loss = None if pnl_now is None else max(D(0), -pnl_now)
    ready = loss is not None and cap_usd is not None
    #: THE SHARE ON THE CAPITAL IN FORCE, the limit's and « Left »'s beside it (the read's own was on the day's capital at
    #: its time), by the counters' own rule, which judges the limit on it
    share = None if pnl_now is None else ct.loss_pct(pnl_now, capital or None)
    parts = ([("Realized", [pnl(last["realized_usd"])]), ("Open", [pnl(last["open_usd"])])]
             if pnl_now is not None and last.get("realized_usd") is not None and last.get("open_usd") is not None else [])
    wait = v["waiting"]
    out = [one("day_loss", LOSS, LOSS_I, pct, figure=None if pnl_now is None else pnl(pnl_now),
               tone="" if not pnl_now else "neg" if pnl_now < 0 else "pos",
               share=f"{share}%" if loss and share is not None else "",
               limit=_limit_words(capital, pct), ratio=(min(loss / cap_usd, D(1)) if cap_usd else D(1)) if ready else None,
               left=usd(max(D(0), cap_usd - loss)) if ready else "",
               over=ready and share >= pct, parts=parts,
               wait=_limit_words(latest_capital if latest_capital is not None else capital, wait["day_loss_pct"])
               if "day_loss_pct" in wait else None)]
    n = limits.get("trades_per_day")
    count = last.get("trades") if last else None
    ready = n is not None and count is not None
    out.append(one("trades", TRADES, TRADES_I, n, figure=None if count is None else str(count), tone="", share="",
                   limit=[OFF if n is None else str(n)], ratio=min(D(count) / n, D(1)) if ready else None,
                   left=str(max(0, n - count)) if ready else "", over=ready and count >= n, parts=[],
                   wait=[OFF if wait["trades_per_day"] is None else str(wait["trades_per_day"])]
                   if "trades_per_day" in wait else None))
    return out


def _edit(f: dict, v: dict, latest_capital) -> str:
    """The dialog's data: the value set last (what « Save » replaces), the one in force (a higher one waits for 00:00
    UTC), and the capital each is a share of."""
    from openinterests.spotting import limits as lm
    key = "day_loss_pct" if f["key"] == "day_loss" else "trades_per_day"
    last, now = lm.latest(v.get("history") or [])[key], f["value"]
    data = {"value": "" if last is None else _pct(last), "now": "" if now is None else _pct(now)}
    if f["key"] == "day_loss":
        nxt = latest_capital if latest_capital is not None else v["capital"]
        data.update(cap="" if v["capital"] is None else _pct(v["capital"]), next="" if nxt is None else _pct(nxt))
    return f'data-edit="{f["key"]}"' + "".join(f' data-{k}="{x}"' for k, x in data.items())


def _pair(word, values) -> str:
    return f"<span>{ui.h(word)}" + "".join(f" <b>{ui.h(x)}</b>" for x in values) + "</span>"


def today(v: dict, latest_capital=None) -> str:
    """« TODAY » (framing 107): the two limits side by side, one under the other on a phone. A day not read: « N/A », no
    bar and nothing left said — an empty bar would read as a day without a loss."""
    out = ""
    for f in figures(v, latest_capital):
        fig = (f'<b class="mut">{UNREAD}</b>' if f["figure"] is None else
               f'<b class="{f["tone"]}">{ui.h(f["figure"])}</b>')
        share = f'<span>{ui.h(f["share"])}</span>' if f["share"] else ""
        on = f["limit"] != [OFF]
        limit = ("<span>Limit</span>" if on else "") + "".join(f"<i>{ui.h(x)}</i>" for x in f["limit"])
        bar = "" if f["bar"] is None else (
            f'<div class="rkbar" role="img" aria-label="{float(f["bar"]) * 100:.0f}% of the limit">'
            f'<i style="width:{float(f["bar"]) * 100:.1f}%"></i></div>')
        #: THE BAR'S PLACE KEPT while the day is not read: the block does not grow when it is
        bar = bar or ('<div class="rkbar off"></div>' if on else "")
        end = (f'<span class="neg">{ui.h(f["reached"])}</span>' if f["reached"] else
               _pair("Left", [f["left"]]) if f["left"] else "")
        under = "".join(_pair(k, x) for k, x in f["parts"])
        foot = f'<div class="rkft"><div>{under}</div>{end}</div>' if on or under else ""
        out += (f'<section class="rklim{" hit" if f["reached"] else ""}"><div class="rkhd"><span>{ui.h(f["name"])}'
                f'{ui.info(f["tip"])}</span><button type="button" class="rkact" {_edit(f, v, latest_capital)}>Edit</button>'
                f'</div><div class="rkfg"><div>{fig}{share}</div><div>{limit}</div></div>{bar}{foot}</section>')
    return f'<div class="rkblock"><div class="rkh"><h2>Today</h2></div><div class="rkduo">{out}</div></div>'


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


def line(v: "dict | None", *, notifications: bool = False) -> str:
    """RISK'S ALERT LINE (framing 107): the banner's states and words, its parts apart, one line under the market banner.
    Quiet, it names the limit the page itself shows; held, it opens Notifications where the account has them."""
    from openinterests.spotting import counters as ct
    if not v:
        return ""
    if v["state"] == ct.QUIET:
        return (f'<div class="rkal" role="status"><span>{ui.h(QUIET.split(" · ")[0])}'
                f'<i>{ui.h(NAMES.get(v["reached"].get("reached"), LOSS))}</i></span></div>')
    if v["state"] != ct.HELD:
        return ""
    checked, retrying = HELD_2.split(" · ")
    words = (f'<span>{ui.h(HELD.format(time=utc(v["since"])))}<i>{ui.h(checked)}</i>'
             f'<i>{ui.h(retrying.capitalize())}</i></span>')
    if notifications:
        return (f'<a class="rkal" role="status" href="{NOTIFICATIONS}">{words}<svg viewBox="0 0 24 24" aria-hidden="true">'
                '<path d="M10 7l5 5-5 5"></path></svg></a>')
    return f'<div class="rkal" role="status">{words}</div>'


def notice(v: "dict | None") -> str:
    """NOTIFICATIONS' ALERT LINE (framing 107, group 3): quiet, the limit named, to Risk; held, since when and why, to
    nowhere: its page is this one."""
    from openinterests.spotting import counters as ct
    if not v or v["state"] not in (ct.QUIET, ct.HELD):
        return ""
    if v["state"] == ct.QUIET:
        return (f'<a class="anote" role="status" href="{RISK}"><b>{ui.h(QUIET.split(" · ")[0])}</b>'
                f'<i>{ui.h(NAMES.get(v["reached"].get("reached"), LOSS))}</i>{ui.ICON_NEXT}</a>')
    checked, retrying = HELD_2.split(" · ")
    return (f'<div class="anote anh" role="status"><b>{ui.h(HELD.format(time=utc(v["since"])))}</b><i>{ui.h(checked)}</i>'
            f'<i>{ui.h(retrying.capitalize())}</i></div>')


def with_notice(html: str, root, address, now_ms: int) -> str:
    """Notifications with its line under the market banner; a state unread is no line, never a page lost."""
    try:
        said = notice(view_of(root, address, now_ms))
    except Exception:                                   # noqa: BLE001 — as `for_page`
        said = ""
    return html.replace('<template id="oipos"', said + '<template id="oipos"', 1) if said else html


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


def latest_capital(root) -> "D | None":
    from openinterests.account import profile
    p = profile.read_profile(root)
    return D(str(p["allocated_usd"])) if p else None
