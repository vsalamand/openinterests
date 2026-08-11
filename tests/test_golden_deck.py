"""The Golden Deck (docs/RESEARCH-INTEGRITY.md, P1).

`test_the_resolver_reproduces_the_golden_deck` is the calibration itself:
it is the test that goes red the day the resolver stops producing the
known result. The rest guard the deck against the ways a calibration
degrades into theatre — inputs edited into agreement, cases silently
dropped, expectations nobody can explain.
"""
import copy

import pytest

from openinterests.research import golden


def test_the_resolver_reproduces_the_golden_deck():
    assert golden.replay() == []


def test_the_deck_holds_at_least_twenty_cases():
    """P1's week-1 floor. A deck that shrinks is a deck that stopped
    covering something, and the shrinking is what needs to be visible."""
    assert len(golden.load_deck()) >= 20


def test_case_ids_are_unique():
    deck = golden.load_deck()
    assert len(deck) == len({c["case_id"] for c in deck})


def test_every_case_says_why_it_exists():
    """Twenty green cases nobody can explain are twenty lines of false
    comfort: the next person must be able to tell whether a red case is a
    regression or an intended change."""
    for case in golden.load_deck():
        assert len(case["why"]) > 80, case["case_id"]


def test_a_broken_resolution_is_caught():
    deck = copy.deepcopy(golden.load_deck())
    win = next(c for c in deck if c["expect"].get("status") == "target_hit")
    win["expect"]["r"] = win["expect"]["r"] + 1
    violations = golden.replay(deck)
    assert any(win["case_id"] in v for v in violations), violations
    with pytest.raises(golden.GoldenDeckError):
        golden.assert_calibrated(deck)


def test_editing_a_card_is_caught_even_when_it_still_resolves():
    """The failure mode this closes: a deck 'fixed' into agreement with a
    broken resolver by nudging the inputs. Widening the stop here leaves
    the status intact — only the hash catches it."""
    deck = copy.deepcopy(golden.load_deck())
    case = next(c for c in deck if c["card"]["direction"] == "long"
                and c["card"]["invalidation"] is not None)
    case["card"]["invalidation"] -= 100
    violations = golden.replay(deck)
    assert any("the card itself changed" in v for v in violations), violations


def test_the_deck_covers_both_directions_and_both_timeframes():
    """A calibration that only ever exercises long swings certifies a
    quarter of the machine."""
    deck = golden.load_deck()
    directions = {c["card"]["direction"] for c in deck}
    timeframes = {c["card"]["timeframe"] for c in deck}
    assert {"long", "short", "flat"} <= directions
    assert {"swing", "intraday"} <= timeframes


def test_the_deck_covers_every_terminal_status():
    """Including the ones that are easy to forget: no_fill carries no R
    and must never enter expectancy, and an unresolved card must stay
    unresolved."""
    statuses = {c["expect"].get("status") for c in golden.load_deck()}
    assert {"target_hit", "invalidated", "expired", "no_fill", None} <= statuses


def test_the_deck_covers_the_lookahead_cases():
    """The class that produced a fake +0.50R edge in the 2.1 loop: a
    candle outside the card's window, and a candle not yet closed."""
    ids = {c["case_id"] for c in golden.load_deck()}
    assert "candles-outside-the-window-ignored" in ids
    assert "unclosed-candle-ignored" in ids
