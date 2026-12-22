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
"""
from __future__ import annotations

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
#: THE PROFILE'S STYLE (epic-pre-order-review S5, PO-REQ-82; mock-ups of framing 99-pre-order-review-s5, validated by
#: Vincent on 2026-12-20): its name, its two values, Swing until set; its ⓘ says what Swing does in the card's own
#: words for the day's move; its row names G1 on the page's BTC
STYLE_NAME, STYLE_TIP, STYLE_RULE = "Style", "Swing flags a target under the daily range", "BTC, target too close"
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


def style_card(style, example) -> str:
    """A COMPUTER'S STYLE CARD, in the served cards' form: the name and its ⓘ, « Edit » opening the sheet, the value
    large, the rule's row in both states (the card keeps its height)."""
    s = _style(style)
    t = style_threshold(s, example)
    row = f'<div class="prow rkst"><span class="pk">{STYLE_RULE}</span><span class="pv">{t}</span></div>' if t else ""
    return (f'<section class="pcard rkc"><div class="rkh"><span>{STYLE_NAME}{ui.info(STYLE_TIP)}</span>'
            f'<button type="button" class="rked" data-style="{s}">Edit</button></div>'
            f'<div class="pbig">{STYLE_WORDS[s]}</div>{row}</section>')


def style_row(style, example) -> str:
    """A PHONE'S STYLE CARD, `risk_rows`' line opening the sheet, the rule's row under it."""
    s = _style(style)
    t = style_threshold(s, example)
    row = f'<div class="pset rkst"><span>{STYLE_RULE}</span><b>{t}</b></div>' if t else ""
    return (f'<div class="psets pcard"><div class="pset rk"><span>{STYLE_NAME}{ui.info(STYLE_TIP)}</span>'
            f'<a href="portfolio/risk/" role="button" data-style="{s}"><b>{STYLE_WORDS[s]}</b><i>›</i></a></div>'
            f'{row}</div>')


def _pct(x) -> str:
    return f"{D(str(x)).normalize():f}%"


def _edit(q: int) -> str:
    return f'{SET.lstrip("/")}/?q={q}&amp;from=/portfolio/risk/'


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


def _approx(x) -> str:
    return f"≈ {money(D(str(x)).quantize(D(1)))}"


def _set_usd(x) -> str:
    """A setting's amount as typed — « $10,000 », « $9.65 » —, a computed one to the cent (« $10.10 »)."""
    return money(D(str(x)).quantize(D("0.01")))


def _loss_of(risk, alloc) -> "D | None":
    return max_usd(risk, alloc) if risk is not None and (alloc is not None or risk["mode"] == "usd") else None


def _loss_text(risk, loss) -> str:
    if risk is None:
        return "—"
    if risk["mode"] == "pct":
        return f"{_pct(risk['value'])} · {_set_usd(loss)}" if loss is not None else _pct(risk["value"])
    return _set_usd(risk["value"])


def risk_rows(*, alloc, dd, risk, account, free=None, example=None, more: str = "") -> str:
    """A PHONE'S RISK (framing 61, N2): the trading capital, the account's value beside it, the max drawdown and its
    daily move, the max loss per trade — each setting reopening its question; then what a stop hit loses and the BTC
    example's position. « — » for a setting not set or a value not read."""
    from openinterests.account import profile
    target = profile.daily_target(alloc, dd) if alloc is not None and dd is not None else None
    loss = _loss_of(risk, alloc)

    def line(q, label, value, tip=""):
        return f'<div class="pset rk"><span>{label}{tip}</span><a href="{_edit(q)}"><b>{value}</b><i>›</i></a></div>'
    out = (line(1, "Trading capital", "—" if alloc is None else _set_usd(alloc))
           + f'<div class="pset"><span>Account value</span><b>{"—" if account is None else cents(account)}</b></div>'
           #: THE PHONE KEEPS THE VALIDATED MOCKUP (Vincent, 2026-11-13, on the phone's Risk: « on s'en fout de ça,
           #: supprime »): no free margin, no amber line here — the desktop's card says them
           + line(2, "Max drawdown", "—" if dd is None else f"{_pct(dd)} · {_set_usd(target)}/day" if target is not None
                  else _pct(dd), tip=ui.info(DD_TIP))
           + line(3, "Max loss per trade", _loss_text(risk, loss)))
    tail = ""
    if loss is not None:
        tail += (f'<div class="pset"><span>A stop hit loses</span><b><span class="neg">−{_set_usd(loss)}</span>'
                 f' + fees</b></div>')
    if example:
        tail += (f'<div class="pset"><span>{example["coin"]} · position, the smaller</span>'
                 f'<b>{_approx(example["value"])}</b></div>')
    return f'<div class="psets pcard">{out}</div>' + more + (f'<div class="psets pcard">{tail}</div>' if tail else "")


