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


def scan_record(plans, *, others=(), withheld=None):
    """The scan record `run.py` writes, for these plans and candidates."""
    rows = [{"coin": p["instrument"], "score": p["score"], "rank": p["rank"],
             "state": "plan", "oi_now": "1061000", "oi_d1": "980000",
             "outperformance": ["0.081", "0.21"]} for p in plans]
    rows += [{"coin": c, "score": {"total": sc}, "rank": len(rows) + i + 1, "state": st}
             for i, (c, sc, st) in enumerate(others)]
    return {"scan_id": EXAMPLE["scan_id"], "session": "asia",
            "label": "Asia open · Fri 2 Oct, 09:00 Tokyo (02:00 Paris)",
            "decision_ms": rec.ms(EXAMPLE["scan_at"]), "universe": 178,
            "candidates": rows, "excluded": {}, "counts": {}, "reads": {},
            "plans_issued": len(plans), "plans": [p["plan_id"] for p in plans],
            "withheld": withheld or {}}


class Scene:
    def __init__(self, tmp_path, *plans, url=None, others=(), withheld=None):
        self.t = ENTRY_S + 20
        self.root = tmp_path / "momentum"
        self.approval = tmp_path / "approval"
        self.approval.mkdir(parents=True)
        self.double = TelegramDouble(jeton=JETON, chat=CHAT)
        self.store = rec.Store(self.root)
        #: THE STRATEGY STORE SEEDED, as in production: Momentum's active document is read by the
        #: circuit's direction guard, which closes a campaign without it
        from openinterests.research.strategies import store as strategies_store
        strategies_store.seed(self.root)
        for p in plans:
            self.store.save(p)
        if plans or others:
            (self.root / "scans").mkdir(parents=True, exist_ok=True)
            (self.root / "scans" / f"scan-{EXAMPLE['scan_id']}.json").write_text(
                json.dumps(scan_record(plans, others=others, withheld=withheld)))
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

    def card(self, plan_id=EXAMPLE["plan_id"]):
        """The message of the card opened from the list, or None."""
        ident = self.fiche(plan_id)["approval"]["intention_id"]
        return next((l["message_id"] for l in self.lines("cartes.jsonl")
                     if l["intention_id"] == ident), None)

    def _tap(self, geste, message_id, nonce):
        self._appui += 1
        appui = {"id": f"appui-{self._appui}", "from": {"id": CHAT},
                 "message": {"message_id": message_id, "chat": {"id": CHAT}},
                 "data": f"{geste}:{nonce}"}
        return self.service.traiter({"update_id": self._appui, "callback_query": appui})

    def open(self, plan_id=EXAMPLE["plan_id"]):
        """The plan's button on the list."""
        p = self.proposal(plan_id)
        return self._tap("o", p["message_id"], p["nonce"])

    def press(self, geste, plan_id=EXAMPLE["plan_id"], *, on_list=False):
        """A button on the plan's card — opened first if it is not yet."""
        p = self.proposal(plan_id)
        if not on_list and self.card(plan_id) is None:
            self.open(plan_id)
        target = p["message_id"] if on_list else self.card(plan_id)
        return self._tap(geste, target, p["nonce"])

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
    assert {k: v[k] for k in w if k != "ref_ms"} == {k: w[k] for k in w if k != "ref_ms"}


def test_the_card_is_the_short_momentum_card_on_its_instrument():
    card = REND.texte_initial(proposee())
    assert card.startswith("<b>#7 COINA · LONG</b>\n⏰ Valid until <b>Sun 4 Oct, 02:00</b>\n")
    assert ("Entry ≈ <b>3.500</b>\nSL <b>3.180</b> (−9.14%)\nRisk −$75 · 0.75% of capital\n"
            "+2R <b>4.140</b>: trailing stop starts, nothing sold") in card
    assert "<pre>" not in card and "234.37" not in card
    assert "BTC-PERP" not in card and not FORBIDDEN.search(card)


def test_the_confirmation_keeps_the_production_shape():
    text = REND.texte_confirmation(proposee(), confirmer_avant=ENTRY_S + 80)
    assert text.startswith("<b>Confirm #7 COINA?</b>\nLoss at stop −$75.00 (1R)")
    assert "before fees, funding and gaps" in text and "No decision is recorded for #7 yet." in text
    assert "BTC" not in text and not FORBIDDEN.search(text)


