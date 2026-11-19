"""A SMALL HYPERLIQUID TESTNET BOOK for the Momentum trader's tests.

It claims no fidelity to Hyperliquid beyond the shapes the frozen readers
of `hl_transport.py` accept, and the behaviours the test names. What it
models, explicitly:

- an IOC limit buy fills at the mark when the mark is at or under its
  limit (a fraction of it when `ioc_fraction` says so), otherwise answers
  the documented error « Order could not immediately match… »; a
  reduce-only IOC sale (a close) alike, never more than the position;
- a reduce-only trigger (stop) rests and fires when `tick` puts the mark at
  or under it: a market sale at the mark, under the SAME oid, its status
  « triggered » for `triggered_reads` status reads, then « filled »;
- a reduce-only GTC limit sale rests and fills at its price when the mark
  reaches it;
- a cancel by cloid removes a resting order (status « canceled »), or
  answers the documented error when nothing rests;
- the margin (Vincent, 2026-10-08): each contract's max leverage in `meta`,
  its mode and leverage set by `update_leverage` and read back by
  `activeAssetData` (cross at the max until set — a market's existing
  setting), the free margin `withdrawable`, and an open position's
  `leverage` and `liquidationPx` — Hyperliquid's published isolated formula,
  for a long and for a short, unless `liq_px` imposes one.

The signer is STRICT: `__slots__`, the SDK's own signatures, and a `Cloid`
required (the wiring converts) — a permissive double has twice hidden the
real SDK's contract (memory, 2026-09).
"""
from __future__ import annotations

import time
from decimal import ROUND_FLOOR, Decimal

D = Decimal
ACCOUNT = "0x" + "c3" * 20
AGENT = "0x" + "a7" * 20
NO_MATCH = "Order could not immediately match against any resting orders. asset=1"


