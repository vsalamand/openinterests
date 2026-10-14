"""A RECOMMENDATION'S TRADE PAGE, v6 (validated by Vincent on 2026-10-13, reviews 17-designer-review « Révision 6 »,
with his three retouches): the answer first, the proofs after, one skeleton for three states.

1. The decision header: the market, the side's pill, the strategy; under it the STATUS the product's rules give —
   to decide: « Not takeable · <the first blocking reason> » or « Takeable », with the signal's age and the time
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

from . import ui

D = Decimal
h, price_text = ui.h, ui.price_text
#: THE BLOCK'S NAME, validated by Vincent (2026-10-13)
CONDITIONS = "Conditions"
H = 3_600_000

CSS = """
.v6 .dh{margin:12px 16px 0}.v6 .dh .hrow{padding:0;margin:0}
.v6 .dh .st{display:flex;flex-wrap:wrap;align-items:center;gap:4px 8px;margin-top:8px;font-size:14px;font-variant-numeric:tabular-nums}
.v6 .dh .st span{white-space:nowrap;color:#9A9A96}.v6 .dh .st i{font-style:normal;color:#55555A}
.v6 .dh .st b{font-weight:600;color:#F2F2F0}.v6 .dh .st b.no{color:#9A9A96}.v6 .dh .st b.ok{color:#4ADE80}
.v6 .tb{margin:10px 16px 0;padding:14px 16px;border-radius:16px;background:#121214;border:1px solid #26262B}
.v6 .tb .hr{display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-bottom:1px solid #1C1C20;font-size:14.5px}
.v6 .tb .hr>span{color:#9A9A96;white-space:nowrap}
.v6 .tb .hr b{font-weight:500;color:#F2F2F0;font-variant-numeric:tabular-nums;text-align:right}
.v6 .tb .hr b em{font-style:normal;color:#9A9A96;font-weight:400}
.v6 .tb .hr b.pos{color:#4ADE80}.v6 .tb .hr b.neg{color:#FB7185}
.v6 .tb .bact{margin-top:12px}
.v6 .tb .bact .decide .go:disabled{background:#1F1F24;border-color:#2A2A2F;color:#6E6E6A;opacity:1}
.v6 .ev{margin:10px 16px 0;padding:12px 14px;border-radius:12px;background:#111113;border:1px solid #232327}
.v6 .ev .what{font-size:16px;font-weight:600}
.v6 .ev .vals{font-size:13.5px;color:#C8C8C4;font-variant-numeric:tabular-nums;margin-top:2px}.v6 .ev .vals i{font-style:normal;color:#6E6E6A}
.v6 .sec{margin:16px 16px 0;font-size:13px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:#9A9A96}
.v6 .chartbox{height:240px;margin-top:10px}
.v6 .cvdbox{height:90px;margin-top:4px}
.v6 .cond{margin:10px 16px 0;border-radius:12px;background:#111113;border:1px solid #232327}
.v6 .cond .rows{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:0 14px;padding:10px 14px 6px;font-size:14px;align-items:baseline}
.v6 .cond.two .rows{grid-template-columns:minmax(0,1fr) auto}
.v6 .cond .ch{font-size:11.5px;letter-spacing:.08em;text-transform:uppercase;color:#9A9A96;padding-bottom:6px;font-weight:600}
.v6 .cond .ch.r{text-align:right;color:#6E6E6A;font-weight:500}
.v6 .cond .lb{color:#C8C8C4;padding:6px 0;border-top:1px solid #1C1C20}
.v6 .cond .v{padding:6px 0;border-top:1px solid #1C1C20;text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;color:#9A9A96}
.v6 .cond .v.now{color:#F2F2F0}.v6 .cond .v.now.fail{color:#FB7185}.v6 .cond .v.now.stale{color:#F0A93B}
.v6 .cond .v.now.unknown{color:#55555A}
.v6 .cond .v .pos{color:#4ADE80}.v6 .cond .v .neg{color:#FB7185}
.v6 .cond .v .sep{font-style:normal}
@media(max-width:899px){.v6 .cond .v .gp{display:block}.v6 .cond .v .sep{display:none}}
.v6 .ctx{margin:10px 16px 0;padding:10px 14px 8px;border-radius:12px;background:#111113;border:1px solid #232327}
.v6 .ctx .row4{display:grid;grid-template-columns:1fr 1fr;gap:8px 12px}.v6 .ctx .row4 div{min-width:0}
.v6 .ctx .row4>div>span{display:block;font-size:11.5px;color:#9A9A96}
.v6 .ctx .row4 b{display:block;font-size:15px;font-weight:600;color:#F2F2F0;font-variant-numeric:tabular-nums}
.v6 .ctx .row4 b.abs{color:#55555A;font-weight:400}
.v6 .ctx .row4 b em{font-style:normal;font-weight:400;font-size:12px;color:#9A9A96;margin-left:6px}
.v6 .ctx .row4 b.pos,.v6 .ctx .row4 b .pos{color:#4ADE80}.v6 .ctx .row4 b.neg,.v6 .ctx .row4 b .neg{color:#FB7185}.v6 .ctx .row4 b.stale{color:#F0A93B}
.v6 .ctx .foot{margin-top:8px;padding-top:6px;border-top:1px solid #1F1F24;font-size:12px;color:#6E6E6A}
@media(max-width:480px){.v6 .cond .rows{font-size:13px;gap:0 10px}}
@media(min-width:900px){.v6 .dgrid{display:grid;grid-template-columns:minmax(0,1.7fr) minmax(0,1fr);gap:16px;align-items:start}
 .v6 .dside .tb{margin-top:40px}
 .v6 .dh,.v6 .tb,.v6 .ev,.v6 .cond,.v6 .ctx,.v6 .sec,.v6 .tfbar{margin-left:0;margin-right:0}
 .v6 .chartbox{height:380px}.v6 .cvdbox{height:120px}.v6 .ctx .row4{grid-template-columns:repeat(4,1fr)}
 .v6 .dside .ctx .row4{grid-template-columns:1fr 1fr}.v6 .tfbar{padding-left:0}}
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
    from .market import BACK, market_name
    coin = f["instrument"]
    dex = f'<span class="dex">{h(coin.split(":")[0])}</span>' if ":" in coin else ""
    return (f'<a class="backbtn" href="index.html" aria-label="Back">{BACK}</a><div class="dh"><div class="hrow">'
            f'{ui.logo(coin)}<div class="mid"><div class="name">{h(market_name(coin))}{dex}{ui.side_pill(f)}</div>'
            f'<div class="sub">{h(ui.strategy_name(f))}</div></div></div><div class="st">{status}</div></div>')


def _sep(*parts) -> str:
    return "<i>·</i>".join(p for p in parts if p)


def decide_status(f, *, own: "str | None", now_ms: int) -> str:
    """« Not takeable · <reason> · signal 2 h ago · 46 h left »: the page's own reason (not listed on Testnet,
    stale data) now, the desk's when it answers (`web.DECIDE_JS`)."""
    close = (f.get("rec_signal") or {}).get("close_ms")
    until = int(datetime.fromisoformat(f["signal_expires_at"].replace("Z", "+00:00")).timestamp() * 1000)
    text = f"Not takeable · {own}" if own else ""
    return _sep(f'<b id="oistatus" class="no" data-block="{h(own or "")}">{h(text)}</b>',
                f"<span>signal {hours(now_ms - close)} ago</span>" if close else "",
                f"<span>{hours(until - now_ms)} left</span>")


def decide_card(f, n, *, base, price=None) -> str:
    """Entry · Stop · Target · RR (live, once) · Risk · Size, and the only button."""
    from . import web
    coin, basis, stop, target = f["instrument"], D(str(n["basis"])), D(str(n["stop"])), D(f["target"]["price"])
    short = ui.is_short(f)
    #: THE RR AT THE PRICE SHOWN, live (`ui.LIVE_JS`); « — » once the price has crossed the stop
    rr = ui.rr_now(f, price if price is not None else basis)
    data = (f' data-net="main" data-coin="{h(coin)}" data-kind="plan" data-side="{"short" if short else "long"}"'
            f' data-stop="{h(f["initial_stop"])}" data-target="{h(f["target"]["price"])}"')
    #: WHITE BOLD VALUES ONLY (Vincent, 2026-10-14: « ne garde que les infos en blanc gras, supprime tout ce qui est
    #: grisé »); the leverage on its own row, the quote's, « — » until the desk answers
    rows = (_row("Entry", f"{'≥' if short else '≤'} {h(price_text(basis))}")
            + _row("Stop", h(price_text(stop))) + _row("Target", h(price_text(target)))
            + _row("RR", h(rr) if rr is not None else "—", attrs=" data-fig data-bare"))
    if n["qty"] is None:
        rows += _row("Risk", "—") + _row("Size", f"— · {h(f.get('risk_unset') or 'unavailable')}")
    else:
        risk = n["qty"] * abs(basis - stop)
        rows += (_row("Risk", f"${_q(risk):,}")
                 + _row("Size", f"{h(format(n['qty'].normalize(), 'f'))} {h(ui.short(coin))} · ${_q(n['qty'] * basis, '1'):,}"))
    rows += _row("Leverage", "—", attrs=" data-lev")
    return f'<div class="tb"{data}>{rows}<div class="bact">{web.decision_panel(f)}</div></div>'


def event(sig: "dict | None") -> str:
    """The trigger EVENT and its candle — never read again."""
    if not sig:
        return ""
    tail = " · ".join(x for x in (sig.get("timeframe"), sig.get("when")) if x)
    return (f'<div class="ev"><div class="what">{h(sig["words"])}</div>'
            f'<div class="vals">{h(sig["values"])}<i> · {h(tail)}</i></div></div>')


def parts(v) -> str:
    """A Conditions value: its text, or its parts each coloured (`[(text, "pos" | "neg" | "")]`) joined by « · » — the
    strength's gaps to BTC and ETH (2026-10-14)."""
    if isinstance(v, (list, tuple)):
        return '<i class="sep"> · </i>'.join(f'<span class="gp {h(c)}">{h(t)}</span>' for t, c in v)
    return h(v)


def conditions(check: "dict | None", *, closed: bool = False) -> str:
    """CONDITIONS: one line per rule read again, Detection and Now (a closed trade's: Detection alone)."""
    if not check or not check.get("rows"):
        return ""
    at = check.get("at_ms")
    head = (f'<span class="ch">{h(CONDITIONS)}</span><span class="ch r">Detection</span>'
            + ("" if closed else f'<span class="ch r">Now · {h(ui.paris(at)) if at else "—"}</span>'))
    rows = "".join(f'<span class="lb">{h(x["label"])} · {h(x["rule"])}</span><span class="v">{parts(x["detection"])}</span>'
                   + ("" if closed else f'<span class="v now {h(x["state"])}">{parts(x["now"])}</span>')
                   for x in check["rows"])
    return f'<div class="cond{" two" if closed else ""}"><div class="rows">{head}{rows}</div></div>'


def why(sig, chart: str, check=None, *, closed: bool = False) -> str:
    """WHY: its title, the event, the chart, then — when given — the conditions."""
    return f'<div class="sec">Why</div>{event(sig)}{chart}{conditions(check, closed=closed)}'


#: THE CVD'S REAL COVERAGE (Vincent, 2026-10-14): Binance spot alone until Coinbase's CVD is collected and complete —
#: the label and the footer never imply an aggregate
CVD_SOURCE = "Binance spot"


def share_of_volume(delta, volume) -> "str | None":
    """The CVD's share of the window's quote volume, a whole signed percentage: « −8 % »; None without a volume."""
    v = D(str(volume or 0))
    if v <= 0:
        return None
    x = (D(str(delta)) / v * 100).quantize(D(1), rounding=ROUND_HALF_UP)
    return f"{'+' if x > 0 else '−' if x < 0 else ''}{abs(x)} %"


def tone(x) -> str:
    """« pos » above zero, « neg » under it, « » at zero or unknown."""
    return "" if x is None or D(str(x)) == 0 else "pos" if D(str(x)) > 0 else "neg"


def signed_whole(x) -> str:
    """« −14 », « 11 »: a whole number, the typographic minus."""
    v = D(str(x)).quantize(D(1), rounding=ROUND_HALF_UP)
    return f"{'−' if v < 0 else ''}{abs(v)}"


def funding_tone(fh, short: "bool | None") -> str:
    """THE FUNDING FROM THE TRADE SIDE'S POINT OF VIEW (Vincent, 2026-10-14): « neg » when the side pays (a long and a
    positive rate, a short and a negative one), « pos » when it receives; « » at zero or without a side."""
    if fh is None or short is None or D(str(fh)) == 0:
        return ""
    pays = (D(str(fh)) > 0) != bool(short)
    return "neg" if pays else "pos"


def context(spot: "dict | None", perps: "dict | None", *, venues: str, at_ms: "int | None", now_ms: int,
            cvd_source: "str | None" = CVD_SOURCE, short: "bool | None" = None) -> str:
    """POSITIONING: four measures, their labels saying what their sign measures, one provenance line. THE COLOUR
    DESCRIBES THE DATUM, never the strategy's quality (Vincent, 2026-10-14): the CVD and the book's imbalance green above
    zero, red under it; the OI's 24h change so, its amount neutral; the funding red when the trade's side pays, green
    when it receives; amber when stale; zero or unknown neutral."""
    from .market import money_short, money_signed, pct_signed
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
    cells = [cell("CVD 24h",
                  (h(money_signed(c["usd"])) + (f" <em>{h(share)} of volume</em>" if share else "")) if c else None,
                  bool(c) and c["close_ms"] < now_ms // (4 * H) * (4 * H), why_, cls=tone(c["usd"]) if c else "",
                  raw=True),
             cell("OB depth ±5 %", pct_signed(b["imbalance"]) if b else None,
                  bool(b) and b["at_ms"] < now_ms - fresh, why_, cls=tone(b["imbalance"]) if b else "")]
    if perps:
        ch, fh = perps["oi_24h_pct"], perps["funding_h_pct"]
        change = f' · <span class="{tone(ch)}">{h(pct(ch))}</span>' if ch is not None and not old else (
            f" · {h(pct(ch))}" if ch is not None else "")
        cells += [cell("OI · 24h", h(money_short(perps["oi_usd"])) + change, old, raw=True),
                  #: THE ANNUALIZED RATE FIRST, the hourly one small beside it (Vincent, 2026-10-14)
                  cell(f"Funding · {'shorts pay' if fh < 0 else 'longs pay'}",
                       f'{h(signed_whole(perps["funding_yr_pct"]))} %/yr <em>{"−" if fh < 0 else ""}{abs(fh):.4f} %/h</em>',
                       old, cls=funding_tone(fh, short), raw=True)]
    else:
        cells += [cell("OI · 24h", None, why="not captured"), cell("Funding", None, why="not captured")]
    #: « POSITIONING » (Vincent, 2026-10-14): the four measures, under the chart group and the trade card
    return (f'<div class="sec">Positioning</div><div class="ctx"><div class="row4">{"".join(cells)}</div>'
            f'<div class="foot">CVD · {h(cvd_source or "—")} · OB depth · {h(venues)} · Perps · Hyperliquid · '
            f'{h(ui.paris(at_ms)) if at_ms else "—"}</div></div>')


def chart_block(p) -> str:
    from .market import chart_html
    return chart_html(p) if p else ""


def decide_page(f, n, *, top, p, capture, now_ms, executable: bool, perps, base, price=None) -> str:
    own = "not listed on Testnet" if not executable else (
        f"stale data · {when(top['stale_ms'])}" if top.get("stale_ms") else None)
    #: THE ORDER OF THE ANSWER (Vincent, 2026-10-14): WHY's event and chart with its CVD pane, then the trade card and
    #: Positioning under it — the side column on a desktop, next on a phone —, then the conditions
    return ('<div class="v6">' + header(f, decide_status(f, own=own, now_ms=now_ms))
            + '<div class="dgrid"><div class="dchart">' + why(top.get("sig"), chart_block(p)) + "</div>"
            + '<div class="dside">' + decide_card(f, n, base=base, price=price)
            + context(top.get("spot"), perps, venues=top.get("venues") or "—", cvd_source=top.get("cvd_source"),
                      at_ms=(capture or {}).get("t_ms"), now_ms=now_ms, short=ui.is_short(f)) + "</div></div>"
            + conditions(top.get("check")) + "</div>")
