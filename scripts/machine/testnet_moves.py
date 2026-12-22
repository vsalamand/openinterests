"""« MOVE » AND « REMOVE » OF THE ORDER SHOWN, PLAYED ONCE ON TESTNET through the relay's own code (`orders.relay`), on
Hyperliquid Testnet's real answers: a long and a short on `--coin`, a long on `--builder` (an `xyz:` market). On each,
one position of about $25 (two buys of $12.5: its reduce and what is left both above Hyperliquid's $10), then:
    1. two fixed stops at one price, of different sizes, and a fixed Target, none with a cloid; the stop shown moved
    2. the same press again, from the page not yet drawn: refused, nothing sent
    3. the Target moved
    4. a stop moved elsewhere between the page and the press: refused, nothing sent
    5. the position reduced below a stop's size, that stop moved: its own size kept
    6. a Stop Limit, then a Take Profit Limit: its move refused, nothing sent; removed
    7. of two stops alike, the one shown removed, the other left
For each: what was sent and answered, what Hyperliquid lists before and after (oid, trigger, size, reduce-only, type),
what the app says; a change accepted is one order sent, its type and its side as they were. THE FIRST SURPRISE STOPS IT.
At the end of each position, whatever happened: it is closed reduce-only, three times at most, each wider, READ AT ZERO,
then every order of the market is cancelled — a position left keeps its stops, and it is said; then all of it read once
more. Every line is written to a file too (`--log`), said first: a pipe lost changes nothing.

    systemd-run --wait --pipe --collect -p EnvironmentFile=/run/openinterests-momentum/testnet.env \\
        -p WorkingDirectory=<this code> /root/openinterests/.venv-trader/bin/python \\
        scripts/machine/testnet_moves.py --send [--coin AVAX] [--builder xyz:MSTR]

Without `--send`: what it would read and do, nothing read nor sent. Its key as `testnet_trial.py`'s: the trader's own
environment, through the one wiring (`execution.wiring`), never read, printed or written here. Its bounds are in the
code: Testnet only; no order nor position of the account on these markets before the first send; $20 an order at most.
The relay's state (its session, its sequence) in a folder of its own, removed at the end: the service's is not touched.
Exit: 0 all as expected and clean; 1 a surprise, clean; 2 or 3 refused, nothing sent; 4 something left; 5 not read."""
from __future__ import annotations

import argparse
import datetime
import json
import os
import secrets
import signal
import sys
import tempfile
import time
from decimal import ROUND_CEILING, ROUND_UP, Decimal as D
from email.message import Message
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

NETWORK, BASE = "testnet", "https://api.hyperliquid-testnet.xyz"
CAP = D(20)
LOT, STOPS, SIGNER = D("12.5"), (D(13), D(16)), "https://trial.invalid"
#: HOW FAR FROM THE PRICE EACH TRIGGER RESTS: none within 5 %
FAR = {"first": D("0.08"), "moved": D("0.07"), "elsewhere": D("0.06"), "again": D("0.05"), "limit": D("0.09"),
       "its limit": D("0.095")}
#: ITS CLOSE'S LIMIT PAST THE PRICE, each try wider
WIDER = (D("0.03"), D("0.06"), D("0.10"))
#: WHERE EACH LINE IS WRITTEN BESIDE THE OUTPUT (`main`)
LOG = None
KEYS = ("oid", "orderType", "triggerPx", "limitPx", "sz", "side", "reduceOnly", "isPositionTpsl", "cloid")


class Refused(Exception):
    """A bound not met before the first send."""


class Surprise(Exception):
    """Not what was expected: nothing more is played."""


def say(**line) -> None:
    text = json.dumps(line, default=str, ensure_ascii=False)
    if LOG is not None:
        try:
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except OSError:
            pass                                            # said below all the same
    try:
        print(text, flush=True)
    except (OSError, ValueError):                           # the pipe lost: the trial, its cleaning and its end go on
        sys.stdout = open(os.devnull, "w")


