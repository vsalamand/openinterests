"""A RECOMMENDATION'S TRADE PAGE, v6 (validated by Vincent on 2026-10-13, reviews 17-designer-review « Révision 6 »,
with his three retouches): the answer first, the proofs after, one skeleton for three states.

1. The decision header: the market, the side's pill, the strategy; under it the STATUS the product's rules give —
   to decide: « Not takeable · <the first blocking reason> », or nothing (Vincent, 2026-10-19), with the signal's age and the time
   left; in position: « Open · #n · open 7 h · 10× isolated »; closed: « Closed · #n · <reason> · time · held N h ».
2. The trade card, the only button: to decide Entry · Stop · Target · RR (live, once) · Risk · Size; in position
   P&L · Entry · Stop · Target (resting ✓) · Exit rule · Size, Close position; closed Net · Entry · Exit ·
   Stop · Target · Size.
3. WHY: the trigger EVENT and its candle (never read again), the chart at the signal's timeframe, the CONDITIONS
   read again (Detection, Now — red failing, amber stale; a closed trade's Detection alone).
4. CONTEXT: four measures, neutral, literal sign labels, one provenance line.

Rendered from what the caller computed outside the order path (`strategies.trade_top`): nothing here judges."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from openinterests.ideas import exit_rules as xr

from openinterests.app import ui


def _said() -> str:
    """« Testnet » or « Mainnet »: the circuit's network, as the pages and the messages say it (Mainnet readiness
    plan, M1)."""
    from openinterests.execution import network
    return network.label(network.current())


def _shown() -> "str | None":
    """« Testnet » on Testnet, None on Mainnet: Mainnet is never named (Vincent, 2026-10-19)."""
    from openinterests.execution import network
    return network.shown()


def _where() -> str:
    """Where an order goes, in a sentence: « Testnet », or « Hyperliquid » on Mainnet."""
    from openinterests.execution import network
    return network.where()


def _pre() -> str:
    """« Testnet » before a noun on Testnet, nothing on Mainnet."""
    from openinterests.execution import network
    return network.prefix()

D = Decimal
h, price_text = ui.h, ui.price_text
#: THE BLOCK'S NAME, validated by Vincent (2026-10-13)
CONDITIONS = "Conditions"
H = 3_600_000

#: THE CONDITIONS ON A PHONE (Vincent, 2026-10-15, iPhone): the label column keeps at least its longest word, each value
#: column at most a third of the block and wrapping by words — values no longer on one line squeezing the labels to a
#: word per line, written over them and pushing « Now » off the screen. Wide enough, every column as before.
CSS = """
.v6 .dh{margin:12px 16px 0}.v6 .dh .hrow{padding:0;margin:0}
.v6 .dh .st{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;margin-top:8px;font-size:var(--oi-fs-md);font-variant-numeric:tabular-nums}
.v6 .dh .st span{white-space:nowrap;color:var(--oi-sub)}.v6 .dh .st i{font-style:normal;color:var(--oi-check)}.v6 .dh .st span.sg{white-space:normal;color:inherit}.v6 .dh .st span.sg>i{margin-left:8px}
.v6 .dh .st b{font-weight:600;color:var(--oi-text)}.v6 .dh .st b.no{color:var(--oi-sub)}.v6 .dh .st b.ok{color:var(--oi-up)}
.v6 .tb{margin:10px 16px 0;padding:14px 16px;border-radius:16px;background:var(--oi-panel);border:1px solid var(--oi-line2)}
.v6 .tb .hr{display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-bottom:1px solid var(--oi-line);font-size:var(--oi-fs-md)}
.v6 .tb .hr>span{color:var(--oi-sub);white-space:nowrap}
.v6 .tb .hr b{font-weight:500;color:var(--oi-text);font-variant-numeric:tabular-nums;text-align:right}
.v6 .tb .hr b em{font-style:normal;color:var(--oi-sub);font-weight:400}
.v6 .tb .hr b.pos{color:var(--oi-up)}.v6 .tb .hr b.neg{color:var(--oi-down)}
.v6 .tb .hr .amb{font-style:normal;color:var(--oi-amber)}.v6 .tb .hr em .neg{color:var(--oi-down)}
.v6 .tb .bact{margin-top:12px}
.v6 .tb .bact .decide .go:disabled{background:var(--oi-line);border-color:var(--oi-line2);color:var(--oi-dim);opacity:1}
.v6 .tb .bact{display:flex;flex-direction:column}.v6 .tb .bact .ost{order:2;margin-top:8px;text-align:center;font-size:var(--oi-fs-sm);line-height:1.35}
.v6 .tb .bact .ost b{font-weight:500;color:var(--oi-sub)}.v6 .tb .bact .ost b.ok{color:var(--oi-up)}
.v6 .tb .bact .ost b.oi-sk{min-width:12em;height:1em}.v6 .tb .bact .ost b:empty:not(.oi-sk){display:none}
.v6 .ev{margin:10px 16px 0;padding:12px 14px;border-radius:12px;background:var(--oi-panel);border:1px solid var(--oi-chip)}
.v6 .ev .what{font-size:var(--oi-fs-lg);font-weight:600}
.v6 .ev .vals{font-size:var(--oi-fs-sm);color:var(--oi-soft);font-variant-numeric:tabular-nums;margin-top:2px}.v6 .ev .vals i{font-style:normal;color:var(--oi-dim)}
.v6 .ev.two{display:grid;grid-template-columns:auto 1fr;gap:0 14px;padding:4px 14px}
.v6 .ev.two .what{font-size:var(--oi-fs-md);padding:8px 0;white-space:nowrap}.v6 .ev.two .vals{margin:0;padding:8px 0;font-size:var(--oi-fs-md)}
.v6 .ev.two .vals i{display:block;margin-top:2px;font-size:var(--oi-fs-sm)}
.v6 .ev.two>:nth-child(n+3){border-top:1px solid var(--oi-line)}
.v6 .sec{margin:16px 16px 0;font-size:var(--oi-fs-sm);font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--oi-sub)}
.v6 .chartcard{margin:10px 16px 0}.v6 .chartbox{height:240px}
.v6 .cvdbox{height:90px;margin-top:4px}
.v6 .cond{margin:10px 16px 0;border-radius:12px;background:var(--oi-panel);border:1px solid var(--oi-chip)}
.v6 .cond .rows{display:grid;grid-template-columns:minmax(min-content,1fr) fit-content(34%) fit-content(34%);gap:0 14px;padding:10px 14px 6px;font-size:var(--oi-fs-md);align-items:baseline}
.v6 .cond.two .rows{grid-template-columns:minmax(min-content,1fr) fit-content(50%)}
.v6 .cond .ch{font-size:var(--oi-fs-xs);letter-spacing:.08em;text-transform:uppercase;color:var(--oi-sub);padding-bottom:6px;font-weight:600}
.v6 .cond .ch.r{text-align:right;color:var(--oi-dim);font-weight:500}
.v6 .cond .rows>.ch:first-child{min-width:8em}
.v6 .cond .lb{color:var(--oi-soft);padding:6px 0;border-top:1px solid var(--oi-line);text-wrap:balance}
.v6 .cond .v{padding:6px 0;border-top:1px solid var(--oi-line);text-align:right;font-variant-numeric:tabular-nums;color:var(--oi-sub)}
.v6 .cond .v.now{color:var(--oi-text)}.v6 .cond .v.now.fail{color:var(--oi-down)}.v6 .cond .v.now.stale{color:var(--oi-amber)}
.v6 .cond .v.now.unknown{color:var(--oi-check)}
.v6 .cond .v .pos{color:var(--oi-up)}.v6 .cond .v .neg{color:var(--oi-down)}
.v6 .cond .v .sep{font-style:normal}
.v6 .ctx{margin:10px 16px 0;padding:10px 14px 8px;border-radius:12px;background:var(--oi-panel);border:1px solid var(--oi-chip)}
.v6 .ctx .row4{display:grid;grid-template-columns:1fr 1fr;gap:8px 12px}.v6 .ctx .row4 div{min-width:0}
.v6 .ctx .row4>div>span{display:block;font-size:var(--oi-fs-xs);color:var(--oi-sub)}
.v6 .ctx .row4 b{display:block;font-size:var(--oi-fs-md);font-weight:600;color:var(--oi-text);font-variant-numeric:tabular-nums}
.v6 .ctx .row4 b.abs{color:var(--oi-check);font-weight:400}.v6 .ctx .row4 b.oi-sk{display:block;width:6em;height:1.25em;margin-top:2px}
.v6 .dh .st b.oi-sk{min-width:8em;height:1em}.v6 .tb .hr b.oi-sk{min-width:5em;height:1em}
.v6 .ctx .row4 b em{font-style:normal;font-weight:400;font-size:var(--oi-fs-xs);color:var(--oi-sub);margin-left:6px}
.v6 .ctx .row4 b.pos,.v6 .ctx .row4 b .pos{color:var(--oi-up)}.v6 .ctx .row4 b.neg,.v6 .ctx .row4 b .neg{color:var(--oi-down)}.v6 .ctx .row4 b.stale{color:var(--oi-amber)}
.v6 .ctx .foot{margin-top:8px;padding-top:6px;border-top:1px solid var(--oi-line);font-size:var(--oi-fs-xs);color:var(--oi-dim)}
/* THE ENTRY CHOSEN AT THE TRADE (Builder cadrage 42; Vincent, 2026-11-01): Market buy · Limit buy, the page's most visible
   decision, the choice in green; on a limit, the Entry row's value a select whose menu lists each limit, its RR, its price */
