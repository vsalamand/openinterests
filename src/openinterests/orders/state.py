"""AN ACCOUNT'S TRADING STATE, ONE FILE — trading plan §3.3, lot L1: the agent approved for it, as Hyperliquid read it
back after the approval, the approvals whose outcome is unknown (`asking`), and the last nonce given to each agent key (`max(now, last + 1)`, kept across restarts: a nonce
is never given twice). Under the account's folder of the trading network (`account_files.account_root`), replaced
atomically under one lock of the process (the decisions service is one process of threads). Lot L2: the account's one
SEQUENCE under way (`orders.sequences`) — its market reserved, its step, the cloids of its orders, an outcome unread —
written before each step is signable, kept across restarts."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from openinterests.account import files as account_files

FILE = "trading.json"
#: THE GESTURES WHOSE END IS KEPT, the latest
ENDED = 32
#: THE ENTRIES KEPT FOR THE JOURNAL (lot L8), the latest
JOURNALED = 64
_LOCK = threading.Lock()


class State:
    def __init__(self, root, account: str, network: str):
        self.account, self.path = account, account_files.account_root(root, account, network) / FILE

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

    def accepted_ms(self) -> int:
        """When Hyperliquid accepted the approval of the agent recorded (`set_agent`), or its list showed it (`landed`); 0, not known."""
        with _LOCK:
            return int(self._load().get("accepted_ms") or 0)

    def set_agent(self, record: "dict | None", *, accepted_ms: int = 0) -> None:
        with _LOCK:
            doc = self._load()
            doc["agent"], doc["accepted_ms"] = record, int(accepted_ms)
            #: THOSE ASKED BEFORE IT ARE OVER, approved one at a time (`relay._approving`). LIMIT: one of them, its answer
            #: lost, that Hyperliquid would apply after this one is not looked for — « Enable trading » again; kept, a list
            #: read late would undo this one
            doc.pop("asking", None)
            self._save(doc)

    def asking(self) -> list:
        """THE APPROVALS SENT TO HYPERLIQUID AND NOT KNOWN TO HAVE LANDED, oldest first: `{agent, off, at}` — written
        before each is sent, so that neither an answer lost nor a restart leaves the agent recorded one Hyperliquid has
        replaced (`relay._settled`)."""
        with _LOCK:
            return self._load().get("asking") or []

    def ask(self, entry: dict) -> None:
        with _LOCK:
            doc = self._load()
            doc["asking"] = (doc.get("asking") or []) + [entry]
            self._save(doc)

    def unask(self, agents) -> None:
        """Those of `agents` did not land: no longer asked after."""
        with _LOCK:
            doc = self._load()
            doc["asking"] = [w for w in doc.get("asking") or [] if w["agent"] not in agents]
            self._save(doc)

    def landed(self, agent: str, record: "dict | None", *, accepted_ms: int = 0) -> None:
        """`agent`'s approval read in Hyperliquid's list: `record` is the account's agent, it and those before it over —
        nothing when it is no longer asked after (another approval recorded since that list was read)."""
        with _LOCK:
            doc = self._load()
            asking = doc.get("asking") or []
            i = next((i for i, w in enumerate(asking) if w["agent"] == agent), None)
            if i is not None:
                doc["agent"], doc["asking"], doc["accepted_ms"] = record, asking[i + 1:], int(accepted_ms)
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

    @staticmethod
    def _held(doc: dict, now_ms: int) -> int:
        held = doc.get("lone")
        return max((int(u) for u in held.values() if int(u) >= now_ms), default=0) if isinstance(held, dict) else 0

    def lone(self, now_ms: int) -> int:
        """Until when (ms) the signed actions outside any sequence — the first leverage — still alive at `now_ms` hold the
        account: the latest of them; 0, none."""
        with _LOCK:
            return self._held(self._load(), now_ms)

    def hold_lone(self, ident: str, until_ms: int, *, now_ms: int) -> bool:
        """A SIGNED ACTION OUTSIDE ANY SEQUENCE GIVEN TO SIGN (Codex adversarial re-pass on 9b65e7be): the account held by
        it, under its own id, until `until_ms` — or False, a sequence under way. EACH ITS OWN HOLD (security review of
        b971b164): another given, relayed or shorter, never frees nor shortens it. Those past `now_ms` forgotten."""
        with _LOCK:
            doc = self._load()
            if doc.get("sequence"):
                return False
            held = doc.get("lone") if isinstance(doc.get("lone"), dict) else {}
            doc["lone"] = {k: u for k, u in held.items() if int(u) >= now_ms} | {ident: int(until_ms)}
            self._save(doc)
            return True

    def release_lone(self, ident: str) -> None:
        """Its nonce spent at Hyperliquid (accepted by our relay): its signature dead — its hold alone released."""
        with _LOCK:
            doc = self._load()
            if isinstance(doc.get("lone"), dict) and ident in doc["lone"]:
                del doc["lone"][ident]
                self._save(doc)

    def begin(self, seq: dict, now_ms: "int | None" = None) -> bool:
        """THE ACCOUNT'S ONE SEQUENCE, BEGUN — or False, another under way (two tabs never reserve two entries), a signed
        action outside any sequence still alive at `now_ms` (`hold_lone`), or its gesture already ended (never begun
        again)."""
        with _LOCK:
            doc = self._load()
            if doc.get("sequence") or any(g == seq.get("gid") for g, _say in doc.get("ended") or ()):
                return False
            if now_ms is not None and self._held(doc, now_ms):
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
                    #: AND JOURNALED IN THE SAME WRITE (lot L8): an entry closed before any pass of the journal is
                    #: never lost — with its entry order's cloid, what names its first fill
                    got, key = doc.setdefault("journal", {}), f"{coin}@{record['at']}"
                    cl = (was.get("cloids") or {}).get("entry") if was.get("kind") == "entry" else None
                    got[key] = {**got.get(key, {}), **record, "coin": coin, **({"cloid": cl} if cl else {})}
                    #: THE LATEST FEW ONLY: the journal takes them at each visit and each hour — before any read of
                    #: Hyperliquid, so an outage of Hyperliquid never stops it — and never writes this file
                    doc["journal"] = dict(sorted(got.items(), key=lambda kr: int(kr[1]["at"]))[-JOURNALED:])
            if seq is None and (was or {}).get("gid"):
                #: EACH GESTURE'S END, THE LATEST FEW (Codex adversarial review of 112eec14: another gesture ending
                #: meanwhile never erases this one's) — A LIST, in their order of ending: the file's keys are sorted, a
                #: list's order is kept (security review of a25ba258)
                ended = [[g, s] for g, s in doc.get("ended") or () if g != was["gid"]]
                doc["ended"] = ended[-(ENDED - 1):] + [[was["gid"], say]]
            self._save(doc)
            return True

    def mark_spent(self, seq_id, prep, nonce) -> "dict | None":
        """THE NONCE OF THE SEQUENCE'S STEP `prep` SPENT BY OUR NOOP (`relay.Trading._settle`), written on that step's
        own record — whatever else of the sequence changed since (another tab's noop offered meanwhile; Codex adversarial
        review of 5c43f22e) —, kept across restarts: the sequence as now written, or None when it is no longer THAT STEP
        SENT — the same preparation, still sent, signed with that nonce (Codex adversarial review of 7d501563: an `ok`
        arriving after the step was recovered at its expiry and its retry prepared decided the unsent retry)."""
        with _LOCK:
            doc = self._load()
            seq = doc.get("sequence")
            signed = (seq or {}).get("signed") or {}
            if (not seq or seq.get("id") != seq_id or not seq.get("sent") or seq.get("prep") != prep
                    or signed.get("prep") != prep or signed.get("nonce") != nonce):
                return None
            seq["signed"] = dict(signed, spent=True)
            self._save(doc)
            return seq

    def opened(self, coin: str) -> "dict | None":
        """WHAT AN ENTRY OPENED ON `coin`, kept while its position lives: its initial stop, its Target, its instant."""
        with _LOCK:
            return (self._load().get("opened") or {}).get(coin)

    def retire(self, coin: str, *, at, cloid) -> bool:
        """THE RECORD OF A TRADE PROVED CLOSED, RETIRED (lot L4; Fable's plan of 2026-11-20, B-1: the journal, once its own
        fills proved the trade `coin@at` flat): only that very record — its instant `at` AND its entry's `cloid` (Codex
        adversarial review of 44b8334c: two entries at one instant never confused); a newer one on the market never —,
        never while a sequence runs on the market. True when retired."""
        with _LOCK:
            doc = self._load()
            kept = doc.get("opened") or {}
            rec = kept.get(coin)
            #: NEVER A LIMIT'S, here where it is removed (Codex adversarial review of f8d53f17): its rest may still rest
            if (rec is None or rec.get("gtc") or not cloid or rec.get("cloid") != cloid
                    or int(rec.get("at", -1)) != int(at) or (doc.get("sequence") or {}).get("coin") == coin):
                return False
            kept.pop(coin)
            self._save(doc)
            return True

    def retire_as_read(self, coin: str, record: dict) -> bool:
        """THE RECORD OF A TRADE HYPERLIQUID NO LONGER HOLDS, RETIRED BY THE RELAY (lot L4; Fable's plan of 2026-11-20,
        B-2: at the next gesture on its market, its position read flat and none of its orders resting, read fresh) — a
        limit's too, which only such a read proves gone from the book. Only `record` itself, as the relay read it — a
        record written since, never —, never while a sequence runs on the market. True when retired."""
        with _LOCK:
            doc = self._load()
            kept = doc.get("opened") or {}
            if not record or kept.get(coin) != record or (doc.get("sequence") or {}).get("coin") == coin:
                return False
            kept.pop(coin)
            self._save(doc)
            return True

    def set_opened(self, coin: str, record: "dict | None") -> None:
        with _LOCK:
            doc = self._load()
            kept = doc.setdefault("opened", {})
            if record is None:
                kept.pop(coin, None)
            else:
                kept[coin] = record
            self._save(doc)

    def dexes(self) -> list:
        """THE BUILDERS' DEXES THIS ACCOUNT TRADES HERE NOW (lot H3): those of its sequence and of what its entries opened
        and keep — where the pause of its new entries reads its positions, no read naming every dex; a position anywhere
        else is found by its fills or its funding (`relay.Trading.unprotected`). Never its history: it only grows
        (Codex adversarial re-pass on 9608f53a)."""
        with _LOCK:
            doc = self._load()
        coins = set(doc.get("opened") or ()) | {(doc.get("sequence") or {}).get("coin")}
        return sorted({c.split(":")[0] for c in coins if isinstance(c, str) and ":" in c})

    def journaled(self) -> tuple:
        """`(entries, live)` for the journal (lot L8), read only: the latest entries recorded and each still opened now,
        `coin@at` → its record and coin; `live` the keys still opened — a position or an order kept."""
        with _LOCK:
            doc = self._load()
        opened = {f"{c}@{r['at']}": dict(r, coin=c) for c, r in (doc.get("opened") or {}).items()}
        got = dict(doc.get("journal") or {})
        return {k: {**got.get(k, {}), **opened.get(k, {})} for k in got.keys() | opened.keys()}, set(opened)

    def ended(self, gid: str) -> tuple:
        """`(ended, what was said)` of a gesture (`put`): its page, asking again after an answer lost, is told how it
        ended — never begins it again."""
        with _LOCK:
            got = dict(self._load().get("ended") or ())
        return gid in got, got.get(gid)
