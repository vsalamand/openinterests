"""THE PROPOSED PRICES READY AND SAID (Vincent's test, 2026-11-06): the Stop and Target windows of ZEC were empty — no
4H candle of ZEC on Testnet, its reasons kept but never shown; the levels are read at the page's opening, yet the window
asked them again; the chart read its candles again at each unit. And « Cancelled if Target or stop first »: removed."""
from __future__ import annotations

import json
import re

from tests.test_asset_chart_in_place import _candles
from tests.test_asset_page import Served, browser, scene, text  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_a_market_without_candles_says_so_in_its_windows(tmp_path, sdk_types):
    from openinterests.research.strategies import manual_assist
    s = scene(tmp_path)
    real = s.desk.service._testnet_info
    def info(body):
        return [] if body.get("type") == "candleSnapshot" else real(body)
    levels = manual_assist.assisted(s.root, post=info, clock=lambda: s.now_ms() / 1000)
    got = levels({"coin": "AVAX", "unit": "4h"})
    assert not got["entry"] and not got["stop"] and not got["target"]
    assert got["unknown"]["*"] == "No 4H candles for AVAX", got["unknown"]


def test_no_cancelled_if_line_in_the_block(tmp_path, sdk_types):
    """Vincent, 2026-11-06, on « Cancelled if Target or stop first »: « supprime ça » — the rule stays the trader's."""
    from openinterests.research.momentum_breakout import asset_page
    from tests.test_asset_page import _confirmed
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    assert "Cancelled if" not in asset_page.panel(s.desk.asset("AVAX"))
    _confirmed(s)
    assert "Cancelled if" not in asset_page.panel(s.desk.asset("AVAX"))


def _levels_body(stop="9.50", target="13.00"):
    def opt(name, price):
        return {"name": name, "price": price, "words": f"{name} {price}", "unit": "4h", "close_ms": 0}
    return {"entry": [], "stop": [opt("Swing low", stop)], "target": [opt("Prior high", target)], "unknown": {},
            "unit": "4h", "chosen": {}}


def test_the_windows_open_on_the_levels_read_at_the_page_s_opening(tmp_path, sdk_types, browser):
    """Read once at the opening, shown at once: Stop then Target open on that answer, no read of their own; a change of
    the preparation (its side, its stop) reads them again."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    _candles(s)
    asked = []
    srv = Served(s, tmp_path, assisted=lambda b: (asked.append(b), _levels_body())[1])
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_function("() => true")
    for _ in range(50):
        if asked:
            break
        p.wait_for_timeout(100)
    p.wait_for_timeout(300)
    n = len(asked)
    assert n == 1, asked
    p.click('[data-menu="stop"]')
    p.wait_for_selector('.pm.full [data-pr="9.50"]', timeout=3000)
    p.click(".pm.full .x")
    p.click('[data-menu="target"]')
    p.wait_for_selector('.pm.full [data-pr="13.00"]', timeout=3000)
    p.click(".pm.full .x")
    assert len(asked) == n                                   # no read of their own
    p.click('[data-set="direction"][data-v="short"]')
    p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')")
    p.click('[data-menu="stop"]')
    p.wait_for_selector('.pm.full [data-pr]', timeout=3000)
    assert len(asked) > n                                    # the preparation changed: read again
    srv.server.shutdown()


def test_a_unit_read_once_is_drawn_again_without_a_read(tmp_path, sdk_types, browser):
    """The chart reads each unit's candles once, the others after the page shows: a unit chosen is drawn from them at
    once; the minute's read brings it up to date."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    _candles(s)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    now = s.now_ms()
    reads = []
    def info(route):
        body = json.loads(route.request.post_data or "{}")
        if body.get("type") != "candleSnapshot":
            return route.abort()
        req = body["req"]
        reads.append(req["interval"])
        step = {"15m": 900_000, "1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000, "1w": 604_800_000}[req["interval"]]
        t0 = now // step * step
        rows = [{"t": t0 - (60 - i) * step, "T": t0 - (59 - i) * step - 1, "o": "10", "h": "10.5", "l": "9.8",
                 "c": "10.2", "v": "1", "i": req["interval"], "s": "AVAX", "n": 1} for i in range(60)]
        return route.fulfill(status=200, content_type="application/json", body=json.dumps(rows))
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.route(re.compile(r"^https://api\.hyperliquid(-testnet)?\.xyz/info$"), info)
    p.goto(srv.url())
    p.wait_for_function("() => (window.oiCharts || []).length > 0", timeout=15000)
    for _ in range(80):                                       # the other units read after the page shows
        if {"15m", "1h", "1d", "1w"} <= set(reads):
            break
        p.wait_for_timeout(100)
    assert {"15m", "1h", "1d", "1w"} <= set(reads), reads
    n = len(reads)
    p.click('#oitf [data-tf="1h"]')
    p.wait_for_selector('#oitf [data-tf="1h"].on')
    p.wait_for_function("() => document.getElementById('oichart').oiChart.oiTfS === 3600", timeout=1000)
    assert reads[n:] in ([], ["1h"])                          # drawn from what was read; at most its catch-up
    srv.server.shutdown()


def test_a_change_of_side_empties_the_prices_of_the_other_side(tmp_path, sdk_types):
    """Vincent, 2026-11-06 (HYPE: a short's stop and Target kept under « Market buy », the chart drawing a short): « tu
    resets les champs quand on passe de Long à Short ». A limit's entry, the stop and the Target belong to one side:
    changing side empties them, their origins with them; choosing the same side again keeps them."""
    from openinterests.research import manual
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "short", "kind": "limit", "entry": "10.8", "stop": "11", "stop_from": "Swing high · 4H",
                            "target": "9"})
    s.desk.prepare("AVAX", {"direction": "short"})
    assert manual.draft(s.root, "AVAX")["stop"] == "11"
    s.desk.prepare("AVAX", {"direction": "long"})
    d = manual.draft(s.root, "AVAX")
    assert d["direction"] == "long" and d["kind"] == "limit"
    assert not {"entry", "stop", "target", "stop_from", "stop_opt", "entry_from", "entry_opt"} & set(d), d