.v6 .tb .side{display:flex;gap:6px;margin:0 0 10px}
.v6 .tb .side button{flex:1;min-height:38px;border-radius:10px;background:transparent;border:1px solid var(--oi-line2);color:var(--oi-sub);font:500 var(--oi-fs-md) var(--oi-font);cursor:pointer}
.v6 .tb .side button[aria-pressed=true]{background:rgba(61,214,140,.14);border-color:var(--oi-up);color:var(--oi-up);font-weight:600}
.v6 .tb .side[hidden]{display:none}
.v6 .tb .ef .eb{white-space:nowrap;display:inline-flex;align-items:center;gap:10px;min-height:34px;padding:0 12px;border-radius:10px;cursor:pointer;background:var(--oi-chip);border:1px solid var(--oi-field);color:var(--oi-text);font:600 var(--oi-fs-md) var(--oi-font)}
.v6 .tb .ef .eb i{font-style:normal;color:var(--oi-soft);font-size:var(--oi-fs-md)}
.v6 .tb .em{margin:0 0 8px;padding:6px;border-radius:12px;background:var(--oi-raise);border:1px solid var(--oi-line2);box-shadow:0 12px 32px rgba(0,0,0,.5)}
.v6 .tb .em[hidden]{display:none}
.v6 .tb .em .o{display:flex;align-items:baseline;gap:10px;padding:9px 10px;border-radius:8px;color:var(--oi-text);font-size:var(--oi-fs-md);cursor:pointer}
.v6 .tb .em .o em{margin-left:auto;font-style:normal;color:var(--oi-sub);font-size:var(--oi-fs-sm);font-variant-numeric:tabular-nums}
.v6 .tb .em .o b{min-width:76px;text-align:right;font-weight:500;font-variant-numeric:tabular-nums}
.v6 .tb .em .o.off{color:var(--oi-dim);cursor:default}.v6 .tb .em .o.off b{margin-left:auto;color:var(--oi-dim)}
.v6 .tb .em .o.on{background:rgba(61,214,140,.14);box-shadow:inset 0 0 0 1px var(--oi-up)}.v6 .tb .em .o.on span,.v6 .tb .em .o.on b{color:var(--oi-up)}
.v6 .tb .em .o small{display:block;font-size:var(--oi-fs-xs);color:var(--oi-dim)}
.v6 .tb .hr.ends{justify-content:flex-start;gap:6px;border:0;padding:10px 0 2px;font-size:var(--oi-fs-sm)}
.v6 .tb .hr.ends b{color:var(--oi-soft);text-align:left}
/* THE LAST BLOCK CLEAR OF THE PHONE'S BARS (Vincent, 2026-10-16): the tab bar's height and the home indicator's inset */
.v6{padding-bottom:calc(76px + env(safe-area-inset-bottom))}
@media(max-width:480px){.v6 .cond .rows{font-size:var(--oi-fs-sm);gap:0 10px}}
@media(min-width:900px){.v6 .dgrid{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(0,1fr);gap:16px;align-items:start}
 .v6 .dh,.v6 .tb,.v6 .ev,.v6 .cond,.v6 .ctx,.v6 .sec,.v6 .chartcard{margin-left:0;margin-right:0}
 .v6 .chartbox{height:380px}.v6 .cvdbox{height:120px}.v6 .ctx .row4{grid-template-columns:repeat(4,1fr)}
 .v6 .dside .ctx .row4{grid-template-columns:1fr 1fr}.v6{padding-bottom:40px}}
"""


def _q(x, places="0.01") -> Decimal:
    return D(str(x)).quantize(D(places), rounding=ROUND_HALF_UP)


def pct(x) -> str:
    """« −2.6 % », « +27.2 % »."""
    return ui.signed_pct(x)


def when(ms_: int) -> str:
    return datetime.fromtimestamp(ms_ / 1000, timezone.utc).astimezone(ui.PARIS).strftime("%-d %b %H:%M")


def hours(ms_: int) -> str:
    """« 2 h », « 46 h », « 35 min »."""
    m = max(0, int(ms_)) // 60_000
    return f"{m // 60} h" if m >= 60 else f"{m} min"


def _row(k, v, em="", cls="", attrs="") -> str:
    return (f'<div class="hr"><span>{h(k)}</span><b class="{cls}"{attrs}>{v}'
            + (f" <em>{em}</em>" if em else "") + "</b></div>")


def header(f, status: str) -> str:
    """The decision header: back, the logo, the market and the side's pill, the strategy; the status line."""
    from openinterests.app.market_page import BACK, market_name
    coin = f["instrument"]
    dex = f'<span class="dex">{h(coin.split(":")[0])}</span>' if ":" in coin else ""
    return (f'<a class="backbtn" href="{ui.MARKETS}" aria-label="Back">{BACK}</a><div class="dh"><div class="hrow">'
            f'{ui.logo(coin)}<div class="mid"><div class="name">{h(market_name(coin))}{dex}{ui.side_pill(f)}</div>'
            f'<div class="sub">{h(ui.strategy_name(f))}</div></div></div><div class="st">{status}</div></div>')


def _sep(*parts) -> str:
    """The status line's parts, each but the last holding the « · » after it (grouped validation, 2026-10-15: at
    400 px the second line opened on a lone « · »): a line never starts on a separator."""
    kept = [p for p in parts if p]
    return "".join(f'<span class="sg">{p}<i>·</i></span>' for p in kept[:-1]) + (kept[-1] if kept else "")


def ms_of(iso: str) -> int:
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000)


def until_text(until: int, now_ms: int) -> str:
    """« 06:00 » on the day it is read, « 7 Oct 06:00 » otherwise, in Paris."""
    at, day = (datetime.fromtimestamp(x / 1000, timezone.utc).astimezone(ui.PARIS) for x in (until, now_ms))
    return at.strftime("%H:%M") if at.date() == day.date() else at.strftime("%-d %b %H:%M")


def decide_status(f, *, own: "str | None", now_ms: int) -> str:
    """The header's timing: « signal 2 h ago · 46 h left ». WHETHER IT CAN BE TAKEN IS SAID AT ITS BUTTON
    (Vincent, 2026-10-16), never in the header (`decide_reason`). A VERSION ON ITS UNITS' CLOSES (designer review,
    2026-10-18): the recommendation's validity alone, « valid until 06:00 · 5 h left » — the entry's age is said on
    its own line in Why (`event`), never mistaken for the time left."""
    close = (f.get("rec_signal") or {}).get("close_ms")
    until = int(datetime.fromisoformat(f["signal_expires_at"].replace("Z", "+00:00")).timestamp() * 1000)
    from openinterests.app.pages import wait_state_words
    decided = wait_state_words(f)
    if f.get("no_end") and (f.get("wait") or {}).get("watch_only"):
        #: WATCHING (maquette w1): « Watching · Waiting for the 1H close above … », no duration
        return _sep("<b>Watching</b>", f"<span>{h(wait_trigger(f))}</span>")
    if f.get("no_end"):
        #: NO DURATION (Builder cadrage 42, § 2; maquette j2): no « valid until », no « left » — its state alone
        return _sep(f'<b class="ok">{h(decided)}</b>', "") if decided else ""
    if decided:
        #: DECIDED, OR AN ORDER SENT OR ON THE BOOK (the four journeys' review, 2026-10-29): the desk's own words and its
        #: deadline, before the desk answers
        return _sep(f'<b class="ok">{h(decided)}</b>', f"<span>until {h(until_text(until, now_ms))}</span>")
    if f.get("wait"):
        #: A WAIT NOT DECIDED (M3, lot P4): « Watching », Markets' word — never « Waiting », said once it is authorised
        return _sep('<b>Watching</b>', f"<span>until {h(until_text(until, now_ms))}</span>")
    if (f.get("rec_signal") or {}).get("configuration"):
        return _sep(f"<span>valid until {h(until_text(until, now_ms))}</span>", f"<span>{hours(until - now_ms)} left</span>")
    return _sep(f"<span>signal {hours(now_ms - close)} ago</span>" if close else "",
                f"<span>{hours(until - now_ms)} left</span>")