class Book:
    def __init__(self, *, coins=None, now_ms=1_790_000_000_000, candles=None):
        coins = coins or {"COINA": (0, "3.45")}
        self.szd = {c: d for c, (d, _) in coins.items()}
        self.marks = {c: D(m) for c, (_, m) in coins.items()}
        #: EACH MARKET'S MID (`midPx`, the book's — `allMids`' definition), its mark unless a test sets another; None: an
        #: empty book, no mid
        self.mid_px: dict = {}
        self.positions: dict = {}
        self.resting: dict = {}
        self.status: dict = {}               # cloid -> [status, oid, reads_left_triggered]
        self.fills: list = []
        self.next_oid, self.next_tid = 5000, 1
        self.t = now_ms
        self.ioc_fraction = D(1)
        #: A REMAINDER THAT RESTS (Mainnet readiness plan, M3): the part of an entry not filled stays on the book under
        #: its oid and cloid, as a Gtc limit's does, instead of an Ioc's cancellation
        self.rest_remainder = False
        #: A CANCEL WITHOUT EFFECT: answered « success », the order still resting (an answer proves nothing)
        self.cancel_noop: set = set()
        self.triggered_reads = 0
        self.reject_next = None              # an error text for the next order
        #: A MODIFY REFUSED (« Cannot modify canceled or filled order »), and one without effect on the child
        self.reject_modify = False
        self.reject_modify_child = False
        #: THE LIMIT ALONE REFUSED (« invalid price »), its stop accepted; and a part filled just before the modify
        self.reject_modify_parent = False
        self.fill_before_modify = None
        #: EVERY MODIFY FROM THE N-TH CALL REFUSED (a change going back refused too)
        self.reject_modify_from_call = None
        self.modify_calls = 0
        #: A MODIFY WHOSE ANSWER IS LOST: « applied » (the exchange did it) or « not applied »
        self.modify_lost = None
        self.candles = candles or {}
        self.calls: list = []
        #: Resting limit orders the price reached without filling them (the
        #: queue ahead was not consumed): a Target touched is not a sale.
        self.queued: set = set()
        #: The account's agents, as `userRole` answers them publicly.
        self.agents = {AGENT: ACCOUNT}
        #: THE MARGIN: {coin: max leverage} (10× for a coin added later), {coin: (mode, leverage)} as set, the free margin
        self.max_leverage = {c: 10 for c in coins}
        #: ITS MARGIN TABLES, AS `meta` PUBLISHES THEM (`margin.market_bounds`): {coin: table id} — by default its maximum
        #: leverage, one tier (an id under 50, Hyperliquid's docs) —, and the tables of an id from 50 (`[[id, {...}]]`)
        self.table_id: dict = {}
        self.margin_tables: list = []
        self.leverage: dict = {}
        self.withdrawable = D("1000")
        #: THE FREE MARGIN OF A BUILDER'S DEX (swing mandate, lot 1a): `clearinghouseState` with `dex` states that
        #: DEX's positions and withdrawable alone; the main one, without `dex`, its own
        self.dex_withdrawable: dict = {}
        self.reject_leverage = None          # an error text for the next update_leverage
        self.ignore_leverage = False         # answers ok, changes nothing (the read back differs)
        self.liq_px = None                   # imposes the open position's liquidation price
        self.entry_px: dict = {}
        self.signer = StrictSigner(self)

    # -- the market moves --------------------------------------------------------------

    def tick(self, coin: str, mark) -> None:
        self.t += 1000
        self.marks[coin] = D(str(mark))
        for oid, o in sorted(self.resting.items()):
            if o["coin"] != coin:
                continue
            m = self.marks[coin]
            #: BOTH SIDES (a short's protection is a BUY stop above, its Target a BUY limit below)
            sell = o["side"] == "A"
            if o["trigger"] is not None and (m <= o["trigger"] if sell else m >= o["trigger"]):
                self._fill_resting(oid, o, m, triggered=True)
            elif o["trigger"] is None and (m >= o["limit"] if sell else m <= o["limit"]) and oid not in self.queued:
                self._fill_resting(oid, o, o["limit"], triggered=False)

    def _fill_resting(self, oid, o, px, *, triggered):
        held = self.positions.get(o["coin"], D(0))
        #: reduce-only reduces what is held on the other side: a sale a long, a buy a short
        reducible = held if o["side"] == "A" else -held
        qty = min(o["sz"], reducible) if o["reduce_only"] else o["sz"]
        del self.resting[oid]
        if qty <= 0:
            self.status[o["cloid"]] = ["reduceOnlyCanceled", oid, 0]
            return
        self._fill(o["coin"], oid, o["side"], qty, px)
        self.status[o["cloid"]] = ["filled", oid, self.triggered_reads if triggered else 0]

    def _fill(self, coin, oid, side, qty, px):
        self.t += 1
        sign = 1 if side == "B" else -1
        if not self.positions.get(coin):
            self.entry_px[coin] = px                 # an opening, long or short
        self.positions[coin] = self.positions.get(coin, D(0)) + sign * qty
        self.fills.append({"coin": coin, "px": str(px), "sz": str(qty), "side": side,
                           "time": self.t, "oid": oid, "tid": self.next_tid,
                           "fee": str((px * qty * D("0.00045")).quantize(D("0.000001")))})
        self.next_tid += 1

    def _oid(self) -> int:
        self.next_oid += 1
        return self.next_oid

    # -- the signed verbs (called by the strict signer) -----------------------------------

    def order(self, name, is_buy, sz, limit_px, order_type, reduce_only, cloid):
        self.calls.append({"verb": "order", "coin": name, "buy": is_buy, "sz": sz,
                           "px": limit_px, "type": order_type, "reduce_only": reduce_only,
                           "cloid": cloid, "expires_after": self.signer.expires_after})
        if self.reject_next:
            why, self.reject_next = self.reject_next, None
            return _error(why)
        size, px = D(str(sz)), D(str(limit_px))
        if size != size.quantize(D(1).scaleb(-self.szd[name]), rounding=ROUND_FLOOR):
            return _error("Order has invalid size.")
        held = self.positions.get(name, D(0))
        #: REDUCE-ONLY reduces the other side only: a sale a long, a buy a short
        reducible = -held if is_buy else held
        if reduce_only and reducible <= 0:
            return _error("Reduce only order would increase position.")
        oid = self._oid()
        if "limit" in order_type and order_type["limit"]["tif"] == "Ioc":
            m = self.marks[name]
            if (is_buy and m > px) or (not is_buy and m < px):
                return _error(NO_MATCH)
            qty = (size * self.ioc_fraction).quantize(D(1).scaleb(-self.szd[name]),
                                                      rounding=ROUND_FLOOR)
            if reduce_only:
                qty = min(qty, reducible)
            if qty <= 0:
                return _error(NO_MATCH)
            self._fill(name, oid, "B" if is_buy else "A", qty, m)
            self.status[cloid] = ["filled" if qty == size else "canceled", oid, 0]
            if self.rest_remainder and qty < size and not reduce_only:
                self.resting[oid] = {"coin": name, "side": "B" if is_buy else "A", "sz": size - qty,
                                     "limit": px * D("0.5") if is_buy else px * 2, "trigger": None,
                                     "reduce_only": False, "cloid": cloid}
                self.status[cloid] = ["open", oid, 0]
            return _ok({"filled": {"totalSz": str(qty), "avgPx": str(m), "oid": oid}})
        if "trigger" in order_type:
            trig = D(str(order_type["trigger"]["triggerPx"]))
            self.resting[oid] = {"coin": name, "side": "B" if is_buy else "A", "sz": size,
                                 "limit": px, "trigger": trig, "reduce_only": reduce_only,
                                 "cloid": cloid}
        else:
            self.resting[oid] = {"coin": name, "side": "B" if is_buy else "A", "sz": size,
                                 "limit": px, "trigger": None, "reduce_only": reduce_only,
                                 "cloid": cloid}
        self.status[cloid] = ["open", oid, 0]
        return _ok({"resting": {"oid": oid}})

    def fill_part(self, cloid, qty, px=None):
        """A PART OF A RESTING ORDER FILLED (Mainnet readiness plan, M3): the rest stays resting under its oid."""
        oid, o = next((k, v) for k, v in self.resting.items() if v["cloid"] == cloid)
        qty = D(str(qty))
        self._fill(o["coin"], oid, o["side"], qty, D(str(px)) if px is not None else o["limit"])
        if qty >= o["sz"]:
            del self.resting[oid]
            self.status[cloid] = ["filled", oid, 0]
        else:
            o["sz"] -= qty

    def bulk(self, requests, grouping):
        """A PREPARED ENTRY (Mainnet readiness plan, M3): the parent, a limit Gtc, and its attached stop — the child
        LISTED and `open` from the placing, as measured on Testnet (2026-10-20), cancelled with a parent cancelled."""
        assert grouping == "normalTpsl" and len(requests) == 2, (grouping, requests)
        parent, child = requests
        answer = self.order(parent["coin"], parent["is_buy"], parent["sz"], parent["limit_px"], parent["order_type"],
                            parent["reduce_only"], parent["cloid"].to_raw())
        self.calls[-1]["verb"] = "bulk"
        self.calls[-1]["child"] = {**child, "cloid": child["cloid"].to_raw()}
        status = answer["response"]["data"]["statuses"][0]
        if "error" in status:
            return answer
        poid = (status.get("resting") or status.get("filled"))["oid"]
        oid = self._oid()
        self.resting[oid] = {"coin": child["coin"], "side": "B" if child["is_buy"] else "A", "sz": D(str(child["sz"])),
                             "limit": D(str(child["limit_px"])), "trigger": D(str(child["order_type"]["trigger"]["triggerPx"])),
                             "reduce_only": True, "cloid": child["cloid"].to_raw(), "parent": poid}
        self.status[child["cloid"].to_raw()] = ["open", oid, 0]
        return {"status": "ok", "response": {"type": "order", "data": {"statuses": [status, "waitingForFill"]}}}

    def modify(self, requests):
        """HYPERLIQUID'S MODIFY, AS THE TRIAL OF 2026-11-08 MEASURED IT: each order named by its cloid keeps it under a
        NEW oid, its size and price the new ones; a child stays attached to its parent (re-pointed to the new oid), but
        moves only when modified itself. A gone or filled order: « Cannot modify canceled or filled order »."""
        if self.modify_lost == "not applied":
            self.modify_lost = None
            raise ConnectionError("no answer")
        lost, self.modify_lost = self.modify_lost == "applied", None
        answer = self._modify(requests)
        if lost:
            raise ConnectionError("no answer")
        return answer

    def _modify(self, requests):
        self.modify_calls += 1
        if self.reject_modify_from_call is not None and self.modify_calls >= self.reject_modify_from_call:
            self.calls.append({"verb": "modify", "requests": []})
            return {"status": "ok", "response": {"type": "order", "data": {"statuses": [
                {"error": "Cannot modify canceled or filled order"} for _ in requests]}}}
        if self.fill_before_modify is not None:
            parent = requests[0]["oid"].to_raw()
            self.fill_part(parent, self.fill_before_modify)
            self.fill_before_modify = None
        self.calls.append({"verb": "modify", "requests": [
            {"cloid": m["oid"].to_raw(), "sz": m["order"]["sz"], "px": m["order"]["limit_px"],
             "type": m["order"]["order_type"], "reduce_only": m["order"]["reduce_only"]} for m in requests]})
        statuses = []
        for m in requests:
            cloid, order = m["oid"].to_raw(), m["order"]
            found = next(((k, v) for k, v in self.resting.items() if v["cloid"] == cloid), None)
            child = found is not None and found[1].get("parent") is not None
            if found is None or self.reject_modify or (child and self.reject_modify_child) \
                    or (not child and self.reject_modify_parent):
                statuses.append({"error": "Cannot modify canceled or filled order"})
                continue
            old, o = found
            size = D(str(order["sz"]))
            if size != size.quantize(D(1).scaleb(-self.szd[o["coin"]]), rounding=ROUND_FLOOR):
                statuses.append({"error": "Order has invalid size."})
                continue
            trig = (order["order_type"].get("trigger") or {}).get("triggerPx")
            new = self._oid()
            del self.resting[old]
            o.update(sz=size, limit=D(str(order["limit_px"])), trigger=None if trig is None else D(str(trig)))
            self.resting[new] = o
            for c in self.resting.values():
                if c.get("parent") == old:
                    c["parent"] = new
            self.status[cloid] = ["open", new, 0]
            statuses.append({"resting": {"oid": new, "cloid": cloid}})
        return {"status": "ok", "response": {"type": "order", "data": {"statuses": statuses}}}

    def cancel(self, name, cloid):
        self.calls.append({"verb": "cancel", "coin": name, "cloid": cloid})
        if cloid in self.cancel_noop:
            return {"status": "ok", "response": {"type": "cancel", "data": {"statuses": ["success"]}}}
        for oid, o in list(self.resting.items()):
            if o["cloid"] == cloid:
                del self.resting[oid]
                self.status[cloid] = ["canceled", oid, 0]
                for coid, c in list(self.resting.items()):          # measured: the child goes with its parent
                    if c.get("parent") == oid:
                        del self.resting[coid]
                        self.status[c["cloid"]] = ["canceled", coid, 0]
                return {"status": "ok", "response": {"type": "cancel", "data": {
                    "statuses": ["success"]}}}
        return {"status": "ok", "response": {"type": "cancel", "data": {"statuses": [
            {"error": "Order was never placed, already canceled, or filled. asset=1"}]}}}

    # -- the public reads ------------------------------------------------------------------

    def _listing(self, c) -> dict:
        top = self.max_leverage.get(c, 10)
        return {"name": c, "szDecimals": self.szd[c], "maxLeverage": top, "marginTableId": self.table_id.get(c, top)}

    def http(self, body):
        kind = body["type"]
        if kind == "allMids":                       # the reference mid a market exit starts from (M1)
            return {c: str(m) for c, m in self.marks.items()}
        if kind == "meta":
            return {"universe": [self._listing(c) for c in sorted(self.marks)], "marginTables": list(self.margin_tables)}
        if kind == "metaAndAssetCtxs":
            names = sorted(self.marks)
            return [{"universe": [self._listing(c) for c in names], "marginTables": list(self.margin_tables)},
                    [{"markPx": str(self.marks[c]),
                      "midPx": (lambda m: None if m is None else str(m))(self.mid_px.get(c, self.marks[c]))}
                     for c in names]]
        if kind == "userFunding":
            #: THE FUNDING THE ACCOUNT PAID (lot 4), from `startTime` on; none unless a test sets it
            return [dict(x) for x in getattr(self, "funding", []) if int(x["time"]) >= int(body.get("startTime", 0))]
        if kind == "openOrders":
            return [{"coin": o["coin"], "limitPx": str(o["limit"]), "oid": oid,
                     "side": o["side"], "sz": str(o["sz"]), "timestamp": self.t}
                    for oid, o in sorted(self.resting.items())]
        if kind == "frontendOpenOrders":
            return [{"coin": o["coin"], "side": o["side"], "limitPx": str(o["limit"]),
                     "sz": str(o["sz"]), "oid": oid, "timestamp": self.t,
                     "isTrigger": o["trigger"] is not None,
                     "triggerPx": str(o["trigger"] or "0.0"), "reduceOnly": o["reduce_only"],
                     "orderType": "Stop Market" if o["trigger"] is not None else "Limit"}
                    for oid, o in sorted(self.resting.items()) if _on(o["coin"], body)]
        if kind == "userRole":
            if body["user"] in self.agents:
                return {"role": "agent", "data": {"user": self.agents[body["user"]]}}
            return {"role": "user" if body["user"] == ACCOUNT else "missing"}
        if kind == "clearinghouseState":
            return {"assetPositions": [{"type": "oneWay", "position": self._position(c, n)}
                                       for c, n in sorted(self.positions.items()) if n and _on(c, body)],
                    "marginSummary": {"accountValue": "1000.0"},
                    "withdrawable": str(self.dex_withdrawable.get(body["dex"], D(0)) if body.get("dex")
                                        else self.withdrawable)}
        if kind == "activeAssetData":
            mode, lev = self.leverage.get(body["coin"], ("cross", self.max_leverage.get(body["coin"], 10)))
            return {"user": body["user"], "coin": body["coin"],
                    "leverage": {"type": mode, "value": lev}}
        if kind == "userFills":
            return [dict(f) for f in reversed(self.fills)]
        if kind == "orderStatus":
            got = self.status.get(body["oid"])
            if got is None:
                return {"status": "unknownOid"}
            st, oid, lag = got
            if lag > 0:
                got[2] -= 1
                st = "triggered"
            return {"status": "order", "order": {"order": {"oid": oid}, "status": st,
                                                 "statusTimestamp": self.t}}
        if kind == "l2Book":
            #: ONE LEVEL EACH SIDE, the ask at the mark: an IOC at the ask fills there.
            px = str(self.marks[body["coin"]])
            #: an optional SPREAD under the mark for the bid (a short sells there); none by default
            bid = str(self.marks[body["coin"]] - getattr(self, "spread", D(0)))
            return {"coin": body["coin"], "time": self.t,
                    "levels": [[{"px": bid, "sz": "1000000", "n": 1}],
                               [{"px": px, "sz": "1000000", "n": 1}]]}
        if kind == "candleSnapshot":
            req = body["req"]
            return [dict(r) for r in self.candles.get(req["coin"], [])
                    if req["startTime"] <= r["t"] <= req["endTime"]]
        raise AssertionError(f"read not modelled: {kind}")

    def _position(self, coin, net):
        """A position as `clearinghouseState` states it: its mode and leverage as set, its
        liquidation by Hyperliquid's published isolated formula at its entry —
        `entry − side × margin_available / size / (1 − l × side)`, l = 1 / (2 × max leverage) —
        none for a long at 1× (no liquidation above zero)."""
        mode, lev = self.leverage.get(coin, ("cross", self.max_leverage.get(coin, 10)))
        entry = self.entry_px.get(coin, self.marks[coin])
        side = 1 if net > 0 else -1
        l = D(1) / (2 * D(self.max_leverage.get(coin, 10)))
        if self.liq_px is not None:
            liq = str(self.liq_px)
        elif side > 0 and lev <= 1:
            liq = None
        else:
            available = entry / D(lev) - entry * l        # per unit of size
            liq = str(entry - side * available / (1 - l * side))
        #: AS HYPERLIQUID STATES IT, WHOLE (2026-11-05: without these the pages could not read the position — its
        #: leverage said « — »): its value at the mark, its unrealized P&L, its return on the margin, the margin used,
        #: the funding paid since it opened
        mark = D(str(self.marks.get(coin, entry)))
        value = abs(D(str(net))) * mark
        margin = abs(D(str(net))) * entry / D(lev)
        pnl = D(str(net)) * (mark - entry)
        return {"coin": coin, "szi": str(net), "entryPx": str(entry), "liquidationPx": liq,
                "leverage": {"type": mode, "value": lev}, "positionValue": str(value), "unrealizedPnl": str(pnl),
                "returnOnEquity": str(pnl / margin if margin else D(0)), "marginUsed": str(margin),
                "cumFunding": {"allTime": "0", "sinceOpen": "0", "sinceChange": "0"}}

    def update_leverage(self, leverage, name, is_cross):
        self.calls.append({"verb": "update_leverage", "leverage": leverage, "coin": name,
                           "cross": is_cross})
        if self.reject_leverage:
            text, self.reject_leverage = self.reject_leverage, None
            return {"status": "err", "response": text}
        if not self.ignore_leverage:
            self.leverage[name] = ("cross" if is_cross else "isolated", leverage)
        return {"status": "ok", "response": {"type": "default"}}


