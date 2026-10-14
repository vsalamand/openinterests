"""THE JOURNAL AND PERFORMANCE, PER STRATEGY AND FOR THE PORTFOLIO — the swing product mandate, revision 4, lot 4.

Written before the change. Net R and dollars after fills, fees and funding, in two readings never summed: the trades
executed, and the reference plans followed; the number of trades beside every total. A strategy's total is the sum
of its closed trades; the portfolio's, the sum of the strategies. A trade whose net is unknown counts as unknown,
never as zero. The figures are derived by hand.
"""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.momentum_breakout import ledger


def t(strategy, usd, r):
    return {"strategy": strategy, "usd": None if usd is None else D(usd), "r": None if r is None else D(r)}


EXECUTED = [t("Ttttt", "-5.53", "-1.29"), t("Ttttt", "-5.01", "-1.03"), t("Ttttt", "-1.88", "-0.38"),
            t("Momentum Breakout Swing", "-4.52", "-0.93")]


def test_a_strategy_s_total_is_the_sum_of_its_closed_trades_with_their_count():
    got = ledger.totals(EXECUTED)
    assert got["by_strategy"]["Ttttt"] == {"usd": D("-12.42"), "r": D("-2.70"), "n": 3, "unknown": 0, "won": 0}
    assert got["by_strategy"]["Momentum Breakout Swing"]["n"] == 1


def test_the_portfolio_s_total_is_the_sum_of_the_strategies():
    got = ledger.totals(EXECUTED)
    assert got["portfolio"] == {"usd": D("-16.94"), "r": D("-3.63"), "n": 4, "unknown": 0, "won": 0}
    s = got["by_strategy"].values()
    assert got["portfolio"]["usd"] == sum((x["usd"] for x in s), D(0))


def test_an_unknown_net_is_counted_apart_never_as_zero():
    got = ledger.totals([*EXECUTED, t("Ttttt", None, None)])
    assert got["by_strategy"]["Ttttt"]["n"] == 4 and got["by_strategy"]["Ttttt"]["unknown"] == 1
    assert got["by_strategy"]["Ttttt"]["usd"] == D("-12.42")
    only_unknown = ledger.totals([t("Ttttt", None, None)])
    assert only_unknown["portfolio"]["usd"] is None and only_unknown["portfolio"]["n"] == 1


def test_the_two_readings_are_never_summed():
    got = ledger.readings(executed=EXECUTED, reference=[t("Momentum Breakout Swing", "3.10", "0.62")])
    assert set(got) == {"executed", "reference"}
    assert got["executed"]["portfolio"]["usd"] == D("-16.94")
    assert got["reference"]["portfolio"]["usd"] == D("3.10")
    assert got["reference"]["by_strategy"].get("Ttttt") is None


def test_the_words_put_the_count_beside_every_total():
    assert ledger.count_text({"usd": D("-12.42"), "r": D("-2.70"), "n": 3, "unknown": 0}, "trade") == "3 trades · −2.7R"
    assert ledger.count_text({"usd": D("1"), "r": D("0.2"), "n": 1, "unknown": 1}, "plan") == "1 plan · +0.2R · 1 unknown"
    assert ledger.count_text({"usd": None, "r": None, "n": 0, "unknown": 0}, "plan") == "0 plans"