def decide_reason(own: "str | None") -> str:
    """« Not takeable · <reason> » under Approve trade (Vincent, 2026-10-16: at the button it disables): the page's own
    reason (not listed on Testnet, stale data) now, the desk's when it answers (`web.DECIDE_JS`)."""
    text = f"Not takeable · {own}" if own else ""
    #: WITHOUT ITS OWN REASON, THE LINE WAITS FOR THE DESK AS A SKELETON (2026-10-14)
    wait = "" if own else ' oi-sk" aria-busy="true'
    return f'<div class="ost"><b id="oistatus" class="no{wait}" data-block="{h(own or "")}">{h(text)}</b></div>'


def sec(title: str) -> str:
    """A BLOCK'S TITLE, OUTSIDE IT AND ALIGNED WITH IT (Vincent, 2026-10-16): Why, Trade, Positioning, Conditions."""
    return f'<div class="sec">{h(title)}</div>'


def unit_words(tf) -> str:
    return xr.UNIT_WORDS.get(tf, tf)


def level_tail(order: dict) -> str:
    """THE KEY LEVEL A LIMIT IS ON (the automatic key level, 2026-10-27), named after its price — « $182.40 · limit
    · Weekly high of 20 Oct »: the level shown is the level confirmed and sent; « » for any other limit."""
    level = (order or {}).get("level") or {}
    return f" · {level['words']}" if level.get("words") else ""


def limit_text(order: dict, price) -> str:
    """A LIMIT'S ENTRY IN WORDS: one chosen at the trade says its type first and its condition (Vincent, 2026-11-01: « est-ce
    que c'est un limit order ? ») — « Limit · $3.3220 · Fib 50 % »; a strategy's own, as validated — « $182.40 · limit ·
    Weekly high of 20 Oct »."""
    if order.get("chosen"):
        return f"Limit · {price_text(D(str(price)))} · {order['level']['words']}"
    return f"{price_text(D(str(price)))} · limit{level_tail(order)}"


def entry_control(f, entry: str) -> str:
    """THE ORDER'S TYPE, THE PAGE'S MOST VISIBLE DECISION (Vincent, 2026-11-01: « on doit comprendre en 2 s : Market buy ou
    Limit buy ; si Limit buy, je peux choisir une option d'entry »): two buttons on top of the Trade block; on a limit, the
    Entry row's value is a select whose menu lists each limit with its RR and price (`web.ENTRY_JS` draws them from the
    desk's answer). No text under the price. Once approved, the entry is the one confirmed: the buttons leave."""
    verb = "sell" if ui.is_short(f) else "buy"
    lim = (f.get("entry_choice") or "Market") != "Market"
    side = "".join(f'<button type="button" data-side="{k}" aria-pressed="{"true" if on else "false"}">{h(t)}</button>'
                   for k, t, on in (("market", f"Market {verb}", not lim), ("limit", f"Limit {verb}", lim)))
    return (f'<div class="side" data-entry-side>{side}</div>'
            '<div class="hr ef"><span>Entry</span><b>'
            '<button type="button" class="eb" data-entry-pick aria-expanded="false" hidden><span></span><i>⌄</i></button>'
            f'<span data-q="entry">{h(entry)}</span></b></div><div class="em" role="listbox" data-entry-menu hidden></div>')


def wait_entry(f, limit) -> str:
    """A WAIT'S ENTRY, ITS PRICE AND ITS WAY (M3, lot P4): B « ≤ $11.41 », its cap; C « $11.30 · limit », its exact
    price. What allows the sending is its own row, Trigger (`wait_trigger`; review of cf158885, 2026-10-21)."""
    w, short = f["wait"], ui.is_short(f)
    if w.get("order"):
        return f"{price_text(D(str(w['order']['price'])))} · limit"
    return f"{'≥' if short else '≤'} {price_text(D(str(limit)))}"


def trigger_words(w: dict, fmt) -> str:
    """A WAIT'S CONDITION IN WORDS (reviews of 86252c6a): a trigger on B by its threshold — « 1H close > $12.000 », B
    staying the chart's mark of the structure —; a fixed level by its name and its price — « 1H close > Weekly high of
    21 Sep · $3.5000 »; a mobile one by its rule alone — « 1H close > 6-candle high »: it moves, it is no fixed
    threshold (the cap is the figure fixed at Confirm). `fmt` writes a price, the page's or Telegram's."""
    words = w.get("words") or "its trigger"
    if not w.get("sealed") or not w.get("level"):
        return words
    level = fmt(D(str(w["level"])))
    return f"{words.rsplit(' ', 1)[0]} {level}" if w.get("kind") == "b" else f"{words} · {level}"


def wait_trigger(f) -> str:
    """A WAIT'S TRIGGER, ITS OWN ROW BEFORE ENTRY (review of cf158885, 2026-10-21): the condition that allows the
    sending, its level and, when it counts, its origin — « 1H close > Weekly high of 21 Sep · $3.5000 »; « » once
    triggered or cancelled: Why says its fact."""
    w = f.get("wait") or {}
    if not w or w.get("triggered_ms") or w.get("revoked"):
        return ""
    return trigger_words(w, price_text)


def target_words(f) -> "str | None":
    """B'S TARGET AS ITS RULE (M3): « 2R from the fill » — its price is known at the fill only."""
    if f.get("wait") and not f["wait"].get("order"):
        return f"{str(f['target'].get('kind', '')).replace(' ', '')} from the fill"
    return None


