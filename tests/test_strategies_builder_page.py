"""THE STRATEGY BUILDER IN A REAL BROWSER (Strategy Builder v2 mandate §1, §5, §7.7): on
Momentum's draft, at phone width — RSI moved to 4h, the A–B–C structure on 1D shown as a
signal to define with no verdict, a preset, a metric checked, a level condition on the 1H
close, 4.5 % per plan saved and marked in amber, the plan composed from Momentum Long's composition
with a signal-candle entry instead (Builder v3) — then saved as v7, the states never merged
and nothing activated."""
from __future__ import annotations

import functools
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.app import builder_page
from openinterests.ideas.strategies import editor as ed, momentum, store
from tests.momentum_register import in_service
from tests.test_strategies_edit_page import _dashboard


def _serve(tmp_path):
    root, site = tmp_path / "root", tmp_path / "site"
    store.seed(root)
    in_service(root)                                        # Momentum's v6, as production's register begins
    page = site / "watchlist" / momentum.ID / "edit" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text(builder_page.builder_page(momentum.ID, momentum.NAME))
    from openinterests.app import ui
    for name, text in ui.assets().items():                  # the site's own script and style
        (site / name).write_text(text)
    editor = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root)))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (editor, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    return root, (editor, front), f"http://127.0.0.1:{front.server_address[1]}/watchlist/{momentum.ID}/edit/"


def converted(p, timeout=10000):
    """A VERSION BEFORE, AT ITS FIRST EDIT (Playbook v15 review): what its conversion changes in its behaviour is said in a
    sheet before anything is written — Convert, then the edit is written and the sheets close."""
    p.wait_for_function("!!document.getElementById('bconverts') || (document.getElementById('blayer').innerHTML === '' &&"
                        " document.getElementById('bstatus').textContent !== 'Saving…')", timeout=timeout)
    if p.locator("#bconverts").count():
        p.click("#blayer [data-sa='1']")
    p.wait_for_function("document.getElementById('blayer').innerHTML === '' && document.getElementById('bstatus').textContent !== 'Saving…'",
                        timeout=timeout)


def crit(root, element, **params):
    d = store.draft(root, momentum.ID) or store.load(root, momentum.ID, 5)
    return [c for c in d["selection"]["criteria"] if c["element"] == element and all(c["params"].get(k) == v for k, v in params.items())]


@pytest.mark.render
@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
def test_the_preview_stays_in_view_while_the_criteria_scroll(tmp_path):
    """On a desktop the rail and the preview panel hold under the header: editing a
    criterion far down the page keeps its result in view (§5)."""
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 1280, "height": 800})
            p.goto(url)
            p.wait_for_selector("#bpv #brun", state="attached")
            p.mouse.wheel(0, 2500)
            p.wait_for_timeout(200)
            head = p.evaluate("document.querySelector('.btop').getBoundingClientRect().bottom")
            for sel in ("#bpv", ".brail"):
                box = p.locator(sel).bounding_box()
                assert head - 1 <= box["y"] <= head + 1, (sel, box, head)
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.render
@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
def test_archiving_the_strategy_in_service_is_refused_from_the_menu_v3_lot_5a(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 1280, "height": 900})
            p.goto(url)
            p.wait_for_selector(".kcard")
            p.click("#bmore")
            assert p.text_content("#barchive") == "Archive"
            p.click("#barchive")
            p.wait_for_function("document.body.textContent.indexOf('cannot be archived') >= 0")
            assert not store.archived(root, momentum.ID) and "Archived" not in p.text_content("#bstates")
            b.close()
    finally:
        for s in servers:
            s.shutdown()


@pytest.mark.render
@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
def test_the_preview_sheet_closes_on_a_phone(tmp_path):
    """Found recapturing the Builder v3 checkpoint (2026-10-08): on a phone the open preview
    sheet covered its own button and nothing closed it. A Close control in the sheet's header
    closes it; it is not shown on a desktop, where the panel is a column."""
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 400, "height": 860})
            p.goto(url)
            p.wait_for_selector("#bsheet")
            p.click("#bsheet")
            assert p.is_visible("#bpv") and p.is_visible("#bpvclose")
            p.click("#bpvclose")
            assert not p.is_visible("#bpv") and p.is_visible("#bsheet")
            d = b.new_page(viewport={"width": 1280, "height": 900})
            d.goto(url)
            d.wait_for_selector("#bpv #brun", state="attached")
            assert d.is_visible("#bpv") and not d.is_visible("#bpvclose")
            b.close()
    finally:
        for s in servers:
            s.shutdown()