class Trial:
    """The account, its relay (`trading`, over `hl`) and its key's signature (`sign(action, nonce, expires)`)."""

    def __init__(self, trading, store, account: str, sign, *, pause=time.sleep):
        from openinterests.account import sessions
        self.tr, self.store, self.account, self.sign, self.pause = trading, store, account, sign, pause
        self.cookie = f"{sessions.COOKIE_NAME}={store.open(account, chain_id=421614)}"
        self.sent, self.nonce, real = [], 0, trading.hl.exchange

        def exchange(payload):
            line = {"action": payload["action"], "answer": None}
            self.sent.append(line)
            line["answer"] = real(payload)
            return line["answer"]
        trading.hl.exchange = exchange

    # -- Hyperliquid, as the page and another hand ---------------------------------------------------------------------

    def read(self, kind: str, coin: str):
        dex = coin.split(":")[0] if ":" in coin else ""
        return self.tr.hl.info({"type": kind, "user": self.account, **({"dex": dex} if dex else {})})

    def book(self, coin: str) -> list:
        return [o for o in self.read("frontendOpenOrders", coin) if o["coin"] == coin]

    def held(self, coin: str) -> D:
        rows = self.read("clearinghouseState", coin)["assetPositions"]
        return next((D(str(r["position"]["szi"])) for r in rows if r["position"]["coin"] == coin), D(0))

    def page(self, coin: str) -> dict:
        """The position's line as a page draws it: the orders whose prices it shows named."""
        from openinterests.orders import relay as RL
        got = [p for p in RL.held_positions({"": self.read("clearinghouseState", coin)}, self.book(coin)) if p["coin"] == coin]
        if not got:
            raise Surprise("no position on the page")
        return got[0]

    def send(self, prepared) -> dict:
        """Another hand's action, signed by the same key, outside the relay."""
        self.nonce = max(int(time.time() * 1000), self.nonce + 1)
        return self.tr.hl.exchange({"action": prepared.action, "nonce": self.nonce, "vaultAddress": None,
                                    "signature": self.sign(prepared.action, self.nonce, prepared.expires_after),
                                    "expiresAfter": prepared.expires_after})

    def must(self, prepared) -> None:
        answer = self.send(prepared)
        data = (answer.get("response") or {}).get("data") if isinstance(answer.get("response"), dict) else None
        if answer.get("status") != "ok" or any(isinstance(x, dict) and "error" in x for x in (data or {}).get("statuses") or ()):
            raise Surprise(f"Hyperliquid refused: {answer}")

    def _call(self, method, path, body=None, query=None, origin=None):
        m = Message()
        m["Cookie"] = self.cookie
        if origin:
            m["Origin"] = origin
        status, out, _h = self.tr.answer(method, path, query or {}, body or {}, m, self.store)
        return status, out

    def press(self, coin: str, gesture: str, **body) -> str:
        """A press as the page's loop plays it (`app.wallet`), to its last word."""
        from openinterests.orders import relay as RL
        body, x, end = {"coin": coin, "gesture": gesture, "gid": secrets.token_hex(16), **body}, None, time.time() + 90
        while time.time() < end:
            if not (x and x.get("id")):
                status, x = self._call("POST", RL.PREPARE_PATH, body)
                if status != 200 or x.get("done"):
                    return str(x.get("say"))
            if x.get("wait"):
                self.pause(x["wait"] / 1000)
            if not x.get("id"):
                x = None
                continue
            status, got = self._call("GET", RL.PREPARED_PATH, query={"id": [x["id"]]}, origin=SIGNER)
            if status != 200:
                x = None
                continue
            if got["isMainnet"] or got["account"] != self.account:
                raise Surprise("an action not Testnet's or not this account's: not signed")
            status, x = self._call("POST", RL.RELAY_PATH, {"id": x["id"], "signature": self.sign(
                got["action"], got["nonce"], got["expiresAfter"])})
            if status != 200 or x.get("done"):
                return str(x.get("say"))
        raise Surprise("no end after 90 s")

    # -- one step, printed and judged ----------------------------------------------------------------------------------

    def step(self, name: str, coin: str, act, want: "str | None", after, one: "str | None" = None) -> None:
        """`act()` played: what the app says is `want` (None: another hand's), the book then `after(before, now)` — read
        for 5 s at most, a listing may be late —, exactly one action sent, of type `one` when it is given. Refused (`after`
        None): nothing sent, the book the same."""
        before, n = self.book(coin), len(self.sent)
        said = act()
        now = self.book(coin)
        for _ in range(5):
            if after is None or after(before, now):
                break
            self.pause(1)
            now = self.book(coin)
        rows = lambda xs: [{k: o.get(k) for k in KEYS} for o in xs]                                     # noqa: E731
        ok = said == want and (after(before, now) if after else self.sent[n:] == [] and rows(before) == rows(now)) \
            and (one is None or [x["action"]["type"] for x in self.sent[n:]] == [one])
        say(step=name, coin=coin, ok=bool(ok), says=said, expected=want, sent=self.sent[n:], position=self.held(coin),
            before=rows(before), after=rows(now))
        if not ok:
            raise Surprise(name)

    def free(self, coin: str) -> dict:
        """The market's facts, the account holding nothing there — else refused."""
        f = self.tr._facts(self.account, coin)
        if f["position"] or self.book(coin):
            raise Refused(f"{coin}: the account holds a position or an order there")
        if f["mark"] is None:
            raise Refused(f"{coin}: no price")
        return f

    def play(self, coin: str, long: bool) -> None:
        from openinterests.execution.l4.intention import BUY, SELL, representable_price
        from openinterests.orders import actions as A, relay as RL, sequences as S
        f = self.free(coin)
        a, szd, mark = f["asset"], f["szd"], f["mark"]
        until = lambda: A.expiry(int(time.time() * 1000))                                               # noqa: E731

        def px(share, up, mark=mark):
            return D(str(representable_price(float(mark * (1 + share if up else 1 - share)), side=SELL if up else BUY,
                                             sz_decimals=szd, ecart=D(0))))

        def size(usd):
            x = (usd / mark).quantize(D(1).scaleb(-szd), rounding=ROUND_UP)
            if x * mark * (1 + FAR["its limit"]) > CAP:
                raise Refused(f"{coin}: {x} is over ${CAP}")
            return x
        lot, (small, big) = size(LOT), map(size, STOPS)
        if not lot < big or small == big or big >= 2 * lot:
            raise Refused(f"{coin}: its sizes are too coarse for this trial")
        stop = {k: px(v, not long) for k, v in FAR.items()}
        target = {k: px(FAR[k], long) for k in ("first", "moved", "again", "limit", "its limit")}
        text = lambda x: f"{x.normalize():f}"                                                           # noqa: E731

        def trigger(kind, at, sz, limit=None):
            return A.orders([A.trigger_order(a, is_buy=not long, size=sz, trigger_px=at, tpsl=kind, limit_px=limit)],
                            expires_after=until())

        def market(buy, sz, reduce=False, past=WIDER[0]):
            now = self.tr._facts(self.account, coin)["mark"] or mark
            return A.orders([A.limit_order(a, is_buy=buy, size=sz, limit_px=px(past, buy, now), tif="Ioc",
                                           reduce_only=reduce)], expires_after=until())

        def close(held, past):
            #: ITS WHOLE SIZE IN EQUAL PARTS OF $20 AT MOST: none under Hyperliquid's $10
            now = self.tr._facts(self.account, coin)["mark"] or mark
            parts = (abs(held) * px(past, held < 0, now) / CAP).to_integral_value(rounding=ROUND_CEILING)
            part = (abs(held) / parts).quantize(D(1).scaleb(-szd), rounding=ROUND_UP)
            if part * px(past, held < 0, now) > CAP:
                part -= D(1).scaleb(-szd)
            return market(held < 0, part, True, past)
        at = lambda xs, p, sz=None: [o for o in xs if D(str(o["triggerPx"])) == p                       # noqa: E731
                                     and (sz is None or D(str(o["sz"])) == sz) and o["reduceOnly"] and not o["isPositionTpsl"]]
        others = lambda xs, oid: {o["oid"]: (o["triggerPx"], o["sz"]) for o in xs if o["oid"] != oid}   # noqa: E731
        side = "long" if long else "short"
        try:
            for _ in range(2):
                self.must(market(long, lot))
            self.pause(1)
            if self.held(coin) != 2 * lot * (1 if long else -1):
                raise Surprise(f"held {self.held(coin)}, {2 * lot} expected")

            def place():
                for w in (trigger("sl", stop["first"], small), trigger("sl", stop["first"], big),
                          trigger("tp", target["first"], lot)):
                    self.must(w)
            self.step(f"{side} 0 · two fixed stops, a fixed Target", coin, place, None, lambda _b, n: len(n) == 3 and len(
                at(n, stop["first"])) == 2 and len(at(n, target["first"], lot)) == 1 and not any(o.get("cloid") for o in n))

            def moved(shown, to):
                #: THE OTHERS AS THEY WERE, AND ONE AT `to`, OF ITS OWN SIZE, ITS TYPE AND ITS SIDE AS THEY WERE
                kind = lambda xs, oid: next(((x["orderType"], x["side"]) for x in xs if x["oid"] == oid), None)   # noqa: E731
                return lambda b, n: any(others(n, o["oid"]) == others(b, shown["oid"]) and kind(n, o["oid"]) == kind(b, shown["oid"])
                                        for o in at(n, to, D(shown["sz"])))
            seen = self.page(coin)["stop_shown"]
            self.step(f"{side} 1 · the stop shown moved", coin, lambda: self.press(
                coin, "move_stop", price=text(stop["moved"]), shown=seen), S.MOVED["stop"][0], moved(seen, stop["moved"]), "batchModify")
            self.step(f"{side} 2 · pressed again from the page not drawn", coin, lambda: self.press(
                coin, "move_stop", price=text(stop["again"]), shown=seen), S.CHANGED["stop"], None)
            seen_t = self.page(coin)["target_shown"]
            self.step(f"{side} 3 · the Target moved", coin, lambda: self.press(
                coin, "move_target", price=text(target["moved"]), shown=seen_t), S.MOVED["target"][0],
                moved(seen_t, target["moved"]), "batchModify")
            (o,) = at(self.book(coin), stop["first"])
            old = RL.order_shown(o)
            self.step(f"{side} 4a · that stop moved elsewhere", coin, lambda: self.must(A.modify(int(o["oid"]), A.trigger_order(
                a, is_buy=not long, size=D(str(o["sz"])), trigger_px=stop["elsewhere"], tpsl="sl"), expires_after=until())),
                None, moved(old, stop["elsewhere"]), "batchModify")
            self.step(f"{side} 4b · pressed from the page before", coin, lambda: self.press(
                coin, "move_stop", price=text(stop["again"]), shown=old), S.CHANGED["stop"], None)
            self.step(f"{side} 5a · reduced below a stop's size", coin, lambda: self.must(market(not long, lot, True)), None,
                      lambda _b, n: abs(self.held(coin)) == lot and any(D(str(x["sz"])) == big for x in n))
            large = RL.order_shown(next(x for x in self.book(coin) if D(str(x["sz"])) == big))
            self.step(f"{side} 5b · that stop moved, its own size", coin, lambda: self.press(
                coin, "move_stop", price=text(stop["again"]), shown=large), S.MOVED["stop"][0], moved(large, stop["again"]), "batchModify")
            self.step(f"{side} 6a · a Stop Limit", coin, lambda: self.must(trigger("sl", stop["limit"], small,
                      stop["its limit"])), None, lambda _b, n: [x["orderType"] for x in at(n, stop["limit"])] == ["Stop Limit"])
            lim = RL.order_shown(at(self.book(coin), stop["limit"])[0])
            self.step(f"{side} 6b · its move refused", coin, lambda: self.press(
                coin, "move_stop", price=text(stop["first"]), shown=lim), S.MOVED["stop"][1], None)
            gone = lambda oid: lambda b, n: others(n, None) == others(b, oid)                           # noqa: E731
            self.step(f"{side} 6c · removed", coin, lambda: self.press(
                coin, "remove_stop", price=lim["px"], shown=lim), S.REMOVED["stop"], gone(lim["oid"]), "cancel")
            self.step(f"{side} 6d · a Take Profit Limit", coin, lambda: self.must(trigger("tp", target["limit"], small,
                      target["its limit"])), None, lambda _b, n: [x["orderType"] for x in at(n, target["limit"])] == ["Take Profit Limit"])
            lim_t = RL.order_shown(at(self.book(coin), target["limit"])[0])
            self.step(f"{side} 6e · its move refused", coin, lambda: self.press(
                coin, "move_target", price=text(target["again"]), shown=lim_t), S.MOVED["target"][1], None)
            self.step(f"{side} 6f · removed", coin, lambda: self.press(
                coin, "remove_target", price=lim_t["px"], shown=lim_t), S.REMOVED["target"], gone(lim_t["oid"]), "cancel")
            twin = next(x for x in self.book(coin) if D(str(x["sz"])) == big)
            self.step(f"{side} 7a · its like beside it", coin, lambda: self.must(trigger("sl", D(str(twin["triggerPx"])), big)),
                      None, lambda _b, n: len(at(n, D(str(twin["triggerPx"])), big)) == 2)
            last = RL.order_shown(max(at(self.book(coin), D(str(twin["triggerPx"])), big), key=lambda x: x["oid"]))
            self.step(f"{side} 7b · the one shown removed", coin, lambda: self.press(
                coin, "remove_stop", price=last["px"], shown=last), S.REMOVED["stop"], gone(last["oid"]), "cancel")
        finally:
            self.clean(coin, a, close, until)

    def clean(self, coin, asset, close, until) -> None:
        """THE POSITION CLOSED REDUCE-ONLY, READ AT ZERO, THEN THE MARKET'S ORDERS CANCELLED: it was empty before the first
        send. Not closed: again, wider (`WIDER`); a position left, or not read, keeps its stops — said. A failure said,
        never raised over what stopped the trial; the end reads it all once more (`left`)."""
        from openinterests.orders import actions as A
        held = None
        for past in WIDER:
            try:
                held = self.held(coin)
                while held:
                    self.send(close(held, past))
                    self.pause(1)
                    was, held = held, self.held(coin)
                    if held == was:
                        break                               # nothing filled: wider
                if held == 0:
                    break
            except Exception as exc:                        # noqa: BLE001 — not read is not flat: tried again
                held = None
                say(closing=coin, error=type(exc).__name__)
            self.pause(1)
        for _ in range(3):
            try:
                oids = [int(o["oid"]) for o in self.book(coin)]
                if held != 0:
                    say(not_closed=coin, position=held, resting=len(oids), orders="left as they are")
                    return
                if not oids:
                    return
                self.send(A.cancel(asset, oids, expires_after=until()))
            except Exception as exc:                        # noqa: BLE001 — tried again, then read at the end
                say(cleaning=coin, error=type(exc).__name__)
            self.pause(2)

    def left(self, coins) -> dict:
        return {c: {"position": str(self.held(c)), "orders": self.book(c)} for c in coins if self.held(c) or self.book(c)}


