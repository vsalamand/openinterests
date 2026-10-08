"""Rules v3 — the anticipated entry on a confirmed 4h structure (`pivot4h.py`).

Built by hand: flat 4h candles (high 100, low 98, close 99) with A, a low
of 90 at candle 30; B, a high of 110 at candle 38; C, a higher low of 95 at
candle 44; the last candle (49) closes at 104, between C and B."""
from decimal import Decimal as D

import pytest

from openinterests.research.momentum_breakout import pivot4h as p4

H4 = p4.FOUR_HOURS_MS


def k(i, h=100, l=98, c=99):
    return {"t": i * H4, "o": D(c), "h": D(h), "l": D(l), "c": D(c), "v": D(1)}


def structure(n=50, a=30, b=38, c=44, last_close=104, **over):
    cs = [k(i) for i in range(n)]
    cs[a] = k(a, l=90)
    cs[b] = k(b, h=110, c=105)
    cs[c] = k(c, l=95)
    cs[-1] = k(n - 1, h=105, c=last_close)
    for i, kw in over.items():
        cs[int(i)] = k(int(i), **kw)
    return cs


def test_the_structure_is_known_before_the_move():
    st = p4.structure(structure())
    assert (st["entry"], st["low"], st["origin"]) == (D(110), D(95), D(90))
    assert (st["entry_at"], st["low_at"], st["origin_at"]) == (38 * H4, 44 * H4, 30 * H4)
    #: C is confirmed once candle 46 has closed — before the detection at 50 × 4h.
    assert st["confirmed_at"] == 47 * H4 and st["confirmed_at"] <= 50 * H4


def test_a_low_confirmed_only_by_a_candle_to_come_is_no_structure():
    assert p4.structure(structure(c=48)) is None           # needs candles 49 and 50


def test_a_lower_low_is_no_structure():
    assert p4.structure(structure(**{"44": {"l": 89}})) is None


def test_a_pivot_high_already_closed_above_is_no_structure():
    assert p4.structure(structure(**{"48": {"h": 112, "c": 111}})) is None


def test_a_low_already_closed_under_is_no_structure():
    assert p4.structure(structure(**{"48": {"l": 93, "c": 94}})) is None


@pytest.mark.parametrize("close", [110, 95])
def test_the_last_close_lies_strictly_between_the_low_and_the_entry(close):
    assert p4.structure(structure(last_close=close)) is None


def facts(**over):
    base = {"structure": {"entry": D(110)}, "change_24h": D("0.05"), "change_7d": D("0.10")}
    return {"facts": {**base, **over}, "oi_now": D(2), "oi_d3": D(1), "funding": D("0.00001")}


@pytest.mark.parametrize("over,why", [
    ({"structure": None}, "no confirmed structure (pivot high, then a higher low, price between)"),
    ({"change_24h": D("0.31")}, "24 h change above 30 %"),
    ({"change_7d": D("0.61")}, "7-day change above 60 %"),
])
def test_each_criterion_names_its_failure(over, why):
    assert p4.structure_reason(facts(**over)) == why


def test_open_interest_and_funding_are_kept_from_v2():
    assert p4.structure_reason({**facts(), "oi_d3": None}) == \
        "Hyperliquid open-interest history missing"
    assert p4.structure_reason({**facts(), "oi_d3": D(2)}) == "open interest not rising"
    assert p4.structure_reason({**facts(), "funding": D("0.00015")}) == "funding extreme"
    assert p4.structure_reason(facts(change_24h=D("-0.05"), change_7d=D("-0.1"))) is None


def test_one_identity_per_structure():
    st = p4.structure(structure())
    assert p4.identity("COINA", st) == "mbs-COINA-1970010708-1970010808"
    other = p4.structure(structure(c=45))
    assert p4.identity("COINA", other) != p4.identity("COINA", st)


def ctx(**over):
    return {"day_ms": 0, "close": D(120), "ema_50": D(100), "rsi_14": D(60),
            "adx_14": D(25), "change_7d": D("0.20"), **over}


@pytest.mark.parametrize("over,comparators,why", [
    ({"close": D(100)}, {"BTC": D("0.01")}, "below the 50 EMA"),
    ({"rsi_14": D("75.1")}, {"BTC": D("0.01")}, "RSI out of band"),
    ({"adx_14": D(22)}, {"BTC": D("0.01")}, "ADX ≤ 22"),
    ({}, {}, "comparator candle not served"),
    ({}, {"BTC": D("0.20"), "ETH": D("0.30")}, "no 7-day outperformance"),
])
def test_each_context_criterion_names_its_failure(over, comparators, why):
    assert p4.context_reason("SOL", ctx(**over), comparators) == why


def test_the_entry_zone_top_is_the_lower_bound_and_says_which():
    assert p4.max_price(D("100.4"), D("92.5")) == (D("92.5") / D("0.9"), "10 % stop limit")
    assert p4.max_price(D(100), D(96)) == (D(102), "plan price + 0.5 R")


def test_more_than_six_structures_are_all_plans_the_most_liquid_first():
    """Vincent, 2026-10-08: no cap — the seventh eligible market is never a mere
    « candidate » because of its rank."""
    found = [{"coin": f"C{i}", "day_notional": D(i)} for i in range(8)]
    ranked = p4.rank(found)
    assert [c["coin"] for c in ranked] == ["C7", "C6", "C5", "C4", "C3", "C2", "C1", "C0"]
    assert [c["state"] for c in ranked] == ["plan"] * 8 and [c["rank"] for c in ranked] == list(range(1, 9))
