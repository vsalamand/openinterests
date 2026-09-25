"""THE FIRST SPECIALIST IN THE EXISTING LOOP — card, decision, followed, ended.

The real pilot and the real approval service on one strict Telegram double,
a store holding the specialist, and a day of BTC candles built so that the
family sees exactly one long setup at 06:00 UTC (the scene of
`test_specialist_value_pullback`): yesterday's value 99 000 – 101 000, five
accepted candles, a pullback to the day's average, then a climb that
reaches the fixed target two candles later.

What is proved: the pilot follows the store's specialist; the plan shown
on the card is the plan followed and the one the engine closes on; the
entry zone invalidates a pending card and refuses a late confirmation; an
expired card loses its buttons; a suspended specialist proposes nothing;
no user-facing text says « paper »; the journal replays to the hash.
"""
from __future__ import annotations

import re

from openinterests.research.machine.l4 import registry
from openinterests.research.machine.l4 import service as S
from openinterests.research.paper import derive as dv
from openinterests.research.paper.market import Market
from openinterests.research.paper.model import D, fmt_int, local_time, px, utc
from openinterests.research.paper.pilot import Pilot
from openinterests.specialists import store
from openinterests.specialists import value_pullback as VP
from tests.l4_telegram_double import TelegramDouble
from tests.paper_scene import ADRESSE, CHAT, FEES_REELS, JETON, VINCENT
from tests.test_specialist_store import DOSSIER

H = 3600
JOUR = 1_790_035_200
DECISION = JOUR + 6 * H
DEFAUTS = {p.name: p.default for p in VP.PARAMS}


def bougies():
    """`{open_ts: (o, h, l, c, v)}` — the family's scene, then the climb."""
    b = {}
    for k in range(24):
        c = 99000 if k < 12 else 101000
        b[JOUR - 86400 + k * H] = (c, c + 500, c - 500, c, "10")
    for k in range(5):
        c = 102000 + 300 * k
        b[JOUR + k * H] = (c, c + 100, c - 300, c, "10")
    b[JOUR + 5 * H] = (103000, 103000, 102200, 102900, "0.01")
    b[JOUR + 6 * H] = (102900, 103300, 102700, 103200, "10")
    b[JOUR + 7 * H] = (103200, 104600, 103100, 104500, "10")
    b[JOUR + 8 * H] = (104500, 104700, 104300, 104600, "10")
    return b


class Marche:
    def __init__(self, clock):
        self.clock, self.bougies, self.mid = clock, bougies(), "102950"

    def post(self, corps):
        now = self.clock()
        if corps["type"] == "candleSnapshot":
            fin = corps["req"]["endTime"] // 1000
            return [{"t": t * 1000, "T": (t + H) * 1000 - 1, "s": "BTC", "i": "1h",
                     "o": str(o), "h": str(h), "l": str(l), "c": str(c), "v": v,
                     "n": 10} for t, (o, h, l, c, v) in sorted(self.bougies.items())
                    if t <= fin]
        if corps["type"] == "fundingHistory":
            debut = corps["startTime"] // 1000
            return [{"coin": "BTC", "fundingRate": "0.00001", "premium": "0.0",
                     "time": h * 1000 + 53}
                    for h in range(debut - debut % H + H, now + 1, H)]
        if corps["type"] == "allMids":
            return {"BTC": self.mid}
        if corps["type"] == "userFees":
            return dict(FEES_REELS)
        raise AssertionError(f"undeclared request {corps!r}")


class Scene:
    def __init__(self, tmp_path, *, activate=True):
        self.t = DECISION - 600
        self.agents = tmp_path / "agents"
        self.approval, self.paper = tmp_path / "approval", tmp_path / "paper"
        self.approval.mkdir(parents=True)
        store.create(self.agents, agent_id="value-btc", name="Value pullback · BTC",
                     family="value-pullback", universe=["BTC"], params=DEFAUTS,
                     now=self.t)
        store.set_dossier(self.agents, "value-btc", 1, DOSSIER, now=self.t)
        if activate:
            store.activate(self.agents, "value-btc", 1, now=self.t)
        self.double = TelegramDouble(jeton=JETON, chat=CHAT)
        self.marche = Marche(lambda: self.t)
        self.service = S.Service({"jeton": JETON, "chat": CHAT,
                                  "approbateur": VINCENT,
                                  "repertoire": str(self.approval)},
                                 transport=self.double, now=lambda: utc(self.t))
        self.pilot = Pilot(paper_dir=self.paper, approval_dir=self.approval,
                           market=Market(post=self.marche.post, clock=lambda: self.t),
                           transport=self.double, jeton=JETON, chat=CHAT,
                           address=ADRESSE, clock=lambda: self.t,
                           agents_dir=self.agents)
        self._appui = 0

    def at(self, t):
        self.t = t
        self.snap = self.pilot.run()
        return self.snap

    def sig(self, n=1):
        return self.snap["signals"][n - 1]

    def press(self, geste, n=1):
        sig = self.sig(n)
        self._appui += 1
        appui = {"id": f"appui-{self._appui}", "from": {"id": VINCENT},
                 "message": {"message_id": sig["message_id"], "chat": {"id": CHAT}},
                 "data": f"{geste}:{sig['nonce']}"}
        return self.service.traiter({"update_id": self._appui, "callback_query": appui})

    def approve(self, n=1):
        assert self.press("a", n)["verdict"] == "confirmation_demandee"
        assert self.press("c", n)["verdict"] == "approuvée"

    def sent(self, key):
        lignes = registry.read(self.paper / "paper.jsonl")["lines"]
        return [self.double.envoyes[l["message_id"]] for l in lignes
                if l.get("event") == "sent" and l.get("ok")
                and str(l.get("key", "")).startswith(key)
                and l.get("message_id") in self.double.envoyes]

    def replay(self):
        lignes = list(registry.read(self.paper / "paper.jsonl")["lines"])
        rendu = dv.replay(lignes, b"")
        assert rendu["identical"], rendu["mismatches"]

    def close(self):
        self.service.fermer()


