#!/usr/bin/env python3
"""THE FAKE HYPERLIQUID THAT TRADES — the simulated load of the beta Mainnet mandate, §11.3 point 4 (« Charge
simulée »): a faithful-enough exchange for many accounts at once, run on loopback beside the service under test, which
reaches it through the bench's guard (`guard.py`: every request to an outside host sent here, nothing beyond loopback).

What it holds, per account: positions, resting orders (limits, position stops and Targets, a limit's attached
protections), leverage per market, fills, the agents approved. What it applies, as Hyperliquid documents it:
  - the per-IP weight of « Rate limits and user limits » (read 2026-11-17, `fake.weight`: 1 200 a minute, `info` 2/20/60,
    `exchange` 1 + one per 40 orders) — over it, 429 and nothing applied; the service's IP (no `X-Sim-IP`) is « vps »,
    each simulated browser its own;
  - nonces: each signer's used once, within its window; an action past its `expiresAfter` refused; a `noop`
    (« Invalidate Pending Nonce ») on a nonce unused marks it used — `ok`, a later action with it refused, nothing
    applied —; on a nonce used, refused (`noop_refused`: every noop refused, nothing marked — an agent not allowed);
  - the agent's signature recovered (`Signatures`), its account the one that approved it.
What it injects (`Faults`, changeable while it runs, `POST /sim/faults`): latencies, errors (500, nothing applied),
partial fills of an immediate order, UNCERTAIN outcomes (applied, the answer never given in time), « slow » and
« silent » Hyperliquid. What it audits (`GET /sim/audit`): a nonce or a cloid sent twice, an action expired or by an
unknown agent, a second entry on a market already held, the weight per minute and per IP.

    python3 scripts/load/hlsim.py --market <a capture root> --port 8799 --registry <file.jsonl> [--crypto real|table]

Never a real network, a real key or a real order: it answers on 127.0.0.1 and holds simulated accounts only."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
import threading
import time
from collections import defaultdict, deque
from decimal import Decimal as D
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "src"))
import fake  # noqa: E402

#: HYPERLIQUID'S PER-IP BUDGET, a rolling minute (« Rate limits and user limits »)
IP_BUDGET = 1200
WINDOW_S = 60.0
#: THE SERVICE UNDER TEST'S IP: a request without `X-Sim-IP` is the VPS's
VPS = "vps"
#: WHAT AN IMMEDIATE ORDER CROSSES: the mid plus or minus this half-spread
HALF_SPREAD = D("0.0005")
#: HYPERLIQUID'S NONCE WINDOW (« Nonces and API wallets »): within two days before and one day after its time
NONCE_PAST_MS, NONCE_FUTURE_MS = 2 * 86_400_000, 86_400_000
USDC = "100000.0"


class Limited(Exception):
    """Over the IP's minute: 429, nothing applied."""


class Faults:
    """WHAT GOES WRONG, and how often — seeded, changeable while the fake runs. `mode`: « normal », « slow » (each answer
    `slow_s` later), « silent » (no answer: the connection held `silent_s`, then dropped)."""

    FIELDS = {"latency_ms": 250.0, "jitter": 0.35, "exchange_ms": 350.0, "error_rate": 0.0, "uncertain_rate": 0.0,
              "uncertain_s": 12.0, "partial_rate": 0.0, "mode": "normal", "slow_s": 4.0, "silent_s": 12.0,
              "hold_orders": 0, "hold_s": 0.0, "noop_refused": False}

    def __init__(self, seed: int = 7, **over):
        self.rng, self.lock = random.Random(seed), threading.Lock()
        self.__dict__.update(self.FIELDS)
        self.set(**over)

    def set(self, **over) -> dict:
        with self.lock:
            for k, v in over.items():
                if k not in self.FIELDS:
                    raise KeyError(k)
                setattr(self, k, type(self.FIELDS[k])(v))
            return self.now()

    def now(self) -> dict:
        return {k: getattr(self, k) for k in self.FIELDS}

    def draw(self) -> float:
        with self.lock:
            return self.rng.random()

    def latency(self, exchange: bool) -> float:
        """Seconds before an answer: a log-normal around the median Europe → Hyperliquid measured (≈ 260 ms a read,
        2026-11-18), « slow » adding its seconds."""
        with self.lock:
            base = (self.exchange_ms if exchange else self.latency_ms) / 1000
            got = base * math.exp(self.rng.gauss(0, self.jitter))
            return got + (self.slow_s if self.mode == "slow" else 0.0)

    def take_hold(self) -> float:
        """The next order held this long after it is applied (the restart during a confirmation), or 0."""
        with self.lock:
            if self.hold_orders > 0:
                self.hold_orders -= 1
                return self.hold_s
            return 0.0


