"""SIGNED TRADING, THE SERVER'S HALF (trading plan, lot L1; `openinterests.orders.relay`, `account.agent`): « Enable
trading » checked, relayed and read back; a prepared action given to the signer only while the session that asked for
it is live, relayed only with that session's cookie, once, before its end, signed by the account's agent. Hyperliquid
is a double here; the two recoveries are a strict table set by this test code (the real ones: `test_orders_sdk.py`)."""
from __future__ import annotations

import hashlib
from decimal import Decimal as D
from email.message import Message

import pytest

from openinterests.account import agent as AG
from openinterests.account import sessions as S
from openinterests.orders import budget as B_
from openinterests.orders import relay as RL
from openinterests.orders import signer as SG
from openinterests.orders import state as ST

A, B = "0x" + "a1" * 20, "0x" + "b7" * 20
KEY_A = "0x" + "c3" * 20                            # this browser's agent of A
SIGNER = "http://localhost:8785"
T0 = 1_800_000_000.0


class Clock:
    def __init__(self):
        self.t = T0

    def __call__(self):
        return self.t


class Hyperliquid:
    """The exchange's double: AVAX the market of index 1 (mid `mid`), its leverage held, the agents listed, every payload
    kept (lot L2: the account's AVAX position and its TP/SL resting, as Hyperliquid states them — an `Ioc` fills `fill`
    of its size, all by default, against `mid`; a position at zero takes its TP/SL with it; `refuse_tpsl` the kinds of
    trigger refused, `lose` the action types applied but whose answer is lost; `drop` those lost on their way, never
    applied). ITS NONCES (« Invalidate Pending Nonce », Hyperliquid's exchange endpoint): a `noop` on a nonce no action
    used marks it used — `ok`, and an action later signed with it refused, nothing applied —; on a nonce used, refused;
    `noop_refused`, every noop refused, nothing marked (an agent not allowed to send one)."""

    def __init__(self):
        self.sent, self.agents, self.leverage, self.refuse, self.down = [], [], {"type": "cross", "value": 5}, False, False
        self.position, self.mid, self.entry, self.fill, self.resting, self.oid = D(0), D("10.5"), D(0), None, {}, 100
        self.mode, self.withdrawable, self.spot, self.refuse_tpsl, self.lose = "default", "100.0", "0", set(), set()
        self.drop, self.spent, self.voided, self.noop_refused = set(), set(), set(), False

    def info(self, body):
        if self.down:
            raise OSError("down")
        t = body["type"]
        if t == "meta":
            return {"universe": [{"name": "BTC", "szDecimals": 5}, {"name": "AVAX", "szDecimals": 2, "maxLeverage": 10}]}
        if t == "activeAssetData":
            return {"coin": body["coin"], "leverage": dict(self.leverage)}
        if t == "allMids":
            return {"AVAX": str(self.mid)}
        if t == "perpDexs":                                     # Hyperliquid's own dex alone
            return [None]
        if t == "l2Book":
            #: THE MARKET'S BOOK, its mid `mid` (`book`: its two sides as given — [] a side empty)
            bid, ask = self.book if getattr(self, "book", None) else ([self.mid - D("0.01")], [self.mid + D("0.01")])
            return {"coin": body["coin"], "levels": [[{"px": str(p), "sz": "100", "n": 1} for p in side]
                                                     for side in (bid, ask)]}
        if t == "userAbstraction":
            return self.mode
        if t == "spotClearinghouseState":
            return {"balances": [], "tokenToAvailableAfterMaintenance": [[0, self.spot]]}
        if t == "clearinghouseState":
            lev, pnl = self.leverage, self.position * (self.mid - self.entry)
            #: ITS MARGIN USED, ITS POSITION'S (the asset page's account foot, framing 106, lot 6)
            used = "1" if self.position else "0.0"
            return {"withdrawable": self.withdrawable, "marginSummary": {"accountValue": "100.0", "totalMarginUsed": used},
                    "assetPositions": [
                {"type": "oneWay", "position": {
                    "coin": "AVAX", "szi": str(self.position), "entryPx": str(self.entry), "liquidationPx": None,
                    "leverage": dict(lev), "positionValue": str(abs(self.position) * self.mid),
                    "unrealizedPnl": str(pnl), "returnOnEquity": "0", "marginUsed": "1", "cumFunding": {"sinceOpen": "0"}}}]
                if self.position else []}
        if t == "frontendOpenOrders":
            return [self._row(oid, o) for oid, o in sorted(self.resting.items())]
        if t == "orderStatus":                                  # lot L5: an order by its cloid, and the account's fills
            #: AN ORDER RESTING, BY ITS OID OR ITS CLOID (Hyperliquid's `orderStatus` takes either): open, as listed
            got = next((self._row(oid, o) for oid, o in self.resting.items() if body["oid"] in (oid, o["c"])
                        and getattr(self, "statuses", True)), None)
            if got is not None:
                return {"status": "order", "order": {"order": got, "status": "open", "statusTimestamp": 0}}
            #: AN ORDER NO LONGER RESTING, BY ITS CLOID: as it ended (`ended`) — filled, or not, and its size left —, once
            #: known: while its answer is lost (`lose`), not known yet (« unknownOid »)
            ended = {} if "order" in self.lose else getattr(self, "ended", {})
            return getattr(self, "status", {}).get(body["oid"]) or ended.get(body["oid"], {"status": "unknownOid"})
        if t == "userFillsByTime":
            return list(getattr(self, "fills", ()))
        return list(self.agents)

    @staticmethod
    def _row(oid, o):
        return {"coin": "AVAX", "oid": oid, "cloid": o["c"], "side": "B" if o["b"] else "A", "limitPx": o.get("lim") or o["px"],
                "timestamp": 0, **({"isTrigger": False, "isPositionTpsl": False, "reduceOnly": False,
                                    "orderType": "Limit", "sz": o["sz"], "origSz": o["orig"], "triggerPx": "0.0"}
                                   if "orig" in o else
                                   {"isTrigger": True, "isPositionTpsl": o.get("pos", True), "reduceOnly": True,
                                    "orderType": ("Stop " if o["tpsl"] == "sl" else "Take Profit ") + ("Limit" if o.get("lim") else "Market"),
                                    "sz": o.get("sz", "0.0"), "triggerPx": o["px"]})}

    def exchange(self, payload):
        if self.down:
            raise OSError("down")
        self.sent.append(payload)
        a, nonce = payload["action"], payload.get("nonce")
        if a["type"] in self.drop:
            raise OSError("lost on its way")                    # never reached the exchange: nothing applied
        if a["type"] == "noop":
            if self.noop_refused:
                return {"status": "err", "response": "noop not allowed"}
            if nonce is not None and (nonce in self.spent or nonce in self.voided):
                return {"status": "err", "response": "Invalid nonce: already used"}
            if nonce is not None:
                self.voided.add(nonce)
            if "noop" in self.lose:
                raise OSError("answer lost")
            return {"status": "ok", "response": {"type": "default"}}
        if nonce is not None and nonce in self.voided:
            return {"status": "err", "response": "Invalid nonce: already used"}
        if self.refuse or a["type"] in getattr(self, "refuse_types", ()):
            return {"status": "err", "response": "refused"}
        got = self._apply(a)
        if nonce is not None:
            self.spent.add(nonce)
        if a["type"] in self.lose:
            raise OSError("answer lost")
        return got

    def _apply(self, a):
        if a["type"] == "approveAgent":
            name, until = a["agentName"].split(" valid_until ")
            self.agents = [x for x in self.agents if x["name"] != name] + [
                {"name": name, "address": a["agentAddress"], "validUntil": int(until)}]
        elif a["type"] == "updateLeverage":
            self.leverage = {"type": "cross" if a["isCross"] else "isolated", "value": a["leverage"]}
        elif a["type"] == "cancel":
            #: EACH ORDER OF THE ACTION ITS OWN OUTCOME, IN ORDER (Hyperliquid's `cancel`: one status per cancel);
            #: `keep_cancel` the oids it refuses to cancel (still resting)
            statuses = []
            for c in a["cancels"]:
                oid = c["o"]
                gone = None if oid in getattr(self, "keep_cancel", ()) else self.resting.pop(oid, None)
                if gone:                                        # as Hyperliquid's `orderStatus` says it since: cancelled
                    self.ended = getattr(self, "ended", {})
                    self.ended[oid] = {"status": "order", "order": {"order": self._row(oid, gone), "status": "canceled"}}
                    if gone.get("c"):                           # by its cloid too, its size left and its first size
                        self.ended[gone["c"]] = self.ended[oid]
                if gone and "orig" in gone:                     # a limit, filled in part or not, takes its attached
                    #: children with it (H1: signed trials of 2026-11-16, cancel-keeps-protected-SUI — the parent
                    #: cancelled at 6.9 of 23.5, its child stop and child Target cancelled)
                    self.resting = {k: v for k, v in self.resting.items() if v.get("parent") != oid}
                statuses.append("success" if gone else {"error": "Order was never placed, already canceled, or filled."})
            return {"status": "ok", "response": {"type": "cancel", "data": {"statuses": statuses}}}
        elif a["type"] == "order":
            return {"status": "ok", "response": {"type": "order", "data": {"statuses": [
                self._order(w, a["grouping"]) for w in a["orders"]]}}}
        elif a["type"] == "batchModify":
            return {"status": "ok", "response": {"type": "order", "data": {"statuses": [
                self._modify(m["oid"], m["order"]) for m in a["modifies"]]}}}
        return {"status": "ok", "response": {"type": "default"}}

    def _modify(self, oid, w):
        """Lot L4: the order replaced under a new oid, as sent — its cloid as the wire gives it, a limit's attached
        Target following it (the feasibility found a moved stop by its cloid)."""
        o = self.resting.pop(oid, None)
        if o is None:
            return {"error": "Cannot modify canceled or filled order"}
        self.oid += 1
        trig = w["t"].get("trigger")
        self.resting[self.oid] = dict(o, c=w.get("c"), px=trig["triggerPx"] if trig else w["p"],
                                      sz="0.0" if w["s"] == "0" else w["s"], **({} if trig else {"orig": w["s"]}))
        for v in self.resting.values():
            if v.get("parent") == oid:
                v["parent"] = self.oid
        return "waitingForTrigger" if trig else {"resting": {"oid": self.oid, "cloid": w.get("c")}}

    def _order(self, w, grouping="na"):
        """Lot L3: a `Gtc` limit fills `fill_gtc` of its size at once (none by default) and rests the rest; its attached
        Target (`normalTpsl`) rests beside it, waiting for the fill, of the order's size."""
        self.oid += 1
        if "trigger" in w["t"]:
            if w["t"]["trigger"]["tpsl"] in self.refuse_tpsl:
                return {"error": "Invalid TP/SL price. asset=1"}
            self.resting[self.oid] = {"c": w.get("c"), "tpsl": w["t"]["trigger"]["tpsl"], "px": w["t"]["trigger"]["triggerPx"],
                                      "b": w["b"], "pos": grouping == "positionTpsl", "sz": "0.0" if w["s"] == "0" else w["s"],
                                      "parent": self.oid - 1 if grouping == "normalTpsl" else None}
            return "waitingForFill" if grouping == "normalTpsl" else "waitingForTrigger"
        gtc = w["t"]["limit"]["tif"] == "Gtc"
        size = min(getattr(self, "fill_gtc", D(0)) if gtc else D(w["s"]) if self.fill is None else self.fill, D(w["s"]))
        if w["r"]:
            size = min(size, abs(self.position))
        if gtc and size < D(w["s"]):
            self.resting[self.oid] = {"c": w.get("c"), "px": w["p"], "b": w["b"], "sz": str(D(w["s"]) - size), "orig": w["s"]}
            if not size:
                return {"resting": {"oid": self.oid, "cloid": w.get("c")}}
        if not gtc or size == D(w["s"]):
            #: HOW IT ENDED, READ BY ITS CLOID (`orderStatus`): filled, else canceled with the size it left
            self.ended = getattr(self, "ended", {})
            self.ended[w.get("c")] = {"status": "order", "order": {"status": "filled" if size == D(w["s"]) else "canceled",
                                                                    "statusTimestamp": 0, "order": {
                "coin": "AVAX", "oid": self.oid, "cloid": w.get("c"), "origSz": w["s"], "sz": str(D(w["s"]) - size)}}}
        if not size:
            return {"error": "Order could not immediately match against any resting orders. asset=1"}
        self._fill(size if w["b"] else -size, w["r"], cloid=w.get("c"))
        return {"filled": {"totalSz": str(size), "avgPx": str(self.mid), "oid": self.oid}}

    def _fill(self, signed, reduce=False, cloid=None):
        #: ITS FILLS RECORDED, AS HYPERLIQUID DOES (`recording`, on unless a test turns it off): as it states them — the position before, the side, the
        #: size, the order's cloid —, in their order
        if getattr(self, "recording", True):
            self.fills = list(getattr(self, "fills", ()))
            n = len(self.fills) + 1
            self.fills.append({"coin": getattr(self, "fill_coin", "AVAX"), "px": str(self.mid), "sz": str(abs(signed)), "side": "B" if signed > 0 else "A",
                               "time": 10 ** 13 + n, "tid": n, "startPosition": str(self.position), "cloid": cloid, "fee": "0",
                               "closedPnl": "0", "oid": self.oid})
        self.entry = self.entry if reduce else self.mid
        self.position += signed
        if not self.position:                                   # a position's TP/SL go with it at zero
            self.resting = {k: v for k, v in self.resting.items() if not v.get("pos", "orig" not in v)}

    def fill_rest(self, qty):
        """The resting limit fills `qty` more."""
        oid, o = next((k, v) for k, v in self.resting.items() if "orig" in v)
        o["sz"] = str(D(o["sz"]) - qty)
        if not D(o["sz"]):
            del self.resting[oid]
        self._fill(qty if o["b"] else -qty)


