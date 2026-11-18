"""AN ACCOUNT'S TRADING STATE, ONE FILE — trading plan §3.3, lot L1: the agent approved for it, as Hyperliquid read it
back after the approval, and the last nonce given to each agent key (`max(now, last + 1)`, kept across restarts: a nonce
is never given twice). Under the account's folder of the trading network (`account_files.account_root`), replaced
atomically under one lock of the process (the decisions service is one process of threads). Lot L2: the account's one
SEQUENCE under way (`orders.sequences`) — its market reserved, its step, the cloids of its orders, an outcome unread —
written before each step is signable, kept across restarts."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from openinterests.research.momentum_breakout import account_files

FILE = "trading.json"
#: THE GESTURES WHOSE END IS KEPT, the latest
ENDED = 32
_LOCK = threading.Lock()


class State:
    def __init__(self, root, account: str, network: str):
        self.path = account_files.account_root(root, account, network) / FILE

    def _load(self) -> dict:
        try:
            doc = json.loads(self.path.read_text())
        except FileNotFoundError:
            return {}
        if not isinstance(doc, dict):
            raise ValueError(f"{self.path}: not an object")            # unread is never empty: nothing written over it
        return doc

    def _save(self, doc: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(FILE + ".tmp")
        tmp.write_text(json.dumps(doc, sort_keys=True))
        os.replace(tmp, self.path)

    def agent(self) -> "dict | None":
        with _LOCK:
            return self._load().get("agent")

    def set_agent(self, record: "dict | None") -> None:
        with _LOCK:
            doc = self._load()
            doc["agent"] = record
            self._save(doc)

    def nonce(self, agent: str, now_ms: int) -> int:
        """The next nonce of `agent`'s key: now, or one past the last given — written before it is returned."""
        with _LOCK:
            doc = self._load()
            nonces = doc.setdefault("nonces", {})
            got = max(int(now_ms), int(nonces.get(agent, 0)) + 1)
            nonces[agent] = got
            self._save(doc)
            return got

    def sequence(self) -> "dict | None":
        with _LOCK:
            return self._load().get("sequence")

    def lone(self) -> int:
        """Until when (ms) a signed action outside any sequence — the first leverage — holds the account: 0, none."""
        with _LOCK:
            return int(self._load().get("lone") or 0)

    def hold_lone(self, until_ms: "int | None") -> bool:
        """A SIGNED ACTION OUTSIDE ANY SEQUENCE GIVEN TO SIGN (Codex adversarial re-pass on 9b65e7be): the account held
        until `until_ms` — or False, a sequence under way. None: released (its nonce spent at Hyperliquid)."""
        with _LOCK:
            doc = self._load()
            if until_ms is not None and doc.get("sequence"):
                return False
            doc["lone"] = until_ms
            self._save(doc)
            return True

    def begin(self, seq: dict, now_ms: "int | None" = None) -> bool:
        """THE ACCOUNT'S ONE SEQUENCE, BEGUN — or False, another under way (two tabs never reserve two entries), a signed
        action outside any sequence still alive at `now_ms` (`hold_lone`), or its gesture already ended (never begun
        again)."""
        with _LOCK:
            doc = self._load()
            if doc.get("sequence") or any(g == seq.get("gid") for g, _say in doc.get("ended") or ()):
                return False
            if now_ms is not None and now_ms <= int(doc.get("lone") or 0):
                return False
            doc["sequence"] = seq
            self._save(doc)
            return True

    def put(self, seq: "dict | None", *, was: dict, say=None, opened: "tuple | None" = None) -> bool:
        """The sequence `was`, EXACTLY as it was read, replaced by `seq` (None: ended) — False if anything of it changed
        since (Codex adversarial review of 4a3b40a6: a prepare read before a relay's « sent » never writes over it).
        `opened`, `(coin, record or None)`: what an entry opened, written IN THE SAME WRITE (Codex adversarial review of
        49148025: a limit's record is never missing once its sequence is released, nor lost by a crash between)."""
        with _LOCK:
            doc = self._load()
            if doc.get("sequence") != was:
                return False
            doc["sequence"] = seq
            if opened is not None:
                coin, record = opened
                kept = doc.setdefault("opened", {})
                if record is None:
                    kept.pop(coin, None)
                else:
                    kept[coin] = record
            if seq is None and (was or {}).get("gid"):
                #: EACH GESTURE'S END, THE LATEST FEW (Codex adversarial review of 112eec14: another gesture ending
                #: meanwhile never erases this one's) — A LIST, in their order of ending: the file's keys are sorted, a
                #: list's order is kept (security review of a25ba258)
                ended = [[g, s] for g, s in doc.get("ended") or () if g != was["gid"]]
                doc["ended"] = ended[-(ENDED - 1):] + [[was["gid"], say]]
            self._save(doc)
            return True

    def opened(self, coin: str) -> "dict | None":
        """WHAT AN ENTRY OPENED ON `coin`, kept while its position lives: its initial stop, its Target, its instant."""
        with _LOCK:
            return (self._load().get("opened") or {}).get(coin)

    def set_opened(self, coin: str, record: "dict | None") -> None:
        with _LOCK:
            doc = self._load()
            kept = doc.setdefault("opened", {})
            if record is None:
                kept.pop(coin, None)
            else:
                kept[coin] = record
            self._save(doc)

    def ended(self, gid: str) -> tuple:
        """`(ended, what was said)` of a gesture (`put`): its page, asking again after an answer lost, is told how it
        ended — never begins it again."""
        with _LOCK:
            got = dict(self._load().get("ended") or ())
        return gid in got, got.get(gid)
