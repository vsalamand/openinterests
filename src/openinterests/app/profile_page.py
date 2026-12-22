"""PROFILE › CAPITAL AND RISK, THE PAGE (Vincent's validated design, 2026-10-12): Portfolio › Risk since the Portfolio
mandate (§1.1, lot A), at /portfolio/risk — its former address /profile/capital sends on. Short labels and values —
never an explanatory sentence (Vincent, 2026-10-09).

Framing 61, N2 (Vincent's objection: « Risk suggère toujours une limite du compte »): its three settings on the page's
width and their effect on a trade's SIZE — never a limit of the account:
1. The trading capital, beside the account's value and the free margin on Hyperliquid perps; amber when above the
   account.
2. The max drawdown: the targeted daily move of a position, capital × drawdown ÷ 2.5 ÷ √365 (`profile.daily_target`).
3. The max loss per trade, what a stop hit loses.
Then the size of a trade, an example (`size_example`): the smaller of what the max loss at the stop and the daily move
allow, sized by the order path's own function. Settings on the page's width too.

Drawn by framing 107-app-pages (validated by Vincent on 2026-12-22): « Today », the two day limits (`limits_view.today`);
« Sizing », one row a setting with its effect in dollars; the example beside; one dialog for every « Edit » (`EDIT_JS`);
Set my risk, one question a screen, for the first setup.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from decimal import Decimal

from . import ui
from openinterests.account.files import mine
from openinterests.account.profile import max_usd

D = Decimal
HREF = "/portfolio/risk"

CSS = """<style>
.pf{padding:0 16px 32px}.pf .ptitle{padding:14px 0 0}
.pf>.back{display:inline-block;margin:8px 0 0}.pf>.back+.ptitle{padding-top:0}
.pcard{margin-top:12px;padding:4px 16px;border-radius:14px;background:var(--oi-panel);border:1px solid var(--oi-line)}
.pcard.hero{padding:16px}.pcard.hero i{display:block;font-style:normal;font-size:var(--oi-fs-xs);letter-spacing:.06em;
 text-transform:uppercase;color:var(--oi-sub)}
.pbig{display:flex;align-items:center;gap:10px;margin-top:6px;font-size:var(--oi-fs-xl);font-weight:600;font-variant-numeric:tabular-nums}
.psub{margin-top:4px;font-size:var(--oi-fs-md);color:var(--oi-sub);font-variant-numeric:tabular-nums}
.pgh{display:flex;justify-content:space-between;gap:12px;margin:22px 0 0;font-size:var(--oi-fs-xs);letter-spacing:.08em;
 text-transform:uppercase;color:var(--oi-sub)}.pgh span+span{letter-spacing:0;text-transform:none;font-size:var(--oi-fs-sm);color:var(--oi-sub)}
.prow{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;padding:12px 0;
 border-bottom:1px solid rgba(255,255,255,.06)}.prow:last-child{border-bottom:0}
