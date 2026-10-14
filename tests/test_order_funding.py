"""THE FUNDING BEFORE THE ORDER — the swing product mandate, revision 4, lot 4. Written before the change: a daily
figure at the 24h average rate of the order's network, a long paying a positive rate, a short receiving it; never a
total; no rate read, no figure. Figures derived by hand."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.momentum_breakout import order_funding as of


def test_a_long_pays_a_positive_rate_per_day_at_the_24h_average():
    #: $1 000 × 0.0013 %/h × 24 = $0.312 a day, paid by a long
    rates = [{"time": 1, "fundingRate": "0.000012"}, {"time": 2, "fundingRate": "0.000014"}]
    assert of.per_day(notional=D("1000"), rates=rates, short=False) == D("-0.31")


def test_a_short_receives_it():
    assert of.per_day(notional=D("1000"), rates=[{"time": 1, "fundingRate": "0.000013"}], short=True) == D("0.31")


def test_no_rate_read_is_no_figure():
    assert of.per_day(notional=D("1000"), rates=[], short=False) is None


def test_the_value_is_a_daily_figure_never_a_total():
    assert of.text(D("-0.31")) == "≈ −$0.31 per day" and of.text(D("1.35")) == "≈ $1.35 per day"


def test_the_rates_are_read_once_an_hour_on_the_order_s_network(tmp_path):
    calls = []

    def post(body):
        calls.append(body["type"])
        return [{"coin": body["coin"], "fundingRate": "0.0000125", "premium": "0", "time": 1}]
    got = of.rates(tmp_path, ["IO"], now_ms=3_600_000 * 10 + 5, post=post)
    assert got == {"IO": [{"time": 1, "fundingRate": "0.0000125"}]}
    assert of.rates(tmp_path, ["IO"], now_ms=3_600_000 * 10 + 900, post=post) == got and calls == ["fundingHistory"]


def test_an_unread_rate_gives_no_figure(tmp_path):
    def post(body):
        raise OSError("down")
    assert of.rates(tmp_path, ["IO"], now_ms=1, post=post) == {}
