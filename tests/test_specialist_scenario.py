"""THE DEMONSTRATION OF THE CHOSEN VERSION (mandate MVP 2 T2, Result 3, §5).

Range Reclaim v2 (`min_ratio` 2) on the fixed scenario of 18 Jun 2026, 4h
candle closing 08:00 UTC: the card carries v2 and its plan (target/risk
2.05), goes through the REAL approval service (two presses, 15 min to
approve, 60 s to confirm), is recorded before it is shown, then reads
SCENARIO IN PROGRESS and SCENARIO ENDED · Stop at the plan's stop: exit
63 498.84 against a stop of 63 562.40, -$11.28 with fees. The market the
demonstration pilot is given is HOSTILE — an absurd price, today's fees at
an absurd rate, an extreme funding — and never intervenes. No product
journal line.
"""
from __future__ import annotations

import pytest

from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4 import service as S
from openinterests.research.paper import derive as dv
from openinterests.research.paper.market import Market
from openinterests.research.paper.model import utc
from openinterests.research.paper.pilot import Pilot
from openinterests.specialists import range_reclaim as RR
from openinterests.specialists import scenario, store
from openinterests.specialists.admin import Admin
from tests.l4_telegram_double import TelegramDouble
from tests.paper_scene import ADRESSE, CHAT, JETON, VINCENT
from tests.test_specialist_pilot import Marche as MarcheProduit

MAINTENANT = 1_790_300_000
DEFAUTS = {p.name: p.default for p in RR.PARAMS}
SCEN = scenario.load(RR.SCENARIO, network="demo")


class Hostile:
    """What the market says TODAY: nothing of it may reach the demonstration."""

    def __init__(self):
        self.appels = []

    def post(self, corps):
        self.appels.append(corps["type"])
        if corps["type"] == "allMids":
            return {"BTC": "1"}
        if corps["type"] == "userFees":
            return {"userCrossRate": "0.009"}
        if corps["type"] == "fundingHistory":
            return [{"coin": "BTC", "fundingRate": "0.5", "premium": "0", "time": h * 1000}
                    for h in range(SCEN["signal_ts"], SCEN["signal_ts"] + 60 * 3600, 3600)]
        if corps["type"] == "candleSnapshot":
            return []
        raise AssertionError(corps)


class Banc:
    def __init__(self, tmp_path):
        self.t = MAINTENANT
        self.agents, self.approval, self.paper = (tmp_path / "agents", tmp_path / "approval",
                                                  tmp_path / "paper")
        self.approval.mkdir(parents=True)
        store.create(self.agents, agent_id="range-btc", name="Range Reclaim · BTC",
                     family=RR.FAMILY, universe=["BTC"], params=DEFAUTS, now=1)
        store.save(self.agents, "range-btc", universe=["BTC"],
                   params={**DEFAUTS, "min_ratio": "2"}, now=2)
        self.double = TelegramDouble(jeton=JETON, chat=CHAT)
        self.hostile = Hostile()
        self.service = S.Service({"jeton": JETON, "chat": CHAT, "approbateur": VINCENT,
                                  "repertoire": str(self.approval)},
                                 transport=self.double, now=lambda: utc(self.t))
        produit = MarcheProduit(lambda: self.t)
        self.produit = Pilot(paper_dir=self.paper, approval_dir=self.approval,
                             market=Market(post=produit.post, clock=lambda: self.t),
                             transport=self.double, jeton=JETON, chat=CHAT, address=ADRESSE,
                             clock=lambda: self.t, agents_dir=self.agents)
        self.demo = Pilot(paper_dir=self.paper / "demo", approval_dir=self.approval,
                          market=Market(post=self.hostile.post, clock=lambda: self.t),
                          transport=self.double, jeton=JETON, chat=CHAT, address=ADRESSE,
                          clock=lambda: self.t, agents_dir=self.agents, demo=True)
        self._n = 0

    def press(self, sig, geste):
        self._n += 1
        return self.service.traiter({"update_id": self._n, "callback_query": {
            "id": f"a{self._n}", "from": {"id": VINCENT}, "data": f"{geste}:{sig['nonce']}",
            "message": {"message_id": sig["message_id"], "chat": {"id": CHAT}}}})

    def lignes(self):
        return registry.read(self.paper / "demo" / "paper.jsonl")["lines"]


