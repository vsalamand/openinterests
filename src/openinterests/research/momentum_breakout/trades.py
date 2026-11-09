"""POSITIONS, JOURNAL, TRADE AND ORDER — the frozen UX of 2026-10-05 (reviews
`09-screener-home`, boards 03, 04, 04b, 05, 06).

- Positions (Portfolio › Positions, Portfolio mandate §1.3): every open trade — a recommendation's as a Momentum
  plan's (2026-10-13) —, its side, size · value, price and P&L in $, a short's gaining as the price falls; its orders;
  the positions opened outside the app.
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
#: EACH CLOSED TRADE'S NET AS THE JOURNAL SAYS IT (`net_of`), written by the minute's render for the asset page's
#: History (manual trade process, lot 2): one number in both places
NETS_FILE = "journal-nets.json"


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


def _write_nets(root, nets: dict) -> None:
    import os
    keep = {i: {k: str(n[k]) for k in ("net_usd", "r_net") if n.get(k) is not None} for i, n in nets.items()}
    p = Path(root) / NETS_FILE
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps({i: n for i, n in keep.items() if n}, separators=(",", ":")))
    os.replace(tmp, p)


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
    dexes = sorted(set(DEXES) | {_dex(c) for c in coins})
    #: EVERY DEX'S TWO READS AT ONCE (Vincent, 2026-11-03: a page waited on each read in turn, seconds on the VPS):
    #: the same reads, the same answers, each failure its own
    from concurrent.futures import ThreadPoolExecutor

    def ask(body):
        try:
            return post(body), None
        except Exception as exc:                        # noqa: BLE001 — said per DEX below
            return None, exc
    asked = {(d, t): {"type": t, "user": address, **({"dex": d} if d else {})}
             for d in dexes for t in ("clearinghouseState", "frontendOpenOrders")}
    import contextvars
    with ThreadPoolExecutor(max_workers=len(asked)) as pool:
        #: EACH READ IN ITS CALLER'S CONTEXT (2026-11-03): a press's shared reads reach the pool's threads too
        futures = [pool.submit(contextvars.copy_context().run, ask, body) for body in asked.values()]
        got = dict(zip(asked, (f.result() for f in futures)))
    for d in dexes:
        try:
            (state, e1), (orders, e2) = got[(d, "clearinghouseState")], got[(d, "frontendOpenOrders")]
            if e1:
                raise e1
            usable = D(str(state["withdrawable"]))
            rows = [r["position"] for r in state.get("assetPositions") or ()]
        except Exception:                               # noqa: BLE001 — unread: said, never zero
            k = kept.get(d) or {}
            out["dexes"][d] = {"read": False, "usable": D(k["usable"]) if k.get("usable") is not None else None,
                               "at_ms": k.get("at_ms")}
            continue
        #: THE POSITIONS READ, THEIR STOPS NOT (Portfolio mandate §1.3): the DEX stays « not read » for « at the stops »,
        #: its positions listed — one opened outside the app then says « Stop unknown »
        stops = {}
        try:
            if e2:
                raise e2
            for o in orders:
                if is_stop(o):
                    stops.setdefault(o["coin"], []).append({"px": D(str(o["triggerPx"])), "sz": D(str(o["sz"]))})
        except Exception:                               # noqa: BLE001 — the stops unknown, never « none »
            stops = None
        out["dexes"][d] = {"read": stops is not None, "usable": usable, "at_ms": now_ms, "positions": True}
        kept[d] = {"usable": str(usable), "at_ms": now_ms}
        for p in rows:
            #: ITS VALUE AND ITS P&L AS HYPERLIQUID STATES THEM (`positionValue`, `unrealizedPnl`), None unread
            out["positions"][p["coin"]] = {"size": D(str(p["szi"])), "entry": D(str(p["entryPx"])),
                                           **{k: D(str(p[w])) if p.get(w) is not None else None
                                              for k, w in (("value", "positionValue"), ("pnl", "unrealizedPnl"))}}
        out["stops"].update(stops or {})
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


def protection(position: dict, stops, read: bool) -> str:
    """A POSITION'S PROTECTION, READ (Portfolio mandate §1.3): its reduce-only stop triggers compared to its size, as
    `covered` counts them — « Protected », « Partly protected », « No stop » —, « Stop unknown » when its orders were
    not read; never the plan's."""
    if not read:
        return "Stop unknown"
    if not stops:
        return "No stop"
    return "Protected" if covered(position, stops)[1] <= 0 else "Partly protected"


