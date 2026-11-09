"""THE FIGURES OF A HISTORY PERIOD (Portfolio mandate, lot B, §1.4 and §4). Written before the module, on the
Testnet account as Hyperliquid answered on 2026-11-09 18:18:56 UTC (`tests/fixtures/portfolio/`): each period's
result is Hyperliquid's `pnlHistory`; Trades, Fees and Funding bounded by its points; Open P&L change the rest — the
week reconciles to the millionth, 30d and All keep the 0.33 ¢ of the daily funding there —; a deposit is a line,
outside the result; a send to itself is no line; a position opened before the period counts only its change; never
more than a cent between the parts shown and the result shown — then, the rule adopted on 2026-11-09, Open P&L change
shown as the rest, the line adding up exactly; fills that do not reach back to a period's start give no Trades."""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import history_figures as hf

REAL = json.loads((Path(__file__).parent / "fixtures" / "portfolio" / "testnet-2026-11-09.json").read_text())
PORTFOLIO = {"periods": dict(REAL["portfolio"]), "at_ms": REAL["now"], "fresh": True}
FILLS = {"rows": REAL["fills"], "complete_from_ms": None}


def real(period):
    return hf.period_figures(PORTFOLIO, period, FILLS, REAL["funding"], REAL["ledger"],
                             address=REAL["address"])


def test_the_week_reconciles_to_the_millionth():
    f = real("week")
    assert (f["result"], f["trades"], f["fees"], f["funding"]) == (D("14.077391"), D("13.013"), D("0.090438"),
                                                                    D("1.154829"))
    assert abs(f["open_change"]) <= D("0.000001")
    assert (f["from_ms"], f["to_ms"]) == (REAL["portfolio"][1][1]["pnlHistory"][0][0], REAL["portfolio"][1][1][
        "pnlHistory"][-1][0])


@pytest.mark.parametrize("period, result, residual", [("month", "-24.643853", "-0.003328"),
                                                     ("allTime", "-34.041886", "-0.003328")])
def test_the_daily_funding_s_residual_goes_into_open_p_and_l_change(period, result, residual):
    f = real(period)
    assert f["result"] == D(result) and f["open_change"] == D(residual)
    assert f["result"] == f["trades"] - f["fees"] + f["funding"] + f["open_change"]


def test_the_last_24h_are_zero_because_nothing_happened():
    f = real("day")
    assert (f["result"], f["trades"], f["fees"], f["funding"], f["open_change"]) == (0, 0, 0, 0, 0)
    assert f["closed"] == [] and f["transfers"] == []


def test_all_time_s_parts():
    f = real("allTime")
    assert (f["trades"], f["fees"], f["funding"]) == (D("-33.11374"), D("2.132179"), D("1.207361"))


def test_a_deposit_is_a_line_at_the_amount_arrived_and_a_send_to_itself_none():
    assert real("allTime")["transfers"] == [{"time": 1788160858901, "amount": D("999.0"), "type": "internalTransfer",
                                             "label": "Deposit"}]
    assert real("week")["transfers"] == []                          # outside the week


def test_all_starts_at_its_first_event_counted_never_after_a_line_listed():
    f = real("allTime")
    assert f["from_ms"] == 1788160858901 == f["transfers"][0]["time"]           # the deposit, 2026-08-31 07:20 UTC
    assert f["from_ms"] < REAL["portfolio"][3][1]["pnlHistory"][0][0]


@pytest.mark.parametrize("period", list(hf.CHIPS.values()))
def test_the_line_shown_adds_up_exactly_open_p_and_l_change_within_two_cents(period):
    f = real(period)
    s = hf.shown(f)
    assert s["trades"] - s["fees"] + s["funding"] + s["open_change"] == s["result"]
    assert s["result"] == f["result"].quantize(D("0.01")) and abs(s["open_change"] - f["open_change"]) <= D("0.02")


def test_the_rounding_counter_example_adds_up_too():
    f = {"result": D("0.0049"), "trades": D("0.005"), "fees": D("0.0149"), "funding": D("0.005")}
    f["open_change"] = f["result"] - (f["trades"] - f["fees"] + f["funding"])
    s = hf.shown(f)
    assert (s["result"], s["trades"], s["fees"], s["funding"], s["open_change"]) == (0, D("0.01"), D("0.01"),
                                                                                       D("0.01"), D("-0.01"))
    assert abs(s["open_change"] - f["open_change"]) <= D("0.02")


