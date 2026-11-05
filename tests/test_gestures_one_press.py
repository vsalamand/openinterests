"""A GESTURE'S ONE PRESS CHECKS ITS POSITION, AND A STOP MOVED LEAVES ONE STOP (manual trade mandate §0octies, C).

Move stop, Move Target and Reduce: the price or the part is chosen, the block shows what follows, and one press sends
it — checked again at the press: the price on its side of the price now, the position as it was shown, the part. A
position changed since (a fill, say) sends nothing; its new figures are shown and the next press sends. A stop moved
while the limit still fills leaves no other stop at the former price: the entry's attached stop is cancelled once the
trader's own stop at the new price is accepted."""
from __future__ import annotations

from decimal import Decimal as D

from tests.test_asset_page import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _cycle(s, n=2):
    """The trader's own pace (11 s a cycle); the scene's Testnet authorisation lasts two minutes."""
    for _ in range(n):
        s.tn.cycle()


def _partly(s, qty="100"):
    """A limit for 250 AVAX at $10.200, stop $10.000, Target $12.000, `qty` of it filled."""
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    q = s.desk.asset("AVAX")["figures"]["quote"]
    assert s.desk.place("AVAX", q["id"])["ok"]
    _cycle(s)
    entry = s.entries()[-1]
    s.tn.book.fill_part(entry["cloid"], D(qty), D("10.2"))
    _cycle(s)
    return s.desk.asset("AVAX")["plan_id"], entry


def _stops(s):
    return sorted((D(str(o["trigger"])), D(str(o["sz"]))) for o in s.tn.book.resting.values()
                  if o["coin"] == "AVAX" and o["trigger"] is not None)


def _requests(s):
    from openinterests.research.machine.l4 import registry
    return [l for l in registry.read(s.desk._moves_path()).get("lines", ())]


def test_a_position_changed_after_the_choice_sends_nothing_then_the_next_press_sends(tmp_path, sdk_types):
    from openinterests.research.momentum_breakout import web_decide
    s = scene(tmp_path)
    plan_id, entry = _partly(s)
    assert s.desk.move(plan_id, "move_stop", "10.1")["ok"]          # chosen on 100 AVAX held
    s.tn.book.fill_part(entry["cloid"], D("50"), D("10.2"))         # 150 held now
    _cycle(s)
    got = s.desk.move(plan_id, "move_confirm")
    assert got["ok"] is False and got["say"] == web_decide.NEW_FIGURES
    assert _requests(s) == []                                       # nothing written, nothing sent
    assert s.desk.move(plan_id, "move_confirm")["ok"]               # the new figures shown: this press sends
    assert [r["stop"] for r in _requests(s)] == ["10.1"]


def test_a_stop_moved_while_the_limit_fills_leaves_one_stop_at_the_new_price(tmp_path, sdk_types):
    s = scene(tmp_path)
    plan_id, entry = _partly(s)
    assert {p for p, _ in _stops(s)} == {D("10")}                   # the attached stop and the trader's, at $10
    assert s.desk.move(plan_id, "move_stop", "10.1")["ok"]
    assert s.desk.move(plan_id, "move_confirm")["ok"]
    _cycle(s)
    assert _stops(s) == [(D("10.1"), D("100"))]                     # one stop, the new price, the part held
    s.fill_at("10.2", cycles=2)                                    # the rest fills
    assert _stops(s) == [(D("10.1"), D("250"))]                     # still one, resized on the position