@pytest.fixture
def t(tmp_path):
    clock, store = Clock(), S.SessionStore(tmp_path / "s.json")
    hl = Hyperliquid()
    tr = RL.Trading(tmp_path, net="testnet", signer=SIGNER, hl=hl, clock=clock)
    tr.budget.minute = 10 ** 9                          # the double's minute is not Hyperliquid's: `test_orders_read_budget`
    #: THE HISTORY'S RECONCILIATION A CLOSE STARTS, IN ITS OWN THREAD (`Trading.reconcile_soon`), NOT RUN HERE: these
    #: tests count the gestures' own reads; it is tested with its page (`test_orders_history`, `test_read_budget_pages`)
    tr.later = lambda job: None
    tr.typed_signed, tr.l1_signed = {}, {}
    tr._recover_typed = lambda typed, sig: tr.typed_signed[(repr(typed), sig["r"])]
    tr._recover_l1 = lambda p, sig: tr.l1_signed[(p["nonce"], sig["r"])]
    cookies = {k: f"{S.COOKIE_NAME}={store.open(a, chain_id=42161)}" for k, a in (("A", A), ("A2", A), ("B", B))}
    tr.store, tr.cookies, tr.clock_, tr.hl_ = store, cookies, clock, hl
    return tr


def _headers(cookie=None, origin=None):
    m = Message()
    if cookie:
        m["Cookie"] = cookie
    if origin:
        m["Origin"] = origin
    return m