def decide_card(f, n, *, base, price=None, funding=None, net: str = "main", own: "str | None" = None) -> str:
    """Entry · Stop · Target · RR (live, once) · Risk · Size, and the only button; given `funding`
    (`order_funding.view`), the funding a day before the order, its value alone (swing product mandate, lot 4).
    `net`: the network the page reads its price on (`market._price_now`) — the RR follows that one's stream."""
    from openinterests.app import web
    coin, basis, stop, target = f["instrument"], D(str(n["basis"])), D(str(n["stop"])), D(f["target"]["price"])
    short = ui.is_short(f)
    #: THE RR AT THE PRICE SHOWN, live (`ui.LIVE_JS`); « — » once the price has crossed the stop
    rr = ui.rr_now(f, price if price is not None else basis)
    #: ONE PRICE PER PAGE (grouped validation, 2026-10-15: PAXG #7 sized its order on Testnet's 4,147.9 and read its
    #: RR 44.3 on Mainnet's stream): the RR streams the network the figures were read on
    data = (f' data-net="{h(net)}" data-coin="{h(coin)}" data-kind="plan" data-side="{"short" if short else "long"}"'
            f' data-stop="{h(f["initial_stop"])}" data-target="{h(f["target"]["price"])}"')
    #: WHITE BOLD VALUES ONLY (Vincent, 2026-10-14: « ne garde que les infos en blanc gras, supprime tout ce qui est
    #: grisé »); the leverage on its own row, the quote's, « — » until the desk answers
    #: THE ENTRY IS THE LIMIT BEFORE THE FILL (Vincent, 2026-10-15: kPEPE's page read « ≤ $0.003925 », its price now,
    #: its limit being 0.004059): the plan's, then the quote's while one is in progress — ALL ITS FIGURES TOGETHER
    #: (`quote_figures`, written by `web.DECIDE_JS` in the rows marked `data-q`)
    wait, rule = f.get("wait"), target_words(f)
    entry = (wait_entry(f, n["limit"]) if wait
             #: A (M3, lot P4): its exact price, a limit — the moment is Confirm's, said by its button
             else limit_text(f["limit_order"], f["limit_order"]["price"]) if f.get("limit_order")
             else f"{'≥' if short else '≤'} {price_text(D(str(n['limit'])))}")
    #: THE ENTRY CHOSEN AT THE TRADE (Builder cadrage 42): Market buy · Limit buy and the limit's select; its figures
    #: are the desk's for the entry chosen — the RR at that entry, never streamed at the price now
    chooser = f.get("entry_options") is not None
    #: A PREPARED ENTRY'S ROW OPENS ITS SHEET (M3, lot P4; Vincent's simplification, 2026-10-19): a chevron, as the
    #: Builder's rows — its price set within the plan before Approve
    head = (entry_control(f, entry) if chooser else
            f'<div class="hr"><span>Entry</span><b class=""><span data-q="entry">{h(entry)}</span> <em>›</em></b></div>'
            if wait or f.get("limit_order") else _row("Entry", h(entry), attrs=' data-q="entry"'))
    fixed = wait or f.get("limit_order") or chooser
    #: THE TRIGGER BEFORE ENTRY, while it is awaited (review of cf158885): what allows the sending, then the price
    trig = wait_trigger(f) if wait else ""
    head = (_row("Trigger", h(trig), attrs=' data-q="trigger"') if trig else "") + head
    rows = (head
            + _row("Stop", h(price_text(stop)), attrs=' data-q="stop"')
            #: a prepared entry's Target is said « at the fill » after Confirm (M3, lot P4): only its row is written to
            + _row("Target", h(rule or price_text(target)), attrs=' data-q="target"' if fixed else "")
            #: THE RULE AFTER THE FILL, before Approve (lot 6b, §0bis.8): approving the trade approves it — a row only
            #: when a rule is added to the stop and the Target (revision 2): a hold's card is today's
            + (_row("Exit rule", h(rule_said(f.get("exit_rule")))) if xr.kind(f.get("exit_rule")) != xr.HOLD else "")
            #: A WAIT'S RR: C's at its limit, fixed — not the price now's; B's is its Target's rule
            + ("" if rule else _row("RR", h(ui.rr_now(f, basis) or "—"), attrs=' data-q="rr"')
               if fixed else
               _row("RR", h(rr) if rr is not None else "—", attrs=" data-fig data-bare")))
    #: THE BOOK AFTER THIS TRADE (swing trader experience mandate, D1): one line, signed, read with the quote — under
    #: this trade's own risk
    after = _row("At the stops after", "", cls="oi-sk", attrs=' aria-busy="true" data-q="after"')
    if n["qty"] is None:
        rows += _row("Risk", "—") + after + _row("Size", f"— · {h(f.get('risk_unset') or 'unavailable')}")
    else:
        risk = n["qty"] * abs(basis - stop)
        #: B'S CAPS (M3): its risk at most, its size at most — what is sent is read at the trigger, within them
        cap = bool(rule)
        rows += (_row("Risk", f"${_q(risk):,}" + (" at most" if cap else ""), attrs=' data-q="risk"') + after
                 + _row("Max size" if cap else "Size",
                        f"{h(format(n['qty'].normalize(), 'f'))} {h(ui.short(coin))} · ${_q(n['qty'] * basis, '1'):,}",
                        attrs=' data-q="size"'))
    rows += _row("Leverage", "", cls="oi-sk", attrs=' aria-busy="true" data-lev')
    if chooser:
        #: « CANCELLED IF » UNDER THE PLAN (Builder cadrage 42, § 1): a limit's ends, written by the desk; none at Market
        rows += '<div class="hr ends" style="display:none"><span>Cancelled if</span><b data-q="ends"></b></div>'
    if fixed:
        #: A PREPARED ENTRY'S ORDER (M3, lot P4): a row only once it is authorised — Prepared, resting, partly filled,
        #: cancelled —, written by the desk (`web_decide.Desk._prepared_view`)
        rows += '<div class="hr" style="display:none"><span>Order</span><b data-q="order"></b></div>'

    if funding:
        rows += _row("Funding", h(funding))
    if (f.get("wait") or {}).get("watch_only"):
        #: WATCHING (Builder cadrage 42, § 1; maquette w1): what it waits for, alone — its plan is the trade's, proposed
        #: at the Confirmation's close; Dismiss under it
        rows = _row("Confirmation", h(wait_trigger(f)), attrs=' data-q="trigger"')
    #: THE REASON BEFORE THE PANEL IN THE PAGE — the panel's script finds it when it runs —, SHOWN UNDER THE BUTTON
    return (f'{sec("Trade")}<div class="tb"{data}>{rows}<div class="bact">{decide_reason(own)}{web.decision_panel(f)}'
            "</div></div>")


def quote_figures(f, q) -> dict:
    """ONE QUOTE'S FIGURES FOR THE TRADE CARD, TOGETHER (Vincent, 2026-10-15: PAXG's card read Entry 4,139.6 from the
    quote beside a risk of $1.74 from the price now — 0.12 × (4,162.4 − 4,139.6) is $2.74): its limit, the stop it
    was computed on, its risk at that limit and its size and value — in the card's own words (`decide_card`)."""
    lim, qty = D(str(q["limit_px"])), D(str(q["qty"]))
    stop = D(str(q.get("stop") or f["initial_stop"]))
    cap = bool(target_words(f))
    return {**({"trigger": wait_trigger(f)} if f.get("wait") else {}),
            "entry": wait_entry(f, lim) if f.get("wait") else limit_text(f["limit_order"], lim)
            if f.get("limit_order")
            else f"{'≥' if ui.is_short(f) else '≤'} {price_text(lim)}",
            "stop": price_text(stop), "risk": f"${_q(qty * abs(lim - stop)):,}" + (" at most" if cap else ""),
            "size": f"{format(qty.normalize(), 'f')} {ui.short(f['instrument'])} · ${_q(qty * lim, '1'):,}"}


def event(sig: "dict | None", now_ms: "int | None" = None) -> str:
    """The trigger EVENT and its candle — never read again."""
    if not sig:
        return ""
    #: A VERSION ON ITS UNITS' CLOSES: its Setup and its Entry, the two lines of one block, each with its date
    #: (timeframe mandate §2; designer review, 2026-10-18) — the entry's with its age, « triggered 6 Oct 00:00 ·
    #: 5 min ago », the header saying the recommendation's validity alone
    if sig.get("events"):
        age = (f" · {hours(now_ms - sig['entry_ms'])} ago" if now_ms is not None and sig.get("entry_ms") else "")
        return ('<div class="ev two">' + "".join(
            f'<div class="what">{h(w)}</div><div class="vals">{h(v)}<i>{h(t)}{h(age) if k else ""}</i></div>'
            for k, (w, v, t) in enumerate(sig["events"])) + "</div>")
    tail = " · ".join(x for x in (sig.get("timeframe"), sig.get("when")) if x)
    return (f'<div class="ev"><div class="what">{h(sig["words"])}</div>'
            f'<div class="vals">{h(sig["values"])}<i> · {h(tail)}</i></div></div>')


def parts(v) -> str:
    """A Conditions value: its text, or its parts each coloured (`[(text, "pos" | "neg" | "")]`) — the strength's gap
    to BTC or to ETH, one row each (2026-10-14)."""
    if isinstance(v, (list, tuple)):
        return '<i class="sep"> · </i>'.join(f'<span class="gp {h(c)}">{h(t)}</span>' for t, c in v)
    return h(v)


def conditions(check: "dict | None", *, closed: bool = False) -> str:
    """CONDITIONS: one line per rule read again, Detection and Now (a closed trade's: Detection alone)."""
    if not check or not check.get("rows"):
        return ""
    at = check.get("at_ms")
    #: THE BLOCK'S TITLE OUTSIDE IT, as every block's (Vincent, 2026-10-16); its columns' heads stay inside
    head = ('<span class="ch"></span><span class="ch r">Detection</span>'
            + ("" if closed else f'<span class="ch r">Now · {h(ui.paris(at)) if at else "—"}</span>'))
    #: A VERSION WITH ROLES (lot 6a): « Context », then « Abstains when », each over its rows — styled in place, so a
    #: version without roles renders byte for byte as before
    rows, seen = "", None
    for x in check["rows"]:
        if check.get("grouped") and x["group"] and x["group"] != seen:
            seen = x["group"]
            rows += f'<span class="ch" style="grid-column:1/-1;padding-top:10px;color:var(--oi-dim)">{h(seen)}</span>'
        rows += (f'<span class="lb">{h(x["label"])} · {h(x["rule"])}</span><span class="v">{parts(x["detection"])}</span>'
                 + ("" if closed else f'<span class="v now {h(x["state"])}">{parts(x["now"])}</span>'))
    return f'{sec(CONDITIONS)}<div class="cond{" two" if closed else ""}"><div class="rows">{head}{rows}</div></div>'


