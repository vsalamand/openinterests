"""RAISE THE STOP (framing `openinterests-reviews/111-raise-stop`, Vincent, 2026-12-23: « Ok »): ONE Telegram message when
an open INTRADAY trade touches +1R with its stop still on the loss side; none in swing, none after it.

- THE TRADE: the Journal's own (`history_figures.open_trades`, from the first fill off zero), its entry stop, its target
  and so its R the Journal's (`account.insights`): |average entry - the oldest stop placed on the loss side|, never
  changed by a stop moved later. An add moves the average entry and the level, a flip is a new trade. The size rebuilt
  must be Hyperliquid's, else silence and a new read. Fills and orders read when a position opens or changes, when a
  stop is first seen on a trade without one, and at the touch.
- THE PRICE (`Prices`): the last trade, by its own connection's 1m candles; read again over REST after a gap. In the
  minute of the opening, of the stop's placement or of an add, only the price of now counts, never an earlier extreme;
  a touch counts 15 minutes, past them only while the price is still there.
- AT THE TOUCH (`Watch.check`, one a minute at most): positions, open orders, fills and order history read again; sent
  only if the same position is open, a stop is active and on the loss side, the mark beyond the entry, the horizon
  intraday (`market.horizon`). A stop at the entry, or swing: final, noted, silent. A read failed: no message, a line
  in the log, tried again.
- ONCE: `<account>/spotting/raise-stop.json`, « sending » written before the call; a stop of the service between the two
  may lose a message, never double it. Testnet computes and notes, and sends nothing.

THE TRADE ALERTS (framing `openinterests-reviews/114-trade-alerts`, Vincent, 2026-12-24: « Oui »), whatever the horizon,
from the positions and the open orders of each minute, never the order history (`watch_orders`, `due`, `alert`):

- NO STOP: none protects the position, or part of it, at two reads in a row and at the send; the trade 2 minutes old, no
  entry half filled, no closing fill under 2 minutes ago. Once a trade, once more if the rest goes too.
- RISK ABOVE PLAN: the loss at the one stop at 1.5 times the planned loss, the same two reads; said again after a return
  under it, or one more planned loss. Silent while an entry rests, 15 minutes after a touch of +1R, or when the price is
  already past the planned one.
- THE PLANNED LOSS: at its stops 5 minutes after the position is first wholly covered on the loss side, the rest of the
  entry orders included; none at the entry then, nor for a trade first seen covered long after its opening.
- « Trade alerts » off (`link.trades`), none of the three messages.

Public reads only: no key, no order; nothing of the signed trading is imported (`tests/test_orders_actions.py`, WIRED)."""
from __future__ import annotations

import json
import logging
import time
from decimal import Decimal as D

from openinterests.account import files as account_files, history as AH, insights as I
from openinterests.app import history_figures as hf, ui
from openinterests.market import candles as cd, horizon, ws
from openinterests.spotting import counters as ct, limits as lm, link, live, send as sd, store, texts as tx

log = logging.getLogger(__name__)
#: THE BACKGROUND READER IT IS (`candles.BACKGROUND`), and the most one of its reads waits for its room, the prices held up
READER, WITHIN_S = "stop-watch", 10
FILE = "raise-stop.json"
MIN = 60_000
#: A TOUCH COUNTS THIS LONG; past it, only a price still at +1R
OLD_MS = 15 * MIN
#: A TRADE WITHOUT AN ACTIVE STOP, OR A TARGET WITHOUT ITS DAILY ATR, looked at again after this
LATER_MS = 5 * MIN
#: THE DAILY CANDLES KEPT ARE READ on their last one closed at most this long ago (a pass or two missed)
ATR_N, DAILY_OLD_MS = 14, 3 * 86_400_000
#: NO TRADE'S END YET, for the Journal's readers of a closed one
OPEN_MS = 1 << 62
#: FATES BESIDE THE SEND'S OWN: each one ends the trade
AT_ENTRY, SWING, NOTED = "at entry", "swing", "noted"
KEPT = 200
#: THE TRADE ALERTS: a trade's first minutes, and those after a closing fill, are its orders being placed
YOUNG_MS, PLAN_MS, SEEN_LATE_MS = 2 * MIN, 5 * MIN, 15 * MIN
OVER, SURE = D("1.5"), 2
#: LESS THAN THIS SHARE UNCOVERED is a size rounded
DUST = D("0.01")
NO_STOP, PART, RISK = "no_stop", "part", "risk"
#: THE CONNECTION: a ping every `PING_S`, dropped after `SILENT_S` without a message, opened again within 30 s
PING_S, SILENT_S, HEALTHY_S, BACKOFF_S = 5, 15, 60, (5, 10, 20, 30)
Unread = ct.Unread


