"""Stage 5 — the simulated execution book.

The tests that matter assert the book cannot flatter a rule: every
refusal carries its reason, the reference arm is never absent, a card
that never resolved still consumes capacity, and the cost of a
restriction is an arithmetic difference rather than a story.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from openinterests.intraday import book as bk  # noqa: E402


def _card(cid, asset="BTC", direction="long", ts=0):
    return {"card_id": cid, "asset": asset, "direction": direction,
            "ts": ts}


def _res(r, ts):
    return {"r": r, "ts": ts}


def test_the_reference_arm_exists_and_refuses_nothing():
    """Without `unlimited`, "what the cap cost" is a counterfactual
    nobody can check."""
    assert "unlimited" in bk.POLICIES
    cards = [_card(f"c{i}", ts=i) for i in range(6)]
    res = bk.replay(cards, {})
    assert res["unlimited"]["taken"] == 6
    assert res["unlimited"]["refused"] == 0


def test_a_full_book_refuses_with_its_reason():
    """A refusal without a reason is a silent capacity loss, and pricing
    the refusals is the whole point of stage 5."""
    cards = [_card(f"c{i}", ts=i) for i in range(5)]
    res = bk.replay(cards, {})
    assert res["cap2"]["taken"] == 2
    assert res["cap2"]["refused"] == 3
    assert all("livre plein" in r for r in res["cap2"]["reasons"])


def test_a_slot_is_freed_only_once_its_card_HAS_resolved():
    """Capacity is an overlap property. The first draft closed a card the
    instant it was offered if it ever resolved, so nothing blocked
    anything and every cap measured as free."""
    cards = [_card("a", ts=0), _card("b", ts=10), _card("c", ts=20)]
    # `a` resolves at t=15 — after `b` was offered, before `c`.
    res = bk.replay(cards, {"a": _res(1.0, 15)})
    assert res["cap2"]["taken"] == 3        # a freed its slot before c
    early = bk.replay(cards, {"a": _res(1.0, 99)})
    assert early["cap2"]["taken"] == 2      # a still open when c arrives


def test_an_unresolved_card_still_consumes_capacity():
    """Dropping still-open cards would make every cap look free — the
    capacity they hold IS what a cap costs."""
    cards = [_card(f"c{i}", ts=i) for i in range(4)]
    res = bk.replay(cards, {})          # nothing resolves
    assert res["cap2"]["taken"] == 2


def test_the_direction_rule_counts_asset_and_side_together():
    cards = [_card("a", "BTC", "long", ts=0),
             _card("b", "BTC", "long", ts=1),
             _card("c", "BTC", "short", ts=2),
             _card("d", "ETH", "long", ts=3)]
    res = bk.replay(cards, {})
    # One BTC long, one BTC short, one ETH long: only the second BTC long
    # is refused.
    assert res["one_per_side"]["taken"] == 3
    assert "BTC long déjà porté" in res["one_per_side"]["reasons"][0]


def test_the_daily_risk_budget_counts_cards_not_euros():
    """A card is 1R by construction — no euro figure, because no euro
    moves. That is what makes stage 5 measurable at zero capital."""
    cards = [_card(f"c{i}", ts=i) for i in range(5)]
    res = bk.replay(cards, {})
    assert res["risk3r"]["taken"] == 3
    assert "budget de risque" in res["risk3r"]["reasons"][0]


def test_the_cost_of_a_restriction_is_the_r_it_refused():
    """The number that decides a cap, and the only one that should:
    positive refused_r means the rule threw money away."""
    cards = [_card("a", ts=0), _card("b", ts=10), _card("c", ts=20)]
    # Nothing resolves before c arrives: cap2 refuses it, and c was worth
    # +2R. That is exactly what the cap cost.
    res = bk.replay(cards, {"c": _res(2.0, 99)})
    assert res["cap2"]["refused"] == 1
    assert res["cap2"]["refused_r"] == 2.0
    # The reference arm took it, so the difference is arithmetic.
    assert res["unlimited"]["cumulative_r"] == 2.0
    assert res["cap2"]["cumulative_r"] == 0.0


def test_exposure_is_a_count_of_r_never_a_euro_figure():
    b = bk.Book(bk.POLICIES["unlimited"])
    b.offer(_card("a"))
    b.offer(_card("b"))
    assert b.exposure_r() == 2.0
    b.close("a")
    assert b.exposure_r() == 1.0


def test_render_names_who_decides_the_threshold():
    """The machinery is the agent's; the level at which a rule bites is
    Vincent's (CLAUDE.md 2026-08-12)."""
    text = bk.render(bk.replay([_card("a")], {"a": _res(1.0, 1)}))
    assert "Vincent" in text
    assert "R refusé" in text