class Signatures:
    """WHO SIGNED — `real`: recovered as Hyperliquid does (the SDK's `action_hash` and phantom agent for an L1 action,
    EIP-712 for an approval; `eth_account`, the pinned SDK); `table`: the load harness's stand-in where those libraries
    are absent (the fast lane): the signature's `s` IS the signer's address and its `r` a hash binding it to what is
    signed — forgeable by design, a seam of this bench only, never of the product."""

    def __init__(self, mode: str = "real"):
        if mode not in ("real", "table"):
            raise ValueError(mode)
        self.mode = mode

    @staticmethod
    def table_r(digest: bytes, address: str) -> int:
        return int.from_bytes(hashlib.sha256(digest + address.lower().encode()).digest(), "big") % (2 ** 255) or 1

    @staticmethod
    def l1_digest(action: dict, nonce: int, expires_after) -> bytes:
        return hashlib.sha256(json.dumps([action, nonce, expires_after], sort_keys=True).encode()).digest()

    @staticmethod
    def typed_digest(typed: dict) -> bytes:
        return hashlib.sha256(json.dumps(typed, sort_keys=True).encode()).digest()

    def _table(self, digest: bytes, sig: dict) -> "str | None":
        address = "0x" + f"{int(sig['s'], 16):040x}"
        return address if int(sig["r"], 16) == self.table_r(digest, address) else None

    def l1(self, action: dict, nonce: int, expires_after, sig: dict) -> "str | None":
        if self.mode == "table":
            return self._table(self.l1_digest(action, nonce, expires_after), sig)
        from eth_account import Account
        from eth_account.messages import encode_typed_data
        from hyperliquid.utils.signing import action_hash, construct_phantom_agent, l1_payload
        data = l1_payload(construct_phantom_agent(action_hash(action, None, nonce, expires_after), False))
        vrs = (sig["v"], int(sig["r"], 16), int(sig["s"], 16))
        return Account.recover_message(encode_typed_data(full_message=data), vrs=vrs).lower()

    def approval(self, action: dict, sig: dict) -> "str | None":
        from openinterests.account import agent as A
        typed = A.approval(action["agentAddress"], chain_id=int(action["signatureChainId"], 16),
                           network=action["hyperliquidChain"].lower(), now_ms=0)[1]
        typed["message"] = {k["name"]: action[k["name"]] for k in A.TYPES}
        if self.mode == "table":
            return self._table(self.typed_digest(typed), sig)
        return A.recover(typed, sig)


class Account:
    def __init__(self):
        self.positions = {}          # coin -> [szi D, entry D]
        self.orders = {}             # oid -> order dict
        self.leverage = {}           # coin -> {"type", "value"}
        self.fills, self.status = [], {}     # fills; cloid/oid -> (order, status, at)
        self.agents = {}             # name -> {"name", "address", "validUntil"}