def test_the_final_screens_name_the_instrument_never_btc():
    p = proposee()
    ok = {"event": "approuvée", "intention_id": p["intention_id"], "sha": "x"}
    no = {"event": "refusée", "intention_id": p["intention_id"], "sha": "x"}
    pub = {"event": "publiée"}
    approved = REND.texte_final(p, ok, pub, instant=utc(ENTRY_S + 90))
    assert approved.startswith("<b>#7 COINA · approved</b>\nNo order sent.")
    assert "declare it in the Journal" in approved
    rejected = REND.texte_final(p, no, pub)
    assert rejected == "<b>#7 COINA · rejected</b> · no position"
    assert "BTC" not in approved + rejected


# -- propose: only a plan the follow took, one list, no card pushed ----------------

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
    assert scene.texts() == []           # a scan without a plan sends nothing


def test_a_followed_plan_is_listed_and_proposed_on_the_list_no_card_pushed(tmp_path):
    scene = Scene(tmp_path, plan())
    out = scene.run()
    assert out["proposed"] == [EXAMPLE["plan_id"]]
    [liste] = scene.texts()
    assert liste.startswith("<b>Momentum Breakout · Asia open · 02:00 Paris</b>")
    assert "<b>COINA</b> · breakout vol 2.3× · vs BTC +21 pts/7d · ΔOI 24h +8%" in liste
    assert "Entry" not in liste
    f = scene.fiche()
    assert f["approval"]["number"] == 1 and f["events"][-1]["kind"] == "sent"
    p = scene.proposal()
    assert p["strategy_id"] == tg.STRATEGY_ID and p["message_id"] == f["approval"]["message_id"]
    boutons = scene.double.envoyes[p["message_id"]]["reply_markup"]["inline_keyboard"]
    assert boutons == [[{"text": "Open COINA", "callback_data": f"o:{p['nonce']}"}]]
    scene.t += 60
    assert scene.run()["proposed"] == [] and len(scene.texts()) == 1


def test_plans_and_candidates_are_one_list_by_score(tmp_path):
    b = plan(plan_id="mbs-asia-2026-10-02-COINB", instrument="COINB", rank=2,
             identity={"market": "first", "contract": "COINB"})
    b["score"] = dict(b["score"], total="49.0")
    scene = Scene(tmp_path, plan(), b,
                  others=[("COINC", "41.0", "plan"), ("COIND", "30.2", "candidate")],
                  withheld={"COINC": "stop beyond 10%"})
    scene.run()
    [liste] = scene.texts()
    assert liste.index("<b>COINA</b>") < liste.index("<b>COINB</b>")
    assert "⏰ Valid until <b>Sun 4 Oct, 02:00</b>" in liste
    assert "COINC" not in liste and "COIND" not in liste       # they stay on the Screener
    keys = scene.double.envoyes[scene.proposal()["message_id"]]["reply_markup"]
    assert [b["text"] for b in keys["inline_keyboard"][0]] == ["Open COINA", "Open COINB"]


def test_a_scan_with_candidates_and_no_plan_sends_nothing(tmp_path):
    """Vincent, 2026-09-30: only plans one can act on reach Telegram."""
    scene = Scene(tmp_path, others=[("COINC", "41.0", "plan")],
                  withheld={"COINC": "stop beyond 10%"})
    scene.run()
    assert scene.texts() == []


def test_an_empty_scan_sends_nothing(tmp_path):
    scene = Scene(tmp_path)
    scene.run()
    assert scene.texts() == []


def test_an_old_scan_is_never_listed(tmp_path):
    scene = Scene(tmp_path, others=[("COINC", "41.0", "plan")])
    scene.t = ENTRY_S + 3 * 3600
    scene.run()
    assert scene.texts() == []


def test_an_interrupted_run_adopts_its_proposal_and_sends_no_second_list(tmp_path, monkeypatch):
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
    assert len(scene.texts()) == 1
    assert "adopted" in scene.fiche()["events"][-1]["detail"]
    assert len([l for l in scene.lines("intentions.jsonl") if l["event"] == "proposée"]) == 1


# -- the card, opened on demand from the list ---------------------------------------