def risk_cards(*, alloc, dd, risk, account, free=None, example=None, more: str = "") -> str:
    """A DESKTOP'S RISK ON THE PAGE'S WIDTH (framing 61, N2): three cards — the trading capital beside the account's
    value and the free margin, « Available to trade » as Portfolio says it, said in amber when the capital is above the account; the max
    drawdown, the targeted daily move of a position, never a limit of the account; the max loss per trade, what a stop
    hit loses — then the size of a trade, the BTC example: the smaller of what each allows."""
    from openinterests.account import profile
    target = profile.daily_target(alloc, dd) if alloc is not None and dd is not None else None
    loss = _loss_of(risk, alloc)

    def card(q, label, big, rows, tip=""):
        lines = "".join(f'<div class="prow"><span class="pk{" amb" if amb else ""}">{k}</span>'
                        f'<span class="pv{" amb" if amb else ""}">{v}</span></div>' for k, v, amb in rows)
        return (f'<section class="pcard rkc"><div class="rkh"><span>{label}{tip}</span>'
                f'<a class="rked" href="{_edit(q)}">Edit</a></div><div class="pbig">{big}</div>{lines}</section>')
    cap_rows = [("Account value", "—" if account is None else cents(account), False),
                #: ONE NAME FOR THE ACCOUNT'S FREE MARGIN, PORTFOLIO'S AND HYPERLIQUID'S TICKET'S (scene S-A, Vincent 2026-11-19)
                ("Available to trade", "—" if free is None else cents(free), False)]
    if alloc is not None and account is not None and alloc > account:
        cap_rows.append(("Above the account value", f"+{cents(alloc - account)}", True))
    ex = example
    dd_rows = ([(f'{ex["coin"]}, {_pct1(ex["vol"])} daily range', f'up to {_approx(ex["by_day"])}', False)]
               if ex and ex["by_day"] is not None else [])
    loss_rows = ([("A stop hit loses", f'<span class="neg">−{_set_usd(loss)}</span> + fees', False)] if loss is not None
                 else [])
    if ex:
        loss_rows.append((f'{ex["coin"]}, stop {_pct1(ex["vol"])} away', f'up to {_approx(ex["by_loss"])}', False))
    dd_big = ("—" if dd is None else f'{_pct(dd)}<small> · {_set_usd(target)} daily move</small>' if target is not None
              else _pct(dd))
    loss_big = (f'{_pct(risk["value"])}<small> · {_set_usd(loss)}</small>' if risk and risk["mode"] == "pct" and loss
                is not None else _loss_text(risk, loss))
    out = ('<div class="rkgrid">' + card(1, "Trading capital", "—" if alloc is None else _set_usd(alloc), cap_rows)
           + card(2, "Max drawdown", dd_big, dd_rows, tip=ui.info(DD_TIP))
           + card(3, "Max loss per trade", loss_big, loss_rows) + more + '</div>')
    if ex:
        rows = [("From the max loss per trade", ex["by_loss"])]
        if ex["by_day"] is not None:
            rows.append(("From the daily move", ex["by_day"]))
        #: THE CAPITAL BOUNDS IT TOO (`sizing.size_at`): said only when it is the smaller
        if ex["capital"] is not None and ex["capital"] < min(x for _k, x in rows):
            rows.append(("From the trading capital", ex["capital"]))
        words = {1: "its size", 2: "the smaller of the two"}.get(len(rows), "the smallest")
        out += (f'<section class="pcard rksz"><h5>Size of a trade · {ex["coin"]} example</h5>'
                + "".join(f'<div class="prow"><span class="pk">{k}</span><span class="pv">{_approx(v)}</span></div>'
                          for k, v in rows)
                + f'<div class="prow tot"><span class="pk">Position · {words}</span><span class="pv">'
                  f'{_approx(ex["value"])}</span></div></section>')
    return out


