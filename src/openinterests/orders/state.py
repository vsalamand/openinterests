"""AN ACCOUNT'S TRADING STATE, ONE FILE — trading plan §3.3, lot L1: the agent approved for it, as Hyperliquid read it
back after the approval, and the last nonce given to each agent key (`max(now, last + 1)`, kept across restarts: a nonce
is never given twice). Under the account's folder of the trading network (`account_files.account_root`), replaced
atomically under one lock of the process (the decisions service is one process of threads). L2 adds the reservations,
the actions in flight and the sequences here."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from openinterests.research.momentum_breakout import account_files

FILE = "trading.json"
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
