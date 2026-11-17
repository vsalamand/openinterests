"""THE SERVER'S HALF OF SIGNED TRADING — trading plan, lot L1 (§3.1, §3.2); beta Mainnet mandate rev. 3 §5, §6.

The server holds no key and signs nothing. It PREPARES each action (`orders.actions`), under a one-time id of 128 bits
bound to the exact session that asked and to the account's agent, alive until the action's own `expiresAfter` (25 s
ahead, under the signer's 30 s); the signer fetches the action itself by that id, from its own origin, without cookie
(`PREPARED_PATH`): it is given only while THAT session is live. The page brings the signature back (`RELAY_PATH`) WITH
THAT SESSION'S COOKIE; the server checks it is the account's agent's, sends it to Hyperliquid and reads the outcome
back. Nonces are given here, per agent key (`state.State.nonce`). « Enable trading » is the main wallet's approval
(`account.agent`), checked and relayed the same way, read back in Hyperliquid's list of agents (« Disable trading »:
lot L6, with its Settings row).

Testnet only in this lot (`OI_TRADING=testnet`): Mainnet trading is not built — it is a decision of its own, with its
own GO (contract of capital R6); any other value refuses the service's start. L1 prepares one kind of action, the
leverage of a market as Hyperliquid holds it — re-sent unchanged, the first signed action of a new key."""
from __future__ import annotations

import json
import secrets
import threading
import time
import urllib.request

from openinterests.account import agent as A
from openinterests.account import sessions
from openinterests.research.machine.hl_transport import ENDPOINTS

from . import actions, state

ENV = "OI_TRADING"
AGENT_PATH, PREPARED_PATH = "/api/orders/agent", "/api/orders/prepared"
APPROVAL_PATH, APPROVE_PATH = "/api/orders/agent/approval", "/api/orders/agent/approve"
PREPARE_PATH, RELAY_PATH = "/api/orders/prepare", "/api/orders/relay"
GETS, POSTS = (AGENT_PATH, PREPARED_PATH), (APPROVAL_PATH, APPROVE_PATH, PREPARE_PATH, RELAY_PATH)
#: A PREPARED ACTION'S LIFE AND ITS `expiresAfter`: 25 s from its preparation — under the signer's 30 s, five seconds
#: left for a browser's clock behind ours
LIFE_MS = 25_000
#: AN APPROVAL WAITS FOR THE WALLET'S POP-UP: five minutes, as a sign-in (`siwe.NONCE_S`)
APPROVAL_MS = 300_000
REVOKE = {"testnet": "https://app.hyperliquid-testnet.xyz/API", "mainnet": "https://app.hyperliquid.xyz/API"}
_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141


def network(environ=None) -> "str | None":
    """`OI_TRADING`: unset, no trading (None); `testnet`; anything else — Mainnet included — refused."""
    import os
    got = (os.environ if environ is None else environ).get(ENV)
    if got and got != "testnet":
        raise ValueError(f"{ENV}={got!r}: testnet only — Mainnet trading is not built, it needs its own GO")
    return got or None


class Hyperliquid:
    """Hyperliquid's two doors, as JSON: `/info` read, `/exchange` the signed action relayed."""

    def __init__(self, net: str):
        self.base = ENDPOINTS[net]

    def _post(self, path: str, body: dict):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as answer:
            try:
                return json.load(answer)
            except ValueError as exc:                    # an answer unread is an outcome unknown, never a refusal
                raise OSError("unreadable answer") from exc

    def info(self, body: dict):
        return self._post("/info", body)

    def exchange(self, payload: dict):
        return self._post("/exchange", payload)


