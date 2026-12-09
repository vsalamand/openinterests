"""AN ASSET'S PAGE ASKS HYPERLIQUID ONLY WHAT IT SHOWS (2026-11-20, the served asset pages and views):
- the page for nobody — the same bytes for every account and a visitor — has no quote in its ticket: it never reads the
  asset's book (0.25–0.8 s of a cold page); an account's view, whose ticket is quoted on it, still does;
- a market the order's network does not trade (`io:SNDK`: no `io` dex on Testnet) is never read there — neither its
  dex's markets nor its book: those reads failed, were never kept, and were made twice at every view (0.6 s)."""
from __future__ import annotations

from openinterests.account import files as af
from openinterests.market import capture
from tests.test_asset_page import scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _asked(s) -> list:
    asked, read = [], s.desk.service._reader
    s.desk.service._reader = lambda body: (asked.append(body), read(body))[1]
    return asked


def test_the_page_for_nobody_never_reads_the_asset_s_book_an_account_s_view_does(tmp_path, sdk_types):
    s = scene(tmp_path)
    asked = _asked(s)
    with af.common():
        s.desk.prime_display("AVAX")
        assert s.desk.asset_page("avax")
    assert asked and not [b for b in asked if b["type"] == "l2Book"]
    s.desk.asset_view("AVAX")
    assert [b for b in asked if b["type"] == "l2Book" and b["coin"] == "AVAX"]


def test_a_market_the_order_s_network_does_not_trade_is_never_read_there(tmp_path, sdk_types):
    s = scene(tmp_path)
    t = s.now_ms()
    ctx = {"AVAX": ["2000000", "10.5", "10.5", "-0.00001", "50000000"], "io:SNDK": ["100", "88", "88", "0.0001", "9e6"]}
    capture.append(s.root, {"t_ms": t - 30_000, "ctx": ctx, "prev_day": {"AVAX": "10"}})
    asked, read = [], s.desk.service._reader

    def reader(body):
        asked.append(body)
        if body["type"] == "perpDexs":
            return [None, {"name": "xyz"}]               # Testnet's builders' dexes: no `io`
        if body.get("dex") == "io" or body.get("coin") == "io:SNDK":
            raise OSError("HTTP Error 500")              # Testnet's answer for a dex it does not have
        return read(body)
    s.desk.service._reader = reader
    with af.common():
        s.desk.prime_display("io:SNDK")
        assert s.desk.asset_page("io-sndk")
    s.desk.prime_display("io:SNDK")
    s.desk.asset_view("io:SNDK")
    assert not [b for b in asked if b.get("dex") == "io" or b.get("coin") == "io:SNDK"], asked
    assert s.desk.asset("io:SNDK").get("not_traded") is True


def test_a_builder_s_market_names_its_dex_after_its_quote():
    """Vincent, 2026-12-09, on xyz:MSTR: « le petit XYZ aussi, il va après le USD. Il va pas entre MSTR et USD »."""
    import re
    from openinterests.app import asset_page
    html = asset_page.head("xyz:MSTR", None)
    assert re.search(r'<span class="tk">MSTR</span><span class="usd">-USD</span><span class="dex">xyz</span>', html), html
