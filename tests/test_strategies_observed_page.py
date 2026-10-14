"""LOT 3 OF THE SWING PRODUCT MANDATE (« État observé »), its page: Observe and Stop observing in the Builder's ⋯
menu, confirmed in a sheet; an « Observed » state beside the others; an « Observed » section listing what the
version produced since its observation started, each with its reason; « Observed » on the Strategies list.
Nothing in Markets, nothing in Telegram (tests/test_strategies_observed_engine)."""
from __future__ import annotations

import functools
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.research import observed as obs
from openinterests.research.strategies import builder_page, pages, store
from openinterests.research.strategies import editor as ed
from tests.test_strategies_activation import NOW, saved
from tests.test_strategies_edit_page import _dashboard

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
    assert plan["reasons"] == ["Divergence · 564.0 → 572.34 · RSI 57.0 → 55.0"]
    #: a reason the engine words by an element's id reads by the Builder's label
    assert none["reasons"] == ["Trend · daily history too short"]


def test_the_strategies_list_says_observed(root):
    saved(root, "fade")
    store.observe(root, "fade", now=NOW)
    html = pages.catalogue(root)
    row = html[html.index('data-sid="fade"'):]
    assert '<span class="pill obs">Observed</span>' in row[:row.index("</a>")]
    assert 's.observed' in html                       # the live list says it too


def _serve(tmp_path, ident="fade"):
    root, site = tmp_path / "root", tmp_path / "site"
    store.seed(root)
    saved(root, ident)
    page = site / "strategies" / ident / "edit" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text(builder_page.builder_page(ident, ident.capitalize()))
    from openinterests.research.momentum_breakout import ui
    for name, text in ui.assets().items():
        (site / name).write_text(text)
    editor = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root, clock=lambda: 1791950400.0)))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (editor, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    return root, (editor, front), f"http://127.0.0.1:{front.server_address[1]}/strategies/{ident}/edit/"


@pytest.mark.render
@pytest.mark.parametrize("width", [400, 1280])
def test_observe_from_the_menu_then_the_observed_list_then_stop(tmp_path, width):
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": width, "height": 900})
            p.goto(url)
            p.wait_for_selector(".kcard")
            assert "Observed" not in p.text_content("#bstates") and p.locator("[data-sec=observed]").count() == 0
            p.click("#bmore")
            assert p.text_content("#bobserve") == "Observe"
            p.click("#bobserve")
            p.click(".sheetf .bbtn.pri")
            p.wait_for_function("document.getElementById('bstates').textContent.indexOf('Observed') >= 0")
            assert store.observed(root) == {"fade": 1} and "fade" not in store.running(root)
            assert "Inactive" in p.text_content("#bact")
            #: the engine's records arrive; the section lists them, newest first
            obs.write(root, {"fade": {"version": 1, "sha256": "x", "close": "2026-10-14T04:00:00.000Z",
                                      "at": "2026-10-14T04:02:00.583Z", "plans": [], "not_issued": {"PONS": "daily.close_vs_ema: daily history too short"}}})
            records(root)
            p.reload()
            p.wait_for_selector("[data-sec=observed]:visible")
            p.locator("[data-sec=observed]:visible").first.click()
            p.wait_for_selector("#bobs .kcard")
            rows = p.locator("#bobs .kcard").all_text_contents()
            assert len(rows) == 2 and "XMR" in rows[0] and "Short" in rows[0] and "Divergence" in rows[0]
            assert "PONS" in rows[1] and "No plan" in rows[1] and "Trend · daily history too short" in rows[1]
            p.click("#bmore")
            assert p.text_content("#bobserve") == "Stop observing"
            p.click("#bobserve")
            p.click(".sheetf .bbtn.pri")
            p.wait_for_function("document.getElementById('bstates').textContent.indexOf('Observed') < 0")
            assert store.observed(root) == {} and p.locator("[data-sec=observed]:visible").count() == 0
            b.close()
    finally:
        for s in servers:
            s.shutdown()


def test_the_observed_records_never_carry_a_button_to_decide():
    """No Approve, no Open, no link to a trade page: the observed list is read, never acted on."""
    js = builder_page.SCRIPT[builder_page.SCRIPT.index("function observedList"):]
    js = js[:js.index("function day(")]
    assert "Approve" not in js and "href" not in js and "<button" not in js and json.dumps("rec-") not in js
