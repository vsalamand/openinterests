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
    assert {c for spec in cat["catalogue"].values() for c in spec[2]} <= set(cat["cmp"])    # every comparison reads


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


@pytest.mark.render
def test_a_new_strategy_from_the_catalogue_with_a_level_picked_on_the_avax_table(tmp_path):
    """« + New strategy » creates a Watch draft that the generic page opens; the level
    criterion's picker reads AVAX's matrix at noon and a press on Weekly · Previous Low
    sets it; saved, the strategy has its version 1."""
    playwright = pytest.importorskip("playwright.sync_api")
    from openinterests.research.strategies import pages
    from tests.test_strategies_levels import NOON
    from tests.test_strategies_process import PROCESS, avax
    root, site = tmp_path / "root", tmp_path / "site"
    store.seed(root)

    def served(coin, *a, **k):
        if coin != "AVAX":
            raise PROCESS.cd.Unavailable(coin)
        return avax(coin, *a, **k)
    for rel, html in pages.render(root).items():
        (site / rel).parent.mkdir(parents=True, exist_ok=True)
        (site / rel).write_text(html)
    editor = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(
        ed.Editor(root), levels=PROCESS.matrix(root, clock=lambda: NOON / 1000, read=served)))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (editor, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{front.server_address[1]}/"
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 400, "height": 900})
            p.add_init_script("localStorage.setItem('oi-preview-coins', 'AVAX')")
            p.goto(base + "strategies/")
            p.click("#oinew")
            p.fill("#oiname", "edit")
            p.press("#oiname", "Enter")
            p.wait_for_function("document.getElementById('oinewsay').textContent.indexOf('reserved') >= 0")
            p.fill("#oiname", "AVAX levels")
            p.press("#oiname", "Enter")
            p.wait_for_url("**/strategies/edit/?id=avax-levels")
            p.wait_for_function("document.getElementById('oihead').textContent === 'Draft · new'")
            assert p.inner_text("#oititle") == "AVAX levels" and p.inner_text("#oisave") == "Save as v1"
            p.click("#oiadd")
            p.click(".pick[data-e='level.key']")
            p.wait_for_selector("#oimatrix [data-tab='Monthly']")                 # an added criterion opens
            assert "Key level · AVAX at" in p.inner_text("#oimatrix")
            assert p.input_value("#oicoin") == "AVAX"
            p.fill("#oicoin", "xyz")
            p.press("#oicoin", "Enter")
            p.wait_for_function("document.getElementById('oimatrix').textContent.indexOf('XYZ: candles not served') >= 0")
            p.fill("#oicoin", "avax")
            p.press("#oicoin", "Enter")
            p.wait_for_selector("#oimatrix [data-tab='Monthly']")
            assert "· evolving" not in p.inner_text("#oimatrix [data-el='cur_mid']")       # a mid has no date of its own
            p.click("#oimatrix [data-tab='Weekly']")                      # the default is Monthly · Previous High
            row = p.inner_text("#oimatrix [data-el='prev_low']")
            assert "10.143" in row and "28 Sep" in row and "closed" in row
            p.click("#oimatrix [data-el='prev_low']")
            lit = "document.querySelector(\"#oimatrix [data-el='prev_low']\").getAttribute('style')"
            assert p.evaluate(lit) and "color" in p.evaluate(lit)              # the pressed level stays lit
            assert p.input_value("[data-param='timeframe']") == "Weekly"
            p.click("[data-act='set']")
            p.wait_for_function("document.querySelector(\".erow[data-i='0']\").textContent.indexOf('Previous Low') >= 0")
            assert "Weekly" in p.inner_text(".erow[data-i='0']")
            p.set_viewport_size({"width": 1280, "height": 900})                   # a desktop: the whole matrix
            p.click(".erow[data-i='0']")
            p.wait_for_selector("#oimatrix table.oimx")
            assert p.locator("#oimatrix td").count() == 42 and p.locator("#oimatrix [data-tab]").count() == 0
            assert p.get_attribute("#oimatrix td[data-tf='Weekly'][data-el='prev_low']", "class") == "on"
            assert "45.023" in p.inner_text("#oimatrix td[data-tf='Yearly'][data-el='prev_high']")
            p.click("#oimatrix td[data-tf='Yearly'][data-el='prev_high']")
            assert p.input_value("[data-param='timeframe']") == "Yearly"
            p.click("[data-act='set']")
            p.wait_for_function("document.querySelector(\".erow[data-i='0']\").textContent.indexOf('Yearly') >= 0")
            p.click("#oisave")
            p.wait_for_url("**/strategies/avax-levels/v1/")
            b.close()
        v1 = store.load(root, "avax-levels", 1)
        assert v1["selection"]["criteria"][0]["params"] == {"timeframe": "Yearly", "element": "prev_high"}
        assert v1["result"]["kind"] == "watch" and store.versions(root, "edit") == []
    finally:
        for s in (front, editor):
            s.shutdown()


