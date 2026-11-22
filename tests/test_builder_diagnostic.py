"""THE BUILDER'S DIAGNOSTIC (D4; Vincent, 2026-11-13: « maquette validée comme direction », the funnel Conditions →
Trigger since Context and Setup are one part): at any time, on the data the hourly pass kept, how many markets meet the
Conditions, then the Trigger at the last close — hold, don't, no data —, the markets that meet the Conditions, the
instants of the data; no idea created. Apart, the ideas really produced at that close, by the rules in service then:
judged, data late, not yet judged, or its window passed — never the draft's."""
from __future__ import annotations

from decimal import Decimal as D

from openinterests.ideas import trade_ideas as ideas
from tests.test_ideas_judge import C, PREVIEW, _preview_root

H = 3_600_000


def test_at_any_time_the_funnel_conditions_then_trigger_its_markets_and_the_data_s_instant(tmp_path, monkeypatch):
    """X meets everything, Y's Spot bid does not hold, Z meets the Conditions but no 4H candle of it is kept."""
    for at in (C + 20 * 60_000, C + 200 * 60_000):            # within the pass's window and long after: it answers
        _preview_root(tmp_path, monkeypatch, at)
        before = sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*"))
        out = ideas.diagnose(tmp_path, PREVIEW, now_ms=at)
        assert out["markets"] == 3 and out["data_ms"] == [at, at] and out["close_ms"] == C
        assert out["conditions"] == {"hold": 2, "no": 1, "no_data": 0}
        assert out["trigger"] == {"hold": 1, "no": 0, "no_data": 1}
        assert [(m["coin"], m["trigger"]) for m in out["list"]] == [("X", "hold"), ("Z", "no_data")]
        assert sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*")) == before      # no idea, nothing written


def test_a_condition_not_read_is_no_data_never_a_no(tmp_path, monkeypatch):
    import json
    from openinterests.market import markets_facts as mf
    _preview_root(tmp_path, monkeypatch, C + 20 * 60_000)
    doc = json.loads((tmp_path / mf.FILE).read_text())
    del doc["markets"]["Z"]["cvd_perps"]
    (tmp_path / mf.FILE).write_text(json.dumps(doc))
    out = ideas.diagnose(tmp_path, PREVIEW, now_ms=C + 20 * 60_000)
    assert out["conditions"] == {"hold": 1, "no": 1, "no_data": 1}


def test_a_close_s_real_ideas_are_said_by_how_the_pass_judged_it_and_by_which_version(tmp_path):
    """The objection (IMPORTANT): an idea of the past is the rules' in service then — its version said —, never the
    draft's; « already judged » is gone: judged, its data late, not yet judged, its window passed."""
    book = {"ideas": {"a": {"id": "a", "strategy": "s", "coin": "X", "close_ms": C, "version": 3, "direction": "long"}},
            "judged": {}, "how": {"s|X": {"close_ms": C, "at_ms": C + 20 * 60_000, "version": 3},
                                  "s|Y": {"close_ms": C, "at_ms": C + 21 * 60_000, "version": 3},
                                  "s|Z": {"close_ms": C, "at_ms": C + 80 * 60_000, "version": 3, "late": True}}}
    got = ideas.produced(book, "s", unit="4h", now_ms=C + 2 * H)
    assert got == {"close_ms": C, "unit": "4h", "state": "judged", "at_ms": C + 21 * 60_000, "ideas": ["X"], "late": 1,
                   "version": 3, "judged": 2}
    assert ideas.produced({"ideas": {}, "judged": {}, "how": {}}, "s", unit="4h", now_ms=C + 10 * 60_000) == {
        "close_ms": C, "unit": "4h", "state": "pending", "until_ms": C + ideas.COVER_MS}
    assert ideas.produced({"ideas": {}, "judged": {}, "how": {}}, "s", unit="4h", now_ms=C + 2 * H) == {
        "close_ms": C, "unit": "4h", "state": "passed", "next_ms": C + 4 * H}
    late = {"ideas": {}, "judged": {}, "how": {"s|Z": {"close_ms": C, "at_ms": C + 80 * 60_000, "version": 3,
                                                       "late": True}}}
    assert ideas.produced(late, "s", unit="4h", now_ms=C + 2 * H)["state"] == "late"