class Exchange:
    """THE BOOK OF EVERY SIMULATED ACCOUNT, under one lock: what `info` reads and `exchange` changes."""

    def __init__(self, market, *, signatures: Signatures, faults: Faults, clock=time.time, ip_budget: int = IP_BUDGET):
        self.market, self.sig, self.faults, self.clock, self.ip_budget = market, signatures, faults, clock, ip_budget
        self.totals = defaultdict(int)               # « vps » or « browsers » -> weight answered
        self.lock = threading.RLock()
        self.accounts = defaultdict(Account)
        self.agent_of = {}           # agent address -> account
        self.mids = {c: D(str(market.capture["ctx"][c][1])) for c in market.coins()}
        self.szd = {c: 2 for c in self.mids}
        self.oid = 1000
        self.nonces = defaultdict(set)
        #: THE NONCES A NOOP MARKED USED, per signer
        self.voided = set()
        self.cloids = defaultdict(set)
        self.ips = defaultdict(deque)            # ip -> deque[(t, weight)]
        self.audit = defaultdict(list)           # kind -> rows
        self.minutes = defaultdict(lambda: defaultdict(int))     # ip -> minute -> weight
        self.counts = defaultdict(int)

    # -- the per-IP minute ------------------------------------------------------------------------------------------
    def charge(self, ip: str, w: int) -> None:
        now = self.clock()
        with self.lock:
            q = self.ips[ip]
            while q and q[0][0] <= now - WINDOW_S:
                q.popleft()
            used = sum(x for _t, x in q)
            if used + w > self.ip_budget:
                self.counts[f"429:{ip if ip == VPS else 'browser'}"] += 1
                raise Limited(ip)
            q.append((now, w))
            self.minutes[ip][int(now // 60)] += w
            self.totals[VPS if ip == VPS else "browsers"] += w

    # -- reads ------------------------------------------------------------------------------------------------------
    def _ms(self) -> int:
        return int(self.clock() * 1000)

    def book(self, coin: str) -> dict:
        mid = self.mids[coin]
        bid, ask = mid * (1 - HALF_SPREAD), mid * (1 + HALF_SPREAD)
        return {"coin": coin, "time": self._ms(), "levels": [[{"px": f"{bid:.6g}", "sz": "100000", "n": 5}],
                                                             [{"px": f"{ask:.6g}", "sz": "100000", "n": 5}]]}

    def _position_row(self, coin, szi, entry, lev):
        mid = self.mids[coin]
        return {"type": "oneWay", "position": {
            "coin": coin, "szi": f"{szi.normalize():f}", "entryPx": f"{entry:.6g}", "liquidationPx": None,
            "leverage": dict(lev), "positionValue": f"{abs(szi) * mid:.2f}", "unrealizedPnl": f"{szi * (mid - entry):.2f}",
            "returnOnEquity": "0.0", "marginUsed": f"{abs(szi) * mid / max(lev['value'], 1):.2f}", "maxLeverage": 10,
            "cumFunding": {"allTime": "0.0", "sinceOpen": "0.0", "sinceChange": "0.0"}}}

    def _lev(self, a: Account, coin: str) -> dict:
        return a.leverage.setdefault(coin, {"type": "isolated", "value": 5})

    def account_read(self, kind: str, body: dict):
        user = str(body.get("user", "")).lower()
        a = self.accounts[user]
        if kind == "clearinghouseState":
            held = [(c, p) for c, p in sorted(a.positions.items()) if p[0]]
            used = sum(abs(p[0]) * self.mids[c] / self._lev(a, c)["value"] for c, p in held)
            summary = {"accountValue": USDC, "totalNtlPos": f"{sum(abs(p[0]) * self.mids[c] for c, p in held):.2f}",
                       "totalRawUsd": USDC, "totalMarginUsed": f"{used:.2f}"}
            return {"marginSummary": summary, "crossMarginSummary": summary, "crossMaintenanceMarginUsed": "0.0",
                    "withdrawable": f"{D(USDC) - used:.2f}", "time": self._ms(),
                    "assetPositions": [self._position_row(c, p[0], p[1], self._lev(a, c)) for c, p in held]}
        if kind == "frontendOpenOrders":
            return [self._listed(oid, o) for oid, o in sorted(a.orders.items())]
        if kind == "activeAssetData":
            coin = body["coin"]
            return {"user": user, "coin": coin, "leverage": dict(self._lev(a, coin)), "markPx": str(self.mids[coin]),
                    "maxTradeSzs": ["1000000", "1000000"], "availableToTrade": ["100000", "100000"]}
        if kind == "userAbstraction":
            return "default"
        if kind == "spotClearinghouseState":
            return {"balances": [{"coin": "USDC", "token": 0, "total": "0.0", "hold": "0.0", "entryNtl": "0.0"}],
                    "tokenToAvailableAfterMaintenance": [[0, "0.0"]]}
        if kind == "extraAgents":
            return list(a.agents.values())
        if kind in ("userFillsByTime", "userFills"):
            since = int(body.get("startTime") or 0)
            return [f for f in a.fills if f["time"] >= since][-2000:]
        if kind == "userFunding":
            return []
        if kind == "orderStatus":
            got = a.status.get(str(body.get("oid")).lower())
            if got is None:
                return {"status": "unknownOid"}
            order, status, at = got
            return {"status": "order", "order": {"order": order, "status": status, "statusTimestamp": at}}
        if kind == "historicalOrders":
            return [{"order": o, "status": s, "statusTimestamp": t} for o, s, t in list(a.status.values())[-200:]]
        if kind == "userRateLimit":
            return {"cumVlm": "0.0", "nRequestsUsed": 0, "nRequestsCap": 10000}
        if kind == "userFees":
            return fake.ACCOUNT["userFees"]
        if kind == "portfolio":
            return fake.ACCOUNT["portfolio"]
        if kind in ("openOrders", "userNonFundingLedgerUpdates", "twapHistory", "subAccounts", "userVaultEquities"):
            return []
        if kind == "userRole":
            return {"role": "user"}
        raise KeyError(kind)

    ACCOUNT_KINDS = {"clearinghouseState", "frontendOpenOrders", "activeAssetData", "userAbstraction",
                     "spotClearinghouseState", "extraAgents", "userFillsByTime", "userFills", "userFunding",
                     "orderStatus", "historicalOrders", "userRateLimit", "userFees", "portfolio", "openOrders",
                     "userNonFundingLedgerUpdates", "twapHistory", "subAccounts", "userVaultEquities", "userRole"}

    def info(self, body: dict) -> tuple:
        """(answer, items) of one `info` body; KeyError for a type unknown here."""
        kind = body.get("type")
        with self.lock:
            if kind in self.ACCOUNT_KINDS:
                got = self.account_read(kind, body)
                return got, len(got) if isinstance(got, list) else 0
            if kind == "l2Book":
                return self.book(body["coin"]), 0
            if kind == "allMids":
                return {c: f"{m:.6g}" for c, m in self.mids.items()}, 0
            if kind == "meta":
                if body.get("dex"):
                    raise KeyError("a builder's dex")
                return {"universe": [{"name": c, "szDecimals": self.szd[c], "maxLeverage": 10} for c in self.mids]}, 0
            if kind == "metaAndAssetCtxs":
                meta = {"universe": [{"name": c, "szDecimals": self.szd[c], "maxLeverage": 10} for c in self.mids]}
                return [meta, [dict(self.market.ctx(c), markPx=f"{m:.6g}", midPx=f"{m:.6g}")
                               for c, m in self.mids.items()]], 0
            if kind == "perpDexs":
                return [None], 0
            if kind == "exchangeStatus":
                return {"time": self._ms(), "specialStatuses": None}, 0
        got, items, _account = fake.info(self.market, body)
        return got, items

    # -- the exchange -----------------------------------------------------------------------------------------------
    def _listed(self, oid: int, o: dict) -> dict:
        trig = o.get("trigger")
        return {"coin": o["coin"], "oid": oid, "cloid": o.get("cloid"), "side": "B" if o["buy"] else "A",
                "limitPx": o["px"], "sz": o["sz"], "origSz": o["orig"], "timestamp": o["at"], "reduceOnly": o["reduce"],
                "isTrigger": bool(trig), "isPositionTpsl": bool(o.get("pos")), "tif": None if trig else o["tif"],
                "orderType": ("Stop Market" if trig["tpsl"] == "sl" else "Take Profit Market") if trig else "Limit",
                "triggerPx": trig["px"] if trig else "0.0",
                "triggerCondition": "N/A" if not trig else ("Price below " if trig["below"] else "Price above ") +
                trig["px"], "children": []}

    def _record(self, a: Account, oid: int, o: dict, status: str) -> None:
        row = (self._listed(oid, o), status, self._ms())
        a.status[str(oid)] = row
        if o.get("cloid"):
            a.status[o["cloid"].lower()] = row

    def _fill(self, user: str, a: Account, coin: str, signed: D, px: D, oid: int, cloid, reduce: bool) -> None:
        pos = a.positions.setdefault(coin, [D(0), D(0)])
        before = pos[0]
        if not reduce and (before == 0 or (before > 0) == (signed > 0)):
            pos[1] = (abs(before) * pos[1] + abs(signed) * px) / (abs(before) + abs(signed))
        pos[0] = before + signed
        self.counts["fills"] += 1
        a.fills.append({"coin": coin, "px": f"{px:.6g}", "sz": f"{abs(signed).normalize():f}",
                        "side": "B" if signed > 0 else "A", "time": self._ms(), "startPosition": f"{before:f}",
                        "dir": "Open Long" if signed > 0 and not reduce else "Close Long" if signed < 0 else "Close Short"
                        if reduce else "Open Short", "closedPnl": "0.0", "hash": "0x" + "0" * 64, "oid": oid,
                        "crossed": True, "fee": f"{abs(signed) * px * D('0.00045'):.6f}", "tid": self.counts["fills"],
                        "feeToken": "USDC", **({"cloid": cloid} if cloid else {})})
        if pos[0] == 0:
            pos[1] = D(0)
            #: A POSITION AT ZERO TAKES ITS OWN TP/SL WITH IT
            for k in [k for k, o in a.orders.items() if o["coin"] == coin and o.get("pos")]:
                self._record(a, k, a.orders.pop(k), "canceled")
            #: AND ANY REDUCE-ONLY ORDER ACTIVE ON IT, which would no longer reduce a position (Hyperliquid's order
            #: status `reduceOnlyCanceled`, 2026-11-20 — the bench left a limit's attached Target resting after its stop
            #: closed the position, never seen on Hyperliquid). A child still waiting for its parent is not active
            for k in [k for k, o in a.orders.items() if o["coin"] == coin and o["reduce"] and not o.get("parent")]:
                self._record(a, k, a.orders.pop(k), "reduceOnlyCanceled")

    def _order(self, user: str, a: Account, w: dict, grouping: str, parent) -> "dict | str":
        coin = next((c for i, c in enumerate(self.mids) if i == int(w["a"])), None)
        if coin is None:
            return {"error": f"Asset {w['a']} not listed"}
        cloid = (w.get("c") or "").lower() or None
        if cloid:
            if cloid in self.cloids[user]:
                self.audit["cloid_twice"].append({"user": user, "cloid": cloid, "t": self._ms()})
                return {"error": "Duplicate cloid"}
            self.cloids[user].add(cloid)
        buy, reduce, size, px = bool(w["b"]), bool(w["r"]), D(str(w["s"])), D(str(w["p"]))
        self.oid += 1
        oid = self.oid
        o = {"coin": coin, "buy": buy, "reduce": reduce, "sz": f"{size.normalize():f}", "orig": f"{size.normalize():f}",
             "px": f"{px.normalize():f}", "cloid": cloid, "at": self._ms(), "tif": None}
        held = a.positions.get(coin, [D(0)])[0]
        if "trigger" in w["t"]:
            t = w["t"]["trigger"]
            long_side = not buy               # a sell protects a long
            below = (t["tpsl"] == "sl") == long_side
            o.update(trigger={"tpsl": t["tpsl"], "px": f"{D(str(t['triggerPx'])).normalize():f}", "below": below,
                              "market": bool(t.get("isMarket"))}, pos=grouping == "positionTpsl",
                     parent=parent if grouping == "normalTpsl" else None)
            if size == 0:
                o["sz"] = o["orig"] = "0.0"
            a.orders[oid] = o
            self._record(a, oid, o, "open")
            return "waitingForFill" if grouping == "normalTpsl" else "waitingForTrigger"
        tif = w["t"]["limit"]["tif"]
        o["tif"] = tif
        if not reduce:
            entries = [x for x in a.orders.values() if x["coin"] == coin and not x["reduce"] and not x.get("trigger")]
            if held or entries:
                self.audit["second_entry"].append({"user": user, "coin": coin, "t": self._ms(), "held": str(held)})
        mid = self.mids[coin]
        crosses = px >= mid * (1 + HALF_SPREAD) if buy else px <= mid * (1 - HALF_SPREAD)
        fillable = size
        if reduce:
            fillable = min(size, abs(held)) if held and (held > 0) != buy else D(0)
        if crosses and fillable and tif in ("Ioc", "Gtc") and self.faults.draw() < self.faults.partial_rate:
            fillable = max((fillable * D(str(round(0.3 + 0.4 * self.faults.draw(), 2)))).quantize(
                D(1).scaleb(-self.szd[coin])), D(1).scaleb(-self.szd[coin]))
            self.counts["partial"] += 1
        filled = fillable if crosses else D(0)
        at = mid * (1 + HALF_SPREAD) if buy else mid * (1 - HALF_SPREAD)
        if filled:
            self._fill(user, a, coin, filled if buy else -filled, at, oid, cloid, reduce)
        rest = size - filled
        if tif == "Gtc" and rest > 0 and not (reduce and not held):
            o["sz"] = f"{rest.normalize():f}"
            a.orders[oid] = o
            self._record(a, oid, o, "open")
            if not filled:
                return {"resting": {"oid": oid, **({"cloid": cloid} if cloid else {})}}
        else:
            #: ITS SIZE LEFT AS HYPERLIQUID STATES IT: a part filled is told by `sz` below `origSz` (`relay._attribute`)
            self._record(a, oid, dict(o, sz=f"{(size - filled).normalize():f}"),
                         "filled" if filled == size else "canceled" if filled else "rejected")
        if not filled:
            return {"error": "Order could not immediately match against any resting orders. asset=" + str(w["a"])}
        if filled == size or tif == "Gtc":
            self._activate_children(a, oid)
        return {"filled": {"totalSz": f"{filled.normalize():f}", "avgPx": f"{at:.6g}", "oid": oid,
                           **({"cloid": cloid} if cloid else {})}}

    def _activate_children(self, a: Account, parent: int) -> None:
        for o in a.orders.values():
            if o.get("parent") == parent:
                o["parent"] = None
                o["pos"] = False

    def _cancel(self, a: Account, oid) -> "dict | str":
        o = a.orders.pop(int(oid), None) if str(oid).isdigit() else None
        if o is None:
            return {"error": "Order was never placed, already canceled, or filled."}
        self._record(a, int(oid), o, "canceled")
        if o["sz"] == o["orig"]:                         # a limit unfilled takes its attached protections with it
            for k in [k for k, x in a.orders.items() if x.get("parent") == int(oid)]:
                self._record(a, k, a.orders.pop(k), "canceled")
        return "success"

    def _modify(self, user: str, a: Account, oid, w: dict) -> "dict | str":
        o = a.orders.pop(int(oid), None)
        if o is None:
            return {"error": "Cannot modify canceled or filled order"}
        self._record(a, int(oid), o, "canceled")
        self.oid += 1
        trig = w["t"].get("trigger")
        n = dict(o, cloid=(w.get("c") or "").lower() or o.get("cloid"), at=self._ms())
        if trig:
            n["trigger"] = dict(o["trigger"], px=f"{D(str(trig['triggerPx'])).normalize():f}")
            n["px"] = f"{D(str(w['p'])).normalize():f}"
        else:
            n.update(px=f"{D(str(w['p'])).normalize():f}", sz=f"{D(str(w['s'])).normalize():f}",
                     orig=f"{D(str(w['s'])).normalize():f}")
        a.orders[self.oid] = n
        for x in a.orders.values():
            if x.get("parent") == int(oid):
                x["parent"] = self.oid
        self._record(a, self.oid, n, "open")
        return "waitingForTrigger" if trig else {"resting": {"oid": self.oid}}

    def exchange(self, payload: dict) -> "tuple[dict, str | None]":
        """(the answer, the account it acted for or None) — applied under the lock. Never raises on a malformed
        payload: Hyperliquid answers `err`."""
        action, nonce, sig = payload.get("action") or {}, payload.get("nonce"), payload.get("signature") or {}
        kind = action.get("type")
        now = self._ms()
        with self.lock:
            if kind == "approveAgent":
                user = self.sig.approval(action, sig)
                if not user:
                    return {"status": "err", "response": "Invalid signature"}, None
                signer = user
            else:
                signer = self.sig.l1(action, nonce, payload.get("expiresAfter"), sig)
                user = self.agent_of.get(signer or "")
                if user is None:
                    self.audit["unknown_agent"].append({"signer": signer, "type": kind, "t": now})
                    return {"status": "err", "response": f"User or API Wallet {signer} does not exist."}, None
            if kind == "noop" and self.faults.noop_refused:
                return {"status": "err", "response": "noop not allowed"}, user
            if nonce in self.nonces[signer]:
                #: A NOOP ON A NONCE USED, OR AN ACTION ON A NONCE A NOOP USED: by design (`relay._settle`), never « a
                #: nonce sent twice » by the service
                voided = (signer, nonce) in self.voided
                self.audit["noop_on_used" if kind == "noop" else "after_noop" if voided else "nonce_twice"].append(
                    {"signer": signer, "nonce": nonce, "type": kind, "t": now})
                return {"status": "err", "response": "Invalid nonce: duplicate nonce"}, user
            if not isinstance(nonce, int) or not now - NONCE_PAST_MS < nonce < now + NONCE_FUTURE_MS:
                self.audit["nonce_window"].append({"signer": signer, "nonce": nonce, "t": now})
                return {"status": "err", "response": "Invalid nonce: outside the window"}, user
            exp = payload.get("expiresAfter")
            if exp is not None and now > int(exp):
                self.audit["expired"].append({"user": user, "type": kind, "t": now, "late_ms": now - int(exp)})
                return {"status": "err", "response": "Action expired"}, user
            self.nonces[signer].add(nonce)
            if kind == "noop":
                self.voided.add((signer, nonce))
                self.counts["exchange:noop"] += 1
                return {"status": "ok", "response": {"type": "default"}}, user
            a = self.accounts[user]
            self.counts[f"exchange:{kind}"] += 1
            if kind == "approveAgent":
                name = action["agentName"].split(" valid_until ")[0]
                until = int(action["agentName"].split(" valid_until ")[1])
                old = a.agents.get(name)
                if old:
                    self.agent_of.pop(old["address"], None)
                a.agents[name] = {"name": name, "address": action["agentAddress"].lower(), "validUntil": until}
                self.agent_of[action["agentAddress"].lower()] = user
                return {"status": "ok", "response": {"type": "default"}}, user
            if kind == "updateLeverage":
                coin = list(self.mids)[int(action["asset"])]
                a.leverage[coin] = {"type": "cross" if action["isCross"] else "isolated", "value": int(action["leverage"])}
                return {"status": "ok", "response": {"type": "default"}}, user
            if kind == "order":
                statuses, parent = [], None
                for w in action["orders"]:
                    got = self._order(user, a, w, action.get("grouping", "na"), parent)
                    if action.get("grouping") == "normalTpsl" and parent is None:
                        parent = self.oid
                    statuses.append(got)
                return {"status": "ok", "response": {"type": "order", "data": {"statuses": statuses}}}, user
            if kind == "cancel":
                return {"status": "ok", "response": {"type": "cancel", "data": {"statuses": [
                    self._cancel(a, c["o"]) for c in action["cancels"]]}}}, user
            if kind == "batchModify":
                return {"status": "ok", "response": {"type": "order", "data": {"statuses": [
                    self._modify(user, a, m["oid"], m["order"]) for m in action["modifies"]]}}}, user
            return {"status": "err", "response": f"unknown action {kind}"}, user

    # -- the market moves -------------------------------------------------------------------------------------------
    def tick(self, coin: str, px) -> int:
        """The mid of `coin` set to `px`: resting limits crossed filled, protections crossed triggered — what happens
        while nobody is there. Returns how many orders acted."""
        acted = 0
        with self.lock:
            self.mids[coin] = D(str(px))
            mid = self.mids[coin]
            for user, a in list(self.accounts.items()):
                for oid, o in sorted(a.orders.items()):
                    if oid not in a.orders or o["coin"] != coin or o.get("parent"):
                        continue
                    held = a.positions.get(coin, [D(0)])[0]
                    if o.get("trigger"):
                        t = o["trigger"]
                        hit = mid <= D(t["px"]) if t["below"] else mid >= D(t["px"])
                        if not hit:
                            continue
                        size = abs(held) if o["sz"] in ("0.0", "0") or o.get("pos") else min(D(o["sz"]), abs(held))
                        del a.orders[oid]
                        if held and size and (held > 0) != o["buy"]:
                            self._fill(user, a, coin, size if o["buy"] else -size, mid, oid, o.get("cloid"), True)
                            self._record(a, oid, o, "triggered")
                            acted += 1
                        else:
                            self._record(a, oid, o, "canceled")
                        continue
                    crosses = mid <= D(o["px"]) if o["buy"] else mid >= D(o["px"])
                    if crosses:
                        size = D(o["sz"])
                        del a.orders[oid]
                        self._fill(user, a, coin, size if o["buy"] else -size, D(o["px"]), oid, o.get("cloid"),
                                   o["reduce"])
                        self._record(a, oid, dict(o, sz="0.0"), "filled")
                        self._activate_children(a, oid)
                        acted += 1
        return acted

    def strip(self, user: str, coin: str) -> int:
        """The account's stops on `coin` cancelled outside the product (Hyperliquid's own app): its position unprotected."""
        with self.lock:
            a = self.accounts[user.lower()]
            gone = [k for k, o in a.orders.items() if o["coin"] == coin and (o.get("trigger") or {}).get("tpsl") == "sl"]
            for k in gone:
                self._record(a, k, a.orders.pop(k), "canceled")
            return len(gone)

    # -- the audit --------------------------------------------------------------------------------------------------
    def report(self) -> dict:
        with self.lock:
            minutes = {ip if ip == VPS else "browser:max": None for ip in self.minutes}
            vps = self.minutes.get(VPS, {})
            browsers = [w for ip, m in self.minutes.items() if ip != VPS for w in m.values()]
            minutes = {"vps_max": max(vps.values(), default=0), "vps_by_minute": dict(sorted(vps.items())),
                       "browser_max": max(browsers, default=0), "totals": dict(self.totals),
                       "ip_budget": self.ip_budget}
            return {"audit": {k: v[-20:] for k, v in self.audit.items()}, "audit_counts": {k: len(v) for k, v in
                                                                                         self.audit.items()},
                    "counts": dict(self.counts), "weight": minutes,
                    "positions": {u: {c: f"{p[0].normalize():f}" for c, p in a.positions.items() if p[0]}
                                  for u, a in self.accounts.items()},
                    "orders": {u: len(a.orders) for u, a in self.accounts.items() if a.orders}}

    def truth(self, user: str) -> dict:
        """What the exchange holds for `user`: positions and the cloids resting — the reconciliation's reference."""
        with self.lock:
            a = self.accounts[user.lower()]
            return {"positions": {c: f"{p[0].normalize():f}" for c, p in a.positions.items() if p[0]},
                    "orders": sorted(o.get("cloid") or str(k) for k, o in a.orders.items())}


def server(ex: Exchange, registry: "Path | None", *, port: int) -> ThreadingHTTPServer:
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"

        def log_message(self, *_a):
            pass

        def _send(self, status, answer) -> None:
            data = json.dumps(answer).encode()
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except OSError:                                  # the client gave up: its answer is lost, as on a network
                pass

        def _row(self, row) -> None:
            if registry is not None:
                with lock, registry.open("a") as f:
                    f.write(json.dumps(row) + "\n")

        def do_GET(self):
            u = urlsplit(self.path)
            if u.path == "/sim/audit":
                return self._send(200, ex.report())
            if u.path == "/sim/faults":
                return self._send(200, ex.faults.now())
            if u.path.startswith("/sim/truth/"):
                return self._send(200, ex.truth(u.path.rsplit("/", 1)[-1]))
            return self._send(404, {})

        def do_POST(self):
            t0, u = time.time(), urlsplit(self.path)
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                return self._send(400, {})
            if u.path == "/sim/faults":
                try:
                    return self._send(200, ex.faults.set(**body))
                except (KeyError, ValueError) as exc:
                    return self._send(400, {"error": repr(exc)})
            if u.path == "/sim/tick":
                return self._send(200, {"acted": sum(ex.tick(c, px) for c, px in body.items())})
            if u.path == "/sim/strip":
                return self._send(200, {"removed": ex.strip(body["user"], body["coin"])})
            if u.path == "/sim/budget":                     # the per-IP minute from now on (onboarding apart)
                ex.ip_budget = int(body["ip_budget"])
                return self._send(200, {"ip_budget": ex.ip_budget})
            ip = self.headers.get("X-Sim-IP") or VPS
            host = self.headers.get("X-Bench-Host") or "api.hyperliquid-testnet.xyz"
            row = {"t": t0, "ip": ip, "path": u.path, "host": host, "unit": self.headers.get("X-Bench-Unit")}
            f = ex.faults
            if f.mode == "silent":
                time.sleep(f.silent_s)                      # no answer: the connection dropped after the client's wait
                self.close_connection = True
                self._row(dict(row, status="silent"))
                return None
            exchange = u.path == "/exchange"
            if host not in fake.HL:
                try:
                    answer = fake.outside(ex.market, host, u.path, {})
                    return self._send(200, answer)
                except KeyError:
                    self._row(dict(row, status=599, unknown=f"{host}{u.path}"))
                    return self._send(599, {"error": "unknown to the bench"})
            try:
                if exchange:
                    n = len(body.get("action", {}).get("orders") or body.get("action", {}).get("cancels") or
                            body.get("action", {}).get("modifies") or ())
                    w = 1 + n // 40
                    ex.charge(ip, w)
                    row.update(type="exchange:" + str(body.get("action", {}).get("type")), weight=w,
                               nonce=body.get("nonce"))
                    if f.draw() < f.error_rate:
                        time.sleep(f.latency(True))
                        self._row(dict(row, status=500))
                        return self._send(500, {"error": "simulated"})
                    answer, user = ex.exchange(body)
                    row.update(user=user, ok=answer.get("status") == "ok")
                    held = f.take_hold()
                    if held or f.draw() < f.uncertain_rate:
                        #: APPLIED, ITS ANSWER NEVER GIVEN IN TIME: the relay's read times out — an outcome unknown
                        self._row(dict(row, status="uncertain"))
                        time.sleep(held or f.uncertain_s)
                        self.close_connection = True
                        return None
                    time.sleep(f.latency(True))
                else:
                    kind = body.get("type")
                    answer, items = ex.info(body)
                    w = fake.weight(kind, items)
                    ex.charge(ip, w)
                    row.update(type=kind, weight=w, user=body.get("user"))
                    if f.draw() < f.error_rate:
                        time.sleep(f.latency(False))
                        self._row(dict(row, status=500))
                        return self._send(500, {"error": "simulated"})
                    time.sleep(f.latency(False))
            except Limited:
                self._row(dict(row, status=429))
                return self._send(429, None)
            except (KeyError, ValueError, TypeError, IndexError) as exc:
                self._row(dict(row, status=599, unknown=repr(exc)[:200]))
                return self._send(599, {"error": "unknown to the bench"})
            self._row(dict(row, status=200, ms=round((time.time() - t0) * 1000)))
            return self._send(200, answer)

    class Server(ThreadingHTTPServer):
        #: SET BEFORE `listen` (Codex's review of 165c3e00: set after, the fake kept `socketserver`'s five)
        request_queue_size = 256
        daemon_threads = True

    return Server(("127.0.0.1", port), Handler)


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--market", required=True, help="a capture root: its latest asset-ctx-*.jsonl.gz")
    a.add_argument("--port", type=int, default=8799)
    a.add_argument("--registry")
    a.add_argument("--crypto", default="real", choices=("real", "table"))
    a.add_argument("--faults", default="{}", help="JSON, the Faults' fields")
    a.add_argument("--seed", type=int, default=7)
    a.add_argument("--ip-budget", type=int, default=IP_BUDGET, help="the per-IP minute, Hyperliquid's 1 200")
    o = a.parse_args(argv)
    ex = Exchange(fake.Market(o.market), signatures=Signatures(o.crypto), faults=Faults(o.seed, **json.loads(o.faults)),
                  ip_budget=o.ip_budget)
    srv = server(ex, Path(o.registry) if o.registry else None, port=o.port)
    print(f"hlsim on 127.0.0.1:{o.port}", flush=True)
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
