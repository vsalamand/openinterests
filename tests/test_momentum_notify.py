"""Momentum Breakout plans in the existing Telegram approval flow — step 4.

Written before the notifier. The scene is the real flow: the notifier
proposes through the production emitter into a real `intentions.jsonl`,
Vincent's presses go through the real approval service (`Service.traiter`,
the 60-second confirmation included), on the strict Telegram double; the
plan fiches live in a real store. The plan is the review's Coin A
(`tests/fixtures/momentum/plan_example.json`): entry 2026-10-02 00:00:31
UTC, the signal expiring 2026-10-04 00:00:00 UTC.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4 import rendering as REND
from openinterests.research.machine.l4 import service as S
from openinterests.research.machine.l4.lifecycle import VIVANTE, fin_locale
from openinterests.research.momentum_breakout import intention as l4
from openinterests.research.momentum_breakout import notify
from openinterests.research.momentum_breakout import record as rec
from openinterests.research.momentum_breakout import telegram as tg
from openinterests.research.paper import telegram_text as papier
from openinterests.research.paper.model import utc
from tests.l4_telegram_double import TelegramDouble

EXAMPLE = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                      "plan_example.json").read_text())
ENTRY_S = rec.ms(EXAMPLE["entry"]["at"]) // 1000
EXPIRES_S = rec.ms(EXAMPLE["signal_expires_at"]) // 1000
JETON, CHAT = "jeton-momentum", 424242
FORBIDDEN = re.compile(r"target|\bTP\d?\b|R:R|ratio|distance|take profit", re.I)


def plan(followed=True, **over):
    f = copy.deepcopy(EXAMPLE)
    if followed:
        f["follow"] = dict(f["follow"], observations=3, median_interval_s="1.0",
                           max_interval_s="1.5")
    f.update(over)
    return f


class Scene:
    def __init__(self, tmp_path, *plans, url=None):
        self.t = ENTRY_S + 20
        self.root = tmp_path / "momentum"
        self.approval = tmp_path / "approval"
        self.approval.mkdir(parents=True)
        self.double = TelegramDouble(jeton=JETON, chat=CHAT)
        self.store = rec.Store(self.root)
        for p in plans:
            self.store.save(p)
        self.service = S.Service({"jeton": JETON, "chat": CHAT, "approbateur": CHAT,
                                  "repertoire": str(self.approval)},
                                 transport=self.double, now=lambda: utc(self.t))
        self.url = url
        self._appui = 0

    def notifier(self):
        return notify.Notifier(root=self.root, approval_dir=self.approval,
                               transport=self.double, jeton=JETON, chat=CHAT,
                               clock=lambda: self.t, dashboard_url=self.url)

    def run(self):
        return self.notifier().run()

    def fiche(self, plan_id=EXAMPLE["plan_id"]):
        return self.store.load(plan_id)

    def lines(self, name):
        return registry.read(self.approval / name)["lines"]

    def proposal(self, plan_id=EXAMPLE["plan_id"]):
        ident = self.fiche(plan_id)["approval"]["intention_id"]
        return next(l for l in self.lines("intentions.jsonl")
                    if l.get("event") == "proposée" and l["intention_id"] == ident)

    def press(self, geste, plan_id=EXAMPLE["plan_id"]):
        p = self.proposal(plan_id)
        self._appui += 1
        appui = {"id": f"appui-{self._appui}", "from": {"id": CHAT},
                 "message": {"message_id": p["message_id"], "chat": {"id": CHAT}},
                 "data": f"{geste}:{p['nonce']}"}
        return self.service.traiter({"update_id": self._appui, "callback_query": appui})

    def texts(self):
        return [m["text"] for m in self.double.envoyes.values()]


# -- the proposal and its three screens, rendered by the production renderer ------

def proposee(n=7):
    return {**l4.fiche_for(plan(), n, ENTRY_S + 20), "strategy_id": tg.STRATEGY_ID}


def test_the_l4_fiche_is_sealed_whole_and_carries_the_plan():
    p = l4.fiche_for(plan(), 7, ENTRY_S + 20)
    assert p["intention_id"].startswith("paper-momentum-breakout-swing-7-")
    assert p["cloid"] == l4.cloid_for("COINA", 7) and p["network"] == "paper"
    assert p["not_after"] == "2026-10-04T00:00:00Z"
    assert l4.plan_id_of(p) == EXAMPLE["plan_id"]


def test_the_view_read_from_the_proposal_is_the_plans():
    v, w = tg.view(proposee()), tg.view_from_fiche(plan())
    assert {k: v[k] for k in w} == w


def test_the_card_is_the_momentum_card_on_its_instrument():
    card = REND.texte_initial(proposee())
    assert card.startswith("<b>TO APPROVE · #7</b>\nCOINA-PERP · LONG · Momentum Breakout")
    assert "Risk at stop   0.75 % · 1R $75" in card
    assert "before fees and gaps" in card and "+2R            4.140" in card
    assert "Approve before Sun 4 Oct, 02:00 Paris, when the signal expires." in card
    assert "BTC-PERP" not in card and not FORBIDDEN.search(card)


def test_the_confirmation_keeps_the_production_shape():
    text = REND.texte_confirmation(proposee(), confirmer_avant=ENTRY_S + 80)
    assert text.startswith("<b>TO CONFIRM · #7</b>\nCOINA-PERP · LONG\n\n• Loss at stop: ")
    assert "before fees, funding and gaps" in text and "No decision is recorded for #7 yet." in text
    assert "BTC" not in text and not FORBIDDEN.search(text)


def test_the_final_screens_name_the_instrument_never_btc():
    p = proposee()
    ok = {"event": "approuvée", "intention_id": p["intention_id"], "sha": "x"}
    no = {"event": "refusée", "intention_id": p["intention_id"], "sha": "x"}
    pub = {"event": "publiée"}
    approved = REND.texte_final(p, ok, pub, instant=utc(ENTRY_S + 90))
    assert approved.startswith("<b>APPROVED · #7") and "COINA-PERP · LONG" in approved
    assert "declare your execution in the Journal" in approved
    rejected = REND.texte_final(p, no, pub)
    assert "NOT TAKEN · #7" in rejected and "Rejected. No position opened." in rejected
    assert "BTC" not in approved + rejected


# -- propose: only a plan the follow took, the announcement once -----------------

def test_a_plan_the_follow_has_not_taken_is_not_sent(tmp_path):
    scene = Scene(tmp_path, plan(followed=False))
    out = scene.run()
    assert out["proposed"] == [] and scene.texts() == []
    assert scene.fiche()["approval"] is None


def test_not_taken_within_sixty_seconds_it_is_never_sent(tmp_path):
    scene = Scene(tmp_path, plan(followed=False))
    scene.t = ENTRY_S + 61
    scene.run()
    f = scene.fiche()
    assert f["decision"]["choice"] == "expired" and f["approval"] is None
    assert f["events"][-1]["kind"] == "not_sent"
    assert "reference follow did not take it" in f["events"][-1]["detail"]
    assert scene.texts() == []


def test_a_followed_plan_is_announced_then_proposed_once(tmp_path):
    scene = Scene(tmp_path, plan())
    out = scene.run()
    assert out["proposed"] == [EXAMPLE["plan_id"]]
    texts = scene.texts()
    assert len(texts) == 2
    assert texts[0].startswith("<b>Momentum Breakout · ") and "1 new plan: COINA" in texts[0]
    assert texts[1].startswith("<b>TO APPROVE · #1</b>")
    f = scene.fiche()
    assert f["approval"]["number"] == 1 and f["events"][-1]["kind"] == "sent"
    p = scene.proposal()
    assert p["strategy_id"] == tg.STRATEGY_ID and p["message_id"] == f["approval"]["message_id"]
    assert scene.double.envoyes[p["message_id"]]["reply_markup"]["inline_keyboard"]
    scene.t += 60
    assert scene.run()["proposed"] == [] and len(scene.texts()) == 2


def test_an_empty_scan_sends_nothing(tmp_path):
    scene = Scene(tmp_path)
    scene.run()
    assert scene.texts() == []


def test_an_interrupted_run_adopts_its_proposal_and_sends_no_second_card(tmp_path, monkeypatch):
    scene = Scene(tmp_path, plan())
    real = notify.Notifier._note_sent

    def crash(self, f, line, adopted=False):
        raise RuntimeError("crash after the proposal was written")
    monkeypatch.setattr(notify.Notifier, "_note_sent", crash)
    try:
        scene.run()
    except RuntimeError:
        pass
    monkeypatch.setattr(notify.Notifier, "_note_sent", real)
    scene.t += 60
    scene.run()
    cards = [t for t in scene.texts() if t.startswith("<b>TO APPROVE")]
    assert len(cards) == 1
    assert "adopted" in scene.fiche()["events"][-1]["detail"]


def test_a_held_registry_lock_defers_to_the_next_run_and_loses_nothing(tmp_path):
    scene = Scene(tmp_path, plan())
    held = registry.Writer(scene.approval / "intentions.jsonl")    # the pilot, mid-run
    out = scene.run()
    assert out["busy"] and out["proposed"] == [] and scene.texts() == []
    held.close()
    scene.t += 30
    assert scene.run()["proposed"] == [EXAMPLE["plan_id"]]


# -- decide: through the real approval service -----------------------------------

def test_approve_then_confirm_approves_the_plan_and_closes_the_intention(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    scene.press("a")
    shown = scene.double.envoyes[scene.proposal()["message_id"]]["text"]
    assert shown.startswith("<b>TO CONFIRM · #1</b>\nCOINA-PERP")
    scene.t += 20
    scene.press("c")
    shown = scene.double.envoyes[scene.proposal()["message_id"]]["text"]
    assert "APPROVED · #1" in shown and "BTC" not in shown
    scene.t += 30
    scene.run()
    f = scene.fiche()
    assert f["decision"]["choice"] == "approved"
    assert fin_locale(registry.read(scene.approval / "intentions.jsonl"),
                      f["approval"]["intention_id"])["fin"] != VIVANTE
    # approved is not traded: nothing is declared
    assert f["execution"]["state"] == "not entered"


def test_a_confirmation_after_sixty_seconds_decides_nothing(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    scene.press("a")
    scene.t += 61
    scene.press("c")
    scene.run()
    assert scene.fiche()["decision"]["choice"] == "pending"


def test_reject_rejects_the_plan(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    scene.press("r")
    scene.t += 5
    scene.run()
    assert scene.fiche()["decision"]["choice"] == "rejected"


def test_past_its_deadline_without_a_decision_the_proposal_expires(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    scene.t = EXPIRES_S + 30
    scene.run()
    f = scene.fiche()
    assert f["decision"]["choice"] == "expired"
    assert fin_locale(registry.read(scene.approval / "intentions.jsonl"),
                      f["approval"]["intention_id"])["fin"] != VIVANTE
    card = scene.double.envoyes[f["approval"]["message_id"]]
    assert "NOT TAKEN · #1" in card["text"] and "expired" in card["text"]
    assert card["reply_markup"] == {"inline_keyboard": []}


# -- a taken trade: +2R and the outcome, once; nothing for a plan not taken -------

def declared(scene):
    def change(x):
        x["decision"] = dict(x["decision"], choice="approved", at="2026-10-02T00:07:00.000Z")
        x["execution"] = {"state": "declared", "suggested": x["execution"]["suggested"],
                          "declared": {"at": "2026-10-02T00:09:00.000Z", "entry_price": "3.512",
                                       "size": "250.00",
                                       "confirmed_at": "2026-10-02T00:31:00.000Z", "venue": "Hyperliquid Mainnet"},
                          "risk_taken_usd": "83.00", "risk_taken_pct": "0.83"}
        return x
    scene.store.update(EXAMPLE["plan_id"], change)


def trade_events(scene, *, outcome=False):
    def change(x):
        x["trailing"] = dict(x["trailing"], active=True, level="3.980",
                             updated_at="2026-10-05T12:00:00.000Z")
        x["events"] += [{"kind": "plus_2r", "at": "2026-10-05T10:00:00.000Z",
                         "detail": "plan: +2R reached at 4.140"},
                        {"kind": "plus_2r", "at": "2026-10-05T10:00:00.000Z",
                         "detail": "taken trade: +2R reached at 4.176"}]
        if outcome:
            x["status"] = "closed"
            x["trade_result"] = {"state": "final", "exit": {"reason": "trailing stop",
                                 "at": "2026-10-08T04:00:00.000Z", "price": "4.020"},
                                 "gross_r": "1.53", "fees_usd": "0.85",
                                 "funding_usd": "0.72", "net_usd": "125.43",
                                 "final_r_net": "1.5112", "missing": [],
                                 "incomplete_from": None, "incomplete_reason": None}
            x["events"].append({"kind": "outcome", "at": "2026-10-08T04:00:00.000Z",
                                "detail": "taken trade: final, 1.5112 R"})
        return x
    scene.store.update(EXAMPLE["plan_id"], change)


def test_a_taken_trade_gets_plus_2r_and_its_outcome_once_each(tmp_path):
    scene = Scene(tmp_path, plan(), url="http://127.0.0.1:8787")
    scene.run()
    declared(scene)
    trade_events(scene)
    scene.t += 60
    scene.run()
    plus = [t for t in scene.texts() if t.startswith("<b>+2R REACHED · #1")]
    assert len(plus) == 1 and "3.980" in plus[0]
    trade_events(scene, outcome=True)
    scene.t += 60
    scene.run()
    scene.t += 60
    scene.run()
    ended = [t for t in scene.texts() if t.startswith("<b>ENDED")]
    assert len(ended) == 1 and "COINA-PERP" in ended[0] and "1.51" in ended[0]
    assert f"fiche-{EXAMPLE['plan_id']}.html" in ended[0]
    assert len([t for t in scene.texts() if t.startswith("<b>+2R REACHED")]) == 1


def test_a_plan_not_taken_sends_nothing_after_its_card(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    before = len(scene.texts())
    trade_events(scene, outcome=True)
    scene.t += 60
    scene.run()
    assert len(scene.texts()) == before


def test_no_momentum_text_names_btc_as_its_market(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    scene.press("a")
    scene.t += 10
    scene.press("c")
    assert all("BTC-PERP" not in t for t in scene.texts())


# -- the entry point ---------------------------------------------------------------

import importlib.util  # noqa: E402

_SPEC = importlib.util.spec_from_file_location(
    "momentum_notify_script",
    Path(__file__).resolve().parents[1] / "scripts" / "machine" / "momentum_notify.py")
script = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(script)


def env(tmp_path):
    return {"OI_MOMENTUM_DIR": str(tmp_path / "m"), "OI_APPROVAL_DIR": str(tmp_path / "a"),
            "OI_TG_TOKEN_AGENT": JETON, "OI_TG_CHAT_AGENT": str(CHAT)}


def test_the_entry_point_runs_and_refuses_next_to_a_key(tmp_path, capsys):
    (tmp_path / "a").mkdir()
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    assert script.main(env(tmp_path), transport=double, clock=lambda: ENTRY_S) == 0
    assert "momentum notify:" in capsys.readouterr().out
    assert script.main({**env(tmp_path), "HL_PRIVATE_KEY": "x"}, transport=double) == 2
    assert script.main({k: v for k, v in env(tmp_path).items() if k != "OI_APPROVAL_DIR"},
                       transport=double) == 2


def test_the_dashboard_address_is_the_pilots_when_no_other_is_set():
    """On the VPS the address lives in paper.env as OI_PAPER_DASHBOARD_URL."""
    assert script.dashboard_url({"OI_PAPER_DASHBOARD_URL": "http://x"}) == "http://x"
    assert script.dashboard_url({"OI_DASHBOARD_URL": "http://y",
                                 "OI_PAPER_DASHBOARD_URL": "http://x"}) == "http://y"
    assert script.dashboard_url({}) is None



def test_a_testnet_trade_gets_no_trade_message(tmp_path):
    """Vincent, 2026-09-30: +2R and the end would be read on Mainnet prices,
    not on the Testnet trade."""
    scene = Scene(tmp_path, plan(), url="http://127.0.0.1:8787")
    scene.run()
    declared(scene)
    scene.store.update(EXAMPLE["plan_id"], lambda x: (x["execution"]["declared"].update(
        venue="Hyperliquid Testnet") or x))
    trade_events(scene, outcome=True)
    sent_before = len(scene.double.envoyes)
    scene.t += 60
    out = scene.run()
    assert out["notified"] == [] and len(scene.double.envoyes) == sent_before
    assert not [t for t in scene.texts() if t.startswith(("<b>+2R REACHED", "<b>ENDED"))]
