"""IDENTIFIABLE LEVELS, IN WORDS AND ON THE CHART (Mainnet readiness plan, revision 4 — lot N3): the trigger names its
level by its real name, never an extreme renamed « resistance » — « 1H close > B », « 1H close > previous week high »,
« 1H close > last swing high »; a wait's sealed level by its origin, a name its period's turn never makes wrong —
« Weekly high of 13 Oct »; the mobile families' words unchanged; the chart draws a fixed level at its value."""
from __future__ import annotations

from decimal import Decimal as D

import pytest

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


def test_a_wait_s_page_names_its_sealed_level_in_the_chart_never_a_second_price_label(tmp_path, sdk_types):
    """Review of cf158885: the trigger's line bore a price with no name, a second « 3.5000 » beside the limit's. It is
    named in the chart, on its unit's chart, as the configuration's B and C — never in the price column."""
    import json
    import re
    from openinterests.app import market_page as market
    from openinterests.account import profile
    from tests.test_prepared_entry_wait_page import a_wait, fiche_of
    s = a_wait(tmp_path)
    now = s.tn.sc.t * 1000
    bars = [{"t": now - (60 - i) * 14_400_000, "T": now - (59 - i) * 14_400_000 - 1, "o": "3.3", "h": "3.5", "l": "3.2",
             "c": "3.4", "v": "1"} for i in range(60)]

    def payload():
        html = market.plan_view(profile.attach(s.tn.sc.root, fiche_of(s)), candles=bars, capture=None, marks={},
                                account=None, now_ms=now)
        return json.loads(re.search(r'"keys":(\[[^\]]*\])', html).group(1)), re.search(r'"named":(\[[^\]]*\])', html)
    keys, named = payload()
    assert named is None                                                             # a mobile family: no line
    from openinterests.research import recommendations as recs
    recs.write_waiting(s.tn.sc.root, dict(s.w, waiting=dict(s.w["waiting"], sealed=True, kind="b", name="B",
                                                             origin_ms=now, index=1, words="1H close > B")))
    after, named = payload()
    assert after == keys                                                             # no price label of its own
    #: awaited: drawn on every unit as the threshold (the four journeys' review, 2026-10-29)
    assert json.loads(named.group(1)) == [{"price": 3.45, "title": "B", "tf_s": 3600, "kind": "trigger", "awaited": True}]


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


from tests.test_wiring_frontier import sdk_types  # noqa: E402,F401 - fixture