def test_the_pass_records_how_it_judged_each_close_and_by_which_version(tmp_path, monkeypatch):
    from tests.test_ideas_judge import _doc, _reading, _spot_bid
    book = {"ideas": {}, "judged": {}}
    ideas.update(book, [_doc(0, version=4)], _reading(), _spot_bid(), sz=2, now_ms=C + 20 * 60_000)
    assert book["how"]["spot-bid-breakout|X"] == {"close_ms": C, "at_ms": C + 20 * 60_000, "version": 4, "unit": "4h"}
    book = {"ideas": {}, "judged": {}}
    ideas.update(book, [_doc(0, version=4)], _reading(at=C + 80 * 60_000), _spot_bid(), sz=2, now_ms=C + 80 * 60_000)
    assert book["how"]["spot-bid-breakout|X"]["late"] is True


def test_the_check_of_a_saved_strategy_says_its_produced_ideas_its_version_and_whether_active(tmp_path, monkeypatch):
    from openinterests.ideas.strategies import starting, store
    _preview_root(tmp_path, monkeypatch, C + 20 * 60_000)
    starting.install(tmp_path, now="2026-11-12T12:00:00.000Z")
    out = ideas.check(tmp_path, {"fields": PREVIEW, "id": "spot-bid-breakout"}, now_ms=C + 20 * 60_000)
    assert out["conditions"]["hold"] == 2
    assert out["produced"]["state"] == "pending" and out["produced"]["saved"] == 1
    assert out["produced"]["active"] == ("spot-bid-breakout" in store.observed(tmp_path))
    assert "produced" not in ideas.check(tmp_path, {"fields": PREVIEW}, now_ms=C + 20 * 60_000)    # a new draft


def test_a_check_is_never_published_and_lends_no_one_s_production_to_a_draft(tmp_path, monkeypatch):
    """Plan A6, lot 4 (mandate §4.4, « Un aperçu n'est jamais publié »): a Check writes nothing to the ideas' book — its
    ideas go to its author's answer alone —, and an id never saved gets no production, whoever's strategy it names."""
    from openinterests.ideas.strategies import starting
    _preview_root(tmp_path, monkeypatch, C + 20 * 60_000)
    starting.install(tmp_path, now="2026-11-12T12:00:00.000Z")
    book = tmp_path / ideas.DIR / ideas.FILE
    before = book.read_bytes() if book.exists() else None
    out = ideas.check(tmp_path, {"fields": PREVIEW, "id": "never-saved-x"}, now_ms=C + 20 * 60_000)
    assert out["conditions"]["hold"] == 2 and "produced" not in out
    assert (book.read_bytes() if book.exists() else None) == before
    assert not (tmp_path / ideas.DIR / ideas.PENDING).exists()


import pytest  # noqa: E402

from tests.test_markets_columns_browser import browser  # noqa: E402,F401


@pytest.mark.render
@pytest.mark.journey
def test_the_builder_s_check_answers_long_after_the_close_and_never_lends_the_draft_past_ideas(tmp_path, monkeypatch,
                                                                                              browser):
    """« Aperçu inutilisable » (a family of defects, Vincent 2026-11-13): 200 minutes after the close it answers; the
    ideas of the last close say the rules that produced them, « not your changes » once the draft changed."""
    import json
    import re
    from openinterests.app import ui
    from openinterests.ideas.strategies import builder_simple
    from openinterests.ideas.strategies import starting
    at = C + 200 * 60_000
    _preview_root(tmp_path, monkeypatch, at)
    starting.install(tmp_path, now="2026-11-12T12:00:00.000Z")
    got = ideas.check(tmp_path, {"fields": PREVIEW, "id": "spot-bid-breakout"}, now_ms=at)
    html = ui.shell("Playbook", "Portfolio", builder_simple.page(
        tmp_path, "spot-bid-breakout", starting.STARTING[0][2], name="Spot bid · Breakout"))
    assets = ui.assets()
    p = browser.new_page(viewport={"width": 1280, "height": 900})

    def serve(r):
        path = r.request.url.split("http://oi.test/", 1)[-1].split("?")[0]
        if path == "api/strategies/ideas-preview":
            return r.fulfill(status=200, content_type="application/json", body=json.dumps(got))
        if path in assets:
            return r.fulfill(status=200, body=assets[path], content_type="text/css" if path.endswith(".css")
                             else "application/javascript")
        if path == "watchlist/x/simple/":
            return r.fulfill(status=200, content_type="text/html", body=html)
        return r.abort()
    p.route(re.compile(r".*"), serve)
    p.goto("http://oi.test/watchlist/x/simple/")
    p.click("#brun")
    p.wait_for_selector(".bstep")
    text = p.inner_text("#bpv")
    assert "Conditions" in text and "2 hold" in text and "Trigger" in text and "Conditions hold · 2" in text
    assert "No idea can come from it now" in text and "not your changes" not in text
    p.click('[data-dir="short"]')                                          # the draft changes
    p.click("#brun")
    p.wait_for_selector(".bprod")
    assert "From the saved rules, not your changes" in p.inner_text("#bpv")


