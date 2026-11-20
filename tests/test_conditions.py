"""CONDITIONS (Vincent, 2026-11-13: « Oui à la fusion de Context et Setup. Appelle le volet "Conditions" »): a simple
strategy in three parts — Conditions, what must be true, grouped by Data's families; Trigger; Plan. The rules kept as
they were: each condition its role, period, threshold and switch; the ideas judged the same; former ideas and trades
read as before."""
from __future__ import annotations

import copy
import re

import pytest

from openinterests.research.momentum_breakout import readings
from openinterests.research.strategies import builder_simple, starting
from openinterests.app import playbook


def _defaults():
    return [dict(copy.deepcopy(rules), name=name) for _id, name, rules in starting.STARTING]


def test_a_condition_s_family_is_data_s():
    assert readings.family_of({"element": "m.reading", "params": {"reading": "Short build-up", "window": "24h"}}) \
        == "positioning"
    assert readings.family_of({"element": "m.level", "params": {"level": "VWAP 1D"}}) == "price"
    assert readings.family_of({"element": "m.change", "params": {"metric": "price_change", "window": "7d"}}) == "price"
    assert readings.family_of({"element": "m.x", "params": {"metric": "spot_cvd_pct", "window": "24h"}}) == "pressure"
    #: THE QUESTION DATA SHOWS IT UNDER (framing 61, review 2): the funding with the book
    assert readings.family_of({"element": "m.x", "params": {"metric": "funding"}}) == "book"


def test_the_fiche_says_conditions_grouped_by_question_then_trigger_and_plan():
    """Since Strategies' lot 4: by Data's family, its order and names (`readings.by_family`), as the screener groups them."""
    d = next(d for d in _defaults() if d["name"].startswith("Short build-up"))
    got = [(k, fam) for k, fam, *_ in playbook.parts_grouped(d)]
    conds = [c for c in d["selection"]["criteria"] if c.get("role") in playbook.CONDITION_ROLES]
    assert got[:2] == [("Conditions", name) for name, _ in readings.by_family(conds)]
    assert [k for k, *_ in playbook.parts(d)][:2] == ["Conditions", "Conditions"]
    assert "Context" not in [k for k, *_ in playbook.parts(d)] and "Setup" not in [k for k, *_ in playbook.parts(d)]


@pytest.mark.parametrize("i", range(3))
def test_the_builder_s_fields_give_back_the_very_same_rules(i):
    """Equivalence: every role, period, threshold, switch, the trigger and the plan — byte for byte."""
    d = _defaults()[i]
    again = starting.simple_rules(builder_simple.fields_of(d))
    assert again["selection"]["criteria"] == d["selection"]["criteria"]
    assert again["result"]["composition"] == d["result"]["composition"]


def test_a_paused_condition_and_a_former_setup_one_keep_their_role_and_switch():
    d = _defaults()[1]
    f = builder_simple.fields_of(d)
    f["setup"][0]["on"] = False
    rules = starting.simple_rules(f)
    pre = [c for c in rules["selection"]["criteria"] if c["role"] == "precondition"]
    assert pre and pre[0]["enabled"] is False


def test_conditions_alone_in_a_former_setup_still_make_a_strategy():
    f = builder_simple.fields_of(_defaults()[1])
    f["setup"], f["context"] = f["context"] + f["setup"], []
    assert starting.simple_rules(f)["selection"]["criteria"]
    f["setup"] = [dict(c, on=False) for c in f["setup"]]
    with pytest.raises(ValueError, match="at least one Condition"):
        starting.simple_rules(f)


def test_the_builder_shows_three_parts_and_no_context_nor_setup():
    page = builder_simple.page(None, "x", _defaults()[1], name="Short build-up · Breakdown")
    assert '["conditions","trigger","plan"]' in page.replace(" ", "")
    assert 'T={conditions:"Conditions"' in page.replace(" ", "")
    assert '"Context"' not in page and '"Setup"' not in page


def test_an_idea_s_card_says_its_conditions_by_family_a_former_idea_included():
    """An idea born with Context and Setup reads as Conditions: its values keep their roles, both are conditions."""
    from openinterests.research.momentum_breakout import idea_card
    from tests.test_ideas_asset import ROW, _idea
    html = idea_card.card(_idea(), ROW, mark=None, open_=True, use=False)
    why = html.split('class="iwhy"')[1]
    assert re.findall(r'<div class="ig">([^<]+)</div>', why) == ["Conditions", "Trigger · Mainnet"]
    assert '<div class="if">' in why and ">Context<" not in why and ">Setup<" not in why
    #: ITS FAMILY ALONE, THEN THE CONDITION IN ITS MEASURES' WORDS (lot 4 review, round 5): never a setup's name as if it
    #: were a reading (« Positioning · Short build-up » before)
    assert (f'<div class="if">{readings.family_name("positioning")}</div><div class="iw"><span class="cw">'
            "Price ↓ · OI ↑ · 24h</span></div>") in why and "Short build-up" not in why


def test_an_idea_s_card_writes_its_conditions_exactly_as_the_strategy_s_page():
    """Lot 4 review, round 5 (from lot 2's): the idea card on an asset wrote « Spot / perps pressure · Spot bid » where
    the library and the strategy's page write « CVD spot > 0 · perps < 0 · 24h » — one strategy, one wording, one order
    (`readings.by_family`)."""
    import html as _html
    import tempfile
    from openinterests.research import ideas
    from openinterests.research.momentum_breakout import idea_card
    from tests.test_ideas_asset import ROW, _idea
    card = idea_card.card(_idea(), ROW, mark=None, open_=True, use=False)
    got = [_html.unescape(w) for w in re.findall(r'<span class="cw">([^<]*)</span>', card)]
    with tempfile.TemporaryDirectory() as root:
        ideas.install(root, now_iso="2026-11-13T09:00:00.000Z")
        page = playbook.fiche(root, "short-build-up-breakdown")
    conds = page.split('class="pcard scard scond"')[1].split("</section>")[0]
    assert got == [_html.unescape(w) for w in re.findall(r'<span class="pv">([^<]*)</span>', conds)] and len(got) == 2


@pytest.mark.parametrize("case", ["idea", "condition fails", "setup fails", "trigger fails", "not read"])
def test_the_ideas_judged_on_conditions_are_the_ideas_judged_before(case):
    """Positive, negative and missing data (Vincent, 2026-11-13: « vérifie cette équivalence »): the strategy as the
    Builder's Conditions give it back judges each case exactly as the strategy kept."""
    from decimal import Decimal as D
    from openinterests.research import ideas
    from tests.test_ideas_judge import _doc, _four, _reading, _spot_bid
    row, four = {"idea": (_spot_bid(), None), "condition fails": (_spot_bid(cvd_perps={"24h": D("1000")}), None),
                 "setup fails": (_spot_bid(price_change={"24h": D("-0.1")}), None),
                 "trigger fails": (_spot_bid(), _four(last=(100, 100.9, 99.8, 100.8))),
                 "not read": ({k: v for k, v in _spot_bid().items() if k != "cvd_perps"}, None)}[case]
    kept = _doc(0)
    again = dict(kept, **starting.simple_rules(builder_simple.fields_of(kept)))
    a, b = ideas.judge(kept, _reading(four=four), row, sz=2), ideas.judge(again, _reading(four=four), row, sz=2)
    assert a == b and (a[0] is not None) == (case == "idea")
    assert (case == "not read") == (a[0] is None and a[1].startswith(ideas.UNDECIDED))
