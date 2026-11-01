"""POSITIONS, JOURNAL, TRADE AND ORDER — the frozen UX of 2026-10-05 (reviews
`09-screener-home`, boards 03, 04, 04b, 05, 06).

- Positions: every open trade — a recommendation's as a Momentum plan's (2026-10-13) —, its side, its
  price and its change since the fill, a short's gaining as the price falls.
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
import re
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
    req = urllib.request.Request(market.circuit_info(), data=json.dumps(
        {"type": "userFills", "user": address}).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def fills(root, address, journal, *, read=None) -> dict:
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
            for x in (read or _read_fills)(address):
                if x.get("oid") in filled:
                    kept.setdefault(int(x["oid"]), [])
                    if x not in kept[int(x["oid"])]:
                        kept[int(x["oid"])].append(x)
            if path is not None:
                path.write_text(json.dumps({str(k): v for k, v in kept.items()}))
        except Exception:                               # noqa: BLE001
            pass
    return kept


FUNDING_FILE = "web-funding.json"
#: HYPERLIQUID'S `userFunding` PAGE: at most 500 rows from `startTime` on, oldest first
FUNDING_PAGE = 500


def _read_funding(address, start_ms, *, timeout=8) -> list:
    req = urllib.request.Request(market.circuit_info(), data=json.dumps(
        {"type": "userFunding", "user": address, "startTime": int(start_ms)}).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def funding(root, address, *, until_ms: int, now_ms: int, read=None) -> "list | None":
    """THE FUNDING THE ACCOUNT REALLY PAID OR RECEIVED (swing product mandate, lot 4): Hyperliquid's `userFunding`
    rows, kept in `web-funding.json` and read on, page by page, from where the last read stopped — only when a
    trade ended after it (`until_ms`). Unreadable and not covered: None, the net unknown — never zero."""
    path = Path(root) / FUNDING_FILE if root else None
    kept = {"rows": [], "next_ms": 0, "read_at_ms": -1}
    if path is not None:
        try:
            kept = json.loads(path.read_text())
        except (OSError, ValueError):
            pass
    if kept["read_at_ms"] >= until_ms:
        return kept["rows"]
    if not address:
        return None
    rows, start = list(kept["rows"]), kept["next_ms"]
    try:
        while True:
            got = (read or _read_funding)(address, start)
            rows += got
            if got:
                start = max(int(x["time"]) for x in got) + 1
            if len(got) < FUNDING_PAGE:
                break
    except Exception:                                   # noqa: BLE001
        return None
    kept = {"rows": rows, "next_ms": start, "read_at_ms": now_ms}
    if path is not None:
        try:
            path.write_text(json.dumps(kept))
        except OSError:
            pass
    return rows


def net_of(f, orders, known, funding_rows) -> "dict | None":
    """A trade's net from its own fills (`testnet.net_result`): its entry's and its exit's, whatever the order, and
    the funding inside it. No fill known: None."""
    from . import testnet
    xs = [x for o in orders for x in known.get(o.get("oid") or -1, [])]
    if not xs:
        return None
    return testnet.net_result(xs, funding_rows, coin=f["instrument"], stop=f["initial_stop"], short=ui.is_short(f))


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

#: WHAT I RISK, AS HYPERLIQUID STATES IT (swing trader experience mandate §1, lot 2): read at each render, per DEX —
#: Hyperliquid's main one and the builder's xyz, and any other an open position trades on
DEXES = ("", "xyz")
DEX_WORDS = {"": "Hyperliquid"}
MARGIN_FILE = "web-margin.json"


def read_book(body, *, timeout=5):
    """ONE READ OF TESTNET'S PUBLIC INFO, the book's (`book`): the minute's render passes it (`scripts/machine/paper.py`)."""
    return _post(body, timeout=timeout)


