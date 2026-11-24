"""THE SIMULATED ACCOUNTS OF THE LOAD (beta Mainnet mandate §11.3.4): each a browser as the product's pages drive it —
its wallet signs in (EIP-4361), « Enable trading » registers its signer's key and has the wallet approve it, its page
reads its own account at « Hyperliquid » (the fake, from ITS OWN IP: mandate §4.3) and gives those reads to its view, and
each gesture runs as `wallet.js`'s `run` does: prepare, the signer fetches the action and signs it, relay, until done.

Keys are made here from a counter and a seed — throwaway, never funded, never sent anywhere but the fake on loopback.
`crypto="table"`: the bench's stand-in signatures (`hlsim.Signatures`), for a Python without `eth_account`."""
from __future__ import annotations

import hashlib
import http.client
import json
import re
import secrets
import threading
import time
from collections import defaultdict
from urllib.parse import urlsplit

import hlsim

CHAIN = 42161
_ADDRESS = re.compile(r"0x[0-9a-f]{40}")
#: A GESTURE'S STEPS AT MOST, AS THE PAGE (`wallet.js`, `run`: « if(++n>24) throw said("Not done") »)
MAX_STEPS = 24


class Timings:
    """Every request's time by route, every gesture's by kind, every answer that is not 200 — thread-safe."""

    def __init__(self):
        self.lock = threading.Lock()
        self.routes = defaultdict(list)      # route -> [(t, ms, status)]
        self.gestures = []                   # dicts
        #: EVERY SIMULATED ADDRESS -> ITS ACCOUNT: an answer naming another account's is an isolation failure
        self.owners, self.leaks = {}, []

    def add(self, route: str, ms: float, status: int) -> None:
        with self.lock:
            self.routes[route].append((time.time(), ms, status))

    def gesture(self, row: dict) -> None:
        with self.lock:
            self.gestures.append(row)


def _hex(i: int, n: int = 64) -> str:
    return "0x" + f"{i:0{n}x}"


