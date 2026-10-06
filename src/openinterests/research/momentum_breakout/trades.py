"""POSITIONS, JOURNAL, TRADE AND ORDER — the frozen UX of 2026-10-05 (reviews
`09-screener-home`, boards 03, 04, 04b, 05, 06).

- Positions: the open trades as the Screener lists them — price and P&L.
- Journal: two views, « Taken » by default and « Not taken » (Vincent: to compare);
  a plan not taken shows the same figures as a trade, from its reference follow.
- Trade: one trade, running or closed — a closed one frozen at its entry, its exit
  as filled, its chart framed on its period — and its orders.
- Order: one execution, nothing of the trade.

Prices and fees come from Testnet's own fills (`userFills`, weight 20), read only
when an order filled that is not yet known and kept in `web-fills.json`: a figure
Testnet has not given is shown « — », never estimated.
"""
from __future__ import annotations

import json
import urllib.request
from decimal import Decimal
from pathlib import Path

from . import chart, market, ui
from .record import ms

D = Decimal
h, price_text, money = ui.h, ui.price_text, market.money
FILLS_FILE = "web-fills.json"


# -- Testnet's fills -------------------------------------------------------------------

def _read_fills(address, *, timeout=8) -> list:
    req = urllib.request.Request(market.TESTNET_INFO, data=json.dumps(
        {"type": "userFills", "user": address}).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def fills(root, address, journal, *, read=_read_fills) -> dict:
    """{oid: [fill, …]} of our orders: the kept ones, completed by one read when
    the executor's journal holds a filled order not yet known. Unreadable: the
    kept ones only."""
    path = Path(root) / FILLS_FILE if root else None
    kept = {}
    if path is not None:
        try:
            kept = {int(k): v for k, v in json.loads(path.read_text()).items()}
        except (OSError, ValueError):
            kept = {}
    acked = {e["cloid"]: e.get("oid") for e in journal if e.get("event") == "ack"}
    filled = {acked.get(e["cloid"]) for e in journal if e.get("event") == "fill"} - {None}
    if filled - set(kept) and address:
        try:
            for x in read(address):
                if x.get("oid") in filled:
                    kept.setdefault(int(x["oid"]), [])
                    if x not in kept[int(x["oid"])]:
                        kept[int(x["oid"])].append(x)
            if path is not None:
                path.write_text(json.dumps({str(k): v for k, v in kept.items()}))
        except Exception:                               # noqa: BLE001
            pass
    return kept


def _avg(xs) -> "Decimal | None":
    size = sum((D(x["sz"]) for x in xs), D(0))
    return sum((D(x["px"]) * D(x["sz"]) for x in xs), D(0)) / size if size else None


def trade_facts(f, orders, known) -> dict:
    """The trade as Testnet filled it: entry and exit averages, fees, instants."""
    entry_f, exit_f = [], []
    for o in orders:
        xs = known.get(o.get("oid") or -1, [])
        (entry_f if o["intent"] == "open" else exit_f).extend(xs)
    fees = sum((D(x["fee"]) for x in entry_f + exit_f), D(0)) if entry_f else None
    return {"entry": _avg(entry_f), "exit": _avg(exit_f), "fees": fees,
            "entry_ms": min((x["time"] for x in entry_f), default=None),
            "exit_ms": max((x["time"] for x in exit_f), default=None)}


# -- Positions ---------------------------------------------------------------------------

def positions_body(fiches, *, marks, capture) -> str:
    ctx = (capture or {}).get("ctx", {})
    held = sorted((f for f in fiches if ui.is_open(f)), key=lambda x: x["execution"]["declared"]["at"])
    body = ('<div class="ptitle">Positions</div>'
            '<div class="lh"><span>Asset · 24h volume</span><span>Price · PnL</span></div>')
    for f in held:
        mark = marks.get(f["instrument"])
        entry = D(f["execution"]["declared"]["entry_price"])
        change = None if mark is None else ((D(str(mark)) / entry - 1) * 100).quantize(D("0.01"))
        body += ui._row(f, "position", price=price_text(mark) if mark is not None else "price unavailable",
                        volume=ui.volume_text(ctx[f["instrument"]][4]) if f["instrument"] in ctx else "",
                        figure="—" if change is None else market.pct_text(change, "0.01"),
                        fig_class="pos" if change and change > 0 else "neg" if change and change < 0 else "",
                        grey=False, href=ui.page_href(f), net="test")
    if not held:
        body += '<div class="empty">No position open.</div>'
    return body


# -- Journal -----------------------------------------------------------------------------

def journal_body(fiches, *, summary, closes) -> str:
    """Taken by default, Not taken beside it — the same figures on both."""
    taken, not_taken = [], []
    for f in fiches:
        for v in market.trade_views(f):
            intention = v["approval"]["intention_id"]
            t = summary.get(intention) or {}
            if t.get("closed"):
                at = closes.get(intention) or 0
                taken.append((at, v, D(t["closed"]["pnl_usd"]), t["closed"].get("r")))
        if f["status"] == "closed" and f["execution"]["state"] == "not entered" \
                and not f.get("trades"):
            ref = market.reference_outcome(f)
            end = ((f.get("result") or {}).get("exit") or {}).get("at") or f["signal_expires_at"]
            not_taken.append((ms(end), f, ref))
    taken.sort(key=lambda x: -x[0])
    not_taken.sort(key=lambda x: -x[0])

    def card(label, total, n, word, r_sum, incomplete=False, unknown=0):
        """A sum over the known outcomes only; none known: « — », never zero."""
        if total is None:
            return (f'<div class="acct"><div><i>{label}</i><b>—</b></div>'
                    f'<span>{n} {word}{"s" if n != 1 else ""} · outcome unknown</span></div>')
        cls = "neg" if total < 0 else "pos" if total > 0 else ""
        return (f'<div class="acct"><div><i>{label}</i><b class="{cls}">{money(total)}</b></div>'
                f'<span>{n} {word}{"s" if n != 1 else ""} · {market.r_text(r_sum)}'
                f'{" · incomplete" if incomplete else ""}{f" · {unknown} unknown" if unknown else ""}</span></div>')

    rows_t = "".join(
        f'<a class="row" href="{h(f["href"])}">{ui.logo(f["instrument"])}<div class="mid">'
        f'<div class="name">{ui.name(f["instrument"])}</div><div class="sub">Close long · '
        f'{h(market._day(at)) if at else ""}</div></div><div class="end"><div class="px {"neg" if pnl < 0 else "pos"}">'
        f'{h(money(pnl))}</div><div class="fig sec">{h(market.r_text(r)) if r is not None else ""}</div></div></a>'
        for at, f, pnl, r in taken) or '<div class="empty">No trade closed yet.</div>'
    rows_n = "".join(
        f'<div class="row">{ui.logo(f["instrument"])}<div class="mid"><div class="name">{ui.name(f["instrument"])}</div>'
        f'<div class="sub">Plan ended · {h(market._day(end))}</div></div><div class="end">'
        f'<div class="px {"neg" if ref and ref[0] < 0 else "pos" if ref and ref[0] > 0 else "sec"}">'
        f'{h(money(ref[0])) if ref else "—"}</div><div class="fig sec">'
        f'{h(market.r_text(ref[1])) if ref and ref[1] is not None else ""}{" · incomplete" if ref and ref[2] else ""}'
        f'</div></div></div>'
        for end, f, ref in not_taken) or '<div class="empty">No plan ended without a trade.</div>'
    refs = [x[2] for x in not_taken if x[2]]
    t_card = card("Realized P&amp;L", sum((x[2] for x in taken), D(0)) if taken else None, len(taken), "trade",
                  sum((D(str(x[3])) for x in taken if x[3] is not None), D(0)))
    n_card = card("Reference P&amp;L", sum((r[0] for r in refs), D(0)) if refs else None, len(not_taken), "plan",
                  sum((r[1] for r in refs if r[1] is not None), D(0)), any(r[2] for r in refs),
                  unknown=len(not_taken) - len(refs))
    js = ('<script>(function(){var b=document.querySelectorAll(".jseg .sg");b.forEach(function(x){'
          'x.addEventListener("click",function(){b.forEach(function(y){y.classList.toggle("sgon",y===x);});'
          'document.querySelectorAll("[data-view]").forEach(function(v){v.hidden=v.dataset.view!==x.dataset.v;});});});})();'
          '</script>')
    return ('<div class="ptitle">Journal</div><div class="jseg"><button class="sg sgon" type="button" data-v="taken">Taken'
            '</button><button class="sg" type="button" data-v="not">Not taken</button></div>'
            f'<div data-view="taken">{t_card}<div class="lh"><span>Asset · Close</span><span>P&amp;L</span></div>{rows_t}</div>'
            f'<div data-view="not" hidden>{n_card}<div class="lh"><span>Asset · End</span><span>P&amp;L</span></div>{rows_n}</div>'
            + js)


# -- Trade and Order -----------------------------------------------------------------------

def _head(coin, back) -> str:
    return market.head(coin, None, back=back).replace('<div class="end"><div class="px" data-px>—</div></div>', "")


def trade_page(f, *, orders, known, candles, marks, account, closed_info) -> str:
    """ONE TRADE: running or closed. A closed trade is frozen at its entry; its
    exit is the one Testnet filled; its chart is framed on its period."""
    from . import web
    coin, facts = f["instrument"], trade_facts(f, orders, known)
    pos = web.position(f, marks.get(coin))
    since = market._day(ms(f["execution"]["declared"]["at"]))
    fees = f"Fees −${market._q(facts['fees']):,}" if facts["fees"] is not None else "Fees —"
    if closed_info:
        pnl, r = D(closed_info["pnl_usd"]), closed_info.get("r")
        end = market._day(facts["exit_ms"]).split(" ", 3)[-1] if facts["exit_ms"] else ""
        state = (f'<div class="posblk loss"><div><i>Closed · {h(closed_info.get("outcome") or "")}</i>'
                 f'<span>{h(since)} → {h(end)}</span><span style="font-size:12.5px">{h(fees)}</span></div>'
                 f'<div><b>{h(money(pnl))}</b><em>{h(market.r_text(r)) if r is not None else ""}</em></div></div>')
        if pnl > 0:
            state = state.replace("posblk loss", "posblk")
        p = (chart.closed(chart.payload(f, candles, mode="post"), exit_ms=facts["exit_ms"])
             if candles and facts["exit_ms"] else None)
        if p:
            p = dict(p, dec=chart.price_decimals(pos["entry"]))
        card = market.trade_card(f, size=pos["size"], ref=pos["entry"], stop=pos["stop"],
                                 entry_text=price_text(pos["entry"]),
                                 tag=market.leverage_tag(pos["size"] * pos["entry"], account), account=account,
                                 rr=pos["rr"], exit_=(facts["exit"], closed_info.get("outcome") or "exit")
                                 if facts["exit"] is not None else None)
        back = "journal.html"
    else:
        state = (f'<div class="posblk"><div><i>Position open</i><span>since {h(since)}</span>'
                 f'<span style="font-size:12.5px">{h(fees)}</span></div>'
                 f'<div><b>{h(money(pos["pnl"])) if pos["pnl"] is not None else "—"}</b>'
                 f'<em>{h(market.r_text(pos["r"])) if pos["r"] is not None else ""}</em></div></div>')
        p = chart.payload(f, candles, mode="post") if candles else None
        card = market.trade_card(f, size=pos["size"], ref=pos["entry"], stop=pos["stop"],
                                 entry_text=price_text(pos["entry"]),
                                 tag=market.leverage_tag(pos["size"] * pos["entry"], account), account=account,
                                 rr=pos["rr"])
        back = ui.page_href(f)
    rows = '<div class="card"><h3>Orders</h3>'
    for o in orders:
        href = ui.order_href(coin, f["approval"]["number"], o["oid"]) if o.get("oid") else None
        inner = (f'<div><b>{h(o["title"])}</b><div class="k">{h(o["kind"])}</div></div>'
                 f'<div class="go"><div class="st"><span class="{h(o["cls"])}">{h(o["status"])}</span>'
                 f'<div class="k">{h(o["when"])}</div></div>{market.CHEV if href else ""}</div>')
        rows += f'<a class="ord" href="{h(href)}">{inner}</a>' if href else f'<div class="ord">{inner}</div>'
    rows += "</div>"
    body = (_head(coin, back) + state + (market.chart_html(p) if p else "") + market.strategy(readonly=True)
            + card + rows)
    return ui.shell(f"{ui.short(coin)} trade", "Journal" if closed_info else "Positions", body, tabs=False)


def order_page(f, order, fills_of, *, candles, trade_file, sent=None) -> str:
    """ONE ORDER: what was asked and what Testnet filled — nothing of the trade."""
    coin = f["instrument"]
    avg = _avg(fills_of)
    size = sum((D(x["sz"]) for x in fills_of), D(0))
    fee = sum((D(x["fee"]) for x in fills_of), D(0)) if fills_of else None
    t = max((x["time"] for x in fills_of), default=None)
    side = "Buy" if order["intent"] == "open" else "Sell"
    head_state = (f'<div class="posblk{" gain" if fills_of else " idle"}"><div><i>{side} · {h(order["status"].split(" ")[0].lower())}</i>'
                  f'<span>{h(market._day(t)) if t else ""}</span>'
                  f'<span style="font-size:12.5px">{"Fee −$" + format(market._q(fee), ",") if fee is not None else ""}</span></div>'
                  + (f'<div><b style="color:#F2F2F0">${market._q(avg * size):,}</b><em style="color:#9A9A96">'
                     f'{size.normalize():f} {h(ui.short(coin))} at {h(price_text(avg))}</em></div>' if avg else "")
                  + "</div>")
    taker = fills_of and all(x.get("crossed") for x in fills_of)
    cells = (("Type", f"{order['kind']} · {side.lower()}"),
             ("Filled", f"{size.normalize():f} of {order['qty'].normalize():f} {ui.short(coin)}"),
             ("Average price", price_text(avg) if avg else "—"),
             ("Value", f"${market._q(avg * size):,}" if avg else "—"),
             ("Fee", (f"−${market._q(fee):,}" + (" · taker" if taker else " · maker")) if fee is not None else "—"),
             ("Time", market._day(t) if t else "—"), ("Order id", str(order["oid"])))
    #: THE ENTRY'S THREE PRICES KEPT APART (2026-10-04): the ask read and the limit sent
    #: beside the fill — the trade's message shows them only while the order leaves
    if order["intent"] == "open" and sent and sent.get("ask"):
        cells = cells[:1] + (("Ask read", price_text(sent["ask"])),
                             ("Limit sent", "≤ " + price_text(sent["limit"]))) + cells[1:]
    card = ('<div class="card"><h3>Order</h3><div class="cmp3">'
            + "".join(f'<div>{h(k)}</div><div></div><div class="r">{h(v)}</div>' for k, v in cells) + "</div></div>")
    body = _head(coin, trade_file) + head_state + market.strategy(readonly=True) + card
    return ui.shell(f"{ui.short(coin)} order", "Journal", body, tabs=False)


def pages(fiches, *, root, capture, marks, account, address, read=_read_fills) -> dict:
    """Positions, the Journal, each CLOSED trade at its address (a trade running is
    its market view, `market.pages`) and each order's receipt at its own — the
    former addresses (`trade-…`, `order-…`) leading to them."""
    from . import testnet, trader
    journal = market.read_lines(trader.paths(root)["journal"]) if root else []
    trades_log = market.read_lines(trader.paths(root)["trades"]) if root else []
    summary, closes = testnet.by_intention(trades_log), market.closed_at(trades_log)
    known = fills(root, address, journal, read=read)
    files = {"positions.html": ui.shell("Positions", "Positions",
                                        positions_body(fiches, marks=marks, capture=capture)),
             "journal.html": ui.shell("Journal", "Journal", journal_body(fiches, summary=summary, closes=closes))}
    #: EACH TRADE OF EACH PLAN, oldest first (`market.trade_views`)
    for f in (v for plan in fiches for v in market.trade_views(plan)):
        coin, n = f["instrument"], f["approval"]["number"]
        t = summary.get(f["approval"]["intention_id"]) or {}
        entry = t.get("entry") or {}
        orders = market.orders_of(journal, f, entry_avg=entry.get("avg"))
        candles = chart.load_candles(root, coin) if root else []
        if t.get("closed"):
            files[ui.file_of(f["href"])] = trade_page(
                f, orders=orders, known=known, candles=candles, marks=marks, account=account,
                closed_info=t.get("closed"))
        files[f"trade-{f['plan_id']}-{n}.html"] = ui.redirect(f["href"])
        #: THE PLAN'S FORMER TRADE ADDRESS leads to its latest trade
        files[f"trade-{f['plan_id']}.html"] = ui.redirect(f["href"])
        #: THE TRADE'S ORDERS, one page (2026-10-06), each opening its receipt
        files[ui.file_of(f["href"] + "/orders")] = market.orders_page(f, orders, coin=coin, number=n)
        for o in orders:
            if o.get("oid"):
                href = ui.order_href(coin, n, o["oid"])
                files[ui.file_of(href)] = order_page(f, o, known.get(o["oid"], []), candles=candles,
                                                     trade_file=f["href"] + "/orders", sent=t)
                files[f"order-{o['oid']}.html"] = ui.redirect(href)
    return files
