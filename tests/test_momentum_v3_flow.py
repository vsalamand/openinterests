"""Rules v3 in Telegram: the detection's list, the card with its pivot, its
current price and its maximum price, Approve refused at the press outside
those bounds, and the card folded once the entry closed at the pivot.

The plan is `tests/momentum_v3_example.py`: plan price 3.500 read at
2026-10-02 00:00:31 UTC (02:00:31 Paris), stop 3.180, pivot 3.400, maximum
price 3.5333 (the 10 % stop limit)."""
from __future__ import annotations

import json
import os
from decimal import Decimal

from openinterests.research.momentum_breakout import record as rec, telegram as tg
from openinterests.research.machine.l4 import service as S
from openinterests.research.paper.model import utc
from tests.momentum_v3_example import v3_fiche
from tests.test_momentum_notify import CHAT, JETON, Scene

PID = "mbs-h4-2026-10-02T00-COINA"


def detection(f):
    return {"scan_id": f["scan_id"], "session": "4h", "rules_version": 3,
            "label": "4h close · Fri 2 Oct, 00:00 UTC (02:00 Paris)",
            "decision_ms": rec.ms(f["scan_at"]), "signal_close_ms": rec.ms(f["signal"]["close_at"]),
            "universe": 330,
            "candidates": [{"coin": "COINA", "rank": 1, "state": "plan",
                            "signal": {"close": "3.480", "level": "3.400"},
                            "volume_bounds": ["2.4", "2.6"], "oi_now": "1061000",
                            "oi_d1": "980000"}],
            "excluded": {}, "counts": {}, "reads": {}, "plans_issued": 1, "plans": [PID],
            "withheld": {}}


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
    assert "<b>COINA</b> · 4h vol 2.5× · +2 % above pivot · ΔOI 24h +8 %" in text
    assert "4h vol: breakout 4h candle vs the 20 before" in text


CARD = """<b>#1 COINA · LONG</b>
⏰ Valid until <b>Sun 4 Oct, 02:00</b>

Price now <b>3.512</b> at 02:00:49 · +0.34 % vs plan price
Plan price <b>3.500</b> read at 02:00:31 · not your execution price
Valid up to <b>3.5333</b> (convention: lower of plan price + 0.5R and the 10 % stop limit; here 10 % stop limit)
Pivot <b>3.400</b> · a return there closes this entry
SL <b>3.180</b> (−9.14 %)
Risk −$75 · 0.75 % of capital
🎯 Target <b>3.620</b> · weekly swing high, 9 Sep 2026 · +0.38R from plan price · sell a third there (recommended)
+2R <b>4.140</b>: trailing stop starts on the rest, nothing sold there · exit at the stop, no time limit

<b>Signal</b>
4h close 3.480 &gt; pivot 3.400 (+2 %) · volume 2.5× · body 82 % · upper wick 7 %

<b>Context (Daily)</b>
Close &gt; EMA 50 (3.02) · RSI 64 · ADX 28 · beats BTC by +19.0 pts 7 d

<b>Market</b>
Vol 24 h $41.2M · price 24 h +6 % · 7 d +21 %

<b>Perpetual</b>
OI 72 h +6 % (filter: rising) · funding 0.004 %/h"""


def test_the_card_shows_the_pivot_the_current_price_and_the_maximum_price(tmp_path):
    sc = scene(tmp_path, mark="3.512")
    sc.run()
    sc.open(PID)
    assert sc.double.envoyes[sc.card(PID)]["text"] == CARD


def test_approve_within_the_bounds_asks_for_confirmation_and_is_recorded(tmp_path):
    sc = scene(tmp_path, mark="3.512")
    sc.run()
    assert sc.press("a", PID)["verdict"] == "confirmation_demandee"
    assert sc.press("c", PID)["verdict"] == "approuvée"


def test_approve_is_refused_above_the_maximum_price(tmp_path):
    sc = scene(tmp_path, mark="3.60")
    sc.run()
    out = sc.press("a", PID)
    assert out["condition"] == "entree" and "above the maximum 3.5333" in out["reponse"]
    assert not sc.lines("decisions.jsonl")
    assert "⚠️ Price 3.60 is above the maximum 3.5333" in sc.double.envoyes[sc.card(PID)]["text"]


def test_confirm_is_refused_if_the_price_left_the_bounds_after_approve(tmp_path):
    sc = scene(tmp_path, mark="3.512")
    sc.run()
    sc.press("a", PID)
    price(sc, "3.40")
    out = sc.press("c", PID)
    assert out["condition"] == "entree" and out["reponse"] == tg.ENTRY_CLOSED
    assert not sc.lines("decisions.jsonl")


def test_approve_is_refused_without_a_current_price(tmp_path):
    sc = scene(tmp_path)
    sc.run()
    assert sc.press("a", PID)["reponse"].startswith("No current price")


def test_a_closed_entry_refuses_approve_even_above_the_pivot_and_folds_the_card(tmp_path):
    sc = scene(tmp_path, mark="3.45")
    sc.run()
    sc.open(PID)
    sc.store.update(PID, lambda f: {**f, "entry_window": {
        **f["entry_window"], "state": "closed", "closed_at": "2026-10-02T00:00:45.000Z",
        "closed_price": "3.40"}})
    assert sc.press("a", PID)["reponse"] == tg.ENTRY_CLOSED
    sc.t += 60
    out = sc.run()
    assert out["closed_entries"] == [PID]
    card = sc.double.envoyes[sc.card(PID)]
    assert card["text"].startswith("<b>#1 COINA · entry closed 02:00</b>")
    assert "· entry closed at the pivot" in sc.double.envoyes[sc.fiche(PID)["approval"]["message_id"]]["text"]
    #: Rejecting stays possible; nothing is recorded by the closure itself.
    assert not sc.lines("decisions.jsonl")


def test_a_rules_v2_card_is_unchanged_by_the_bounds():
    from tests.test_momentum_notify import plan
    assert tg.entry_state(tg.view_from_fiche(plan()), None, None) is None


def test_approve_is_refused_once_the_price_has_reached_the_target(tmp_path):
    """A complete plan has its Target ahead (Vincent, 2026-10-02): at or
    above it, the plan's sale is behind; the entry is refused like a price
    above the maximum. Here the Target 3.520 lies under the maximum 3.5333."""
    sc = scene(tmp_path, mark="3.525", target={
        "price": "3.520", "kind": "previous week high", "level_at": "2026-09-28T00:00:00.000Z",
        "source": "Hyperliquid Daily candles", "share": "1/3", "r_from_plan": "0.06",
        "anchors": None})
    sc.run()
    out = sc.press("a", PID)
    assert out["condition"] == "entree" and "Target 3.520 already reached" in out["reponse"]
