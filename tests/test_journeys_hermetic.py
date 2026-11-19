"""PR #1436 CI, 2026-11-19: a WebSocket to Hyperliquid escaped `page.route` and overwrote a scene's mark (`conftest`)."""
import pytest
@pytest.mark.render
def test_a_journey_s_browser_never_reaches_hyperliquid():
    pw_ = pytest.importorskip("playwright.sync_api")
    with pw_.sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page()
        p.set_content("<html></html>")
        got = p.evaluate("""() => new Promise(r => { const w = new WebSocket('wss://api.hyperliquid-testnet.xyz/ws');
            w.onopen = () => r('open'); w.onerror = () => r('error'); setTimeout(() => r('timeout'), 8000); })""")
        b.close()
        assert got == "error"