def test_the_card_shows_facts_a_labelled_reading_and_the_plan_in_levels(tmp_path):
    scene = Scene(tmp_path)
    scene.at(DECISION + 70)
    sig = scene.sig()
    assert (sig["driver"]["strategy"], sig["driver"]["version"]) == ("value-btc", 1)
    assert sig["intention_id"].startswith("paper-value-btc-1-")
    carte = scene.double.envoyes[sig["message_id"]]["text"]
    plan = sig["plan"]
    assert carte.startswith("<b>TO APPROVE · #1</b>\nBTC-PERP · LONG · Value pullback · BTC")
    assert "Yesterday's value: 99 000 – 101 000" in carte
    assert "Above it since " in carte and "· 6 candles" in carte
    assert "Reading (not a fact):" in carte and "<b>Why now</b>" in carte
    #: the plan block: the loss at the stop is marked ≈ (mandate §1)
    assert f"Stop      {fmt_int(plan['stop'])}   ≈ −$10.00" in carte
    #: the target is fixed from the setup close: at the estimated entry it
    #: pays less than 2 R, and the card says how much, not « 2 R »
    fill = D(str(sig["fiche"]["limit_px"]))
    ratio = ((D(plan["target"]) - fill) / (fill - D(plan["stop"]))).quantize(D("0.01"))
    assert ratio < 2
    assert re.search(rf"Target    {fmt_int(plan['target'])}   \+\$[\d.]+", carte), carte
    assert f"Ratio     {ratio.normalize()}" in carte
    assert (f"<i>Card valid until {local_time(DECISION + 15 * 60)} while BTC stays "
            f"between {fmt_int(plan['zone_low'])} and {fmt_int(plan['zone_high'])}.</i>") in carte
    assert "paper" not in carte.lower()
    scene.close()


def test_plan_shown_is_the_plan_followed_and_the_one_the_engine_closes_on(tmp_path):
    scene = Scene(tmp_path)
    scene.at(DECISION + 70)
    carte = scene.double.envoyes[scene.sig()["message_id"]]["text"]
    scene.t = DECISION + 240
    scene.approve()
    assert "In progress within a minute" in scene.double.envoyes[
        scene.sig()["message_id"]]["text"]
    scene.at(DECISION + 300)
    sig = scene.sig()
    rec, plan, fiche = sig["recorded"], sig["plan"], sig["fiche"]
    #: the entry is the price read at the confirmation, adverse slippage
    assert rec["start_price"] == "102950" and rec["fill"] == str(px(D("102950") * D("1.0004")))
    #: the card, the fiche, the recorded trade and the plan name ONE stop and ONE target
    assert rec["stop"] == str(px(plan["stop"])) == fiche["stop_rule"].split(" · ")[0]
    assert rec["target"] == str(px(plan["target"]))
    assert fmt_int(rec["stop"]) in carte and fmt_int(rec["target"]) in carte
    suivi = scene.sent("opened:1")
    assert len(suivi) == 1
    texte = suivi[0]["text"]
    assert texte.startswith("<b>IN PROGRESS · #1")
    #: the same plan block as the card, at the price actually followed
    assert f"Entry   ≈ {fmt_int(rec['fill'])}" in texte
    assert f"Stop      {fmt_int(rec['stop'])}   ≈ −$" in texte
    ratio = (D(rec["target_gain_gross"]) / D(rec["stop_loss_gross"])).quantize(D("0.01"))
    assert ratio < D(2) and f"Ratio     {ratio.normalize()}" in texte
    #: two candles later the high passes the fixed target: ENDED there
    scene.at(JOUR + 8 * H + 70)
    rec = scene.sig()["recorded"]
    assert (rec["status"], rec["exit_kind"], rec["exit"]) == (
        "closed", "take profit", str(px(plan["target"])))
    fin = scene.sent("closed:1")[0]["text"]
    assert fin.startswith("<b>ENDED · Take profit · #1") and \
        f"Take profit at {fmt_int(rec['exit'])}" in fin
    assert scene.sig()["status"].startswith("Ended · Won")
    #: the reference simulation starts at the setup close with the same levels
    ref = scene.sig()["reference"]
    assert (ref["stop"], ref["target"]) == (rec["stop"], rec["target"])
    for m in scene.double.envoyes.values():
        assert "paper" not in m["text"].lower(), m["text"]
    scene.replay()
    scene.close()