def call(t, path, body=None, *, who="A", method="POST", origin=None, query=None):
    return t.answer(method, path, query or {}, body or {}, _headers(t.cookies.get(who), origin), t.store)


def _sig(n: int) -> str:
    return "0x" + f"{n:064x}" + f"{n:064x}" + "1b"


def register(t, *, who="A", agent=KEY_A):
    """THE SIGNER REGISTERS THE KEY IT JUST MADE (security review 2026-11-18, I3): from its own origin, same-site, with the
    session's cookie — the approval is of that agent, never of one the page names."""
    m = _headers(t.cookies.get(who), SIGNER)
    m["Sec-Fetch-Site"] = "same-site"
    status, out, _h = t.answer("POST", RL.REGISTER_PATH, {}, {"account": {"A": A, "A2": A, "B": B}[who], "agent": agent},
                               m, t.store)
    assert status == 200, out


def enable(t, *, who="A", by=A, agent=KEY_A, n=7):
    register(t, who=who, agent=agent)
    status, out, _ = call(t, RL.APPROVAL_PATH, {}, who=who)
    assert status == 200, out
    t.typed_signed[(repr(out["typed"]), hex(n))] = by
    return out, call(t, RL.APPROVE_PATH, {"id": out["id"], "signature": _sig(n)}, who=who)


def test_the_approval_is_the_named_agent_for_180_days_on_the_session_s_chain(t):
    out, (status, got, _) = enable(t)
    typed = out["typed"]
    assert typed["domain"]["chainId"] == 42161 and typed["primaryType"] == "HyperliquidTransaction:ApproveAgent"
    until = int(T0 * 1000) + 180 * 86_400_000 - 3_600_000
    assert typed["message"] == {"hyperliquidChain": "Testnet", "agentAddress": KEY_A,
                                "agentName": f"openinterests valid_until {until}", "nonce": int(T0 * 1000)}
    assert status == 200 and got == {"agent": {"address": KEY_A, "valid_until": until}}
    sent = t.hl_.sent[0]
    assert sent["action"] == {"type": "approveAgent", "agentAddress": KEY_A, **{k: typed["message"][k] for k in (
        "agentName", "nonce")}, "signatureChainId": "0xa4b1", "hyperliquidChain": "Testnet"}
    assert sent["signature"] == {"r": "0x7", "s": "0x7", "v": 27} and sent["vaultAddress"] is None
    assert ST.State(t.root, A, "testnet").agent() == got["agent"]


@pytest.mark.parametrize("case", ("another signer", "reused", "another session", "late", "refused"))
def test_an_approval_that_is_not_the_account_s_own_now_changes_nothing(t, case):
    if case == "reused":
        out, _ = enable(t)
        t.hl_.sent.clear()
        status = call(t, RL.APPROVE_PATH, {"id": out["id"], "signature": _sig(7)})[0]
    elif case == "another session":                               # A's second browser: never A's first's approval
        register(t)
        out = call(t, RL.APPROVAL_PATH, {})[1]
        t.typed_signed[(repr(out["typed"]), "0x7")] = A
        status = call(t, RL.APPROVE_PATH, {"id": out["id"], "signature": _sig(7)}, who="A2")[0]
    else:
        if case == "late":
            register(t)
            out = call(t, RL.APPROVAL_PATH, {})[1]
            t.clock_.t += 301
            t.typed_signed[(repr(out["typed"]), "0x7")] = A
            status = call(t, RL.APPROVE_PATH, {"id": out["id"], "signature": _sig(7)})[0]
        else:
            t.hl_.refuse = case == "refused"
            status = enable(t, by=B if case == "another signer" else A)[1][0]
    assert status in (401, 409, 502)
    assert case == "reused" or ST.State(t.root, A, "testnet").agent() is None
    if case in ("another signer", "reused", "another session", "late"):
        assert t.hl_.sent == []


@pytest.mark.parametrize("case", ("not listed yet", "list unread"))
def test_an_approval_accepted_by_hyperliquid_is_kept_even_unread_back(t, case):
    """Codex adversarial review of 7c67962d: accepted, then the list unread or without it — the agent is approved, its
    end the one asked; never « not enabled » over an authority Hyperliquid granted."""
    def info(body):
        if case == "list unread":
            raise OSError("down")
        return [{"name": "openinterests", "address": "0x" + "d4" * 20, "validUntil": 123}]    # an older agent, not ours
    t.hl_.info = info
    out, (status, got, _) = enable(t)
    assert status == 200 and got["agent"] == {"address": KEY_A, "valid_until": int(T0 * 1000) + AG.VALID_MS}
    assert ST.State(t.root, A, "testnet").agent() == got["agent"]


@pytest.mark.parametrize("listed", (True, False))
def test_an_approval_whose_answer_is_lost_is_what_the_listing_says(t, listed):
    """Codex adversarial review of ae9a7ecd: Hyperliquid applies the approval, its answer lost — listed, approved; not
    listed, unknown (never « refused »), nothing kept."""
    exchange = t.hl_.exchange

    def lost(payload):
        exchange(payload)
        if not listed:
            t.hl_.agents = []
        raise OSError("answer lost")
    t.hl_.exchange = lost
    status, got, _ = enable(t)[1]
    if listed:
        assert status == 200 and ST.State(t.root, A, "testnet").agent() == got["agent"] and got["agent"]["address"] == KEY_A
    else:
        assert (status, got.get("unknown")) == (502, True) and ST.State(t.root, A, "testnet").agent() is None


KEY_N = "0x" + "d4" * 20                            # the key a renewal makes


