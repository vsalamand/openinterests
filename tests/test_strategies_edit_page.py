"""THE DRAFT'S PAGE IN A REAL BROWSER (mandate §1.3, §8.7): the mock-up's draft played end to
end against a real editor process behind the dashboard's real forwarding — the RSI band set
to 50–75, a level criterion added from the catalogue, saved as v5 — and nothing written
without the press header."""
from __future__ import annotations

import functools
import importlib.util
import json
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from openinterests.research.strategies import edit_page, editor as ed, momentum, store

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts" / "machine"


def _dashboard():
    spec = importlib.util.spec_from_file_location("dashboard_server", SCRIPTS / "dashboard_server.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_page_carries_the_closed_catalogue_as_json():
    page = edit_page.edit_page(momentum.ID, momentum.NAME)
    raw = page.split('<script type="application/json" id="oicat">')[1].split("</script>")[0]
    cat = json.loads(raw.replace("<\\/", "</"))
    assert cat["id"] == momentum.ID and "level.key" in cat["catalogue"] and "retired.market_cap" not in cat["catalogue"]
    assert set(cat["help"]) == set(cat["catalogue"]) == set(cat["defaults"])


@pytest.mark.render
def test_the_mock_up_s_draft_end_to_end_in_a_browser(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    root, site = tmp_path / "root", tmp_path / "site"
    store.seed(root)
    page_file = site / "strategies" / momentum.ID / "edit" / "index.html"
    page_file.parent.mkdir(parents=True)
    page_file.write_text(edit_page.edit_page(momentum.ID, momentum.NAME))
    editor = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root)))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (editor, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{front.server_address[1]}/strategies/{momentum.ID}/edit/"
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 400, "height": 900})
            p.goto(url)
            p.wait_for_selector(".erow[data-i='1']")
            assert p.inner_text("#oihead") == "v4 · edit to make a draft" and not p.is_visible("#oisave")
            p.click(".erow[data-i='1']")                                        # RSI 14
            assert "Relative Strength Index" in p.inner_text(".panel")
            p.fill("#oiv0", "50")
            p.click("[data-act='set']")
            p.wait_for_function("document.querySelector(\".erow[data-i='1'] .rule\").textContent.indexOf('50 to 75') >= 0")
            assert p.inner_text("#oihead") == "Draft · from v4 · not running"
            p.click("#oiadd")
            p.click(".pick[data-e='level.key']")
            p.wait_for_selector(".erow[data-i='9']")
            assert "below Monthly · Previous High" in p.inner_text(".erow[data-i='9']")
            assert p.inner_text("#oisave") == "Save as v5"
            p.click("#oisave")
            p.wait_for_url(f"**/strategies/{momentum.ID}/v5/")
            b.close()
        v5 = store.load(root, momentum.ID, 5)
        assert v5["selection"]["criteria"][1]["values"] == ["50", "75"]
        assert v5["selection"]["criteria"][-1]["element"] == "level.key" and store.draft(root, momentum.ID) is None
    finally:
        for s in (front, editor):
            s.shutdown()