def test_the_admin_shows_the_v2_card_before_sending_and_refuses_what_cannot_run(tmp_path):
    banc = Banc(tmp_path)
    admin = Admin(agents_dir=banc.agents, paper_dir=banc.paper, market=None,
                  clock=lambda: MAINTENANT)
    page = admin.demo_block("range-btc", RR, store.followed_version(
        banc.agents, "range-btc", 2, status="draft"), store.load(banc.agents, "range-btc", 2))
    assert "The card that will be sent:" in page and "Range Reclaim · BTC · v2" in page
    assert "Ratio     2.05" in page and "Setup of 2026-06-18" in page and "Send to Telegram" in page
    store.save(banc.agents, "range-btc", universe=["BTC"], params={**DEFAUTS, "min_ratio": "3"}, now=3)
    muette = admin.demo_block("range-btc", RR, {}, store.load(banc.agents, "range-btc", 3))
    assert "Cannot run: this version is silent at the scenario&#x27;s hour" in muette
    store.save(banc.agents, "range-btc", universe=["BTC"],
               params={**DEFAUTS, "min_ratio": "2", "max_hours": "96"}, now=4)
    longue = admin.demo_block("range-btc", RR, {}, store.load(banc.agents, "range-btc", 4))
    assert "goes past the end of the scenario&#x27;s data" in longue
    #: the request itself is refused too, and nothing is dropped
    statut, _page = admin.post("/agent/range-btc/demo", {"v": ["3"]}, {"t": [admin.token]})
    assert statut == 400 and not (banc.paper / "demo" / "request.json").exists()


def test_the_demonstration_runs_end_to_end_while_the_market_is_hostile(tmp_path):
    banc = Banc(tmp_path)
    banc.produit.run()
    journal = banc.paper / "paper.jsonl"
    avant = journal.read_bytes()

    store.request_demo(banc.paper, "range-btc", 2, scenario=RR.SCENARIO)
    sig = banc.demo.run()["signals"][0]
    carte = banc.double.envoyes[sig["message_id"]]["text"]
    assert carte.startswith("<b>DEMO · TO APPROVE · #1</b>")
    assert "Range Reclaim · BTC · v2" in carte and "Ratio     2.05" in carte
    assert "Setup of 2026-06-18" in carte
    assert (sig["t_signal"], sig["close_ref"]) == (SCEN["signal_ts"], "64476.00000000")

    banc.t += 120
    assert banc.press(sig, "a")["verdict"] == "confirmation_demandee"
    assert banc.press(sig, "c")["verdict"] == "approuvée"
    banc.produit.run()
    assert journal.read_bytes() == avant, "the product journal gained a line"

    banc.t += 60
    snap = banc.demo.run()
    sig = snap["signals"][0]
    rec, plan = sig["recorded"], sig["plan"]
    assert (rec["fill"], rec["stop"], rec["target"]) == ("64501.79", "63562.40", "66429.00")
    assert (rec["exit_kind"], rec["exit"], rec["net"]) == ("stop", "63498.84", "-11.2842")
    assert rec["target_r"] == "2.05"
    #: the fees are the scenario's declared rate for ITS day, never today's
    assert rec["fee_entry"]["rate"] == "0.00045" and rec["fee_entry"]["address"] == "declared"
    #: the plan confirmed is recorded BEFORE any message shows it
    lignes = banc.lignes()
    decide = next(i for i, l in enumerate(lignes) if l.get("event") == "decided")
    montre = next(i for i, l in enumerate(lignes) if l.get("event") == "sent"
                  and l.get("key") == "opened:1")
    assert decide < montre
    envoyes = {l["key"]: banc.double.envoyes.get(l["message_id"], {}).get("text", "")
               for l in lignes if l.get("event") == "sent" and l.get("ok")}
    assert envoyes["opened:1"].startswith("<b>DEMO · SCENARIO IN PROGRESS · #1")
    assert "Stop      63 562   ≈ −$" in envoyes["opened:1"]
    fin = envoyes["closed:1"]
    assert fin.startswith("<b>DEMO · SCENARIO ENDED · Stop · #1")
    assert "Result: −$11.28" in fin and "Stop at 63 499" in fin
    #: no line of the demonstration came from the market it was given
    sources = {l.get("source") for l in lignes if "source" in l}
    assert all(str(s).startswith(("scenario ", "declared")) for s in sources), sources
    assert not {"allMids", "userFees", "fundingHistory", "candleSnapshot"} & set(banc.hostile.appels)
    assert journal.read_bytes() == avant
    banc.service.fermer()


