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

from openinterests.ideas.strategies import editor as ed
from openinterests.ideas.strategies import momentum, store
from openinterests.app import strategy_pages as pages
from tests.test_strategies_edit_page import _dashboard
from tests.test_strategies_preview import NOW, contexts, oi_at, read
from tests.test_strategies_process import PROCESS
from tests.profile_scene import allocated_at as _allocated_at


@pytest.mark.render
@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
def test_three_verdicts_a_plan_and_the_base_on_one_page(tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    root, site = tmp_path / "root", tmp_path / "site"
    store.seed(root)
    _allocated_at(root, "500", "2026-10-02T10:00:00.000Z")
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
    base = f"http://127.0.0.1:{front.server_address[1]}/watchlist/preview/?id={momentum.ID}&v="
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
            assert "$23.2M Vol · 10 of 10 pass" in avax and "plan · maximum buy price 11.295" in avax and "Selected" in avax
            assert "8 of 10 pass · 1 undecidable" in sui and "Pullback in an uptrend (A–B–C) · Open interest" in sui and "Not selected" in sui
            detail = p.text_content("#oidetail")                    # the selected one opens, not the first listed
            assert "Selected · AVAX" in detail and "Hyperliquid perp · $10.998 at 14:00:09" in detail and "11.615 › EMA 9.162" in detail
            for fig in ("11.295", "2R to the Target", "13.81", "AVAX · $156", "$5.00", "1 % of $500 allocated capital, set 2 Oct",
                        "Preview capital: the allocated capital, $500, set 2 Oct. An order's capital is re-read at Confirm", "Nothing is sent"):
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
            assert p.text_content("#oihead") == "Preview · draft from v6"
            assert ("Under v6 at the same instant: SUI not (no confirmed structure (pivot high, then a higher low, "
                    "price between)), AVAX selected, DOGE not (RSI out of band). The draft changes the verdict of AVAX.") \
                in p.text_content("#oirows")
            assert "Not selected · SUI" in p.text_content("#oidetail")          # none selected: the first opens
            p.fill("#oicoins", " ".join(f"C{i}" for i in range(11)))
            p.click("#oirun")
            p.wait_for_function("document.getElementById('oisay').textContent.indexOf('1 to 10') >= 0")
            b.close()
        assert store.draft(root, momentum.ID)["selection"]["criteria"][1]["values"] == ["70", "75"]
        assert [v["version"] for v in store.versions(root, momentum.ID)] == [1, 2, 3, 4, 6]    # nothing saved
    finally:
        for s in (front, server):
            s.shutdown()


@pytest.mark.render
@pytest.mark.skip(reason="retired with the Watchlist (lot H1, 81-trading-intelligence/RETRAIT-SURFACES.md): its surface is out of the interface, its code kept")
def test_a_divergence_watch_on_tao_avax_and_sui(tmp_path):
    """Mock-up screens 11–12: a Watch on « RSI and CVD » 4h divergences previewed at noon —
    TAO's alert told with the message it would carry, never sent; the CVD's source named
    with its coverage."""
    playwright = pytest.importorskip("playwright.sync_api")
    from openinterests.ideas.strategies import editor as edmod
    from tests.test_strategies_divergence import candles as golden, deltas as golden_deltas
    from tests.test_strategies_divergence_criterion import crit
    root, site = tmp_path / "root", tmp_path / "site"
    store.seed(root)
    rules = json.loads(json.dumps(edmod.NEW_RULES))
    #: A VERSION SAVED BEFORE THE TIMEFRAME MANDATE: the 4h clock and its composition of then
    from openinterests.ideas.strategies import composition
    rules["clock"] = "4h-close"
    rules["result"]["composition"] = json.loads(json.dumps(composition.DEFAULTS))
    rules["selection"]["criteria"] = [crit(indicator="both")]
    rules["result"]["composition"]["direction"] = "short"            # a bearish divergence plans a short
    store.create(root, ident="rsi-cvd-divergence", name="RSI · CVD divergence 4h", rules=rules, now="2026-10-07T12:30:00.000Z")
    store.save(root, "rsi-cvd-divergence", now="2026-10-07T12:31:00.000Z")
    for rel, html in pages.render(root).items():
        (site / rel).parent.mkdir(parents=True, exist_ok=True)
        (site / rel).write_text(html)
    now = 1791374409212
    coins = ("TAO", "AVAX", "SUI")

    def read4h(coin, interval, start, end, pacer=None):
        return [k for k in golden(coin) if start <= k["t"] <= end] if interval == "4h" and coin in coins else []

    def ctx(pacer=None, sizes=False):
        return {"t_ms": now, "ctx": {c: ("1", "1", "1", "0", "90000000") for c in coins}, "sizes": {}}
    server = ThreadingHTTPServer(("127.0.0.1", 0), ed.handler(ed.Editor(root), preview=PROCESS.previewer(
        root, clock=lambda: now / 1000, read=read4h, contexts=ctx, oi_at=oi_at,
        klines=lambda coin, iv, s, e: {k: v for k, v in golden_deltas(coin).items() if s <= k < e})))
    dash = _dashboard()
    dash.Handler.strategies_port, dash.Handler.api_port = server.server_address[1], 9
    front = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(dash.Handler, directory=str(site)))
    for s in (server, front):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        with playwright.sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 400, "height": 900})
            p.add_init_script("try { localStorage.setItem('oi-preview-coins', 'AVAX, TAO, SUI') } catch (e) {}")
            p.goto(f"http://127.0.0.1:{front.server_address[1]}/watchlist/preview/?id=rsi-cvd-divergence&v=1")
            p.wait_for_selector(".srow[data-c='SUI']")
            assert "CVD: Binance USDⓈ-M list v1 of 2026-10-07: 173 Hyperliquid contracts" in p.text_content("#oidata")
            assert "Selected" in p.text_content(".srow[data-c='TAO']") and "Not selected" in p.text_content(".srow[data-c='AVAX']")
            detail = p.text_content("#oidetail")                               # TAO, the selected one
            for said in ("Alert · fired 6 Oct 10:00 · extended 1×", "309.44 → 309.99", "Binance USDⓈ-M TAOUSDT · net −10.6k",
                         "a 4h close above 309.99 or 9 Oct 14:00 Paris", "not sent, no button",
                         "TAO · bearish divergence 4h", "Not a plan."):
                assert said in detail, said
            p.click(".srow[data-c='AVAX']")
            assert "no live bearish divergence" in p.text_content("#oidetail")
            b.close()
    finally:
        for s in (front, server):
            s.shutdown()


def test_a_plan_row_s_label_never_shrinks_under_its_figure():
    from openinterests.app import preview_page
    assert ".prow b{font-weight:500;min-width:84px;flex:none}" in preview_page.CSS