@pytest.mark.parametrize("off", (False, True))
def test_an_approval_applied_whose_answer_and_listing_are_lost_is_found_at_the_next_key_check(t, off):
    """Hyperliquid applied it, its answer lost and its listing unread: the former agent is replaced there. Said unknown,
    then settled by the listing at the next read of the account's agent — after a restart too —: the page finds the key
    its signer kept; « Disable trading »'s, no agent."""
    enable(t)
    info, t.hl_.lose = t.hl_.info, {"approveAgent"}

    def unread(body):
        if body["type"] == "extraAgents":
            raise OSError("down")
        return info(body)
    t.hl_.info = unread
    status, got, _ = (disable(t) if off else enable(t, agent=KEY_N, n=8))[1]
    assert (status, got["unknown"]) == (502, True)
    assert call(t, RL.AGENT_PATH, method="GET")[1]["agent"]["address"] == KEY_A           # still unread: as it was
    t.hl_.info = info
    again = RL.Trading(t.root, net="testnet", signer=SIGNER, hl=t.hl_, clock=t.clock_)
    again.cookies, again.store = t.cookies, t.store
    agent = call(again, RL.AGENT_PATH, method="GET")[1]["agent"]
    assert agent is None if off else (agent["address"], agent["valid_until"]) == (KEY_N, t.hl_.agents[0]["validUntil"])
    assert ST.State(t.root, A, "testnet").agent() == agent and ST.State(t.root, A, "testnet").asking() == []


def test_an_approval_never_applied_keeps_the_former_agent_and_is_asked_after_for_five_minutes_only(t):
    enable(t)
    reads, info = [], t.hl_.info
    t.hl_.info = lambda body: (reads.append(body["type"]), info(body))[1]
    t.hl_.drop = {"approveAgent"}
    assert enable(t, agent=KEY_N, n=8)[1][0] == 502
    for late, asked in ((0, 1), (301, 1), (0, 0)):
        reads.clear()
        t.clock_.t += late
        assert call(t, RL.AGENT_PATH, method="GET")[1]["agent"]["address"] == KEY_A
        assert reads.count("extraAgents") == asked, late


@pytest.mark.parametrize("case", ("registered", "asked", "refused"))
def test_the_former_agent_signs_until_the_new_one_is_approved(t, case):
    """Registered, its approval asked of the wallet, or refused by Hyperliquid: the new agent takes no right away."""
    enable(t)
    if case == "refused":
        t.hl_.refuse_types = {"approveAgent"}
        assert enable(t, agent=KEY_N, n=8)[1][0] == 409
    else:
        register(t, agent=KEY_N)
        if case == "asked":
            assert call(t, RL.APPROVAL_PATH, {})[0] == 200
    assert ST.State(t.root, A, "testnet").asking() == []
    ident = prepared(t)["id"]
    assert fetch(t, ident)[1]["agent"] == KEY_A
    assert call(t, RL.RELAY_PATH, {"id": ident, "signature": sign(t, ident, by=KEY_A)})[0] == 200


def _in_doubt(t):
    """A's renewal applied by nobody, its answer lost: asked after."""
    enable(t)
    t.hl_.drop = {"approveAgent"}
    assert enable(t, agent=KEY_N, n=8)[1][0] == 502
    t.hl_.drop = set()


def _agent(t):
    return call(t, RL.AGENT_PATH, method="GET")[1]["agent"]["address"]


@pytest.mark.parametrize("busy", (B_.Busy, B_.RateLimited))
def test_an_approval_not_sent_or_refused_for_want_of_room_is_never_in_doubt(t, busy):
    enable(t)

    def full(payload):
        raise busy(10)
    t.hl_.exchange = full
    status, got, _ = enable(t, agent=KEY_N, n=8)[1]
    assert (status, got.get("unknown")) == (409, None) and got["say"].startswith("Busy")
    assert ST.State(t.root, A, "testnet").asking() == [] and _agent(t) == KEY_A


def test_a_listing_that_is_no_list_is_unread_and_ends_with_the_five_minutes(t):
    _in_doubt(t)
    own, t.hl_.info = ST.State(t.root, A, "testnet"), lambda body: {"error": "?"}
    assert _agent(t) == KEY_A and len(own.asking()) == 1
    t.clock_.t += 301
    assert _agent(t) == KEY_A and own.asking() == []


def test_the_listing_asked_after_never_holds_a_gesture_nor_is_read_twice_at_once(t, monkeypatch):
    """Hyperliquid slow: the key check answers the agent recorded within its limit; one read an account at a time, one
    every fifteen seconds; its answer, come late, settles it all the same."""
    import threading
    import time
    _in_doubt(t)
    monkeypatch.setattr(RL, "ASKED_WAIT_S", 0.2)
    go, reads = threading.Event(), []

    def slow(body):
        reads.append(body["type"])
        go.wait(10)
        return [{"name": "openinterests", "address": KEY_N, "validUntil": 7}]
    t.hl_.info = slow
    start = time.monotonic()
    assert [_agent(t) for _ in range(3)] == [KEY_A] * 3 and time.monotonic() - start < 3
    t.clock_.t += 60
    assert _agent(t) == KEY_A and reads == ["extraAgents"]          # still under way: never a second one
    go.set()
    for _ in range(100):
        if ST.State(t.root, A, "testnet").agent()["address"] == KEY_N:
            break
        time.sleep(0.02)
    assert _agent(t) == KEY_N and reads == ["extraAgents"]


def test_settings_agent_is_as_recorded_until_hyperliquid_s_list_has_it_no_more(t, monkeypatch):
    """Revoked at Hyperliquid, Settings said « Enabled until » (framing 107): read for its row alone, nothing written."""
    import time
    enable(t)
    own, real, asked = ST.State(t.root, A, "testnet"), t.hl_.info, []
    recorded, kept = own.agent(), own.path.read_bytes()
    t.hl_.info = lambda body: (asked.append(body), real(body))[1]
    assert t.agent_listed(A) == recorded and asked == []                  # approved just now: its list may be late
    t.clock_.t += 301
    spent, spend = [], type(t.budget).spend
    with monkeypatch.context() as m:
        m.setattr(type(t.budget), "spend", lambda self, w, *, urgent=False: (spent.append((w, urgent, B_._BACK.get())),
                                                                             spend(self, w, urgent=urgent))[1])
        assert t.agent_listed(A) == recorded and asked == [{"type": "extraAgents", "user": A}]
    assert spent and spent[0][0] >= 20 and spent[0][1:] == (False, True)        # one read, in the pages' share
    #: UNREADABLE, NO LIST, LATE, NO ROOM IN THE PAGES' SHARE: as recorded
    def late(body):
        time.sleep(1)
        return []
    monkeypatch.setattr(RL, "LISTED_WAIT_S", 0.1)
    for bad in (lambda body: (_ for _ in ()).throw(OSError("down")), lambda body: {"error": "?"}, lambda body: None, late):
        t.hl_.info = bad
        t.clock_.t += 301
        start = time.monotonic()
        assert t.agent_listed(A) == recorded and time.monotonic() - start < 0.8
    monkeypatch.setattr(RL, "LISTED_WAIT_S", 5)

    def limited(body):
        raise B_.RateLimited(10)
    t.hl_.info = limited
    t.clock_.t += 301
    assert t.agent_listed(A) == recorded and getattr(t.budget, "_hot", 0.0) <= t.clock_.t     # no other account held back
    calls = []
    t.hl_.info = lambda body: calls.append(body) or []
    with monkeypatch.context() as m:
        m.setattr(type(t.budget), "charge", lambda self, bodies, urgent=False: (_ for _ in ()).throw(B_.Yielded(9)))
        assert t.agent_listed(A) == recorded and calls == []
    t.clock_.t += 301
    #: READ, AND NOT IN IT: none — and still nothing written, so that an order's own check is what it was
    assert t.agent_listed(A) is None and len(calls) == 1
    t.hl_.info = lambda body: [{"name": "openinterests", "address": KEY_N, "validUntil": 9}]
    t.clock_.t += 301
    assert t.agent_listed(A) is None                                      # another browser's key replaced it
    assert own.path.read_bytes() == kept and _agent(t) == KEY_A