def test_leaving_the_entry_zone_invalidates_the_pending_card(tmp_path):
    scene = Scene(tmp_path)
    scene.at(DECISION + 70)
    scene.marche.mid = "102400"            # under the day's average
    scene.at(DECISION + 190)
    sig = scene.sig()
    assert sig["decision"] == "invalidated"
    assert sig["status"] == "Invalidated · price below the day's average"
    carte = scene.double.envoyes[sig["message_id"]]
    #: the card is REPLACED by its state and its reason: no « TO APPROVE » left
    assert carte["text"].startswith(f"<b>INVALIDATED · #1 · {local_time(DECISION + 190)}</b>")
    assert "Price below the day's average." in carte["text"]
    assert "TO APPROVE" not in carte["text"]
    assert carte["reply_markup"] is None
    scene.replay()
    scene.close()


def test_a_confirmation_outside_the_zone_is_refused_clearly(tmp_path):
    scene = Scene(tmp_path)
    scene.at(DECISION + 70)
    scene.t = DECISION + 240
    scene.approve()
    scene.marche.mid = "103200"            # the plan would pay less than 1.5 R
    scene.at(DECISION + 250)
    sig = scene.sig()
    assert sig["recorded"] is None and sig["not_consumed"] == "price left the entry zone"
    refus = scene.sent("refused:1")
    assert len(refus) == 1 and refus[0]["text"].startswith("<b>REFUSED · #1")
    assert "Price left the entry zone. Nothing followed." in refus[0]["text"]
    assert sig["status"] == "Refused · price left the entry zone"
    scene.replay()
    scene.close()


def test_an_unanswered_card_expires_after_fifteen_minutes(tmp_path):
    scene = Scene(tmp_path)
    scene.at(DECISION + 70)
    scene.at(DECISION + 15 * 60 + 70)
    sig = scene.sig()
    assert sig["decision"] == "expired"
    carte = scene.double.envoyes[sig["message_id"]]
    assert carte["text"].startswith(f"<b>EXPIRED · #1 · {local_time(DECISION + 900)}</b>")
    assert "TO APPROVE" not in carte["text"]
    assert carte["reply_markup"] is None
    scene.close()


def test_a_suspended_specialist_proposes_nothing(tmp_path):
    scene = Scene(tmp_path)
    store.suspend(scene.agents, now=scene.t)
    snap = scene.at(DECISION + 70)
    assert snap["signals"] == [] and snap["ticks"][-1]["status"] == "suspended"
    assert snap["strategy"]["status"] == "suspended"
    scene.close()


def test_without_an_activation_the_pilot_still_follows_the_ema_driver(tmp_path):
    scene = Scene(tmp_path, activate=False)
    snap = scene.at(DECISION + 70)
    assert snap["strategy"]["id"] == "driver-ema-v2"
    assert not snap["strategy"]["specialist"]
    scene.close()


def test_a_journal_written_before_the_specialists_still_replays(tmp_path):
    """The snapshot gained the specialist's identity: a checkpoint written by
    the previous derivation cannot be recomputed, and must be NAMED as older,
    never reported as a mismatch (the VPS journal holds such checkpoints)."""
    ancien = {"event": dv.CHECKPOINT, "derivation": "paper-derive/2",
              "snapshot_sha": dv.sha(dv.snapshot(dv.State())), "signals": 0}
    lignes, precedent = [], registry.GENESIS
    for numero, corps in enumerate([{"event": "run", "t": JOUR}, ancien]):
        ligne = {**corps, "seq": numero, "prev_sha256": precedent}
        ligne["sha"] = registry._sha(ligne)
        precedent = ligne["sha"]
        lignes.append(ligne)
    rendu = dv.replay(lignes, b"")
    assert dv.DERIVATION != "paper-derive/2"
    assert rendu["identical"] and rendu["checkpoints_from_an_earlier_derivation"] == 1