class StrictSigner:
    """The SDK `Exchange`'s verbs used here, with its signatures."""

    __slots__ = ("book", "expires_after")
    DEFAULT_SLIPPAGE = 0.05

    def __init__(self, book):
        self.book = book
        self.expires_after = None

    def set_expires_after(self, value):
        if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
            raise TypeError(f"expires_after in milliseconds: {value!r}")
        self.expires_after = value

    def order(self, name, is_buy, sz, limit_px, order_type, reduce_only=False, cloid=None,
              builder=None):
        return self.book.order(name, is_buy, sz, limit_px, order_type, reduce_only,
                               cloid.to_raw())

    def market_open(self, name, is_buy, sz, px=None, slippage=0.05, cloid=None,
                    builder=None):
        raise AssertionError("an opening at market is never sent by the Momentum trader")

    def market_close(self, coin, sz=None, px=None, slippage=0.05, cloid=None, builder=None):
        raise AssertionError("market_close is not a verb of the execution layer")

    def _slippage_price(self, name, is_buy, slippage, px=None):
        m = D(str(px)) if px else self.book.marks[name]
        return float(m * (1 + D(str(slippage))) if is_buy else m * (1 - D(str(slippage))))

    def cancel_by_cloid(self, name, cloid):
        return self.book.cancel(name, cloid.to_raw())

    def bulk_orders(self, order_requests, builder=None, grouping="na"):
        return self.book.bulk(order_requests, grouping)

    def bulk_modify_orders_new(self, modify_requests):
        return self.book.modify(modify_requests)

    def update_leverage(self, leverage: int, name: str, is_cross: bool = True):
        if isinstance(leverage, bool) or not isinstance(leverage, int):
            raise TypeError(f"leverage is an int: {leverage!r}")
        return self.book.update_leverage(leverage, name, is_cross)