def test_settings_agent_s_listing_is_read_once_in_five_minutes_and_forgotten_by_an_approval_or_a_disable(t):
    """Settings reads itself again each minute: one answer an account, kept five minutes (adverse review of 2f79c4cf2)."""
    enable(t)
    t.clock_.t += 301
    calls, listed = [], [[]]
    real = t.hl_.info
    t.hl_.info = lambda body: (calls.append(body["type"]), listed[0])[1] if body["type"] == "extraAgents" else real(body)
    assert t.agent_listed(A) is None and calls == ["extraAgents"]
    t.clock_.t += 59
    assert t.agent_listed(A) is None and calls == ["extraAgents"]
    t.clock_.t += 242
    assert t.agent_listed(A) is None and len(calls) == 2                  # five minutes gone: read again
    #: THE SAME KEY APPROVED AGAIN: the answer kept is of before it
    enable(t, n=8)
    before = len(calls)
    assert t.agent_listed(A) == ST.State(t.root, A, "testnet").agent() is not None and len(calls) == before
    assert A not in t._listings
    t.clock_.t += 301
    assert t.agent_listed(A) is None and A in t._listings
    disable(t)
    assert t.agent_listed(A) is None and A not in t._listings


def test_settings_agent_approved_late_in_the_wallet_is_as_recorded_for_five_minutes_from_its_acceptance(t):
    """Built, then confirmed 4 min 59 s later: two seconds on, Settings said « Not enabled » under « Trading renewed »."""
    register(t)
    out = call(t, RL.APPROVAL_PATH, {})[1]
    t.typed_signed[(repr(out["typed"]), hex(7))] = A
    t.clock_.t += 299
    real = t.hl_.info
    t.hl_.info = lambda body: [] if body["type"] == "extraAgents" else real(body)
    assert call(t, RL.APPROVE_PATH, {"id": out["id"], "signature": _sig(7)})[0] == 200
    recorded = ST.State(t.root, A, "testnet").agent()
    t.clock_.t += 2
    assert recorded and t.agent_listed(A) == recorded
    t.clock_.t += 299
    assert t.agent_listed(A) is None


def test_settings_agent_whose_approval_in_doubt_landed_is_never_judged_on_a_list_read_before_it(t):
    enable(t)
    t.clock_.t += 301
    real = t.hl_.info
    assert t.agent_listed(A)["address"] == KEY_A and A in t._listings
    t.hl_.drop = {"approveAgent"}
    assert enable(t, agent=KEY_N, n=8)[1][0] == 502
    t.hl_.drop = set()
    t.hl_.info = lambda body: ([{"name": "openinterests", "address": KEY_N, "validUntil": int(T0 * 1000) + 10 ** 10}]
                               if body["type"] == "extraAgents" else real(body))
    assert _agent(t) == KEY_N and ST.State(t.root, A, "testnet").asking() == []
    assert t.agent_listed(A)["address"] == KEY_N


def test_settings_agent_is_as_recorded_while_an_approval_is_in_doubt(t):
    _in_doubt(t)
    t.clock_.t += 301
    asked, own = [], ST.State(t.root, A, "testnet")
    t.hl_.info = lambda body: asked.append(body) or []
    assert t.agent_listed(A) == own.agent() and asked == [] and len(own.asking()) == 1


def test_a_listing_refused_429_holds_back_no_other_account_and_is_asked_again_after_15_s_only(t):
    _in_doubt(t)
    reads, info = [], t.hl_.info

    def full(body):
        reads.append(body["type"])
        raise B_.RateLimited(10)
    t.hl_.info = full
    assert [_agent(t), _agent(t)] == [KEY_A, KEY_A] and reads == ["extraAgents"]
    t.hl_.info = info
    with B_.low():
        t._info({"type": "meta"})                                   # another account's entry: read, never « Busy »
    t.clock_.t += 14
    t.hl_.info = full
    assert _agent(t) == KEY_A and len(reads) == 1
    t.clock_.t += 2
    assert _agent(t) == KEY_A and len(reads) == 2


def test_a_listing_read_before_a_later_approval_never_undoes_it(t):
    """The listing naming an approval whose answer was lost, read while another one was recorded: the later one stays."""
    own = ST.State(t.root, A, "testnet")
    own.ask({"agent": KEY_N, "off": False, "at": 1})
    own.set_agent({"address": KEY_A, "valid_until": 2})
    own.landed(KEY_N, {"address": KEY_N, "valid_until": 3})
    assert own.agent()["address"] == KEY_A


@pytest.mark.parametrize("off", (False, True))
def test_a_state_that_cannot_be_written_never_stops_disable_trading(t, monkeypatch, off):
    enable(t)
    monkeypatch.setattr(ST.State, "ask", lambda self, entry: (_ for _ in ()).throw(OSError("disk full")))
    status = (disable(t) if off else enable(t, agent=KEY_N, n=8))[1][0]
    assert (status, t.hl_.agents[0]["address"] == KEY_A) == ((200, False) if off else (502, True))


def prepared(t, who="A"):
    status, out, _ = call(t, RL.PREPARE_PATH, {"coin": "AVAX"}, who=who)
    assert status == 200, out
    return out


def unsettled(r, *, strict=True) -> bool:
    """A RELAY THAT LEAVES ITS STEP'S OUTCOME UNKNOWN (not posted by us, or unanswered): its expiry waited for — or, an
    exit's, the noop on its nonce offered to sign (`relay.SETTLE`, `tests/test_exit_settle.py`), left unsigned here, so
    that its expiry still decides."""
    if r.get("step") == RL.SETTLE and r.get("id"):
        return True
    return r.get("wait", -1) > 0 if strict else r.get("wait", -1) >= 0


def fetch(t, ident, origin=SIGNER):
    """The signer's fetch of a prepared action — served once (security review 2026-11-18, I1): what it got is kept for
    the signature (`sign`), as the signer signs the action it fetched."""
    got = call(t, RL.PREPARED_PATH, method="GET", who=None, origin=origin, query={"id": [ident]})
    if got[0] == 200:
        t.__dict__.setdefault("fetched_", {})[ident] = got[1]
    return got


