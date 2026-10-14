"""THE BOOK BEFORE CONFIRM, AND THE FUNDING BEFORE THE ORDER — the swing product mandate, revision 4, lot 4.

Written before the change. Read-only: the loss at the stops of the open positions, the approved attempts still
pending and this trade, in dollars and in % of the allocated capital; the Long and Short counts and the sum per
asset; the usable margin on the order's DEX, or unknown — never zero. A position whose stop is unknown leaves the
sum unknown: UNKNOWN is never FLAT. The funding before the order is a daily figure at the 24h average rate with the
current rate beside it, never a total. The figures are derived by hand.
"""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.momentum_breakout import book


def leg(coin, side, size, entry, stop):
    return {"coin": coin, "side": side, "size": D(size), "entry": D(entry), "stop": None if stop is None else D(stop)}


#: INJ long 15.6 from 7.769, stop 7.466 → −4.7268; PYTH short 2 679 from 0.08358, stop 0.08680 → −8.62638
INJ = leg("INJ", "long", "15.6", "7.769", "7.466")
PYTH = leg("PYTH", "short", "2679", "0.08358", "0.08680")


def test_the_loss_at_each_stop_is_measured_from_its_entry_for_both_sides():
    assert book.at_stop(INJ) == D("-4.7268")
    assert book.at_stop(PYTH) == D("-8.62638")


def test_the_book_sums_positions_pending_attempts_and_this_trade_in_dollars_and_share_of_allocated_capital():
    pending = [leg("ALGO", "long", "500", "0.1275", "0.1178")]          # −4.85
    this = leg("RSR", "short", "1000", "0.0050", "0.0052")              # −0.20
    got = book.book(positions=[INJ, PYTH], pending=pending, this=this, capital=D("500"), margin=D("5.37"))
    assert got["at_stops_usd"] == D("-18.40")                          # −4.7268 − 8.62638 − 4.85 − 0.20
    assert got["pct"] == D("3.7")                                      # 18.40 ÷ 500
    assert (got["long"], got["short"]) == (2, 2)
    assert got["margin_usd"] == D("5.37")


def test_the_sum_per_asset_joins_a_market_and_its_builder_dex_twin():
    this = leg("xyz:INJ", "long", "10", "8", "7.5")                      # −5
    got = book.book(positions=[INJ], pending=[], this=this, capital=D("500"), margin=None)
    assert got["by_asset"] == {"INJ": D("-9.73")}


def test_a_position_without_a_known_stop_leaves_the_sum_unknown_never_flat():
    got = book.book(positions=[leg("INJ", "long", "15.6", "7.769", None)], pending=[], this=PYTH,
                    capital=D("500"), margin=D("5"))
    assert got["at_stops_usd"] is None and got["pct"] is None
    assert (got["long"], got["short"]) == (1, 1)


def test_an_unread_margin_is_unknown_never_zero():
    got = book.book(positions=[], pending=[], this=PYTH, capital=D("500"), margin=None)
    assert got["margin_usd"] is None
    assert book.margin_text(None) == "unknown" and book.margin_text(D("0")) == "$0.00"


def test_without_an_allocated_capital_the_share_is_unknown():
    got = book.book(positions=[], pending=[], this=PYTH, capital=None, margin=D("5"))
    assert got["at_stops_usd"] == D("-8.63") and got["pct"] is None


def test_the_words_total_risk_never_appear():
    got = book.book(positions=[INJ], pending=[], this=PYTH, capital=D("500"), margin=D("5"))
    assert "total risk" not in " ".join(" ".join(x) for x in book.lines(got, this_asset="PYTH")).lower()


# -- the funding before the order --------------------------------------------------------------------------------

def test_a_long_pays_a_positive_rate_per_day_at_the_24h_average():
    #: $1 000 × 0.0013 %/h × 24 = $0.312 a day, paid by a long
    rates = [{"time": t, "fundingRate": r} for t, r in ((1, "0.000012"), (2, "0.000014"))]
    got = book.funding_day(notional=D("1000"), rates=rates, current=D("0.0000125"), short=False)
    assert got == {"per_day_usd": D("-0.31"), "avg_h_pct": D("0.0013"), "now_h_pct": D("0.0013")}


def test_a_short_receives_it():
    rates = [{"time": 1, "fundingRate": "0.000013"}]
    got = book.funding_day(notional=D("1000"), rates=rates, current=D("0.000013"), short=True)
    assert got["per_day_usd"] == D("0.31")


def test_no_rate_read_is_no_figure():
    assert book.funding_day(notional=D("1000"), rates=[], current=None, short=False) is None


def test_the_funding_line_is_a_daily_figure_never_a_total():
    text = book.funding_text({"per_day_usd": D("-0.31"), "avg_h_pct": D("0.0013"), "now_h_pct": D("-0.0002")})
    assert text == ("≈ −$0.31 per day", "24h avg 0.0013 %/h · now −0.0002 %/h")
    assert "total" not in " ".join(text)


def test_the_rows_name_this_asset_only_when_something_else_already_rides_on_it():
    alone = book.lines(book.book(positions=[INJ], pending=[], this=PYTH, capital=D("500"), margin=D("5")),
                       this_asset="PYTH")
    assert [x[0] for x in alone] == ["At the stops", "Long · Short", "Margin"]
    assert alone[0] == ("At the stops", "−$13.35", "2.7 % of $500")
    twin = leg("xyz:INJ", "long", "10", "8", "7.5")
    shared = book.lines(book.book(positions=[INJ], pending=[], this=twin, capital=D("500"), margin=None),
                        this_asset="xyz:INJ")
    assert ("INJ at the stops", "−$9.73", "") in shared and shared[-1] == ("Margin", "unknown", "")
