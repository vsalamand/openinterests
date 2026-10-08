"""THE STRATEGY BUILDER IN A REAL BROWSER (Strategy Builder v2 mandate §1, §5, §7.7): on
Momentum's draft, at phone width — RSI moved to 4h, the A–B–C structure on 1D shown as a
signal to define with no verdict, a preset, a metric checked, a level condition on the 1H
close, 4.5 % per plan saved and marked in amber, the output set to Watchlist — then saved
as v5, the states never merged and nothing activated."""
from __future__ import annotations

import functools
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.research.strategies import builder_page, editor as ed, momentum, store
from tests.test_strategies_edit_page import _dashboard


def _serve(tmp_path):
    root, site = tmp_path / "root", tmp_path / "site"
    store.seed(root)
    page = site / "strategies" / momentum.ID / "edit" / "index.html"
    page.parent.mkdir(parents=True)
    page.write_text(builder_page.builder_page(momentum.ID, momentum.NAME))
    editor = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root)))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = editor.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (editor, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    return root, (editor, front), f"http://127.0.0.1:{front.server_address[1]}/strategies/{momentum.ID}/edit/"


def crit(root, element, **params):
    d = store.draft(root, momentum.ID) or store.load(root, momentum.ID, 5)
    return [c for c in d["selection"]["criteria"] if c["element"] == element and all(c["params"].get(k) == v for k, v in params.items())]


@pytest.mark.render
def test_the_builder_on_momentum_s_draft(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    root, servers, url = _serve(tmp_path)
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 400, "height": 900})
            p.goto(url)
            p.wait_for_selector(".bchip")
            text = lambda sel: p.text_content(sel)                                    # noqa: E731
            assert p.locator(".bchip").count() == 9 and "Kept from an earlier version" not in text("#bfams")
            assert "Saved · v4" in text("#bstates") and "In service · v4" in text("#bstates") and p.is_disabled("#bsave")
            rsi = ".bmet[data-m='m.rsi'] .bcfg"
            assert p.get_attribute(rsi + " [data-w='1D']", "aria-pressed") == "true"
            p.click(rsi + " [data-w='4h']")                                           # RSI 14 on 4h: computed
            p.wait_for_function("document.getElementById('bstates').textContent.indexOf('Draft') >= 0")
            assert crit(root, "m.rsi", window="4h") and p.text_content("#bsave") == "Save as v5"
            assert "not computed yet" not in text(".bchip:nth-child(2)")
            p.click(".bmet[data-m='m.structure_abc'] .bcfg [data-w='1D']")           # the 4h plan needs its 4h structure
            p.wait_for_function("document.getElementById('bsay').textContent.indexOf('needs the 4h structure') >= 0")
            p.click("#btabs [data-sec='output']")
            assert p.is_disabled("input[name=bout][value=alert]")
            p.check("input[name=bout][value=watch]")
            p.wait_for_function("document.querySelector('input[name=bout][value=watch]').checked && !document.getElementById('bsay').textContent")
            p.click("#btabs [data-sec='criteria']")
            p.click(".bmet[data-m='m.structure_abc'] .bcfg [data-w='1D']")           # a signal to define
            p.wait_for_function("document.querySelector(\".bmet[data-m='m.structure_abc'] .bsay\").textContent.indexOf('signal to define') >= 0")
            assert "no verdict" in text(".bmet[data-m='m.structure_abc'] .bsay") and "not computed yet" in text("#bchips")
            p.click(".bmet[data-m='m.structure_abc'] .bcfg [data-w='4h']")
            p.wait_for_function("document.getElementById('bchips').textContent.indexOf('not computed yet') < 0")
            p.click(rsi + " [data-pre='2']")                                           # 50 – 70
            p.wait_for_function("document.getElementById('bchips').textContent.indexOf('50 to 70') >= 0")
            p.click(".bfamh[data-fam='Volume']")
            p.check(".bmet[data-m='m.volume_change'] input[type=checkbox]")
            p.wait_for_selector(".bmet[data-m='m.volume_change'] .bcfg")
            assert crit(root, "m.volume_change", window="24h")
            p.click("#btabs [data-sec='levels']")
            p.click("#baddlvl")
            p.wait_for_selector(".bcond")
            p.select_option(".bcond [data-c='candle']", "1H")
            p.wait_for_function("document.querySelector('.bcond').textContent.indexOf('1H close') >= 0")
            assert crit(root, "level.condition", candle="1H", level="prev_high", period="Weekly")
            p.click("#btabs [data-sec='risk']")
            p.fill("[data-f='risk_per_plan']", "4.5")
            p.press("[data-f='risk_per_plan']", "Tab")
            p.wait_for_selector(".bamber")
            assert "Above what the trader executes today (1 %" in text(".bamber")
            p.click("#bsave")
            p.wait_for_function("document.getElementById('bstates').textContent.indexOf('Saved · v5') >= 0")
            assert p.is_disabled("#bsave") and "Draft" not in text("#bstates") and "In service · v4" in text("#bstates")
            b.close()
        v5 = store.load(root, momentum.ID, 5)
        assert v5["risk"]["risk_per_plan"] == "0.045" and v5["result"]["kind"] == "watch"
        assert [c for c in v5["selection"]["criteria"] if c["element"] == "m.rsi"] == [
            {"element": "m.rsi", "comparison": "between", "values": ["50", "70"], "params": {"window": "4h"}}]
        assert store.RUNNING[momentum.ID] == 4                                     # nothing activated
    finally:
        for s in servers:
            s.shutdown()