def _state(words: str) -> str:
    """A protection's words, amber unless protected."""
    return h(words) if words == "Protected" else _amber(words)


def _qty(x) -> str:
    return format(abs(D(str(x))).normalize(), "f")


def _size_value(qty, coin, value) -> str:
    """« 0.003 BTC · $300 »: a quantity and its value in whole dollars, as the asset page's Size says them."""
    return f"{_qty(qty)} {ui.short(coin)} · ${abs(D(str(value))).quantize(D(1)):,}"


def _cell(main: str, small: str = "", cls: str = "", attrs: str = "") -> str:
    """A desktop column: its figure, and under it its $ or its R."""
    return f'<span class="col{" " + cls if cls else ""}"{attrs}>{main}' + (f"<small>{small}</small>" if small else "") + "</span>"


def _tone(x) -> str:
    return "" if x is None or x == 0 else "pos" if x > 0 else "neg"


def _side(short: bool) -> str:
    return '<span class="pill side short">Short</span>' if short else '<span class="pill side">Long</span>'


def _prow(coin, *, href, pill, sub, px, fig, cols, data="") -> str:
    """A row of Positions: logo, name and its tag, its line under (size · value), its price and its figure; on a
    desktop its columns instead of the line and the figure. Touched, the asset's page."""
    return (f'<a class="row" href="{h(href)}"{data}>{ui.logo(coin)}<div class="mid"><div class="name">{ui.name(coin)}'
            f'{pill}</div><div class="sub">{sub}</div></div>{cols}<div class="end">{px}{fig}</div></a>')


def _price(mark, *, cell=False) -> str:
    """The price now, followed in the browser (`LIVE_JS`); a price the render lacks, its skeleton."""
    if mark is None:
        return ui.skeleton("span" if cell else "div", cls="col" if cell else "px", attrs=" data-px")
    return f'<span class="col" data-px>{h(price_text(mark))}</span>' if cell else \
        f'<div class="px" data-px>{h(price_text(mark))}</div>'


def _pnl(pnl, r=None, *, cell=False) -> str:
    """A P&L in $, live (`data-pnl`) and toned; on a desktop its R under it."""
    if pnl is None:                                     # unknown until the browser's first price: « — », never 0
        return _cell('<b data-pnl data-tone>—</b>') if cell else '<div class="fig" data-pnl data-tone>—</div>'
    if cell:
        return _cell(f'<b class="{_tone(pnl)}" data-pnl data-tone>{h(money(pnl))}</b>',
                     f'<span data-r>{h(market.r_text(r))}</span>' if r is not None else "")
    return f'<div class="fig {_tone(pnl)}" data-pnl data-tone>{h(money(pnl))}</div>'


#: THE DESKTOP'S COLUMNS (§1.3), their names
COLUMNS = ('<div class="lh d"><span class="grow">Asset</span>' + "".join(
    f'<span class="col">{x}</span>' for x in ("Size", "Entry", "Price", "Stop", "Target", "To the stop", "P&amp;L"))
    + "</div>")