def test_a_leverage_is_prepared_only_with_an_agent_and_expires_within_30_s(t):
    assert call(t, RL.PREPARE_PATH, {"coin": "AVAX"})[0] == 409            # no agent: « Enable trading »
    enable(t)
    out = prepared(t)
    assert out["shown"] == ["updateLeverage", 1, 5, True]
    status, got, headers = fetch(t, out["id"])
    assert status == 200 and ("Access-Control-Allow-Origin", SIGNER) in headers
    assert got["action"] == {"type": "updateLeverage", "asset": 1, "isCross": True, "leverage": 5}
    assert got["account"] == A and got["agent"] == KEY_A and got["isMainnet"] is False
    now = int(T0 * 1000)
    assert got["nonce"] == now and 0 < got["expiresAfter"] - now <= 30_000
    assert fetch(t, prepared(t)["id"])[1]["nonce"] == now + 1                 # the same instant: never the same nonce


def test_a_session_past_its_end_binds_nothing(tmp_path):
    clock = Clock()
    store = S.SessionStore(tmp_path / "s.json", clock=clock)
    key = S.digest(store.open(A, chain_id=1))
    assert store.record(key)["address"] == A
    clock.t += S.SESSION_S
    assert store.record(key) is None and store.record(None) is None


@pytest.mark.parametrize("case", ("another origin", "unknown", "expired", "its session closed", "another account's"))
def test_a_prepared_action_is_given_only_to_the_signer_while_its_own_session_is_live(t, case):
    enable(t)
    ident = prepared(t)["id"]
    if case == "expired":
        t.clock_.t += 25
    elif case == "its session closed":                       # A's other browser still signed in: no matter
        t.store.close(t.cookies["A"].split("=", 1)[1])
    elif case == "another account's":
        enable(t, who="B", by=B)
        ident = prepared(t, who="B")["id"]
        t.store.close(t.cookies["B"].split("=", 1)[1])
    status, got, _ = fetch(t, "f" * 32 if case == "unknown" else ident,
                           origin="http://localhost:8786" if case == "another origin" else SIGNER)
    assert status in (403, 404) and "action" not in got


def test_a_prepared_action_of_an_agent_replaced_since_is_never_given_to_sign(t):
    """Codex adversarial review of 4024ae92: prepared for this browser's agent, then another browser enabled trading — a
    new agent recorded under the same name. The action is no longer given: its signer is told « another agent » (409),
    nothing signed with the replaced key."""
    enable(t)
    ident = prepared(t)["id"]
    t.clock_.t += 1
    enable(t, agent="0x" + "d4" * 20, n=8)
    status, got, _ = fetch(t, ident)
    assert status == 409 and "action" not in got


def sign(t, ident, *, by=KEY_A, n=9):
    got = t.__dict__.get("fetched_", {}).get(ident) or fetch(t, ident)[1]
    t.l1_signed[(got["nonce"], hex(n))] = by
    return {"r": hex(n), "s": hex(n), "v": 28}


def test_the_relay_sends_the_agent_s_signature_once_and_reads_the_leverage_back(t):
    enable(t)
    ident = prepared(t)["id"]
    t.hl_.sent.clear()
    sig = sign(t, ident)
    assert call(t, RL.RELAY_PATH, {"id": ident, "signature": sig})[:2] == (200, {"ok": True})
    assert t.hl_.sent == [{"action": {"type": "updateLeverage", "asset": 1, "isCross": True, "leverage": 5},
                           "nonce": int(T0 * 1000), "signature": sig, "vaultAddress": None,
                           "expiresAfter": int(T0 * 1000) + 25_000}]
    assert call(t, RL.RELAY_PATH, {"id": ident, "signature": sig})[0] == 409          # once
    assert fetch(t, ident)[0] == 404


@pytest.mark.parametrize("case", ("another session of the account", "no cookie", "late", "not the agent",
                                  "the agent replaced", "high s", "the leverage changed since"))
def test_a_relay_that_is_not_this_session_s_own_signed_by_its_agent_sends_nothing(t, case):
    enable(t)
    ident = prepared(t)["id"]
    sig, who = sign(t, ident, by=B if case == "not the agent" else KEY_A), "A"
    t.hl_.sent.clear()
    if case == "another session of the account":
        who = "A2"
    elif case == "no cookie":                           # d4 adapted: the cookie gone, the session still open server-side
        who = None
        assert fetch(t, ident)[0] == 404                # given once (I1): never signable again, never relayed
    elif case == "late":
        t.clock_.t += 25
    elif case == "the agent replaced":                  # another browser enabled trading since
        enable(t, agent="0x" + "d4" * 20, n=11)
        t.hl_.sent.clear()
    elif case == "high s":
        sig["s"] = hex(RL._N - 9)
    elif case == "the leverage changed since":           # Codex adversarial review of 567ebbce: never reverted by us
        t.hl_.leverage = {"type": "isolated", "value": 2}
    assert call(t, RL.RELAY_PATH, {"id": ident, "signature": sig}, who=who)[0] in (400, 401, 409)
    assert t.hl_.sent == []


@pytest.mark.parametrize("case", ("refused", "down"))
def test_a_relay_refused_or_unanswered_is_never_said_done(t, case):
    enable(t)
    ident = prepared(t)["id"]
    sig = sign(t, ident)
    setattr(t.hl_, {"refused": "refuse", "down": "down"}[case], True)
    status, out, _ = call(t, RL.RELAY_PATH, {"id": ident, "signature": sig})
    assert (status, out.get("unknown")) == ((409, None) if case == "refused" else (502, True))


def test_nonces_never_repeat_across_a_restart_even_when_the_clock_goes_back(t, tmp_path):
    first = ST.State(tmp_path, A, "testnet")
    got = [first.nonce(KEY_A, 1000), first.nonce(KEY_A, 1000), ST.State(tmp_path, A, "testnet").nonce(KEY_A, 500)]
    assert got == [1000, 1001, 1002]
    assert ST.State(tmp_path, B, "testnet").nonce(KEY_A, 10) == 10                 # an account's own file


def test_trading_is_testnet_only_and_the_signer_never_the_app_s_origin():
    assert RL.network({}) is None and RL.network({"OI_TRADING": "testnet", "OI_NETWORK": "testnet"}) == "testnet"
    with pytest.raises(ValueError):
        RL.network({"OI_TRADING": "mainnet", "OI_NETWORK": "mainnet"})
    with pytest.raises(ValueError):
        RL.Trading(".", net="mainnet", signer=SIGNER, hl=None)
    app = "http://localhost:8786"
    assert SG.origin({"OI_SIGNER_ORIGIN": SIGNER, "OI_PUBLIC_ORIGIN": app}) == SIGNER
    for bad in (app, "", "http://localhost:8785/path", "javascript:x"):
        with pytest.raises(ValueError):
            SG.origin({"OI_SIGNER_ORIGIN": bad, "OI_PUBLIC_ORIGIN": app})


