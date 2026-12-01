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
    #: THE BUILDER, AT `/watchlist/<id>/edit/`, ANSWERS 301 TO THE HOME (lot H1): every test of its page skipped here
    pytest.skip("retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of "
                "the interface, its code kept")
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

def contract_form(p):
    p.wait_for_function("(() => { const h = document.querySelector('#rsec-entry .rsech h3');"
                        " return !!h && h.innerText.indexOf('Confirmation') === 0; })()", timeout=10000)


def closed(p):
    p.wait_for_function("document.getElementById('blayer').innerHTML === ''", timeout=10000)


def entries(root):
    return [c for c in store.draft(root, ID)["selection"]["criteria"] if c.get("role") == "entry"]


@pytest.mark.render
def test_the_plan_reads_configuration_and_entry_and_the_entry_sheet_writes_them(page):
    p, root = page
    #: THE UNITS WHERE THEY ARE SET (Vincent, 2026-10-27): the Timeframe heads Rules, the Entry's unit in Entry
    assert p.inner_text("#btfseg [aria-pressed=true]") == "Daily"
    assert p.inner_text('#bcrit [data-rsec="entry"] [data-ek][aria-pressed=true]') == "After a trigger"
    entry = p.inner_text("#bentry")
    assert "1H" in entry and "Breakout · 6-candle high" in entry
    inv = p.inner_text("#binv")
    assert "Daily close under C" in inv and "Within 10 Daily candles" in inv and "from the setup close" in inv
    p.locator("[data-sec=plan]:visible").first.click()
    #: THE PLAYBOOK PAGE SAYS IT IN ITS SECTIONS (v15): the movement, the exits, the delays with their origins
    assert "Pullback A-B-C" in p.inner_text('#bcrit [data-rsec="setup"]').replace("–", "-")
    assert p.inner_text("#bexits [data-rm=stop] .pv") == "Under C"
    assert "max 0.5% above the close" in p.inner_text("#bentry")
    #: A ROW OPENS ITS OWN SETTINGS (Playbook v15 review): the Confirmation — its unit, its trigger, its wait
    p.locator("#bentry [data-rr=ent-conf]").click()
    p.wait_for_selector(".sheet")
    assert p.inner_text(".sheeth h3") == "Confirmation" and p.locator('#blayer [data-seg="eorder"]').count() == 0
    assert p.locator('#blayer [data-seg="etf"] button[data-v="Daily"]').is_enabled()
    p.locator("#blayer [data-sa='0']").click()
    p.locator('#rsec-entry [data-ek="confirmation"]').click()
    p.wait_for_selector(".sheet")
    p.locator("#blayer [data-sa='1']").click()
    p.wait_for_function("document.getElementById('blayer').innerHTML === ''", timeout=10000)
    d = store.draft(root, ID)
    assert d["result"]["composition"]["entry"] == {"kind": "confirmation", "max_over": "0.005"}
    assert d["result"]["composition"]["ends"] == "contract"
    #: WHAT IT WROTE, READ IN THE CONTRACT'S FORM (see `contract_form`): Confirmation, none of its rules left, no
    #: « At Confirm » / « After a trigger » to press, no Order row — the order is chosen at the trade
    contract_form(p)
    assert p.locator("#rsec-entry .kcard").count() == 0 and p.locator("[data-ek]").count() == 0
    assert p.locator("#bentry").count() == 0


