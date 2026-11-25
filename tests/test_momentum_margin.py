"""THE ISOLATED MARGIN'S RULES, ON VALUES (Vincent, 2026-10-08, re-confirmed 2026-10-12; the leverage rule of
2026-10-13: the highest, at most 10×, whose liquidation lies beyond the stop; margin.py).

Pure: no book, no clock, no SDK — carried by the mutation harness (`scripts/mutate_execution.py`),
which kills its margin mutations here. The trader's end-to-end scenes are in
`tests/test_momentum_isolated_margin.py`.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from openinterests.execution import margin as mg

D = Decimal


def published(price, lev, max_lev, side, spent=mg.SPENT):
    """Hyperliquid's published isolated liquidation (docs, « Liquidations »), written out apart:
    `price − side × margin_available / size / (1 − l × side)`, `margin_available` the isolated
    margin less the maintenance margin, `l = 1 / maintenance leverage`, the maintenance margin half
    the initial margin at the contract's max leverage. THE ISOLATED MARGIN IS THE INITIAL MARGIN LESS
    THE ENTRY'S FEE (ETH, Vincent's standard account, 2026-11-19: its `rawUsd`), `spent` a share of the
    position's value. Per unit of size."""
    price = D(str(price))
    l = D(1) / (2 * D(max_lev))
    available = price / D(lev) - price * D(str(spent)) - price * l
    return price - side * available / (1 - l * side)


def hyperliquid(raw_usd, size, max_lev, *, short=False):
    """THE LIQUIDATION HYPERLIQUID REPORTS, from the position's own fields (`clearinghouseState`): the price where
    its value, `rawUsd + szi × price`, falls to the maintenance margin, `|szi| × price × l`."""
    raw, szi, l = D(str(raw_usd)), D(str(size)) * (-1 if short else 1), D(1) / (2 * D(max_lev))
    return -raw / (szi - abs(szi) * l)


def opened(entry, size, lev, *, fee, short=False):
    """A position's `rawUsd` as Hyperliquid opens it in isolated margin: its initial margin, less the entry's fee,
    beside the value bought (a long) or sold (a short)."""
    value = D(str(entry)) * D(str(size))
    margin = value / D(lev) - value * D(str(fee))
    return value + margin if short else margin - value


# -- the leverage (Vincent, 2026-10-13) -------------------------------------------------------------

@pytest.mark.parametrize("limit,stop,top,short,want", [
    ("100", "95", 40, False, 15),            # the contract's 40×, never one of ours: 16× at 95.04, its fee spent
    ("100", "95", 5, False, 5),              # the contract's 5× maximum: liquidation 88.89
    ("100", "92", 10, False, 7),             # 8× puts it at 92.11, inside the stop: stepped down to 7× (90.23)
    ("3.4569", "3.18", 10, False, 7),        # the Momentum example: 8× at 3.18399, inside; 7× at 3.11901
    ("95", "80.1", 10, False, 4),            # 5× puts it exactly AT the stop (80.1): not beyond — 4× (75.1)
    ("95", "80.11", 10, False, 5),
    ("100", "105", 10, True, 9),             # a short: 10× at 104.76, under its stop; 9× at 105.82
    ("100", "103", 40, True, 22),            # the contract's 40×, never one of ours: 23× at 102.95, its fee spent
    ("105", "119.9", 10, True, 4),           # 5× exactly at the stop (119.9): 4× (124.9)
    ("105", "119.89", 10, True, 5),
    ("3.4431", "3.70", 10, True, 7),         # the short example: 8× at 3.689, under its stop; 7× at 3.7476
    ("100", "195", 10, True, None),          # even 1× (190.48) is under the stop: no leverage
    ("100", "95", 0, False, None),           # the contract's maximum unread
])
def test_the_highest_whole_leverage_whose_liquidation_lies_beyond_the_stop(limit, stop, top, short, want):
    assert mg.leverage(limit, stop, top, short=short) == want
    if want is not None:
        #: the one chosen is beyond, the next one up (when allowed) is not
        assert mg.beyond(stop, mg.liquidation(limit, want, top, short=short), short=short)
        if want < top:
            assert not mg.beyond(stop, mg.liquidation(limit, want + 1, top, short=short), short=short)