def _listing(s, *, delisted=(), absent=()):
    """Testnet's listing as the scene's double gives it, `delisted` retired (isDelisted), `absent` not listed."""
    real = s.desk.service._testnet_info

    def info(body):
        got = real(body)
        if body.get("type") in ("meta", "metaAndAssetCtxs"):
            meta = got[0] if isinstance(got, list) else got
            meta["universe"] = [dict(a, **({"isDelisted": True} if a["name"] in delisted else {}))
                                for a in meta["universe"] if a["name"] not in absent]
        return got
    s.desk.service._testnet_info = info


def test_a_market_testnet_does_not_trade_says_it_on_its_press(tmp_path, sdk_types):
    """D1 (Vincent, 2026-11-07): ZEC retired from Testnet, XRP absent — the block stays, greyed: its sides and prices
    closed, every figure « — », and its press says why, « Not traded on Testnet », in place of « Place order »."""
    from openinterests.research.momentum_breakout import asset_page
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"stop": "10", "target": "12"})
    real = s.desk.service._testnet_info
    for kw in ({"delisted": ("AVAX",)}, {"absent": ("AVAX",)}):
        s.desk.service._testnet_info = real
        _listing(s, **kw)
        st = s.desk.asset("AVAX")
        assert st.get("not_traded") is True, st
        panel = asset_page.panel(st)
        assert "data-menu" not in panel and "Not traded on Testnet</button>" in panel, panel
        assert 'disabled data-set="direction"' in panel and "Place order" not in panel
        assert text(panel).count("—") >= 6
    s.desk.service._testnet_info = real
    _listing(s)
    assert not s.desk.asset("AVAX").get("not_traded")


def test_a_listing_not_read_is_never_taken_for_not_traded(tmp_path, sdk_types):
    """UNKNOWN is never FLAT: Testnet's listing unread, the preparation stays as it is."""
    s = scene(tmp_path)
    real = s.desk.service._testnet_info

    def info(body):
        if body.get("type") == "meta":
            raise OSError("unread")
        return real(body)
    s.desk.service._testnet_info = info
    assert not s.desk.asset("AVAX").get("not_traded")


def test_a_market_not_traded_here_has_one_source_of_prices(tmp_path, sdk_types):
    """D1: no Testnet price frozen beside the main network's chart — the page of a market Testnet does not trade, its
    row on the left, its header and its chart, all at the main network's prices."""
    s = scene(tmp_path)
    page = s.desk.asset_page("avax")                            # listed: Testnet's prices, as before
    assert re.search(r'data-net="test" data-coin="AVAX"', page.split('<aside class="lp">')[1].split("</aside>")[0])
    _listing(s, delisted=("AVAX",))
    page = s.desk.asset_page("avax")
    left = page.split('<aside class="lp">')[1].split("</aside>")[0]
    assert re.search(r'data-net="main" data-coin="AVAX"', left)
    assert re.search(r'<div data-net="main" data-coin="AVAX">', page)
    assert '"AVAX"' in re.search(r'"off":\[([^]]*)\]', page).group(1)
    assert s.desk.asset_view("AVAX")["chart"]["net"] == "main"