def _agent_signature(sig) -> dict:
    """{r, s, v} as the signer writes it, one canonical form only — else ValueError."""
    r, s, v = (sig or {}).get("r"), (sig or {}).get("s"), (sig or {}).get("v")
    if not (isinstance(r, str) and isinstance(s, str) and r.startswith("0x") and s.startswith("0x") and v in (27, 28)
            and 1 <= int(r, 16) < _N and 1 <= int(s, 16) <= _N // 2):
        raise ValueError("signature")
    return {"r": r, "s": s, "v": v}


class Trading:
    def __init__(self, root, *, net: str, signer: str, hl, clock=time.time):
        if net != "testnet":
            raise ValueError(f"{net!r}: testnet only")
        self.root, self.net, self.signer, self.hl, self.clock = root, net, signer, hl, clock
        self._preps, self._approvals, self._lock = {}, {}, threading.Lock()

    def _ms(self) -> int:
        return int(self.clock() * 1000)

    def _state(self, account: str) -> state.State:
        return state.State(self.root, account, self.net)

    def _keep(self, table: dict, record: dict) -> str:
        ident = secrets.token_hex(16)
        with self._lock:
            now = self._ms()
            for k in [k for k, v in table.items() if v["end"] <= now]:
                del table[k]
            table[ident] = record
        return ident

    def _take(self, table: dict, ident) -> "dict | None":
        with self._lock:
            return table.pop(ident, None) if isinstance(ident, str) else None

    #: THE TWO RECOVERIES, methods so that test code alone replaces them in its own process (as `siwe.SignIn._recover`)
    def _recover_typed(self, typed: dict, sig: dict) -> str:
        return A.recover(typed, sig)

    def _recover_l1(self, prep: dict, sig: dict) -> str:
        from eth_account import Account
        from eth_account.messages import encode_typed_data
        from hyperliquid.utils.signing import action_hash, construct_phantom_agent, l1_payload
        digest = action_hash(prep["action"], None, prep["nonce"], prep["end"])
        data = l1_payload(construct_phantom_agent(digest, self.net == "mainnet"))
        vrs = (sig["v"], int(sig["r"], 16), int(sig["s"], 16))
        return Account.recover_message(encode_typed_data(full_message=data), vrs=vrs).lower()

    def answer(self, method: str, path: str, query: dict, body: dict, headers, store) -> tuple:
        """(status, JSON body, extra headers) of one of the routes; `store` the sessions'."""
        if method == "GET" and path == PREPARED_PATH:
            return self._prepared((query.get("id") or [""])[0], headers, store)
        cookie = "; ".join(headers.get_all("Cookie") or ())
        tokens = sessions._cookie_values(cookie, sessions.COOKIE_NAME)
        key = sessions.digest(tokens[0]) if len(tokens) == 1 else None
        record = store.record(key) if key else None
        if record is None:
            return 401, {"say": "Not signed in."}, []
        account, own = record["address"], self._state(record["address"])
        try:
            if method == "GET":
                return 200, {"account": account, "signer": self.signer, "agent": own.agent(),
                             "until": A.valid_until(self._ms()), "revoke": REVOKE[self.net]}, []
            if path == APPROVAL_PATH:
                action, typed = A.approval(body.get("agent"), chain_id=record["chain_id"], network=self.net,
                                           now_ms=self._ms())
                ident = self._keep(self._approvals, {"key": key, "action": action, "typed": typed,
                                                     "end": self._ms() + APPROVAL_MS})
                return 200, {"id": ident, "typed": typed}, []
            if path == APPROVE_PATH:
                return self._approve(self._take(self._approvals, body.get("id")), key, account, body, own)
            if path == PREPARE_PATH:
                return self._prepare(key, account, body.get("coin"), own)
            return self._relay(self._take(self._preps, body.get("id")), key, account, body, own)
        except ValueError:
            return 400, {"say": "Refused."}, []
        except (OSError, KeyError, TypeError):           # Hyperliquid unread or unanswered: nothing said done
            return 502, {"say": "Unavailable.", "unknown": path == RELAY_PATH}, []

    def _approve(self, a, key, account, body, own) -> tuple:
        if a is None or a["key"] != key or a["end"] <= self._ms():
            return 409, {"say": "Refused."}, []
        sig = A.split(body.get("signature"))
        if self._recover_typed(a["typed"], sig) != account:
            return 401, {"say": "Not signed by this account."}, []
        agent = a["action"]["agentAddress"]
        try:
            sent = self.hl.exchange({"action": a["action"], "nonce": a["action"]["nonce"], "signature": sig,
                                     "vaultAddress": None, "expiresAfter": None})
        except OSError:
            sent = None                                  # its answer lost: the listing says (Codex review of ae9a7ecd)
        if sent is not None and (not isinstance(sent, dict) or sent.get("status") != "ok"):
            return 409, {"say": "Refused by Hyperliquid."}, []
        #: ACCEPTED BY HYPERLIQUID, THE AGENT IS APPROVED (Codex adversarial review of 7c67962d): its listing read back
        #: gives its end; unread or not yet listed, the end asked — an approval accepted is never said « not enabled ».
        #: Its answer lost: approved if listed, else unknown — Enable trading again replaces it under the same name
        try:
            read = A.read_back(self.hl.info({"type": "extraAgents", "user": account}), agent)
        except (OSError, KeyError, TypeError):
            read = None
        if read is None and sent is None:
            return 502, {"say": "Unavailable.", "unknown": True}, []
        read = read or {"address": agent, "valid_until": A.valid_until(a["action"]["nonce"])}
        own.set_agent(read)
        return 200, {"agent": read}, []

    def _leverage(self, account: str, coin: str) -> "tuple[int, int, bool]":
        """(the market's index, its leverage, cross) as Hyperliquid holds them for the account."""
        universe = self.hl.info({"type": "meta"})["universe"]
        asset = next(i for i, m in enumerate(universe) if m.get("name") == coin)
        held = self.hl.info({"type": "activeAssetData", "user": account, "coin": coin})["leverage"]
        return asset, int(held["value"]), held["type"] == "cross"

    def _prepare(self, key, account, coin, own) -> tuple:
        mine = own.agent()
        if not mine or mine["valid_until"] <= self._ms():
            return 409, {"say": "Enable trading."}, []
        if not isinstance(coin, str) or not coin:
            raise ValueError("coin")
        try:
            asset, leverage, cross = self._leverage(account, coin)
        except StopIteration:
            return 404, {"say": "Not traded."}, []
        now = self._ms()
        made = actions.update_leverage(asset, leverage, cross=cross, expires_after=now + LIFE_MS)
        ident = self._keep(self._preps, {"key": key, "account": account, "agent": mine["address"], "coin": coin,
                                         "action": made.action, "nonce": own.nonce(mine["address"], now),
                                         "end": made.expires_after})
        return 200, {"id": ident, "shown": ["updateLeverage", asset, leverage, cross]}, []

    def _prepared(self, ident, headers, store) -> tuple:
        """THE ACTION, TO THE SIGNER ONLY (its `Origin`), while the session that asked for it is live."""
        if headers.get_all("Origin") != [self.signer]:
            return 403, {"say": "Refused."}, []
        cors = [("Access-Control-Allow-Origin", self.signer), ("Vary", "Origin")]
        with self._lock:
            p = self._preps.get(ident)
        live = p is not None and p["end"] > self._ms() and (store.record(p["key"]) or {}).get("address") == p["account"]
        if not live:
            return 404, {"say": "Not prepared."}, cors
        return 200, {"account": p["account"], "agent": p["agent"], "action": p["action"], "nonce": p["nonce"],
                     "expiresAfter": p["end"], "isMainnet": self.net == "mainnet"}, cors

    def _relay(self, p, key, account, body, own) -> tuple:
        """ONE USE, THIS SESSION'S COOKIE, THE ACCOUNT'S AGENT'S SIGNATURE — then Hyperliquid, then the outcome read."""
        if p is None or p["key"] != key or p["account"] != account or p["end"] <= self._ms():
            return 409, {"say": "Refused."}, []
        mine = own.agent()
        sig = _agent_signature(body.get("signature"))
        if not mine or mine["address"] != p["agent"] or self._recover_l1(p, sig) != p["agent"]:
            return 401, {"say": "Enable trading."}, []
        #: THE LEVERAGE STILL THE ONE PREPARED (Codex adversarial review of 567ebbce): one changed meanwhile — another tab,
        #: Hyperliquid's app — is never reverted by us; the race left is the instant between this read and Hyperliquid's
        held = (p["action"]["leverage"], p["action"]["isCross"])
        if self._leverage(account, p["coin"])[1:] != held:
            return 409, {"say": "Changed."}, []
        sent = self.hl.exchange({"action": p["action"], "nonce": p["nonce"], "signature": sig, "vaultAddress": None,
                                 "expiresAfter": p["end"]})
        if not isinstance(sent, dict) or sent.get("status") != "ok":
            return 409, {"say": "Refused by Hyperliquid."}, []
        if self._leverage(account, p["coin"])[1:] != held:
            return 502, {"say": "Unavailable.", "unknown": True}, []
        return 200, {"ok": True}, []
