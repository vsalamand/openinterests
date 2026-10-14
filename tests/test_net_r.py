"""THE NET R OF AN EXECUTED TRADE — the swing product mandate, revision 4, lot 4, « La définition du R ».

Written before the change. R net = (proceeds of the exits − cost of the entries − the fills' fees − the funding
really paid, read by Hyperliquid's `userFunding` between the first entry fill and the last exit fill, signed)
÷ (filled quantity × |average fill − initial stop|). A short reads the same formula with its stop above. An exit
in several fills sums them all. An open position shows its accrued funding (`cumFunding.sinceOpen`) and a
provisional R. Funding unread is never zero: the net is then unknown.

The figures are derived by hand.
"""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.momentum_breakout import testnet as tn


def fill(side, px, sz, fee, t, coin="WLD"):
    return {"coin": coin, "side": side, "px": px, "sz": sz, "fee": fee, "time": t}


def funding(t, usdc, coin="WLD"):
    return {"time": t, "delta": {"type": "funding", "coin": coin, "usdc": usdc}}


#: A LONG, entered in two fills and exited in two: 100 at 10 then 100 at 12 (average 11), out 150 at 13 then 50 at
#: 14; stop 9. Cost 2 200, proceeds 2 650, fees 1 + 1 + 1 + 1 = 4 → 446 after fees. Risk 200 × (11 − 9) = 400.
LONG = [fill("B", "10", "100", "1", 1_000), fill("B", "12", "100", "1", 1_100),
        fill("A", "13", "150", "1", 9_000), fill("A", "14", "50", "1", 9_500)]


def test_funding_paid_counts_only_the_trade_s_coin_between_its_first_entry_and_its_last_exit():
    events = [funding(900, "-5"),                       # before the first entry fill: another trade's
              funding(1_000, "-1"), funding(5_000, "-2.5"), funding(9_500, "-0.5"),
              funding(5_000, "-7", coin="ALGO"),          # another coin
              funding(9_501, "-9")]                       # after the last exit fill
    assert tn.funding_between(events, "WLD", 1_000, 9_500) == D("-4")


def test_net_r_of_a_long_in_several_fills_subtracts_fees_and_the_funding_really_paid():
    res = tn.net_result(LONG, [funding(5_000, "-6")], coin="WLD", stop="9")
    assert res["avg_entry"] == D("11") and res["avg_exit"] == D("13.25")
    assert res["pnl_usd"] == D("446.00")                 # the fills' result, fees included
    assert res["funding_usd"] == D("-6.00")
    assert res["net_usd"] == D("440.00")
    assert res["risk_usd"] == D("400.00")
    assert res["r_net"] == D("1.10")                      # 440 ÷ 400


def test_funding_received_raises_the_net():
    res = tn.net_result(LONG, [funding(5_000, "2")], coin="WLD", stop="9")
    assert res["net_usd"] == D("448.00") and res["r_net"] == D("1.12")


def test_a_short_reads_the_same_formula_with_its_stop_above():
    #: sold 100 at 20, bought back 100 at 18; stop 21; fees 0.5 + 0.5; funding received 1. Proceeds 2 000, cost 1 800
    #: → 199 after fees, 200 net; risk 100 × (21 − 20) = 100 → +2.00R
    fills = [fill("A", "20", "100", "0.5", 1_000, "PYTH"), fill("B", "18", "100", "0.5", 3_000, "PYTH")]
    res = tn.net_result(fills, [funding(2_000, "1", "PYTH")], coin="PYTH", stop="21", short=True)
    assert res["pnl_usd"] == D("199.00") and res["net_usd"] == D("200.00") and res["r_net"] == D("2.00")


def test_the_denominator_is_the_filled_quantity_at_the_average_fill_never_the_planned_one():
    #: a partial fill: 40 filled of a planned 100, at 10.5; stop 10 → risk 40 × 0.5 = 20
    fills = [fill("B", "10.5", "40", "0", 1_000), fill("A", "11", "40", "0", 2_000)]
    res = tn.net_result(fills, [], coin="WLD", stop="10")
    assert res["risk_usd"] == D("20.00") and res["net_usd"] == D("20.00") and res["r_net"] == D("1.00")


def test_funding_unread_is_never_zero_the_net_is_unknown():
    res = tn.net_result(LONG, None, coin="WLD", stop="9")
    assert res["pnl_usd"] == D("446.00")
    assert res["funding_usd"] is None and res["net_usd"] is None and res["r_net"] is None


def test_no_funding_hour_inside_the_trade_is_a_zero_read_not_an_unknown():
    res = tn.net_result(LONG, [funding(20_000, "-3")], coin="WLD", stop="9")
    assert res["funding_usd"] == D("0.00") and res["net_usd"] == D("446.00")


def test_the_gross_result_is_unchanged_for_the_existing_readers():
    assert tn.result(LONG, stop="9")["pnl_usd"] == tn.net_result(LONG, [], coin="WLD", stop="9")["pnl_usd"]


def test_an_open_position_shows_its_accrued_funding_and_a_provisional_r():
    #: Hyperliquid's `cumFunding.sinceOpen` is what the position paid: +0.03 paid → −0.03; unrealized +6.27,
    #: entry fees 0.05 → +6.19 provisional; risk 5 → +1.24R
    got = tn.provisional(unrealized="6.27", since_open="0.03", entry_fees="0.05", risk="5")
    assert got == {"funding_usd": D("-0.03"), "pnl_usd": D("6.19"), "r": D("1.24")}


def test_a_short_s_received_funding_is_a_gain():
    got = tn.provisional(unrealized="6.84", since_open="-0.06", entry_fees="0.10", risk="10")
    assert got["funding_usd"] == D("0.06") and got["pnl_usd"] == D("6.80") and got["r"] == D("0.68")


def test_a_provisional_r_without_its_funding_or_its_fees_is_unknown():
    assert tn.provisional(unrealized="6.27", since_open=None, entry_fees="0.05", risk="5")["r"] is None
    assert tn.provisional(unrealized="6.27", since_open="0.03", entry_fees=None, risk="5")["r"] is None