def _fib_body(unit="4h", why=None):
    t = 1_790_000_000_000

    def opt(name, price, **k):
        return dict({"name": name, "price": price, "words": f"{name} words", "unit": unit, "close_ms": 0}, **k)
    fib = {"why": why} if why else {"low": "9.6", "high": "10.6", "t_low": t, "t_high": t + 14_400_000 * 3}
    entry = [] if why else [opt("Fib 38.2% · 4H", "10.218"), opt("Fib 50% · 4H", "10.1"), opt("Fib 61.8% · 4H", "9.982")]
    entry += [opt("Daily · Open", "10.05"), opt("Weekly · Open", "10.05"), opt("EMA 20 · 4H", "10.6", why="above the price")]
    stop = [opt("Swing low · 4H", "9.599", level="9.6")]
    return {"unit": unit, "entry": entry, "stop": stop, "target": [], "fib": fib, "chosen": {}}


def test_the_entry_window_says_the_move_its_fib_comes_from(tmp_path, sdk_types, browser):
    """D2 (Vincent, 2026-11-07): the window's title says the order; the Fib together under its two ends, dated, in the
    order of the move, drawn on the chart while the window is open (on a computer); the other levels one row per
    price, every name at that price on it; no « level » under a stop's price."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit"})
    _candles(s)
    srv = Served(s, tmp_path, assisted=lambda b: _fib_body())
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_function("() => (window.oiCharts || []).length > 0", timeout=15000)
    lines = "() => document.getElementById('oichart').oiChart.oiSeries.priceLines().length"
    before = p.evaluate(lines)
    p.click('[data-menu="entry"]')
    p.wait_for_selector(".pm.full [data-fi]")
    w = text(p.inner_html(".pm.full"))
    assert w.startswith("Entry Limit buy") and "Fib · 4H Low $9.6000" in w and "High $10.600" in w, w
    assert [p.inner_text(f'.pm.full [data-fi="{i}"] span') for i in range(3)] == ["Fib 38.2%", "Fib 50%", "Fib 61.8%"]
    assert p.locator('.pm.full .o[data-pr="10.05"]').count() == 1
    assert "Weekly · Open" in p.inner_text('.pm.full .o[data-pr="10.05"]')
    assert p.evaluate(lines) == before + 5                     # three levels and the two ends
    p.click(".pm.full .x")
    assert p.evaluate(lines) == before
    p.click('[data-menu="stop"]')
    p.wait_for_selector('.pm.full [data-pr="9.599"]')
    assert "level" not in p.inner_text(".pm.full")
    srv.server.shutdown()


def test_no_fib_says_why(tmp_path, sdk_types, browser):
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit"})
    srv = Served(s, tmp_path, assisted=lambda b: _fib_body(why="one-candle move"))
    p = browser.new_page(viewport={"width": 400, "height": 860}, is_mobile=True, has_touch=True)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.click('[data-menu="entry"]')
    p.wait_for_selector(".pm.full .o.off")
    assert "Fib · 4H No Fib one-candle move" in text(p.inner_html(".pm.full"))
    srv.server.shutdown()


def test_on_a_phone_the_unit_is_chosen_in_the_window(tmp_path, sdk_types, browser):
    """D2: on a phone the window covers the chart — its unit chosen in it, the chart's own: 1H there is 1H on the
    chart, and the levels of 1H."""
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit"})
    asked = []
    srv = Served(s, tmp_path, assisted=lambda b: (asked.append(b.get("unit")), _fib_body(b.get("unit") or "4h"))[1])
    p = browser.new_page(viewport={"width": 400, "height": 860}, is_mobile=True, has_touch=True)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.click('[data-menu="entry"]')
    p.wait_for_selector('.pm.full [data-lu="4h"].on')
    p.click('.pm.full [data-lu="1h"]')
    p.wait_for_selector('#oitf [data-tf="1h"].on')
    p.wait_for_function("() => [...document.querySelectorAll('.pm.full .g')].some(g => g.textContent.includes('1H'))")
    assert "1h" in asked
    srv.server.shutdown()


def test_a_price_chosen_says_its_origin_on_its_line(tmp_path, sdk_types):
    """D2: after the choice the chart's line says where its price comes from — « Entry · Fib 50% · 4H »."""
    from openinterests.research.momentum_breakout import asset_page
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit", "entry": "10.1", "entry_from": "Fib 50% · 4H · 9.6 → 10.6",
                            "stop": "9.5", "stop_from": "Swing low · 4H"})
    st = s.desk.asset("AVAX")
    held = asset_page.chart_payload("AVAX", st, [], now_ms=s.now_ms(), net="test")["held"]
    assert [l["name"] for l in held] == ["Entry · Fib 50% · 4H", "Stop loss · Swing low · 4H"]
    assert 'data-from="Fib 50% · 4H · 9.6 → 10.6"' in asset_page.panel(st)