def _ok(status):
    return {"status": "ok", "response": {"type": "order", "data": {"statuses": [status]}}}


def _error(text):
    return {"status": "ok", "response": {"type": "order", "data": {"statuses": [
        {"error": text}]}}}


class Mainnet:
    """Mainnet's public info, as the recommendation reads it: `allMids`
    and closed 4-hour candles in Hyperliquid's raw shape."""

    def __init__(self, mids, candles=None):
        self.mids = {c: str(m) for c, m in mids.items()}
        self.candles = candles or {}
        self.reads: list = []
        #: AN IDEA'S PRICES (framing 61 §5.3): 1h and 1m candles flat at the mid but `moves[(coin, interval)][t]`,
        #: `(low, high)` or None (missing); an interval in `unread` fails; the mark is `marks`, else the mid
        self.moves, self.unread, self.marks = {}, set(), {}
        #: A SLOW PRICE SERVICE: each read answers after `latency` seconds — or, given a shorter `timeout`, times out then
        self.latency = 0.0

    def _prices(self, req):
        iv, coin = req["interval"], req["coin"]
        if iv in self.unread:
            raise OSError("unread")
        step, moved, flat = {"1h": 3_600_000, "1m": 60_000}[iv], self.moves.get((coin, iv), {}), self.mids[coin]
        return [{"s": coin, "i": iv, "t": t, "T": t + step - 1, "o": lo, "h": hi, "l": lo, "c": lo, "v": "1"}
                for t in range(-(-req["startTime"] // step) * step, req["endTime"] + 1, step)
                if moved.get(t, 0) is not None for lo, hi in [moved.get(t) or (flat, flat)]]

    def __call__(self, body, timeout=None):
        self.reads.append(body["type"])
        if self.latency:
            time.sleep(min(self.latency, timeout or self.latency))
            if timeout is not None and self.latency > timeout:
                raise TimeoutError("timed out")
        if body["type"] == "allMids":
            return dict(self.mids)
        if body["type"] == "metaAndAssetCtxs":
            names = sorted(self.mids)
            return [{"universe": [{"name": n} for n in names]}, [{"markPx": self.marks.get(n, self.mids[n])} for n in names]]
        if body["type"] == "candleSnapshot" and body["req"]["interval"] in ("1h", "1m"):
            return self._prices(body["req"])
        if body["type"] == "candleSnapshot":
            req, step = body["req"], 4 * 3600 * 1000
            return [{"s": req["coin"], "i": "4h", "t": t, "T": t + step - 1, "o": str(c),
                     "h": str(max(c, lo)), "l": str(lo), "c": str(c), "v": "1"}
                    for t, (c, lo) in sorted(self.candles.get(req["coin"], {}).items())
                    if req["startTime"] <= t <= req["endTime"]]
        raise AssertionError(f"Mainnet read not modelled: {body['type']}")


def _on(coin: str, body: dict) -> bool:
    """A coin on the DEX a read names (`dex`), the main one without: « xyz:HOOD » on xyz, « COINA » on the main."""
    dex = body.get("dex") or ""
    return (coin.split(":")[0] if ":" in coin else "") == dex
