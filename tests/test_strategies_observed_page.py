"""LOT 3 OF THE SWING PRODUCT MANDATE (« État observé »), its page: Observe and Stop observing in the Builder's ⋯
menu, confirmed in a sheet; an « Observed » state beside the others; an « Observed » section listing what the
version produced since its observation started, each with its reason; « Observed » on the Strategies list.
Nothing in Markets, nothing in Telegram (tests/test_strategies_observed_engine)."""
from __future__ import annotations

import json

import pytest

from openinterests.ideas import observed as obs
from openinterests.app import builder_page, strategy_pages as pages
from openinterests.ideas.strategies import store
from openinterests.ideas.strategies import editor as ed
from tests.test_strategies_activation import NOW, saved

SINCE = "2026-10-12T08:21:02.240Z"


def records(root, ident="fade"):
    """Two passes as the engine's script writes them: one before the observation started, one after."""
    head = {"version": 1, "sha256": "x"}
    plan = {"id": f"{ident}--XMR-1791950400000", "instrument": "XMR", "direction": "short",
            "entry": {"reference_price": "555.19", "worst_entry": "549.64", "how": "the close of the signal candle"},
            "stop": "555.69", "target": {"price": "537.54", "kind": "2 R"}, "valid_until": "2026-10-15T04:00:00.000Z",
            "verdicts": [{"element": "divergence", "label": "Divergence", "value": "564.0 → 572.34 · RSI 57.0 → 55.0",
                          "at_ms": 1791950400000}]}
    obs.write(root, {ident: dict(head, close="2026-10-11T04:00:00.000Z", at="2026-10-11T04:02:00.000Z",
                                 plans=[dict(plan, id=f"{ident}--OLD-1")], not_issued={})})
    obs.write(root, {ident: dict(head, close="2026-10-14T04:00:00.000Z", at="2026-10-14T04:02:00.583Z", plans=[plan],
                                 not_issued={"PONS": "daily.close_vs_ema: daily history too short"})})


@pytest.fixture
def root(tmp_path):
    store.seed(tmp_path)
    return tmp_path


def test_the_editor_lists_the_observed_records_since_the_observation_in_the_builder_s_words(root):
    saved(root, "fade")
    e = ed.Editor(root)
    assert e.observed("fade") == {"observed": None, "records": []}
    store.observe(root, "fade", now=SINCE)
    records(root)
    got = e.observed("fade")
    assert got["observed"] == {"version": 1, "since": SINCE}
    assert [(r["kind"], r["instrument"]) for r in got["records"]] == [("plan", "XMR"), ("not_issued", "PONS")]
    plan, none = got["records"]
    assert (plan["direction"], plan["close"], plan["entry"], plan["stop"], plan["target"]) == (
        "short", "2026-10-14T04:00:00.000Z", "549.64", "555.69", "537.54")
    assert plan["reasons"] == ["Divergence"]
    #: a reason the engine words by an element's id reads by the Builder's label
    assert none["reasons"] == ["Trend · daily history too short"]


def test_the_observed_list_is_grouped_by_market_newest_first(root):
    """UX-1 validated by Vincent (2026-10-14): one group per market, its most recent line first; the markets
    ordered by their latest line, newest first; a « No plan » line stays under its market."""
    saved(root, "fade")
    store.observe(root, "fade", now=SINCE)

    def plan(coin, close):
        return {"id": f"fade--{coin}-{close}", "instrument": coin, "direction": "long",
                "entry": {"worst_entry": "1"}, "stop": "0.9", "target": {"price": "1.2"}, "valid_until": close,
                "verdicts": [{"element": "m.rsi", "label": "RSI 14", "value": "60", "at_ms": 0}]}
    for close, plans, none in (("2026-10-12T12:00:00.000Z", [plan("ETH", "12")], {"PONS": "m.rsi: no value"}),
                               ("2026-10-13T00:00:00.000Z", [plan("SOL", "00")], {}),
                               ("2026-10-13T08:00:00.000Z", [plan("ETH", "08")], {"PONS": "m.rsi: still none"})):
        obs.write(root, {"fade": {"version": 1, "sha256": "x", "close": close, "at": close[:-8] + "02.000Z",
                                  "plans": plans, "not_issued": none}})
    got = ed.Editor(root).observed("fade")["markets"]
    assert [(g["instrument"], [(r["kind"], r["close"][8:13]) for r in g["records"]]) for g in got] == [
        ("ETH", [("plan", "13T08"), ("plan", "12T12")]),
        ("PONS", [("not_issued", "13T08"), ("not_issued", "12T12")]),
        ("SOL", [("plan", "13T00")])]


def test_the_strategies_list_says_observed(root):
    saved(root, "fade")
    store.observe(root, "fade", now=NOW)
    html = pages.catalogue(root)
    row = html[html.index('data-sid="fade"'):]
    #: NO LABEL ON THE LIST (Builder lot A; Vincent, 2026-11-01): its switch says Inactive; observed, it is listed
    #: after the active strategies, before the inactive ones — the live list sorts it so too
    assert "Observed" not in row[:row.index("</a>")] and 'aria-checked="false"' in row[:row.index("</a>")]
    assert 's.observed' in html


def test_the_observed_records_never_carry_a_button_to_decide():
    """No Approve, no Open, no link to a trade page: the observed list is read, never acted on."""
    js = builder_page.SCRIPT[builder_page.SCRIPT.index("function observedList"):]
    js = js[:js.index("function day(")]
    assert "Approve" not in js and "href" not in js and "<button" not in js and json.dumps("rec-") not in js
