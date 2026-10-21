"""IDENTIFIABLE LEVELS, IN WORDS AND ON THE CHART (Mainnet readiness plan, revision 4 — lot N3): the trigger names its
level by its real name, never an extreme renamed « resistance » — « 1H close > B », « 1H close > previous week high »,
« 1H close > last swing high »; a wait's sealed level by its origin, a name its period's turn never makes wrong —
« Weekly high of 13 Oct »; the mobile families' words unchanged; the chart draws a fixed level at its value."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.research.strategies import armed
from tests.test_prepared_entry_identifiable_levels import level_doc
from tests.test_strategies_arming import b_doc

OCT13 = 1_791_842_400_000                         # Monday 13 Oct 2026, 00:00 Paris (22:00 UTC the day before)


def test_the_trigger_names_its_level_by_its_real_name():
    assert armed.entry_words(b_doc()) == "1H close > 6-candle high"                 # a mobile family's, unchanged
    assert armed.entry_words(level_doc(kind="b")) == "1H close > B"
    assert armed.entry_words(level_doc(kind="pivot", side="high", strength="2")) == "1H close > last swing high"
    assert armed.entry_words(level_doc(kind="period", period="Weekly", level="prev_high")) == "1H close > previous week high"
    assert armed.entry_words(level_doc(kind="period", period="Daily", level="open")) == "1H close > Daily open"
    assert "resistance" not in " ".join(armed.entry_words(level_doc(kind="period", period=p, level="prev_high"))
                                        for p in ("4H", "Daily", "Weekly", "Monthly", "Quarterly", "Yearly"))


def test_a_sealed_level_is_named_by_its_origin():
    d = level_doc(kind="period", period="Weekly", level="prev_high")
    level = {"index": 1, "origin_ms": OCT13, "kind": "period"}
    assert armed.entry_words(d, level) == "1H close > Weekly high of 13 Oct"
    d = level_doc(kind="pivot", side="high", strength="2")
    assert armed.entry_words(d, dict(level, origin_ms=OCT13 + 30 * 3_600_000)) == "1H close > swing high of 14 Oct 06:00"
    for period, said in (("4H", "4H high of 13 Oct 00:00"), ("Monthly", "Monthly high of Oct 2026"),
                         ("Quarterly", "Quarterly high of Q4 2026"), ("Yearly", "Yearly high of 2026")):
        assert armed.entry_words(level_doc(kind="period", period=period, level="prev_high"), level) == f"1H close > {said}"
    #: another criterion's seal names nothing here
    assert armed.entry_words(d, dict(level, index=0)) == "1H close > last swing high"


def test_a_wait_s_page_draws_its_sealed_level_at_its_value(tmp_path, sdk_types):
    import json
    import re
    from openinterests.research.momentum_breakout import market, profile
    from tests.test_prepared_entry_wait_page import a_wait, fiche_of
    s = a_wait(tmp_path)
    now = s.tn.sc.t * 1000
    bars = [{"t": now - (60 - i) * 14_400_000, "T": now - (59 - i) * 14_400_000 - 1, "o": "3.3", "h": "3.5", "l": "3.2",
             "c": "3.4", "v": "1"} for i in range(60)]
    keys = lambda: re.search(r'"keys":(\[[^\]]*\])', market.plan_view(   # noqa: E731
        profile.attach(s.tn.sc.root, fiche_of(s)), candles=bars, capture=None, marks={}, account=None, now_ms=now)).group(1)
    assert "3.45" not in keys()                                                     # a mobile family: no line
    from openinterests.research import recommendations as recs
    recs.write_waiting(s.tn.sc.root, dict(s.w, waiting=dict(s.w["waiting"], sealed=True, kind="b", name="B",
                                                             origin_ms=now, index=1)))
    assert json.loads(keys())[-1] == {"price": 3.45, "title": ""}


from tests.test_wiring_frontier import sdk_types  # noqa: E402,F401 - fixture


def test_the_conditions_never_repeat_an_identifiable_level_s_trigger():
    """Found on N3's screens: « Level · close above B — — » under Conditions — the trigger, said by Entry and Why."""
    from openinterests.research.strategies import trade_top
    f = {"plan_id": "p", "instrument": "AVAX", "rec_signal": {"verdicts": []}}
    for d in (level_doc(kind="b"), level_doc(kind="period", period="Weekly", level="prev_high"),
              level_doc(kind="pivot", side="high", strength="2")):
        assert trade_top.checklist(f, d, capture=None, now_ms=0)["rows"] == []


def test_the_builder_s_card_and_why_name_the_trigger_as_its_choice():
    """Found on N3's screens: « Level · close above B » — the choice reads « Close above B », its rule the same."""
    from openinterests.research.strategies import words
    crit = lambda **p: level_doc(**p)["selection"]["criteria"][1]                         # noqa: E731
    assert words.rule_name(crit(kind="b")) == "Close above B"
    assert words.rule_name(crit(kind="pivot", side="high", strength="2")) == "Close above the last swing high"
    assert words.rule_name(crit(kind="period", period="Weekly", level="prev_high")) == "Close above the previous week high"
    assert words.rule_name(crit(kind="period", period="Daily", level="open")) == "Close above the Daily open"