def test_every_market_is_said_at_the_panel_s_one_close_and_stale_facts_are_no_data(tmp_path, monkeypatch):
    """Independent review of 536b91b2, finding 1: Z read before the close shown was counted at the previous close under
    the new one's name; facts two days old counted as « now »."""
    import json
    from openinterests.market import markets_facts as mf
    _preview_root(tmp_path, monkeypatch, C + 20 * 60_000)
    doc = json.loads((tmp_path / mf.FILE).read_text())
    doc["at"]["Z"] = C - 10 * 60_000                         # read before the 12:00 close: no trigger said at 12:00
    doc["at"]["Y"] = C - 48 * H                              # two days old: not « now »
    (tmp_path / mf.FILE).write_text(json.dumps(doc))
    out = ideas.diagnose(tmp_path, PREVIEW, now_ms=C + 20 * 60_000)
    assert out["close_ms"] == C and out["data_ms"] == [C - 10 * 60_000, C + 20 * 60_000]
    assert dict((m["coin"], m["trigger"]) for m in out["list"])["Z"] == "no_data"
    assert out["conditions"]["no_data"] == 1 and out["markets"] == 3


def test_a_close_being_judged_says_so_until_its_window_ends(tmp_path):
    """Finding 2: the pass writes market by market for most of an hour — « judged » only once its window has passed."""
    book = {"ideas": {}, "judged": {}, "how": {"s|X": {"close_ms": C, "at_ms": C + 25 * 60_000, "version": 2}}}
    got = ideas.produced(book, "s", unit="4h", now_ms=C + 35 * 60_000)
    assert got["state"] == "judging" and got["judged"] == 1 and got["until_ms"] == C + ideas.COVER_MS
    assert ideas.produced(book, "s", unit="4h", now_ms=C + 2 * H)["state"] == "judged"
    assert got["unit"] == "4h"


def test_a_book_written_before_the_record_falls_back_on_the_close_s_ideas(tmp_path):
    """Finding 5: ideas judged before `how` existed are still said, never « no idea can come »."""
    book = {"ideas": {"a": {"id": "a", "strategy": "s", "coin": "X", "close_ms": C, "version": 2,
                            "judged_at_ms": C + 22 * 60_000}}, "judged": {}}
    got = ideas.produced(book, "s", unit="4h", now_ms=C + 2 * H)
    assert got["state"] == "judged" and got["ideas"] == ["X"] and got["version"] == 2


def test_the_trigger_step_counts_the_trigger_alone(tmp_path, monkeypatch):
    """Finding 6: a close past the level whose plan the judge refuses is a trigger, never « no trigger »."""
    from openinterests.ideas import trade_ideas as I
    _preview_root(tmp_path, monkeypatch, C + 20 * 60_000)
    monkeypatch.setattr(I, "plan_of", lambda *a, **k: "stop not under the entry bound")
    out = I.diagnose(tmp_path, PREVIEW, now_ms=C + 20 * 60_000)
    assert dict((m["coin"], m["trigger"]) for m in out["list"])["X"] == "hold"


def test_a_close_s_ideas_are_those_of_its_unit_never_another_unit_s_at_the_same_instant():
    """Codex's review of ca10ff87 (P2): a 4H strategy saved as Daily — the 4H ideas of midnight, a Daily close too, were
    said « Ideas of the Daily close ». A record and an idea carry their unit; only the unit asked is said."""
    midnight = C - 12 * H                                        # C is 12:00 UTC: 00:00 is both a 4H and a Daily close
    book = {"ideas": {"a": {"id": "a", "strategy": "s", "coin": "X", "close_ms": midnight, "unit": "4h", "version": 1}},
            "judged": {}, "how": {"s|X": {"close_ms": midnight, "at_ms": midnight + 20 * 60_000, "version": 1,
                                          "unit": "4h"}}}
    assert ideas.produced(book, "s", unit="Daily", now_ms=midnight + 2 * H)["state"] == "passed"
    assert ideas.produced(book, "s", unit="4h", now_ms=midnight + 2 * H)["ideas"] == ["X"]


def test_the_pass_records_the_unit_it_judged():
    from tests.test_ideas_judge import _doc, _reading, _spot_bid
    book = {"ideas": {}, "judged": {}}
    ideas.update(book, [_doc(0)], _reading(), _spot_bid(), sz=2, now_ms=C + 20 * 60_000)
    assert book["how"]["spot-bid-breakout|X"]["unit"] == "4h"