def held_section(held, book, marks, anomalies) -> str:
    """THE APP'S POSITIONS (§1.3): « N positions » and « at the stops » — the signed sum over the positions whose stop
    rests, those without one counted apart, those unread said (`covered`) —, then a row each: size · value, price and
    P&L in $; on a desktop Size · Entry · Price · Stop · Target · To the stop · P&L, $ and R."""
    from . import web
    total, counted, without, partly, unread, rows = D(0), 0, 0, 0, 0, []
    for f in held:
        coin = f["instrument"]
        p = web.position(f, marks.get(coin))
        pos = (book or {}).get("positions", {}).get(coin) or {}
        read = book is not None and book["dexes"].get(_dex(coin), {}).get("read")
        stops = (book or {}).get("stops", {}).get(coin)
        size = pos.get("size", D(-1 if ui.is_short(f) else 1) * p["size"])
        entry, mark = pos.get("entry", p["entry"]), marks.get(coin)
        value = pos.get("value") or abs(size) * D(str(mark if mark is not None else entry))
        pnl = pos.get("pnl") if pos.get("pnl") is not None else (
            (D(str(mark)) - entry) * size if mark is not None else None)
        held_pos = {"size": size, "entry": entry}
        state = "" if book is None else protection(held_pos, stops, read)
        if book is not None:
            if not read:
                unread += 1
            elif not pos or not stops:
                without += 1
            else:
                at, left = covered(held_pos, stops)
                total, counted, partly = total + at, counted + 1, partly + (1 if left > 0 else 0)
        stop = _resting_stop(book, coin) if book is not None and read else None
        to = to_the_stop(held_pos, stop, mark) if stop is not None and mark is not None else None
        r = lambda x: market._q(x / p["risk"], "0.1") if x is not None and p["risk"] > 0 else None  # noqa: E731
        sub = h(_size_value(size, coin, value)) + (f" · {_state(state)}" if state and state != "Protected" else "")
        #: ITS LAST ANOMALY, DATED (manual trade mandate §0septies.6): what Telegram no longer says
        seen = (anomalies or {}).get(f["approval"]["intention_id"]) if f.get("approval") else None
        if seen:
            sub += " · " + _amber(f"{ui.paris(seen[-1][0])} · {seen[-1][1]}")
        cols = (_cell(h(f"{_qty(size)} {ui.short(coin)}"), h(f"${abs(D(str(value))).quantize(D(1)):,}"))
                + _cell(h(price_text(entry))) + _price(mark, cell=True)
                + _cell(h(price_text(stop)) if stop is not None else _state(state) if state else "—")
                + _cell(h(price_text(f["target"]["price"])) if f.get("target") else "—")
                + (_cell(f'<b class="{_tone(to)}" data-tostop data-tone>{h(money(to))}</b>',
                         f'<span data-tsr>{h(market.r_text(r(to)))}</span>' if r(to) is not None else "")
                   if to is not None else _cell("—"))
                + _pnl(pnl, r(pnl), cell=True))
        data = (f' data-net="{market.net_tag()}" data-coin="{h(coin)}" data-kind="held" data-entry="{entry}"'
                f' data-size="{size}" data-risk="{p["risk"]}"' + (f' data-stop="{stop}"' if stop is not None else ""))
        rows.append(_prow(coin, href=ui.page_href(f), pill=ui.side_pill(f), sub=sub, px=_price(mark), fig=_pnl(pnl),
                         cols=cols, data=data))
    n = len(held)
    tail = "".join(f" · {_amber(x)}" for x, k in ((f"{without} without a stop", without),
                                                   (f"{partly} partly protected", partly), (f"{unread} not read", unread)) if k)
    at = ("" if book is None else f'<span class="{_tone(total)}">at the stops {h(money(total))}</span>' if counted
          else f'<span class="amb">at the stops —</span>' if unread or without else f"<span>at the stops {h(money(D(0)))}</span>")
    #: ON A DESKTOP THE COLUMNS' NAMES UNDER THIS LINE, over the rows (`positions_body`)
    return f'<div class="plh"><span>{n} position{"s" if n != 1 else ""}{tail}</span>{at}</div>' + COLUMNS + "".join(rows)


