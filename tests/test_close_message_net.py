"""THE TELEGRAM CLOSE MESSAGE, NET — Vincent, 2026-10-14 (« ok sur tout »), swing product mandate lot 4: the result
after the fills, their fees and the funding really paid (`userFunding` between the first entry fill and the last exit
fill), replacing « funding apart »; « — » when the funding is unread, never the gross. Written before the change."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.momentum_breakout import testnet as tn

from tests.test_momentum_testnet_trader import TN
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the SDK types the trader signs with

FILLS = [{"side": "B", "px": "0.10532", "sz": "442", "fee": "0.0209", "time": 1_000},
         {"side": "A", "px": "0.13096", "sz": "147", "fee": "0.0087", "time": 9_000},
         {"side": "A", "px": "0.12410", "sz": "295", "fee": "0.0165", "time": 9_500}]


def funding(t, usdc):
    return {"time": t, "delta": {"type": "funding", "coin": "HBAR", "usdc": usdc}}


def test_the_close_message_is_net_of_fees_and_the_funding_really_paid():
    #: fills +9.32 gross, fees 0.0461 → +9.26 after fees; funding −0.12 paid → +9.14 net
    res = tn.net_result(FILLS, [funding(5_000, "-0.12")], coin="HBAR", stop="0.10161")
    text = tn.exited(1, "HBAR", reason="trailing stop", res=res)
    assert "Net <b>+$9.14</b> · <b>+5.6R</b> · fees −$0.05 · funding −$0.12" in text
    assert "funding apart" not in text and "Result" not in text


def test_funding_unread_leaves_the_net_a_dash_never_the_gross():
    res = tn.net_result(FILLS, None, coin="HBAR", stop="0.10161")
    text = tn.exited(1, "HBAR", reason="trailing stop", res=res)
    assert "Net <b>—</b> · fees −$0.05 · funding —" in text and "+$9.26" not in text


def test_the_trader_reads_the_funding_and_says_the_net_at_the_close(tmp_path, sdk_types):
    tn_ = TN(tmp_path)
    tn_.notify()
    tn_.confirm()
    tn_.cycle(dt=2)
    tn_.cycle(dt=11)
    #: an hour of funding paid while the position is held, and another coin's, ignored
    tn_.book.funding = [{"time": tn_.book.t, "delta": {"type": "funding", "coin": c, "usdc": "-0.25"}}
                        for c in ("COINA", "COINB")]
    tn_.tick("3.05")                                   # through the stop
    for _ in range(3):
        tn_.cycle(dt=11)
    [closed] = tn_.log("closed")
    assert closed["funding_usd"] == "-0.25"
    assert D(closed["net_usd"]) == D(closed["pnl_usd"]) - D("0.25")
    assert any("Net <b>" in t and "funding −$0.25" in t for t in tn_.sent + [e[1] for e in tn_.edits])