@pytest.mark.render
def test_a_daily_setup_without_a_b_c_from_the_catalogue_to_the_plan(page):
    """Vincent, checkpoint A: the setup's rules, its unit and its entry read and linked; an absent setup is an
    incomplete configuration; the A–B–C left out is said."""
    p, root = page
    p.locator("[data-sec=plan]:visible").first.click()
    p.locator('#bcrit [data-rsec="setup"] .kcard').first.click()
    p.locator("#blayer [data-sa='0']").click()                                     # « Remove »: what it changes, first
    p.wait_for_selector("#blayer .bwarn")
    warn = p.inner_text("#blayer .bwarn")
    assert "A-B-C no longer in the setup" in warn and "The stop now beyond the signal candle" in warn and "The setup incomplete" in warn
    assert [c["element"] for c in store.draft(root, ID)["selection"]["criteria"]][:1] == ["m.structure_abc"] \
        if store.draft(root, ID) else True                                          # nothing written by the dry run
    p.click("#bdoremove")
    p.wait_for_function("document.getElementById('blayer').innerHTML === ''", timeout=10000)
    assert "A-B-C no longer in the setup" in p.inner_text("#bstatus")
    assert p.locator('#bcrit [data-rsec="setup"] .kcard').count() == 0 and "Not takeable" in p.inner_text("#btrade .inc")
    p.click("#badd-setup")
    p.locator('#blayer .pick[data-add="m.breakout_high"]').click()
    assert p.locator('#blayer [data-seg="w"]').count() == 0                         # the setup's unit, nothing to choose
    p.locator("#blayer [data-sa='1']").click()
    p.wait_for_function("document.getElementById('blayer').innerHTML === ''", timeout=10000)
    setups = [c for c in store.draft(root, ID)["selection"]["criteria"] if c.get("role") == "setup"]
    assert [(c["element"], c["params"]["window"]) for c in setups] == [("m.breakout_high", "1D")]
    assert "Breakout · 20-candle high" in p.inner_text('#bcrit [data-rsec="setup"] .kcard') and p.locator("#btrade .inc").count() == 0
    #: ITS ENTRY STILL AFTER ITS TRIGGER, read in the contract's form (see `contract_form`): the Confirmation's one rule,
    #: the 6-candle breakout on its 1H unit
    contract_form(p)
    assert store.draft(root, ID)["result"]["composition"]["entry"]["kind"] == "trigger"
    assert [(c["element"], c["params"]) for c in entries(root)] == [("m.breakout_high", {"n": "6", "window": "1h"})]
    assert p.inner_text("#bctfseg [aria-pressed=true]") == "1H"
    assert p.locator("#rsec-entry .kcard").count() == 1 and "6 candles" in p.inner_text("#rsec-entry .kcard .kval")


def test_a_name_is_resolved_against_the_names_hyperliquid_serves():
    served = {"kPEPE": 0, "BTC": 0, "xyz:AMD": 0, "ABC": 0, "abc": 0}
    assert preview.resolve(["KPEPE", "btc", "xyz:amd", "BTC", "ABC", "Abc", "NOPE"], served) == [
        "kPEPE", "BTC", "xyz:AMD", "ABC", "Abc", "NOPE"]           # two names but for the case: kept as typed


def test_a_dry_run_says_what_a_removal_would_change_and_writes_nothing(tmp_path):
    e = saved(tmp_path)
    got = e.edit(ID, {"op": "remove", "index": 0, "dry": True})
    assert got["changed"][:2] == ["A-B-C no longer in the setup", "the stop now beyond the signal candle"]
    assert got["incomplete"] == "a signal needs at least one Setup criterion" and store.draft(tmp_path, ID) is None


@pytest.mark.render
def test_the_configuration_s_levels_are_named_in_the_chart_never_in_the_price_column(page):
    """Vincent, checkpoint A: « B · Daily », « C · Daily » and the trigger's level named IN the chart. A price line's
    title shows only beside its axis label: the names are drawn in the chart itself, at their prices."""
    from openinterests.ideas.strategies import plan_chart
    p, root = page
    bars = [{"t": 1_791_000_000_000 + i * 3_600_000, "o": 120, "h": 121, "l": 119, "c": 120.5} for i in range(60)]
    plan = {"entry_tf": "1h", "signal_close_ms": bars[-1]["t"] + 3_600_000, "worst_entry": "121.36", "initial_stop": "116.29",
            "target": {"price": "124.95", "kind": "Monthly Previous High"}, "direction": "long",
            "configuration": {"kind": "structure", "timeframe": "Daily", "confirmed_ms": 0},
            "structure": {"origin": "112.46", "entry": "124.95", "low": "116.3"}}
    chart = plan_chart.payload(plan, bars, coin="SOL")
    chart["named"].append({"price": 120.63, "title": "6-candle high"})
    rows = [["Maximum buy price", "121.36", ""], ["Stop", "116.29", ""], ["Target", "124.95", ""], ["Risk-reward", "0.7 R", ""],
            ["Execution", "Within the trader's limits today", ""]]
    store.record_preview(root, ID, {"at_ms": 0, "on": "v1", "fingerprint": doc.fingerprint(store.load(root, ID, 1)), "coins": ["SOL"],
                                    "result": {"instruments": [{"coin": "SOL", "selected": True, "verdicts": [], "plan_rows": rows,
                                                                "chart": chart, "armed": {"state": "entry", "reasons": []}}]}})
    p.reload()
    p.wait_for_selector(".kcard")
    p.locator("[data-sec=plan]:visible").first.click()
    p.wait_for_selector("#bchart .bnamed", timeout=10000)
    names = p.locator("#bchart .bnamed").all_inner_texts()
    #: ON A PHONE THE PLAN'S PRICES ARE NAMED IN THE CHART TOO, after the configuration's levels (Playbook preview)
    phone = p.viewport_size["width"] < 520
    assert names[:3] == ["B · Daily", "C · Daily", "6-candle high"] and len(names) == (7 if phone else 3)
    p.wait_for_timeout(600)
    assert p.locator("#bchart .bnamed:visible").count() == (7 if phone else 3)
    box, chart_box = p.locator("#bchart .bnamed").first.bounding_box(), p.locator("#bchart").bounding_box()
    assert box["x"] < chart_box["x"] + chart_box["width"] / 2                       # in the chart, on the left


