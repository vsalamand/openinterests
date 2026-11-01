"""THE CYCLE WITHOUT DURATION (Builder cadrage 42, § 2; Vincent 2026-11-01, « Maintenant »): a version in the contract's
form has no validity — its proposal and its order not filled end by their events alone (R1's failures, the Target or the
stop first, Reject, the invalidation, a newer proposal). Its record carries the « no end » mark; its card, its list, its
page and its sealed sheet say no « Valid until » and no « left »; the trader never ends its order for a validity. A
version saved before keeps its validity, said as before (§ 4)."""
from __future__ import annotations

from openinterests.research import recommendations as recs
from openinterests.research import recommendations_telegram as rt
from openinterests.research.momentum_breakout import trade_view
from openinterests.research.strategies import engine
from tests.test_contract_ends import contract
from tests.test_strategies_arming import BREAK, CONF
from tests.test_strategies_hourly_engine import pass_at, put_in_service, root  # noqa: F401 - fixture


def _issued(root, d=None):
    put_in_service(root, d=d)
    pass_at(root, CONF)
    assert pass_at(root, BREAK)["issued"] == 1
    [r] = engine.recommendations(root)
    return r


def test_a_new_form_recommendation_has_no_validity_and_never_expires(root):
    r = _issued(root, contract())
    assert recs.endless(r) and r["valid_until_ms"] == recs.NO_END_MS
    assert [x["id"] for x in recs.open_ones(root, BREAK + 400 * 24 * 3_600_000)] == [r["id"]]


def test_a_version_before_keeps_its_validity(root):
    r = _issued(root)
    assert not recs.endless(r) and r["valid_until_ms"] < recs.NO_END_MS


def test_its_card_its_list_and_its_page_say_no_validity_and_no_time_left(root):
    r = _issued(root, contract())
    text = rt.card(r, 7, off=None)
    assert "Valid until" not in text and "2100" not in text
    group = {"moment": "Close · 14:00 Paris", "at_ms": BREAK}
    listed = rt.list_text(group, [{"r": r, "state": "to decide", "rr": None, "off": None}], now_ms=BREAK)
    assert "Valid until" not in listed and "until" not in listed
    f = recs.as_fiche(r)
    assert f["no_end"] and trade_view.decide_status(f, own=None, now_ms=BREAK) == ""
    before = recs.as_fiche(dict(r, ends=None))
    assert "no_end" not in before and "left" in trade_view.decide_status(before, own=None, now_ms=BREAK)


def test_every_card_path_and_a_mixed_list_say_no_validity_for_the_new_form(root):
    """The card of a recommendation without limits to choose (its own path), and a list where it sits beside a version
    before's: the version before's validity is said; the new form's never, neither on its line nor on its subheader."""
    r = _issued(root, contract())
    plain = {k: v for k, v in r.items() if k != "entry_options"}
    assert "Valid until" not in rt.card(plain, 7, off=None)
    #: a short, its own grammar
    assert "Valid until" not in rt.card(dict(plain, direction="short"), 7, off=None)
    assert "Valid until" in rt.card(dict(plain, direction="short", ends=None, valid_until_ms=BREAK + 3_600_000), 7, off=None)
    assert "Valid until" in rt.card(dict(plain, ends=None, valid_until_ms=BREAK + 3_600_000), 7, off=None)
    old = dict(r, ends=None, valid_until_ms=BREAK + 3_600_000, id="other--AVAX")
    group = {"moment": "Close · 14:00 Paris", "at_ms": BREAK}
    rows = [{"r": old, "state": "to decide", "rr": None, "off": None},
            {"r": dict(old, id="other--ETH", instrument="ETH"), "state": "to decide", "rr": None, "off": None},
            {"r": r, "state": "to decide", "rr": None, "off": None}]
    listed = rt.list_text(group, rows, now_ms=BREAK)
    assert listed.count("until") == 1 and "Valid until" in listed.splitlines()[1]