def test_the_leverage_s_maximum_is_the_contract_s_never_one_of_ours():
    """Vincent, 2026-11-10: « le plus haut, ça vient de la plateforme et ça dépend aussi des assets »."""
    assert not hasattr(mg, "MAX_LEVERAGE")
    #: a 1 % stop on a 50× contract: the highest whose liquidation is beyond 99
    lev = mg.leverage("100", "99", 50)
    assert lev > 10 and mg.beyond("99", mg.liquidation("100", lev, 50))
    assert not mg.beyond("99", mg.liquidation("100", lev + 1, 50))


def test_beyond_the_stop_is_strict_and_on_the_losing_side():
    assert mg.beyond("95", "94.99") and not mg.beyond("95", "95") and not mg.beyond("95", "96")
    assert mg.beyond("105", "105.01", short=True) and not mg.beyond("105", "105", short=True)
    assert not mg.beyond("105", "50", short=True)


def test_no_leverage_beyond_the_stop_is_no_trade_and_said():
    lev, why = mg.choose(notional="100", limit="100", stop="195", short=True, free="1000", max_leverage=10)
    assert lev is None and why == ("no leverage puts the liquidation beyond the stop 195: at 1× isolated it is "
                                   "190.381, at or under it")


def test_the_margin_at_the_chosen_leverage_two_percent_kept():
    #: the Momentum example at 7×: 700 / 7 = $100 of margin; $102.05 free × 0.98 = 100.009 covers it
    assert mg.HEADROOM == D("0.98")
    kw = dict(notional="700", limit="3.4569", stop="3.18", short=False, max_leverage=10)
    assert mg.choose(free="102.05", **kw) == (7, "")
    assert mg.choose(free="102.04", **kw) == (None, "the $102.04 available to trade does not cover the $700.00 "
                                                    "position even at 7× isolated, 2% kept")
    assert mg.choose(free="0", **kw)[0] is None and mg.choose(free="-5", **kw)[0] is None
    #: the leverage never rises to fit the margin: 7× is the rule's, whatever the free margin
    assert mg.choose(free="100000", **kw) == (7, "")


# -- the liquidation estimate -------------------------------------------------------------------

@pytest.mark.parametrize("lev", [1, 2, 3, 5, 8, 10])
@pytest.mark.parametrize("max_lev", [10, 20, 50])
def test_the_estimate_is_hyperliquid_s_published_formula_for_a_long_and_a_short(lev, max_lev):
    if lev > max_lev:
        return
    #: equal to the 20th decimal (the two are written apart, so their roundings differ)
    assert abs(mg.liquidation("3.4569", lev, max_lev) - max(D(0), published("3.4569", lev, max_lev, 1))) < D("1e-20")
    assert abs(mg.liquidation("3.4431", lev, max_lev, short=True)
               - published("3.4431", lev, max_lev, -1)) < D("1e-20")


def test_the_estimate_by_hand():
    #: l = 1 / (2 × 10) = 0.05, 0.1 % of the value spent. A long: 100 × (1 − 1/5 + 0.001) / 0.95 = 84.32; a short:
    #: 100 × (1 + 1/5 − 0.001) / 1.05
    assert mg.SPENT == D("0.001")
    assert mg.liquidation(100, 5, 10) == D(100) * D("0.801") / D("0.95")
    assert mg.liquidation(100, 5, 10, short=True) == D(100) * D("1.199") / D("1.05")
    #: at 1× a long is liquidated just above zero (its fee spent); a short near twice its entry
    assert mg.liquidation(100, 1, 10) == D("0.1") / D("0.95")
    assert mg.liquidation(100, 1, 10, short=True) == D("199.9") / D("1.05")
    #: a short's liquidation is ABOVE its entry, a long's UNDER
    assert mg.liquidation(100, 10, 10, short=True) > 100 > mg.liquidation(100, 10, 10)


# -- the estimate against Hyperliquid's own figure (Vincent's standard account, 2026-11-19) ------------------------