def stops(coin: str, held, book: list) -> list:
    """THE STOPS THAT PROTECT the position: `orders.protections.stops`, written here because nothing outside the signed
    trading imports it; kept equal by `tests/test_raise_stop.py`."""
    entering = any(o.get("coin") == coin and not o.get("reduceOnly") for o in book)
    return [o for o in book if held and o.get("coin") == coin and o.get("isTrigger") and o.get("reduceOnly")
            and str(o.get("orderType", "")).startswith("Stop") and (o.get("isPositionTpsl") or not entering)]


def message(coin: str, side: str, entry, base: str) -> dict:
    """THE MESSAGE VALIDATED: two lines and one button, whose link names no price (the page reads the entry of then)."""
    return {"text": f"{tx._coin(coin, None)} {side} +1R\nMove stop to entry {ui.price_text(entry)}",
            "buttons": [("Move stop", f"{base.rstrip('/')}/asset/{ui.slug(coin)}/?stop=entry")]}


def dollars(x) -> str:
    return f"${x:,.0f}" if x >= 10 else f"${x:,.2f}"


def alert_message(coin: str, side: str, kind: str, base: str, *, mark, part=None, loss=None, planned=None, to=None) -> dict:
    """THE TRADE ALERTS' MESSAGES VALIDATED; the links name no price."""
    who, page = f"{tx._coin(coin, None)} {side}", f"{base.rstrip('/')}/asset/{ui.slug(coin)}/"
    if kind == PART:
        return {"text": f"{who} no stop on {part * 100:.0f}%", "buttons": [("View position", page)]}
    if kind == NO_STOP:
        return {"text": f"{who} no stop, price {ui.price_text(mark)}", "buttons": [("Set stop", f"{page}#stop")]}
    return {"text": f"{who} risk {dollars(loss)}, planned {dollars(planned)}\nMove stop to {ui.price_text(to)}, "
                    f"price {ui.price_text(mark)}", "buttons": [("Move stop", f"{page}?stop=plan")]}


def protection(coin: str, size: D, entry: D, book: list) -> dict:
    """WHAT THE BOOK SAYS OF A POSITION: `open` (the share no stop covers), `loss` (at its stops, from its average entry),
    `losing` (each stop on the loss side, further than break even), `one` (a single stop), `resting` (an entry order of its
    side) and `rest_loss` (its rest's, at the stop nearest the price), `half` (an entry partly filled)."""
    side, way, held = "B" if size > 0 else "A", 1 if size > 0 else -1, abs(size)
    mine = [o for o in book if o.get("coin") == coin]
    entries = [o for o in mine if not o.get("reduceOnly") and o.get("side") == side]
    own = stops(coin, size, book)
    #: A STOP RESTING THAT MAY BE AN ENTRY'S OR THE POSITION'S: which one is not known, nothing is said
    if len(own) < sum(1 for o in mine if o.get("isTrigger") and o.get("reduceOnly") and o.get("side") != side
                      and str(o.get("orderType", "")).startswith("Stop")):
        raise Unread("a stop of an entry order or of the position")
    rows = []
    for o in own:
        px = I.trigger_px(o)
        if px is None:
            raise Unread("a stop without its price")
        sz = D(str(o["sz"]))
        rows.append((px, held if o.get("isPositionTpsl") or sz == 0 else sz))
    rows.sort(reverse=size > 0)                         # the nearest to the price filled first
    left, loss = held, D(0)
    for px, sz in rows:
        took = min(left, sz)
        left, loss = left - took, loss + took * way * (entry - px)
    rest = [(I.trigger_px(o) if o.get("isTrigger") else D(str(o["limitPx"])), D(str(o["sz"]))) for o in entries]
    return {"open": left / held if left / held >= DUST else D(0), "loss": loss, "one": len(rows) == 1,
            "losing": bool(rows) and all(way * (entry - px) > entry * I.BREAK_EVEN for px, _s in rows),
            "resting": bool(entries), "half": any(D(str(o["sz"])) < D(str(o.get("origSz") or o["sz"])) for o in entries),
            "rest_loss": sum((max(D(0), s * way * (x - rows[0][0])) for x, s in rest), D(0)) if rows else D(0)}