@pytest.mark.render
def test_an_entry_the_trader_would_refuse_says_so_in_the_preview(page):
    p, root = page
    rows = [["Maximum buy price", "0.58302", ""], ["Stop", "0.46507", ""], ["Target", "0.58888", ""], ["Risk-reward", "0.0 R", ""],
            ["Execution", "Not executable today", "stop 20.2 % from the worst allowed entry price"]]
    store.record_preview(root, ID, {"at_ms": 0, "on": "v1", "fingerprint": doc.fingerprint(store.load(root, ID, 1)), "coins": ["WLD"],
                                    "result": {"instruments": [{"coin": "WLD", "selected": True, "verdicts": [], "plan_rows": rows,
                                               "armed": {"state": "entry", "reasons": [], "configuration": {"kind": "structure",
                                               "timeframe": "Daily", "confirmed_ms": 0}}}]}})
    p.reload()
    p.wait_for_selector(".kcard")
    if p.viewport_size["width"] < 800:
        p.click("#bsheet")
    p.wait_for_selector('#bpv .bres[data-coin="WLD"]')
    assert p.inner_text('#bpv .bres[data-coin="WLD"]').rstrip().endswith("not executable")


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


@pytest.mark.render
def test_the_entry_sheet_s_two_decisions_send_and_order_write_a_limit(page):
    p, root = page
    p.locator("[data-sec=plan]:visible").first.click()
    #: ONE WORD WITH THE RULES PAGE (Vincent, 2026-10-27): « At Confirm » · « After a trigger »
    assert p.locator("#rsec-entry [data-ek]").all_inner_texts() == ["At Confirm", "After a trigger"]
    #: THE ORDER ROW OPENS THE ORDER ALONE (Playbook v15 review): its type, its price rule, how long it rests
    p.locator("#bentry [data-rr=ent-order]").click()
    p.wait_for_selector(".sheet")
    assert p.inner_text(".sheeth h3") == "Order"
    assert p.locator('#blayer [data-seg="ekind"], #blayer [data-seg="etf"], #blayer [data-seg="etrig"]').count() == 0
    p.locator('#blayer [data-seg="eorder"] button[data-v="limit"]').click()
    assert p.locator('#blayer [data-seg="eprice"] button[data-v="breakout_level"]').inner_text() == "On the level"
    p.locator('#blayer [data-seg="eprice"] button[data-v="breakout_level"]').click()
    p.locator("#blayer [data-sa='1']").click()
    p.wait_for_function("document.getElementById('blayer').innerHTML === ''", timeout=10000)
    assert store.draft(root, ID)["result"]["composition"]["entry"]["order"] == {"kind": "limit",
                                                                                "price": "breakout_level"}
    p.wait_for_function("document.getElementById('bentry').innerText.indexOf('Limit on the level') >= 0")
    #: ON THE RULES PAGE, WHEN IT IS PLACED AND HOW LONG IT RESTS (review of v10, objection 1) — in the contract's form
    #: the edit wrote (see `contract_form`), placed at Confirm: the close at which the Confirmation's rules all hold
    contract_form(p)
    p.locator("[data-sec=entry]:visible").first.click()
    entry, inv = p.inner_text("#rsec-entry #bentry"), p.inner_text("#binv")
    assert "Limit on the level" in entry and "placed at Confirm" in entry
    #: NO VALIDITY IN THE CONTRACT'S FORM (Builder cadrage 42, § 2): the order is GTC, no row counts its rest
    assert "Rests" not in inv and "Daily close under C" in inv