class Browser:
    """One simulated account: its wallet, its signer's key, its session cookie, its page's reads."""

    def __init__(self, i: int, *, api: int, origin: str, signer: str, fake: int, crypto: str, timings: Timings,
                 seed: str = "oi-load"):
        self.i, self.api, self.origin, self.signer_origin, self.fake = i, api, origin, signer, fake
        self.crypto, self.t = crypto, timings
        self.main_key = hashlib.sha256(f"{seed}|{i}|main".encode()).digest()
        self.agent_key = hashlib.sha256(f"{seed}|{i}|agent".encode()).digest()
        self.address = self._address(self.main_key)
        self.agent = self._address(self.agent_key)
        self.cookie, self.ip = None, f"browser-{i}"
        #: ITS OWN CLIENT ADDRESS AT THE APP, as Caddy would name it (the sign-in's limits per client,
        #: `openinterests.account.limits`): from loopback, believed — never every simulated browser one client
        self.client = f"10.{(i >> 16) & 255}.{(i >> 8) & 255}.{i & 255}"
        timings.owners.update({self.address: i, self.agent: i})

    # -- keys and signatures ----------------------------------------------------------------------------------------
    def _address(self, key: bytes) -> str:
        if self.crypto == "table":
            return "0x" + hashlib.sha256(key).hexdigest()[:40]
        from eth_account import Account
        return Account.from_key(key).address.lower()

    def _table(self, digest: bytes, address: str) -> dict:
        return {"r": hex(hlsim.Signatures.table_r(digest, address)), "s": hex(int(address, 16)), "v": 27}

    @staticmethod
    def _joined(sig: dict) -> str:
        return "0x" + f"{int(sig['r'], 16):064x}{int(sig['s'], 16):064x}{sig['v']:02x}"

    def sign_message(self, message: str) -> str:
        if self.crypto == "table":
            return self._joined(self._table(hashlib.sha256(message.encode()).digest(), self.address))
        from eth_account import Account
        from eth_account.messages import encode_defunct
        return "0x" + Account.sign_message(encode_defunct(text=message), self.main_key).signature.hex().removeprefix("0x")

    def sign_typed(self, typed: dict) -> str:
        if self.crypto == "table":
            return self._joined(self._table(hlsim.Signatures.typed_digest(typed), self.address))
        from eth_account import Account
        return "0x" + Account.sign_typed_data(self.main_key, full_message=typed).signature.hex().removeprefix("0x")

    def sign_l1(self, action: dict, nonce: int, expires_after: int) -> dict:
        if self.crypto == "table":
            return self._table(hlsim.Signatures.l1_digest(action, nonce, expires_after), self.agent)
        from eth_account import Account
        from hyperliquid.utils.signing import sign_l1_action
        return sign_l1_action(Account.from_key(self.agent_key), action, None, nonce, expires_after, False)

    # -- HTTP -------------------------------------------------------------------------------------------------------
    def call(self, method: str, path: str, body=None, *, route=None, origin="page", cookie=True, timeout=40.0):
        """(status, JSON or None) — every request timed under `route`; a connection refused or cut is status 0."""
        headers = {"Content-Type": "application/json", "X-Forwarded-For": self.client}
        if cookie and self.cookie:
            headers["Cookie"] = self.cookie
        if origin == "page":
            headers.update({"Origin": self.origin, "X-OI-Decide": "1"})
        elif origin == "signer":
            headers["Origin"] = self.signer_origin
        data = None if body is None else json.dumps(body).encode()
        t0 = time.perf_counter()
        status, out, cookies = 0, None, []
        conn = http.client.HTTPConnection("127.0.0.1", self.api, timeout=timeout)
        try:
            conn.request(method, path, body=data, headers=headers)
            r = conn.getresponse()
            status, raw = r.status, r.read()
            cookies = r.headers.get_all("Set-Cookie") or []
            try:
                out = json.loads(raw) if raw else None
            except ValueError:
                out = None
        except OSError:
            status = 0
        finally:
            conn.close()
        self.t.add(route or urlsplit(path).path, (time.perf_counter() - t0) * 1000, status)
        text = json.dumps(out).lower() if out is not None else ""
        others = {a for a in _ADDRESS.findall(text) if self.t.owners.get(a, self.i) != self.i}
        if others:
            with self.t.lock:
                self.t.leaks.append({"account": self.i, "route": route or path, "others": sorted(others)[:3]})
        for c in cookies:
            self.cookie = c.split(";", 1)[0]
        return status, out

    def hl(self, body: dict, timeout=10.0):
        """A read of the page at « Hyperliquid », from this browser's own IP; raises OSError when unanswered."""
        conn = http.client.HTTPConnection("127.0.0.1", self.fake, timeout=timeout)
        try:
            conn.request("POST", "/info", body=json.dumps(body).encode(),
                         headers={"Content-Type": "application/json", "X-Sim-IP": self.ip})
            r = conn.getresponse()
            raw = r.read()
            if r.status != 200:
                raise OSError(f"hl {r.status}")
            return json.loads(raw)
        finally:
            conn.close()

    # -- the journeys -----------------------------------------------------------------------------------------------
    def sign_in(self) -> bool:
        s, out = self.call("POST", "/api/account/challenge", {"address": self.address, "chainId": CHAIN})
        if s != 200:
            return False
        s, out = self.call("POST", "/api/account/verify", {"message": out["message"],
                                                           "signature": self.sign_message(out["message"])})
        return s == 200 and (out or {}).get("address") == self.address

    def profile(self, allocated="10000", risk="50") -> bool:
        got = [self.call("POST", "/api/profile/allocated", {"amount": allocated})[0],
               self.call("POST", "/api/profile/risk", {"mode": "usd", "value": risk})[0],
               self.call("POST", "/api/profile/drawdown", {"value": "100"})[0]]
        return all(s == 200 for s in got)

    def enable(self) -> bool:
        """« Enable trading »: the signer registers its key from its origin, the wallet approves it, the server relays."""
        s, _ = self.call("POST", "/api/orders/agent/register", {"account": self.address, "agent": self.agent},
                         origin="signer")
        if s != 200:
            return False
        s, x = self.call("POST", "/api/orders/agent/approval", {})
        if s != 200:
            return False
        s, out = self.call("POST", "/api/orders/agent/approve", {"id": x["id"], "signature": self.sign_typed(x["typed"])})
        return s == 200 and ((out or {}).get("agent") or {}).get("address") == self.agent

    def view(self, coin: str, *, rounds=4) -> "tuple[int, dict | None]":
        """The asset's view as its page asks it: the reads it names made by this browser, given back, until drawn."""
        reads = None
        for _ in range(rounds):
            s, out = self.call("POST", f"/api/asset/view?coin={coin}", {"reads": reads} if reads else {},
                               route="/api/asset/view")
            if s != 200 or not out or "reads" not in out:
                return s, out
            got = list(reads or [])
            try:
                got += [[b, self.hl(b)] for b in out["reads"] if b not in [x[0] for x in got]]
            except OSError:
                return -1, None                       # the page's own reads unanswered: nothing drawn
            reads = got[:48]
        return s, out

    def ticket(self, coin: str, changes: dict) -> "str | None":
        """The ticket prepared and shown: its quote's id, else None."""
        s, out = self.call("POST", "/api/asset/prepare", {"coin": coin, "changes": changes})
        if s != 200:
            return None
        s, out = self.view(coin)
        quote = (((out or {}).get("state") or {}).get("figures") or {}).get("quote") if s == 200 else None
        return quote and quote.get("id")

    def keyed(self) -> bool:
        s, j = self.call("GET", "/api/orders/agent", route="/api/orders/agent")
        return s == 200 and ((j or {}).get("agent") or {}).get("address") == self.agent

    def run(self, coin: str, gesture: str, *, quote=None, price=None, extra=None, label="", gid=None,
            on_prepared=None, deadline_s=None) -> dict:
        """ONE GESTURE AS `wallet.js` RUNS IT: the key checked, then each step prepared, fetched by the signer, signed,
        relayed — an answer unread waits as the server says; a relay unanswered or refused, a second, then asked again.
        Returns its row: kind, outcome (`done`, the server's words; `refused`, its words; `failed`), time, steps."""
        gid = gid or secrets.token_hex(16)
        t0, n, row = time.perf_counter(), 0, {"account": self.i, "coin": coin, "gesture": gesture, "label": label,
                                              "gid": gid, "t0": time.time()}

        def end(outcome, say=None):
            row.update(outcome=outcome, say=say, steps=n, ms=round((time.perf_counter() - t0) * 1000))
            self.t.gesture(row)
            return row
        if not self.keyed():
            return end("refused", "Enable trading")
        body = dict({"coin": coin, "gesture": gesture, "quote": quote, "price": price, "gid": gid}, **(extra or {}))
        nxt = None
        while True:
            if deadline_s is not None and time.perf_counter() - t0 > deadline_s:
                return end("abandoned", "the page closed")    # the user gave up: the browser is gone
            if nxt is None:
                n += 1
                if n > MAX_STEPS:
                    return end("failed", "Not done")
                s, x = self.call("POST", "/api/orders/prepare", body, route=f"prepare:{gesture}")
                if s != 200:
                    if s in (409, 400, 401, 403, 404):
                        return end("refused", (x or {}).get("say"))
                    time.sleep(1.0)                      # unanswered (502, a restart): asked again, as a press would be
                    continue
                if x.get("done"):
                    return end("done", x.get("say") or "")
                if x.get("wait"):
                    time.sleep(min(x["wait"], 31_000) / 1000)
                    continue
                nxt = x
            if on_prepared:
                on_prepared(self, nxt)
            s, p = self.call("GET", f"/api/orders/prepared?id={nxt['id']}", origin="signer", cookie=False,
                             route="prepared")
            if s != 200:
                nxt = None                                # not given to sign: the next step asked of the server
                continue
            sig = self.sign_l1(p["action"], p["nonce"], p["expiresAfter"])
            s, r = self.call("POST", "/api/orders/relay", {"id": nxt["id"], "signature": sig}, route=f"relay:{gesture}")
            if s != 200:
                time.sleep(1.0)
                nxt = None
                continue
            if r.get("done"):
                return end("done", r.get("say") or "")
            if r.get("wait"):
                time.sleep(min(r["wait"], 31_000) / 1000)
                nxt = None
                continue
            if r.get("id"):
                n += 1
                if n > MAX_STEPS:
                    return end("failed", "Not done")
                nxt = r
                continue
            nxt = None