def test_a_market_not_traded_draws_no_plan(tmp_path, sdk_types):
    """Independent review of the real screens (IMPORTANT): a draft prepared before the market was retired — the block
    says « — », the chart drew its whole plan. Nothing drawn: one thing, one place."""
    from openinterests.research.momentum_breakout import asset_page
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    _listing(s, delisted=("AVAX",))
    st = s.desk.asset("AVAX")
    p = asset_page.chart_payload("AVAX", st, [], now_ms=s.now_ms(), net="main")
    assert p["held"] == [] and p["stop"] is None and p["target"] is None


def test_a_row_at_one_price_is_its_named_level(tmp_path, sdk_types, browser):
    """Independent review (IMPORTANT): one row per price took « Nearest support » as its identity — chosen, the
    entry followed the nearest level at each close, not the level the trader saw. The row is the named level, the
    nearest one said under it."""
    from openinterests.research import manual
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit"})
    body = _fib_body()
    body["entry"].insert(3, {"name": "Nearest support", "price": "10.05", "words": "Daily · Open", "unit": "4h", "close_ms": 0})
    srv = Served(s, tmp_path, assisted=lambda b: body)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.click('[data-menu="entry"]')
    p.wait_for_selector('.pm.full .o[data-pr="10.05"]')
    row = p.inner_text('.pm.full .o[data-pr="10.05"] span')
    assert row.startswith("Daily · Open") and "Nearest support" in row, row
    p.click('.pm.full .o[data-pr="10.05"]')
    p.wait_for_function("() => !document.getElementById('oiprep').hasAttribute('aria-busy')")
    assert manual.draft(s.root, "AVAX")["entry_opt"]["name"] == "Daily · Open"
    srv.server.shutdown()


def test_a_fib_chosen_keeps_its_ends_marked_when_the_candles_come_late(tmp_path, sdk_types, browser):
    """Independent review (IMPORTANT): on Testnet the chart is drawn when its candles come — the ends of a Fib chosen
    were looked for before, and never marked. They are marked once the chart is drawn, however late."""
    import json as _json
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit", "entry": "10.1",
                            "entry_from": "Fib 50% · 4H · 9.6 → 10.6"})
    srv = Served(s, tmp_path, assisted=lambda b: _fib_body())
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    now = s.now_ms()

    def info(route):
        body = _json.loads(route.request.post_data or "{}")
        if body.get("type") != "candleSnapshot":
            return route.abort()
        import time
        time.sleep(1.5)
        step = 14_400_000
        rows = [{"t": now // step * step - (60 - i) * step, "T": now // step * step - (59 - i) * step - 1, "o": "10",
                 "h": "10.5", "l": "9.8", "c": "10.2", "v": "1", "i": "4h", "s": "AVAX", "n": 1} for i in range(60)]
        return route.fulfill(status=200, content_type="application/json", body=_json.dumps(rows))
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.route(re.compile(r"^https://api\.hyperliquid(-testnet)?\.xyz/info$"), info)
    p.goto(srv.url())
    p.wait_for_function("() => window.oiOriginMarks && window.oiOriginMarks.markers().length === 2", timeout=8000)
    srv.server.shutdown()


def test_a_one_candle_move_says_its_candle():
    """Mock-up m2, validated: « one-candle move · Sep 30 22:00 » — the candle, so the trader sees it on the chart."""
    from tests.test_manual_assisted_prices import H4, candles
    from openinterests.research.strategies import entry_options as eo
    cs = candles()
    for k in cs[201:]:
        k["h"] = min(k["h"], 89.4)
        k["o"] = k["c"] = min(k["c"], 89.3)
        k["l"] = min(k["l"], k["c"] - 0.1)
    cs[200]["h"] = 95.0
    got = eo.manual_options(cs, "Daily candles not read", "4h candles not read", unit="4h", at_ms=cs[-1]["t"] + H4,
                            direction="long", price=89.35)
    assert got["fib"] == {"why": "one-candle move", "t": cs[200]["t"]}