def orders_section(orders, marks=None) -> str:
    """THE APP'S ORDERS (§1.3; M3, lot P4): each prepared entry authorised and not ended, « Order », its kind and state
    — « Limit buy · Resting » —, its price and its size · value; on a desktop its stop and Target. Nothing without."""
    from . import prepared
    if not orders:
        return ""
    rows = []
    for o in orders:
        f = o["fiche"]
        coin, w = f["instrument"], f.get("wait") or {}
        side = "sell" if ui.is_short(f) else "buy"
        kind = f"Limit {side}" if f.get("limit_order") or w.get("order") else f"Market {side}"
        state = {prepared.PREPARED: "Waiting" if w else "Being placed", prepared.SENDING: "Sending",
                 prepared.RESTING: "Resting", prepared.PARTLY: "Partly filled"}[o["state"]]
        left = o["qty"] - o["filled"]
        size = h(_size_value(left, coin, left * o["px"]))
        mark = (marks or {}).get(coin)
        cols = (_cell(h(f"{_qty(left)} {ui.short(coin)}"), h(f"${abs(left * o['px']).quantize(D(1)):,}"))
                + _cell(h(price_text(o["px"])), h(f"{kind} · {state}".lower())) + _price(mark, cell=True)
                + _cell(h(price_text(f["initial_stop"]))) + _cell(h(price_text(f["target"]["price"])) if f.get("target")
                                                                 else "—")
                + _cell("—") + _cell("—"))
        rows.append(_prow(coin, href=ui.page_href(f), pill='<span class="pill side opill">Order</span>',
                         sub=h(f"{kind} · {state}"), px=f'<div class="px">{h(price_text(o["px"]))}</div>',
                         fig=f'<div class="fig osz">{size}</div>', cols=cols,
                         data=f' data-net="{market.net_tag()}" data-coin="{h(coin)}"'))
    n = len(orders)
    return f'<div class="plh"><span>{n} order{"s" if n != 1 else ""}</span></div>' + "".join(rows)


def outside_section(held, book, marks) -> str:
    """OPENED OUTSIDE THE APP (§1.3, decision 3 of §0ter): the positions Hyperliquid holds on the markets already read
    that no trade of the app holds — price and P&L, size · value and their protection, read; no R, no gesture."""
    if book is None:
        return ""
    mine = {f["instrument"] for f in held}
    rows = []
    for coin, pos in sorted(book["positions"].items()):
        if coin in mine or not pos["size"]:
            continue
        mark = marks.get(coin)
        read = book["dexes"].get(_dex(coin), {}).get("read")
        state = protection(pos, book["stops"].get(coin), read)
        value = pos.get("value") or abs(pos["size"]) * D(str(mark if mark is not None else pos["entry"]))
        pnl = pos.get("pnl") if pos.get("pnl") is not None else (
            (D(str(mark)) - pos["entry"]) * pos["size"] if mark is not None else None)
        cols = (_cell(h(f"{_qty(pos['size'])} {ui.short(coin)}"), h(f"${abs(D(str(value))).quantize(D(1)):,}"))
                + _cell(h(price_text(pos["entry"]))) + _price(mark, cell=True) + _cell(_state(state)) + _cell("—")
                + _cell("—") + _pnl(pnl, cell=True))
        rows.append(_prow(coin, href=ui.asset_href(coin), pill=_side(pos["size"] < 0),
                         sub=f"{h(_size_value(pos['size'], coin, value))} · {_state(state)}", px=_price(mark),
                         fig=_pnl(pnl), cols=cols,
                         data=(f' data-net="{market.net_tag()}" data-coin="{h(coin)}" data-kind="held"'
                               f' data-entry="{pos["entry"]}" data-size="{pos["size"]}"')))
    #: A DEX WHOSE POSITIONS WERE NOT READ: what it holds is unknown, never « nothing » (UNKNOWN is never FLAT)
    unread = any(not x.get("positions") for x in book["dexes"].values())
    if not rows and not unread:
        return ""
    return ('<div class="plh"><span>Opened outside the app</span>' + (_amber("Not read") if unread else "") + "</div>"
            + "".join(rows))


