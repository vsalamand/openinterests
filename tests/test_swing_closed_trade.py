"""THE CLOSED TRADE'S EXECUTION — LOT 3 (swing trader experience mandate §1, §2): Signal, Limit and Fill, and the two
measures over the initial risk, « positive = better for the trader »; a signal not recorded (before lot 3) reads « — »."""
from __future__ import annotations

import re
from decimal import Decimal as D

from openinterests.research.momentum_breakout import trade_view
from openinterests.app import trades


def plan(short=False, signal="100"):
    f = {"approval": {"intention_id": "i"}, "initial_stop": "110" if short else "90",
         "rec_signal": {"signal_price": signal} if signal else {}}
    if short:
        f["side"] = "short"
        f["direction"] = "short"
    return f


def test_a_long_and_a_short_read_their_measures_signed_for_the_trader(monkeypatch):
    monkeypatch.setattr(trades.ui, "is_short", lambda f: f.get("side") == "short")
    s = {"i": {"limit": "101", "entry": {"avg": "100.5"}}}
    got = trades.entry_execution(plan(), s)                     # long: paid 1 over the signal, 0.5 under its limit
    assert (got["since_signal"], got["limit_fill"]) == (D(-1) / D("10.5"), D("0.5") / D("10.5"))
    assert (got["signal"], got["limit"], got["fill"]) == ("100", "101", "100.5")
    s = {"i": {"limit": "99", "entry": {"avg": "99.5"}}}
    got = trades.entry_execution(plan(short=True), s)          # short: sold 1 under the signal, 0.5 over its limit
    assert (got["since_signal"], got["limit_fill"]) == (D(-1) / D("10.5"), D("0.5") / D("10.5"))


def test_the_row_reads_signal_limit_fill_and_the_two_measures_and_a_missing_signal_reads_a_dash(monkeypatch):
    monkeypatch.setattr(trades.ui, "is_short", lambda f: False)
    text = lambda html: " ".join(re.sub(r"<[^>]+>", " ", html).split())  # noqa: E731
    row = text(trade_view._execution_row(trades.entry_execution(plan(), {"i": {"limit": "101", "entry": {"avg": "100.5"}}})))
    assert row == "Signal $100.00 since signal −0.10R Limit → Fill $101.00 → $100.50 +0.05R", row
    row = text(trade_view._execution_row(trades.entry_execution(plan(signal=None),
                                                               {"i": {"limit": "101", "entry": {"avg": "100.5"}}})))
    assert row.startswith("Signal — since signal — Limit → Fill"), row
    assert trade_view._execution_row(None) == ""