@pytest.mark.render
def test_the_chart_frames_and_names_the_trigger_once_and_hides_a_name_out_of_its_frame():
    """Review of cf158885 and N3's demonstration: the trigger's level out of the frame, its name laid over the tabs, two
    names for B. In a real browser, Hyperliquid unreachable: the 4h chart frames the trigger's level and names it once;
    a configuration's level out of the frame keeps its name hidden."""
    import re
    playwright = pytest.importorskip("playwright.sync_api")
    from openinterests.research import recommendations as recs
    from openinterests.research.momentum_breakout import chart
    from openinterests.app import market_page as market, web
    from tests.test_recommendations_trader import a_rec
    close = 1_790_000_000_000 // 14_400_000 * 14_400_000
    bars = [{"t": close - (60 - i) * 14_400_000, "o": "3.3", "h": "3.5", "l": "3.2", "c": str(3.3 + i / 400)}
            for i in range(60)]
    f = recs.as_fiche(a_rec(close // 1000), now_ms=close)
    base = dict(chart.payload(f, bars, mode="pre", until_ms=close), net="main")

    def shown(named):
        p = dict(base, trigger={"named": named})
        page = ("<!doctype html><html><head><meta charset=\"utf-8\">" + web.CSS + "</head><body>" + market.chart_html(p)
                + "</body></html>")
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            pg = b.new_page()
            pg.route(re.compile(r"https://.*"), lambda r: r.abort())
            pg.route("http://oi.test/lwc.js", lambda r: r.fulfill(status=200, content_type="application/javascript",
                                                                   body=chart.library()))
            pg.route("http://oi.test/", lambda r: r.fulfill(status=200, content_type="text/html", body=page))
            pg.goto("http://oi.test/")
            pg.wait_for_timeout(1500)
            got = pg.eval_on_selector_all(".oinamed", "ns => ns.filter(n => !n.hidden).map(n => n.textContent)")
            b.close()
        return got
    on_b = [{"price": 4.6, "title": "B", "tf_s": 14400, "kind": "trigger"},
            {"price": 4.6, "title": "B · Daily", "tf_s": 86400, "kind": "configuration"}]
    assert shown(on_b) == ["B"]                                                       # framed, named once
    #: a wait's level awaited: on every unit, named as the threshold (the four journeys' review, 2026-10-29)
    assert shown([dict(on_b[0], tf_s=3600, awaited=True)]) == ["Trigger · B"]
    assert shown([{"price": 4.6, "title": "B · Daily", "tf_s": 86400, "kind": "configuration"}]) == []   # out: hidden


def test_a_trigger_says_a_fixed_threshold_by_its_price_a_mobile_one_by_its_rule():
    """Reviews of 86252c6a: a trigger on B reads its threshold — « 1H close > $12.000 » —, B stays the chart's mark of
    the structure; a fixed level its name and its price; an N-candle high or an EMA its rule alone — it moves, it is
    no fixed threshold (the cap is the figure fixed at Confirm). Page and Telegram alike."""
    from openinterests.research.momentum_breakout import telegram as tg, trade_view
    mobile = {"words": "1H close > 6-candle high", "level": "3.45"}
    b = {"words": "1H close > B", "level": "12", "sealed": True, "kind": "b"}
    week = {"words": "1H close > Weekly high of 21 Sep", "level": "3.5", "sealed": True, "kind": "period"}
    page = lambda w: trade_view.wait_trigger({"wait": w})                                 # noqa: E731
    assert page(mobile) == "1H close > 6-candle high"
    assert page(b) == "1H close > $12.000"
    assert page(week) == "1H close > Weekly high of 21 Sep · $3.5000"
    assert page(dict(b, words="1H close < B′")) == "1H close < $12.000"
    said = lambda w: tg.trigger_line({"wait": w})                                         # noqa: E731
    assert said(mobile) == "Trigger <b>1H close &gt; 6-candle high</b>"
    assert said(b) == "Trigger <b>1H close &gt; 12.000</b>"
    assert said(week) == "Trigger <b>1H close &gt; Weekly high of 21 Sep</b> · 3.5000"


def test_a_prepared_entry_s_card_never_repeats_its_trigger_in_its_roles(tmp_path, sdk_types):
    """Review of 86252c6a: after « Trigger », the card's foot repeated « Entry · 1H · Close above B »."""
    from openinterests.research import recommendations_telegram as rt
    from tests.test_prepared_entry_wait_page import a_wait
    s = a_wait(tmp_path)
    roles = [["Setup", ["Daily · Pullback A-B-C"]], ["Entry", ["1H · Close above B"]]]
    card = rt.card(dict(s.w, roles=roles), 1, price=(D("3.45"), s.tn.sc.t * 1000), off="x")
    assert "<b>Setup</b> Daily · Pullback A-B-C" in card and "<b>Entry</b>" not in card
    plain = {k: v for k, v in s.w.items() if k != "waiting"}
    assert "<b>Entry</b> 1H · Close above B" in rt.card(dict(plain, roles=roles, status="open"), 1,
                                                       price=(D("3.45"), s.tn.sc.t * 1000), off="x")


def test_a_wait_on_b_reads_its_threshold_from_its_own_record(tmp_path, sdk_types):
    """Found on the demonstration's card: its record's view carried the seal, not the level's kind."""
    from openinterests.research import recommendations as recs
    from openinterests.research import recommendations_telegram as rt
    from openinterests.research.momentum_breakout import trade_view
    from tests.test_prepared_entry_wait_page import a_wait
    s = a_wait(tmp_path)
    w = dict(s.w, waiting=dict(s.w["waiting"], words="1H close > B", level="3.45", sealed=True, kind="b", index=1))
    assert trade_view.wait_trigger(recs.as_fiche(w)) == "1H close > $3.4500"
    card = rt.card(w, 1, price=(D("3.45"), s.tn.sc.t * 1000), off="x")
    assert "Trigger <b>1H close &gt; 3.4500</b>\n" in card, card