def risk_page(*, alloc, dd, risk, account, free=None, example=None, limits: "dict | None" = None,
              style: "str | None" = None) -> str:
    """Portfolio › Risk (framing 61, N2): a desktop's three cards and the size of a trade, a phone's lines; while a
    setting is missing, « Set my risk » opens the first missing question. THE TWO DAY LIMITS (`limits`, the account
    spotting follows; epic-spotting-notifications, S3): a desktop's two cards before the size of a trade, a phone's two
    cards after its settings; the quiet or held banner under the navigation bar. THE STYLE (S5, every account): on a
    desktop the third card of the second row, after the two day limits (alone on that row without them); on a phone a
    card after the day limits, before what a stop hit loses (after the settings without them)."""
    from . import limits_view, portfolio_page
    figures = dict(alloc=alloc, dd=dd, risk=risk, account=account, free=free, example=example)
    card, line = style_card(style, example), style_row(style, example)
    if limits is None:
        cards, rows = risk_cards(**figures, more=card), risk_rows(**figures, more=line)
    else:
        cards, rows = risk_cards(**figures), risk_rows(**figures)
    #: THE EDIT BUTTON'S AND THE SHEET'S CSS FOR EVERY ACCOUNT: the Style card brings them
    extra = limits_view.RISK_CSS + STYLE_CSS + STYLE_JS
    if limits is not None:
        v, cap = limits["view"], limits.get("latest")
        desk = limits_view.desk(v, cap, more=card)
        i = cards.find('<section class="pcard rksz">')
        cards = cards[:i] + desk + cards[i:] if i >= 0 else cards + desk
        phone = limits_view.phone(v, cap) + line
        k = rows.find('<div class="psets pcard">', 1)
        rows = rows[:k] + phone + rows[k:] if k > 0 else rows + phone
        extra += limits_view.JS
    body = f'<div class="rkd">{cards}</div><div class="rkp">{rows}</div>'
    missing = next((q for q, x in ((1, alloc), (2, dd), (3, risk)) if x is None), None)
    if missing:
        body += (f'<div class="psets rkset"><a class="btn go" href="{SET.lstrip("/")}/?q={missing}&amp;'
                 f'from=/portfolio/risk/">Set my risk</a></div>')
    html = ui.shell("Risk", "Portfolio", CSS + RISK_CSS + extra + portfolio_page.frame("Risk", body))
    if limits is not None:
        html = limits_view.with_banner(html, limits_view.banner(limits["view"], notifications=limits.get("notif", False)))
    return html


#: RISK AND SETTINGS' CARDS: a phone's lines in cards, a desktop's grid on the page's width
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


#: THE STYLE'S SHEET (S5): the served `.psheet` holding Notifications' segmented choice `.nseg`, « Save » on the right
#: 16 px under it, no rule and no « Turn off » (a style is always set)
STYLE_CSS = ("<style>.psheet.pstyle .nseg{margin:0}.psheet.pstyle .pfoot{border-top:0;padding-top:0}"
             ".pstyle .pgo{margin-left:auto}</style>")
#: « Edit » (a computer) or the row (a phone) opens it on the style set; a press picks, « Save » posts and reloads
STYLE_JS = r"""<script>(function(){
var W={swing:"Swing",intraday:"Intraday"},M=null;
function close(){if(M){M.remove();M=null;}}
function open(b){close();var picked=W[b.dataset.style]?b.dataset.style:"swing";
  M=document.createElement("div");M.className="psheet pstyle";M.setAttribute("role","dialog");
  M.innerHTML='<div class="scrim"></div><div class="pbox"><h3>Style</h3><div class="nseg" role="group"></div>'
   +'<div class="psay" aria-live="polite"></div><div class="pfoot"><button type="button" class="pgo">Save</button></div></div>';
  var g=M.querySelector(".nseg");Object.keys(W).forEach(function(k){var x=document.createElement("button");
    x.type="button";x.dataset.value=k;x.textContent=W[k];x.setAttribute("aria-pressed",k===picked?"true":"false");g.appendChild(x);});
  document.body.appendChild(M);
  M.addEventListener("click",function(e){var s=e.target.closest(".nseg button");
    if(s){g.querySelectorAll("button").forEach(function(x){x.setAttribute("aria-pressed",x===s?"true":"false");});return;}
    if(e.target.classList.contains("scrim"))return close();
    if(e.target.closest(".pgo")){var on=g.querySelector('[aria-pressed="true"]'),say=M.querySelector(".psay");
      fetch("/api/profile/style",{method:"POST",headers:{"Content-Type":"application/json","X-OI-Decide":"1"},
        body:JSON.stringify({value:on.dataset.value})}).then(function(r){return r.json();}).then(function(j){
        if(!j.ok){say.textContent=j.say||"Not saved";return;}
        try{sessionStorage.setItem("oiSaved","1");}catch(x){}location.reload();})
      .catch(function(){say.textContent="Not saved";});}});}
document.addEventListener("keydown",function(e){if(e.key==="Escape")close();});
document.addEventListener("click",function(e){var b=e.target.closest&&e.target.closest("[data-style]");
  if(b&&!(M&&M.contains(b))){e.preventDefault();open(b);}});
})();</script>"""


