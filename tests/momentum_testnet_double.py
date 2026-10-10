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
  answers the documented error when nothing rests.

The signer is STRICT: `__slots__`, the SDK's own signatures, and a `Cloid`
required (the wiring converts) — a permissive double has twice hidden the
real SDK's contract (memory, 2026-09).
"""
from __future__ import annotations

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
        self.positions: dict = {}
        self.resting: dict = {}
        self.status: dict = {}               # cloid -> [status, oid, reads_left_triggered]
        self.fills: list = []
        self.next_oid, self.next_tid = 5000, 1
        self.t = now_ms
        self.ioc_fraction = D(1)
        self.triggered_reads = 0
        self.reject_next = None              # an error text for the next order
        self.candles = candles or {}
        self.calls: list = []
        #: Resting limit orders the price reached without filling them (the
        #: queue ahead was not consumed): a Target touched is not a sale.
        self.queued: set = set()
        #: The account's agents, as `userRole` answers them publicly.
        self.agents = {AGENT: ACCOUNT}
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

    def cancel(self, name, cloid):
        self.calls.append({"verb": "cancel", "coin": name, "cloid": cloid})
        for oid, o in list(self.resting.items()):
            if o["cloid"] == cloid:
                del self.resting[oid]
                self.status[cloid] = ["canceled", oid, 0]
                return {"status": "ok", "response": {"type": "cancel", "data": {
                    "statuses": ["success"]}}}
        return {"status": "ok", "response": {"type": "cancel", "data": {"statuses": [
            {"error": "Order was never placed, already canceled, or filled. asset=1"}]}}}

    # -- the public reads ------------------------------------------------------------------

    def http(self, body):
        kind = body["type"]
        if kind == "meta":
            return {"universe": [{"name": c, "szDecimals": self.szd[c]}
                                 for c in sorted(self.marks)]}
        if kind == "metaAndAssetCtxs":
            names = sorted(self.marks)
            return [{"universe": [{"name": c, "szDecimals": self.szd[c]} for c in names]},
                    [{"markPx": str(self.marks[c])} for c in names]]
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
                    for oid, o in sorted(self.resting.items())]
        if kind == "userRole":
            if body["user"] in self.agents:
                return {"role": "agent", "data": {"user": self.agents[body["user"]]}}
            return {"role": "user" if body["user"] == ACCOUNT else "missing"}
        if kind == "clearinghouseState":
            return {"assetPositions": [{"position": {"coin": c, "szi": str(n)}}
                                       for c, n in sorted(self.positions.items()) if n],
                    "marginSummary": {"accountValue": "1000.0"}}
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


class StrictSigner:
    """The SDK `Exchange`'s four verbs used here, with its signatures."""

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
        m = self.book.marks[name]
        return float(m * (1 + D(str(slippage))) if is_buy else m * (1 - D(str(slippage))))

    def cancel_by_cloid(self, name, cloid):
        return self.book.cancel(name, cloid.to_raw())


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

    def __call__(self, body):
        self.reads.append(body["type"])
        if body["type"] == "allMids":
            return dict(self.mids)
        if body["type"] == "candleSnapshot":
            req, step = body["req"], 4 * 3600 * 1000
            return [{"s": req["coin"], "i": "4h", "t": t, "T": t + step - 1, "o": str(c),
                     "h": str(max(c, lo)), "l": str(lo), "c": str(c), "v": "1"}
                    for t, (c, lo) in sorted(self.candles.get(req["coin"], {}).items())
                    if req["startTime"] <= t <= req["endTime"]]
        raise AssertionError(f"Mainnet read not modelled: {body['type']}")