def run(trial: Trial, plays) -> int:
    """`plays`: `[(market, long)]`. Every market free first; then each played; then all read once more."""
    coins = sorted({c for c, _ in plays})
    try:
        for c in coins:
            trial.free(c)
    except Refused as exc:
        say(refused=str(exc))
        return 3
    except Exception as exc:                                # noqa: BLE001 — not read: nothing sent
        say(refused=f"not read: {type(exc).__name__}")
        return 3
    code = 0
    try:
        for c, long in plays:
            trial.play(c, long)
    except BaseException as exc:                            # noqa: BLE001 — said, cleaned already, the end read below
        code = 1
        say(stopped=str(exc) if isinstance(exc, (Surprise, Refused)) else type(exc).__name__)
    try:
        left = trial.left(coins)
    except Exception as exc:                                # noqa: BLE001 — never « clean » unread
        say(outcome="unknown", error=type(exc).__name__)
        return 5
    say(outcome="exposure" if left else "clean", left=left, all_as_expected=not code)
    return 4 if left else code


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--coin", default="AVAX")
    parser.add_argument("--builder", default="xyz:MSTR")
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--log", default=None)
    args = parser.parse_args(argv)
    if os.environ.get("OI_NETWORK", NETWORK) != NETWORK:
        say(refused="OI_NETWORK is not testnet")
        return 2
    plays = [(args.coin, True), (args.coin, False), (args.builder, True)]
    if not args.send:
        say(plan=[f"{c} {'long' if long else 'short'}" for c, long in plays], network=BASE, sent="nothing without --send")
        return 0
    from hyperliquid.utils.signing import sign_l1_action
    from openinterests.account import sessions
    from openinterests.execution.wiring import Wiring
    from openinterests.orders import relay as RL
    from openinterests.orders.state import State
    wiring = Wiring(network=NETWORK)
    hl, account = RL.Hyperliquid(NETWORK), (wiring.account or "").lower()
    if not account or wiring.network != NETWORK or hl.base != BASE:
        say(refused="the account address is absent, or the network is not Testnet")
        return 2
    wallet = wiring.signer.wallet

    def sign(action, nonce, expires):
        return sign_l1_action(wallet, action, None, nonce, expires, False)
    global LOG
    LOG = args.log or str(Path(tempfile.gettempdir()) / f"testnet-moves-{datetime.datetime.now(datetime.timezone.utc):%Y%m%dT%H%M%SZ}.jsonl")
    say(log=LOG)

    def stop(*_):
        #: STOPPED FROM OUTSIDE: cleaned as any end, a second signal never cutting the cleaning
        for s in (signal.SIGTERM, signal.SIGINT):
            signal.signal(s, signal.SIG_IGN)
        sys.exit(1)
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, stop)
    signal.signal(signal.SIGHUP, signal.SIG_IGN)            # the terminal lost: the trial goes on, its lines in the file
    with tempfile.TemporaryDirectory(prefix="oi-moves-") as at:
        #: ITS AGENT THE TRADER'S KEY, recorded in this folder only: no approval asked, none sent
        State(Path(at), account, NETWORK).set_agent({"address": wallet.address.lower(),
                                                     "valid_until": int(time.time() * 1000) + 3_600_000})
        trading = RL.Trading(Path(at), net=NETWORK, signer=SIGNER, hl=hl)
        trading.later = lambda job: None                    # no history to reconcile
        return run(Trial(trading, sessions.SessionStore(Path(at) / "sessions.json"), account, sign), plays)


if __name__ == "__main__":
    sys.exit(main())