@pytest.mark.render
def test_the_entry_sheet_names_the_recognised_lengths_never_a_number_to_type(page):
    """Builder cadrage 42, § 3: a trigger's EMA is 20 · 50 · 200 (StockCharts), its breakout the 20- or 55-candle high
    (Faith, Original Turtle Trading Rules) — named buttons, no field."""
    p, root = page
    kinds = (("ema", ["EMA 20", "EMA 50", "EMA 200"]), ("breakout", ["20 candles", "55 candles"]))
    #: THE VERSION BEFORE: its Confirmation row's sheet names both kinds' lengths; the EMA 200 written in its place
    p.locator("[data-sec=plan]:visible").first.click()
    p.locator("#bentry [data-rr=ent-conf]").click()
    p.wait_for_selector(".sheet")
    for kind, said in reversed(kinds):
        p.locator(f'#blayer [data-seg="etrig"] button[data-v="{kind}"]').click()
        assert p.locator('#blayer [data-seg="en"] button').all_inner_texts() == said
        assert p.locator('#blayer [data-num="en"]').count() == 0
    p.locator('#blayer [data-seg="en"] button[data-v="200"]').click()
    p.locator("#blayer [data-sa='1']").click()
    closed(p)
    [c] = entries(root)
    assert (c["element"], c["params"]["n"]) == ("m.close_vs_ema", "200"), c
    #: IN THE CONTRACT'S FORM IT WROTE (see `contract_form`): a rule added to the Confirmation, picked from its group,
    #: names its lengths the same way, and is written as picked
    contract_form(p)
    for (kind, said), (pick, element) in zip(kinds, (("50", "m.close_vs_ema"), ("55", "m.breakout_high"))):
        p.click("#badd-entry")
        p.locator(f'#blayer .pick[data-pick="{kind}"][data-dir="above"]').click()
        assert p.locator('#blayer [data-seg="en"] button').all_inner_texts() == said
        assert p.locator('#blayer [data-num="en"]').count() == 0
        p.locator(f'#blayer [data-seg="en"] button[data-v="{pick}"]').click()
        p.locator("#blayer [data-sa='1']").click()
        closed(p)
        c = entries(root)[-1]
        assert (c["element"], c["params"]["n"]) == (element, pick), c


@pytest.mark.render
def test_another_trigger_starts_from_its_convention_never_the_former_s_length(page):
    """The saved trigger is a 6-candle breakout: choosing « Close above EMA » starts from EMA 20, pressed — never an
    EMA 6 carried over from the breakout."""
    p, root = page
    p.locator("[data-sec=plan]:visible").first.click()
    p.locator("#bentry [data-rr=ent-conf]").click()
    p.wait_for_selector(".sheet")
    p.locator('#blayer [data-seg="etrig"] button[data-v="ema"]').click()
    assert p.locator('#blayer [data-seg="en"] [aria-pressed="true"]').all_inner_texts() == ["EMA 20"]
    p.locator("#blayer [data-sa='1']").click()
    p.wait_for_function("document.getElementById('blayer').innerHTML === ''", timeout=10000)
    [c] = [c for c in store.draft(root, ID)["selection"]["criteria"] if c.get("role") == "entry"]
    assert (c["element"], c["params"]["n"]) == ("m.close_vs_ema", "20"), c


