"""Stage 5's second half — what the fill costs (2026-08-13).

The tests that matter assert the module cannot report execution as
cheaper than it was: a missing candle is dropped rather than zeroed, the
sign convention always makes negative mean "this cost us", and the model
is the unflattering one of the two defensible choices.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.intraday import execution as ex   # noqa: E402


def _card(direction="long", entry=100.0, stop=98.0, ts=1000, asset="BTC"):
    return {"asset": asset, "direction": direction, "entry": entry,
            "invalidation": stop, "signal_ts": ts}


def _candles(*opens, start=1000, step=300):
    return [{"t": start + (i + 1) * step, "o": o, "h": o, "l": o, "c": o}
            for i, o in enumerate(opens)]


def test_the_fill_is_the_next_candle_open():
    """A market order decided on a close cannot print at that close."""
    fill, why = ex.modelled_fill(_card(), _candles(100.5, 101.0))
    assert fill == 100.5 and "next candle" in why


def test_a_long_filled_higher_paid_more():
    """One sign convention, and it is the one where negative always
    means "this cost us" — across longs and shorts alike."""
    # Risk is 2.0 (100 -> 98). Filled at 100.5 = 0.25R worse.
    assert ex.slip_r(_card(), 100.5) == -0.25
    # A long filled BELOW its entry got a better price.
    assert ex.slip_r(_card(), 99.5) == 0.25


def test_a_short_filled_lower_also_paid_more():
    short = _card(direction="short", entry=100.0, stop=102.0)
    assert ex.slip_r(short, 99.5) == -0.25       # sold cheaper: adverse
    assert ex.slip_r(short, 100.5) == 0.25


def test_a_missing_candle_is_dropped_never_zeroed():
    """The single most flattering error this module could make. A card
    whose next candle is absent must leave the census, not enter it at
    zero cost — a defaulted zero reports execution as free."""
    result = ex.census([_card(), _card(ts=99_999)],
                       {"BTC": _candles(100.5)})
    assert result["n"] == 1
    assert result["dropped"] == 1
    assert result["mean_r"] == -0.25


def test_an_unmeasurable_census_says_so_rather_than_reporting_zero():
    result = ex.census([_card(ts=99_999)], {"BTC": _candles(100.5)})
    assert result["n"] == 0 and result["mean_r"] is None
    text = ex.render(result)
    assert "non mesurée" in text
    assert "gratuite" in text


def test_the_render_declares_the_link_virtual():
    """The journal's R is computed at the theoretical fill and no card
    was ever filled at the modelled price. Calling this realised would
    dress a recomputation as an observation — what geometry is already
    refused for."""
    text = ex.render(ex.census([_card()], {"BTC": _candles(100.5)}))
    assert "VIRTUEL" in text
    assert "jamais réalisé" in text


def test_the_census_reports_the_worst_fill_not_only_the_mean():
    """A mean hides the tail, and the tail is where execution kills an
    intraday edge."""
    result = ex.census([_card(), _card(ts=1300)],
                       {"BTC": _candles(100.5, 103.0)})
    assert result["n"] == 2
    assert result["worst_r"] == -1.5


def test_a_zero_risk_card_is_not_measurable():
    """Dividing by a zero stop distance would produce an infinity that
    reads as a catastrophic fill."""
    assert ex.slip_r(_card(entry=100.0, stop=100.0), 100.5) is None
