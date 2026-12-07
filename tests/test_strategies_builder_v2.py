"""THE BUILDER OF CONFIGURATION → ENTRY (timeframe mandate, lot 4; the validated boards Main, EntrySheet,
BuilderDaily, BuilderDesktop): for a version on its units' closes —

- the editor sets the configuration at once (its kind, unit, written invalidation; its Setup criteria moved to its
  unit, a structure's criterion added) and the entry at once (at the confirmation, its Entry criteria removed; or a
  trigger, its criterion on the entry's unit, its wait written); a version before has neither;
- the catalogue says the A–B–C computed on 1h and Daily for such a version only;
- the Plan tab reads Configuration and Entry with their second lines, the criteria Setup and Entry, and the Entry
  sheet writes what it shows; at 400 and 1 280 px, no page error."""
from __future__ import annotations

import copy
import functools
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.app import builder_page
from openinterests.ideas.strategies import catalogue
from openinterests.ideas.strategies import editor as ed
from openinterests.ideas.strategies import evaluate as ev
from openinterests.ideas.strategies import document as doc, preview, store
from tests.test_strategies_configuration import crit, route_b
from tests.test_strategies_edit_page import _dashboard

ID, NOW = "pullback", "2026-10-17T12:00:00.000Z"


def saved(root, d=None):
    d = copy.deepcopy(d or route_b())
    store.create(root, ident=ID, name="Pullback in a trend", rules=doc.rules(d), now=NOW)
    store.save(root, ID, now=NOW)
    return ed.Editor(root, clock=lambda: 1_792_238_400)


def rules(e):
    return e.draft(ID)["draft"]


def test_configure_sets_the_configuration_and_its_setup_at_once(tmp_path):
    e = saved(tmp_path)
    e.edit(ID, {"op": "configure", "configuration": {"kind": "structure", "timeframe": "4h",
                                                      "invalidation": [{"close": "above", "of": "b"}]}})
    d = rules(e)
    #: CONVERTED BY THIS EDIT (Builder cadrage 42, § 4, § 7): its definition's invalidation kept, written, before B
    assert d["result"]["composition"]["configuration"] == {"kind": "structure", "timeframe": "4h", "invalidation": [
        {"close": "below", "of": "definition"}, {"close": "above", "of": "b"}]}
    assert [c["params"]["window"] for c in d["selection"]["criteria"] if c.get("role") == "setup"] == ["4h"]


def test_the_setup_s_kind_follows_its_rules_and_what_depended_on_it_is_said(tmp_path):
    d = route_b()
    d["result"]["composition"]["after_fill"] = {"kind": "hold"}
    d["result"]["composition"]["configuration"]["invalidation"] = [{"close": "above", "of": "b"}]
    e = saved(tmp_path, d)
    got = e.edit(ID, {"op": "remove", "index": 0})                                 # the A–B–C out of the setup
    comp = rules(e)["result"]["composition"]
    #: CONVERTED (Builder cadrage 42, § 7): its definition's invalidation kept as a choice — beyond the signal candle now
    assert comp["configuration"] == {"kind": "signal", "timeframe": "Daily", "invalidation": [{"close": "below", "of": "definition"}]}
    assert comp["stop"] == {"kind": "signal_extreme"}
    assert got["changed"] == ["A-B-C no longer in the setup", "the invalidation at B removed",
                              "the stop now beyond the signal candle"]
    assert got["incomplete"] == "a signal needs at least one Setup criterion"
    got = e.edit(ID, {"op": "add", "criterion": dict(crit("m.breakout_high", "1D", "setup", "closes_above", n="20"))})
    assert got["incomplete"] is None and got["changed"] == []
    got = e.edit(ID, {"op": "add", "index": 0, "criterion": crit("m.structure_abc", "1D", "setup")})
    assert rules(e)["result"]["composition"]["configuration"]["kind"] == "structure"
    assert got["changed"] == ["A-B-C added to the setup", "the stop now beyond C"]