def test_the_signer_is_the_bundle_built_framed_by_the_app_alone():
    assert hashlib.sha256((SG.HERE / "signer.js").read_bytes()).hexdigest() == SG.BUNDLE_SHA256
    assert "eval(" not in (SG.HERE / "signer.js").read_text()
    csp = dict(SG.headers("http://localhost:8786"))["Content-Security-Policy"]
    assert "frame-ancestors http://localhost:8786;" in csp and "connect-src http://localhost:8786;" in csp
    page = SG.files("http://localhost:8786", {"OI_TRADING": "testnet", "OI_NETWORK": "testnet"})["/"][1].decode()
    assert 'data-app="http://localhost:8786" data-mainnet="false"' in page and "<script>" not in page


def test_a_wallet_signature_has_one_canonical_form():
    good = "0x" + "11" * 32 + "22" * 32 + "1c"
    assert AG.split(good) == {"r": "0x" + "11" * 32, "s": "0x" + "22" * 32, "v": 28}
    for bad in ("0x" + "11" * 32 + "f" * 64 + "1b", "0x" + "11" * 32 + f"{AG._N - 1:064x}" + "1b", good[:-2], "0x" + "00" * 64 + "1b",
                None):
        with pytest.raises(ValueError):
            AG.split(bad)


def disable(t, *, who="A", by=A, n=11, body=None):
    status, out, _ = call(t, RL.DISABLE_PATH, body or {}, who=who)
    assert status == 200, out
    t.typed_signed[(repr(out["typed"]), hex(n))] = by
    return out, call(t, RL.APPROVE_PATH, {"id": out["id"], "signature": _sig(n)}, who=who)


def test_disable_trading_replaces_the_agent_by_an_address_no_key_exists_for(t):
    """« DISABLE TRADING » (lot L6; mandate §5, the only effective stop): the main wallet approves, under the agent's name,
    an address our server made — never one the page sends, never twice the same —; accepted, the agent is forgotten: no
    action is prepared, none prepared before is given to sign."""
    enable(t)
    before = prepared(t)["id"]
    out, (status, got, _) = disable(t, body={"agent": KEY_A})
    burner = out["typed"]["message"]["agentAddress"]
    assert len(burner) == 42 and int(burner, 16) and burner != KEY_A
    assert out["typed"]["message"]["agentName"].startswith("openinterests valid_until ")
    assert (status, got) == (200, {"agent": None}) and ST.State(t.root, A, "testnet").agent() is None
    assert t.hl_.sent[-1]["action"]["agentAddress"] == burner and [a["address"] for a in t.hl_.agents] == [burner]
    assert call(t, RL.PREPARE_PATH, {"coin": "AVAX"})[0] == 409 and fetch(t, before)[0] == 409
    assert call(t, RL.DISABLE_PATH, {})[1]["typed"]["message"]["agentAddress"] != burner


def test_disable_trading_is_never_refused_for_a_millisecond_gone_by_while_it_is_prepared(t):
    """The full proof of d3a130dc, red once on « Disable trading » (2026-12-23): the address made here was held to an end
    one millisecond later, read again at once: a millisecond gone by between the two, « Refused. »."""
    clock, reads = t.clock, []

    def ticking():
        reads.append(1)
        return clock() + len(reads) / 1000
    t.clock = ticking
    status, out, _ = call(t, RL.DISABLE_PATH, {})
    assert status == 200 and out["typed"]["message"]["agentAddress"], out


def test_a_renewal_of_another_session_waits_for_disable_trading_to_end(t):
    """Codex adversarial review of 2d64fcdc: A's second browser renews while A's first disables — the renewal is sent
    only once the disable has been read back and recorded: the agent recorded is the renewed one, listed."""
    import threading
    enable(t)
    off = call(t, RL.DISABLE_PATH, {})[1]
    t.typed_signed[(repr(off["typed"]), "0xb")] = A
    register(t, who="A2", agent="0x" + "d4" * 20)
    on = call(t, RL.APPROVAL_PATH, {}, who="A2")[1]
    t.typed_signed[(repr(on["typed"]), "0xc")] = A
    inside, go, exchange, order = threading.Event(), threading.Event(), t.hl_.exchange, []

    def held(payload):
        order.append(payload["action"]["agentAddress"])
        if len(order) == 1:
            inside.set()
            go.wait(5)
        return exchange(payload)
    t.hl_.exchange = held
    first = threading.Thread(target=call, args=(t, RL.APPROVE_PATH, {"id": off["id"], "signature": _sig(11)}))
    first.start()
    inside.wait(5)
    second = threading.Thread(target=call, args=(t, RL.APPROVE_PATH, {"id": on["id"], "signature": _sig(12)}),
                              kwargs={"who": "A2"})
    second.start()
    second.join(0.3)
    assert second.is_alive() and len(order) == 1                 # the renewal waits for the disable to end
    go.set()
    first.join(5)
    second.join(5)
    assert ST.State(t.root, A, "testnet").agent()["address"] == "0x" + "d4" * 20 == t.hl_.agents[0]["address"]


@pytest.mark.parametrize("case", ("refused", "lost unlisted", "another session"))
def test_disable_trading_not_applied_keeps_the_agent_as_it_is(t, case):
    enable(t)
    if case == "another session":                               # A's second browser never approves A's first's
        out = call(t, RL.DISABLE_PATH, {})[1]
        t.typed_signed[(repr(out["typed"]), "0xb")] = A
        status = call(t, RL.APPROVE_PATH, {"id": out["id"], "signature": _sig(11)}, who="A2")[0]
    else:
        t.hl_.refuse = case == "refused"
        t.hl_.down = case == "lost unlisted"
        status = disable(t)[1][0]
    assert status in (409, 502) and ST.State(t.root, A, "testnet").agent()["address"] == KEY_A


# -- a refusal by Hyperliquid, its own words in the service's log (2026-11-19) ------------------------------------------

def test_a_send_hyperliquid_refuses_logs_its_answer_never_a_key_or_a_signature(t, caplog):
    """Vincent's standard account, 2026-11-19: a leverage refused by Hyperliquid answered « Refused by Hyperliquid. »
    and its own reason was nowhere. Every refused send now logs Hyperliquid's status and message — an address cut to
    its first ten characters, no signature, no key."""
    import logging
    enable(t)
    ident = prepared(t)["id"]
    sig = sign(t, ident)
    said = "User or API Wallet " + KEY_A + " does not exist. sig 0x" + "e5" * 32
    t.hl_.exchange = lambda payload: {"status": "err", "response": said}
    with caplog.at_level(logging.INFO, logger="openinterests.orders.relay"):
        assert call(t, RL.RELAY_PATH, {"id": ident, "signature": sig})[:2] == (409, {"say": "Refused by Hyperliquid."})
    lines = [r.getMessage() for r in caplog.records]
    assert any("refused by Hyperliquid" in x and "updateLeverage" in x and "err" in x
               and "User or API Wallet 0xc3c3c3c3… does not exist." in x for x in lines), lines
    assert not any(KEY_A in x or "e5" * 8 in x for x in lines), lines