def test_fills_that_do_not_reach_the_period_s_start_give_no_trades():
    week_start = REAL["portfolio"][1][1]["pnlHistory"][0][0]
    for since, known in ((week_start, True), (week_start + 1, False)):
        f = hf.period_figures(PORTFOLIO, "week", {"rows": REAL["fills"], "complete_from_ms": since}, REAL["funding"],
                              REAL["ledger"], address=REAL["address"])
        assert (f["trades"] is not None, f["fees"] is not None, f["open_change"] is not None) == (known,) * 3
        assert f["funding"] == D("1.154829")
    capped = hf.period_figures(PORTFOLIO, "allTime", {"rows": REAL["fills"], "complete_from_ms": 1},
                               REAL["funding"], REAL["ledger"], address=REAL["address"])
    assert (capped["trades"], capped["closed"], hf.shown(capped)["open_change"]) == (None, None, None)


def test_the_week_s_closed_trades_are_its_closing_orders():
    closed = real("week")["closed"]
    assert [(g["coin"], g["dir"], g["closed_pnl"]) for g in closed] == [("BTC", "Close Long", D("13.013"))]


def test_an_unread_part_is_none_never_zero():
    f = hf.period_figures(PORTFOLIO, "week", None, REAL["funding"], None, address=REAL["address"])
    assert (f["trades"], f["fees"], f["open_change"], f["closed"], f["transfers"]) == (None,) * 5
    assert f["funding"] == D("1.154829") and f["result"] == D("14.077391")
    assert hf.period_figures(PORTFOLIO, "week", FILLS, None, [], address="0x1")["open_change"] is None
    assert hf.shown(f)["trades"] is None
    assert hf.period_figures(None, "week", FILLS, REAL["funding"], [], address="0x1") is None


ME, OTHER = "0xme", "0xother"


def scene():
    """A period from t=1 000 to t=2 000. BTC long 1 opened at 100 at t=500, worth 120 at t=1 000, closed at 130 at
    t=1 500 (fee 1); ETH long 1 opened at 50 at t=600, worth 60 at t=1 000 and 55 at t=2 000; a deposit of 100 at
    t=1 200, a send to itself at t=1 300, funding −0.5 at t=1 800. The account: cash 1 000 before the period."""
    fills = [{"coin": "BTC", "oid": 1, "tid": 1, "time": 500, "dir": "Open Long", "sz": "1", "px": "100",
              "closedPnl": "0", "fee": "0.4"},
             {"coin": "ETH", "oid": 2, "tid": 2, "time": 600, "dir": "Open Long", "sz": "1", "px": "50",
              "closedPnl": "0", "fee": "0.2"},
             {"coin": "BTC", "oid": 3, "tid": 3, "time": 1500, "dir": "Close Long", "sz": "1", "px": "130",
              "closedPnl": "30", "fee": "1"}]
    funding = [{"time": 1800, "delta": {"type": "funding", "coin": "ETH", "usdc": "-0.5"}}]
    ledger = [{"time": 1200, "delta": {"type": "deposit", "usdc": "100"}},
              {"time": 1300, "delta": {"type": "send", "user": ME, "destination": ME, "usdcValue": "50", "fee": "0"}},
              {"time": 1400, "delta": {"type": "accountClassTransfer", "usdc": "20", "toPerp": True}},
              {"time": 1600, "delta": {"type": "internalTransfer", "user": ME, "destination": OTHER, "usdc": "10",
                                       "fee": "1"}}]
    #: value = cash 1 000 − 0.6 of entry fees + unrealized: 20 + 10 at the start; at the end + 30 − 1 − 0.5 + 5 + 100
    #: deposited − 10 sent; the P&L leaves the 90 net transferred out: 30 − 1 − 0.5 − 20 − 5 = 3.5
    start, end = D("1029.4"), D("1029.4") + D("3.5") + 90
    periods = {"week": {"accountValueHistory": [[1000, str(start)], [2000, str(end)]],
                        "pnlHistory": [[1000, "0.0"], [2000, "3.5"]]}}
    return {"periods": periods, "at_ms": 2000, "fresh": True}, fills, funding, ledger


def test_a_position_opened_before_the_period_counts_only_its_change():
    portfolio, fills, funding, ledger = scene()
    f = hf.period_figures(portfolio, "week", {"rows": fills}, funding, ledger, address=ME)
    #: BTC from 120 to 130 is +10: 30 in Trades and −20 in Open P&L change; ETH from 60 to 55, −5; the entry fees
    #: paid before the period are not the period's
    assert (f["result"], f["trades"], f["fees"], f["funding"], f["open_change"]) == (3.5, 30, 1, D("-0.5"), -25)
    assert [g["oid"] for g in f["closed"]] == [3]
    assert [(t["amount"], t["label"]) for t in f["transfers"]] == [(100, "Deposit"), (-10, "Withdrawal")]
