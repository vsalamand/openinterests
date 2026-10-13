"""Rules v3 in Telegram: the conditional plan sent before the move — the
detection's list, the card built from the plan's fiche (entry level, zone,
stop under the higher low, Target, R to it at the entry and now), Approve
possible before the cross and refused at the press outside the bounds,
and the card folded once the plan closed for good.

The plan is `tests/momentum_v3_example.py`: entry above 3.500, zone up to
3.5333 (the 10 % stop limit), stop 3.180, Target 3.620 (+0.25R at that limit)."""
from __future__ import annotations

import json
import os

from openinterests.research.momentum_breakout import record as rec, telegram as tg
from openinterests.research.machine.l4 import rendering, service as S
from openinterests.research.paper.model import utc
from tests.momentum_v3_example import PID, v3_fiche
from tests.test_momentum_notify import CHAT, JETON, Scene, proposee


def detection(f):
    return {"scan_id": f["scan_id"], "session": "4h", "rules_version": 3,
            "label": "4h close · Fri 2 Oct, 00:00 UTC (02:00 Paris)",
            "decision_ms": rec.ms(f["scan_at"]), "signal_close_ms": rec.ms("2026-10-02T00:00:00.000Z"),
            "universe": 330,
            "candidates": [{"coin": "COINA", "rank": 1, "state": "plan", "mark": "3.450",
                            "facts": {"close": "3.420", "structure": {"entry": "3.500"}},
                            "oi_now": "1061000", "oi_d1": "980000"}],
            "excluded": {}, "counts": {}, "reads": {}, "plans_issued": 1, "plans": [PID],
            "withheld": {}, "planned_before": {}}


def scene(tmp_path, mark=None, **over):
    f = v3_fiche(**over)
    f["follow"] = dict(f["follow"], observations=3, median_interval_s="1.0", max_interval_s="1.5")
    sc = Scene(tmp_path, f)
    from tests.profile_scene import set_profile
    set_profile(sc.root, f["reference_capital_usd"])
    (sc.root / "scans").mkdir(parents=True, exist_ok=True)
    (sc.root / "scans" / f"scan-{f['scan_id']}.json").write_text(json.dumps(detection(f)))
    sc.service.fermer()
    sc.service = S.Service({"jeton": JETON, "chat": CHAT, "approbateur": CHAT,
                            "repertoire": str(sc.approval), "momentum": str(sc.root)},
                           transport=sc.double, now=lambda: utc(sc.t))
    if mark is not None:
        price(sc, mark)
    return sc


def price(sc, mark):
    rec.write_heartbeat(sc.root, at_ms=sc.t * 1000, connected=True, followed=1, pid=os.getpid(),
                        marks={"COINA": (mark, sc.t * 1000 - 2000)})


def test_the_detection_sends_one_list_that_says_no_order_can_be_sent(tmp_path):
    """No Testnet trader runs here: the list is a list of recommendations,
    and says so before any action (Vincent, 2026-10-02, the HBAR card)."""
    sc = scene(tmp_path)
    sc.run()
    [text] = sc.texts()
    assert text.startswith("<b>Momentum Breakout · 4h close · 02:00 Paris</b>")
    assert "⛔ Recommendations only: no order can be sent (Testnet orders are off)." in text
    #: the RR at the detection's mark 3.450, then three of the strategy's indicators
    assert "<b>COINA</b> · RR 0.6 · vs BTC +19.0 pts · ADX 28 · OI 72h +6 %" in text
    assert "<i>" not in text


CARD = """<b>#1 COINA · 🟢 Long</b> · recommendation
⏰ Valid until <b>Sun 4 Oct, 02:00</b>
<b>⛔ No order can be sent: Testnet orders are off.</b>

Price <b>3.4500</b> · 02:00 · Mainnet
Entry <b>≤ 3.5333</b>
Stop loss <b>3.1800</b> · −7.8 %
Target <b>3.6200</b> · weekly swing high · sell all
RR <b>0.6</b> · from the detection price 3.4500
Size <b>≈ 370.37 COINA</b> · $1,278
Risk <b>−$100.00</b> at 3.4500 (1 % of $10,000)"""


def test_a_recommendation_s_card_is_short_and_has_no_button(tmp_path):
    sc = scene(tmp_path, mark="3.450")
    sc.run()
    sc.open(PID)
    card = sc.double.envoyes[sc.card(PID)]
    assert card["text"] == CARD
    assert card["reply_markup"] is None              # no « Approve trade » without an order


def test_approving_a_recommendation_is_refused_and_writes_nothing(tmp_path):
    sc = scene(tmp_path, mark="3.450")
    sc.run()
    out = sc.press("a", PID)
    assert out["reponse"] == ("Recommendation only: no order can be sent "
                              "(Testnet orders are off).")
    assert not sc.lines("decisions.jsonl")


def test_once_the_target_was_reached_the_plan_stays_closed_and_its_card_folds(tmp_path):
    sc = scene(tmp_path, mark="3.45")
    sc.run()
    sc.open(PID)
    sc.store.update(PID, lambda f: {**f, "entry_window": {
        **f["entry_window"], "state": "target reached", "closed_at": "2026-10-02T00:00:45.000Z",
        "closed_price": "3.62", "target_reached_at": "2026-10-02T00:00:45.000Z"}})
    sc.t += 60
    out = sc.run()
    assert out["closed_entries"] == [PID]
    assert sc.double.envoyes[sc.card(PID)]["text"].startswith("<b>#1 COINA · closed 02:00</b>")
    assert "· closed" in sc.double.envoyes[sc.fiche(PID)["approval"]["message_id"]]["text"]


def test_a_rules_v2_proposal_has_no_entry_bounds():
    assert rendering.refus_d_entree(proposee(), prix=None, fenetre=None) is None
