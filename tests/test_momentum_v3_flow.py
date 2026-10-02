"""Rules v3 in Telegram: the conditional plan sent before the move — the
detection's list, the card built from the plan's fiche (entry level, zone,
stop under the higher low, Target, R to it at the entry and now), Approve
possible before the cross and refused at the press outside the bounds,
and the card folded once the plan closed for good.

The plan is `tests/momentum_v3_example.py`: entry above 3.500, zone up to
3.5333 (the 10 % stop limit), stop 3.180, Target 3.620 (+0.38R)."""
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
            "candidates": [{"coin": "COINA", "rank": 1, "state": "plan",
                            "facts": {"close": "3.420", "structure": {"entry": "3.500"}},
                            "oi_now": "1061000", "oi_d1": "980000"}],
            "excluded": {}, "counts": {}, "reads": {}, "plans_issued": 1, "plans": [PID],
            "withheld": {}, "planned_before": {}}


def scene(tmp_path, mark=None, **over):
    f = v3_fiche(**over)
    f["follow"] = dict(f["follow"], observations=3, median_interval_s="1.0", max_interval_s="1.5")
    sc = Scene(tmp_path, f)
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


def test_the_detection_sends_one_list_with_its_three_indicators(tmp_path):
    sc = scene(tmp_path)
    sc.run()
    [text] = sc.texts()
    assert text.startswith("<b>Momentum Breakout · 4h close · 02:00 Paris</b>")
    assert "<b>COINA</b> · to entry +2.3 % · Target +0.38R · ΔOI 24h +8 %" in text


CARD = """<b>#1 COINA · LONG · conditional entry</b>
⏰ Valid until <b>Sun 4 Oct, 02:00</b>

Price now <b>3.450</b> at 02:00:49 · 1.43 % under the entry
Entry above <b>3.500</b> · the 4h pivot high of Wed 30 Sep, 22:00 · valid up to 3.5333 (convention: lower of the entry + 0.5R and the 10 % stop limit; here 10 % stop limit)
SL <b>3.180</b> · under the higher low 3.1801 of Thu 1 Oct, 10:00 (−9.14 % from the entry)
Risk −$75 · 0.75 % of capital
🎯 Target <b>3.620</b> · weekly swing high, 9 Sep 2026 · sell a third there (recommended)
R to the Target: +0.38R at the entry 3.500 · +0.25R at the zone's top 3.5333 · fees ≈ 0.01R at the entry
Before it: 3.550 previous week low (a former support, not a resistance)
+2R <b>4.140</b>: trailing stop starts on the rest, nothing sold there · exit at the stop, no time limit
No order is placed: approving records your decision; you enter by hand above 3.500 and declare your fill.
Mainnet risk if approved — an estimate at the stops, not a maximum loss: positions 0.00 % · approved plans waiting 0.75 % (this one included) · COINA 0.75 % · all 0.75 %
Alert benchmarks 1.5 % per instrument, 3 % overall: not reached.

<b>Structure (4h)</b>
Pivot high 3.500 · higher low 3.1801 above the leg's low 3.050 · last close 3.420, under the entry

<b>Context (Daily)</b>
Close &gt; EMA 50 (3.02) · RSI 64 · ADX 28 · beats BTC by +19.0 pts 7 d

<b>Market</b>
Vol 24 h $41.2M · price 24 h +6 % · 7 d +21 %

<b>Perpetual</b>
OI 72 h +6 % (filter: rising) · funding 0.004 %/h"""


def test_the_card_is_built_from_the_plan_s_fiche(tmp_path):
    sc = scene(tmp_path, mark="3.450")
    sc.run()
    sc.open(PID)
    assert sc.double.envoyes[sc.card(PID)]["text"] == CARD


def test_approve_before_the_cross_asks_for_confirmation_and_is_recorded(tmp_path):
    sc = scene(tmp_path, mark="3.450")
    sc.run()
    assert sc.press("a", PID)["verdict"] == "confirmation_demandee"
    assert sc.press("c", PID)["verdict"] == "approuvée"


def test_approve_is_refused_above_the_entry_zone(tmp_path):
    sc = scene(tmp_path, mark="3.60")
    sc.run()
    out = sc.press("a", PID)
    assert out["condition"] == "entree" and "above the entry zone's top 3.5333" in out["reponse"]
    assert not sc.lines("decisions.jsonl")


def test_approve_is_refused_at_the_target(tmp_path):
    sc = scene(tmp_path, mark="3.625")
    sc.run()
    assert sc.press("a", PID)["reponse"].startswith("Target 3.620 reached")


def test_confirm_is_refused_if_the_price_reached_the_stop_after_approve(tmp_path):
    sc = scene(tmp_path, mark="3.450")
    sc.run()
    sc.press("a", PID)
    price(sc, "3.17")
    out = sc.press("c", PID)
    assert out["condition"] == "entree" and "at or under the stop" in out["reponse"]
    assert not sc.lines("decisions.jsonl")


def test_approve_is_refused_without_a_current_price(tmp_path):
    sc = scene(tmp_path)
    sc.run()
    assert sc.press("a", PID)["reponse"].startswith("No current price")


def test_once_the_target_was_reached_the_plan_stays_closed_and_its_card_folds(tmp_path):
    sc = scene(tmp_path, mark="3.45")
    sc.run()
    sc.open(PID)
    sc.store.update(PID, lambda f: {**f, "entry_window": {
        **f["entry_window"], "state": "target reached", "closed_at": "2026-10-02T00:00:45.000Z",
        "closed_price": "3.62", "target_reached_at": "2026-10-02T00:00:45.000Z"}})
    #: back under the Target: still closed for good
    assert sc.press("a", PID)["reponse"] == \
        "Closed: the Target was reached: the occasion is closed for good."
    sc.t += 60
    out = sc.run()
    assert out["closed_entries"] == [PID]
    assert sc.double.envoyes[sc.card(PID)]["text"].startswith("<b>#1 COINA · closed 02:00</b>")
    assert "· closed" in sc.double.envoyes[sc.fiche(PID)["approval"]["message_id"]]["text"]


def test_a_rules_v2_proposal_has_no_entry_bounds():
    assert rendering.refus_d_entree(proposee(), prix=None, fenetre=None) is None