def test_enter_sets_the_entry_and_its_criterion_at_once(tmp_path):
    e = saved(tmp_path)
    e.edit(ID, {"op": "enter", "entry": {"kind": "confirmation", "max_over": "0.01"}})
    d = rules(e)
    assert d["result"]["composition"]["entry"] == {"kind": "confirmation", "max_over": "0.01"}
    assert all(c.get("role") != "entry" for c in d["selection"]["criteria"])
    e.edit(ID, {"op": "enter", "entry": {"kind": "trigger", "timeframe": "4h", "wait": "", "max_over": "0.005"},
                "criterion": {"element": "m.close_vs_ema", "params": {"n": "21", "window": "1h"},
                              "comparison": "closes_above", "values": []}})
    d = rules(e)
    #: NO WAIT COUNTED IN THE CONTRACT'S FORM (Builder cadrage 42, § 3)
    assert d["result"]["composition"]["entry"] == {"kind": "trigger", "timeframe": "4h", "max_over": "0.005"}
    assert [c for c in d["selection"]["criteria"] if c.get("role") == "entry"] == [
        {"element": "m.close_vs_ema", "params": {"n": "21", "window": "4h"}, "comparison": "closes_above", "values": [],
         "role": "entry"}]


def test_a_version_before_is_upgraded_at_its_draft_s_first_edit_never_rewritten(tmp_path):
    """Timeframe mandate §6: every version written now is on its units' closes — a draft of a version before is
    upgraded at its first edit; the version before keeps its rules, its fingerprint and its behaviour until an Apply."""
    from tests.test_strategies_initial_configurations import configs
    e = saved(tmp_path, configs()["1-long-breakout-after-consolidation"])
    before = store.load(tmp_path, ID, 1)
    d = e.edit(ID, {"op": "configure", "configuration": {"kind": "signal", "timeframe": "Daily"}})["draft"]
    assert doc.last_closed(d) and d["result"]["composition"]["configuration"]["timeframe"] == "Daily"
    assert store.load(tmp_path, ID, 1) == before and not doc.last_closed(before)


def test_the_catalogue_says_the_structure_computed_on_1h_and_daily_for_such_a_version():
    m = next(m for f in catalogue.payload()["families"] for m in f["metrics"] if m["id"] == "m.structure_abc")
    by = {w["window"]: (w["status"], w.get("v2")) for w in m["windows"]}
    assert by["1D"] == ("signal", "computed") and by["1h"] == ("signal", "computed") and by["4h"] == ("computed", None)
    assert by["12h"] == ("signal", None)


def test_a_name_hyperliquid_does_not_serve_is_said_so():
    r = ev.Reading(coin="KPEPE", signal_candle_ms=0, at_ms=4 * ev.H4, closed_at_ms=4 * ev.H4, daily=[], four_hours=[])
    row = preview._armed_row(route_b(), "KPEPE", r, ctx={"ctx": {"kPEPE": [0] * 5}}, capital={}, read=None,
                             now_ms=4 * ev.H4, pacer=None, chart=None)
    assert row["armed"]["state"] == "undecidable" and row["first"] == "KPEPE is not a Hyperliquid market name"


