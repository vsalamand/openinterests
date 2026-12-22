"""THE TICKET OF FRAMING 88 (correctifs du 2026-12-08, validated by Vincent at 10:19 UTC, « ok je valide »; mock-ups
v8c, `v8c-lecture-combinee.md` §1 and §6).

- §6: the Leverage first, under Market / Limit; no Price, Order nor Risk row; the risk beside the Stop (size × distance),
  following the size, a click on it opening the Risk sheet.
- C15: under the Size row, Hyperliquid's gauge — 0 to 100 %, its marks at 25, 50, 75 and 100 % —; its 100 % the largest
  size the ticket accepts: `sizing.size_at` unforced, bounded by the margin `margin.choose` asks; moved, it types the size
  and the risk follows; at 100 % of the Profile's own size, the size typed is cleared (the Profile sizes it again).
  No bound of its own: the quote judges a size the gauge gives as any size typed."""
from __future__ import annotations

import re
from decimal import Decimal as D

import pytest

from openinterests.account import profile
from openinterests.orders import manual, sizing
from tests.test_asset_page import Served, browser, text  # noqa: F401 — the browser fixture
from tests.test_portfolio_trade_block import T, prepared
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _rows(page: str) -> list:
    panel = page.split('id="oiprep"')[1].split('<div class="bact">')[0]
    return re.findall(r'<div class="hr[^"]*"[^>]*><span>([^<]+)', panel)


def _gauge(page: str) -> str:
    return re.search(r'<div class="sgz".*?<span class="sgp">.*?</span></div>', page.split('id="oiprep"')[1], re.S).group(0)


def test_the_ticket_s_rows_leverage_first_and_the_risk_beside_the_stop(tmp_path, monkeypatch, sdk_types):
    s = prepared(tmp_path, monkeypatch)
    page = s.desk.asset_page("avax", "0")
    rows = _rows(page)
    #: THE LEVERAGE UNDER MARKET / LIMIT (the Testnet price only on Testnet), THEN ENTRY, SIZE, STOP, TARGET
    #: A LIMIT'S PRICE ROW « PRICE », MARGIN AND FEES LAST (framing 106, lot 6)
    assert [r for r in rows if r != "Testnet price"] == ["Leverage", "Price", "Size", "Stop", "Target", "RR", "Funding",
                                                         "Liq. price", "Margin", "Fees"]
    assert "Good till cancelled" not in page and "<span>Risk" not in page.split('id="oiprep"')[1].split("<template")[0]
    #: THE RISK BESIDE THE STOP: 82.1 AVAX × 0.2 = $16.42, the button that opens the Risk sheet; the gain beside the Target
    stop = re.search(r'<div class="hr ef" data-row="stop">.*?</b></div>', page, re.S).group(0)
    assert re.search(r'<button type="button" class="hat rkhat" data-sheet="oirisk" aria-expanded="false">'
                     r'<span data-rv>−\$16.42</span></button><template id="oirisk"', stop)
    assert '<em class="hat pos" data-tv>+$147.78</em>' in page              # 82.1 × (12 − 10.2)
    #: THE ENTRY WITHOUT A ⓘ
    entry = re.search(r'<div class="hr ef" data-row="entry"><span>([^<]*)(<button[^>]*class="oii")?', page)
    assert entry.group(1) == "Price" and entry.group(2) is None


def test_the_gauge_s_100_is_the_profile_s_size_at_the_quote_and_a_size_typed_its_share(tmp_path, monkeypatch,
                                                                                        sdk_types):
    s = prepared(tmp_path, monkeypatch)
    fig = s.desk.asset("AVAX")["figures"]
    #: THE PROFILE'S OWN SIZE: 82.1 AVAX, the daily move its bound — the 100 %
    assert (fig["qty"], fig["size_max"], fig["size_max_by"], fig["size_pct"]) == ("82.1", "82.1", sizing.BY_DAILY, 100)
    assert "size_max_tip" not in fig                             # framing 88, C17: no ⓘ beside the gauge
    g = _gauge(s.desk.asset_page("avax", "0"))
    assert 'data-smax="82.1"' in g and 'value="100"' in g and "<b>100</b>%" in g and g.count('class="sgk on"') == 5
    assert "oii" not in g and "data-tip" not in g
    #: A SIZE TYPED, ITS SHARE: 41 of 82.1 → 50 %, the marks at 25 and 50 lit
    s.desk.prepare("AVAX", {"size": "41"})
    fig = s.desk.asset("AVAX")["figures"]
    assert (fig["qty"], fig["size_max"], fig["size_pct"]) == ("41", "82.1", 50)
    assert _gauge(s.desk.asset_page("avax", "0")).count('class="sgk on"') == 3      # 0, 25 and 50 of five stops (framing 106, lot 6)