@pytest.mark.render
def test_the_risk_rules_take_any_positive_value(tmp_path):
    """Mock-up screen 9, then Strategy Builder v2 §2.5: the capital base switched to the
    account, the risk per plan set to 1.5 %, a validity of 0 h refused, a book cap of 5 %
    saved — the draft has no bound; the trader's limits are unchanged."""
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
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 400, "height": 900})
            p.goto(f"http://127.0.0.1:{front.server_address[1]}/strategies/{momentum.ID}/edit/")
            p.wait_for_selector(".erow[data-r='risk_per_plan']")
            row = lambda f: p.text_content(f".erow[data-r='{f}'] .rule")          # noqa: E731
            assert (row("capital_base"), row("risk_per_plan"), row("stop_max"), row("validity_hours")) == (
                "Reference amount ›", "1 % ›", "10 % ›", "48 h ›")
            assert "Minimum order" in p.inner_text("#oiresult") and "$10 notional · read-only" in p.inner_text("#oiresult")

            def put(field, value):
                p.click(f".erow[data-r='{field}']")
                assert "outside" not in p.text_content(".panel")
                if field in ("capital_base", "exposure.mode"):
                    p.select_option("#oirv", value)
                else:
                    p.fill("#oirv", value)
                p.click("#oirdone")
            put("risk_per_plan", "1.5")
            p.wait_for_function("document.querySelector(\".erow[data-r='risk_per_plan'] .rule\").textContent === '1.5 % ›'")
            assert p.text_content("#oihead") == "Draft · from v4 · not running"
            put("capital_base", "hyperliquid_account_value")
            p.wait_for_function("document.querySelector(\".erow[data-r='capital_base'] .rule\").textContent === 'Hyperliquid account ›'")
            put("validity_hours", "0")
            p.wait_for_function("document.getElementById('oisay').textContent.indexOf('at least 1') >= 0")
            p.fill("#oirv", "72")
            p.click("#oirdone")
            p.wait_for_function("document.querySelector(\".erow[data-r='validity_hours'] .rule\").textContent === '72 h ›'")
            put("exposure.book", "5")                                        # beyond the 3 % alert: saved
            p.wait_for_function("document.querySelector(\".erow[data-r='exposure.book'] .rule\").textContent === '5 % ›'")
            put("exposure.mode", "block_at_approval")
            p.wait_for_function("document.querySelector(\".erow[data-r='exposure.mode'] .rule\").textContent === 'block at approval ›'")
            b.close()
        risk = store.draft(root, momentum.ID)["risk"]
        assert (risk["risk_per_plan"], risk["capital_base"], risk["validity_hours"]) == ("0.015", "hyperliquid_account_value", 72)
        assert risk["exposure"] == {"per_instrument": "0.015", "book": "0.05", "mode": "block_at_approval"}
    finally:
        for s in (front, editor):
            s.shutdown()