def test_hyperliquid_s_figure_is_reproduced_from_the_position_s_own_fields():
    """ETH 0.0101 at 1795.93, 19× isolated, maximum 25×: Hyperliquid reported `liquidationPx` 1736.959 where the
    estimate without the fee said 1736.10 — 0.05 % optimistic for a long. Its `rawUsd` −17.192421 is the value bought
    less the isolated margin, and that margin is the initial one (value / 19) LESS THE ENTRY'S FEE: 0.045 % taker."""
    assert abs(hyperliquid("-17.192421", "0.0101", 25) - D("1736.959")) < D("0.001")
    assert abs(D(opened("1795.93", "0.0101", 19, fee="0.00045")) - D("-17.192421")) < D("0.00005")
    #: the published formula, its margin less the taker fee, within half a cent of Hyperliquid's figure
    assert abs(published("1795.93", 19, 25, 1, spent="0.00045") - D("1736.959")) < D("0.005")


def test_the_estimate_is_never_optimistic_against_hyperliquid_s_figure():
    """The real case: the estimate is at or above Hyperliquid's for a long, by at most 0.06 % of the price."""
    got, real = mg.liquidation("1795.93", 19, 25), D("1736.959")
    assert real <= got <= real * D("1.0006")
    #: the stop between the estimate without the fee (1736.10) and Hyperliquid's: 19× was chosen, its liquidation
    #: not beyond the stop — now 18×
    assert mg.leverage("1795.93", "1736.5", 25) == 18
    assert not mg.beyond("1736.5", real)


@pytest.mark.parametrize("fee", ["0", "0.00015", "0.00045", "0.0009"])      # none, maker, taker, a HIP-3 taker at ×2
@pytest.mark.parametrize("lev", [1, 2, 3, 5, 10, 19, 25, 40])
@pytest.mark.parametrize("entry,size,max_lev", [("1795.93", "0.0101", 25), ("91234.5", "0.0003", 40),
                                               ("3.4569", "389", 10)])
def test_the_estimate_is_at_or_beyond_hyperliquid_s_for_a_long_and_a_short(entry, size, max_lev, lev, fee):
    """A long's estimate never under Hyperliquid's liquidation, a short's never above it, whatever the entry's fee up
    to a HIP-3 market's taker at twice the main one's: the stop judged against it is never the optimistic side."""
    if lev > max_lev:
        return
    long_ = hyperliquid(opened(entry, size, lev, fee=fee), size, max_lev)
    short = hyperliquid(opened(entry, size, lev, fee=fee, short=True), size, max_lev, short=True)
    assert mg.liquidation(entry, lev, max_lev) >= max(D(0), long_)
    assert mg.liquidation(entry, lev, max_lev, short=True) <= short
    #: and the margin kept small: within 0.11 % of the price (the whole 0.1 % kept, at most, over 1 − l)
    assert mg.liquidation(entry, lev, max_lev) - max(D(0), long_) <= D(entry) * D("0.0011")
    assert short - mg.liquidation(entry, lev, max_lev, short=True) <= D(entry) * D("0.0011")


def test_under_the_first_margin_tier_its_maintenance_is_the_one_used():
    """MARGIN TIERS (docs, « Margin tiers »): `maintenance_margin = value × rate − deduction`, the tier the one of the
    value at the liquidation price. Testnet's ETH (table « tiered 25x »: 25× to $20 000, then 10×, then 5×): a
    $19 000 position is in the first tier, whose rate is half the initial margin at 25× — the one the estimate uses."""
    tiers = [(D(0), 25), (D(20000), 10), (D(50000), 5)]

    def maintenance(value):
        rate, deduction, prev = D(0), D(0), None
        for low, top in tiers:
            if value < low:
                break
            r = D(1) / (2 * top)
            deduction += low * (r - prev) if prev is not None else 0
            rate, prev = r, r
        return value * rate - deduction

    entry, size, lev = D("1795.93"), D("10.5"), 10                # $18 857
    raw = opened(entry, size, lev, fee=mg.SPENT)
    liq = mg.liquidation(entry, lev, 25)
    assert entry * size < 20000 and abs(raw + size * liq - maintenance(size * liq)) < D("1e-9")