def test_without_the_daily_move_the_100_is_the_max_loss_at_this_stop(tmp_path, monkeypatch, sdk_types):
    s = prepared(tmp_path, monkeypatch, vol=None)             # $100 at 0.2: 500 AVAX, under the capital's 980.39
    fig = s.desk.asset("AVAX")["figures"]
    assert (fig["size_max"], fig["size_max_by"]) == ("500", sizing.BY_RISK)


def test_the_margin_bounds_the_gauge_s_100_as_the_quote_would(tmp_path, monkeypatch, sdk_types):
    """$50 available at 10×: 50 × 0.98 × 10 ÷ 10.2 = 48.039… → 48.03 AVAX, under the Profile's 82.1 — the 100 % the
    margin's, never a size `margin.choose` refuses; that size quoted as it is."""
    s = prepared(tmp_path, monkeypatch)
    real = s.desk.service.quote_inputs

    def poor(coin, plan, read, **k):
        got = real(coin, plan, read, **k)
        return got if isinstance(got, str) else (*got[:3], D("50"))
    monkeypatch.setattr(s.desk.service, "quote_inputs", poor)
    fig = s.desk.asset("AVAX")["figures"]
    assert (fig["size_max"], fig["size_max_by"]) == ("48.03", "margin")
    s.desk.prepare("AVAX", {"size": fig["size_max"]})
    st = s.desk.asset("AVAX")
    assert st["figures"]["quote"]["qty"] == "48.03" and not st.get("why") and st["figures"]["size_pct"] == 100


def _range(p, pct: int, *, release: bool):
    p.evaluate("""([v, rel]) => { const r = document.querySelector('#oiprep .sgr'); r.value = String(v);
        r.dispatchEvent(new Event('input', {bubbles: true})); if (rel) r.dispatchEvent(new Event('change', {bubbles: true})); }""",
               [pct, release])


@pytest.mark.journey
@pytest.mark.parametrize("width", [400, 1280])
def test_the_gauge_types_the_size_the_risk_follows_and_100_gives_the_profile_s_size_back(tmp_path, monkeypatch,
                                                                                        sdk_types, browser, width):
    s = prepared(tmp_path, monkeypatch, vol=None)             # the 100 %: 500 AVAX, $100 at the stop
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_selector("#oiprep .sgr")
    assert p.inner_text("#oiprep .sgp b") == "100" and p.inner_text("#oiprep [data-rv]") == "−$100.00"
    #: MOVED TO 50 %: the size typed (250 AVAX), its value, the risk beside the Stop and the gain beside the Target follow,
    #: « Place order » held until the size is kept
    _range(p, 50, release=False)
    assert p.input_value("#oiszi") == "250" and p.inner_text("#oiprep .szv") == "$2,550.00"
    assert p.inner_text("#oiprep [data-rv]") == "−$50.00" and p.inner_text("#oiprep [data-tv]") == "+$450.00"
    assert p.inner_text("#oiprep .sgp b") == "50" and not p.is_enabled("#oiprep .go")
    #: RELEASED: kept for this trade as any size typed, quoted as it is
    _range(p, 50, release=True)
    p.wait_for_function("() => document.getElementById('oiszi').dataset.v0 === '250'")
    assert manual.draft(s.root, "AVAX")["size"] == "250" and p.is_enabled('[data-go="place"]')
    #: 25 %, A STEP OF THE ASSET ROUNDED DOWN (`floor_size`): 125 AVAX
    _range(p, 25, release=False)
    assert p.input_value("#oiszi") == "125" and p.inner_text("#oiprep [data-rv]") == "−$25.00"
    #: 100 %: THE PROFILE'S OWN SIZE — the size typed cleared, the Profile sizing it at each quote
    _range(p, 100, release=True)
    p.wait_for_function("() => document.getElementById('oiszi').dataset.v0 === '500'")
    d = manual.draft(s.root, "AVAX")
    assert (d.get("size"), d.get("risk")) == (None, None) and p.inner_text("#oiprep .sgp b") == "100"
    assert p.inner_text("#oiprep [data-rv]") == "−$100.00" and p.is_enabled('[data-go="place"]')
    #: A CLICK ON THE RISK OPENS THE RISK SHEET (C16 unchanged)
    p.click('#oiprep [data-row="stop"] .rkhat')
    p.wait_for_selector(".cpop .rkgo")
    assert p.input_value("#oirk") == "100.00"
    srv.server.shutdown()