def test_a_log_that_fails_never_replaces_hyperliquid_s_answer(t):
    """Codex adversarial re-pass on 2fb8fe58: the action is sent — a handler that raises leaves its answer as it came."""
    import logging

    class Broken(logging.Handler):
        def emit(self, record):
            raise RuntimeError("log down")

    log, broken = logging.getLogger("openinterests.orders.relay"), Broken()
    t.hl_.exchange = lambda payload: {"status": "err", "response": "refused"}
    log.addHandler(broken)
    level = log.level
    log.setLevel(logging.INFO)
    try:
        assert t._exchange({"action": {"type": "order"}}, A) == {"status": "err", "response": "refused"}
    finally:
        log.removeHandler(broken)
        log.setLevel(level)


def test_an_approval_hyperliquid_refuses_logs_its_answer(t, caplog):
    import logging
    t.hl_.refuse = True
    with caplog.at_level(logging.INFO, logger="openinterests.orders.relay"):
        assert enable(t)[1][0] == 409
    assert any("refused by Hyperliquid" in x and "approveAgent" in x and "err: refused" in x
               for x in (r.getMessage() for r in caplog.records))


@pytest.mark.parametrize("answer,said", [
    ({"status": "err", "response": "Insufficient margin"}, "err: Insufficient margin"),
    ({"status": "ok", "response": {"type": "order", "data": {"statuses": [
        {"resting": {"oid": 1}}, {"error": "Order must have minimum value of $10."}]}}},
     "ok: Order must have minimum value of $10."),
    ({"status": "ok", "response": {"type": "cancel", "data": {"statuses": [
        {"error": "Order was never placed, already canceled, or filled."}]}}},
     "ok: Order was never placed, already canceled, or filled."),
    ("garbage", "unreadable answer: 'garbage'"),
    ({"status": "ok", "response": {"type": "order", "data": {"statuses": [{"filled": {"oid": 2}}]}}}, None),
    ({"status": "ok", "response": {"type": "cancel", "data": {"statuses": ["success"]}}}, None),
    ({"status": "ok", "response": {"type": "default"}}, None),
    #: Codex adversarial review of 91761438: a malformed answer never raises after the send — said, not inspected
    ({"status": "ok", "response": {"data": "unreadable"}}, "ok: unreadable statuses"),
    ({"status": "ok", "response": {"data": {"statuses": 7}}}, "ok: unreadable statuses"),
    ({"status": "ok", "response": "text"}, "ok: unreadable statuses"),
    ({"status": 1}, "unreadable answer: {'status': 1}"),
])
def test_hyperliquid_s_refusal_in_its_own_words(answer, said):
    assert RL.refusal_said(answer) == said


def _closed_with_its_read_back(t):
    """A position of 2 closed by « Close », its relay's read-back kept for the view asked after it (`_keep_read_back`)."""
    from tests.test_orders_sequences import Desk, run
    t.desk = Desk()
    enable(t)
    t.hl_.position, t.hl_.entry = D("2"), D("10.5")
    assert run(t, "close") == (200, {"done": True, "say": "Closed"})
    return {"type": "clearinghouseState", "user": A}, {"withdrawable": "100.0", "assetPositions": [
        {"type": "oneWay", "position": {"coin": "AVAX", "szi": "2", "entryPx": "10.5"}}]}


def test_a_read_back_serves_every_round_of_its_view(t):
    """THE RELAY'S READ-BACK KEPT FOR ITS KEPT_MS, NOT FOR ITS FIRST ROUND (Testnet session of 2026-11-23, 08:14:32: a
    position closed, the views after it asked their page to read again — the first round, lacking the pause's reads,
    took the read-back away): a first round that draws nothing, then a second 400 ms later — the position and orders
    its page did not give still the relay's, flat."""
    body, _stale = _closed_with_its_read_back(t)
    with t.reading(A), t.shown(A, None):
        assert t._info(body)["assetPositions"] == []
        with pytest.raises(RL.Wanted):
            t._info({"type": "userFunding", "user": A, "startTime": 0})
    t.clock_.t += 0.4
    with t.reading(A), t.shown(A, None):
        assert t._info(body)["assetPositions"] == []


def test_a_read_back_never_overrides_what_the_page_gave(t):
    """WHAT THE PAGE GAVE IN THIS REQUEST, READ AFTER THE RELAY'S READ-BACK, IS THE VIEW'S (a page reloaded within KEPT_MS
    of a « Move target », the position changed meanwhile: its own read drawn, never the read-back's older one)."""
    body, given = _closed_with_its_read_back(t)
    t.clock_.t += 0.4
    with t.reading(A), t.shown(A, [[body, given]]):
        assert t._info(body)["assetPositions"][0]["position"]["szi"] == "2"


@pytest.mark.parametrize("after", ("its KEPT_MS", "another send"))
def test_a_read_back_is_gone_after_kept_ms_and_after_a_send(t, after):
    """A guard for the rule above: past KEPT_MS, or once the account sent another action, the view draws its page's
    reads — never a read-back older than either."""
    body, stale = _closed_with_its_read_back(t)
    if after == "its KEPT_MS":
        t.clock_.t += RL.KEPT_MS / 1000 + 0.1
    else:
        t._exchange({"action": {"type": "noop"}, "nonce": 1, "signature": {}, "vaultAddress": None}, A)
    with t.reading(A), t.shown(A, [[body, stale]]):
        assert t._info(body)["assetPositions"][0]["position"]["szi"] == "2"


def test_a_gesture_within_the_read_back_s_kept_ms_reads_its_checks_anew(t):
    """THE READ-BACK KEPT FOR KEPT_MS SERVES A VIEW ONLY, NEVER A GESTURE'S CHECKS: a position opened again elsewhere
    400 ms after « Closed » — the next « Close » pressed within those 3 s reads Hyperliquid itself, finds it, and closes
    it (the read-back, flat, would have said « Nothing to close »)."""
    from tests.test_orders_sequences import run
    _closed_with_its_read_back(t)
    assert A in t._kept
    t.clock_.t += 0.4
    t.hl_.position, t.hl_.entry = D("1"), D("10.5")
    assert run(t, "close") == (200, {"done": True, "say": "Closed"}) and t.hl_.position == 0


def test_the_double_cancels_a_limit_s_attached_children_filled_in_part_or_not(t):
    """THE DOUBLE AS HYPERLIQUID (the framing's H1, verified by the signed trials of 2026-11-16,
    cancel-keeps-protected-SUI): cancelling a parent limit — filled in part or not — cancels its attached (normalTpsl)
    children; before, the double kept them for a parent filled in part (the « orphan Target » of review 78610d8a)."""
    for part in (D(0), D("0.5")):
        hl = Hyperliquid()
        limit = {"a": 1, "b": True, "p": "10.2", "s": "1.5", "r": False, "t": {"limit": {"tif": "Gtc"}}, "c": "0x1"}
        target = {"a": 1, "b": False, "p": "12", "s": "1.5", "r": True,
                  "t": {"trigger": {"isMarket": True, "triggerPx": "12", "tpsl": "tp"}}, "c": "0x2"}
        hl._apply({"type": "order", "grouping": "normalTpsl", "orders": [limit, target]})
        if part:
            hl.fill_rest(part)
        oid = next(k for k, v in hl.resting.items() if "orig" in v)
        hl._apply({"type": "cancel", "cancels": [{"a": 1, "o": oid}]})
        assert hl.resting == {}, (part, hl.resting)