def wait_event(sig, wait) -> str:
    """A WAIT'S WHY (M3, lot P4): its configuration's Setup line, then what ends it, « Invalid if » — the condition
    is Entry's while it is awaited (independent review of 29cfa67c, 2026-10-21), Why's once realised or cancelled."""
    setup = [e for e in (sig or {}).get("events") or ()][:1]
    said = trigger_words(wait, price_text)
    if wait.get("triggered_ms"):
        #: REALISED (independent review, 2026-10-20): the event and its close, what ended the wait gone with it
        return ('<div class="ev two">' + "".join(
            f'<div class="what">{h(w)}</div><div class="vals">{h(v)}' + (f"<i>{h(t)}</i>" if t else "") + "</div>"
            for w, v, t in [(w, v, t) for w, v, t in setup]
            + [("Triggered", said, ui.paris(int(wait["triggered_ms"])))]) + "</div>")
    if wait.get("revoked"):
        #: CANCELLED BEFORE ITS TRIGGER: the condition it had, nothing awaited, nothing to invalidate
        return ('<div class="ev two">' + "".join(
            f'<div class="what">{h(w)}</div><div class="vals">{h(v)}' + (f"<i>{h(t)}</i>" if t else "") + "</div>"
            for w, v, t in [(w, v, t) for w, v, t in setup] + [("Condition", said, "")]) + "</div>")
    lines = [(w, v, t) for w, v, t in setup]
    if wait.get("invalid"):
        lines.append(("Invalid if", wait["invalid"], ""))
    return ('<div class="ev two">' + "".join(f'<div class="what">{h(w)}</div><div class="vals">{h(v)}'
                                            + (f"<i>{h(t)}</i>" if t else "") + "</div>" for w, v, t in lines)
            + "</div>")


def why(sig, chart: str, check=None, *, closed: bool = False, now_ms: "int | None" = None, wait=None) -> str:
    """WHY: its title, the event, the chart, then — when given — the conditions."""
    head = wait_event(sig, wait) if wait else event(sig, now_ms)
    return f'{sec("Why")}{head}{chart}{conditions(check, closed=closed)}'


#: THE CVD'S REAL COVERAGE (Vincent, 2026-10-14, 2026-10-15): the footer names the venues the value sums
#: (`spot.live.source_name`) — « Binance spot + Coinbase » only when both windows are complete
CVD_SOURCE = "Binance spot"


def cvd_param(top) -> "dict | None":
    """THE PANE'S DATA (`chart.CVD_JS`): Binance spot's pair, read by the browser, and Coinbase's flows per closed
    1h and 4h candle from the spot cache; no pane without a Binance spot pair, as before."""
    return {"symbol": top["cvd_pair"], "coinbase": top.get("cvd_flows")} if top.get("cvd_pair") else None


def share_of_volume(delta, volume) -> "str | None":
    """The CVD's share of the window's quote volume, a whole signed percentage: « −8 % »; None without a volume."""
    v = D(str(volume or 0))
    if v <= 0:
        return None
    x = (D(str(delta)) / v * 100).quantize(D(1), rounding=ROUND_HALF_UP)
    return f"{'+' if x > 0 else '−' if x < 0 else ''}{abs(x)}%"


def tone(x) -> str:
    """« pos » above zero, « neg » under it, « » at zero or unknown."""
    return "" if x is None or D(str(x)) == 0 else "pos" if D(str(x)) > 0 else "neg"


def signed_whole(x) -> str:
    """« −14 », « 11 »: a whole number, the typographic minus."""
    v = D(str(x)).quantize(D(1), rounding=ROUND_HALF_UP)
    return f"{'−' if v < 0 else ''}{abs(v)}"


def context(spot: "dict | None", perps: "dict | None", *, venues: str, at_ms: "int | None", now_ms: int,
            cvd_source: "str | None" = CVD_SOURCE, short: "bool | None" = None, cvd_pair: "str | None" = None,
            books=None) -> str:
    """POSITIONING: four measures, their labels saying what their sign measures, one provenance line. THE COLOUR
    DESCRIBES THE DATUM, never the strategy's quality (Vincent, 2026-10-14): the CVD and the book's imbalance green above
    zero, red under it; the OI's 24h change so, its amount neutral; the funding by its sign, green positive, red
    negative (Vincent, 2026-10-14: « négatif = rouge, positif = vert »); amber when stale; zero or unknown neutral."""
    from openinterests.app.market_page import money_short, money_signed, pct_signed
    fresh = 15 * 60_000

    def cell(name, value, stale=False, why="", cls="", raw=False):
        if value is None:
            return f'<div><span>{h(name)}</span><b class="abs">— {h(why)}</b></div>'
        return (f'<div><span>{h(name)}</span><b class="{"stale" if stale else cls}">'
                f'{value if raw else h(value)}</b></div>')
    spot = spot or {}
    c, b = spot.get("cvd"), spot.get("book")
    why_ = "no spot venue" if spot.get("covered") is False else "not read"
    old = at_ms is not None and at_ms < now_ms - fresh
    share = share_of_volume(c["usd"], c.get("volume")) if c else None
    #: « CVD 24h » and « OB depth ±5 % » (Vincent, 2026-10-14): the source stays in the footer; the share of the
    #: window's volume small beside the amount, as the funding's hourly rate
    #: A SPOT VALUE THE CACHE DID NOT HOLD, ON A MARKET SPOT VENUES COVER (2026-10-14): a skeleton the page fills from
    #: the venues named (`ui.LIVE_JS`) — never a read in the render
    def waits(name, attrs):
        return f'<div><span>{h(name)}</span>{ui.skeleton(attrs=attrs)}</div>'
    covered = spot.get("covered") is True
    cvd_cell = waits("CVD 24h", f' data-sk="cvd" data-pair="{h(cvd_pair)}"') if covered and c is None and cvd_pair else None
    book_cell = (waits("OB depth ±5%", ' data-sk="book" data-books="' + h(" ".join(f"{v}:{p}" for v, p in books)) + '"')
                 if covered and b is None and books else None)
    cells = [cvd_cell or cell("CVD 24h",
                  (h(money_signed(c["usd"])) + (f" <em>{h(share)} of volume</em>" if share else "")) if c else None,
                  bool(c) and c["close_ms"] < now_ms // (4 * H) * (4 * H), why_, cls=tone(c["usd"]) if c else "",
                  raw=True),
             book_cell or cell("OB depth ±5%", pct_signed(b["imbalance"]) if b else None,
                               bool(b) and b["at_ms"] < now_ms - fresh, why_, cls=tone(b["imbalance"]) if b else "")]
    if perps:
        ch, fh = perps["oi_24h_pct"], perps["funding_h_pct"]
        change = f' · <span class="{tone(ch)}">{h(pct(ch))}</span>' if ch is not None and not old else (
            f" · {h(pct(ch))}" if ch is not None else "")
        cells += [cell("OI · 24h", h(money_short(perps["oi_usd"])) + change, old, raw=True),
                  #: THE ANNUALIZED RATE FIRST, the hourly one small beside it (Vincent, 2026-10-14)
                  cell(f"Funding · {'shorts pay' if fh < 0 else 'longs pay'}",
                       f'{h(signed_whole(perps["funding_yr_pct"]))}%/yr <em>{"−" if fh < 0 else ""}{abs(fh):.4f}%/h</em>',
                       old, cls=tone(fh), raw=True)]
    else:
        cells += [cell("OI · 24h", None, why="not captured"), cell("Funding", None, why="not captured")]
    #: « POSITIONING » (Vincent, 2026-10-14): the four measures, under the chart group and the trade card
    return (f'<div class="sec">Positioning</div><div class="ctx"><div class="row4">{"".join(cells)}</div>'
            f'<div class="foot">CVD · {h(cvd_source or "—")} · OB depth · {h(venues)} · Perps · Hyperliquid · '
            f'{h(ui.paris(at_ms)) if at_ms else "—"}</div></div>')


