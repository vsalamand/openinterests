"""THE PAPER SCENE — the real pilot, the real approval service, strict doubles.

A synthetic BTC hour series served in the exact shape of the public API (the
`Market` parser runs on it), the strict Telegram double shared by the pilot
and the approval service (so every edited message is one the double really
sent), and a clock the scene moves. Vincent's presses go through the real
`Service.traiter`: the approval service is the only writer of the decisions
and of the reasons, the pilot never takes their lock.
"""
from __future__ import annotations

import json
from pathlib import Path

from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4 import service as S
from openinterests.research.paper.market import Market
from openinterests.research.paper.model import HOUR_S, utc
from openinterests.research.paper.pilot import Pilot
from tests.l4_telegram_double import TelegramDouble

H = HOUR_S
T0 = 1_789_000_000 - 1_789_000_000 % H
JETON, CHAT, VINCENT = "jeton-de-scene", 424242, 424242
ADRESSE = "0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7"
FEES_REELS = json.loads((Path(__file__).resolve().parent / "fixtures/paper/"
                         "hl-public-reads.json").read_text())["userFees"]["answer"]


def closes_exit_rule(n=300):
    """Flat, a step up at 210 (LONG at the tick closing it), then a slow
    drift down: SHORT cross at 229, the long's stop never touched."""
    return [100000 if k < 210 else 100600 if k < 216 else 100600 - 60 * (k - 215)
            for k in range(n)]


def closes_crash(n=300):
    """The same LONG at 210, then a crash at 213 that touches the stop."""
    return [100000 if k < 210 else 100600 if k < 213 else 97000
            for k in range(n)]


def closes_target(n=300):
    """The same LONG at 210, then a climb past +4 %: the take profit of
    `driver-ema-v2` is reached before any opposite cross."""
    return [100000 if k < 210 else 100600 if k < 212 else
            min(100600 + 900 * (k - 211), 106000) for k in range(n)]


def closes_flip(n=300):
    """LONG at 210, then an immediate crash at 211: SHORT at the very next
    decision, before any decision on the long."""
    return [100000 if k < 210 else 100600 if k < 211 else 97000
            for k in range(n)]


def tick_of(k):
    """The decision instant of the candle of index k (its close)."""
    return T0 + (k + 1) * H


class Marche:
    """`post` answering the four public requests from the series."""

    def __init__(self, closes, clock):
        self.closes, self.clock = closes, clock
        self.hidden = set()
        self.fees_answer = dict(FEES_REELS)

    def _bougie(self, k):
        o = self.closes[k - 1] if k else self.closes[0]
        c = self.closes[k]
        t = T0 + k * H
        return {"t": t * 1000, "T": (t + H) * 1000 - 1, "s": "BTC", "i": "1h",
                "o": str(o), "c": str(c), "h": str(max(o, c) + 30),
                "l": str(min(o, c) - 30), "v": "10.5", "n": 100}

    def post(self, corps):
        now = self.clock()
        if corps["type"] == "candleSnapshot":
            fin = corps["req"]["endTime"] // 1000
            return [self._bougie(k) for k in range(len(self.closes))
                    if T0 + k * H <= fin and k not in self.hidden]
        if corps["type"] == "fundingHistory":
            debut = corps["startTime"] // 1000
            return [{"coin": "BTC", "fundingRate": "0.00001", "premium": "0.0",
                     "time": h * 1000 + 53}
                    for h in range(debut - debut % H + H, now + 1, H) if h >= T0]
        if corps["type"] == "allMids":
            k = (now - T0) // H
            return {"BTC": str(self.closes[k - 1] + 40), "ETH": "4000.0"}
        if corps["type"] == "userFees":
            assert corps["user"] == ADRESSE
            return self.fees_answer
        raise AssertionError(f"undeclared request {corps!r}")


class Scene:
    def __init__(self, tmp_path, closes, *, start_k=210):
        self.t = tick_of(start_k) + 70
        self.approval = tmp_path / "approval"
        self.paper = tmp_path / "paper"
        self.approval.mkdir(parents=True)
        self.double = TelegramDouble(jeton=JETON, chat=CHAT)
        self.marche = Marche(closes, lambda: self.t)
        self.service = S.Service({"jeton": JETON, "chat": CHAT,
                                  "approbateur": VINCENT,
                                  "repertoire": str(self.approval)},
                                 transport=self.double, now=lambda: utc(self.t))
        self.pilot = Pilot(paper_dir=self.paper, approval_dir=self.approval,
                           market=Market(post=self.marche.post, clock=lambda: self.t),
                           transport=self.double, jeton=JETON, chat=CHAT,
                           address=ADRESSE, clock=lambda: self.t)
        self._appui = 0

    def run(self, **kw):
        self.snap = self.pilot.run(**kw)
        return self.snap

    def at(self, t, **kw):
        self.t = t
        return self.run(**kw)

    def sig(self, n):
        return self.snap["signals"][n - 1]

    def press(self, n, geste, *, data=None, message_id=None):
        sig = self.sig(n)
        self._appui += 1
        appui = {"id": f"appui-{self._appui}", "from": {"id": VINCENT},
                 "message": {"message_id": message_id or sig["message_id"],
                             "chat": {"id": CHAT}},
                 "data": data or f"{geste}:{sig['nonce']}"}
        return self.service.traiter({"update_id": self._appui,
                                     "callback_query": appui})

    def lines(self, nom):
        return registry.read(self.approval / nom)["lines"]

    def sent_texts(self):
        return [m["text"] for m in self.double.envoyes.values()]

    def message(self, fragment):
        return [m for m in self.double.envoyes.values() if fragment in m["text"]]

    def sent(self, key):
        """The messages the pilot sent under this key — a semantic handle,
        so a test of a journey does not depend on a word of the design.
        A key ending in `:` takes every message of that kind (`paused:`,
        whose keys carry the instant of the pause).
        """
        lignes = registry.read(self.paper / "paper.jsonl")["lines"]
        return [self.double.envoyes[l["message_id"]] for l in lignes
                if l.get("event") == "sent" and l.get("ok")
                and str(l.get("key", "")).startswith(key)
                and l.get("message_id") in self.double.envoyes]

    def close(self):
        self.service.fermer()