# -- before the order: set, then read back --------------------------------------------------------

class Exchange:
    """A market whose setting reads cross 20× until set — an existing setting never reused."""

    def __init__(self, reads=None, answer=None, raises=None):
        self.state = ("cross", 20)
        self.calls = []
        self.reads, self.answer, self.raises = reads, answer, raises

    def set(self, coin, lev):
        self.calls.append(("set", coin, lev))
        if self.raises:
            raise self.raises
        self.state = ("isolated", lev)
        return self.answer or {"outcome": "accepted"}

    def read(self, coin):
        self.calls.append(("read", coin))
        if self.reads == "raise":
            raise KeyError("leverage")
        return self.reads or self.state


def isolate(ex, **over):
    #: the Momentum example: 361 at 3.4569 = $1 247.94, stop 3.18, $1 000 free, the contract's 10×
    kw = dict(coin="COINA", notional=D("1247.9409"), limit=D("3.4569"), stop=D("3.18"),
              short=False, free=D("1000"), max_leverage=10, set_leverage=ex.set,
              read_leverage=ex.read)
    kw.update(over)
    return mg.isolate(**kw)


def test_isolated_at_the_highest_leverage_beyond_the_stop_set_then_read_back():
    ex = Exchange()
    got, why = isolate(ex)
    assert why == "" and ex.calls == [("set", "COINA", 7), ("read", "COINA")]
    assert (got["mode"], got["leverage"]) == ("isolated", 7)
    assert got["liquidation"] == mg.liquidation(D("3.4569"), 7, 10)


def test_an_existing_setting_is_never_reused():
    #: the market already reads isolated at the very leverage chosen: it is set again all the same
    ex = Exchange()
    ex.state = ("isolated", 7)
    assert isolate(ex)[1] == "" and ex.calls[0] == ("set", "COINA", 7)
    #: a market that stays cross 20× (BRENTOIL's reading) is no order
    ex = Exchange(reads=("cross", 20))
    got, why = isolate(ex)
    assert got is None and why == "isolated margin at 7× not confirmed by Testnet: it reads cross 20×"


@pytest.mark.parametrize("reads,said", [
    (("isolated", 5), "it reads isolated 5×"),
    (("cross", 2), "it reads cross 2×"),
], ids=["other-leverage", "cross-same-leverage"])
def test_the_read_back_must_be_both_isolated_and_the_leverage_chosen(reads, said):
    got, why = isolate(Exchange(reads=reads))
    assert got is None and why == f"isolated margin at 7× not confirmed by Testnet: {said}"


def test_without_a_read_back_no_order():
    got, why = isolate(Exchange(reads="raise"))
    assert got is None and why == (
        "isolated margin at 7× not confirmed: the setting could not be read back (KeyError)")


def test_a_refused_or_failed_setting_is_judged_by_its_read_back_and_said():
    ex = Exchange(reads=("cross", 20), answer={"outcome": "rejected", "why": "Insufficient margin"})
    assert isolate(ex)[1] == ("isolated margin at 7× not confirmed by Testnet: it reads cross 20×; "
                              "Insufficient margin")
    ex = Exchange(raises=RuntimeError("no key"))
    got, why = isolate(ex)
    assert got is None and why == ("isolated margin at 7× not confirmed by Testnet: it reads cross "
                                   "20×; RuntimeError")


def test_no_fit_is_no_trade_and_nothing_is_set():
    ex = Exchange()
    got, why = isolate(ex, free=D("100"))           # 1247.94 / 7 = $178.28 of margin, $98 may be used
    assert got is None and ex.calls == []
    assert why == ("the $100.00 available to trade does not cover the $1247.94 position even at 7× isolated, "
                   "2% kept")


def test_no_leverage_beyond_the_stop_is_no_trade_before_anything_is_set():
    ex = Exchange()
    got, why = isolate(ex, notional=D("1339.3659"), limit=D("3.4431"), stop=D("7"), short=True)
    assert got is None and ex.calls == []
    assert why == ("no leverage puts the liquidation beyond the stop 7: at 1× isolated it is 6.55501, "
                   "at or under it")


