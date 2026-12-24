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

    def now(self) -> int:
        return int(self.clock() * 1000)

    def folder(self, address: str):
        return account_files.account_root(self.root, address, self.net)

    def accounts(self) -> dict:
        """`{address: chat}`: the accounts spotting checks (`live.checked`), on Mainnet those alone whose « Watchlist
        alerts » are on with a chat. The day's limits (quiet) never silence this message."""
        op = sd.operator(self.root, self.environ, self.net)
        out = {}
        for a in dict.fromkeys([op, *(p.name for p in account_files.accounts_with_data(self.root, self.net))]):
            if not a or not (a == op or live.checked(self.root, a)):
                continue
            chat = sd.chat_of(self.root, a, self.environ, self.net)
            if self.net != "mainnet" or (chat and link.on(lm.profile_doc(self.folder(a)), followed=a == op)):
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
        accounts, self.forced = self.accounts(), False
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
        for key in [k for k in self.trades if k[0] not in accounts]:
            del self.trades[key]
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
            w["next"], w["tries"] = now + min(2 ** w["tries"], 60) * MIN, w["tries"] + 1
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

    def step(self) -> None:
        if not self.prices.step():
            self.sleep(1)
        now = self.now()
        if now >= self.next_poll:
            self.next_poll = now + MIN
            self.poll(now)
        self.touch(now)

    def run(self, stop=lambda: False) -> None:
        while not stop():
            self.step()
        self.prices.want(())
