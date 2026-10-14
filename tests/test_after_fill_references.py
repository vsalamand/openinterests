"""LOT 6B, PINNED (Vincent, 2026-10-14: the revision 2 rules, the level vocabulary and the two checks validated): the
trade page's « Exit rule » row of a time exit and of a structural exit before Approve (ZRO, the scene of the Conditions
reference, Daily Open 2.0719 being the real level between its stop and its entry), and the Telegram card's line. A
hold's card and page are today's: their references do not move. The close messages and the incomplete-exit alert are
pinned with the trader's texts (`test_momentum_ux_contract`)."""
from __future__ import annotations

from tests import test_trade_page_conditions_reference as ref
from tests.test_parcours_common import pinned
from tests.test_recommendations_telegram import ETH, SOL, Scene
from tests.test_recommendations_telegram import pinned as pinned_tg
from tests.test_trade_page_v6 import text

TIME = {"kind": "time_exit", "n": 18, "timeframe": "4h"}
THESIS = {"kind": "structural_exit", "timeframe": "4h", "level": "matrix", "name": "Daily Open", "price": "2.0719",
          "side": "below"}
BASE = ref.rec


def _page(tmp_path, monkeypatch, rule):
    monkeypatch.setattr(ref, "rec", lambda *a, **k: dict(BASE(*a, **k), exit_rule=rule))
    return ref._scene(tmp_path)


def test_the_trade_page_of_a_time_exit(tmp_path, monkeypatch):
    page = _page(tmp_path, monkeypatch, TIME)
    t = text(page)
    card = t[t.index("Entry"):t.index("Reading the decision…")]
    assert card[card.index("Target") + 2:card.index("Target") + 4] == ["Exit rule", "18 × 4h"]
    pinned("rec-trade-page-time-exit.html", page, "web")


def test_the_trade_page_of_a_structural_exit(tmp_path, monkeypatch):
    page = _page(tmp_path, monkeypatch, THESIS)
    t = text(page)
    assert t[t.index("Exit rule") + 1] == "4h close < Daily Open 2.0719"
    pinned("rec-trade-page-thesis-exit.html", page, "web")


def _card(tmp_path, rule):
    s = Scene(tmp_path, dict(SOL, exit_rule=rule), ETH)
    s.run()
    s.open("SOL")
    return list(s.double.envoyes.values())[-1]["text"]


def test_the_card_of_a_time_exit(tmp_path):
    card = _card(tmp_path, TIME)
    assert "Exit rule <b>18 × 4h</b>" in card
    pinned_tg("rec-card-time-exit.html", card)


def test_the_card_of_a_structural_exit(tmp_path):
    card = _card(tmp_path, dict(THESIS, price="110.10"))
    assert "Exit rule <b>4h close &lt; Daily Open 110.10</b>" in card
    pinned_tg("rec-card-thesis-exit.html", card)