def chart_block(p) -> str:
    from openinterests.app.market_page import chart_html
    return chart_html(p) if p else ""


def own_block(f, *, top) -> "str | None":
    """THE PAGE'S OWN BLOCKING REASON, which wins over the desk's answer (`web.DECIDE_JS`): only what no Testnet read
    can change — a builder's market (« xyz: »), never executed on Testnet; the signal's data too old. Whether a
    main-dex contract is listed is the desk's to say, read at the moment the page asks: the minute's marks, written
    into the page, overrode a desk that refused nothing (production copy, 2026-10-15: PYTH, STX, RSR « not listed on
    Testnet », their marks never read)."""
    if ":" in f["instrument"]:
        return f"not listed on {_where()}"
    return f"stale data · {when(top['stale_ms'])}" if top.get("stale_ms") else None


#: THE DECISION NEVER SCROLLED AWAY (Builder cadrage 42, maquette j3s; Vincent, 2026-11-01: « le menu doit être sticky
#: quand je scroll »), on a trade whose entry is chosen at the trade: on a desktop the Trade column stays in place beside
#: the chart and the conditions; on a phone, once the panel's button is out of view, a bar at the bottom repeats Market
#: buy · Limit buy, the entry and that button (`web.ENTRY_JS`, `oiDock`) — the same gestures, never others
CHOOSER_CSS = (
    "<style>@media(min-width:900px){.v6 .dside{position:sticky;top:calc(var(--oi-nav) + 8px);align-self:start}}"
    ".v6 .ddock{display:none}"
    "@media(max-width:899px){.v6 .ddock{position:fixed;left:0;right:0;bottom:0;z-index:40;display:flex;flex-direction:column;"
    "gap:8px;padding:10px 16px calc(12px + env(safe-area-inset-bottom));background:var(--oi-bg);"
    "border-top:1px solid rgba(255,255,255,.09)}.v6 .ddock[hidden]{display:none}"
    ".v6 .ddock .dsd{display:flex;gap:6px}.v6 .ddock .dsd[hidden]{display:none}"
    ".v6 .ddock .dsd button{flex:1;min-height:38px;border-radius:10px;background:transparent;border:1px solid var(--oi-line2);"
    "color:var(--oi-sub);font:500 var(--oi-fs-md) var(--oi-font)}"
    ".v6 .ddock .dsd button[aria-pressed=true]{background:rgba(61,214,140,.14);border-color:var(--oi-up);color:var(--oi-up);"
    "font-weight:600}.v6 .ddock .drow{display:flex;gap:8px;align-items:center}"
    ".v6 .ddock .deb{flex:1;min-width:0;display:inline-flex;justify-content:space-between;align-items:center;gap:8px;"
    "min-height:40px;padding:0 10px;border-radius:10px;background:var(--oi-chip);border:1px solid var(--oi-field);color:var(--oi-text);"
    "font:600 var(--oi-fs-md) var(--oi-font);white-space:nowrap;overflow:hidden}"
    ".v6 .ddock .deb i{font-style:normal;color:var(--oi-soft)}"
    ".v6 .ddock .dgo{flex:1;min-height:40px;border:1px solid var(--oi-up);border-radius:10px;background:var(--oi-up);color:#06210F;"
    "font:600 var(--oi-fs-md) var(--oi-font)}.v6 .ddock .dgo:disabled{opacity:.35}"
    ".v6{padding-bottom:calc(150px + env(safe-area-inset-bottom))}}</style>")

#: A PREPARED ENTRY ON A PHONE (independent review, 2026-10-20): the Trade block first — its condition, price, risk
#: and act —, Why and its chart right after, as a position's page reads; a desktop's two columns unchanged
PREPARED_PHONE = ("<style>@media(max-width:899px){.v6 .dgrid{display:flex;flex-direction:column}"
                  ".v6 .dchart,.v6 .dside{display:contents}.v6 .dside>:nth-child(-n+2){order:-1}}</style>")


def decide_page(f, n, *, top, p, capture, now_ms, perps, base, price=None, funding=None, net: str = "main") -> str:
    own = own_block(f, top=top)
    #: THE ORDER OF THE ANSWER (Vincent, 2026-10-14): WHY's event and chart with its CVD pane, then the trade card and
    #: Positioning under it — the side column on a desktop, next on a phone —, then the conditions
    #: ONE PHONE LAYOUT FOR MARKET AND LIMIT (independent review of b70bcb7, Builder lot B): the Trade block first on a
    #: trade whose entry is chosen at the trade, at Market as at a limit; a page validated before keeps its layout
    chooser = f.get("entry_options") is not None
    #: ON A TRADE WHOSE ENTRY IS CHOSEN AT THE TRADE, the conditions under the chart, the Trade column held beside them
    #: (maquette j3s); a page validated before keeps its layout
    cond = conditions(top.get("check"))
    return ((PREPARED_PHONE if f.get("wait") or f.get("limit_order") or chooser else "")
            + (CHOOSER_CSS if chooser else "")
            + '<div class="v6">' + header(f, decide_status(f, own=own, now_ms=now_ms))
            + '<div class="dgrid"><div class="dchart">' + why(top.get("sig"), chart_block(p), now_ms=now_ms,
                                                              wait=f.get("wait")) + (cond if chooser else "") + "</div>"
            + '<div class="dside">' + decide_card(f, n, base=base, price=price, funding=funding, net=net, own=own)
            + context(top.get("spot"), perps, venues=top.get("venues") or "—", cvd_source=top.get("cvd_source"),
                      cvd_pair=top.get("cvd_pair"), books=top.get("books"),
                      at_ms=(capture or {}).get("t_ms"), now_ms=now_ms, short=ui.is_short(f)) + "</div></div>"
            + ("" if chooser else cond) + "</div>")



def exit_rule_text(f, now_ms) -> str:
    """The position's rule; a time exit with the closes left (lot 6b)."""
    rule = f.get("exit_rule")
    left = None
    if now_ms is not None and xr.kind(rule) == xr.TIME and (f.get("execution") or {}).get("declared"):
        opened = int(datetime.fromisoformat(f["execution"]["declared"]["at"].replace("Z", "+00:00")).timestamp() * 1000)
        left = xr.remaining(rule, opened, now_ms)
    return xr.text(rule) + (f" · {left} left" if left is not None else "")


def held_text(ms_: int) -> str:
    """How long a position has been open: « 40 min », « 5 h », « 2 d 3 h » (swing trader experience mandate, lot 3)."""
    m = max(0, int(ms_)) // 60_000
    if m < 60:
        return f"{m} min"
    hh = m // 60
    return f"{hh} h" if hh < 24 else (f"{hh // 24} d" + (f" {hh % 24} h" if hh % 24 else ""))


def rule_said(rule) -> str:
    """The rule as both cards say it: a structural exit's level a price of the card (« 4H close < C $3.3000 »)."""
    if xr.kind(rule) != xr.STRUCTURAL:
        return xr.text(rule)
    return (f"{xr.UNIT_WORDS.get(rule['timeframe'], rule['timeframe'])} close {'<' if rule['side'] == 'below' else '>'} "
            f"{rule['name']} {price_text(D(str(rule['price'])))}")


def exit_row(f, now_ms, opened_ms) -> str:
    """THE EXIT RULE AND ITS LAST CHECKED STATE, ONE ROW (Vincent, 2026-10-18: the rule and its thesis no longer repeat
    the unit and the level): « 4H close < C $3.3000 », then the engine's last fact since the fill — « Holds » on a
    « thesis_checked », « Invalid » on a « thesis_invalid », the close and its hour —, « No close yet » before any.
    Never deduced from an absence."""
    rule = f.get("exit_rule") or {}
    #: NO ROW WITHOUT A RULE BEYOND THE STOP AND THE TARGET (Vincent, 2026-10-21): « Stop · Target » repeated their rows
    if xr.kind(f.get("exit_rule")) == xr.HOLD:
        return ""
    if rule.get("kind") != "structural_exit":
        return _row("Exit rule", h(exit_rule_text(f, now_ms)))
    said = rule_said(rule)
    mine = (f.get("approval") or {}).get("intention_id")
    seen = [e for e in f.get("thesis_events") or () if e.get("intention_id") in (None, mine)
            and int(e.get("close_ms") or 0) > opened_ms]
    if not seen:
        return _row("Exit rule", h(said), "No close yet")
    e = max(seen, key=lambda x: int(x["close_ms"]))
    holds = e.get("kind") == "thesis_checked"
    state = f"{'Holds' if holds else 'Invalid'} · close {price_text(D(str(e['close'])))} · {ui.paris(int(e['close_ms']))}"
    return _row("Exit rule", h(said), h(state), cls="" if holds else "neg")


