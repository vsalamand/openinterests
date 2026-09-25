"""THE DEMONSTRATION IS ISOLATED BY CONSTRUCTION — and the preview writes nothing.

A demonstration replays a real past setup of the specialist through the
REAL approval loop (same bot, same registries) under the `demo` network,
key and id prefix, in its own journal. Proved here: its card and its thread
say DEMO; approved, it is IN PROGRESS from its setup close and ENDS on the
candles that followed; the product journal does not gain one byte; the real
order boundary refuses its fiche by name.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.machine.l4 import approved_order as AO
from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4 import service as S
from openinterests.research.paper.market import Market
from openinterests.research.paper.model import fmt_int, px, utc
from openinterests.research.paper.pilot import Pilot
from openinterests.specialists import preview, store
from openinterests.specialists import value_pullback as VP
from tests.l4_telegram_double import TelegramDouble
from tests.paper_scene import ADRESSE, CHAT, JETON, VINCENT
from tests.test_paper_isolation import Espion
from tests.test_specialist_pilot import DECISION, DEFAUTS, JOUR, H, Marche
from tests.test_specialist_store import DOSSIER

MAINTENANT = JOUR + 9 * H + 1800


class Banc:
    """The product pilot and the demonstration pilot on one approval
    service, one Telegram double, one market."""

    def __init__(self, tmp_path):
        self.t = MAINTENANT
        self.agents, self.approval = tmp_path / "agents", tmp_path / "approval"
        self.paper = tmp_path / "paper"
        self.approval.mkdir(parents=True)
        store.create(self.agents, agent_id="value-btc", name="Value pullback · BTC",
                     family="value-pullback", universe=["BTC"], params=DEFAUTS,
                     now=self.t)
        store.set_dossier(self.agents, "value-btc", 1, DOSSIER, now=self.t)
        store.activate(self.agents, "value-btc", 1, now=self.t)
        self.double = TelegramDouble(jeton=JETON, chat=CHAT)
        self.marche = Marche(lambda: self.t)
        self.service = S.Service({"jeton": JETON, "chat": CHAT,
                                  "approbateur": VINCENT,
                                  "repertoire": str(self.approval)},
                                 transport=self.double, now=lambda: utc(self.t))

        def pilote(dossier, demo):
            return Pilot(paper_dir=dossier, approval_dir=self.approval,
                         market=Market(post=self.marche.post, clock=lambda: self.t),
                         transport=self.double, jeton=JETON, chat=CHAT,
                         address=ADRESSE, clock=lambda: self.t,
                         agents_dir=self.agents, demo=demo)
        self.produit = pilote(self.paper, False)
        self.demo = pilote(self.paper / "demo", True)
        self._appui = 0

    def press(self, sig, geste):
        self._appui += 1
        appui = {"id": f"appui-{self._appui}", "from": {"id": VINCENT},
                 "message": {"message_id": sig["message_id"], "chat": {"id": CHAT}},
                 "data": f"{geste}:{sig['nonce']}"}
        return self.service.traiter({"update_id": self._appui, "callback_query": appui})


def test_the_preview_names_the_latest_setup_and_counts_the_silences():
    marche = Marche(lambda: MAINTENANT)
    lu = Market(post=marche.post, clock=lambda: MAINTENANT).candles(MAINTENANT, 72)
    rendu = preview.census(VP, *preview.from_market(lu), DEFAUTS, MAINTENANT)
    assert rendu["latest_setup"]["t"] == DECISION
    assert rendu["latest_setup"]["verdict"]["side"] == VP.LONG
    assert rendu["now"]["t"] == JOUR + 9 * H and rendu["now"]["verdict"]["status"] == "silent"
    assert rendu["setups"] == 1
    assert sum(rendu["silences"].values()) + rendu["setups"] == (
        rendu["window"][1] - rendu["window"][0]) // H + 1
    with pytest.raises(ValueError):
        preview.census(VP, *preview.from_market(lu), {**DEFAUTS, "min_rr": "3"}, MAINTENANT)


def test_a_demonstration_goes_through_the_real_loop_and_leaves_the_product_untouched(
        tmp_path):
    banc = Banc(tmp_path)
    banc.produit.run()
    journal = banc.paper / "paper.jsonl"
    avant = journal.read_bytes()

    store.request_demo(banc.paper, "value-btc", 1)
    banc.t += 60
    snap = banc.demo.run()
    assert not (banc.paper / "demo" / "request.json").exists()
    sig = snap["signals"][0]
    assert (sig["source"], sig["t_signal"], sig["fiche"]["network"]) == ("demo", DECISION, "demo")
    assert sig["intention_id"].startswith("demo-value-btc-1-")
    carte = banc.double.envoyes[sig["message_id"]]["text"]
    assert carte.startswith("<b>DEMO · TO APPROVE · #1</b>")

    banc.t += 60
    assert banc.press(sig, "a")["verdict"] == "confirmation_demandee"
    assert banc.press(sig, "c")["verdict"] == "approuvée"
    #: the product pilot sees the demonstration's decision and writes NOTHING
    banc.produit.run()
    assert journal.read_bytes() == avant

    banc.t += 60
    snap = banc.demo.run()
    sig = snap["signals"][0]
    rec, plan = sig["recorded"], sig["plan"]
    assert rec["start_ts"] == DECISION and rec["start_price"] == plan["close_ref"]
    assert (rec["status"], rec["exit_kind"], rec["exit"]) == (
        "closed", "take profit", str(px(plan["target"])))
    lignes = registry.read(banc.paper / "demo" / "paper.jsonl")["lines"]
    envoyes = {l["key"]: banc.double.envoyes.get(l["message_id"], {}).get("text", "")
               for l in lignes if l.get("event") == "sent" and l.get("ok")}
    assert envoyes["opened:1"].startswith("<b>DEMO · SCENARIO IN PROGRESS · #1")
    assert f"Entry   ≈ {fmt_int(rec['fill'])}" in envoyes["opened:1"]
    assert "Setup of " in envoyes["opened:1"]
    assert envoyes["closed:1"].startswith("<b>DEMO · SCENARIO ENDED · Take profit · #1")
    assert journal.read_bytes() == avant
    banc.service.fermer()


def test_the_real_order_boundary_refuses_a_demonstration_by_name(tmp_path):
    banc = Banc(tmp_path)
    store.request_demo(banc.paper, "value-btc", 1, t_signal=DECISION)
    sig = banc.demo.run()["signals"][0]
    banc.t += 60
    banc.press(sig, "a")
    banc.press(sig, "c")
    execution = tmp_path / "execution.jsonl"
    execution.touch()
    runner = AO.ApprovedOrderRunner(banc.approval / "intentions.jsonl",
                                    decisions_path=banc.approval / "decisions.jsonl",
                                    journal_path=execution, transport=Espion("demo"),
                                    now=lambda: utc(banc.t + 10))
    try:
        with pytest.raises(ExecutionRefusal, match="fiche demo"):
            runner.envoyer(sig["intention_id"], boundary=sig["n"])
    finally:
        runner.close()
        banc.service.fermer()
    assert not execution.read_text()
