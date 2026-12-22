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

from openinterests.market import chart
from openinterests.app import market_page as market, ui
from openinterests.account.files import mine, nobody
from openinterests.orders.record import ms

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
    #: THE ACCOUNT'S (`account_files`, plan A2, lot L2) — none in nobody's render (a fresh root, no trader)
    path = mine(root) / FILLS_FILE if root and not nobody() else None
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
                path.parent.mkdir(parents=True, exist_ok=True)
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


DAY_MS = 86_400_000


def _superseded(rows, new) -> list:
    """`rows` without the hourly rows a new day's row covers: one row a market and UTC day (`nSamples` set) is the sum
    of that day's hours — kept beside them, the day would count twice."""
    days = {(int(x["time"]) // DAY_MS, (x.get("delta") or {}).get("coin")) for x in new
            if (x.get("delta") or {}).get("nSamples") is not None}
    if not days:
        return rows
    return [x for x in rows if (x.get("delta") or {}).get("nSamples") is not None
            or (int(x["time"]) // DAY_MS, (x.get("delta") or {}).get("coin")) not in days]


def _funding_key(x) -> tuple:
    """A funding row's identity: its instant, its market, its amount — one row per market and hour."""
    d = x.get("delta") or {}
    return int(x["time"]), d.get("coin"), str(d.get("usdc"))


def kept_funding(folder) -> "tuple | None":
    """THE FUNDING ROWS KEPT in `folder` (`funding`'s file) AND THE INSTANT THEY WERE LAST READ, `(rows, read_at_ms)`,
    never fetched here: what a page rendered on demand reads — the asset's History (history report S4). Nothing kept
    yet: None, never « none »."""
    try:
        got = json.loads((Path(folder) / FUNDING_FILE).read_text())
        return got["rows"], int(got["read_at_ms"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def funding(folder, address, *, until_ms: int, now_ms: int, read=None) -> "list | None":
    """THE FUNDING THE ACCOUNT REALLY PAID OR RECEIVED (swing product mandate, lot 4): Hyperliquid's `userFunding`
    rows, kept in `web-funding.json` in the account's `folder` and read on, page by page, from where the last read
    stopped — only when a trade ended after it (`until_ms`). Unreadable and not covered: None, the net unknown — never
    zero."""
    path = Path(folder) / FUNDING_FILE if folder else None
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
    seen = {_funding_key(x) for x in rows}
    try:
        while True:
            got = (read or _read_funding)(address, start)
            new = [x for x in got if _funding_key(x) not in seen]
            rows = _superseded(rows, new) + new
            seen.update(_funding_key(x) for x in new)
            if len(got) < FUNDING_PAGE:
                #: THE NEXT READ STARTS AT THE NEWEST ROW'S UTC DAY (history report S4, deferred work of S1): a row of
                #: that day served late is read then, and a day Hyperliquid has since served as one row (stamped at its
                #: 00:00, about a week on) comes back as that row, which replaces the hours kept of it — from the newest
                #: row's own time, that row was never served again and the day's later hours lost
                if rows:
                    start = max(int(x["time"]) for x in rows) // DAY_MS * DAY_MS
                break
            #: A PAGE ENDS INSIDE AN HOUR (deferred work of history report S1, settled in S4): the next starts AT its last
            #: row's time, the rows already kept dropped — at that time + 1 ms, the hour's other markets were lost; a full
            #: page with nothing new moves on by 1 ms, never the same page twice
            last = max(int(x["time"]) for x in got)
            start = last if new and last > start else last + 1
    except Exception:                                   # noqa: BLE001
        return None
    kept = {"rows": rows, "next_ms": start, "read_at_ms": now_ms}
    if path is not None:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(kept))
        except OSError:
            pass
    return rows


def _write_nets(root, nets: dict) -> None:
    import os
    #: AND WHAT HISTORY MATCHES A CLOSED TRADE OF THE ACCOUNT'S FILLS WITH (D2, 2026-11-13): its market, its close, its
    #: number, its origin and its initial risk — the Journal's `numbers`, one list for both
    keep = {i: {k: str(n[k]) for k in ("net_usd", "r_net", "risk_usd", "coin", "exit_ms", "number", "origin")
                if n.get(k) is not None} for i, n in nets.items()}
    p = Path(root) / NETS_FILE
    tmp = p.with_name(f".{p.name}.tmp")
    tmp.write_text(json.dumps({i: n for i, n in keep.items() if n}, separators=(",", ":")))
    os.replace(tmp, p)


def net_of(f, orders, known, funding_rows) -> "dict | None":
    """A trade's net from its own fills (`testnet.net_result`): its entry's and its exit's, whatever the order, and
    the funding inside it. No fill known: None."""
    from openinterests.execution import testnet
    xs = [x for o in orders for x in known.get(o.get("oid") or -1, [])]
    if not xs:
        return None
    got = testnet.net_result(xs, funding_rows, coin=f["instrument"], stop=f["initial_stop"], short=ui.is_short(f))
    #: ITS LAST EXIT FILL'S INSTANT (independent review of 989672ec): what names, exactly, the account's round trip that
    #: is this trade (`portfolio_page._matched`) — never the instant the trader logged its close
    outs = [int(x["time"]) for x in xs if x["side"] == ("B" if ui.is_short(f) else "A")]
    return dict(got, exit_ms=max(outs) if outs else None)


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


def book(root, address, *, coins=(), dexes=(), now_ms: int, post=None, funds=False) -> "dict | None":
    """THE BOOK AS HYPERLIQUID STATES IT (§1): with `funds` (Portfolio's Balances, Risk's free margin), the account's
    mode (`mode`, None unread or not served) and per DEX its usable margin as that mode states it (`margin.free_margin`:
    unified, the one USDC balance's available; standard, the DEX's `withdrawable`) — without, None; its positions (signed size,
    entry) and the stops that REST there — reduce-only triggers, read, never the plan's. A DEX whose read fails is
    `read: False`, with the last usable margin read and its instant (`web-margin.json`) — never $0, never a guess.
    None without an address. `dexes`: builders' dexes read besides (a signed account's, lot H3: `state.State.dexes`)."""
    if not address:
        return None
    post = post or _post
    path = mine(root) / MARGIN_FILE if root else None
    try:
        kept = json.loads(path.read_text()) if path else {}
    except (OSError, ValueError):
        kept = {}
    out = {"dexes": {}, "positions": {}, "stops": {}, "now_ms": now_ms}
    dexes = sorted(set(DEXES) | {_dex(c) for c in coins} | set(dexes))
    #: EVERY DEX'S TWO READS AT ONCE (Vincent, 2026-11-03: a page waited on each read in turn, seconds on the VPS):
    #: the same reads, the same answers, each failure its own
    from concurrent.futures import ThreadPoolExecutor

    def ask(body):
        if root is not None:                            # THE MINUTE'S PAGES' BOOK READ, COUNTED (plan A3, lot 4a)
            from openinterests.market import candles
            candles.page_read(root, body, "book")
        try:
            return post(body), None
        except Exception as exc:                        # noqa: BLE001 — said per DEX below
            return None, exc
    asked = {(d, t): {"type": t, "user": address, **({"dex": d} if d else {})}
             for d in dexes for t in ("clearinghouseState", "frontendOpenOrders")}
    #: AND THE ACCOUNT'S MODE AND SPOT STATE (beta Mainnet mandate §8): what each DEX's free margin is (`margin.free_margin`)
    asked.update({(None, t): {"type": t, "user": address} for t in ("userAbstraction", "spotClearinghouseState")
                  if funds})
    import contextvars
    with ThreadPoolExecutor(max_workers=len(asked)) as pool:
        #: EACH READ IN ITS CALLER'S CONTEXT (2026-11-03): a press's shared reads reach the pool's threads too
        futures = [pool.submit(contextvars.copy_context().run, ask, body) for body in asked.values()]
        got = dict(zip(asked, (f.result() for f in futures)))
    #: AND THE ENTRIES RESTING (Testnet switch, lot P2): a signed account's limit, by its cloid (`portfolio_page.signed_book`)
    out["tps"], out["entries"] = {}, []
    from openinterests.execution import margin as mg
    (mode, e3), (spot, e4) = (got.get((None, t), (None, LookupError(t)))
                              for t in ("userAbstraction", "spotClearinghouseState"))
    out["mode"] = mode = mode if e3 is None and isinstance(mode, str) and mode in mg.SERVED_MODES else None
    for d in dexes:
        try:
            (state, e1), (orders, e2) = got[(d, "clearinghouseState")], got[(d, "frontendOpenOrders")]
            if e1:
                raise e1
            rows = [r["position"] for r in state.get("assetPositions") or ()]
        except Exception:                               # noqa: BLE001 — unread: said, never zero
            #: NOR A LAST FIGURE THE MODE READ NOW DOES NOT STATE (Codex adversarial re-pass on 2acea961): the mode
            #: unread or not served, or another than the one the figure was kept under — a unified account's spot USDC
            #: never said as a standard one's perps margin, nor the reverse; a figure naming no mode, unknown (Codex
            #: adversarial review of deea6ecd)
            if funds and (mode is None or (kept.get(d) or {}).get("mode") != mg.SERVED_MODES[mode]):
                kept.pop(d, None)
            k = kept.get(d) or {}
            out["dexes"][d] = {"read": False, "positions": False, "at_ms": k.get("at_ms"),
                               "usable": D(k["usable"]) if k.get("usable") is not None else None}
            continue
        #: THE POSITIONS READ, THEIR ORDERS PERHAPS NOT (Portfolio mandate rev. 3 §1.3): `read` stays the two reads
        #: together (« at the stops », the decision's cover), `positions` the first alone — Portfolio lists them, their
        #: TP and SL loading
        #: ITS VALUE (`marginSummary.accountValue`, the same read): Portfolio's Balances (framing 61); None unread
        try:
            value = D(str(state["marginSummary"]["accountValue"]))
        except (KeyError, TypeError, ArithmeticError):
            value = None
        #: ITS FREE MARGIN AS THE ACCOUNT'S MODE STATES IT (`margin.free_margin`): the mode unread or not served, or its
        #: balance unread — None, never zero, never read as standard (beta Mainnet mandate §8)
        try:
            usable = mg.free_margin(mode, None if e4 else spot, state)
        except Exception:                               # noqa: BLE001
            usable = None
        out["dexes"][d] = {"read": e2 is None, "positions": True, "usable": usable, "at_ms": now_ms, "value": value}
        #: AND WHAT WAS KEPT GONE when it is not (Codex adversarial review of e3ef38d0): Risk never says a free margin the
        #: account's mode no longer states
        if usable is not None:
            kept[d] = {"usable": str(usable), "at_ms": now_ms, "mode": mg.SERVED_MODES[mode]}
        else:
            kept.pop(d, None)
        for p in rows:
            lev = p.get("leverage") or {}
            #: ITS VALUE, P&L AND MARGIN AS HYPERLIQUID STATES THEM, None unread
            out["positions"][p["coin"]] = {
                "size": D(str(p["szi"])), "entry": D(str(p["entryPx"])),
                **{k: D(str(p[w])) if p.get(w) is not None else None
                   for k, w in (("value", "positionValue"), ("pnl", "unrealizedPnl"), ("margin", "marginUsed"),
                                ("roe", "returnOnEquity"), ("liq", "liquidationPx"))},
                "leverage": lev.get("value"), "isolated": lev.get("type") == "isolated"}
        for o in orders if e2 is None else ():
            if is_stop(o):
                out["stops"].setdefault(o["coin"], []).append({"px": D(str(o["triggerPx"])), "sz": D(str(o["sz"]))})
            elif is_take_profit(o):
                out["tps"].setdefault(o["coin"], []).append({"px": D(str(o["triggerPx"])), "sz": D(str(o["sz"]))})
            elif o.get("reduceOnly") and not o.get("isTrigger") and o.get("limitPx") is not None:
                #: A REDUCE-ONLY LIMIT RESTING: the app's Target sale (`trader`, take_profit) — a TP as posed
                out["tps"].setdefault(o["coin"], []).append({"px": D(str(o["limitPx"])), "sz": D(str(o["sz"]))})
            elif not o.get("reduceOnly"):
                out["entries"].append(o)
    if path:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(kept))
        except OSError:
            pass
    return out


def is_stop(o: dict) -> bool:
    """A STOP THAT RESTS, as Hyperliquid states its order (review, 2026-10-18): a reduce-only trigger whose type is a
    stop — « Stop Market », « Stop Limit » —, never a take-profit trigger."""
    return bool(o.get("isTrigger") and o.get("reduceOnly") and str(o.get("orderType") or "").startswith("Stop"))


def is_take_profit(o: dict) -> bool:
    """A TAKE-PROFIT THAT RESTS (Portfolio mandate rev. 3 §1.3): a reduce-only trigger « Take Profit Market » or
    « Take Profit Limit », as Hyperliquid's list shows a position's TP."""
    return bool(o.get("isTrigger") and o.get("reduceOnly") and str(o.get("orderType") or "").startswith("Take Profit"))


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
        if not o["fiche"].get("initial_stop"):
            continue                                    # an order without a stop (lot 4B): nothing at a stop
        side = D(-1) if o["fiche"].get("direction") == "short" else D(1)
        total += side * (o["qty"] - o["filled"]) * (D(str(o["fiche"]["initial_stop"])) - o["px"])
    return total


def orders_section(orders, now_ms: int) -> str:
    """POSITIONS › ORDERS (M3, lot P4; restitution 35 §3): under the positions, one row per prepared entry authorised
    and not ended — facts only: its state, its size and price, the margin it holds, its one deadline —, each opening
    its trade's page; nothing when there is none."""
    from openinterests.orders import prepared
    from openinterests.app import trade_view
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
        from openinterests.app.trade_view import trigger_words
        after = f" · after {trigger_words(w, price_text)}" if w else ""
        #: WHAT IS AWAITED (the four journeys' review, 2026-10-29): a wait its trigger, a limit from Confirm its placing
        what = {prepared.PREPARED: f"Waiting · {how}{after}" if w else f"Being placed · {how}",
                prepared.SENDING: f"Sending · {how}",
                prepared.RESTING: f"{how} · {q(o['qty'])} {ui.short(coin)}{held}",
                prepared.PARTLY: f"{how} · {q(o['qty'] - o['filled'])} of {q(o['qty'])} left{held}"}[o["state"]]
        until = f" · until {trade_view.until_text(o['until_ms'], now_ms)}" if o["until_ms"] else ""
        href = ui.page_href(f)
        rows.append(f'<a class="row" href="{h(href)}" data-coin="{h(coin)}">{ui.logo(coin)}<div class="mid">'
                    f'<div class="name">{h(ui.short(coin))}{ui.side_pill(f)}</div>'
                    #: its facts on every width — a desktop row has no column for them
                    f'<div class="sub" style="display:block">{h(what + until)}</div></div></a>')
    return f'<div class="lh"><span>Orders · {len(orders)}</span><span></span></div>' + "".join(rows)


def _qty(x) -> str:
    """« 0.01674 », « 1,000 »: a size as Hyperliquid says it, its thousands separated."""
    q = abs(D(str(x))).normalize()
    return f"{q:,f}" if q >= 1000 else format(q, "f")


def _usd(x) -> str:
    """$1,694.76: a value, to the cent (the v9 mockups)."""
    return f"${abs(D(str(x))).quantize(D('0.01')):,}"


def _cell(main: str, small: str = "", attrs: str = "") -> str:
    """A desktop column: its figure, and under it its value, its leverage or its SL."""
    return f'<span class="col"{attrs}>{main}' + (f"<small>{small}</small>" if small else "") + "</span>"


def _tone(x) -> str:
    return "" if x is None or x == 0 else "pos" if x > 0 else "neg"


def _side(short: bool) -> str:
    return '<span class="pill side short">Short</span>' if short else '<span class="pill side">Long</span>'


def _px(x) -> str:
    return h(price_text(x)) if x is not None else "—"


def tp_sl(book, coin, *, read: bool) -> "tuple":
    """A POSITION'S TP AND SL AS POSED, READ ON ITS ORDERS (Portfolio mandate rev. 3 §1.3; independent review of UX-P2:
    a stop moved or never posed shows what protects, as the asset's page) — the one covering the most if several, None
    for a side without one; its orders not read, or no book: unknown, `(..., ...)` — never « none », never the plan's."""
    if book is None or not read:
        return ..., ...
    pick = lambda xs: max(xs, key=lambda x: x["sz"])["px"] if xs else None          # noqa: E731
    return pick(book["tps"].get(coin)), pick(book["stops"].get(coin))


def _tpsl_line(tp, sl) -> str:
    """« Stop · Target $97,000 · $106,000 » — the desktop's column and the asset page's words and order (review of the
    journeys, 2026-11-12: a phone said « TP/SL » Target first); « — » for a side without one; loading while not read."""
    if tp is ...:
        return f'<div class="sub">Stop · Target {ui.skeleton("span")}</div>'
    return f'<div class="sub">Stop · Target {_px(sl)} · {_px(tp)}</div>'


def _tpsl_cell(tp, sl) -> str:
    """« $72,900 · $79,000 »: Stop then Target, as the asset's page orders them; loading while not read."""
    if tp is ...:
        return ui.skeleton("span", cls="col")
    return _cell(f"{_px(sl)} · {_px(tp)}")


#: THE PERCENT OF A P&L, ONE MEANING IN THE APP (Vincent, 2026-11-10): Hyperliquid's ROE — the P&L at the mark price
#: over the position's margin at its entry, the price's move times the leverage
ROE_WORDS = "Unrealized P&L at the mark price ÷ the position's margin, as Hyperliquid computes it."


def roe(pos, mark, short: bool):
    """The ROE in percent: the price's move times the leverage at the mark price now, else Hyperliquid's own as read;
    None while the leverage is unknown — never another percent."""
    lev = pos.get("leverage") if pos else None
    if lev and mark is not None and pos.get("entry"):
        return (D(str(mark)) / D(str(pos["entry"])) - 1) * 100 * (-1 if short else 1) * D(str(lev))
    return D(str(pos["roe"])) * 100 if pos and pos.get("roe") is not None else None


def _row(coin, *, href, pill, lines, value, fig, cols, data="", by="") -> str:
    """A ROW OF POSITIONS (the v9 mockups, pump.fun's and Fomo's holdings): logo, name and its tag, its size and its
    TP/SL under; its value and its P&L on the right; on a desktop its columns instead, a strategy's name under the
    asset's (`by`). Touched, the asset's page."""
    return (f'<a class="row hold"{data} href="{h(href)}">{ui.logo(coin)}<div class="mid"><div class="name">'
            f'{ui.name(coin)}{pill}</div>{lines}{f"<div class=byl>{by}</div>" if by else ""}</div>{cols}'
            f'<div class="end">{value}{fig}</div></a>')


def _value(x) -> str:
    """The value at the price now, followed by the browser (`data-val`); loading while unknown."""
    return f'<div class="px" data-val>{_usd(x)}</div>' if x is not None else ui.skeleton("div", cls="px")


def _pnl(x, *, cell=False) -> str:
    """The P&L in $, followed by the browser (`data-pnl`), toned; loading while unknown — never 0."""
    if x is None:
        return ui.skeleton("span", cls="col") if cell else ui.skeleton("div", cls="fig")
    b = f'<b class="{_tone(x)}" data-pnl data-tone>{h(money(x))}</b>'
    return _cell(b) if cell else f'<div class="fig {_tone(x)}" data-pnl data-tone>{h(money(x))}</div>'


#: THE DESKTOP'S COLUMNS (the mockups validated by Vincent, 2026-11-10, § 1): six, the figure that counts in bold
COLUMNS = ('<div class="lh d"><span class="grow">Asset</span>' + "".join(
    f'<span class="col">{x}</span>' for x in ("Value", "Entry → Mark", f'<u title="{h(ROE_WORDS)}">P&amp;L (ROE %)</u>',
                                              "Liq. price", "Stop · Target")) + "</div>")
#: AN ORDER'S (§ 4): what it rests at, what it protects, what it risks
ORDER_COLUMNS = ('<div class="lh d"><span class="grow">Asset</span>' + "".join(
    f'<span class="col">{x}</span>' for x in ("Value", "Entry", "Stop · Target", "Risk", "State")) + "</div>")


def _lev(pos) -> str:
    """« 10× isolated », « 5× cross »; nothing unread."""
    return f"{pos['leverage']}× {'isolated' if pos.get('isolated') else 'cross'}" if pos and pos.get("leverage") else ""


def _position(coin, pos, mark, *, f=None, book=None, read=True, positions_read=True, anomalies=None) -> str:
    """One position, of the app (`f`) or opened outside it: size, TP/SL, value at the price now, P&L; unread, every
    figure loading (§1.2) — the name and its tag stay."""
    short = (pos["size"] < 0) if pos else ui.is_short(f)
    #: OPENED OUTSIDE THE APP, A LABEL ON ITS ROW (Vincent on the real screens, 2026-11-10: « les afficher dans Positions
    #: comme les autres, quitte à mettre un petit label »), never a section of its own
    pill = ui.side_pill(f) if f is not None else _side(short) + '<span class="pill tag opill">Not managed</span>'
    href = ui.page_href(f) if f is not None else ui.asset_href(coin)
    if not positions_read or pos is None:
        sk = ui.skeleton("div", cls="sub")
        return _row(coin, href=href, pill=pill, lines=sk + sk, value=_value(None), fig=_pnl(None),
                    cols=ui.skeleton("span", cls="col") * 5)
    size, entry = pos["size"], pos["entry"]
    tp, sl = tp_sl(book, coin, read=read)
    value = abs(size) * D(str(mark)) if mark is not None else pos.get("value")
    pnl = (D(str(mark)) - entry) * size if mark is not None else pos.get("pnl")
    #: A STRATEGY'S TRADE NAMES ITS STRATEGY (Strategy Builder v2 mandate §2.2), after its size; a manual one nothing
    #: A TRADE FROM AN IDEA NAMES ITS IDEA (Trade Ideas mandate §7; review of the journeys, 2026-11-12)
    by = (f' · <span class="by">{h(ui.strategy_name(f))}</span>'
          if f is not None and (f.get("origin") != "manual" or f.get("idea_name")) else "")
    lines = f'<div class="sub">{h(_qty(size))} {h(ui.short(coin))}{by}</div>' + _tpsl_line(tp, sl)
    #: ITS LAST ANOMALY, DATED (manual trade mandate §0septies.6): what Telegram no longer says
    seen = (anomalies or {}).get(f["approval"]["intention_id"]) if f is not None and f.get("approval") else None
    if seen:
        lines += f'<div class="sub">{_amber(f"{ui.paris(seen[-1][0])} · {seen[-1][1]}")}</div>'
    pct = roe(pos, mark, short)
    lev = _lev(pos)

    #: A FIGURE NOT YET READ LOADS (§1.2) — never « — », which says none
    cols = ((_cell(f'<span data-val>{_usd(value)}</span>') if value is not None else ui.skeleton("span", cls="col"))
            + _cell(f'{_px(entry)} → ' + (f'<span data-px>{_px(mark)}</span>' if mark is not None
                                          else ui.skeleton("span", attrs=" data-px")))
            + (_cell(f'<b class="{_tone(pnl)}" data-pnl data-tone>{h(money(pnl))}</b>',
                     f'<span class="{_tone(pct)}" data-pct data-tone>{h(ui.signed_pct(pct))}</span>'
                     if pct is not None else "")
               if pnl is not None else ui.skeleton("span", cls="col"))
            + _cell(_px(pos.get("liq")) if book is not None else "—")
            + _tpsl_cell(tp, sl))
    data = (f' data-net="{market.net_tag()}" data-coin="{h(coin)}" data-kind="held" data-entry="{entry}"'
            f' data-size="{size}"' + (f' data-lev="{pos["leverage"]}"' if pos.get("leverage") else ""))
    #: ON A DESKTOP, UNDER THE NAME: its size and leverage, a strategy's name after (the mockups, § 1)
    under = h(" · ".join(x for x in (f"{_qty(size)} {ui.short(coin)}", lev) if x)) + by
    return _row(coin, href=href, pill=pill, lines=lines, value=_value(value), fig=_pnl(pnl), cols=cols, data=data,
                by=under)


def held_section(held, book, marks, anomalies) -> str:
    """THE APP'S POSITIONS (§1.3), as Hyperliquid states them when read — their size, entry, margin —, their TP and SL
    the trade's; unread, loading."""
    from . import web
    rows = []
    for f in held:
        coin = f["instrument"]
        dex = (book or {}).get("dexes", {}).get(_dex(coin), {})
        pos = (book or {}).get("positions", {}).get(coin)
        if pos is None and book is None:
            #: NO BOOK (no address): the trade's own fill, never a guess of Hyperliquid's margin
            p = web.position(f, marks.get(coin))
            pos = {"size": D(-1 if ui.is_short(f) else 1) * p["size"], "entry": p["entry"]} if p else None
        rows.append(_position(coin, pos, marks.get(coin), f=f, book=book, read=dex.get("read", book is None),
                              positions_read=book is None or dex.get("positions", False), anomalies=anomalies))
    return "".join(rows)


def orders_section(orders, marks=None) -> str:
    """« N PENDING ORDER(S) » (§1.3; M3, lot P4): each prepared entry authorised and not ended — its size and « Limit
    $142.00 », its value at that price and its state; on a desktop Size, the limit price and its kind, the price now,
    TP / SL. Nothing without."""
    from openinterests.orders import prepared
    if not orders:
        return ""
    rows = []
    for o in orders:
        if o["state"] is None:
            continue
        if o.get("elsewhere"):
            rows.append(_elsewhere(o["elsewhere"]))
            continue
        f = o["fiche"]
        coin, w = f["instrument"], f.get("wait") or {}
        side = "sell" if ui.is_short(f) else "buy"
        limit = bool(f.get("limit_order") or w.get("order"))
        state = {prepared.PREPARED: "Waiting" if w else "Being placed", prepared.SENDING: "Sending",
                 prepared.RESTING: "", prepared.PARTLY: "Partly filled"}[o["state"]]
        left = o["qty"] - o["filled"]
        how = f"{'Limit' if limit else 'Market'} {price_text(o['px'])}"
        #: EACH LEVEL THE ORDER CARRIES, « — » WITHOUT (framing 74, lot 4): no Target, or no stop and so no risk
        tp = D(str(f["target"]["price"])) if (f.get("target") or {}).get("price") else None
        sl = D(str(f["initial_stop"])) if f.get("initial_stop") else None
        mark = (marks or {}).get(coin)
        cols = (_cell(_usd(left * o["px"]))
                + _cell(_px(o["px"]), h(f"{'limit' if limit else 'market'} {side}".capitalize()))
                + _tpsl_cell(tp, sl) + _cell(_usd(left * abs(o["px"] - sl)) if sl is not None else "—")
                + _cell(h(state)))
        #: ITS SIDE AND ITS STATE'S ONE WORD (Vincent, 2026-11-10: « Long ou Short + Pending »; the word « On the book »
        #: since decision 6, 2026-11-21), as a position's — the word Markets' tag says
        #: « ON THE BOOK » ONLY FOR AN ORDER RESTING — its part filled keeps its rest there (Codex review of 4b78bbff: an
        #: entry waiting for its trigger, being placed or sent rests on no book): else its state's word
        #: NONE FOR AN ORDER RESTING (Vincent, 2026-11-21: « on s'en fout de on the book »): its side alone
        word = state
        rows.append(_row(coin, href=ui.page_href(f), pill=ui.side_pill(f) + (f'<span class="pill tag opill">{h(word)}</span>' if word else ""),
                         lines=f'<div class="sub">{h(_qty(left))} {h(ui.short(coin))} · {h(how)}</div>',
                         value=f'<div class="px">{_usd(left * o["px"])}</div>', fig=f'<div class="fig osz">{h(state)}</div>',
                         cols=cols, data=f' data-net="{market.net_tag()}" data-coin="{h(coin)}"',
                         by=h(f"{_qty(left)} {ui.short(coin)}")))
    #: THE ORDERS NOT READ (a session's account, Testnet switch lot P2): loading, uncounted — as an unread DEX's positions
    unread = "".join(f'<div class="row hold">{ui.skeleton("div", cls="sub blk")}</div>'
                     for o in orders if o["state"] is None)
    n = len(rows)
    return (f'<div class="plh"><span>{n} pending order{"s" if n != 1 else ""}</span></div>' + ORDER_COLUMNS
            + "".join(rows) if rows else "") + unread


def _elsewhere(o: dict) -> str:
    """AN ORDER THE APP DID NOT PLACE (Vincent, 2026-11-19: « tous les ordres ouverts du compte, y compris ceux passés sur
    Hyperliquid »), as Hyperliquid states it: its side and « Not managed », the label of a position opened elsewhere
    (Vincent, 2026-11-10); its size, kind and price, its value; no stop, Target nor risk of ours; « On the book », or
    « Partly filled » once part of it filled. Touched, the asset's page — no gesture of ours on it."""
    coin, buy = o["coin"], o.get("side") == "B"
    px = D(str(o["triggerPx"] if o.get("isTrigger") else o["limitPx"]))
    left, kind = D(str(o["sz"])), str(o.get("orderType") or "Limit")
    state = "Partly filled" if left < D(str(o.get("origSz") or left)) else ""
    cols = (_cell(_usd(left * px)) + _cell(_px(px), h(f"{kind} {'buy' if buy else 'sell'}".capitalize()))
            + _cell("—") + _cell("—") + _cell(h(state)))
    return _row(coin, href=ui.asset_href(coin), pill=_side(not buy) + '<span class="pill tag opill">Not managed</span>',
                lines=f'<div class="sub">{h(_qty(left))} {h(ui.short(coin))} · {h(kind)} {h(price_text(px))}</div>',
                value=f'<div class="px">{_usd(left * px)}</div>', fig=f'<div class="fig osz">{h(state)}</div>',
                cols=cols, data=f' data-net="{market.net_tag()}" data-coin="{h(coin)}"',
                by=h(f"{_qty(left)} {ui.short(coin)}"))


def outside_section(held, book, marks) -> str:
    """THE POSITIONS OPENED OUTSIDE THE APP (§1.3, decision 3 of §0ter), in Positions' own list after the app's, each
    labelled « Not managed » (Vincent, 2026-11-10; « Outside app » was not understood): the positions Hyperliquid holds
    on the markets already read that no trade of the app holds — size, TP/SL read, value, P&L; no R, no gesture. A DEX not read: its positions unknown, said
    by a loading line — never « nothing » (UNKNOWN is never FLAT)."""
    if book is None:
        return ""
    mine = {f["instrument"] for f in held}
    rows = [_position(coin, pos, marks.get(coin), book=book, read=book["dexes"].get(_dex(coin), {}).get("read"))
            for coin, pos in sorted(book["positions"].items()) if coin not in mine and pos["size"]]
    unread = any(not x.get("positions") for x in book["dexes"].values())
    if unread:
        rows.append(f'<div class="row hold">{ui.skeleton("div", cls="sub blk")}</div>')
    if not rows:
        return ""
    return "".join(rows)


def positions_body(fiches, *, marks, capture, book=None, orders=(), now_ms=None, anomalies=None, more=()) -> str:
    """PORTFOLIO › POSITIONS (Portfolio mandate rev. 3 §1.3, the v9 mockups): « Positions », every position — the app's,
    then those opened outside it, labelled (Vincent, 2026-11-10) —, then the pending orders; « No position » when none.
    `book` (`book()`), Hyperliquid's read; without, the app's records and the marks alone."""
    held = sorted((f for f in fiches if ui.is_open(f)), key=lambda x: x["execution"]["declared"]["at"])
    outside, listed = outside_section(held, book, marks), orders_section(orders, marks)
    mine = held_section(held, book, marks, anomalies)
    empty = "" if mine or listed or outside else '<div class="empty">No position</div>'
    n_pos = sum(1 for f in held) + sum(1 for c, x in ((book or {}).get("positions") or {}).items()
                                       if x["size"] and c not in {f["instrument"] for f in held})
    #: `more`, a desktop's other tabs `(key, label, html)` — Trade history and Funding (the mockups, § 5 and § 6)
    tabs = ui.tabs("ptab", (("pos", "Positions", n_pos),
                            ("ord", "Open orders", sum(1 for o in orders if o["state"] is not None)))
                   + tuple((k, label, 0) for k, label, _x in more))
    none = '<div class="empty dt">No position</div>' if not (mine or outside) else ""
    return (f'<div class="posx"><div class="posh"><b>Positions</b></div>{tabs}'
            f'<div data-ptab="pos" class="on">{COLUMNS if mine or outside else ""}{mine}{outside}{none}</div>'
            f'<div data-ptab="ord">{listed or """<div class="empty dt">No open order</div>"""}</div>'
            + "".join(f'<div data-ptab="{k}" class="dto">{x}</div>' for k, _l, x in more) + f'{empty}</div>')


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
    from openinterests.orders.record import IN_SERVICE_VERSION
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
#: TAKEN · NOT TAKEN, one constant: listed by the pages' policy (`policy._static`)
VIEWS_JS = ('<script>(function(){var b=document.querySelectorAll(".jseg .sg");b.forEach(function(x){'
            'x.addEventListener("click",function(){b.forEach(function(y){y.classList.toggle("sgon",y===x);});'
            'document.querySelectorAll("[data-view]").forEach(function(v){v.hidden=v.dataset.view!==x.dataset.v;});});});})();'
            '</script>')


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
    js = VIEWS_JS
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
                       {"price": float(pos["stop"]), "title": "Stop", "color": "#F0616D"},
                       {"price": float(f["target"]["price"]), "title": "Target", "color": "#3DD68C"}])
    sale = [o for o in orders if o.get("intent") == "take_profit"]
    if top is not None and f.get("rec_signal") is not None:
        #: A CLOSED RECOMMENDATION'S PAGE, v6 (Vincent, 2026-10-13)
        from openinterests.app import trade_view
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
    body = (_head(coin, "portfolio/journal/", f) + '<div class="tgrid"><div class="tchart">'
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
                          {"price": float(f["initial_stop"]), "title": "Stop", "color": "#F0616D"},
                          {"price": float(f["target"]["price"]), "title": "Target", "color": "#3DD68C"}])
    body = (_head(coin, "portfolio/journal/", f) + '<div class="tgrid"><div class="tchart">'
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
    from openinterests.execution import trader
    try:
        return trader.anomalies(root)
    except Exception:                                       # noqa: BLE001 — Positions never fails on its notes
        return {}


def pages(fiches, *, root, capture, marks, account, address, read=None, positions=None,
          journal=None, tops=None, read_funding=None, read_book=None, orders=(), keep_nets: bool = True,
          read_ms=None, held_book=None, numbers_of=()) -> dict:
    """Positions, the Journal, Performance, each CLOSED trade at its address (a trade running is
    its market view, `market.pages`) and each order's receipt at its own — the
    former addresses (`trade-…`, `order-…`) leading to them. Positions lists the open
    trades of `positions` — every plan and recommendation (2026-10-13) —, `fiches` by default; the Journal
    and Performance every trade of `journal` — the recommendations ended included (2026-10-13) —, `fiches`
    by default. A SESSION'S ACCOUNT (Testnet switch, lot P2: `pages.account_page`), no root: its book read
    (`held_book`) and its trades' records (`numbers_of`) given — one renderer for the trader's and any account's."""
    from openinterests.execution import testnet, trader
    positions = fiches if positions is None else positions
    listed = fiches if journal is None else journal
    log = market.read_lines(trader.paths(root)["journal"]) if root else []
    trades_log = market.read_lines(trader.paths(root)["trades"]) if root else []
    summary, closes = testnet.by_intention(trades_log), market.closed_at(trades_log)
    known = fills(root, address, log, read=read)
    from openinterests.market import capture as cap
    oi_24h = (cap.open_interests_at(root, capture["t_ms"] - cap.D_MINUS_1_MS)
              if tops and root and (capture or {}).get("t_ms") else {})
    journal = log
    #: THE FUNDING REALLY PAID (lot 4), read on only when a trade closed after the last read
    last = max(closes.values(), default=0)
    funding_rows = funding(mine(root), address, until_ms=last, now_ms=last, read=read_funding) if root and last else None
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
    #: THE BOOK DATED WHEN IT IS READ (served a154ef66: dated by the market's capture, minutes old, Risk said its
    #: free margin « — » and Balances « Updated » beside a read of the same minute): the render's own instant
    b = book(root, address, coins=held, now_ms=read_ms or (capture or {}).get("t_ms") or ms_now(), post=read_book,
             funds=True) if address and read_book is not None else held_book
    from . import portfolio_page as pf
    #: THE APP'S CLOSED TRADES, their market, close and number: a trade of the Trade journal that is one opens its
    #: History on the asset's page (Portfolio mandate rev. 3 §1.4)
    #: AND ITS ORIGIN, a strategy's or an idea's name (Trade Ideas mandate §7: « le Journal dit l'origine »; review of the
    #: journeys, 2026-11-12) — a free manual trade none
    #: AND ITS INITIAL RISK, ITS R'S DENOMINATOR (D2, Vincent, 2026-11-13): the risk its record keeps (`net_of`), else none
    numbers = list(numbers_of)
    for _at, v, *_ in closed_trades(listed, summary=summary, closes=closes):
        if (v.get("approval") or {}).get("number") is None:
            continue
        i = v["approval"]["intention_id"]
        origin = ui.strategy_name(v) if v.get("idea_name") or v.get("origin") != "manual" else None
        risk, exit_ms = (nets.get(i) or {}).get("risk_usd"), (nets.get(i) or {}).get("exit_ms")
        #: NAMED BY ITS OWN LAST EXIT FILL (independent review of 989672ec), else matched with none: no origin, no R
        if exit_ms is None:
            continue
        numbers.append((v["instrument"], exit_ms, v["approval"]["number"], origin, risk))
        nets[i] = dict(nets[i], coin=v["instrument"], number=v["approval"]["number"], origin=origin)
    #: ONCE A MINUTE, BY THE CALL THAT LISTS EVERY TRADE (independent review of 989672ec): a second call — the ended
    #: recommendations' pages alone — never rewrites it with a part of them
    if root and keep_nets:
        _write_nets(root, nets)
    #: PORTFOLIO AND ITS TRADE JOURNAL (Portfolio mandate rev. 3 §1.1, §1.4): the former pages send on to them
    files = {pf.file_of("Portfolio"): ui.shell("Portfolio", "Portfolio", pf.frame("Portfolio", positions_body(
                 positions, marks=marks, capture=capture, book=b, orders=orders, now_ms=(capture or {}).get("t_ms"),
                 anomalies=_anomalies(root), more=pf.history_tabs(numbers)), numbers, book=b)),
             pf.file_of("Trade journal"): ui.shell("Trade journal", "Portfolio", pf.frame(
                 "Trade journal", pf.journal_body(pf.TRADES, numbers))),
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