def _field(name, value, unit) -> str:
    return (f'<div class="mrfield"><input name="{name}" inputmode="decimal" autocomplete="off" value="{ui.h(value)}">'
            f'<span>{unit}</span></div>')


def _chips(name, values, picked) -> str:
    return '<div class="mrchips">' + "".join(
        f'<button type="button" data-fill="{v}" data-for="{name}"{" class=on" if v == picked else ""}>{v}%</button>'
        for v in values) + "</div>"


def set_page(*, alloc, dd, risk, account) -> str:
    """SET MY RISK (§1.5): three full screens, one figure each — the trading capital (« Account $x » fills it), the
    tolerated drawdown (10 · 20 · 30 %, its daily move per trade and its ⓘ), the max loss per trade (0.5 · 1 · 2 %, its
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
        f'<div class="mrhint"><b data-dt></b> daily move per trade{ui.info(DD_TIP)}</div>'
        f'<button type="button" class="btn go" data-save="2">Continue</button></section>'
        f'<section data-q="3" hidden><div class="mrstep">Set my risk · 3 of 3</div><div class="mrq">The most you accept '
        f'to lose on one trade?</div>{_field("loss", loss, "%")}'
        f'{_chips("loss", LOSS_CHIPS, loss)}'
        f'<div class="mrhint"><b data-ml></b> per trade<span data-share></span></div>'
        f'<button type="button" class="btn go" data-save="3">Save</button></section>')
    data = (f' data-first="{first}" data-account="{"" if not account else D(str(account))}"'
            f' data-capital="{"" if alloc is None else D(str(alloc))}"')
    from .portfolio_page import nav
    back = nav("Risk")
    return ui.shell("Set my risk", "Portfolio", f'{back}<div class="oacct"><div class="mrisk"{data}>{steps}</div></div>' + SET_JS,
                    tabs=False)


SET_JS = r"""<script>(function(){
var R=document.querySelector(".mrisk");if(!R)return;
var q=+(new URLSearchParams(location.search).get("q")||R.dataset.first)||1,acct=+R.dataset.account||0;
function show(n){q=n;R.querySelectorAll("section").forEach(function(s){s.hidden=+s.dataset.q!==n;});hint();}
function val(n){var i=R.querySelector('input[name="'+n+'"]');if(!i)return "";var v=i.value.replace(/[%\s]/g,""),p=(window.oiPlain||String)(v);
  return p===null?v:p;}
function cap(){return +val("capital")||+R.dataset.capital||0;}
function usd(x,d){return "$"+x.toLocaleString("en-US",{minimumFractionDigits:d,maximumFractionDigits:d});}
//: THE AMOUNTS EACH ANSWER GIVES (§1.5): the daily swing per trade, capital × drawdown ÷ 2.5 ÷ √365; the max loss and
//: its share of the account
function hint(){var c=cap(),dd=+val("drawdown"),l=+val("loss"),dt=R.querySelector("[data-dt]"),
  ml=R.querySelector("[data-ml]"),sh=R.querySelector("[data-share]");
  //: TO THE CENT, AS RISK SAYS IT (`_set_usd`; scene S-A rehearsal, 2026-11-19: « $0 » here, « $0.10 » on Risk)
  var t=Math.round(c*dd/100/2.5/Math.sqrt(365)*100)/100;
  if(dt)dt.textContent=c&&dd?usd(t,t%1?2:0):"—";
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
//: Risk), « from » a path of this site only — else Portfolio; its query kept as written, encoded or not (an idea's
//: `:`, a HIP-3 market's: Codex's review of 7d217c56); its path, once normalized, never two slashes — dot segments made
//: `/asset/..//host` an external `//host` (Codex's review of 45808092)
function from(){var f=new URLSearchParams(location.search).get("from")||"",u=null;try{u=new URL(f,location.origin);}catch(x){}
  return u&&/^\/(?![\/\\])/.test(f)&&!/[\s\\]/.test(f)&&u.origin===location.origin&&/^(\/[\w.:-]+)*\/?$/.test(u.pathname)
    ?u.pathname+u.search:"/portfolio/";}
var bk=document.querySelector("[data-from]");if(bk&&new URLSearchParams(location.search).get("from"))bk.href=from();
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