def positions_body(fiches, *, marks, capture, book=None, orders=(), now_ms=None, anomalies=None) -> str:
    """PORTFOLIO › POSITIONS (Portfolio mandate §1.3, lot A): the app's positions — « N positions · at the stops » —,
    its orders, then the positions opened outside the app; « No position » when none. No card on top: Usable lives
    in the settings (§1.11). `book` (`book()`), Hyperliquid's read; without, the app's records and the marks alone."""
    held = sorted((f for f in fiches if ui.is_open(f)), key=lambda x: x["execution"]["declared"]["at"])
    outside, listed = outside_section(held, book, marks), orders_section(orders, marks)
    #: A PART FILLED IS A POSITION (M3, lot P4): listed and counted with the positions (`prepared.held`), its rest an order
    if held:
        body = held_section(held, book, marks, anomalies)
    else:                                               # the columns' names over the first rows, none over nothing
        body = (COLUMNS if listed or outside else "") + ("" if outside else '<div class="empty">No position</div>')
    return f'<div class="posx">{body}{listed}{outside}</div>'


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
    #: PORTFOLIO › HISTORY (Portfolio mandate, lot A): the views' bar names it, no title
    return ('<div class="jseg"><button class="sg sgon" type="button" data-v="taken">Taken'
            '</button><button class="sg" type="button" data-v="not">Not taken</button></div>' + _chips(names)
            + f'<div data-view="taken">{t_card}<div class="lh"><span>Asset · Close</span><span>P&amp;L</span></div>{rows_t}</div>'
            f'<div data-view="not" hidden>{n_card}<div class="lh"><span>Asset · End</span><span>P&amp;L</span></div>{rows_n}</div>'
            + js + (CHIPS_JS if len(names) >= 2 else ""))


# -- An entry's execution (the closed trade's page) -------------------------------------------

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
        return ui.shell(f"{ui.short(coin)} trade", "Portfolio", body, tabs=False)
    block = market.closed_block(
        f, coin=coin, size=D(str(pos["size"])), entry=D(str(pos["entry"])), exit_=facts["exit"],
        stop=D(str(pos["stop"])), sale_qty=sale[-1]["qty"] if sale else D(str(pos["size"])),
        fees=facts["fees"], outcome=closed_info.get("outcome") or "exit", pnl=pnl, r=r,
        opened_ms=ms(f["execution"]["declared"]["at"]), closed_ms=facts["exit_ms"])
    body = (_head(coin, "portfolio/history/", f) + '<div class="tgrid"><div class="tchart">'
            + (market.chart_html(p) if p else "") + '</div><div class="tside">' + block + "</div></div>")
    return ui.shell(f"{ui.short(coin)} trade", "Portfolio", body, tabs=False)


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
    body = (_head(coin, "portfolio/history/", f) + '<div class="tgrid"><div class="tchart">'
            + (market.chart_html(p) if p else "") + '</div><div class="tside">'
            + market.ended_block(f) + "</div></div>")
    return ui.shell(f"{ui.short(coin)} plan", "Portfolio", body, tabs=False)


def ms_now() -> int:
    import time
    return int(time.time() * 1000)


def _anomalies(root) -> dict:
    """The manual trades' anomalies (`trader.anomalies`), none without a root or a network declared."""
    if not root:
        return {}
    from . import trader
    try:
        return trader.anomalies(root)
    except Exception:                                       # noqa: BLE001 — Positions never fails on its notes
        return {}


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
    if root:
        _write_nets(root, nets)
    #: WHAT I RISK (swing trader experience mandate, lot 2): the book read on Hyperliquid at each render
    held = [f["instrument"] for f in positions if ui.is_open(f)]
    b = book(root, address, coins=held, now_ms=(capture or {}).get("t_ms") or ms_now(), post=read_book) \
        if address and read_book is not None else None
    from . import portfolio_page as pf
    #: PORTFOLIO › POSITIONS AND HISTORY (Portfolio mandate §1.1, lot A): the former pages send on to their views
    files = {pf.file_of("Positions"): pf.page("Positions", positions_body(
                 positions, marks=marks, capture=capture, book=b, orders=orders, now_ms=(capture or {}).get("t_ms"),
                 anomalies=_anomalies(root))),
             pf.file_of("History"): pf.page("History", journal_body(listed, summary=summary, closes=closes, nets=nets)),
             **{k: pf.former(k) for k in ("positions.html", "journal.html", "performance.html")}}
    #: EACH TRADE OF EACH PLAN, oldest first (`market.trade_views`)
    for f in (v for plan in fiches for v in market.trade_views(plan)):
        if f.get("origin") == "manual":
            continue                                    # its page is its asset's (§0quinquies.7): the render leads there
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