def test_an_unanswered_card_expires_and_a_late_confirmation_decides_nothing(tmp_path):
    banc = Banc(tmp_path)
    store.request_demo(banc.paper, "range-btc", 2, scenario=RR.SCENARIO)
    sig = banc.demo.run()["signals"][0]
    banc.t += 30
    assert banc.press(sig, "a")["verdict"] == "confirmation_demandee"
    banc.t += 61
    banc.press(sig, "c")
    assert not (banc.approval / "decisions.jsonl").exists() or b"approuv" not in (
        banc.approval / "decisions.jsonl").read_bytes()
    banc.t = MAINTENANT + 16 * 60
    snap = banc.demo.run()
    assert snap["signals"][0]["decision"] == "expired"
    carte = banc.double.envoyes[sig["message_id"]]
    assert carte["text"].startswith("<b>DEMO · EXPIRED · #1") and carte["reply_markup"] is None
    banc.service.fermer()


def test_a_named_scenario_is_refused_outside_the_demonstration(tmp_path):
    with pytest.raises(scenario.ScenarioRefused, match="demonstration network only"):
        scenario.load(RR.SCENARIO, network="paper")
    st = dv.State()
    st.driver = {"kind": "agent", "strategy": "range-btc", "status": "active",
                 "family": RR.FAMILY, "params": DEFAUTS}
    dv.apply(st, {"event": "demo", "t_signal": SCEN["signal_ts"], "t": MAINTENANT,
                  "scenario": RR.SCENARIO})
    assert st.signals == [] and st.scenario is None
    assert "refused · a named scenario outside the demonstration" in st.events[-1]["text"]


def test_a_trade_across_utc_days_is_priced_with_each_days_declared_rate():
    """The engine prices each execution with a read of its own UTC day: a
    scenario spanning two days carries one declared rate per day."""
    from openinterests.research.paper import engine
    jour = SCEN["signal_ts"] - SCEN["signal_ts"] % 86400
    frais = [{"rate": "0.0004", "address": "declared", "t_read": jour, "source": "declared"},
             {"rate": "0.0006", "address": "declared", "t_read": jour + 86400, "source": "declared"},
             {"rate": "0.009", "address": "0xtoday", "t_read": MAINTENANT, "source": "userFees"}]
    assert engine.fee_for(frais, jour + 3600)["rate"] == "0.0004"
    assert engine.fee_for(frais, jour + 86400 + 3600)["rate"] == "0.0006"
    assert engine.fee_for(frais, jour + 3 * 86400) is None


def test_a_preview_card_has_no_number_and_the_demo_card_its_real_one(tmp_path):
    """The known « #0 »: a preview was sent nowhere and has no number; the
    card a demonstration will send carries the number it will really get."""
    banc = Banc(tmp_path)
    admin = Admin(agents_dir=banc.agents, paper_dir=banc.paper, market=None,
                  clock=lambda: MAINTENANT)
    ident = store.followed_version(banc.agents, "range-btc", 2, status="draft")
    v2 = store.load(banc.agents, "range-btc", 2)
    verdict = scenario.play(RR, v2["params"], SCEN)
    apercu = admin.card_preview(ident, verdict, MAINTENANT)
    assert "#0" not in apercu and "<b>TO APPROVE</b>" in apercu
    assert "<b>DEMO · TO APPROVE · #1</b>" in admin.demo_block("range-btc", RR, ident, v2)
    store.request_demo(banc.paper, "range-btc", 2, scenario=RR.SCENARIO)
    banc.demo.run()
    assert "<b>DEMO · TO APPROVE · #2</b>" in admin.demo_block("range-btc", RR, ident, v2)
    banc.service.fermer()