def reader(root, net: str, *, clock=time.time, sleep=time.sleep, post=None):
    """`ask(body, wait=True)`: Hyperliquid's public `info` as « stop-watch », within the background's ceiling; `wait`
    False (the touch): counted, never waited for. The weight of a long answer is counted once it is known."""
    from openinterests.execution import network
    pacer = cd.pacer_for(root, READER, clock=clock, sleep=sleep, within=WITHIN_S)
    post = post or network.reader(net)

    def ask(body, wait=True):
        (pacer.spend if wait else pacer.count)(2 if body["type"] in cd.LIGHT_INFO else cd.BASE_WEIGHT)
        got = post(body)
        if isinstance(got, list) and len(got) >= 20:
            pacer.count(len(got) // 20)
        return got
    return ask


class Prices:
    """THE LAST TRADES OF THE MARKETS WATCHED: one connection, each market's 1m candle; the last minutes read over REST
    when a market is first watched and after each gap."""

    def __init__(self, ask, *, connect=ws.connect, clock=time.time):
        self.ask, self.connect, self.clock = ask, connect, clock
        self.coins, self.rows, self.last, self.holes = set(), {}, {}, {}
        self.conn, self.attempt = None, 0
        self.retry_at = self.opened = self.heard = self.pinged = 0.0

    @staticmethod
    def _sub(coin: str) -> dict:
        return {"type": "candle", "coin": coin, "interval": "1m"}

    def want(self, coins) -> None:
        was, self.coins = self.coins, set(coins)
        try:
            for coin in was - self.coins:
                for held in (self.rows, self.last, self.holes):
                    held.pop(coin, None)
                if self.conn:
                    self.conn.unsubscribe_from(self._sub(coin))
            for coin in self.coins - was:
                self.holes[coin] = 0
                if self.conn:
                    self.conn.subscribe_to(self._sub(coin))
        except ws.Dropped as exc:
            self._drop(str(exc))
        if not self.coins and self.conn:
            self.conn.close()
            self.conn = None

    def _drop(self, why: str) -> None:
        if self.conn:
            self.conn.close()
            #: THE DELAY STARTS AGAIN only after a connection that held, never at each one refused
            self.attempt = 0 if self.clock() - self.opened >= HEALTHY_S else self.attempt
        self.conn, self.last, self.holes = None, {}, dict.fromkeys(self.coins, 0)
        delay = BACKOFF_S[min(self.attempt, len(BACKOFF_S) - 1)]
        self.attempt, self.retry_at = self.attempt + 1, self.clock() + delay
        log.warning("prices: %s; next connection in %s s", why, delay)

    def step(self) -> bool:
        """The messages received within a second, and the gaps filled; False when there was nothing to wait on."""
        if not self.coins or (self.conn is None and self.clock() < self.retry_at):
            return False
        try:
            if self.conn is None:
                self.conn = self.connect()
                self.opened = self.heard = self.pinged = self.clock()
                for coin in sorted(self.coins):
                    self.conn.subscribe_to(self._sub(coin))
            if self.clock() - self.pinged >= PING_S:
                self.conn.ping()
                self.pinged = self.clock()
            got = self.conn.recv(1.0)
            for _ in range(200):
                if got is None:
                    break
                self.heard = self.clock()
                self._message(got)
                got = self.conn.recv(0)
            if self.clock() - self.heard > SILENT_S:
                raise ws.Dropped("silent")
            self._fill()
        except ws.Dropped as exc:
            self._drop(str(exc))
        return True

    def _message(self, got) -> None:
        data = got.get("data") if isinstance(got, dict) and got.get("channel") == "candle" else None
        for k in data if isinstance(data, list) else [data] if isinstance(data, dict) else ():
            if k.get("i") != "1m" or k.get("s") not in self.coins:
                continue
            try:
                self._row(k["s"], int(k["t"]), D(str(k["h"])), D(str(k["l"])))
                self.last[k["s"]] = D(str(k["c"]))
            except (KeyError, ValueError, ArithmeticError):
                log.warning("prices: a candle of %s not understood", k.get("s"))

    def _row(self, coin: str, t: int, high: D, low: D) -> None:
        rows = self.rows.setdefault(coin, {})
        was = rows.get(t, (high, low))
        rows[t] = (max(was[0], high), min(was[1], low))
        for old in [x for x in rows if x < t - OLD_MS - MIN]:
            del rows[old]

    def _fill(self) -> None:
        now = int(self.clock() * 1000)
        for coin, at in list(self.holes.items()):
            if now < at:
                continue
            try:
                #: THE MINUTE OPEN NOW INCLUDED: read as if a minute later
                rows = cd.read(coin, "1m", now // MIN * MIN - OLD_MS, now + MIN, post=self.ask)
                for k in rows:
                    self._row(coin, k["t"], k["h"], k["l"])
                if rows:                                # its last trade, unless the connection said a newer one
                    self.last.setdefault(coin, rows[-1]["c"])
                del self.holes[coin]
            except Exception as exc:                    # noqa: BLE001 — the gap stays, read again in a minute
                self.holes[coin] = now + MIN
                log.warning("prices: the last minutes of %s unread (%s)", coin, type(exc).__name__)

    def hit(self, coin: str, t: dict, now: int) -> "int | None":
        """WHEN THE PRICE LAST TOUCHED THE TRADE'S +1R, as far as the minutes held say: now for the last trade, else the
        end of the newest minute, opened after the opening, the stop and the last add, whose extreme reached it."""
        def reached(px):
            return px >= t["level"] if t["side"] == "Long" else px <= t["level"]
        if coin in self.last and reached(self.last[coin]):
            return now
        return max((min(m + MIN, now) for m, (high, low) in self.rows.get(coin, {}).items()
                    if m > t["since_ms"] // MIN * MIN and reached(high if t["side"] == "Long" else low)), default=None)


class Watch:
    """THE ACCOUNTS' OPEN TRADES AND THEIR ONE MESSAGE. `trades`: `{(address, coin): {pos: (size, entry), trade, next:
    when to read it (None: not before the position changes), tries, hit, retry}}`."""

    def __init__(self, root, net: str, environ, *, ask, prices: Prices, base: str, token=None, call=sd.call,
                 clock=time.time, sleep=time.sleep):
        self.root, self.net, self.environ, self.ask, self.prices = root, net, environ, ask, prices
        self.base, self.token, self.call, self.clock, self.sleep = base, token, call, clock, sleep
        self.trades, self.next_poll, self.next_check, self.put_off = {}, 0, 0, set()
        self.forced = False                             # this minute's one trade read past the room: taken
        #: THE TRADE ALERTS: `{(address, coin): {key, opened_ms, closing_ms, covered_ms, late, seen: {kind: reads}}}`
        self.guards, self.now_polled, self.next_alert, self.gone = {}, None, 0, {}
        #: THE ORDERS' READS WITHOUT ROOM, since when; one a minute goes past it, the oldest, whatever the accounts
        self.late, self.book_forced = {}, False

    def now(self) -> int:
        return int(self.clock() * 1000)

    def folder(self, address: str):
        return account_files.account_root(self.root, address, self.net)

    def accounts(self) -> dict:
        """`{address: chat}`: the accounts spotting checks (`live.checked`), on Mainnet those alone whose « Trade
        alerts » are on with a chat. The day's limits (quiet) never silence this message."""
        op = sd.operator(self.root, self.environ, self.net)
        out = {}
        for a in dict.fromkeys([op, *(p.name for p in account_files.accounts_with_data(self.root, self.net))]):
            if not a or not (a == op or live.checked(self.root, a)):
                continue
            chat = sd.chat_of(self.root, a, self.environ, self.net)
            if self.net != "mainnet" or (chat and link.trades(lm.profile_doc(self.folder(a)))):
                out[a] = chat
        return out

    # -- the reads -----------------------------------------------------------------------------------------------------

    def positions(self, address: str, wait=True) -> dict:
        """`{coin: (signed size, average entry, mark)}` of the main dex and xyz; one unread, the read fails."""
        out = {}
        for dex in ct.DEXES:
            answer = self.ask({"type": "clearinghouseState", "user": address, "dex": dex}, wait)
            held, _value, _free = ct._positions(answer)
            entries = {r["position"]["coin"]: r["position"]["entryPx"] for r in answer["assetPositions"]
                       if r["position"]["coin"] in held}
            out.update({c: (size, D(str(entries[c])), mark) for c, (size, mark) in held.items()})
        return out

    def book(self, address: str, coin: str, wait=True) -> list:
        got = self.ask({"type": "frontendOpenOrders", "user": address, "dex": ct.dex_of(coin)}, wait)
        if not isinstance(got, list):
            raise Unread("open orders unread")
        return got

    def fills(self, address: str, wait=True) -> list:
        """The account's fills: those its pages keep (`history.kept_fills`, never written here), read on to now."""
        with account_files.account(address):
            rows = AH.kept_fills(self.root, self.net) or []
        start = max((int(x["time"]) for x in rows), default=0)
        return rows + AH._forward(lambda body: self.ask(body, wait), {"type": "userFillsByTime", "user": address}, start,
                                  {x["tid"] for x in rows}, lambda x: x["tid"], AH.FILLS_CAP)

    def learn(self, address: str, coin: str, size: D, wait=True, was=None) -> dict:
        """THE OPEN TRADE AS THE JOURNAL WILL READ IT, with its `key`, its `level` (+1R; None without a stop on the loss
        side) and `since_ms`, before which no price counts; `done` when its fate is written. The same trade as `was`, its
        stop and target known: never read again (its R and its target never change; the order history weighs 120)."""
        t = hf.open_trades(self.fills(address, wait)).get(coin)
        if t is None or t["held"] != size:
            raise Unread("the fills do not make the position")
        t.update(closed_ms=OPEN_MS, key=f"{coin} {t['side']} {t['opened_ms']}", level=None)
        t["done"] = t["key"] in self.state(address)
        if t["done"]:
            return t
        if was and was["target"] is not None and all(t[k] == was[k] for k in ("key", "entry", "added_ms")):
            return was
        got = self.ask({"type": "historicalOrders", "user": address}, wait)
        if not isinstance(got, list):
            raise Unread("order history unread")
        kept = AH._load(self.folder(address) / I.ORDERS_FILE, {}).get("rows") or []
        orders = I.orders_by_oid(kept + got)
        I.judge(t, [I.order_stops(t, orders, I.oldest(orders))])
        I.judge_target(t, [I.order_targets(t, orders, I.oldest(orders))])
        if I.NOT_KNOWN in (t["stop_status"], t["target_status"]):
            raise Unread("the entry's order is not in the order history")
        if t["entry_stop"] is not None:
            level = 2 * t["entry"] - t["entry_stop"]
            if (level > t["entry"]) == (t["side"] == "Long"):
                t.update(level=level, since_ms=max(t["opened_ms"], t["stop_ms"], t["added_ms"]))
        return t

    def atr(self, coin: str, now: int) -> "D | None":
        """The market's ATR 14 1D on its Daily candles kept; None when they are missing, too few or old."""
        from openinterests.ideas import indicators
        from openinterests.market.kept_candles import stored
        rows = stored(self.root, coin, "1d")[-indicators.WINDOW:]
        if len(rows) <= ATR_N or rows[-1]["t"] < now - DAILY_OLD_MS:
            return None
        return indicators.atr_last(rows, ATR_N)

    # -- the fates -----------------------------------------------------------------------------------------------------

    def state(self, address: str) -> dict:
        try:
            got = json.loads((self.folder(address) / store.DIR / FILE).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        if not isinstance(got, dict):
            raise Unread(f"{FILE} unread")
        return got

    def note(self, address: str, key: str, fate: str, reason=None) -> None:
        doc = dict(self.state(address), **{key: {"fate": fate, "reason": reason, "at_ms": self.now()}})
        newest = sorted(doc, key=lambda k: doc[k]["at_ms"])[-KEPT:]
        store._replace(self.folder(address) / store.DIR / FILE, {k: doc[k] for k in newest})
        log.info("%s %s: %s%s", address[:10], key, fate, f" ({reason})" if reason else "")

    # -- the minute ----------------------------------------------------------------------------------------------------

    def poll(self, now: int) -> None:
        """THE POSITIONS, EACH MINUTE: a new one or one changed read whole; an account unread keeps its trades. A read
        refused its room by the other readers is counted, not waited for, the next minute (Mainnet, 2026-12-24: up to 7
        minutes in a row unread): the positions never older than two minutes for want of room, 4 a minute an account."""
        accounts, self.forced, self.book_forced, self.now_polled = self.accounts(), False, False, now
        self.late = {s: at for s, at in self.late.items() if any(a == s[0] and ct.dex_of(c) == s[1] for a, c in self.trades)}
        for address in accounts:
            wait = address not in self.put_off
            self.put_off.discard(address)               # one read past the room, whatever its answer
            try:
                held = self.positions(address, wait)
            except cd.Deferred:
                self.put_off.add(address)
                log.info("%s: positions read next minute, no room", address[:10])
                continue
            except Exception as exc:                    # noqa: BLE001 — unread is never flat
                self._leave(address)
                log.warning("%s: positions unread (%s)", address[:10], type(exc).__name__)
                continue
            for coin, (size, entry, _mark) in held.items():
                w = self.trades.get((address, coin))
                if w is None or w["pos"] != (size, entry):
                    w = self.trades[address, coin] = {"pos": (size, entry), "trade": None, "next": 0, "tries": 0,
                                                      "hit": None, "retry": 0}
                if w["next"] is not None and now >= w["next"]:
                    self._read(address, coin, w, now)
            for key in [k for k in self.trades if k[0] == address and k[1] not in held]:
                del self.trades[key]
            self.watch_orders(address, held, now, wait)
        for key in [k for k in self.trades if k[0] not in accounts]:
            del self.trades[key]
        self.guards = {k: g for k, g in self.guards.items() if k in self.trades}
        self.prices.want(c for (_a, c), w in self.trades.items() if self._armed(w))

    @staticmethod
    def _armed(w: dict) -> bool:
        return w["trade"] is not None and w["trade"]["level"] is not None and not w["trade"]["done"]

    def _read(self, address: str, coin: str, w: dict, now: int) -> None:
        size, wait = w["pos"][0], not w.get("put_off") or self.forced
        if not wait:                                    # one a minute: several together would eat the orders' room
            self.forced, w["put_off"] = True, False
        try:
            if w["trade"] is None or self._loss_stop(w["trade"], coin, size, self.book(address, coin, wait), now):
                w["trade"] = self.learn(address, coin, size, wait)
            without = not w["trade"]["done"] and w["trade"]["stop_status"] == I.WITHOUT_STOP
            w["next"], w["tries"] = now + LATER_MS if without else None, 0
        except cd.Deferred as exc:                      # no room this minute: counted a next one, in its turn
            w["next"], w["put_off"] = now + MIN, True
            log.info("%s %s: trade not read yet (%s)", address[:10], coin, exc)
        except Exception as exc:                        # noqa: BLE001 — silence, read again: 1 min, 2, 4 … an hour
            w["next"], w["tries"], w["failed"] = now + min(2 ** w["tries"], 60) * MIN, w["tries"] + 1, now
            log.warning("%s %s: trade unread (%s)", address[:10], coin, exc)

    @staticmethod
    def _loss_stop(t: dict, coin: str, size: D, book: list, now: int) -> "bool | None":
        """Whether the active stop nearest the price is on the loss side of the average entry, further than break even;
        None without an active stop."""
        px = [I.trigger_px(o) for o in stops(coin, size, book)]
        if None in px:
            raise Unread("a stop without its price")
        return I.loss_side(t, now, max(px) if size > 0 else min(px)) if px else None

    # -- the touch -----------------------------------------------------------------------------------------------------

    def touch(self, now: int) -> None:
        for (_address, coin), w in self.trades.items():
            if self._armed(w):
                w["hit"] = self.prices.hit(coin, w["trade"], now) or w["hit"]
        ready = [(w["retry"], key) for key, w in self.trades.items()
                 if self._armed(w) and w["hit"] is not None and now - w["hit"] < OLD_MS and now >= w["retry"]]
        if not ready or now < self.next_check:
            return
        address, coin = min(ready)[1]
        w = self.trades[address, coin]
        self.next_check = w["retry"] = now + MIN
        try:
            self.check(address, coin, w, now)
        except Exception as exc:                        # noqa: BLE001 — no message, said, tried again
            log.warning("%s %s: +1R touched, not checked (%s: %s)", address[:10], coin, type(exc).__name__, exc)

    def check(self, address: str, coin: str, w: dict, now: int) -> None:
        """EVERYTHING READ AGAIN, the lightest first, then the one message."""
        accounts = self.accounts()
        size, entry, mark = self.positions(address, wait=False).get(coin) or (None, None, None)
        if address not in accounts or (size, entry) != w["pos"]:
            self.next_poll = now                        # closed or changed: read whole there
            return
        if not (mark > entry if size > 0 else mark < entry):
            return
        lost = self._loss_stop(w["trade"], coin, size, self.book(address, coin, wait=False), now)
        if lost is None:
            w["retry"] = now + LATER_MS
            return
        was, t = w["trade"], self.learn(address, coin, size, wait=False, was=w["trade"])
        w["trade"] = t
        if (t["key"], t["level"]) != (was["key"], was["level"]):
            w["hit"] = self.prices.hit(coin, t, now) if self._armed(w) else None
        if not self._armed(w) or w["hit"] is None or now - w["hit"] >= OLD_MS:
            return
        if not lost:
            return self._end(address, t, AT_ENTRY)
        atr = None if t["target"] is None else self.atr(coin, now)
        if t["target"] is not None and atr is None:
            w["retry"] = now + LATER_MS
            raise Unread("a target without its daily ATR")
        if horizon.read(t["target"], t["entry"], atr, lm.style(self.folder(address)))[0] != horizon.INTRADAY:
            return self._end(address, t, SWING)
        if self.net != "mainnet":
            return self._end(address, t, NOTED)
        self._end(address, t, sd.SENDING)
        fate, reason, _id = sd.one(self.token, sd.payload(accounts[address], message(coin, t["side"], entry, self.base)),
                                   call=self.call)
        self.note(address, t["key"], fate, reason)

    def _end(self, address: str, t: dict, fate: str) -> None:
        self.note(address, t["key"], fate)
        t["done"] = True

    # -- the trade alerts ----------------------------------------------------------------------------------------------

    def watch_orders(self, address: str, held: dict, now: int, room=True) -> None:
        """THE OPEN ORDERS OF THE DEXES HELD, each minute, and what they say of each position. A read failed breaks the two
        in a row; one put off counts for nothing. The minute full (`room` False: the positions were read past it), one read
        of 20 a minute goes past it for all the accounts, each in its turn: the orders' room is never eaten."""
        try:
            #: THE TRADES CLOSED FORGOTTEN FIRST, their planned loss with them
            #: — at the second read without them: one empty answer never erases what was sent
            doc = store.trade_alerts(self.folder(address))
            absent, was = set(doc) - set(held), self.gone.get(address, set())
            self.gone[address] = absent
            if absent & was:
                self._write(address, {c: d for c, d in doc.items() if c not in absent & was})
        except Exception as exc:                        # noqa: BLE001 — nothing is sent while its state is not read
            self._leave(address)
            return log.warning("%s: trade alerts unread (%s)", address[:10], exc)
        for dex in sorted({ct.dex_of(c) for c in held}):
            coins, slot = [c for c in held if ct.dex_of(c) == dex], (address, dex)
            first = min(self.late, key=self.late.get) == slot if self.late else not room
            force = first and not self.book_forced
            if not force and not room:
                self.late.setdefault(slot, now)
                continue
            self.book_forced = self.book_forced or force
            try:
                book = self.book(address, coins[0], wait=not force)
                self.late.pop(slot, None)
            except cd.Deferred:
                self.late.setdefault(slot, now)
                continue
            except Exception as exc:                    # noqa: BLE001 — unread is never « no stop »
                log.warning("%s: open orders unread (%s)", address[:10], type(exc).__name__)
                self.late.pop(slot, None)
                book = None
            for coin in coins:
                try:
                    if book is None:
                        raise Unread("open orders unread")
                    self._guard(address, coin, held[coin], book, now)
                except cd.Deferred:
                    pass
                except Exception as exc:                # noqa: BLE001 — silence, the two reads counted again
                    self._unsure(address, coin)
                    log.info("%s %s: protection not known (%s)", address[:10], coin, exc)

    def _leave(self, address: str) -> None:
        """AN ACCOUNT UNREAD GIVES ITS TURN BACK: it never holds the others' read past the room."""
        self.late = {s: at for s, at in self.late.items() if s[0] != address}

    def _unsure(self, address: str, coin: str) -> None:
        if (address, coin) in self.guards:
            self.guards[address, coin]["seen"] = {}

    def _opened(self, address: str, coin: str, size: D) -> dict:
        """THE TRADE OPEN, FROM THE FILLS ALONE: +1R's when it is read; its order history incomplete, the fills read here
        after each of its tries, until they make the position."""
        w = self.trades[address, coin]
        t = w["trade"] or w.get("open")
        if t is None:
            if w.get("failed") != self.now_polled:
                raise Unread("fills not read yet")
            t = hf.open_trades(self.fills(address)).get(coin)
            if t is None or t["held"] != size:
                raise Unread("the fills do not make the position")
            w["open"] = t
        return t

    def _guard(self, address: str, coin: str, pos: tuple, book: list, now: int) -> None:
        size, entry, _mark = pos
        t = self._opened(address, coin, size)
        key, opening = f"{coin} {t['side']} {t['opened_ms']}", "B" if size > 0 else "A"
        p = protection(coin, size, entry, book)
        g = self.guards.get((address, coin))
        if g is None or g["key"] != key:
            #: FIRST SEEN COVERED LONG AFTER ITS OPENING (the service just started): what was planned is not known
            late = p["open"] == 0 and now - t["opened_ms"] > SEEN_LATE_MS
            g = self.guards[address, coin] = {"key": key, "side": t["side"], "opened_ms": t["opened_ms"], "covered_ms": None,
                                              "late": late, "seen": {}}
        g["closing_ms"] = max((int(x["time"]) for x in t["fills"] if x["side"] != opening), default=0)
        g["pos"], mine = (size, entry), self._mine(address, coin, key)
        if (mine.get("size"), mine.get("entry")) != (str(size), str(entry)):
            mine = self._keep(address, coin, g)         # THE TRADE OPEN NOW, in the place of the one before it
        if "planned" not in mine and not g["late"]:
            whole = p["open"] == 0 and (p["losing"] or g["covered_ms"] is not None)
            if whole and g["covered_ms"] is None:
                g["covered_ms"] = now
            if whole and now - g["covered_ms"] >= PLAN_MS:
                planned = p["loss"] + p["rest_loss"] if p["losing"] else None
                mine = self._keep(address, coin, g, planned=None if planned is None else str(planned))
        kinds = self._wrong(mine, g, p, pos, now)
        g["seen"] = {k: g["seen"].get(k, 0) + 1 for k in kinds}
        if RISK in mine and mine.get("planned") and p["open"] == 0 and p["loss"] < OVER * D(mine["planned"]):
            self._keep(address, coin, g, risk=None)     # back under it: said again if it comes back

    def _wrong(self, mine: dict, g: dict, p: dict, pos: tuple, now: int) -> list:
        """What a read says to send, the fates written left out."""
        size, entry, mark = pos
        if p["open"] > 0:
            if now - g["opened_ms"] < YOUNG_MS or now - g["closing_ms"] < YOUNG_MS or p["half"] or NO_STOP in mine:
                return []
            return [NO_STOP] if p["open"] == 1 else [] if PART in mine else [PART]
        if not mine.get("planned") or not p["one"] or p["resting"]:
            return []
        planned, said = D(mine["planned"]), mine.get(RISK)
        to = entry - (planned if size > 0 else -planned) / abs(size)
        past = mark <= to if size > 0 else mark >= to
        if p["loss"] < OVER * planned or past or (said and p["loss"] < D(said["loss"]) + planned):
            return []
        return [RISK]

    def _mine(self, address: str, coin: str, key: str) -> dict:
        got = store.trade_alerts(self.folder(address)).get(coin) or {}
        return got if got.get("key") == key else {}

    def _write(self, address: str, doc: dict) -> None:
        store._replace(self.folder(address) / store.DIR / store.TRADE_ALERTS, doc)

    def _keep(self, address: str, coin: str, g: dict, **more) -> dict:
        mine = {**self._mine(address, coin, g["key"]), "key": g["key"], "size": str(g["pos"][0]),
                "entry": str(g["pos"][1]), **more}
        mine = {k: v for k, v in mine.items() if v is not None or k == "planned"}
        self._write(address, {**store.trade_alerts(self.folder(address)), coin: mine})
        return mine

    def due(self, now: int) -> None:
        """ONE ALERT A MINUTE AT MOST, no stop before risk; its minute its own: a +1R checked again and again for one
        account never holds the others'."""
        if now < self.next_alert:
            return
        ready = []
        for key, g in self.guards.items():
            w = self.trades[key]
            for kind, n in g["seen"].items():
                #: +1R TOUCHED: its message moves the stop to the entry, the risk with it
                if n >= SURE and not (kind == RISK and w["hit"] is not None and now - w["hit"] < OLD_MS):
                    ready.append((kind == RISK, key, kind))
        if not ready:
            return
        _last, (address, coin), kind = min(ready)
        self.next_alert = now + MIN
        self.guards[address, coin]["seen"] = {}         # sent or not, two reads again
        try:
            self.alert(address, coin, kind, now)
        except Exception as exc:                        # noqa: BLE001 — no message, said, tried again
            log.warning("%s %s: %s not checked (%s: %s)", address[:10], coin, kind, type(exc).__name__, exc)

    def alert(self, address: str, coin: str, kind: str, now: int) -> None:
        """POSITION AND ORDERS READ AGAIN, then the message, its fate written before the call."""
        accounts, g = self.accounts(), self.guards[address, coin]
        pos = self.positions(address, wait=False).get(coin)
        if address not in accounts or pos is None or pos[:2] != self.trades[address, coin]["pos"]:
            return
        size, entry, mark = pos
        p = protection(coin, size, entry, self.book(address, coin, wait=False))
        mine = self._mine(address, coin, g["key"])
        if kind not in self._wrong(mine, g, p, pos, now):
            return
        planned = D(mine["planned"]) if kind == RISK else None
        to = entry - (planned if size > 0 else -planned) / abs(size) if kind == RISK else None
        body = alert_message(coin, g["side"], kind, self.base, mark=mark, part=p["open"], loss=p["loss"], planned=planned, to=to)

        def fate(word, reason=None):
            self._keep(address, coin, g, **{kind: {"fate": word, "reason": reason, "at_ms": now, "loss": str(p["loss"])}})
            log.info("%s %s: %s %s%s", address[:10], g["key"], kind, word, f" ({reason})" if reason else "")
        if self.net != "mainnet":
            return fate(NOTED)
        fate(sd.SENDING)
        word, reason, _id = sd.one(self.token, sd.payload(accounts[address], body), call=self.call)
        fate(word, reason)

    def step(self) -> None:
        if not self.prices.step():
            self.sleep(1)
        now = self.now()
        if now >= self.next_poll:
            self.next_poll = now + MIN
            self.poll(now)
        self.touch(now)
        self.due(now)

    def run(self, stop=lambda: False) -> None:
        while not stop():
            self.step()
        self.prices.want(())