def position_card(f, pos, hl, orders, net=None, now_ms=None, facts=None) -> str:
    """P&L · Entry · Stop · Target (resting ✓) · Exit rule · Size, and Close position. The P&L is Hyperliquid's
    unrealized (D1, 2026-11-13); given `net` (`testnet.provisional`), a Fees · Funding row says both apart."""
    from openinterests.app import web
    from openinterests.app.market_page import net_tag
    coin = f["instrument"]
    rows, held = position_figures(f, pos, hl, orders, net=net, now_ms=now_ms, facts=facts)
    return (f'<div class="tb" data-net="{net_tag()}" data-coin="{h(coin)}" data-kind="held" data-entry="{held["entry"]}" '
            f'data-size="{held["size"]}" data-risk="{held["risk"]}"'
            + (f' data-lev="{held["leverage"]}"' if held.get("leverage") else "")
            + f'>{"".join(r[1] if r[4] == "raw" else _row(r[0], r[1], r[2], r[3], r[4]) for r in rows)}'
            f'<div class="bact">{web.decision_panel(f)}</div></div>')


def position_figures(f, pos, hl, orders, net=None, now_ms=None, facts=None) -> tuple:
    """THE POSITION'S ROWS, `(label, value, em, cls, attrs)` each — P&L, Entry, Stop, Target, To the stop, Exit rule,
    Fees · Funding, Size, Leverage, Order — and what the live P&L is computed from (`held`: entry, signed size, risk): one computation for the trade page's card and the asset page's panel and Position tab (lot 2)."""
    coin = f["instrument"]
    size = hl["size"] if hl else pos["size"]
    entry = hl["entry"] if hl else pos["entry"]
    pnl = hl["pnl"] if hl else pos["pnl"]
    mark = pos["mark"]
    stops = [o for o in orders if o.get("intent") == "protect" and o.get("open") and o.get("trigger")]
    stop = D(str(stops[-1]["trigger"])) if stops else pos["stop"]
    sale = [o for o in orders if o.get("intent") == "take_profit" and o.get("open")]
    target = D(f["target"]["price"])
    sign = -1 if ui.is_short(f) else 1
    #: ONE P&L FOR AN OPEN POSITION (Vincent, 2026-11-13, D1 of the review of the journeys): Hyperliquid's unrealized,
    #: as on Portfolio (Portfolio mandate §1.3); the fees and the funding are their own row, never added to it
    carry = None
    if net is not None and net.get("pnl_usd") is not None and pnl is not None:
        carry = net["funding_usd"] - net["fees_usd"]
    #: A PART FILLED (M3, lot P4; independent review, 2026-10-20): its R is not frozen before its entry ends — no R
    #: multiple said as final, here nor live
    provisional = bool(f.get("partial"))
    r = None if pnl is None or pos["risk"] <= 0 or provisional else _q(pnl / pos["risk"], "0.1")
    #: THE PERCENT OF THE P&L, HYPERLIQUID'S ROE (Vincent, 2026-11-10): the price's move times the leverage — none while
    #: the leverage is unknown, never another percent
    lev = (hl or {}).get("leverage")
    change = None if mark is None or not lev else (D(str(mark)) / entry - 1) * 100 * sign * D(str(lev))
    #: BY THE CENTS SHOWN (Vincent, 2026-11-10: « +$0.00 » in red): $0.00 is no gain, no loss
    cents = None if pnl is None else D(str(pnl)).quantize(D("0.01"))
    tone = "" if not cents else "pos" if cents > 0 else "neg"
    from openinterests.app.market_page import money, r_text
    rest = lambda on: " · resting ✓" if on else ""                                          # noqa: E731
    value = hl["value"] if hl else abs(size) * entry
    liq = f"liq {price_text(hl['liq'])}" if hl and hl.get("liq") is not None else ""
    opened_ms = int(datetime.fromisoformat(f["execution"]["declared"]["at"].replace("Z", "+00:00")).timestamp() * 1000)
    #: TO THE STOP ON WHAT THE STOPS REALLY COVER (independent review, 2026-10-20): a stop covering part of the size
    #: establishes no amount for the whole — the row is not shown, its state says « covers x of y »
    covered = sum((D(str(o["qty"])) for o in stops if o.get("qty") is not None), D(0))
    whole = bool(stops) and all(o.get("qty") is not None for o in stops) and covered >= abs(D(str(size)))
    to_stop = sign * abs(D(str(size))) * (stop - D(str(mark))) if stops and mark is not None else None
    facts = facts or {}
    #: THE MARGIN AFTER THE FILL, its three states (§1): verified, NOT READ (amber), at fault; nothing before its read
    margin = {True: "margin ✓", None: '<span class="amb">margin not read</span>',
              False: '<span class="neg">margin at fault</span>'}.get(facts["margin"]) if "margin" in facts else ""
    #: FILLED AGAINST PLANNED, when they differ
    planned = (f" of {format(D(str(facts['planned'])).normalize(), 'f')}" if facts.get("planned") is not None
               and D(str(facts["planned"])) != abs(D(str(size))) else "")
    rows = [("P&L", f'<span data-pnl>{h(money(pnl)) if pnl is not None else "—"}</span> '
                    f'<span data-r>{h(r_text(r)) if r is not None else ""}</span>'
                    f'{" · " if change is not None else ""}<span data-pct>{h(pct(change)) if change is not None else ""}</span>',
             "", tone, ""),
            ("Entry", h(price_text(entry)), h(when(int(datetime.fromisoformat(
                f["execution"]["declared"]["at"].replace("Z", "+00:00")).timestamp() * 1000))), "", ""),
            #: THE GREY DISTANCES LEAVE, as on the trade card (Vincent, 2026-10-14); « resting ✓ » stays: a state
            ("Stop", h(price_text(stop)), stop_state(stops, size), "", ""),
            ("Target", h(price_text(target)), h(rest(bool(sale)).lstrip(" ·")), "", "")]
    #: TO THE STOP, from the price now to the stop that rests — never the plan's —, in $ and in R of the initial risk
    #: (swing trader experience mandate §1, lot 3)
    if not stops:
        rows.append(("To the stop", '<em class="amb">no stop resting</em>', "", "", ""))
    elif whole and mark is not None and pos["risk"] > 0:
        rows.append(("To the stop", h(money(to_stop)) + ("" if provisional else
                                                         f" · {h(r_text(_q(to_stop / pos['risk'], '0.1')))}"),
                     "", "neg" if to_stop < 0 else "pos" if to_stop > 0 else "", ""))
    ex = exit_row(f, now_ms, opened_ms)
    if ex:
        rows.append(("", ex, "", "", "raw"))
    if carry is not None:
        rows.append(("Fees · Funding", f'{h(money(-net["fees_usd"]))} · {h(money(net["funding_usd"]))}', "", "", ""))
    elif net is not None:
        rows.append(("Fees · Funding", "—", "", "", ""))              # never « unknown » (framing 88, C18)
    #: THE POSITION'S VALUE, NEVER READ AS ITS MARGIN (independent review of b70bcb7: « $1,169 margin ✓ » read as a
    #: margin of $1,169): the value on Size, the margin's state on Leverage, beside the margin it is about
    rows.append(("Size", f"{h(format(abs(size).normalize(), 'f'))}{planned} {h(ui.short(coin))} · ${_q(value, '1'):,}",
                 h(liq), "", ""))
    #: THE LEVERAGE SET ON THE POSITION, its own row (Vincent, 2026-10-14)
    rows.append(("Leverage", h(f'{hl["leverage"]}× {"cross" if hl.get("cross") else "isolated"}')
                 if hl and hl.get("leverage") else "—", margin, "", ""))
    #: A PART FILLED (M3, lot P4): its rest, the only order left — its quantity, price and end
    if f.get("partial"):
        rows.append(("Order", h(rest_text(f, now_ms)), "", "", ' data-q="order"'))
    sign_size = abs(size) * sign
    #: THE FACTS THE ASSET'S TRADE BLOCK IS DRAWN FROM (manual trade mandate §0octies): the stop and the Target as they
    #: stand, each stop order resting by its size — the entry's attached one apart —, the Target's sale resting or not
    attached = [o for o in orders if o.get("intent") == "attached_stop" and o.get("open")]
    sale_px = next((D(str(o["limit"])) for o in reversed(sale) if o.get("limit")), None)
    return rows, {"entry": entry, "size": sign_size, "risk": 0 if provisional else pos["risk"],
                  "liq": (hl or {}).get("liq"), "value": value,
                  "stop": stop, "target": sale_px or target, "mark": mark, "initial_stop": pos["stop"],
                  "stop_sizes": [D(str(o["qty"])) for o in stops if o.get("qty") is not None],
                  "attached_sizes": [D(str(o["qty"])) for o in attached if o.get("qty") is not None],
                  "sale": bool(sale), "leverage": (hl or {}).get("leverage"),
                  "cross": bool((hl or {}).get("cross"))}