@pytest.fixture(params=[400, 1280])
def page(tmp_path, request):
    playwright = pytest.importorskip("playwright.sync_api")
    root, site = tmp_path / "root", tmp_path / "site"
    saved(root)
    p = site / "watchlist" / ID / "edit" / "index.html"
    p.parent.mkdir(parents=True)
    p.write_text(builder_page.builder_page(ID, "Pullback in a trend"))
    from openinterests.market import chart as mchart
    from openinterests.app import ui
    for name, text in ui.assets().items():
        (site / name).write_text(text)
    (site / mchart.LIBRARY_FILE).write_text(mchart.library())
    editor = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root)))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (editor, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    pw = playwright.sync_playwright().start()
    try:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": request.param, "height": 900})
        errors = []
        pg.on("pageerror", lambda x: errors.append(str(x)))
        pg.goto(f"http://127.0.0.1:{front.server_address[1]}/watchlist/{ID}/edit/")
        pg.wait_for_selector(".kcard")
    except BaseException:
        pw.stop()       # never a loop left to the worker's next tests (CI of #1625: 147 tests after one timeout)
        raise
    yield pg, root
    assert errors == []
    b.close()
    pw.stop()
    for s in (editor, front):
        s.shutdown()


#: THE FIRST EDIT WRITES THE CONTRACT'S FORM, AND THE BUILDER READS IT AS SUCH (Builder lot B7, 2e815a72; lot B11,
#: 083bca78 via #1133 — Builder cadrage 42 § 1, its rules ratified by Vincent 2026-11-01, the Builder chantier
#: delivered on Testnet 0a3dcdf0): the Entry section becomes « Confirmation » — its unit the section's own Timeframe,
#: its rules cards with their switch (+ Add picks one from « Close above » / « Close below »), the entry's kind
#: following them, never chosen apart; no Confirmation row nor « At Confirm » / « After a trigger » segment, the order
#: chosen at the trade, a limit kept said « placed at Confirm »; a level the entry closes beyond is one of its cards, the
#: Setup's Level row the Setup's alone. The version before keeps its Entry block until that first edit: each guarantee
#: below is checked on the form it reaches.

def test_a_name_is_resolved_against_the_names_hyperliquid_serves():
    served = {"kPEPE": 0, "BTC": 0, "xyz:AMD": 0, "ABC": 0, "abc": 0}
    assert preview.resolve(["KPEPE", "btc", "xyz:amd", "BTC", "ABC", "Abc", "NOPE"], served) == [
        "kPEPE", "BTC", "xyz:AMD", "ABC", "Abc", "NOPE"]           # two names but for the case: kept as typed


def test_a_dry_run_says_what_a_removal_would_change_and_writes_nothing(tmp_path):
    e = saved(tmp_path)
    got = e.edit(ID, {"op": "remove", "index": 0, "dry": True})
    assert got["changed"][:2] == ["A-B-C no longer in the setup", "the stop now beyond the signal candle"]
    assert got["incomplete"] == "a signal needs at least one Setup criterion" and store.draft(tmp_path, ID) is None


def test_a_plan_of_then_sent_for_a_version_before_is_read_in_the_draft_s_form(tmp_path):
    """The Builder shows a version before as it is until its first edit: its stop changed there sends the plan of then
    (Momentum v6's structure entry); the draft, on its units' closes, reads it as its configuration entered at the
    confirmation, the stop as chosen — never a refusal."""
    from openinterests.ideas.strategies import momentum
    store.seed(tmp_path)
    e = ed.Editor(tmp_path)
    d = e.edit(momentum.ID, {"op": "result", "kind": "plan:composed", "composition": {
        "direction": "long", "entry": {"kind": "structure"}, "stop": {"kind": "extreme_n", "n": "5"},
        "target": {"kind": "key_level"}, "validity": {"kind": "hours", "hours": "48"}}})["draft"]
    comp = d["result"]["composition"]
    assert doc.last_closed(d) and comp["configuration"] == {"kind": "structure", "timeframe": "4h",
                                                            "invalidation": [{"close": "below", "of": "definition"}]}
    assert (comp["entry"]["kind"], comp["stop"]) == ("confirmation", {"kind": "extreme_n", "n": "5"})


def test_a_rule_s_name_and_its_unit_are_written_once_for_the_builder():
    """One name per rule and one unit per criterion, from Python (`words.rule_name`, `configuration.unit`): the
    Builder's cards read them — a divergence's unit included (it was blank: its unit is its `timeframe`)."""
    from openinterests.app import builder_page
    from openinterests.ideas.strategies import words
    d = route_b()
    d["selection"]["criteria"].append({"element": "divergence", "comparison": "bullish", "values": [], "role": "context",
                                       "params": {"indicator": "rsi", "pivot": "2", "timeframe": "4h"}})
    w = words.of(d)
    assert w["rules"][:2] == ["Pullback A-B-C", "Breakout · 6-candle high"] and w["units"] == ["Daily", "1H", "4H"]
    page = builder_page.builder_page("x", "X")
    assert "function ruleWords(c, i) { return S.words.rules[i]; }" in page
    assert "function unitOf(c, i) { return S.words.units[i]; }" in page


def test_enter_carries_a_limit_s_rule_or_at_once_its_absence(tmp_path):
    """M3, lot P4: the Entry sheet's second decision — at once (the attribute's absence) or a limit at its rule."""
    from openinterests.ideas.strategies import configuration
    e = ed.Editor(tmp_path)
    saved(tmp_path)
    order = {"kind": "limit", "price": "breakout_level"}
    e.edit(ID, {"op": "enter", "entry": {"kind": "trigger", "timeframe": "1h", "wait": "10", "max_over": "0.01",
                                         "order": order}})
    comp = store.draft(tmp_path, ID)["result"]["composition"]
    assert comp["entry"]["order"] == order
    assert configuration.check(comp, store.draft(tmp_path, ID)["selection"]["criteria"]) == []
    e.edit(ID, {"op": "enter", "entry": {"kind": "confirmation", "max_over": "0.01"}})
    assert "order" not in store.draft(tmp_path, ID)["result"]["composition"]["entry"]