def test_the_button_opens_the_card_once(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    first = scene.open()
    assert first["reponse"] == "Opening card #1…"
    card = scene.double.envoyes[scene.card()]
    assert card["text"].startswith("<b>#1 COINA · LONG</b>\n⏰ Valid until")
    assert [b["text"] for b in card["reply_markup"]["inline_keyboard"][0]] == [
        "Review order", "Reject"]
    sent = len(scene.double.envoyes)
    again = scene.open()
    assert again["reponse"] == "Card #1 is already open below."
    assert len(scene.double.envoyes) == sent and len(scene.lines("cartes.jsonl")) == 1


def test_the_press_is_answered_before_the_card_is_built(tmp_path):
    """« Plusieurs secondes avant qu'il se passe quelque chose » (Vincent, 2026-10-07):
    the press is answered at once, before the price is read and the card sent — the
    Testnet price alone took 0.3 to 0.8 s, and the answer came last."""
    scene = Scene(tmp_path, plan())
    scene.run()
    rep = scene.service.repondeur
    for name in ("_prix", "_prix_testnet"):
        real = getattr(rep, name)
        if real is not None:
            def read(coin, real=real):
                scene.double.appels.append("price read")
                return real(coin)
            setattr(rep, name, read)
    before = len(scene.double.appels)
    assert scene.open()["reponse"] == "Opening card #1…"
    calls = scene.double.appels[before:]
    sent = next(i for i, c in enumerate(calls) if c in ("send_message", "send_photo"))
    assert calls.index("answer_callback_query") < sent
    assert "price read" not in calls or calls.index("answer_callback_query") < calls.index("price read")
    assert calls.count("answer_callback_query") == 1
    assert scene.card() is not None


def test_a_decision_is_taken_on_the_card_never_on_the_list(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    scene.open()
    assert scene.press("a", on_list=True)["condition"] == "message"
    assert scene.press("r", on_list=True)["condition"] == "message"
    assert not scene.lines("decisions.jsonl")


def test_the_list_says_each_decision_and_drops_its_button(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    scene.press("a")
    scene.t += 20
    scene.press("c")
    scene.t += 30
    scene.run()
    liste = scene.double.envoyes[scene.proposal()["message_id"]]
    assert " · approved\n" in liste["text"] + "\n"
    assert "All decided" in liste["text"]
    assert liste["reply_markup"] == {"inline_keyboard": []}
    assert scene.open()["reponse"] == "Already approved."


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
    shown = scene.double.envoyes[scene.card()]["text"]
    assert shown.startswith("<b>Confirm #1 COINA?</b>")
    scene.t += 20
    scene.press("c")
    shown = scene.double.envoyes[scene.card()]["text"]
    assert "#1 COINA · approved" in shown and "BTC-PERP" not in shown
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
    scene.open()
    scene.t = EXPIRES_S + 30
    scene.run()
    f = scene.fiche()
    assert f["decision"]["choice"] == "expired"
    assert fin_locale(registry.read(scene.approval / "intentions.jsonl"),
                      f["approval"]["intention_id"])["fin"] != VIVANTE
    card = scene.double.envoyes[scene.card()]
    assert card["text"] == "<b>#1 COINA · expired 02:00</b> · no position"
    assert card["reply_markup"] == {"inline_keyboard": []}
    liste = scene.double.envoyes[f["approval"]["message_id"]]
    assert " · expired" in liste["text"]
    assert liste["reply_markup"] == {"inline_keyboard": []}


def test_a_plan_never_opened_expires_on_its_list_alone(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    scene.t = EXPIRES_S + 30
    scene.run()
    assert len(scene.texts()) == 1
    assert " · expired" in scene.texts()[0]


# -- a taken trade: +2R and the outcome, once; nothing for a plan not taken -------

def declared(scene):
    def change(x):
        x["decision"] = dict(x["decision"], choice="approved", at="2026-10-02T00:07:00.000Z")
        x["execution"] = {"state": "declared", "suggested": x["execution"]["suggested"],
                          "declared": {"at": "2026-10-02T00:09:00.000Z", "entry_price": "3.512",
                                       "size": "250.00",
                                       "confirmed_at": "2026-10-02T00:31:00.000Z", "venue": "Hyperliquid Mainnet", "off_plan": []},
                          "risk_taken_usd": "83.00", "risk_taken_pct": "0.83", "sales": []}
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
                                 "incomplete_from": None, "incomplete_reason": None, "target_sale": None}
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
    assert "/trade/1" in ended[0]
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
# Momentum's own entry point (`scripts/machine/momentum_notify.py`) is retired with its detection (timeframe mandate
# §5, lot 6): the recommendations' notifier is THE notifier, and its entry point proves what this one proved.

import importlib.util  # noqa: E402

_SPEC = importlib.util.spec_from_file_location(
    "recommendations_notify_script",
    Path(__file__).resolve().parents[1] / "scripts" / "machine" / "recommendations_notify.py")
script = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(script)


class _NoPictures:
    """No cards' pictures unit on this Mac: nothing to wait for."""

    def active(self):
        return False

    def start(self):
        return None


def env(tmp_path):
    return {"OI_MOMENTUM_DIR": str(tmp_path / "m"), "OI_APPROVAL_DIR": str(tmp_path / "a"),
            "OI_TG_TOKEN_AGENT": JETON, "OI_TG_CHAT_AGENT": str(CHAT)}


def test_the_entry_point_runs_and_refuses_next_to_a_key(tmp_path, capsys):
    """Timeframe mandate §5, lot 6: the recommendations' notifier runs, refuses next to a key and without its
    settings."""
    (tmp_path / "a").mkdir()
    #: production's notifier names the operator's account (none configured: nothing notified, tests/test_fresh_environment.py)
    from tests.conftest import SCENE_ACCOUNT
    (tmp_path / "m").mkdir()
    (tmp_path / "m" / "operator.json").write_text(json.dumps({"address": SCENE_ACCOUNT}))
    double = TelegramDouble(jeton=JETON, chat=CHAT)
    assert script.main(env(tmp_path), transport=double, clock=lambda: ENTRY_S, pictures=_NoPictures()) == 0
    said = capsys.readouterr().out
    assert "recommendations:" in said and "no operator" not in said, said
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


# -- the approval service's restart and the 60-second window, on an opened card ------

def restarted(scene):
    scene.service.fermer()
    scene.service = S.Service({"jeton": JETON, "chat": CHAT, "approbateur": CHAT,
                               "repertoire": str(scene.approval)},
                              transport=scene.double, now=lambda: utc(scene.t))
    return scene.service.reprendre()


def test_a_restart_rearms_the_opened_card_and_leaves_the_list(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    liste = dict(scene.double.envoyes[scene.proposal()["message_id"]])
    scene.press("a")                                    # the card shows TO CONFIRM
    compte = restarted(scene)
    assert compte["réarmées"] == [scene.proposal()["intention_id"]] and not compte["échecs"]
    card = scene.double.envoyes[scene.card()]
    assert card["text"].startswith("<b>#1 COINA · LONG</b>")
    assert card["reply_markup"]["inline_keyboard"][0][0]["text"] == "Review order"
    assert scene.double.envoyes[scene.proposal()["message_id"]] == liste


def test_a_restart_does_not_touch_the_list_of_a_plan_never_opened(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    liste = dict(scene.double.envoyes[scene.proposal()["message_id"]])
    compte = restarted(scene)
    assert compte["réarmées"] == [] and not compte["échecs"]
    assert scene.double.envoyes[scene.proposal()["message_id"]] == liste


def test_a_restart_shows_the_decision_on_the_card(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    scene.press("r")
    scene.double.envoyes[scene.card()]["text"] = "stale"
    compte = restarted(scene)
    assert compte["affichées"] == [scene.proposal()["intention_id"]]
    assert "#1 COINA · rejected" in scene.double.envoyes[scene.card()]["text"]


def test_a_late_confirmation_puts_the_card_back_on_the_card(tmp_path):
    scene = Scene(tmp_path, plan())
    scene.run()
    scene.press("a")
    scene.t += 61
    scene.press("c")
    card = scene.double.envoyes[scene.card()]
    assert card["text"].startswith("<b>#1 COINA · LONG</b>")
    assert card["reply_markup"]["inline_keyboard"][0][0]["text"] == "Review order"
    assert not scene.lines("decisions.jsonl")


def test_the_card_writer_never_records_a_second_card(tmp_path):
    from openinterests.research.machine.execution import ExecutionRefusal
    from openinterests.research.machine.l4.cards import CarteWriter
    w = CarteWriter(tmp_path / "cartes.jsonl")
    w.enregistrer("i-1", "n", 5)
    try:
        w.enregistrer("i-1", "n", 6)
        raise AssertionError("a second card was recorded")
    except ExecutionRefusal:
        pass
    finally:
        w.close()


def test_the_opened_card_links_its_plan_page_on_the_dashboard(tmp_path):
    b = plan(plan_id="mbs-asia-2026-10-02-COINB", instrument="COINB", rank=2,
             identity={"market": "first", "contract": "COINB"})
    b["score"] = dict(b["score"], total="49.0", total_unrounded="49.0",
                      factors=dict(b["score"]["factors"], relative_volume="4.2", adx="12"))
    scene = Scene(tmp_path, plan(), b, url="http://h:8787")
    scene.run()
    scene.open("mbs-asia-2026-10-02-COINB")
    text = scene.double.envoyes[scene.card("mbs-asia-2026-10-02-COINB")]["text"]
    assert text.startswith("<b>#2 COINB · LONG</b>")
    assert ('nothing sold · exit at the stop or after 14 days\n'
            '<a href="http://h:8787/trade/2">Plan ›</a>\n\n'
            '<b>Market</b>') in text


def test_the_list_and_the_card_name_the_same_deadline(tmp_path):
    """ChatGPT's review, 2026-09-30: a list saying 18:08 above a card saying
    18:18 is one rule shown twice with two values. Both name the signal's
    expiry; the 60-second confirmation names its own window."""
    scene = Scene(tmp_path, plan())
    scene.run()
    scene.open()
    liste = scene.double.envoyes[scene.proposal()["message_id"]]["text"]
    card = scene.double.envoyes[scene.card()]["text"]
    assert "⏰ Valid until <b>Sun 4 Oct, 02:00</b>" in liste
    assert "⏰ Valid until <b>Sun 4 Oct, 02:00</b>" in card
    scene.press("a")
    assert "⏰ Confirm within 60 s, by " in scene.double.envoyes[scene.card()]["text"]


def test_a_declared_execution_turns_the_card_into_its_position_once(tmp_path):
    """Vincent, 2026-09-30: a link to the position once the trade is taken —
    never before: an approval alone is no position."""
    scene = Scene(tmp_path, plan(), url="http://h:8787")
    scene.run()
    scene.press("a")
    scene.t += 10
    scene.press("c")
    scene.t += 30
    scene.run()
    approved = scene.double.envoyes[scene.card()]["text"]
    assert "position" not in approved and "Declare it once traded ›" in approved
    declared(scene)
    scene.t += 60
    out = scene.run()
    assert out["positions"] == [EXAMPLE["plan_id"]]
    card = scene.double.envoyes[scene.card()]
    assert card["text"].startswith("<b>#1 COINA · Position open</b> · Hyperliquid Mainnet\n\n"
                                   "Entry <b>3.512</b> · size <b>250.00</b>")
    assert card["text"].endswith(
        '<a href="http://h:8787/trade/1">View position ›</a>')
    scene.t += 60
    assert "positions" not in scene.run()


def test_the_opened_card_shows_the_follows_latest_mark(tmp_path):
    """Vincent, 2026-09-30: the current price on the card — the reference
    follow's latest mark, read from its heartbeat when the card opens."""
    import os
    scene = Scene(tmp_path, plan())
    rec.write_heartbeat(scene.root, at_ms=scene.t * 1000, connected=True, followed=1,
                        pid=os.getpid(), marks={"COINA": ("3.6205", scene.t * 1000 - 2000)})
    scene.service.fermer()
    scene.service = S.Service({"jeton": JETON, "chat": CHAT, "approbateur": CHAT,
                               "repertoire": str(scene.approval), "momentum": str(scene.root)},
                              transport=scene.double, now=lambda: utc(scene.t))
    scene.run()
    scene.open()
    text = scene.double.envoyes[scene.card()]["text"]
    assert "Price <b>3.6205</b> at " in text and "· +3.44% vs entry" in text


def test_an_opening_says_where_its_time_went(tmp_path, caplog):
    """« Il se passe à nouveau plusieurs secondes » (Vincent, 2026-10-27): the service measured only the total
    (« carte ouverte en 1197 ms »). An opening now says each step's milliseconds in one line, in its order."""
    import logging
    import re
    scene = Scene(tmp_path, plan())
    scene.run()
    with caplog.at_level(logging.INFO, logger="openinterests.approval"):
        assert scene.open()["reponse"] == "Opening card #1…"
    line = next(r.getMessage() for r in caplog.records if " opened" in r.getMessage())
    steps = re.findall(r"(answered|photo|sheet|sent|registered|buttons) (\d+) ms", line)
    assert [s for s, _ in steps] == ["answered", "photo", "sheet", "sent", "registered", "buttons"]