def stop_state(stops, size) -> str:
    """THE STOP'S STATE, ON ESTABLISHED FACTS ONLY (independent review, 2026-10-20): « resting ✓ » when the trader's
    own stops — sent, acknowledged, not ended; never an attached child, never any reduce-only order of the market —
    cover the whole size held; « covers x of y » in amber when they do not; nothing said without one (« To the stop »
    says « no stop resting »)."""
    if not stops:
        return ""
    covered = sum((D(str(o["qty"])) for o in stops), D(0))
    held = abs(D(str(size)))
    if covered >= held:
        return h("resting ✓")
    return f'<span class="amb">covers {h(format(covered.normalize(), "f"))} of {h(format(held.normalize(), "f"))}</span>'


def rest_text(f, now_ms) -> str:
    """« 488 at $3.3500 · until 4 Oct 02:00 », « · cancelling » once its cancel is asked."""
    p = f["partial"]
    until = f" · until {until_text(p['until_ms'], now_ms)}" if p.get("until_ms") and now_ms is not None else ""
    return f"{p['rest']} at {price_text(D(p['px']))}{until}" + (" · cancelling" if p.get("cancelling") else "")


def position_status(f, now_ms) -> str:
    """« Open · #n · open 2 h »: the position page's status line — and the trade page's once its position replaced
    its card in place (`web.DECIDE_JS`, 2026-10-16)."""
    n = (f.get("approval") or {}).get("number")
    opened = int(datetime.fromisoformat(f["execution"]["declared"]["at"].replace("Z", "+00:00")).timestamp() * 1000)
    if f.get("partial"):
        #: A PART FILLED (M3, lot P4): the position and its entry in progress, one state
        return _sep(f'<b class="ok">Partly filled{f" · #{n}" if n else ""}</b>', f"<span>open {held_text(now_ms - opened)}</span>")
    #: THE LEVERAGE ONCE: on its own row in the card (2026-10-14), no longer in the status line
    return _sep(f'<b class="ok">Open{f" · #{n}" if n else ""}</b>', f"<span>open {held_text(now_ms - opened)}</span>")


def position_page(f, pos, hl, orders, *, top, p, capture, now_ms, perps, net=None, facts=None) -> str:
    status = position_status(f, now_ms)
    #: THE POSITION FIRST, then WHY's event and chart, Positioning right under it, the conditions (2026-10-14)
    return ('<div class="v6">' + header(f, status) + sec("Trade") + position_card(f, pos, hl, orders, net, now_ms, facts)
            + why(top.get("sig"), chart_block(p))
            + context(top.get("spot"), perps, venues=top.get("venues") or "—", cvd_source=top.get("cvd_source"),
                      cvd_pair=top.get("cvd_pair"), books=top.get("books"),
                      at_ms=(capture or {}).get("t_ms"), now_ms=now_ms, short=ui.is_short(f))
            + conditions(top.get("check")) + "</div>")


def _execution_row(x) -> str:
    """THE ENTRY'S EXECUTION (swing trader experience mandate, lot 3): Signal · Limit · Fill, the two measures under
    them — « since signal », « limit → fill », in R —; a price not recorded reads « — » (a signal before lot 3)."""
    if not x:
        return ""
    from openinterests.app.trades import r2
    px = lambda v: "—" if v is None else price_text(D(str(v)))
    m = lambda v: "—" if v is None else r2(v)
    #: TWO LINES, EACH NAME BESIDE ITS PRICE (independent review, 2026-10-18), each measure on its own line
    return (_row("Signal", h(px(x["signal"])), h(f"since signal {m(x['since_signal'])}"))
            + _row("Limit → Fill", f"{h(px(x['limit']))} → {h(px(x['fill']))}", h(m(x["limit_fill"]))))


def closed_page(f, *, top, p, size, entry, exit_, stop, fees, outcome, pnl, r, opened_ms, closed_ms,
                capture=None, perps=None, now_ms=None, net=None, execution=None) -> str:
    """Closed · #n · <reason as recorded> · time · held N h; Net · Entry · Exit · Stop · Target · Size; WHY with the
    conditions at detection alone (their values at the close are not recorded)."""
    from openinterests.app.market_page import money, r_text
    n = (f.get("approval") or {}).get("number")
    reason = outcome[len("closed "):] if outcome.startswith("closed ") else outcome
    status = _sep(f'<b class="no">Closed{f" · #{n}" if n else ""} · {h(reason)}</b>',
                  f"<span>{h(when(closed_ms))}</span>" if closed_ms else "",
                  f"<span>held {hours(closed_ms - opened_ms)}</span>" if closed_ms and opened_ms else "")
    coin = f["instrument"]
    target = D(f["target"]["price"])
    words = (outcome or "").lower()
    reached = "stop reached" if "stop" in words else "Target reached" if "target" in words else "not reached"
    parts = ""
    if net is not None:
        #: THE NET AFTER FILLS, FEES AND THE FUNDING REALLY PAID, and its parts (swing product mandate, lot 4);
        #: the funding unread leaves the net unknown, never the gross
        pnl, r = net["net_usd"], net["r_net"]
        fills = D(net["pnl_usd"]) + D(net["fees_usd"])
        funding = "—" if net["funding_usd"] is None else money(net["funding_usd"])
        parts = _row("Fills · Fees · Funding", f"{h(money(fills))} · {h(money(-D(net['fees_usd'])))} · {h(funding)}")
        fees = None
    rows = (_row("Net", "—" if pnl is None else f"{h(money(pnl))} {h(r_text(r)) if r is not None else ''}".strip(),
                 cls="" if pnl is None else "neg" if pnl < 0 else "pos" if pnl > 0 else "")
            + parts
            + _row("Entry", h(price_text(entry)), h(when(opened_ms)) if opened_ms else "")
            #: THE EXIT, ITS PRICE AND ITS TIME ONLY (Vincent, 2026-10-13): Net carries the result
            + _row("Exit", h(price_text(exit_)) if exit_ is not None else "—", h(when(closed_ms)) if closed_ms else "")
            + _row("Stop · Target", f"{h(price_text(stop))} · {h(price_text(target))}", h(reached))
            + _execution_row(execution)
            + _row("Size", f"{h(format(abs(size).normalize(), 'f'))} {h(ui.short(coin))} · ${_q(abs(size) * entry, '1'):,}",
                   f"fees ${_q(fees):,}" if fees is not None else ""))
    #: THE RESULT AND THE EXIT'S REASON BEFORE THE CHART (2026-10-13), then WHY's event and chart, Positioning right
    #: under it, the conditions at detection (2026-10-14)
    at = (capture or {}).get("t_ms")
    return ('<div class="v6">' + header(f, status) + sec("Trade") + f'<div class="tb">{rows}</div>'
            + why(top.get("sig"), chart_block(p))
            + context(top.get("spot"), perps, venues=top.get("venues") or "—", cvd_source=top.get("cvd_source"),
                      cvd_pair=top.get("cvd_pair"), books=top.get("books"),
                      at_ms=at, now_ms=now_ms if now_ms is not None else (at or 0), short=ui.is_short(f))
            + conditions(top.get("check"), closed=True) + "</div>")