def _market(tmp_path, monkeypatch, *, free=None):
    """A Market long on AVAX (ask 10.5, the quote's limit 10.521), its stop at 10, a size typed the quote refuses."""
    s = prepared(tmp_path, monkeypatch, vol=None)
    if free is not None:
        real = s.desk.service.quote_inputs

        def poor(coin, plan, read, **k):
            got = real(coin, plan, read, **k)
            return got if isinstance(got, str) else (*got[:3], D(free))
        monkeypatch.setattr(s.desk.service, "quote_inputs", poor)
    s.desk.prepare("AVAX", {"kind": "market"})
    s.desk.prepare("AVAX", {"size": "100"})
    return s


def test_a_market_s_100_at_the_margin_is_a_size_the_quote_accepts(tmp_path, monkeypatch, sdk_types):
    """Adversarial review of 9661b0df, 2: no quote (100 AVAX does not fit $50 at 10×), the 100 % at the limit the quote
    takes (the ask + 0.2 %, 10.521), not at the page's price: 50 × 0.98 × 10 ÷ 10.521 → 46.57 AVAX, which the margin
    accepts; at 10.5 it was 46.66, which it refused (« does not cover »)."""
    s = _market(tmp_path, monkeypatch, free="50")
    fig = s.desk.asset("AVAX")["figures"]
    assert not fig.get("quote") and fig["size_max_by"] == "margin"
    s.desk.prepare("AVAX", {"size": fig["size_max"]})
    st = s.desk.asset("AVAX")
    assert st["figures"].get("quote") and not st.get("why"), (fig["size_max"], st.get("why"))


def test_a_market_s_100_at_the_trading_capital_is_a_size_the_quote_accepts(tmp_path, monkeypatch, sdk_types):
    """Adversarial review of 9661b0df, 2: a $300 trading capital, its max loss $100: no quote (100 AVAX is over $300), the
    100 % the capital at the quote's limit, 300 ÷ 10.521 → 28.51 AVAX — never « Max $300 » (300 ÷ 10.5 gave 28.57)."""
    s = _market(tmp_path, monkeypatch)
    profile.write_profile(s.root, "300", at_ms=T)
    profile.write_risk(s.root, "usd", "100", at_ms=T)
    assert not s.desk.asset("AVAX")["figures"].get("quote")
    #: THE GAUGE AS A SIGNED TICKET COMPUTES IT, ITS FREE MARGIN READ ($1,000): the unsigned scene reads none without a
    #: quote; the 100 % at the limit the quote would take, its book read now
    rec = manual.build(coin="AVAX", direction="long", entry={"kind": "market", "price": "10.5"}, stop="10",
                       target="12", now_ms=int(s.desk.clock() * 1000))
    fig = s.desk._gauge("AVAX", {"lev": 10, "cap": "300"}, rec, D("10.5"), 2, {"free": D("1000")})
    assert fig["size_max_by"] == sizing.BY_CAPITAL
    s.desk.prepare("AVAX", {"size": fig["size_max"]})
    st = s.desk.asset("AVAX")
    assert st["figures"].get("quote") and not st.get("why"), (fig["size_max"], st.get("why"))


@pytest.mark.journey
@pytest.mark.parametrize("width", [1280])
def test_without_a_max_loss_the_gauge_s_100_types_the_trading_capital_s_size_and_quotes_it(tmp_path, monkeypatch,
                                                                                           sdk_types, browser, width):
    """Adversarial review of 9661b0df, 1: a trading capital of $10,000 and no max loss per trade, a stop set, a size
    typed: the 100 % the capital's, 10,000 ÷ 10.2 → 980.39 AVAX. Released there, that size is typed and quoted — never the
    size cleared, which no max loss can size again (« Risk not set », no quote)."""
    s = prepared(tmp_path, monkeypatch, vol=None)
    profile.update(s.root, {"risk": None, "risk_at": None})
    real = s.desk.service.quote_inputs

    def rich(coin, plan, read, **k):                          # the margin never the bound: $10,000 free
        got = real(coin, plan, read, **k)
        return got if isinstance(got, str) else (*got[:3], D("10000"))
    monkeypatch.setattr(s.desk.service, "quote_inputs", rich)
    s.desk.prepare("AVAX", {"size": "100"})
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": width, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_selector("#oiprep .sgr")
    assert p.get_attribute("#oiprep .sgz", "data-smax") == "980.39"
    _range(p, 100, release=True)
    p.wait_for_function("() => document.getElementById('oiszi').dataset.v0 === '980.39'", timeout=10_000)
    assert manual.draft(s.root, "AVAX").get("size") == "980.39"
    assert s.desk.asset("AVAX")["figures"].get("quote") and p.is_enabled('[data-go="place"]')
    srv.server.shutdown()
