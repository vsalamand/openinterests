"""THE CLOSE PATH'S TWO DEFECTS (framing 61 §5.1, S6 and S7; Codex adversarial review, third pass, 2026-11-14).

S6 — `Trader._close` read `now <= _EPS` as « flat »: every Short still held is negative, so a Short whose close could
not complete was said « closing » forever and its exhausted-attempts alert never went. The remaining size is compared
in absolute value, as everywhere else.

S7 — a close refused by us before anything left (`ExecutionRefusal` with no exchange outcome) was counted as one of the
`MAX_CLOSE_ATTEMPTS`: five local refusals exhausted the close without a single order. As the margin close already does
(review of #894), only the closes that left count."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.machine.execution import ExecutionRefusal
from openinterests.research.momentum_breakout import trader as T
from tests.test_close_position_short import ask_close as ask_short_close, short_open
from tests.test_momentum_close_position import ask_close, closes
from tests.test_momentum_testnet_trader import opened
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_a_short_whose_close_cannot_complete_is_said_stalled_and_alerted(tmp_path, monkeypatch, sdk_types):
    s = short_open(tmp_path, monkeypatch)
    s.tn.book.ioc_fraction = D(0)                              # no seller: every close finds nothing
    ask_short_close(s)
    for _ in range(T.MAX_CLOSE_ATTEMPTS + 3):
        s.tn.cycle()
    assert s.tn.held() == -389
    assert len([c for c in s.tn.orders(reduce_only=True) if c["type"] == {"limit": {"tif": "Ioc"}}]) \
        == T.MAX_CLOSE_ATTEMPTS
    [alert] = [t for t in s.tn.sent if "the close is not complete" in t]
    assert alert.startswith("⚠️") and "389" in alert
    assert len(s.tn.stops()) == 1                              # still under its stop


def test_a_close_refused_before_sending_is_not_one_of_the_attempts(tmp_path, sdk_types):
    tn = opened(tmp_path)
    tn.book.ioc_fraction = D(0)
    real = tn.trader.ex.close_position
    refusals = {"left": 3}

    def refused_first(**kw):
        if refusals["left"]:
            refusals["left"] -= 1
            raise ExecutionRefusal("COINA: a reading failed before sending")   # ours: no exchange outcome
        return real(**kw)
    tn.trader.ex.close_position = refused_first
    ask_close(tn)
    for _ in range(T.MAX_CLOSE_ATTEMPTS + 6):
        tn.cycle()
    assert refusals["left"] == 0
    assert len(closes(tn)) == T.MAX_CLOSE_ATTEMPTS             # five closes really left, not two
    assert [t for t in tn.sent if "the close is not complete" in t]