@pytest.mark.render
def test_the_entry_sheet_offers_the_identifiable_levels_each_with_its_own_settings(page):
    """M3, revision 4 (lot N3): beside the N-candle high and the EMA, « Close above B » (a structure's), « Close above a
    key level » (a period and its fixed level alone) and « Close above the last pivot » (its strength) — each written
    as a close beyond its level on the entry's unit."""
    p, root = page

    def card():
        """The Confirmation's last card, its name and its value: in the contract's form, a level the entry closes beyond
        is one of the Confirmation's cards, no longer the Setup's Level row (lot B11, see `contract_form`)."""
        last = p.locator("#rsec-entry .kcard").last
        return last.locator(".knm").inner_text(), last.locator(".kval").inner_text()

    def added(kind, *segs):
        """A rule added to the Confirmation, picked from « Close above », then its settings alone."""
        p.click("#badd-entry")
        p.locator(f'#blayer .pick[data-pick="{kind}"][data-dir="above"]').click()
        got = p.locator("#blayer [data-seg], #blayer [data-num]").evaluate_all("xs => xs.map(x => x.dataset.seg || x.dataset.num)")
        for seg, v in segs:
            p.locator(f'#blayer [data-seg="{seg}"] button[data-v="{v}"]').click()
        p.locator("#blayer [data-sa='1']").click()
        closed(p)
        return got, entries(root)[-1]

    #: THE VERSION BEFORE: its Confirmation row's sheet offers the identifiable levels beside the N-candle high and the
    #: EMA, each with its own settings; « Close above B » written in its place
    p.locator("[data-sec=plan]:visible").first.click()
    p.locator("#bentry [data-rr=ent-conf]").click()
    p.wait_for_selector(".sheet")
    said = p.locator('#blayer [data-seg="etrig"] button').all_inner_texts()
    assert said[-4:] == ["Close above B", "Close above a key level · automatic", "Close above a period level",
                         "Close above the last pivot"], said
    #: the settings of the choice that needs them, none for another
    assert p.locator('#blayer [data-seg="eper"]').count() == 0 and p.locator('#blayer [data-seg="estr"]').count() == 0
    p.locator('#blayer [data-seg="etrig"] button[data-v="level"]').click()
    assert p.locator('#blayer [data-seg="elev"] button').all_inner_texts() == ["Open", "Previous high", "Previous low",
                                                                              "Previous mid"]
    p.locator('#blayer [data-seg="etrig"] button[data-v="pivot"]').click()
    #: WILLIAMS' 2 CANDLES EACH SIDE, NEVER ASKED (Builder cadrage 42, § 3)
    assert p.locator('#blayer [data-seg="estr"]').count() == 0
    p.locator('#blayer [data-seg="etrig"] button[data-v="key"]').click()
    assert p.locator('#blayer [data-seg="eper"]').count() == 0 and p.locator('#blayer [data-seg="estr"]').count() == 0
    p.locator('#blayer [data-seg="etrig"] button[data-v="b"]').click()
    p.locator("#blayer [data-sa='1']").click()
    closed(p)
    [c] = entries(root)
    assert c == {"element": "level.condition", "params": {"candle": "1H", "kind": "b"}, "comparison": "closes_above",
                 "values": [], "role": "entry"}
    #: IN THE CONTRACT'S FORM IT WROTE: the level its card, named, said as a close beyond it on the entry's unit; another
    #: added from « Close above » with its settings alone — a period and its fixed level, nothing for the pivot or the key
    contract_form(p)
    assert p.locator("#blevel").count() == 0 and card() == ("B", "1H close · close above B")
    got, c = added("level", ("eper", "Weekly"), ("elev", "prev_high"))
    assert got == ["eper", "elev"]
    assert c["params"] == {"candle": "1H", "kind": "period", "period": "Weekly", "level": "prev_high"}
    assert card() == ("Weekly · Previous High", "1H close · above Weekly · Previous High")
    got, c = added("pivot")
    assert got == [] and c["params"] == {"candle": "1H", "kind": "pivot", "side": "high", "strength": "2"}
    assert card()[0] == "Swing high" and "swing high" in card()[1]
    #: THE AUTOMATIC KEY LEVEL (Vincent, 2026-10-27): no setting — the engine chooses the reference
    got, c = added("key")
    assert got == [] and c == {"element": "level.condition", "params": {"candle": "1H", "kind": "key"},
                               "comparison": "closes_above", "values": [], "role": "entry"}
    name, value = card()
    assert name == "Key level" and "just crossed, else nearest ahead" in value
    #: NEVER A NAME THE PAGE CANNOT WRITE (B's, the pivot's and the key level's cards read « undefined · undefined »)
    assert all("undefined" not in t for t in p.locator("#rsec-entry .kcard").all_inner_texts())