def _post(body, *, timeout=5):
    req = urllib.request.Request(market.circuit_info(), data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _dex(coin: str) -> str:
    return coin.split(":")[0] if ":" in coin else ""


def book(root, address, *, coins=(), now_ms: int, post=None) -> "dict | None":
    """THE BOOK AS HYPERLIQUID STATES IT (§1): per DEX, its usable margin (`withdrawable`), its positions (signed size,
    entry) and the stops that REST there — reduce-only triggers, read, never the plan's. A DEX whose read fails is
    `read: False`, with the last usable margin read and its instant (`web-margin.json`) — never $0, never a guess.
    None without an address."""
    if not address:
        return None
    post = post or _post
    path = Path(root) / MARGIN_FILE if root else None
    try:
        kept = json.loads(path.read_text()) if path else {}
    except (OSError, ValueError):
        kept = {}
    out = {"dexes": {}, "positions": {}, "stops": {}, "now_ms": now_ms}
    for d in sorted(set(DEXES) | {_dex(c) for c in coins}):
        q = {"user": address, **({"dex": d} if d else {})}
        try:
            state, orders = post({"type": "clearinghouseState", **q}), post({"type": "frontendOpenOrders", **q})
            usable = D(str(state["withdrawable"]))
            rows = [r["position"] for r in state.get("assetPositions") or ()]
        except Exception:                               # noqa: BLE001 — unread: said, never zero
            k = kept.get(d) or {}
            out["dexes"][d] = {"read": False, "usable": D(k["usable"]) if k.get("usable") is not None else None,
                               "at_ms": k.get("at_ms")}
            continue
        out["dexes"][d] = {"read": True, "usable": usable, "at_ms": now_ms}
        kept[d] = {"usable": str(usable), "at_ms": now_ms}
        for p in rows:
            out["positions"][p["coin"]] = {"size": D(str(p["szi"])), "entry": D(str(p["entryPx"]))}
        for o in orders:
            if is_stop(o):
                out["stops"].setdefault(o["coin"], []).append({"px": D(str(o["triggerPx"])), "sz": D(str(o["sz"]))})
    if path:
        try:
            path.write_text(json.dumps(kept))
        except OSError:
            pass
    return out


def is_stop(o: dict) -> bool:
    """A STOP THAT RESTS, as Hyperliquid states its order (review, 2026-10-18): a reduce-only trigger whose type is a
    stop — « Stop Market », « Stop Limit » —, never a take-profit trigger."""
    return bool(o.get("isTrigger") and o.get("reduceOnly") and str(o.get("orderType") or "").startswith("Stop"))


def covered(position: dict, stops) -> "tuple[D, D]":
    """« At the stops » of one position BY WHAT ITS STOPS REALLY COVER (review, 2026-10-18): each resting stop counts for
    its own quantity, at most what remains open — side × covered × (stop − entry) —; returns (that sum, the quantity no
    stop covers). No stop: (0, the whole size)."""
    left, total = abs(position["size"]), D(0)
    side = D(1) if position["size"] > 0 else D(-1)
    for s in sorted(stops or (), key=lambda x: -x["sz"]):
        part = min(s["sz"], left)
        total += side * part * (s["px"] - position["entry"])
        left -= part
    return total, left


def at_the_stop(position: dict, stop) -> D:
    """§1 « At the stops », one position: side × quantity × (stop − entry) — the signed size carries the side; a long's
    stop above its entry protects a gain (positive)."""
    return position["size"] * (D(str(stop)) - position["entry"])


def to_the_stop(position: dict, stop, mark) -> D:
    """§1 « To the stop »: side × quantity × (stop − price now) — negative while the stop is on its side of the price."""
    return position["size"] * (D(str(stop)) - D(str(mark)))


def _resting_stop(b: dict, coin: str):
    """The stop that rests for the coin — the one covering the most if several —, or None."""
    xs = b["stops"].get(coin) or []
    return max(xs, key=lambda x: x["sz"])["px"] if xs else None


def _amber(text: str) -> str:
    return f'<em class="amb">{h(text)}</em>'


def _when(at_ms: int, now_ms: "int | None") -> str:
    """« 15:27 » on the day, « Sat 15:27 » before, in Paris."""
    from datetime import datetime, timezone
    at = datetime.fromtimestamp(at_ms / 1000, timezone.utc).astimezone(ui.PARIS)
    same = now_ms is not None and at.date() == datetime.fromtimestamp(now_ms / 1000, timezone.utc).astimezone(ui.PARIS).date()
    return at.strftime("%H:%M" if same else "%a %H:%M")


def orders_at_stops(orders) -> D:
    """« AT THE STOPS » OF THE ORDERS IF FILLED (M3, lot P4): side × the quantity still to fill × (stop − its price) —
    an order not filled yet risks this once filled, its stop placed at the fill."""
    total = D(0)
    for o in orders:
        side = D(-1) if o["fiche"].get("direction") == "short" else D(1)
        total += side * (o["qty"] - o["filled"]) * (D(str(o["fiche"]["initial_stop"])) - o["px"])
    return total


def orders_section(orders, now_ms: int) -> str:
    """POSITIONS › ORDERS (M3, lot P4; restitution 35 §3): under the positions, one row per prepared entry authorised
    and not ended — facts only: its state, its size and price, the margin it holds, its one deadline —, each opening
    its trade's page; nothing when there is none."""
    from . import prepared, trade_view
    if not orders:
        return ""
    q = lambda x: f"{x.normalize():f}"                                              # noqa: E731
    rows = []
    for o in orders:
        f = o["fiche"]
        coin, w = f["instrument"], f.get("wait") or {}
        held = f" · {money(o['margin']).lstrip('+')} held" if o.get("margin") is not None else ""
        #: ITS MODE AND ITS PRICE READABLE (independent review, 2026-10-20): a limit at its price, at once within its cap
        how = (f"limit {price_text(o['px'])}" if o["fiche"].get("limit_order") or w.get("order")
               else f"{'≥' if ui.is_short(o['fiche']) else '≤'} {price_text(o['px'])} at once")
        from .trade_view import trigger_words
        after = f" · after {trigger_words(w, price_text)}" if w else ""
        #: WHAT IS AWAITED (the four journeys' review, 2026-10-29): a wait its trigger, a limit from Confirm its placing
        what = {prepared.PREPARED: f"Waiting · {how}{after}" if w else f"Being placed · {how}",
                prepared.SENDING: f"Sending · {how}",
                prepared.RESTING: f"Resting · {how} · {q(o['qty'])} {ui.short(coin)}{held}",
                prepared.PARTLY: f"Resting · {how} · {q(o['qty'] - o['filled'])} of {q(o['qty'])} left{held}"}[o["state"]]
        until = f" · until {trade_view.until_text(o['until_ms'], now_ms)}" if o["until_ms"] else ""
        href = ui.page_href(f)
        rows.append(f'<a class="row" href="{h(href)}" data-coin="{h(coin)}">{ui.logo(coin)}<div class="mid">'
                    f'<div class="name">{h(ui.short(coin))}{ui.side_pill(f)}</div>'
                    #: its facts on every width — a desktop row has no column for them
                    f'<div class="sub" style="display:block">{h(what + until)}</div></div></a>')
    return f'<div class="lh"><span>Orders · {len(orders)}</span><span></span></div>' + "".join(rows)


def _risk_cards(held, b, marks=None, orders=()) -> str:
    """« At the stops » — the signed sum over the positions whose stop rests, those without one counted apart, those
    unread said —, the exposure Long and Short; and « Usable », ONE LINE PER DEX, each amount named by its DEX: a read
    failed says « Last read » with its value and its hour — never an amount read as today's —, none ever read says it
    is not available (§1; UX 1, Vincent 2026-10-18)."""
    total, counted, without, partly, unread = D(0), 0, 0, 0, 0
    exposure = {1: D(0), -1: D(0)}
    for f in held:
        coin = f["instrument"]
        pos, stops = b["positions"].get(coin), b["stops"].get(coin)
        if not b["dexes"].get(_dex(coin), {}).get("read"):
            unread += 1
        elif pos is None or not stops:
            without += 1
        else:
            at, left = covered(pos, stops)
            total, counted, partly = total + at, counted + 1, partly + (1 if left > 0 else 0)
        if pos is not None:
            px = D(str((marks or {}).get(coin) or pos["entry"]))
            exposure[1 if pos["size"] > 0 else -1] += abs(pos["size"]) * px
    n = len(held)
    tail = [f"{n} position{'s' if n != 1 else ''}"]
    tail += [_amber(f"{without} without a stop")] if without else []
    tail += [_amber(f"{partly} partly protected")] if partly else []
    tail += [_amber(f"{unread} not read")] if unread else []
    #: THE ORDERS IF FILLED (M3, lot P4): apart from what rests at the stops now
    tail += [h(f"orders {money(orders_at_stops(orders))} if filled")] if orders else []
    value = (f'<b class="{"neg" if total < 0 else "pos" if total > 0 else ""}">{h(money(total))}</b>' if counted
             else f'<b class="{"amb" if unread or without else ""}">{"—" if unread or without else h(money(D(0)))}</b>')
    sides = ('<div class="sides"><span class="amb">Long and Short not read</span></div>' if unread else
             f'<div class="sides"><span>Long <b>{h(money(exposure[1]).lstrip("+"))}</b></span>'
             f'<span>Short <b>{h(money(exposure[-1]).lstrip("+"))}</b></span></div>')
    risk = (f'<div class="acct risk"><div><i>At the stops</i>{value}</div><span>{" · ".join(tail)}</span>{sides}</div>')

    def dex_line(d, x):
        word = DEX_WORDS.get(d, d)
        if x["read"]:
            amount = f'<b>{h(money(x["usable"]).lstrip("+"))}</b>'
        elif x["usable"] is not None and x["at_ms"]:
            amount = (f'<b class="amb">Last read {h(money(x["usable"]).lstrip("+"))} · '
                      f'{h(_when(x["at_ms"], b.get("now_ms")))}</b>')
        else:
            amount = '<b class="amb">Not available</b>'
        return f'<div class="dexl{" main" if not d else ""}"><span>{h(word)}</span>{amount}</div>'
    lines = "".join(dex_line(d, x) for d, x in sorted(b["dexes"].items()))
    #: THE MARGIN THE ORDERS HOLD OR ENGAGE (M3, lot P4), from their confirmed figures — not usable
    held_m = sum((o["margin"] for o in orders if o.get("margin") is not None), D(0))
    lines += (f'<div class="dexl"><span>In orders</span><b>{h(money(held_m).lstrip("+"))}</b></div>'
              if orders else "")
    return risk + f'<div class="acct usable"><i>Usable</i>{lines}</div>'


def positions_body(fiches, *, marks, capture, book=None, orders=(), now_ms=None) -> str:
    """POSITIONS. Given `book` (`book()`, swing trader experience mandate, lot 2): « At the stops » and « Usable » first,
    each row its « to the stop » — « no stop resting » in amber —, and on a desktop Stop, At the stop and To the
    stop; without, as before."""
    ctx = (capture or {}).get("ctx", {})
    held = sorted((f for f in fiches if ui.is_open(f)), key=lambda x: x["execution"]["declared"]["at"])
    #: A PART FILLED IS A POSITION (M3, lot P4): listed and counted with the positions (`prepared.held`), its rest an order
    body = '<div class="ptitle">Positions</div>' + (_risk_cards(held, book, marks, orders) if book is not None else "")
    body += f'<div class="lh{" m" if book is not None else ""}"><span>Asset · 24h volume</span><span>Price · PnL</span></div>'
    if book is not None:
        body += ('<div class="lh d"><span class="grow">Asset</span><span class="col">24h vol</span>'
                 '<span class="col">Last price</span><span class="col">Target</span><span class="col">PnL</span>'
                 '<span class="col">Stop</span><span class="col">At the stop</span><span class="col">To the stop</span></div>')
    for f in held:
        coin = f["instrument"]
        mark = marks.get(coin)
        change = ui.change_pct(f, mark)
        price = price_text(mark) if mark is not None else "price unavailable"
        volume = ui.volume_text(ctx[coin][4]) if coin in ctx else ""
        figure = "—" if change is None else market.pct_text(change, "0.01")
        fig_class = "pos" if change and change > 0 else "neg" if change and change < 0 else ""
        extra, sub = None, None
        if book is not None:
            pos, stop = book["positions"].get(coin), _resting_stop(book, coin)
            read = book["dexes"].get(_dex(coin), {}).get("read")
            at = covered(pos, book["stops"].get(coin))[0] if read and pos and stop is not None else None
            to = to_the_stop(pos, stop, mark) if at is not None and mark is not None else None
            if not read:
                sub = _amber("stop not read")
            elif stop is None:
                sub = _amber("no stop resting")
            else:
                sub = h(f"{money(to)} to the stop") if to is not None else h(f"stop {price_text(stop)}")
            cell = lambda x: (f'<span class="col {"neg" if x < 0 else "pos" if x > 0 else ""}">{h(money(x))}</span>'
                              if x is not None else '<span class="col"></span>')
            extra = (ui._cols(f, "position", price=price, volume=volume, figure=figure, fig_class=fig_class)
                     + f'<span class="col">{h(price_text(stop)) if stop is not None else _amber("none")}</span>'
                     + cell(at) + cell(to))
        body += ui._row(f, "position", price=price, volume=volume, figure=figure, fig_class=fig_class,
                        grey=False, href=ui.page_href(f), net=market.net_tag(), extra_cols=extra, sub_html=sub)
    if not held:
        body += '<div class="empty">No position open.</div>'
    body += orders_section(orders, now_ms if now_ms is not None else ms_now())
    #: EIGHT COLUMNS ON A DESKTOP (lot 2): narrower, the status left to the row's own « Open »
    return f'<div class="posx">{body}</div>' if book is not None else body


# -- Journal -----------------------------------------------------------------------------

def closed_trades(fiches, *, summary, closes, nets=None) -> list:
    """EVERY CLOSED TRADE, newest first — a recommendation's as a Momentum plan's (2026-10-13): `(close instant,
    the trade's view, P&L in dollars, R or None)`, as the trader measured them — or, given `nets` ({intention:
    `net_of`}), NET after fills, fees and the funding really paid (swing product mandate, lot 4), None when unknown.
    The Journal and Performance read this one list."""
    out = []
    for f in fiches:
        for v in market.trade_views(f):
            intention = v["approval"]["intention_id"]
            t = summary.get(intention) or {}
            if t.get("closed"):
                at = closes.get(intention) or 0
                if nets is None:
                    out.append((at, v, D(t["closed"]["pnl_usd"]), t["closed"].get("r")))
                else:
                    n = nets.get(intention) or {}
                    out.append((at, v, n.get("net_usd"), n.get("r_net")))
    return sorted(out, key=lambda x: -x[0])


def reference_net(f) -> "tuple | None":
    """A PLAN NOT TAKEN, NET (lot 4): `(net, R net, False)` from its ended reference follow (`follow.py`, taker fees
    and every hour of funding), `(None, None, False)` while incomplete — shown « — », never the gross; None
    without an exit."""
    res = f.get("result") or {}
    if not (res.get("exit") or {}).get("price"):
        return None
    if res.get("state") == "final" and res.get("net_usd") is not None:
        return (D(str(res["net_usd"])), D(str(res["final_r_net"])) if res.get("final_r_net") is not None else None,
                False)
    return None, None, False


def reference_rows(fiches) -> list:
    """THE REFERENCE READING (swing product mandate, lot 4): every plan whose reference follow has ended, taken or
    not, with its net — `follow.py`'s, after taker fees and the funding of every hour — or None while incomplete."""
    out = []
    for f in fiches:
        res = f.get("result") or {}
        if not (res.get("exit") or {}).get("price"):
            continue
        known = res.get("state") == "final" and res.get("net_usd") is not None
        out.append({"strategy": ui.strategy_name(f), "usd": D(str(res["net_usd"])) if known else None,
                    "r": D(str(res["final_r_net"])) if known and res.get("final_r_net") is not None else None})
    return out


def _card(label, total, n, word, r_sum, incomplete=False, unknown=0):
    """A sum over the known outcomes only; none known: « — », never zero."""
    if total is None:
        #: NONE AT ALL IS NOT AN OUTCOME UNKNOWN (UX 1 screens: a strategy's chip without a trade)
        return (f'<div class="acct"><div><i>{label}</i><b>—</b></div>'
                f'<span>{n} {word}{"s" if n != 1 else ""}{" · outcome unknown" if n else ""}</span></div>')
    cls = "neg" if total < 0 else "pos" if total > 0 else ""
    return (f'<div class="acct"><div><i>{label}</i><b class="{cls}">{money(total)}</b></div>'
            f'<span>{n} {word}{"s" if n != 1 else ""} · {market.r_text(r_sum)}'
            f'{" · incomplete" if incomplete else ""}{f" · {unknown} unknown" if unknown else ""}</span></div>')


def _realized(taken, label="Realized P&amp;L") -> str:
    """The realized P&L card of these closed trades; a net unknown counted apart, never as zero."""
    known = [x for x in taken if x[2] is not None]
    return _card(label, sum((x[2] for x in known), D(0)) if known else None, len(taken), "trade",
                 sum((D(str(x[3])) for x in known if x[3] is not None), D(0)), unknown=len(taken) - len(known))


RULE_EXITS = {"thesis exit": "Thesis exit", "time exit": "Time exit"}


def _outcome(summary, f) -> "str | None":
    return ((summary.get((f.get("approval") or {}).get("intention_id")) or {}).get("closed") or {}).get("outcome")


#: THE EXIT'S MOTIF IN THE JOURNAL'S WORDS (swing trader experience mandate, lot 2), from the trader's outcome
MOTIFS = {"target": "Target", "stop": "Stop", "trailing stop": "Stop", "stop crossed before protection": "Stop",
          "thesis exit": "Thesis exit", "time exit": "Time exit", "closed by you": "By you",
          "cross margin": "Margin", "liquidation too close": "Margin"}


def motif(summary, f) -> "str | None":
    """« Target », « Stop », « Thesis exit », « Time exit », « By you », « Margin »; an outcome not known, as written."""
    out = _outcome(summary, f)
    return MOTIFS.get(out) or (out.capitalize() if out else None)


def version_of(f) -> "int | None":
    """The strategy's version that made the trade: a recommendation's record names it; a former Momentum plan's is
    the strategies' v6, which Momentum's own engine ran (`record.IN_SERVICE_VERSION`)."""
    from .record import IN_SERVICE_VERSION
    if f.get("origin") == "manual":                     # a manual trade: no strategy, no version (§1.6)
        return None
    if f.get("strategy") is not None:                   # a recommendation: its record's version, or none said
        got = f["strategy"].get("version")
        return None if got is None else int(got)
    return IN_SERVICE_VERSION                           # a former Momentum plan (`ui.strategy_name`)


def held_for(start_ms, end_ms) -> str:
    """A trade's duration, short: « 40 min », « 5 h », « 3 d »."""
    m = max(0, int(end_ms) - int(start_ms)) // 60_000
    if m < 60:
        return f"{m} min"
    return f"{m // 60} h" if m < 24 * 60 else f"{round(m / (24 * 60))} d"


def _entered_ms(summary, f) -> "int | None":
    return ((summary.get((f.get("approval") or {}).get("intention_id")) or {}).get("entry") or {}).get("at_ms")


#: THE STRATEGY'S CHIPS (swing trader experience mandate, D4): « All » by default, then each strategy of the list
CHIPS_JS = ('<script>(function(){var c=document.querySelectorAll(".chips .ch");c.forEach(function(x){'
            'x.addEventListener("click",function(){c.forEach(function(y){y.classList.toggle("on",y===x);});var k=x.dataset.k;'
            'document.querySelectorAll("[data-chip]").forEach(function(v){v.hidden=v.dataset.chip!==k;});'
            #: A ROW IS A FLEX BOX, which `hidden` does not hide: its own style
            'document.querySelectorAll("[data-strategy]").forEach(function(v){v.style.display=k!=="all"&&v.dataset.strategy!==k?"none":"";});'
            '});});})();</script>')


def _chips(names) -> str:
    if len(names) < 2:
        return ""
    return ('<div class="chips"><button class="ch on" type="button" data-k="all">All</button>'
            + "".join(f'<button class="ch" type="button" data-k="{h(n)}">{h(n)}</button>' for n in names) + "</div>")


def journal_body(fiches, *, summary, closes, nets=None) -> str:
    """Taken by default, Not taken beside it — the same figures on both. Given `nets`, each trade NET, its
    strategy named on its line (swing product mandate, lot 4). EACH LINE ITS MOTIF, ITS VERSION AND ITS DURATION, and
    the strategy's chips over both views, « All » by default (swing trader experience mandate, lot 2, D4)."""
    taken, not_taken = closed_trades(fiches, summary=summary, closes=closes, nets=nets), []
    for f in fiches:
        if f["status"] == "closed" and f["execution"]["state"] == "not entered" \
                and not f.get("trades"):
            #: NET SINCE LOT 4 (Vincent, 2026-10-14, « ok sur tout »): the follow's net, « — » while incomplete
            not_taken.append((market.ended_at(f), f, market.reference_outcome(f) if nets is None
                              else reference_net(f)))
    not_taken.sort(key=lambda x: -x[0])
    card = _card

    def said(f, at) -> str:
        """« Close long · Target · Pullback in a trend v1 · 3 d · 18 Oct » — the side said once, by « Close long »."""
        m, v, start = motif(summary, f), version_of(f), _entered_ms(summary, f)
        name = re.sub(r" · (Long|Short)$", "", ui.strategy_name(f))
        #: TWO LINES (UX 1, Vincent 2026-10-18): the trade — side, motif, strategy and version —, then its time
        what = " · ".join(x for x in (market.close_word(f), m,
                                      (name + (f" v{v}" if v is not None else "")) if nets is not None else None) if x)
        when_ = " · ".join(x for x in (held_for(start, at) if start is not None and at else None,
                                       market._day(at) if at else None) if x)
        return what, when_
    rows_t = "".join(
        f'<a class="row ledger" href="{h(f["href"])}" data-strategy="{h(ui.strategy_name(f))}">{ui.logo(f["instrument"])}'
        f'<div class="mid"><div class="name">{ui.name(f["instrument"])}</div><div class="sub">{h(said(f, at)[0])}</div>'
        f'<div class="sub">{h(said(f, at)[1])}</div></div><div class="end"><div class="px '
        f'{"sec" if pnl is None else "neg" if pnl < 0 else "pos"}">'
        f'{h(money(pnl)) if pnl is not None else "—"}</div><div class="fig sec">'
        f'{h(market.r_text(r)) if r is not None else ""}</div></div></a>'
        for at, f, pnl, r in taken) or '<div class="empty">No trade closed yet.</div>'
    #: A PLAN NOT TAKEN OPENS ITS PAGE when it was sent with a number (2026-10-07)
    open_ = lambda f: (f'<a class="row ledger" href="{h(ui.page_href(f))}" data-strategy="{h(ui.strategy_name(f))}">'
                       if (f.get("approval") or {}).get("number")
                       else f'<div class="row ledger" data-strategy="{h(ui.strategy_name(f))}">')
    close_ = lambda f: "</a>" if (f.get("approval") or {}).get("number") else "</div>"
    rows_n = "".join(
        f'{open_(f)}{ui.logo(f["instrument"])}<div class="mid"><div class="name">{ui.name(f["instrument"])}</div>'
        f'<div class="sub">{"Stop crossed" if (f.get("entry_window") or {}).get("state") == "invalidated" else "Plan ended"}'
        f' · {h(market._day(end))}</div></div><div class="end">'
        f'<div class="px {"neg" if ref and ref[0] is not None and ref[0] < 0 else "pos" if ref and ref[0] is not None and ref[0] > 0 else "sec"}">'
        f'{h(money(ref[0])) if ref and ref[0] is not None else "—"}</div><div class="fig sec">'
        f'{h(market.r_text(ref[1])) if ref and ref[1] is not None else ""}{" · incomplete" if ref and ref[2] else ""}'
        f'</div></div>{close_(f)}'
        for end, f, ref in not_taken) or '<div class="empty">No plan ended without a trade.</div>'
    def cards(taken, not_taken):
        refs = [x[2] for x in not_taken if x[2]]
        t_card = _realized(taken, "Net P&amp;L" if nets is not None else "Realized P&amp;L")
        if nets is None:
            n_card = card("Reference P&amp;L", sum((r[0] for r in refs), D(0)) if refs else None, len(not_taken), "plan",
                          sum((r[1] for r in refs if r[1] is not None), D(0)), any(r[2] for r in refs),
                          unknown=len(not_taken) - len(refs))
        else:
            known = [r for r in refs if r[0] is not None]
            n_card = card("Reference · net", sum((r[0] for r in known), D(0)) if known else None, len(not_taken),
                          "plan", sum((r[1] for r in known if r[1] is not None), D(0)), unknown=len(not_taken) - len(known))
        return t_card, n_card
    t_card, n_card = cards(taken, not_taken)
    names = sorted({ui.strategy_name(x[1]) for x in taken} | {ui.strategy_name(x[1]) for x in not_taken})
    if len(names) >= 2:
        #: EACH CHIP ITS OWN TOTALS, « All » shown first
        both = {"all": (t_card, n_card)} | {n: cards([x for x in taken if ui.strategy_name(x[1]) == n],
                                                     [x for x in not_taken if ui.strategy_name(x[1]) == n]) for n in names}
        t_card = "".join(f'<div data-chip="{h(k)}"{"" if k == "all" else " hidden"}>{v[0]}</div>' for k, v in both.items())
        n_card = "".join(f'<div data-chip="{h(k)}"{"" if k == "all" else " hidden"}>{v[1]}</div>' for k, v in both.items())
    js = ('<script>(function(){var b=document.querySelectorAll(".jseg .sg");b.forEach(function(x){'
          'x.addEventListener("click",function(){b.forEach(function(y){y.classList.toggle("sgon",y===x);});'
          'document.querySelectorAll("[data-view]").forEach(function(v){v.hidden=v.dataset.view!==x.dataset.v;});});});})();'
          '</script>')
    return ('<div class="ptitle">Journal</div><div class="jseg"><button class="sg sgon" type="button" data-v="taken">Taken'
            '</button><button class="sg" type="button" data-v="not">Not taken</button></div>' + _chips(names)
            + f'<div data-view="taken">{t_card}<div class="lh"><span>Asset · Close</span><span>P&amp;L</span></div>{rows_t}</div>'
            f'<div data-view="not" hidden>{n_card}<div class="lh"><span>Asset · End</span><span>P&amp;L</span></div>{rows_n}</div>'
            + js + (CHIPS_JS if len(names) >= 2 else ""))


# -- Performance -------------------------------------------------------------------------

def performance_body(fiches, *, summary, closes, positions, nets=None) -> str:
    if nets is not None:
        return performance_net(fiches, summary=summary, closes=closes, positions=positions, nets=nets)
    return _performance_gross(fiches, summary=summary, closes=closes, positions=positions)


def worst_run(rs) -> "D | None":
    """THE WORST RUN (swing trader experience mandate §2, lot 2): the most negative sum of consecutive R, in R, in the
    trades' order; None when no run loses."""
    worst, run = D(0), D(0)
    for r in rs:
        run = min(D(0), run + D(str(r)))
        worst = min(worst, run)
    return worst if worst < 0 else None


def execution(f, summary) -> dict:
    """THE TWO MEASURES OF AN ENTRY (§1), over the initial risk, « positive = better for the trader »: since signal =
    side × (signal − limit) ÷ |fill − initial stop|, limit → fill = side × (limit − fill) ÷ the same — the quantity
    cancels out. None where a price is not recorded: the signal's from lot 3 on (« — » before)."""
    t = summary.get((f.get("approval") or {}).get("intention_id")) or {}
    fill, limit = (t.get("entry") or {}).get("avg"), t.get("limit")
    if fill is None or limit is None:
        return {"since_signal": None, "limit_fill": None}
    side = D(-1) if ui.is_short(f) else D(1)
    fill, limit = D(str(fill)), D(str(limit))
    risk = abs(fill - D(str(f["initial_stop"])))
    if not risk:
        return {"since_signal": None, "limit_fill": None}
    signal = (f.get("rec_signal") or {}).get("signal_price")
    return {"since_signal": None if signal is None else side * (D(str(signal)) - limit) / risk,
            "limit_fill": side * (limit - fill) / risk}


def entry_execution(f, summary) -> dict:
    """The closed trade's Signal, Limit and Fill with its two measures (`execution`); a price not recorded is None."""
    t = summary.get((f.get("approval") or {}).get("intention_id")) or {}
    return dict(execution(f, summary), signal=(f.get("rec_signal") or {}).get("signal_price"), limit=t.get("limit"),
                fill=(t.get("entry") or {}).get("avg"))


def r2(x) -> str:
    """An execution's measure in R, to the hundredth — a few hundredths are its whole size: « +0.03R », « −0.07R »."""
    x = D(str(x)).quantize(D("0.01"))
    return f'{"+" if x > 0 else "−" if x < 0 else ""}{abs(x)}R'


def _mean(xs) -> "D | None":
    return sum(xs, D(0)) / len(xs) if xs else None


def _execution_card(trades_, summary) -> str:
    """« Execution » in two lines, each its label and its value: the mean « since signal » and the mean « limit →
    fill », with the number of fills measured (2bis: two lines, UX 1)."""
    ms_ = [execution(f, summary) for f in trades_]
    since = [m["since_signal"] for m in ms_ if m["since_signal"] is not None]
    fill = [m["limit_fill"] for m in ms_ if m["limit_fill"] is not None]
    line = lambda label, v, tail="": (f'<div class="xl"><i>{label}</i><b>{h(r2(v)) if v is not None else "—"}'
                                       f'</b>{tail}</div>')
    return ('<div class="acct exec"><div class="xs"><i class="xt">Execution</i>'
            + line("Since signal", _mean(since))
            + line("Limit → fill", _mean(fill), f'<span>{len(fill)} fill{"s" if len(fill) != 1 else ""}</span>')
            + "</div></div>")


def _version_rows(name, taken, summary) -> str:
    """ONE LINE PER VERSION of a strategy (§2): « v1 », the net and the count beside, « avg xR · worst run −yR ·
    Target 3 · Stop 2 » under."""
    by = {}
    for x in taken:
        #: « MANUAL » HAS NO VERSION (manual trade process mandate §1.6): its group alone, no version line
        if ui.strategy_name(x[1]) == name and x[1].get("origin") != "manual":
            by.setdefault(version_of(x[1]), []).append(x)
    out = ""
    for v, xs in sorted(by.items(), key=lambda kv: -(kv[0] or 0)):
        xs = sorted(xs, key=lambda x: x[0])
        rs = [D(str(x[3])) for x in xs if x[3] is not None]
        known = [x[2] for x in xs if x[2] is not None]
        net = sum(known, D(0)) if known else None
        motifs = {}
        for x in xs:
            m = motif(summary, x[1])
            if m:
                motifs[m] = motifs.get(m, 0) + 1
        avg, worst = _mean(rs), worst_run(rs)
        sub = " · ".join(([f"avg {market.r_text(avg)}"] if avg is not None else [])
                         + ([f"worst run {market.r_text(worst)}"] if worst is not None else [])
                         + [f"{k} {n}" for k, n in sorted(motifs.items(), key=lambda kv: (-kv[1], kv[0]))])
        out += (f'<div class="row ledger vrow"><div class="mid"><div class="name">{"v" + str(v) if v is not None else "—"}</div>'
                f'<div class="sub">{h(sub)}</div></div><div class="end"><div class="px '
                f'{"sec" if net is None or net == 0 else "neg" if net < 0 else "pos"}">{h(money(net)) if net is not None else "—"}'
                f'</div><div class="fig sec">{len(xs)} trade{"s" if len(xs) != 1 else ""}</div></div></div>')
    return out


def performance_net(fiches, *, summary, closes, positions, nets) -> str:
    """PERFORMANCE NET, PER STRATEGY AND FOR THE PORTFOLIO (swing product mandate, revision 4, lot 4): two readings
    never summed — the trades executed, net after fills, fees and the funding really paid, and the reference plans
    followed, net after taker fees and funding —, the count beside every total; the win rate of the executed; the
    positions open now. No threshold: a few trades never make a strategy a winner."""
    from . import ledger
    taken = closed_trades(fiches, summary=summary, closes=closes, nets=nets)
    executed = [{"strategy": ui.strategy_name(x[1]), "usd": x[2], "r": None if x[3] is None else D(str(x[3]))}
                for x in taken]
    got = ledger.readings(executed=executed, reference=reference_rows(fiches))
    held = sum(1 for f in positions if ui.is_open(f))
    ex, ref = got["executed"]["portfolio"], got["reference"]["portfolio"]
    won, lost = ex["won"], ex["n"] - ex["unknown"] - ex["won"]

    def card(label, t, word):
        v = t["usd"]
        cls = "" if v is None or v == 0 else "neg" if v < 0 else "pos"
        return (f'<div class="acct"><div><i>{label}</i><b class="{cls}">{"—" if v is None else money(v)}</b></div>'
                f'<span>{h(ledger.count_text(t, word))}</span></div>')
    #: THE ORDER OF THE ANSWER (UX 1, Vincent 2026-10-18): the executed net and a compact summary, then the strategies
    #: and their versions, then how the entries were made and the reference — its scope and its coverage said
    ex_card = card("Executed · net", ex, "trade").replace(
        "</span></div>", f" · {won} won · {lost} lost · {held} open</span></div>", 1).replace(
        '<div class="acct">', '<div class="acct stack">', 1)
    body = ('<div class="ptitle">Performance</div>' + ex_card
            + '<div class="lh"><span>Strategy · Reference</span><span>Executed</span></div>')
    names = sorted(set(got["executed"]["by_strategy"]) | set(got["reference"]["by_strategy"]),
                   key=lambda k: (-got["executed"]["by_strategy"].get(k, {"n": 0})["n"], k))
    none = {"usd": None, "r": None, "n": 0, "unknown": 0, "won": 0}
    for name in names:
        e = got["executed"]["by_strategy"].get(name, none)
        r = got["reference"]["by_strategy"].get(name, none)
        ref_text = ("Reference " + (money(r["usd"]) + " · " if r["usd"] is not None else "— · ")
                    + f'{r["n"] - r["unknown"]} of {r["n"]} plans known') if r["n"] else "No reference"
        v = e["usd"]
        body += (f'<div class="row ledger"><div class="mid"><div class="name">{h(name)}</div>'
                 f'<div class="sub">{h(ref_text)}</div></div>'
                 f'<div class="end"><div class="px {"sec" if v is None else "neg" if v < 0 else "pos" if v > 0 else "sec"}">'
                 f'{h(money(v)) if v is not None else "—"}</div><div class="fig sec">{h(ledger.count_text(e, "trade"))}'
                 f'</div></div></div>' + _version_rows(name, taken, summary))
    if not names:
        body += '<div class="empty">No trade closed yet.</div>'
    #: THEN HOW THE ENTRIES WERE MADE, AND THE REFERENCE, second: its scope (the strategies it follows) and how much
    #: of it is known — never read as a total beside the trades executed
    scope = " · ".join(sorted(got["reference"]["by_strategy"]))
    known = ref["n"] - ref["unknown"]
    body += _execution_card([x[1] for x in taken], summary)
    body += (f'<div class="acct stack ref"><div><i>Reference · net</i><b class="{"" if ref["usd"] is None or ref["usd"] == 0 else "neg" if ref["usd"] < 0 else "pos"}">'
             f'{"—" if ref["usd"] is None else money(ref["usd"])}</b></div><span>'
             + h(" · ".join(x for x in (scope, f"{known} of {ref['n']} plans known",
                                       market.r_text(ref["r"]) if ref["r"] is not None and known else None) if x))
             + "</span></div>")
    return body


def _performance_gross(fiches, *, summary, closes, positions) -> str:
    """PERFORMANCE IN THE CURRENT DESIGN (Vincent, 2026-10-13): the Journal's closed trades (`closed_trades`, one
    source) — their realized P&L in dollars and R, their win rate —, the positions open now (`positions`, as
    Positions lists them), and the closed trades split by strategy."""
    taken = closed_trades(fiches, summary=summary, closes=closes)
    held = sum(1 for f in positions if ui.is_open(f))
    won = sum(1 for x in taken if x[2] > 0)
    rate = f"{round(100 * won / len(taken))} %" if taken else "—"
    body = ('<div class="ptitle">Performance</div>' + _realized(taken)
            + f'<div class="acct"><div><i>Win rate</i><b>{rate}</b></div>'
              f'<span>{won} won · {len(taken) - won} lost</span></div>'
            + f'<div class="acct"><div><i>Open</i><b>{held}</b></div>'
              f'<span>{"position" if held == 1 else "positions"}</span></div>'
            + '<div class="lh"><span>Strategy · Trades</span><span>P&amp;L</span></div>')
    by = {}
    for x in taken:
        by.setdefault(ui.strategy_name(x[1]), []).append(x)
    for name, xs in sorted(by.items(), key=lambda kv: -len(kv[1])):
        pnl = sum((x[2] for x in xs), D(0))
        r = sum((D(str(x[3])) for x in xs if x[3] is not None), D(0))
        n, w = len(xs), sum(1 for x in xs if x[2] > 0)
        body += (f'<div class="row ledger"><div class="mid"><div class="name">{h(name)}</div>'
                 f'<div class="sub">{n} trade{"s" if n != 1 else ""} · {round(100 * w / n)} % won</div></div>'
                 f'<div class="end"><div class="px {"neg" if pnl < 0 else "pos" if pnl > 0 else "sec"}">'
                 f'{h(money(pnl))}</div><div class="fig sec">{h(market.r_text(r))}</div></div></div>')
    if not taken:
        body += '<div class="empty">No trade closed yet.</div>'
    return body


# -- Trade and Order -----------------------------------------------------------------------

def _head(coin, back, f=None) -> str:
    return market.head(coin, None, back=back, strategy=ui.strategy_name(f) if f else "").replace(f'<div class="end">{ui.skeleton("div", cls="px", attrs=" data-px")}</div>', "")


def trade_page(f, *, orders, known, candles, marks, closed_info, top=None, capture=None, oi_24h=None,
               funding_rows=None, summary=None) -> str:
    """ONE CLOSED TRADE, in the template of the plan and the position (Vincent,
    2026-10-07): the chart framed on its period with its entry, stop and Target, then
    the trade block — frozen at its entry, its exit the one Testnet filled."""
    from . import web
    coin, facts = f["instrument"], trade_facts(f, orders, known)
    pos = web.position(f, marks.get(coin))
    pnl, r = D(closed_info["pnl_usd"]), closed_info.get("r")
    p = (chart.closed(chart.payload(f, candles, mode="post"), exit_ms=facts["exit_ms"])
         if candles and facts["exit_ms"] else None)
    if p:
        p = dict(p, dec=chart.price_decimals(pos["entry"]),
                 held=[{"price": float(pos["entry"]), "title": "Entry", "color": "#58a6ff"},
                       {"price": float(pos["stop"]), "title": "Stop", "color": "#ef5350"},
                       {"price": float(f["target"]["price"]), "title": "Target", "color": "#26a69a"}])
    sale = [o for o in orders if o.get("intent") == "take_profit"]
    if top is not None and f.get("rec_signal") is not None:
        #: A CLOSED RECOMMENDATION'S PAGE, v6 (Vincent, 2026-10-13)
        from . import trade_view
        if p:
            trig = chart.trigger_payload(f["rec_signal"].get("trigger"), short=ui.is_short(f))
            #: THE SIGNAL'S TIMEFRAME FIRST, in every state (Vincent, 2026-10-13: PYTH #76's divergence is Daily)
            p = dict(p, open_tf=(top.get("sig") or {}).get("chart_tf") or "4h", trigger=trig,
                     abc=(trig or {}).get("abc") or p["abc"],
                     **({"abc_tf_s": trig["abc_tf_s"]} if (trig or {}).get("abc_tf_s") else {}),
                     cvd=trade_view.cvd_param(top))
        values = (capture or {}).get("ctx", {}).get(coin)
        body = trade_view.closed_page(
            f, top=top, p=p, size=D(str(pos["size"])), entry=D(str(pos["entry"])), exit_=facts["exit"],
            stop=D(str(pos["stop"])), fees=facts["fees"], outcome=closed_info.get("outcome") or "exit", pnl=pnl, r=r,
            opened_ms=ms(f["execution"]["declared"]["at"]), closed_ms=facts["exit_ms"], capture=capture,
            perps=market.perps(values, before=(oi_24h or {}).get(coin)),
            net=net_of(f, orders, known, funding_rows), execution=entry_execution(f, summary or {}))
        return ui.shell(f"{ui.short(coin)} trade", "Journal", body, tabs=False)
    block = market.closed_block(
        f, coin=coin, size=D(str(pos["size"])), entry=D(str(pos["entry"])), exit_=facts["exit"],
        stop=D(str(pos["stop"])), sale_qty=sale[-1]["qty"] if sale else D(str(pos["size"])),
        fees=facts["fees"], outcome=closed_info.get("outcome") or "exit", pnl=pnl, r=r,
        opened_ms=ms(f["execution"]["declared"]["at"]), closed_ms=facts["exit_ms"])
    body = (_head(coin, "journal.html", f) + '<div class="tgrid"><div class="tchart">'
            + (market.chart_html(p) if p else "") + '</div><div class="tside">' + block + "</div></div>")
    return ui.shell(f"{ui.short(coin)} trade", "Journal", body, tabs=False)


def ended_page(f, *, candles) -> str:
    """ONE PLAN NOT TAKEN, ENDED: the chart framed from its issuance to its end, with its
    buy limit, stop and Target, then its block (`market.ended_block`)."""
    coin, end = f["instrument"], market.ended_at(f)
    p = None
    if candles:
        p = chart.payload(f, candles, mode="pre", until_ms=end)
        p = chart.closed(dict(p, **{"from": ms(f["entry"]["at"]) // chart.H4_MS * chart.H4_MS // 1000}),
                         exit_ms=end)
        p = dict(p, held=[{"price": float(f["entry_window"]["max_price"]), "title": "Limit", "color": "#58a6ff"},
                          {"price": float(f["initial_stop"]), "title": "Stop", "color": "#ef5350"},
                          {"price": float(f["target"]["price"]), "title": "Target", "color": "#26a69a"}])
    body = (_head(coin, "journal.html", f) + '<div class="tgrid"><div class="tchart">'
            + (market.chart_html(p) if p else "") + '</div><div class="tside">'
            + market.ended_block(f) + "</div></div>")
    return ui.shell(f"{ui.short(coin)} plan", "Journal", body, tabs=False)


def ms_now() -> int:
    import time
    return int(time.time() * 1000)


def pages(fiches, *, root, capture, marks, account, address, read=None, positions=None,
          journal=None, tops=None, read_funding=None, read_book=None, orders=()) -> dict:
    """Positions, the Journal, Performance, each CLOSED trade at its address (a trade running is
    its market view, `market.pages`) and each order's receipt at its own — the
    former addresses (`trade-…`, `order-…`) leading to them. Positions lists the open
    trades of `positions` — every plan and recommendation (2026-10-13) —, `fiches` by default; the Journal
    and Performance every trade of `journal` — the recommendations ended included (2026-10-13) —, `fiches`
    by default."""
    from . import testnet, trader
    positions = fiches if positions is None else positions
    listed = fiches if journal is None else journal
    log = market.read_lines(trader.paths(root)["journal"]) if root else []
    trades_log = market.read_lines(trader.paths(root)["trades"]) if root else []
    summary, closes = testnet.by_intention(trades_log), market.closed_at(trades_log)
    known = fills(root, address, log, read=read)
    from . import capture as cap
    oi_24h = (cap.open_interests_at(root, capture["t_ms"] - cap.D_MINUS_1_MS)
              if tops and root and (capture or {}).get("t_ms") else {})
    journal = log
    #: THE FUNDING REALLY PAID (lot 4), read on only when a trade closed after the last read
    last = max(closes.values(), default=0)
    funding_rows = funding(root, address, until_ms=last, now_ms=last, read=read_funding) if root and last else None
    #: EACH CLOSED TRADE'S NET (lot 4), from its fills and the funding really paid
    nets = {}
    for v in (v for plan in listed for v in market.trade_views(plan)):
        i = v["approval"]["intention_id"]
        if (summary.get(i) or {}).get("closed"):
            got = net_of(v, market.orders_of(journal, v, entry_avg=((summary[i].get("entry") or {}).get("avg"))),
                         known, funding_rows)
            nets[i] = got or {}
    #: WHAT I RISK (swing trader experience mandate, lot 2): the book read on Hyperliquid at each render
    held = [f["instrument"] for f in positions if ui.is_open(f)]
    b = book(root, address, coins=held, now_ms=(capture or {}).get("t_ms") or ms_now(), post=read_book) \
        if address and read_book is not None else None
    files = {"positions.html": ui.shell("Positions", "Positions",
                                        positions_body(positions, marks=marks, capture=capture, book=b,
                                                       orders=orders, now_ms=(capture or {}).get("t_ms"))),
             "journal.html": ui.shell("Journal", "Journal", journal_body(listed, summary=summary, closes=closes,
                                                                         nets=nets)),
             "performance.html": ui.shell("Performance", "Performance", performance_body(
                 listed, summary=summary, closes=closes, positions=positions, nets=nets))}
    #: EACH TRADE OF EACH PLAN, oldest first (`market.trade_views`)
    for f in (v for plan in fiches for v in market.trade_views(plan)):
        coin, n = f["instrument"], f["approval"]["number"]
        t = summary.get(f["approval"]["intention_id"]) or {}
        entry = t.get("entry") or {}
        orders = market.orders_of(journal, f, entry_avg=entry.get("avg"))
        candles = chart.load_candles(root, coin) if root else []
        if t.get("closed"):
            files[ui.file_of(f["href"])] = trade_page(
                f, orders=orders, known=known, candles=candles, marks=marks, closed_info=t.get("closed"),
                top=(tops or {}).get(f["plan_id"]), capture=capture, oi_24h=oi_24h, funding_rows=funding_rows,
                summary=summary)
        files[f"trade-{f['plan_id']}-{n}.html"] = ui.redirect(f["href"])
        #: THE PLAN'S FORMER TRADE ADDRESS leads to its latest trade
        files[f"trade-{f['plan_id']}.html"] = ui.redirect(f["href"])
        #: NO ORDER HAS A PAGE (Vincent, 2026-10-07: « retire les anciennes pages Orders »):
        #: an order's former address leads to its trade
        for o in orders:
            if o.get("oid"):
                files[f"order-{o['oid']}.html"] = ui.redirect(f["href"])
    #: EACH PLAN NOT TAKEN, ENDED, at its own address (Vincent, 2026-10-07)
    for f in fiches:
        if f["status"] == "closed" and f["execution"]["state"] == "not entered" and not f.get("trades") \
                and (f.get("approval") or {}).get("number") and f.get("entry_window"):
            files[ui.file_of(ui.page_href(f))] = ended_page(
                f, candles=chart.load_candles(root, f["instrument"]) if root else [])
    return files