.prow .pk{font-size:var(--oi-fs-md)}.prow .pv{text-align:right;font-size:var(--oi-fs-md);font-weight:600;font-variant-numeric:tabular-nums}
.prow small{display:block;margin-top:3px;font-size:var(--oi-fs-sm);font-weight:400;color:var(--oi-sub)}
.prow.tot .pk,.prow.tot .pv{font-weight:600}
.tg{display:inline-block;margin-top:5px;font-size:var(--oi-fs-xs);font-weight:600;letter-spacing:.06em;padding:2px 7px;border-radius:5px;
 vertical-align:middle;background:#2A2110;color:var(--oi-amber)}.tg[hidden]{display:none}
.pbtn{display:flex;align-items:center;justify-content:center;width:100%;min-height:46px;margin:4px 0 12px;border-radius:12px;
 border:1px solid var(--oi-line2);background:var(--oi-raise);color:var(--oi-text);font:500 var(--oi-fs-md) inherit;font-family:inherit;cursor:pointer}
.pcard.hero .pbtn{margin:14px 0 0}
.scrim{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:55}
.sheet{position:fixed;z-index:60;background:var(--oi-panel);border:1px solid var(--oi-line2);display:flex;flex-direction:column;right:0;
 top:0;bottom:0;width:420px;max-width:100%}
.sheeth{display:flex;align-items:center;gap:10px;padding:14px 16px;border-bottom:1px solid var(--oi-line)}
.sheeth h3{margin:0;flex:1;font-size:var(--oi-fs-lg)}.sheeth button{width:40px;height:40px;border-radius:12px;border:1px solid var(--oi-line2);
 background:var(--oi-raise);color:var(--oi-text);font-size:var(--oi-fs-xl);cursor:pointer}
.sheetb{flex:1;overflow:auto;padding:16px}.sheetb label{display:block;font-size:var(--oi-fs-sm);color:var(--oi-sub);margin-bottom:6px}
.sheetb input{width:100%;min-height:46px;border-radius:10px;border:1px solid var(--oi-line2);background:var(--oi-bg);color:var(--oi-text);
 padding:0 12px;font:var(--oi-fs-lg) inherit;font-family:inherit}
.sheetb .neg{min-height:20px;margin-top:8px;font-size:var(--oi-fs-sm)}
/* NOTIFICATIONS' SEGMENTED CHOICE, ITS OWN NAME (overall review 52): it took Markets' « .pseg » and both restyled
   each other; the declarations it received from Markets' sheet are written here, so its look is unchanged */
.nseg{display:flex;gap:4px;margin-bottom:14px;padding:4px;border-radius:12px;background:var(--oi-bg);border:1px solid var(--oi-line)}
.nseg button{min-height:38px;padding:0 12px;border-radius:10px;border:1px solid var(--oi-line2);background:none;color:var(--oi-text);
 font:500 var(--oi-fs-md) var(--oi-font);cursor:pointer}.nseg button{border:0}
.nseg button{flex:1;min-height:38px;border:0;border-radius:9px;background:transparent;color:var(--oi-sub);font:500 var(--oi-fs-md) inherit;
 font-family:inherit;cursor:pointer}.nseg button[aria-pressed=true]{background:var(--oi-chip);color:var(--oi-text)}
.sheetf{padding:12px 16px calc(12px + env(safe-area-inset-bottom,0px));border-top:1px solid var(--oi-line)}
.sheetf button{width:100%;min-height:46px;border-radius:12px;border:0;background:var(--oi-text);color:var(--oi-bg);font:600 var(--oi-fs-md) inherit;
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


#: HYPERLIQUID'S OWN PAGE OF THE ACCOUNT'S MONEY (mandate §3.8): withdrawing is never ours
WITHDRAW = {"testnet": "https://app.hyperliquid-testnet.xyz/portfolio", "mainnet": "https://app.hyperliquid.xyz/portfolio"}


def session_rows(s: dict, address) -> str:
    """A SESSION'S ROWS (UX-B1 mockup 12; mandate §5, three gestures never confused): its trading — the agent's end as
    Hyperliquid listed it at its approval, « Renew » (« Enable trading » again), « Disable trading » (the agent replaced
    by the main wallet, this browser's key erased, the session closed) — while it lasts; « Revoke on Hyperliquid ↗ » in
    every state; this browser's session and « Sign out »; « Withdraw on Hyperliquid ↗ »."""
    out, agent = "", s.get("agent")
    if agent and agent["valid_until"] > s["now_ms"]:
        until = datetime.fromtimestamp(agent["valid_until"] / 1000, timezone.utc).astimezone(ui.PARIS)
        out += (f'<div class="pset"><span>Trading · Enabled until {until.day} {until:%b %Y}</span>'
                '<button type="button" class="btn" data-oi-renew>Renew</button></div>'
                '<a class="pset" href="#" role="button" data-oi-disable><span>Disable trading</span><b>›</b></a>')
    link = '<a class="pset" href="{}" target="_blank" rel="noopener noreferrer"><span>{} on Hyperliquid ↗</span></a>'
    if s.get("revoke"):
        out += link.format(ui.h(s["revoke"]), "Revoke")
    return (out + '<div class="pset"><span>This browser · Signed in</span><button type="button" class="btn" '
            f'data-oi-signout data-account="{ui.h(address)}">Sign out</button></div>' + link.format(WITHDRAW[s["net"]], "Withdraw"))


def settings_page(*, address, notifications: bool = True, session: "dict | None" = None) -> str:
    """Settings: « Notifications › » (its page) — for the account whose Telegram the recaps leave to only
    (`notifications`, `telegram_s`); a session's own rows (`session_rows`). THE ADDRESS AND THE NETWORK ARE THE ACCOUNT
    MENU'S (framing 61, N3; Vincent: « une chose, un seul endroit »): Settings keeps what lives nowhere else."""
    rows = '<a class="pset" href="profile/notifications/"><span>Notifications</span><b>›</b></a>' if notifications else ""
    rows += session_rows(session, address) if session else ""
    #: THE ACCOUNT MENU'S PAGE (Vincent, 2026-11-20), NO TAB OF PORTFOLIO: its title, then one card sized to its content
    #: on the page's width (framing 61, N2) — none without a row
    #: ITS TITLE ON ITS CARD'S EDGE, a phone's 16 px and a desktop's grid edge
    return ui.shell("Settings", "Settings", RISK_CSS + SETTINGS_CSS + '<div class="pfo pfs"><div class="ptitle">Settings</div>'
                    + (f'<div class="psets pcard">{rows}</div>' if rows else "") + "</div>")


SETTINGS_CSS = ("<style>.pfo.pfs>.ptitle{padding:14px 16px 0}"
                "@media(min-width:900px){.pfo.pfs>.ptitle{padding:18px 0 0}}</style>")


def telegram_s(root, address) -> bool:
    """WHETHER `address` IS THE OPERATOR'S ACCOUNT, the one whose Telegram the notifier serves (`account_files.operator`;
    beta Mainnet mandate §4.1, the ideas' notification « le compte de Vincent seulement »): the only account whose
    recaps leave, so the only one with a Notifications page. Any other has none (mandate §2, « aucune notification aux
    utilisateurs », decided on 2026-11-16; UX-B1 mockup 12, no such row). `operator.json` unreadable or naming no
    address: nobody's — said in the journal, never the configured account's in its place."""
    from openinterests.account.files import operator
    try:
        return bool(address) and operator(root) == str(address).lower()
    except ValueError:
        import logging
        logging.getLogger(__name__).exception("the operator's account is unreadable: no Notifications for anyone")
        return False


def account_settings(root, *, address, session: "dict | None" = None) -> str:
    """SETTINGS, RENDERED NOW FOR THE REQUEST'S ACCOUNT (beta Mainnet mandate, amendment 3.3 point 5: « Settings et
    Notifications d'abord », every account's by its session): the operator's the minute's render's, byte for byte;
    another account's without the Notifications row. Notifications' own page stays the minute's, the trader's
    (`strategies.notifications_page`: no page of the order path imports the strategies package) until the Testnet
    switch's lot B serves it by session."""
    from openinterests.account import profile
    #: EVERY SIGNED-IN ACCOUNT HAS ITS NOTIFICATIONS (epic-spotting-notifications, story 7.4, SP-REQ-49)
    with ui.account(address, profile.risk_steps(root)):
        return settings_page(address=address, notifications=bool(address), session=session)


# -- Portfolio › Risk and Set my risk (Portfolio mandate rev. 3 §1.5, the v9 mockups) -------------------------------
SET = "/portfolio/risk/set"
#: THE PRODUCT'S CHOICES IN ONE GESTURE (§1.5, outside the capital contract): the drawdown's and the max loss's
DD_CHIPS, DD_PICKED = ("10", "20", "30"), "20"
LOSS_CHIPS, LOSS_PICKED = ("0.5", "1", "2"), "1"
DD_TIP = "Sizes each trade. Not a limit on your account."
UNREAD, UNSET = "N/A", "Not set"
#: THE PROFILE'S STYLE (epic-pre-order-review S5, PO-REQ-82; mock-ups of framing 99-pre-order-review-s5, validated by
#: Vincent on 2026-12-20): its name, its two values, Swing until set; its ⓘ says what Swing does in the card's own
#: words for the day's move; its row names G1 on the page's BTC
STYLE_NAME, STYLE_TIP, STYLE_RULE = "Style", "Swing flags a target under the daily range.", "BTC, target too close"
STYLE_WORDS = {"swing": "Swing", "intraday": "Intraday"}
STYLE_OFF = "Off"


def _style(style) -> str:
    from openinterests.market import horizon
    return style if style in STYLE_WORDS else horizon.DEFAULT_STYLE


def style_threshold(style, example) -> "str | None":
    """THE STYLE ROW'S FIGURE, a figure, never a verdict: on Swing, G1 flags a target closer than one ATR 14 1D, BTC's as
    read being the example's 1D volatility (the figure the drawdown card prints): « under 3.1% »; unread, no row (UNKNOWN
    is never FLAT). On Intraday, « Off »: G1 does not run (PO-REQ-83)."""
    if _style(style) == "intraday":
        return STYLE_OFF
    if not example or example.get("vol") is None:
        return None
    return f"under {_pct1(example['vol'])}"


def _pct(x) -> str:
    return f"{D(str(x)).normalize():f}%"


#: THE EXAMPLE OF A TRADE'S SIZE (framing 61, N2): one market everyone knows, its stop one daily range away
EXAMPLE = "BTC"


def size_example(root, *, now_ms: int) -> "dict | None":
    """THE SIZE OF A TRADE, AN EXAMPLE (framing 61, N2; Vincent's objection: Risk read as a limit of the account): BTC,
    its stop one daily range away (its 1D volatility, `profile._volatility`), sized as the order path sizes a manual
    trade (`profile.manual_budget`, `sizing.size_at`, one function): the value the max loss at the stop allows, the
    value whose usual daily move is the targeted one (`profile.daily_target`), the trading capital — the position the
    smallest. None without a max loss or a volatility read: no example invented."""
    from openinterests.account import profile
    from openinterests.orders import sizing
    budget, _why = profile.manual_budget(root)
    try:
        vol = profile._volatility(root, EXAMPLE, now_ms=now_ms)
    except Exception:                                   # noqa: BLE001 — not readable: no example
        vol = None
    if budget is None or vol is None or not vol > 0:
        return None
    vol, price = D(str(vol)), D(100)                    # any price: every value below scales with it
    plan = {"initial_stop": str(price * (1 - vol)), "risk_budget": budget, "vol_1d": format(vol, "f")}
    size, _why = sizing.size_at(plan, price, 8)
    if size is None:
        return None
    day = D(budget["daily_target_usd"]) / vol if budget.get("daily_target_usd") else None
    capital = D(budget["allocated_usd"]) if budget.get("allocated_usd") else None
    return {"coin": EXAMPLE, "vol": vol, "loss": D(budget["usd"]), "by_loss": D(budget["usd"]) / vol, "by_day": day,
            "capital": capital, "value": size * price}


def _pct1(x) -> str:
    return f"{(D(str(x)) * 100).quantize(D('0.1'))}%"


def _set_usd(x) -> str:
    """A setting's amount as typed — « $10,000 », « $9.65 » —, a computed one to the cent (« $10.10 »)."""
    return money(D(str(x)).quantize(D("0.01")))


def _loss_of(risk, alloc) -> "D | None":
    return max_usd(risk, alloc) if risk is not None and (alloc is not None or risk["mode"] == "usd") else None


def _loss_share(risk, alloc) -> str:
    """THE MAX LOSS AS THE QUESTION AND THE DIALOG ASK IT, a share of the capital: one set in dollars reopens as its
    share, never on a default (independent review of UX-P2); "" while it cannot be said."""
    if risk is None:
        return ""
    if risk["mode"] == "pct":
        return f'{D(str(risk["value"])).normalize():f}'
    return f"{(D(str(risk['value'])) / alloc * 100).quantize(D('0.01')).normalize():f}" if alloc else ""


def _na(x) -> str:
    return f'<b class="mut">{UNREAD}</b>' if x is None else f"<b>{cents(x)}</b>"


def sizing_rows(*, alloc, dd, risk, account, free=None, example=None, style=None) -> str:
    """« SIZING » (framing 107): one row a setting — its name and ⓘ, its value, what it gives in dollars, « Edit ». A
    setting not set says so and has no « Edit »: « Set my risk », beside, asks it. A phone keeps the account's value
    alone beside the capital: no free margin, no amber line (Vincent, 2026-11-13: « on s'en fout de ça, supprime »)."""
    from openinterests.account import profile
    target = profile.daily_target(alloc, dd) if alloc is not None and dd is not None else None
    loss = _loss_of(risk, alloc)
    above = alloc is not None and account is not None and alloc > account
    cap = (f'<span>Account value {_na(account)}</span>'
           #: ONE NAME FOR THE ACCOUNT'S FREE MARGIN, PORTFOLIO'S AND HYPERLIQUID'S TICKET'S (scene S-A, Vincent 2026-11-19)
           f'<span class="opt{" n14" if above else ""}">Available to trade {_na(free)}</span>'
           + (f'<span class="opt amb">Above the account value <b>+{cents(alloc - account)}</b></span>' if above else ""))
    s, rule = _style(style), style_threshold(style, example)
    rows = (("capital", "Trading capital", "", None if alloc is None else _set_usd(alloc), cap,
             "" if alloc is None else f"{alloc.normalize():f}"),
            ("dd", "Max drawdown", DD_TIP, None if dd is None else _pct(dd),
             f"<span>Daily move <b>{cents(target)}</b></span>" if target is not None else "",
             "" if dd is None else f"{dd.normalize():f}"),
            ("loss", "Max loss per trade", "", None if risk is None else _pct(risk["value"]) if risk["mode"] == "pct"
             else _set_usd(risk["value"]),
             f"<span>A stop hit loses <b>−{cents(loss)}</b> <b>+ fees</b></span>" if loss is not None else "",
             _loss_share(risk, alloc)),
            ("style", STYLE_NAME, STYLE_TIP, STYLE_WORDS[s], f"<span>{STYLE_RULE} <b>{rule}</b></span>" if rule else "", s))
    out = ""
    for key, name, tip, value, effect, now in rows:
        on = value is not None
        edit = f'<button type="button" class="rkact" data-edit="{key}" data-value="{now}">Edit</button>' if on else ""
        info = ui.info(f"{name}\n{tip}") if tip else ""
        out += (f'<div class="rkrow"><span class="k">{name}{info}</span>'
                f'<span class="v{"" if on else " mut"}">{value if on else UNSET}</span>'
                f'<span class="g">{effect if on else ""}</span>{edit}</div>')
    return f'<div class="rkrows">{out}</div>'


def example_side(ex: "dict | None", *, alloc, dd, risk) -> str:
    """« SIZE OF A TRADE », BESIDE « SIZING », exact dollars; while a setting is missing, « Set my risk » in its place,
    opening the first missing question. BTC's daily range not read: « N/A », no example invented."""
    missing = [q for q, x in ((1, alloc), (2, dd), (3, risk)) if x is None]
    if missing:
        return ('<aside class="rkex"><div class="rkh"><h2>Size of a trade</h2></div>'
                f'<div class="rktodo"><div><span>Risk profile</span><b>{3 - len(missing)} of 3</b></div>'
                f'<a class="rkgo" href="{SET.lstrip("/")}/?q={missing[0]}&amp;from=/portfolio/risk/">Set my risk</a></div></aside>')
    rows = [("From the max loss per trade", ex and ex["by_loss"]), ("From the daily move", ex and ex["by_day"])]
    words = ""
    if ex:
        rows = [r for r in rows if r[1] is not None]
        #: THE CAPITAL BOUNDS IT TOO (`sizing.size_at`): said only when it is the smaller
        if ex["capital"] is not None and ex["capital"] < min(x for _k, x in rows):
            rows.append(("From the trading capital", ex["capital"]))
        words = {1: "", 2: "the smaller of the two"}.get(len(rows), "the smallest")
    head = f'<span>{ex["coin"]}, {_pct1(ex["vol"])} daily range</span>' if ex else ""
    return (f'<aside class="rkex"><div class="rkh"><h2>Size of a trade</h2>{head}</div>'
            + "".join(f'<div class="rkkv"><span>{k}</span>{_na(v or None)}</div>' for k, v in rows)
            + f'<div class="rkkv tot"><span>Position{f"<i>{words}</i>" if words else ""}</span>'
              f'{_na(ex and ex["value"])}</div></aside>')


def risk_page(*, alloc, dd, risk, account, free=None, example=None, limits: "dict | None" = None,
              style: "str | None" = None) -> str:
    """Portfolio › Risk (framing 107), one page for a computer and a phone: « Today » (`limits`, an account's day limits
    and its counters' view), « Sizing » and the size of a trade; the alert line under the market banner while alerts are
    quiet or held."""
    from . import limits_view, portfolio_page
    data = (f' data-capital="{"" if alloc is None else f"{alloc.normalize():f}"}"'
            f' data-account="{"" if not account else D(str(account)).quantize(D("0.01"))}"'
            f' data-rule="{style_threshold("swing", example) or ""}"')
    body = (f'<div class="rkpage"{data}>' + (limits_view.today(limits["view"], limits.get("latest")) if limits else "")
            + '<div class="rkblock rkside"><div><div class="rkh"><h2>Sizing</h2></div>'
            + sizing_rows(alloc=alloc, dd=dd, risk=risk, account=account, free=free, example=example, style=style)
            + "</div>" + example_side(example, alloc=alloc, dd=dd, risk=risk) + "</div></div>")
    html = ui.shell("Risk", "Portfolio", PAGE_CSS + portfolio_page.frame("Risk", body) + EDIT_JS)
    said = limits_view.line(limits["view"], notifications=limits.get("notif", False)) if limits else ""
    return html.replace('<template id="oipos"', said + '<template id="oipos"', 1) if said else html


#: RISK'S AND SET MY RISK'S OWN SHEET (framing 107: SYSTEM.md's tokens, portfolio.css's measures): no card, blocks 64 px
#: apart, rows of 44; Portfolio's tabs as drawn, here only until Portfolio's and the journal's own lots
PAGE_CSS = """<style>
.page:has(>.pfr),.page:has(>.rkset){max-width:1440px;margin:0 auto;padding:0 0 32px}
.btabs.pnav{height:40px;margin:0;padding:0 16px;gap:20px;border-bottom:1px solid var(--oi-line);align-items:stretch}
.btabs.pnav a{position:relative;display:flex;align-items:center;padding:0;border:0;font-size:var(--oi-fs-phsm)}
.btabs.pnav a.on::after{content:"";position:absolute;left:0;right:0;bottom:-1px;height:2px;background:var(--oi-text)}
.btabs.pnav a .odot{position:static;width:6px;height:6px;margin-left:7px}
.rkal{display:flex;align-items:center;gap:12px;min-height:44px;padding:6px 16px;border-bottom:1px solid var(--oi-line);
 color:var(--oi-amber);font-size:var(--oi-fs-phsm);white-space:nowrap}
.rkal>span{display:flex;flex-wrap:wrap;gap:2px 12px}.rkal i{font-style:normal;color:var(--oi-sub)}.rkal svg{width:14px;height:14px;margin-left:auto;flex:none;fill:none;stroke:var(--oi-text);stroke-width:1.5}
.rkblock{margin-top:40px}.rkpage>.rkblock:first-child{margin-top:24px}
.rkh{display:flex;align-items:center;height:44px;padding:0 16px;border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-xs)}
.rkh h2{flex:1;margin:0;font-size:var(--oi-fs-phsm);font-weight:600}
.rkpage .oii,.rkset .oii{width:20px;height:20px;margin:0 0 0 -1px;color:var(--oi-dim)}.rkpage .oii svg,.rkset .oii svg{width:12px;height:12px}
.rkpage .oii:hover{color:var(--oi-text)}
.oitip{max-width:300px;white-space:pre-line;line-height:18px}.oitip::first-line{font-weight:600}
.rkact{height:36px;padding:0 14px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-sm);background:none;color:var(--oi-text);
 font:500 var(--oi-fs-phsm) var(--oi-font);cursor:pointer}.rkact:hover{background:var(--oi-raise)}
.rklim{padding:0 16px 14px;font-size:var(--oi-fs-phsm);white-space:nowrap}.rklim+.rklim{margin-top:40px}
.rkhd{display:flex;align-items:center;justify-content:space-between;height:48px;color:var(--oi-sub)}.rkhd>span{display:flex;align-items:center}
.rkfg{display:flex;align-items:baseline;justify-content:space-between}.rkfg>div{display:flex;align-items:baseline;gap:12px}
.rkfg b{font-size:var(--oi-fs-xl);line-height:22px;font-weight:600}.rkfg span{color:var(--oi-sub)}.rkfg i{font-style:normal}
.rkbar{height:4px;margin:10px 0 9px;border-radius:2px;background:var(--oi-line2);overflow:hidden}.rkbar.off{visibility:hidden}
.rkbar i{display:block;height:100%;border-radius:2px;background:var(--oi-text)}.rklim.hit .rkbar i{background:var(--oi-down)}
.rkft{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 12px;min-height:18px;line-height:18px;color:var(--oi-sub)}
.rkft>div{display:flex;flex-wrap:wrap;gap:4px 12px}.rkft b,.rkrow .g b{margin-left:3px;font-weight:500;color:var(--oi-text)}
.rkft .neg{color:var(--oi-down)}.rkrow .g .mut{color:var(--oi-dim)}
.rkrow{display:grid;grid-template-columns:minmax(0,1fr) auto auto;column-gap:12px;align-content:center;align-items:center;height:64px;
 padding:0 16px;border-bottom:1px solid var(--oi-line);white-space:nowrap}
.rkrow .k{display:flex;align-items:center;grid-area:1/1;color:var(--oi-sub);font-size:var(--oi-fs-phsm)}
.rkrow .g{grid-area:2/1;margin-top:3px;color:var(--oi-sub);font-size:var(--oi-fs-sm)}.rkrow .g:empty{display:none}
.rkrow .g b{margin-left:0}
.rkrow .v{grid-area:1/2/span 2;font-size:var(--oi-fs-ph);font-weight:600}.rkrow .v.mut{font-weight:500}
.rkrow .rkact{grid-area:1/3/span 2}.rkrow .opt{display:none}
.rkex{margin-top:40px}.rkkv{display:flex;align-items:center;justify-content:space-between;height:44px;padding:0 16px;
 border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-phsm)}.rkkv span{color:var(--oi-sub)}.rkkv b{font-weight:500}
.rkkv.tot{border-bottom:0}.rkkv.tot span{color:var(--oi-text)}.rkkv.tot b{font-size:var(--oi-fs-lg);font-weight:600}
.rkkv i{margin-left:12px;font-style:normal;color:var(--oi-dim)}
.rktodo{display:flex;flex-direction:column;gap:12px;padding:16px 16px 0;font-size:var(--oi-fs-phsm)}
.rktodo div{display:flex;justify-content:space-between;color:var(--oi-sub)}.rktodo b{font-weight:500;color:var(--oi-text)}
.rkgo{display:flex;align-items:center;justify-content:center;width:100%;height:48px;border:0;border-radius:var(--oi-r-md);
 background:var(--oi-up);color:var(--oi-bg);font:600 var(--oi-fs-ph) var(--oi-font);cursor:pointer}
.rkgo:disabled{background:var(--oi-chip);color:var(--oi-sub);cursor:default}
/* a field, its ready values, what it gives: the dialog's and the questions' */
.rkfield{display:flex;align-items:center;gap:8px;height:48px;padding:0 12px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-md)}
.rkfield:focus-within{border-color:var(--oi-text)}.rkfield span{color:var(--oi-sub);font-size:var(--oi-fs-phsm)}
.rkfield input{flex:1;min-width:0;padding:0;border:0;outline:0;background:none;color:var(--oi-text);text-align:right;font:500 var(--oi-fs-ph) var(--oi-font)}
.rkfill{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;gap:4px;margin-top:8px}
.rkfill button{height:40px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-sm);background:none;color:var(--oi-text);
 font:500 var(--oi-fs-phsm) var(--oi-font);cursor:pointer}.rkfill button:hover{background:var(--oi-hover)}
.rkfill button.on{border-color:var(--oi-text);background:var(--oi-text);color:var(--oi-bg)}
.rkeff{display:flex;align-items:center;gap:12px;height:36px;color:var(--oi-sub);font-size:var(--oi-fs-phsm);white-space:nowrap}
.rkeff b{margin-left:3px;font-weight:500;color:var(--oi-text)}.rksay{color:var(--oi-down);font-size:var(--oi-fs-phsm)}
/* the dialog, a phone's sheet */
.rkdlg .rkscrim{position:fixed;inset:0;z-index:50;background:var(--oi-scrim)}
.rkbox{position:fixed;z-index:51;left:0;right:0;bottom:0;padding-bottom:calc(12px + env(safe-area-inset-bottom,0px));
 border:1px solid var(--oi-line2);border-width:1px 0 0;border-radius:var(--oi-r-xl) var(--oi-r-xl) 0 0;background:var(--oi-panel);box-shadow:var(--oi-shadow)}
.rkbox::before{content:"";display:block;width:36px;height:4px;margin:8px auto 4px;border-radius:2px;background:var(--oi-field)}
.rkbh{display:flex;align-items:center;height:48px;padding:0 16px}.rkbh h2{flex:1;margin:0;font-size:var(--oi-fs-ph);font-weight:600}.rkbh button{display:none}
.rkbb{padding:4px 16px 12px}.rkbf{position:relative;display:flex;gap:8px;padding:0 16px}
/* a refusal in the room left over the buttons: it moves nothing */
.rkbf .rksay{position:absolute;left:16px;top:-20px;line-height:16px}
.rkbf button{flex:1;height:48px;border:1px solid var(--oi-line2);border-radius:var(--oi-r-sm);background:none;color:var(--oi-text);
 font:500 var(--oi-fs-ph) var(--oi-font);cursor:pointer}
.rkbf [data-go]:enabled{border-color:var(--oi-text);background:var(--oi-text);color:var(--oi-bg)}.rkbf button:disabled{color:var(--oi-dim);cursor:default}
.rkseg{display:flex;margin-top:4px;padding:2px;border-radius:var(--oi-r-sm);background:var(--oi-raise)}
.rkseg button{flex:1;height:40px;border:0;border-radius:var(--oi-r-tag);background:none;color:var(--oi-sub);font:500 var(--oi-fs-ph) var(--oi-font);cursor:pointer}
.rkseg button[aria-pressed=true]{background:var(--oi-chip);color:var(--oi-text)}
/* Set my risk: one question a screen, one column of 480 */
.rkset{max-width:480px;margin:16px auto 0;padding:0 16px}
.rktop{display:flex;align-items:center;gap:8px;height:36px;margin-left:-8px;color:var(--oi-sub);font-size:var(--oi-fs-phsm)}
.rktop b{margin-right:4px;font-weight:600;color:var(--oi-text)}
.rkback{display:inline-flex;align-items:center;justify-content:center;width:40px;height:40px;padding:0;border:0;border-radius:var(--oi-r-sm);
 background:none;color:var(--oi-sub);cursor:pointer}.rkback:hover{background:var(--oi-raise);color:var(--oi-text)}
.rkback svg,.rkbh svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}
.rksteps{display:flex;gap:4px;margin:8px 0 28px}.rksteps i{flex:1;height:2px;border-radius:1px;background:var(--oi-line2)}.rksteps i.on{background:var(--oi-text)}
.rkset h1{min-height:52px;margin-bottom:20px;font-size:var(--oi-fs-xl);line-height:26px;letter-spacing:0}
.rkset .rkfield{padding:0 14px}.rkset .rkfield input{text-align:left;font-size:var(--oi-fs-lg);font-weight:600}.rkset .rkfill button{height:44px}
.rkset .rkeff{height:44px}.rkset .rkeff b{margin:0 3px 0 0}.rkset .rkgo{margin-top:12px}.rkset .rksay{display:flex;align-items:center;height:28px}
@media(max-width:899px){.oitoast{top:auto;bottom:calc(76px + env(safe-area-inset-bottom,0px))}}
@media(min-width:900px){
 .page:has(>.pfr),.page:has(>.rkset){padding:16px 12px 80px}.btabs.pnav{padding:0 12px 0 20px}.btabs.pnav a{font-size:var(--oi-fs-xs)}
 .rkal{min-height:0;height:36px;padding:0 20px;font-size:var(--oi-fs-xs)}
 .rkblock{margin-top:64px}.rkh{height:40px;padding:0 20px}.rkh h2{font-size:var(--oi-fs-xs)}.rkh span{color:var(--oi-sub);font-size:var(--oi-fs-xxs)}
 .rkact{height:24px;padding:0 10px;font-size:var(--oi-fs-xs)}
 .rkduo{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:40px}
 .rklim{padding:0 20px 14px;font-size:var(--oi-fs-xs)}.rklim+.rklim{margin-top:0}.rkhd{height:40px}.rkfg b{font-size:var(--oi-fs-lg)}
 .rkft{min-height:15px;line-height:15px}
 .rkrow{grid-template-columns:160px 90px minmax(0,1fr) auto;column-gap:0;height:44px;padding:0 20px}
 .rkrow .k{font-size:var(--oi-fs-xs)}.rkrow .v{grid-area:1/2;font-size:var(--oi-fs-sm)}
 .rkrow .g{display:flex;gap:24px;grid-area:1/3;margin:0;font-size:var(--oi-fs-xs)}
 .rkrow .g b{margin-left:3px}.rkrow .g b+b{margin-left:0}
 .rkrow .g .amb b{color:var(--oi-amber)}.rkrow .rkact{grid-area:1/4}.rkrow .opt{display:inline}
 .rkex{margin-top:64px}.rkkv{padding:0 20px;font-size:var(--oi-fs-xs)}.rktodo{padding:16px 20px 0;font-size:var(--oi-fs-sm)}
 .rkgo{height:44px;font-size:var(--oi-fs-md)}
 .rkfield{height:40px}.rkfield input{font-size:var(--oi-fs-sm)}.rkfield span,.rkeff,.rksay,.rkfill button{font-size:var(--oi-fs-xs)}.rkfill button{height:28px}
 .rkbox{left:50%;right:auto;top:22vh;bottom:auto;width:400px;margin-left:-200px;padding:0;border-width:1px;border-radius:var(--oi-r-lg)}
 .rkbox::before{display:none}.rkbh{height:52px;padding:0 16px 0 20px}.rkbh h2{font-size:var(--oi-fs-md)}
 .rkbh button{display:flex;align-items:center;justify-content:center;width:28px;height:28px;padding:0;border:0;border-radius:var(--oi-r-sm);
  background:none;color:var(--oi-sub);cursor:pointer}
 .rkbb{padding:4px 20px 16px}.rkbf{align-items:center;height:60px;padding:0 20px;border-top:1px solid var(--oi-line2)}
 .rkbf .rksay{position:static;flex:1}.rkbf button{flex:none;height:32px;padding:0 14px;font-size:var(--oi-fs-xs)}
 .rkseg button{height:32px;font-size:var(--oi-fs-sm)}
 .rkset{margin-top:56px}.rktop{font-size:var(--oi-fs-xs)}.rkback{width:32px;height:32px}.rkset .rkfield{height:48px}.rkset .rkfield span{font-size:var(--oi-fs-sm)}
 .rkset .rkfill button{height:32px}.rkset .ph{display:none}}
@media(min-width:1024px){.rkrow{grid-template-columns:190px 110px minmax(0,1fr) auto}}
@media(min-width:1200px){.rkduo,.rkside{display:grid;grid-template-columns:minmax(0,1fr) 381px;column-gap:56px;align-items:start}.rkex{margin-top:0}}
@media(min-width:900px) and (max-width:1439px){.rkrow .n14{display:none}}
@media(prefers-reduced-motion:no-preference){.rkbox{animation:oislide .12s ease-out}@media(min-width:900px){.rkbox{animation-name:oirise}}}
</style>"""


#: SETTINGS' CARD (and the former Risk's: its bytes kept, Settings' validated reference unmoved, until Settings' own lot)
RISK_CSS = """<style>
.rkd{display:none}.pfr .psets.pcard,.pfs .psets.pcard{margin:12px 16px 0;padding:0 16px;border-radius:14px;
 background:var(--oi-panel);border:1px solid var(--oi-line)}
.pfr .psets.pcard .pset:last-child,.pfs .psets.pcard .pset:last-child{border-bottom:0}.pfr .pset .neg{color:var(--oi-down)}.pfr .pset.amb span,.pfr .pset.amb b{color:var(--oi-amber)}
@media(min-width:900px){.rkd{display:block;padding-top:18px}.rkp{display:none}.pfs .psets.pcard{margin:18px 0 0;max-width:480px}
 .rkgrid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
 .rkc,.rksz{margin:0;padding:14px 18px 6px}.rksz{margin-top:16px}
 .rkh{display:flex;justify-content:space-between;align-items:center;gap:8px;font-size:var(--oi-fs-sm);color:var(--oi-sub)}
 .rked{display:inline-flex;align-items:center;min-height:30px;padding:0 12px;border-radius:9px;border:1px solid var(--oi-line2);
  color:var(--oi-text);font-size:var(--oi-fs-sm)}
 .rkc .pbig{margin:6px 0 10px;font-size:var(--oi-fs-xl)}.rkc .pbig small{font-size:var(--oi-fs-md);font-weight:500;color:var(--oi-sub)}
 .rkc .prow,.rksz .prow{border-top:1px solid var(--oi-line);border-bottom:0}.rkc .prow .pv{font-weight:600}
 .rkc .pk.amb,.rkc .pv.amb{color:var(--oi-amber)}.rksz h5{margin:2px 0 10px;font-size:var(--oi-fs-md);font-weight:600}
 .rksz .prow .pv{font-weight:500}.rksz .prow.tot .pk,.rksz .prow.tot .pv{font-weight:600;color:var(--oi-text)}
 .rkset{padding:0;margin-top:16px;max-width:320px}}
</style>"""


#: WHAT A VALUE TYPED GIVES, said by the dialog and the questions with the same words' figures as the rows: the daily move,
#: capital × drawdown ÷ 2.5 ÷ √365 (`profile.daily_target`); a share of the capital, exact then to the cent, half to even
#: as `cents` prints the row ($100.50 at 1 % is $1.00). `typed`: the number by the server's own rule (`oiPlain`), else
#: the words as typed, for the server to refuse: never guessed, never sent empty. `good`: a figure can be said of it
_FIGURES_JS = r"""function usd(x){return "$"+x.toLocaleString("en-US",{minimumFractionDigits:2,maximumFractionDigits:2});}
function typed(i){var r=i.value.replace(/[%\s]/g,""),p=(window.oiPlain||String)(r);return p||i.value.trim();}
function good(v){return /^\d*\.?\d*$/.test(v)&&+v>0;}
function move(c,v){return usd(Math.round(c*v/100/2.5/Math.sqrt(365)*100)/100);}
function part(c,v){function cut(x){var p=String(x).split(".");return [BigInt(p[0]+(p[1]||"")),(p[1]||"").length];}
  var a=cut(c),b=cut(v),n=a[0]*b[0],d=BigInt(10)**BigInt(a[1]+b[1]),q=n/d,r=BigInt(2)*(n%d);
  if(r>d||(r===d&&q%BigInt(2)))q+=BigInt(1);return usd(Number(q)/100);}
"""

#: ONE DIALOG FOR EVERY « EDIT » (framing 107), a sheet on a phone: the value set, its ready values, what it gives, « Turn
#: off » for a day limit set, « Save » once the field holds a value; each posted where it was (`web_decide`), a refusal
#: said in its place until the next key (a toast once the dialog is closed), one save at a time, all locked until its answer, a saved value read again from the page. `data-still`: the minute's refresh waits
EDIT_JS = r"""<script>(function(){
var R=document.querySelector(".rkpage");if(!R)return;var A=R.dataset,M=null,FROM=null,BUSY=false;
"""+_FIGURES_JS+r"""
function word(k,v){return "<span>"+k+(v?" <b>"+v+"</b>":"")+"</span>";}
function pcts(l){return l.map(function(x){return [x,x+"%"];});}
var F={capital:{t:"Trading capital",u:"$",c:A.account?[[A.account,"Account "+usd(+A.account)]]:[],p:function(v){return ["allocated",{amount:v}];}},
 dd:{t:"Max drawdown",u:"%",c:pcts(["10","20","30"]),e:function(v){return A.capital?word("Daily move per trade",move(+A.capital,v)):"";},
  p:function(v){return ["drawdown",{value:v}];}},
 loss:{t:"Max loss per trade",u:"%",c:pcts(["0.5","1","2"]),e:function(v){return A.capital?word("A stop hit loses","−"+part(A.capital,v)):"";},
  p:function(v){return ["risk",{mode:"pct",value:v}];}},
 day_loss:{t:"Daily loss limit",u:"% of trading capital",off:1,e:function(v,d){var up=d.now&&v>+d.now,c=up?d.next:d.cap;
   return (c?word("Limit",part(c,v)):"")+(up?word("From 00:00 UTC"):"");},p:function(v){return ["limits",{which:"day_loss",value:v}];}},
 trades:{t:"Trades per day",u:"",off:1,e:function(v,d){return d.now&&v>+d.now?word("From 00:00 UTC"):"";},
  p:function(v){return ["limits",{which:"trades",value:v}];}},
 style:{t:"Style",p:function(v){return ["style",{value:v}];}}};
function close(){if(!M)return;M.remove();M=null;if(FROM&&document.contains(FROM))FROM.focus();}
function open(b){close();FROM=b;var k=b.dataset.edit,f=F[k],d=b.dataset,st=k==="style",picked=d.value;if(!f)return;
  M=document.createElement("div");M.className="rkdlg";M.setAttribute("data-still","");
  M.innerHTML='<div class="rkscrim"></div><div class="rkbox" role="dialog" aria-modal="true" aria-label="'+f.t+'"><div class="rkbh"><h2>'+f.t
   +'</h2><button type="button" data-x aria-label="Close"><svg viewBox="0 0 24 24"><path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/></svg></button></div><div class="rkbb">'
   +(st?'<div class="rkseg" role="group"><button type="button" data-v="swing">Swing</button><button type="button" data-v="intraday">Intraday</button></div>'
    :'<label class="rkfield"><input inputmode="'+(k==="trades"?"numeric":"decimal")+'" autocomplete="off" aria-label="'+f.t+'">'+(f.u?"<span>"+f.u+"</span>":"")+"</label>"
     +(f.c&&f.c.length?'<div class="rkfill">'+f.c.map(function(c){return '<button type="button" data-fill="'+c[0]+'">'+c[1]+"</button>";}).join("")+"</div>":""))
   +'<div class="rkeff"></div></div><div class="rkbf">'+(f.off&&d.value?'<button type="button" data-off>Turn off</button>':"")
   +'<span class="rksay" role="status"></span><button type="button" data-go>Save</button></div></div>';
  var i=M.querySelector("input"),go=M.querySelector("[data-go]"),say=M.querySelector(".rksay"),eff=M.querySelector(".rkeff"),box=M;
  if(i)i.value=d.value||"";
  function val(){return st?picked:typed(i);}
  function draw(){say.textContent="";var v=val();
    if(st){box.querySelectorAll("[data-v]").forEach(function(x){x.setAttribute("aria-pressed",x.dataset.v===picked?"true":"false");});
      var r=picked==="intraday"?"Off":A.rule;eff.innerHTML=r?word("BTC, target too close",r):"";return;}
    var ok=good(v);go.disabled=!v;eff.innerHTML=ok&&f.e?f.e(v,d):"";
    box.querySelectorAll("[data-fill]").forEach(function(x){x.classList.toggle("on",ok&&+x.dataset.fill===+v);});}
  function refused(w){BUSY=false;if(M)M.lock();if(M===box){say.textContent=w;if(i)i.focus();}else window.oiUI.toast(false,w,f.t);}
  function send(v){if(BUSY)return;var c=f.p(v);BUSY=true;say.textContent="";box.lock();
    fetch("/api/profile/"+c[0],{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},body:JSON.stringify(c[1])})
    .then(function(r){return r.json();}).then(function(j){if(!j.ok)return refused(j.say||"Not saved");
      try{sessionStorage.setItem("oiSaved","1");sessionStorage.setItem("oiEdited",k);}catch(x){}location.reload();})
    .catch(function(){refused("Not saved");});}
  M.lock=function(){box.querySelectorAll("input,.rkbb button,.rkbf button").forEach(function(x){x.disabled=BUSY;});if(!BUSY&&!val())go.disabled=true;};
  document.body.appendChild(M);draw();M.lock();if(i)i.focus();else M.querySelector('[aria-pressed="true"]').focus();
  if(i)i.addEventListener("input",draw);
  M.addEventListener("click",function(e){var t=e.target,x;
    if(t.classList.contains("rkscrim")||t.closest("[data-x]"))return close();
    if((x=t.closest("[data-fill]"))){i.value=x.dataset.fill;return draw();}
    if((x=t.closest("[data-v]"))){picked=x.dataset.v;return draw();}
    if(t.closest("[data-off]"))return send(null);if(t.closest("[data-go]"))send(val());});
  if(i)i.addEventListener("keydown",function(e){if(e.key==="Enter"&&!go.disabled)send(val());});}
document.addEventListener("keydown",function(e){if(e.key==="Escape")close();
  //: THE KEYBOARD STAYS IN THE DIALOG
  if(e.key!=="Tab"||!M)return;var l=[].filter.call(M.querySelectorAll("button,input"),function(x){return !x.disabled&&x.offsetParent;}),
    a=l[0],z=l[l.length-1],on=document.activeElement;
  if(e.shiftKey?on===a:on===z){e.preventDefault();(e.shiftKey?z:a).focus();}});
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("[data-edit]");if(b)open(b);});
//: « SAVED » NEVER COVERS THE ROW JUST EDITED: on a phone it sits above the bottom bar, the page moves that row over it
try{var K=sessionStorage.getItem("oiEdited");sessionStorage.removeItem("oiEdited");}catch(x){}
if(K&&innerWidth<900)setTimeout(function(){var t=document.querySelector(".oitoast"),b=R.querySelector('[data-edit="'+K+'"]'),
  r=b&&b.closest(".rkrow,.rklim");if(!t||!r)return;var over=r.getBoundingClientRect().bottom-t.getBoundingClientRect().top+12;
  if(over>0){R.style.paddingBottom=over+"px";scrollBy(0,over);}},120);
})();</script>"""


CHEVL = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 7l-5 5 5 5"></path></svg>'


def set_page(*, alloc, dd, risk, account) -> str:
    """SET MY RISK (§1.5; drawn by framing 107), THE FIRST SETUP: three questions, one a screen — the trading capital
    (« Account $x » fills it), the tolerated drawdown (10 · 20 · 30 %, its daily move and its ⓘ), the max loss per trade
    (0.5 · 1 · 2 %, its amount and its share of the account); each Continue saves its answer, a refusal said under it;
    Save, the last, goes back where it was opened from, « Saved ». A back arrow, never Portfolio's tabs: a passage.
    Opened on the question asked (`?q=`), else the first missing."""
    first = next((q for q, x in ((1, alloc), (2, dd), (3, risk)) if x is None), 1)

    def step(q, ask, name, value, unit, fills, effect):
        back = (f'<a class="rkback" href="{HREF.lstrip("/")}/" aria-label="Back">{CHEVL}</a>' if q == 1 else
                f'<button type="button" class="rkback" data-back aria-label="Back">{CHEVL}</button>')
        bars = "".join(f'<i{" class=on" if i <= q else ""}></i>' for i in (1, 2, 3))
        chips = "".join(f'<button type="button" data-fill="{v}">{w}</button>' for v, w in fills)
        return (f'<section data-q="{q}"{"" if q == 1 else " hidden"}><div class="rktop">{back}<b>Set my risk</b>'
                f'<span>{q} of 3</span></div><div class="rksteps" aria-hidden="true">{bars}</div><h1>{ask}</h1>'
                f'<label class="rkfield"><input name="{name}" inputmode="decimal" autocomplete="off" '
                f'aria-label="{re.sub("<[^>]+>", " ", ask)}" value="{ui.h(value)}"><span>{unit}</span></label>'
                + (f'<div class="rkfill">{chips}</div>' if chips else "") + f'<div class="rkeff">{effect}</div>'
                f'<button type="button" class="rkgo" data-save="{q}">{"Save" if q == 3 else "Continue"}</button>'
                '<div class="rksay" role="status"></div></section>')

    def pcts(values):
        return [(v, f"{v}%") for v in values]
    steps = (step(1, "What is your trading capital?", "capital", "" if alloc is None else f"{D(str(alloc)).normalize():f}", "$",
                  [(D(str(account)).quantize(D("0.01")), f"Account {cents(account)}")] if account else [], "")
             + step(2, "How far can your trading capital<br>fall from its peak?", "drawdown",
                    f"{dd.normalize():f}" if dd is not None else DD_PICKED, "%", pcts(DD_CHIPS),
                    f'<span hidden><b data-dt></b> daily move per trade</span>{ui.info(chr(10).join(("Daily move", DD_TIP)))}')
             + step(3, 'The most you accept to lose <br class="ph">on one trade?', "loss", _loss_share(risk, alloc) or LOSS_PICKED,
                    "%", pcts(LOSS_CHIPS), '<span hidden><b data-ml></b> per trade</span>'
                                           '<span hidden><b data-share></b> of account</span>'))
    data = (f' data-first="{first}" data-account="{"" if not account else D(str(account))}"'
            f' data-capital="{"" if alloc is None else D(str(alloc))}"')
    #: `data-still`: a form being filled is never swapped by the minute's refresh (`ui.LIVE_JS`)
    return ui.shell("Set my risk", "Portfolio", f'{PAGE_CSS}<div class="rkset" data-still{data}>{steps}</div>' + SET_JS)


SET_JS = r"""<script>(function(){
var R=document.querySelector(".rkset");if(!R)return;
"""+_FIGURES_JS+r"""
var q=+(new URLSearchParams(location.search).get("q")||R.dataset.first)||1,acct=+R.dataset.account||0;
if(!R.querySelector('[data-q="'+q+'"]'))q=1;
function sec(){return R.querySelector('[data-q="'+q+'"]');}
function show(n){q=n;R.querySelectorAll("section").forEach(function(s){s.hidden=+s.dataset.q!==n;});hint();
  sec().querySelector("input").focus({preventScroll:true});}
function val(n){return typed(R.querySelector('input[name="'+n+'"]'));}
function cap(){var v=val("capital");return good(v)?v:R.dataset.capital||"";}
function put(k,t){var b=R.querySelector("["+k+"]");b.textContent=t;b.parentNode.hidden=!t;}
//: THE AMOUNTS EACH ANSWER GIVES (§1.5), to the cent as Risk says them; the action neutral until the field holds a value
function hint(){var c=cap(),dd=val("drawdown"),l=val("loss"),ml=c&&good(l);
  put("data-dt",c&&good(dd)?move(c,dd):"");put("data-ml",ml?part(c,l):"");put("data-share",ml&&acct?(c*l/acct).toFixed(1)+"%":"");
  R.querySelectorAll("section").forEach(function(s){var t=typed(s.querySelector("input")),v=good(t)?+t:0;s.querySelector("[data-save]").disabled=!t;
    s.querySelectorAll("[data-fill]").forEach(function(b){b.classList.toggle("on",+b.dataset.fill===v);});});}
function quiet(){sec().querySelector(".rksay").textContent="";}
R.addEventListener("input",function(){quiet();hint();});
R.addEventListener("keydown",function(e){if(e.key==="Enter"&&e.target.tagName==="INPUT")sec().querySelector("[data-save]").click();});
R.addEventListener("click",function(e){var c=e.target.closest("[data-fill]");
  if(c){sec().querySelector("input").value=c.dataset.fill;quiet();return hint();}
  if(e.target.closest("[data-back]"))return show(q-1);
  var s=e.target.closest("[data-save]");if(!s)return;var n=+s.dataset.save,say=sec().querySelector(".rksay");
  var call=n===1?["/api/profile/allocated",{amount:val("capital")}]:n===2?["/api/profile/drawdown",{value:val("drawdown")}]
    :["/api/profile/risk",{mode:"pct",value:val("loss")}];
  //: LOCKED UNTIL THE ANSWER: what is typed meanwhile would be neither the value saved nor one the page keeps
  var of=sec();function lock(on){of.querySelectorAll("input,button:not(.oii)").forEach(function(x){x.disabled=on;});}
  function refused(w){lock(false);say.textContent=w;of.querySelector("input").focus({preventScroll:true});}
  lock(true);say.textContent="";fetch(call[0],{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
    body:JSON.stringify(call[1])}).then(function(r){return r.json();}).then(function(j){if(!j.ok)return refused(j.say||"Not saved");
    if(n<3){lock(false);return show(n+1);}
    try{sessionStorage.setItem("oiSaved","1");}catch(x){}location.href=from();})
  .catch(function(){refused("Not saved");});});
//: BACK WHERE IT WAS OPENED FROM (revue 52, 2026-11-10: from the trade block, the asset and its preparation; from Risk,
//: Risk), « from » a path of this site only — else Portfolio; its query kept as written, encoded or not (an idea's
//: `:`, a HIP-3 market's: Codex's review of 7d217c56); its path, once normalized, never two slashes — dot segments made
//: `/asset/..//host` an external `//host` (Codex's review of 45808092)
function from(){var f=new URLSearchParams(location.search).get("from")||"",u=null;try{u=new URL(f,location.origin);}catch(x){}
  return u&&/^\/(?![\/\\])/.test(f)&&!/[\s\\]/.test(f)&&u.origin===location.origin&&/^(\/[\w.:-]+)*\/?$/.test(u.pathname)
    ?u.pathname+u.search:"/portfolio/";}
if(new URLSearchParams(location.search).get("from"))R.querySelector("a.rkback").setAttribute("href",from());
show(q);})();</script>"""


def now(root, which: str, *, address, now_ms: int, session: "dict | None" = None) -> str:
    """RISK, OR SET MY RISK (`which` « set »), RENDERED NOW for the desk (Vincent, 2026-11-10: the Profile saved shows
    at once): the Profile read now; the account's value as Portfolio's render last read it (`account_history`'s kept
    answer, no read here), its share unsaid when that read is old or failed. SETTINGS (`which` « settings ») too, the
    account's own (`account_settings`)."""
    if which == "settings":
        return account_settings(root, address=address, session=session)
    from openinterests.account import history as account_history, profile
    from openinterests.execution import network
    from openinterests.app import portfolio_page as pf
    try:
        got = account_history.portfolio(root, network.current(), None, now_ms=now_ms)
        value = pf._points(got["periods"]["week"]["accountValueHistory"])[-1][1] if got and pf._known(got, now_ms) else None
    except Exception:                                   # noqa: BLE001 — unread: no share said
        value = None
    p = profile.read_profile(root)
    figures = dict(alloc=D(str(p["allocated_usd"])) if p else None, dd=profile.read_max_drawdown(root),
                   risk=profile.read_risk(root), account=value)
    with ui.account(address, profile.risk_steps(root)):
        if which == "set":
            return set_page(**figures)
        #: THE TWO DAY LIMITS, EVERY ACCOUNT'S (story 7.4, SP-REQ-37): each its own counters, read by the counters job
        from . import limits_view
        v = limits_view.view_of(root, address, now_ms)
        limits = None if v is None else {"view": v, "latest": figures["alloc"], "notif": bool(address)}
        return risk_page(**figures, free=free_margin(root, now_ms=now_ms), example=size_example(root, now_ms=now_ms),
                         limits=limits, style=profile.read_style(root))


def free_margin(root, *, now_ms: int) -> "D | None":
    """THE FREE MARGIN ON HYPERLIQUID PERPS, as Portfolio's book last read it (`trades.MARGIN_FILE`, no read here); None
    when older than Portfolio's staleness or never read."""
    import json
    from pathlib import Path
    from . import portfolio_page, trades
    try:
        kept = json.loads((mine(root) / trades.MARGIN_FILE).read_text()).get("") or {}
        fresh = kept.get("at_ms") is not None and now_ms - int(kept["at_ms"]) <= portfolio_page.STALE_MS
        return D(str(kept["usable"])) if fresh and kept.get("usable") is not None else None
    except (OSError, ValueError, TypeError, ArithmeticError, AttributeError):
        return None


def render(root, *, address, strategy_dexes, now_ms: int) -> dict:
    """Risk and Set my risk at their addresses, for the every-minute render; the former address sending on; Settings."""
    from openinterests.app import portfolio_page
    from openinterests.account import profile
    p = profile.read_profile(root)
    alloc = D(str(p["allocated_usd"])) if p else None
    figures = dict(alloc=alloc, dd=profile.read_max_drawdown(root), risk=profile.read_risk(root),
                   account=portfolio_page.VALUE)
    return {ui.file_of(HREF): risk_page(**figures, free=free_margin(root, now_ms=now_ms),
                                        example=size_example(root, now_ms=now_ms), style=profile.read_style(root)),
            ui.file_of(SET): set_page(**figures),
            "profile/capital/index.html": portfolio_page.former("profile/capital/index.html"),
            ui.file_of(SETTINGS): settings_page(address=address)}
