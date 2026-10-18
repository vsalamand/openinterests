"""THE TRADE'S MESSAGE FOLLOWS THE GESTURES — LOT 4 (swing trader experience mandate §2): after a Move stop or a Move
Target, Telegram's one message of the trade is edited with the new level, never a second message."""
from __future__ import annotations

from openinterests.research.momentum_breakout import moves as mv
from tests.test_momentum_testnet_trader import opened
from tests.test_swing_target_reduce import ask
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_a_moved_stop_and_a_moved_target_edit_the_trade_s_one_message(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.cycle()
    sent = len(tn.sent)
    ask(tn, mv.STOP_MOVE, stop="3.30")
    for _ in range(2):
        tn.cycle()
    assert any("3.3" in text for _mid, text in tn.edits[-3:]), tn.edits[-3:]
    #: the risk said is the moved stop's: 361 × (3.45 − 3.30)
    assert "risk <b>−$54.15</b>" in tn.edits[-1][1], tn.edits[-1][1]
    ask(tn, mv.TARGET_MOVE, target="3.80")
    for _ in range(3):
        tn.cycle()
    assert any("3.8" in text for _mid, text in tn.edits[-3:]), tn.edits[-3:]
    assert len(tn.sent) == sent                                  # edited, never a new message
