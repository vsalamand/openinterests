"""THE PREVIEW'S PAGE IN A REAL BROWSER (mandate §1.4, §8.7): the three verdicts of mock-up
screens 7–9 on one page — AVAX selected with its plan, SUI not selected with its failing
criterion, DOGE undecidable on its open interest — at 2026-10-07 12:00 UTC, a draft against
its base and a version alone, behind the dashboard's real forwarding."""
from __future__ import annotations

import functools
import json
import threading
from http.server import ThreadingHTTPServer

import pytest

from openinterests.research.strategies import editor as ed
from openinterests.research.strategies import momentum, pages, store
from tests.test_strategies_edit_page import _dashboard
from tests.test_strategies_preview import NOW, contexts, oi_at, read
from tests.test_strategies_process import PROCESS


@pytest.mark.render
def test_three_verdicts_a_plan_and_the_base_on_one_page(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    root, site = tmp_path / "root", tmp_path / "site"
    store.seed(root)
    (root / "capital.json").write_text(json.dumps({"reference_usd": "500", "set_at": "2026-10-02T10:00:00.000Z"}))
    for rel, html in pages.render(root).items():
        (site / rel).parent.mkdir(parents=True, exist_ok=True)
        (site / rel).write_text(html)
    editor = ed.Editor(root)
    server = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(editor, preview=PROCESS.previewer(
        root, clock=lambda: NOW / 1000, read=read, contexts=contexts, oi_at=oi_at)))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = server.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (server, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{front.server_address[1]}/strategies/preview/?id={momentum.ID}&v="
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 400, "height": 900})
            p.add_init_script("try { localStorage.setItem('oi-preview-coins', 'SUI, avax, DOGE') } catch (e) {}")
            p.goto(base + "4")
            p.wait_for_selector(".srow[data-c='DOGE']")
            assert p.text_content("#oihead") == "Preview · v4" and p.input_value("#oicoins") == "SUI, avax, DOGE"
            assert "Data used · 4h candles closed 14:00 Paris · Daily closed 02:00 Paris · Hyperliquid read 14:00:09 Paris" \
                in p.text_content("#oidata")
            avax, sui = p.text_content(".srow[data-c='AVAX']"), p.text_content(".srow[data-c='SUI']")
            assert "$23.2M Vol · 10 of 10 pass" in avax and "plan · buy up to 11.295" in avax and "Selected" in avax
            assert "8 of 10 pass · 1 undecidable" in sui and "Structure · Open interest" in sui and "Not selected" in sui
            detail = p.text_content("#oidetail")                    # the selected one opens, not the first listed
            assert "Selected · AVAX" in detail and "Hyperliquid perp · $10.998 at 14:00:09" in detail and "11.615 › EMA 9.162" in detail
            for fig in ("11.295", "2R to the Target", "13.81", "AVAX · $156", "$5.00", "1 % of $500 reference, set 2 Oct",
                        "Preview capital: the reference amount, $500, set 2 Oct. An order's capital is re-read at Confirm", "Nothing is sent"):
                assert fig in detail, fig
            assert "risk of v4" in p.text_content("#oidetail") and "Under v" not in p.text_content("#oirows")
            p.click(".srow[data-c='DOGE']")
            detail = p.text_content("#oidetail")
            assert "Not selected · DOGE" in p.text_content("#oidetail") and "RSI out of band" in detail
            assert "Hyperliquid open-interest history missing. Unknown is not a pass." in detail
            assert "Plan the template" not in detail and "unknown" in p.text_content("#oidetail .vrow:nth-of-type(10)")
            assert p.get_attribute(".srow[data-c='DOGE'] .pill", "class") == "pill no"
            editor.edit(momentum.ID, {"op": "set", "index": 1, "values": ["70", "75"]})       # RSI 70 to 75
            p.goto(base + "draft")
            p.wait_for_selector(".srow[data-c='AVAX']")
            assert p.text_content("#oihead") == "Preview · draft from v4"
            assert ("Under v4 at the same instant: SUI not (no confirmed structure (pivot high, then a higher low, "
                    "price between)), AVAX selected, DOGE not (RSI out of band). The draft changes the verdict of AVAX.") \
                in p.text_content("#oirows")
            assert "Not selected · SUI" in p.text_content("#oidetail")          # none selected: the first opens
            p.fill("#oicoins", " ".join(f"C{i}" for i in range(11)))
            p.click("#oirun")
            p.wait_for_function("document.getElementById('oisay').textContent.indexOf('1 to 10') >= 0")
            b.close()
        assert store.draft(root, momentum.ID)["selection"]["criteria"][1]["values"] == ["70", "75"]
        assert [v["version"] for v in store.versions(root, momentum.ID)] == [1, 2, 3, 4]    # nothing saved
    finally:
        for s in (front, server):
            s.shutdown()