def test_a_short_s_leverage_puts_its_liquidation_above_its_stop():
    #: a short of 389 at 3.4431 = $1 339.37, stop 3.70: 8× → 3.689, under the stop; 7× → 3.7476, above
    ex = Exchange()
    got, why = isolate(ex, notional=D("1339.3659"), limit=D("3.4431"), stop=D("3.70"), short=True)
    assert why == "" and ex.calls[0] == ("set", "COINA", 7)
    assert got["liquidation"] == mg.liquidation(D("3.4431"), 7, 10, short=True) > D("3.70")
    #: $150 free: 1339.37 / 7 = $191.34 of margin — refused, never a higher leverage
    ex = Exchange()
    got, why = isolate(ex, notional=D("1339.3659"), limit=D("3.4431"), stop=D("3.70"), short=True,
                       free=D("150"))
    assert got is None and ex.calls == [] and why.endswith("even at 7× isolated, 2% kept")


def test_a_confirmed_leverage_other_than_the_rule_s_is_refused_never_set():
    ex = Exchange()
    got, why = isolate(ex, confirmed=2)
    assert got is None and ex.calls == [] and why == "the leverage is now 7× isolated, not 2×"


# -- after the fill -------------------------------------------------------------------------------

def position(mode="isolated", liq="1.8", entry="3.45", szi="361"):
    return {"coin": "COINA", "szi": szi, "entryPx": entry, "liquidationPx": liq,
            "leverage": {"type": mode, "value": 2}}


def test_a_filled_position_holds_isolated_its_liquidation_beyond_the_stop():
    assert mg.position_fault(position(), stop=D("3.18")) is None
    #: any distance beyond the stop holds now (2026-10-13): 3.10 under a long's 3.18, 3.80 above a short's 3.70
    assert mg.position_fault(position(liq="3.10"), stop=D("3.18")) is None
    assert mg.position_fault(position(liq="3.80", szi="-389"), stop=D("3.70"), short=True) is None
    at_1x = dict(position(liq=None), leverage={"type": "isolated", "value": 1})
    assert mg.position_fault(at_1x, stop=D("3.18")) is None                 # a long at 1× has none above zero
    assert mg.position_fault(position(liq="4.9", szi="-389"), stop=D("3.70"), short=True) is None


def test_a_short_without_its_liquidation_is_never_judged_safe_even_at_1x():
    """A SHORT ALWAYS HAS ONE (its loss has no ceiling): unreported, it is read again — never taken as a long at 1×,
    whose liquidation may be zero. Above 1× the long's own refusal hid the short's: the campaign on 3034d953 let « a
    short without a reported liquidation is taken as safe » survive."""
    short_1x = dict(position(liq=None, szi="-389"), leverage={"type": "isolated", "value": 1})
    with pytest.raises(ValueError, match="short"):
        mg.position_fault(short_1x, stop=D("3.70"), short=True)


def test_a_filled_position_in_cross_margin_is_a_fault():
    assert mg.position_fault(position(mode="cross"), stop=D("3.18")) == (
        "the position is in cross margin, not isolated")


def test_a_filled_position_liquidated_at_or_inside_its_stop_is_a_fault():
    assert mg.position_fault(position(liq="3.18"), stop=D("3.18")) == (
        "the liquidation 3.18 is at or above the stop 3.18")
    assert mg.position_fault(position(liq="3.2"), stop=D("3.18")) == (
        "the liquidation 3.2 is at or above the stop 3.18")
    assert mg.position_fault(position(liq="3.70", szi="-389"), stop=D("3.70"), short=True) == (
        "the liquidation 3.7 is at or under the stop 3.7")
    assert mg.position_fault(position(liq="3.60", szi="-389"), stop=D("3.70"), short=True) == (
        "the liquidation 3.6 is at or under the stop 3.7")


def test_a_short_without_a_reported_liquidation_is_unread_not_safe():
    with pytest.raises(ValueError):
        mg.position_fault(position(liq=None, szi="-389"), stop=D("3.70"), short=True)
