"""THE TELEGRAM CLOSE MESSAGE, NET AS HISTORY SAYS IT — Vincent, 2026-11-13 (« Telegram aligné sur D2 : oui. Même
définition du résultat et du R que dans History ; funding présenté séparément, avec son signe »): the fills' result after
their fees (Σ closedPnl − Σ fee), its R on the initial risk; the funding really paid said apart, signed, « — » unread.
It replaces the net with funding of 2026-10-14."""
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


def test_the_close_message_says_history_s_net_and_r_its_funding_apart_and_signed():
    #: fills +9.31 gross, fees 0.0461 → +9.26 after fees, History's net; R on 442 × |0.10532 − 0.10161| = 1.64 → +5.6R;
    #: the funding paid, −0.12, said apart — never added
    res = tn.net_result(FILLS, [funding(5_000, "-0.12")], coin="HBAR", stop="0.10161")
    text = tn.exited(1, "HBAR", reason="trailing stop", res=res)
    assert "Net <b>+$9.26</b> · <b>+5.6R</b> · fees −$0.05 · funding −$0.12" in text
    assert "+$9.14" not in text and "funding apart" not in text and "Result" not in text


def test_funding_unread_leaves_the_net_and_says_the_funding_a_dash():
    res = tn.net_result(FILLS, None, coin="HBAR", stop="0.10161")
    text = tn.exited(1, "HBAR", reason="trailing stop", res=res)
    assert "Net <b>+$9.26</b> · <b>+5.6R</b> · fees −$0.05 · funding —" in text


def test_the_close_message_and_history_say_the_same_net_and_r():
    """One closed trade, one net and one R (D2): the message's and History's, from the same fills."""
    from openinterests.app import asset_page
    from openinterests.research.momentum_breakout import history_figures as hf
    fills = [dict(f, coin="HBAR", startPosition=s, closedPnl=c, dir="Open Long" if f["side"] == "B" else "Close Long",
                  tid=i) for i, (f, s, c) in enumerate(zip(FILLS, ("0", "442", "295"),
                                                          ("0", "3.76908", "5.5401")))]
    res = tn.net_result(FILLS, [funding(5_000, "-0.12")], coin="HBAR", stop="0.10161")
    [row] = asset_page.history_rows(hf.round_trips(fills), [("HBAR", 9_500, 1, None, res["risk_usd"])], "HBAR")
    text = tn.exited(1, "HBAR", reason="trailing stop", res=res)
    assert f"Net <b>{row['net']}</b> · <b>{row['r']}</b>" in text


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
