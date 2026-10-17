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

from openinterests.research.strategies import builder_page, catalogue
from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import evaluate as ev
from openinterests.research.strategies import document as doc, preview, store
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
    assert d["result"]["composition"]["configuration"] == {"kind": "structure", "timeframe": "4h",
                                                           "invalidation": [{"close": "above", "of": "b"}]}
    assert [c["params"]["window"] for c in d["selection"]["criteria"] if c.get("role") == "setup"] == ["4h"]
    d2 = route_b()
    d2["selection"]["criteria"] = d2["selection"]["criteria"][1:]                  # no structure criterion yet
    e = saved(tmp_path / "b", d2)
    e.edit(ID, {"op": "configure", "configuration": {"kind": "structure", "timeframe": "Daily"}})
    assert rules(e)["selection"]["criteria"][0] == crit("m.structure_abc", "1D", "setup")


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
    assert d["result"]["composition"]["entry"] == {"kind": "trigger", "timeframe": "4h", "wait": "10", "max_over": "0.005"}
    assert [c for c in d["selection"]["criteria"] if c.get("role") == "entry"] == [
        {"element": "m.close_vs_ema", "params": {"n": "21", "window": "4h"}, "comparison": "closes_above", "values": [],
         "role": "entry"}]


def test_a_version_before_has_no_configuration_to_set(tmp_path):
    from tests.test_strategies_initial_configurations import configs
    e = saved(tmp_path, configs()["1-long-breakout-after-consolidation"])
    with pytest.raises(ed.Refused, match="only a version on its units' closes"):
        e.edit(ID, {"op": "configure", "configuration": {"kind": "signal", "timeframe": "Daily"}})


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
    p = site / "strategies" / ID / "edit" / "index.html"
    p.parent.mkdir(parents=True)
    p.write_text(builder_page.builder_page(ID, "Pullback in a trend"))
    from openinterests.research.momentum_breakout import ui
    for name, text in ui.assets().items():
        (site / name).write_text(text)
    editor = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root)))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (editor, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    pw = playwright.sync_playwright().start()
    b = pw.chromium.launch()
    pg = b.new_page(viewport={"width": request.param, "height": 900})
    errors = []
    pg.on("pageerror", lambda x: errors.append(str(x)))
    pg.goto(f"http://127.0.0.1:{front.server_address[1]}/strategies/{ID}/edit/")
    pg.wait_for_selector(".kcard")
    yield pg, root
    assert errors == []
    b.close()
    pw.stop()
    for s in (editor, front):
        s.shutdown()


@pytest.mark.render
def test_the_plan_reads_configuration_and_entry_and_the_entry_sheet_writes_them(page):
    p, root = page
    assert "SETUP" in p.inner_text("#bcrit").upper() and "invalidation: Daily close under C" in p.inner_text("#bcrit")
    assert "wait up to 10 Daily candles · 10 days" in p.inner_text("#bcrit")
    p.locator("[data-sec=trade]:visible").first.click()
    card = p.inner_text("#btrade .card")
    for said in ("Configuration", "A-B-C · Daily", "invalidation · Daily close under C", "1H · close above 6-candle high",
                 "wait up to 10 Daily candles · 10 days · +0.5 % max", "Under C · Daily", "6 candles · 1H", "6 h"):
        assert said in card, said
    p.locator("#btrade [data-row=entry]").click()
    p.wait_for_selector(".sheet")
    assert p.locator('#blayer [data-seg="etf"] button[data-v="Daily"]').is_enabled()
    p.locator('#blayer [data-seg="ekind"] button[data-v="confirmation"]').click()
    p.locator("#blayer [data-sa='1']").click()
    p.wait_for_function("document.getElementById('blayer').innerHTML === ''", timeout=10000)
    d = store.draft(root, ID)
    assert d["result"]["composition"]["entry"] == {"kind": "confirmation", "max_over": "0.005"}
    assert "At confirmation · +0.5 % max" in p.inner_text("#btrade .card")
