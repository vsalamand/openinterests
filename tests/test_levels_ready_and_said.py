"""THE PROPOSED PRICES READY AND SAID (Vincent's test, 2026-11-06): the Stop and Target windows of ZEC were empty — no
4H candle of ZEC on Testnet, its reasons kept but never shown; the levels are read at the page's opening, yet the window
asked them again; the chart read its candles again at each unit. And « Cancelled if Target or stop first »: removed."""
from __future__ import annotations

import pytest
import re

from tests.test_asset_chart_in_place import _candles
from tests.test_asset_page import Served, browser, scene, text  # noqa: F401 — the fixture
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def test_a_market_without_candles_says_so_in_its_windows(tmp_path, sdk_types):
    from openinterests.ideas.strategies import manual_assist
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
    from openinterests.app import asset_page
    from tests.test_asset_page import _confirmed
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    assert "Cancelled if" not in asset_page.panel(s.desk.asset("AVAX"))
    _confirmed(s)
    assert "Cancelled if" not in asset_page.panel(s.desk.asset("AVAX"))


def test_a_change_of_side_empties_the_prices_of_the_other_side(tmp_path, sdk_types):
    """Vincent, 2026-11-06 (HYPE: a short's stop and Target kept under « Market buy », the chart drawing a short): « tu
    resets les champs quand on passe de Long à Short ». A limit's entry, the stop and the Target belong to one side:
    changing side empties them, their origins with them; choosing the same side again keeps them."""
    from openinterests.orders import manual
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
    from openinterests.app import asset_page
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


def test_a_visitor_reads_not_traded_on_a_market_testnet_does_not_trade(tmp_path, sdk_types):
    """Served fa90c91c, 2026-11-20 (`io:SNDK`, no `io` dex on Testnet): the page for nobody — a visitor's — offered
    « Connect to trade » and a « Testnet price » on a market Testnet does not trade; the account's own ticket said « Not
    traded on Testnet ». One rule for both (D1): the visitor's ticket is the same greyed block."""
    from openinterests.account import files as af
    s = scene(tmp_path)
    _listing(s, absent=("AVAX",))
    with af.common():
        page = s.desk.asset_page("avax", "0")
    visit = page.split('<template id="oivisit">', 1)[1].split("</template>", 1)[0]
    assert "Not traded on Testnet</button>" in visit and "Connect to trade" not in visit, visit
    assert "Testnet price" not in visit


def test_a_visitor_on_a_market_testnet_trades_is_asked_to_connect(tmp_path, sdk_types):
    """The other side of the rule: a market Testnet lists, the visitor's ticket is « Connect to trade »."""
    from openinterests.account import files as af
    s = scene(tmp_path)
    _listing(s)
    with af.common():
        page = s.desk.asset_page("avax", "0")
    visit = page.split('<template id="oivisit">', 1)[1].split("</template>", 1)[0]
    assert "Connect to trade" in visit and "Not traded on" not in visit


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
    from tests.test_parcours_common import _kept_columns
    _kept_columns(s.root)
    s.desk.asset_pane("avax")                                   # the column ready, with the page
    page = s.desk.asset_page("avax")                            # listed: the column at Mainnet's, as Markets (#1474)
    assert re.search(r'data-net="main" data-coin="AVAX"', page.split('<aside class="lp">')[1].split("</aside>")[0])
    _listing(s, delisted=("AVAX",))
    s.desk.asset_pane("avax")
    page = s.desk.asset_page("avax")
    left = page.split('<aside class="lp">')[1].split("</aside>")[0]
    assert re.search(r'data-net="main" data-coin="AVAX"', left)
    assert re.search(r'<div data-net="main" data-coin="AVAX">', page)
    assert '"net":"main"' in left                               # every row at Mainnet's: no market set apart (#1474)
    assert s.desk.asset_view("AVAX")["chart"]["net"] == "main"


def _fib_body(unit="4h", why=None, chosen=None):
    """An answer of `/api/strategies/assisted` as `manual_options` writes it (reviews/47): the move in use and its levels,
    the period levels with their normal name and their short one, the price now 10.5."""
    t = 1_790_000_000_000

    def opt(name, price, **k):
        return dict({"name": name, "label": name, "price": price, "words": f"{name} words", "unit": unit, "close_ms": 0}, **k)
    fibs = [opt(f"Fib {x}% · 4H", p, label=f"Fib {x}%", fib=True, words=f"Fib {x}% · 4H · 9.6 → 10.6")
            for x, p in (("23.6", "10.364"), ("38.2", "10.218"), ("50", "10.1"), ("61.8", "9.982"), ("78.6", "9.814"))]
    move = {"low": "9.6", "high": "10.6", "t_low": t, "t_high": t + 14_400_000 * 3, "unit": unit, "levels": fibs}
    entry = [] if why else list(fibs)
    entry += [opt("Daily · Open", "10.05", label="Daily Open", words="DO"),
              opt("Weekly · Open", "10.05", label="Weekly Open", words="WO"),
              opt("EMA 20 · 4H", "10.6", why="above the price")]
    stop = [opt("Swing low · 4H", "9.6", rr="2.0"), opt("Weekly · Previous high", "10.8", label="Previous Week High",
                                                   words="PWH", why="above the entry")]
    return {"unit": unit, "price": "10.5", "ref": "10.1", "dir": "long", "entry": entry, "stop": stop, "target": [],
            "moves": [] if why else [move], "fib": {"why": why} if why else {k: move[k] for k in ("low", "high", "t_low", "t_high")},
            "chosen": chosen or {}, "set": {"entry": "10.1", "target": "11.1"}}


def test_a_price_chosen_says_its_origin_on_its_line(tmp_path, sdk_types):
    """D2: after the choice the chart's line says where its price comes from — « Entry · Fib 50% · 4H »."""
    from openinterests.app import asset_page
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
    from openinterests.app import asset_page
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    _listing(s, delisted=("AVAX",))
    st = s.desk.asset("AVAX")
    p = asset_page.chart_payload("AVAX", st, [], now_ms=s.now_ms(), net="main")
    assert p["held"] == [] and p["stop"] is None and p["target"] is None


@pytest.mark.render
@pytest.mark.journey
def test_a_level_touched_is_taken_then_confirm_sets_it_with_its_move(tmp_path, sdk_types, browser):
    """R5, R10, R2: a level touched goes in the field, ticked, its distance and its RR said; « Confirm » sets it with
    its origin — a Fib's with its move —; a price typed is drawn while it is typed, its distance in the field."""
    from openinterests.orders import manual
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit", "stop": "9.5", "target": "11.1"})
    _candles(s)
    srv = Served(s, tmp_path, assisted=lambda b: dict(_fib_body(), set={"stop": "9.5", "target": "11.1"}))
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.goto(srv.url())
    p.wait_for_function("() => (window.oiCharts || []).length > 0", timeout=15000)
    p.click('[data-menu="entry"]')
    p.click('.pm.full .plv')                                 # the levels, asked (2026-12-06)
    p.wait_for_selector('.pm.full .lv[data-pr="10.1"]')
    p.click('.pm.full .lv[data-pr="10.1"]')
    assert p.input_value(".pm.full .pin") == "10.100"
    assert p.inner_text('.pm.full .lv.on span').startswith("\u2713 Fib 50%")
    assert p.inner_text(".pm.full .tz") == "\u22123.8% \u00b7 RR 1.7"            # (10.1/10.5 − 1); (11.1 − 10.1)/(10.1 − 9.5)
    p.click(".pm.full .pgo")
    p.wait_for_function("() => !document.querySelector('.pm.full') && !document.getElementById('oiprep').hasAttribute('aria-busy')")
    d = manual.draft(s.root, "AVAX")
    assert d["entry"] == "10.1" and d["entry_from"] == "Fib 50% · 4H · 9.6 → 10.6"
    assert d["entry_opt"]["name"] == "Fib 50% · 4H" and d["entry_opt"]["move"]["low"] == "9.6"
    #: A PRICE TYPED: drawn while typed, its distance in the field, no origin
    lines = "() => document.getElementById('oichart').oiChart.oiSeries.priceLines().map(l => l.options().title)"
    p.click('[data-menu="target"]')
    p.click('.pm.full .plv')                                 # the levels, asked (2026-12-06)
    p.wait_for_selector(".pm.full .pin")
    p.fill(".pm.full .pin", "11.4")
    p.wait_for_timeout(600)                                                         # drawn after the typing's pause
    assert "Target" in p.evaluate(lines)
    assert p.inner_text(".pm.full .tz").startswith("+12.9%")                       # from the entry, 10.1
    srv.server.shutdown()


def test_a_one_candle_move_says_its_candle():
    """Mock-up m2, validated: « one-candle move · Sep 30 22:00 » — the candle, so the trader sees it on the chart."""
    from tests.test_manual_assisted_prices import H4, candles
    from openinterests.ideas.strategies import entry_options as eo
    cs = candles()
    for k in cs[201:]:
        k["h"] = min(k["h"], 89.4)
        k["o"] = k["c"] = min(k["c"], 89.3)
        k["l"] = min(k["l"], k["c"] - 0.1)
    cs[200]["h"] = 95.0
    got = eo.manual_options(cs, "Daily candles not read", "4h candles not read", unit="4h", at_ms=cs[-1]["t"] + H4,
                            direction="long", price=89.35)
    assert got["fib"] == {"why": "one-candle move", "t": cs[200]["t"]}


def test_an_older_unit_s_failure_never_overwrites_the_unit_asked_now(tmp_path, sdk_types, browser):
    """GPT review of bad4cbd5 (IMPORTANT, reproduced): on a phone 1H then 1D asked, 1H failing late, 1D answering —
    1H's failure wrote « Not read » and 1D's levels were then ignored. An older read, answered or failed, never touches
    the window of the read asked now."""
    import json as _json
    from tests.inplace_harness import Held
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "long", "kind": "limit"})
    srv = Served(s, tmp_path, assisted=lambda b: _fib_body(b.get("unit") or "4h"))
    p = browser.new_page(viewport={"width": 400, "height": 860}, is_mobile=True, has_touch=True)
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    held = Held(p, re.compile(r".*/api/strategies/assisted$"), first=2, count=None)
    p.goto(srv.url())
    p.click('[data-menu="entry"]')
    p.click('.pm.full .plv')                                 # the levels, asked (2026-12-06)
    p.wait_for_selector(".pm.full .lv")
    p.click('.pm.full [data-lu="1h"]')
    held.wait(p, 1)
    p.click('.pm.full [data-lu="1d"]')
    held.wait(p, 2)
    held.routes[0].fulfill(status=500, content_type="application/json", body="{}")    # 1H fails, late
    p.wait_for_timeout(300)
    held.answer(1, _json.dumps(_fib_body("1d")))                                       # 1D answers
    p.wait_for_selector(".pm.full .lv", timeout=5000)
    assert "Not read" not in p.inner_text(".pm.full")
    srv.server.shutdown()


def test_the_chart_s_last_unit_is_the_next_asset_s(tmp_path, sdk_types, browser):
    """Vincent's test, 2026-11-08: « je passe sur 1 day. Quand je change d'asset, je veux que ça reste sur du 1 day » —
    the last unit chosen on a chart is the default of the next one opened."""
    import json as _json
    s = scene(tmp_path)
    srv = Served(s, tmp_path)
    p = browser.new_page(viewport={"width": 1280, "height": 900})
    now = s.now_ms()

    def info(route):
        body = _json.loads(route.request.post_data or "{}")
        if body.get("type") != "candleSnapshot":
            return route.abort()
        step = 86_400_000
        rows = [{"t": now // step * step - (60 - i) * step, "T": now // step * step - (59 - i) * step - 1, "o": "10",
                 "h": "10.5", "l": "9.8", "c": "10.2", "v": "1", "i": "1d", "s": "AVAX", "n": 1} for i in range(60)]
        return route.fulfill(status=200, content_type="application/json", body=_json.dumps(rows))
    p.route(re.compile(r"^(?!http://127\.0\.0\.1).*"), lambda r: r.abort())
    p.route(re.compile(r"^https://api\.hyperliquid(-testnet)?\.xyz/info$"), info)
    p.goto(srv.url())
    p.click('#oitf [data-tf="1d"]')
    p.wait_for_selector('#oitf [data-tf="1d"].on')
    p.goto(srv.url().replace("/asset/avax/", "/asset/btc/"))
    p.wait_for_selector('#oitf [data-tf="1d"].on', timeout=5000)
    srv.server.shutdown()


def test_a_short_s_market_sell_and_limit_sell_are_red(tmp_path, sdk_types):
    """Vincent's test, 2026-11-08: « ce serait mieux d'avoir du rouge plutôt que du vert […] pour les market sell et limit
    sell »: a Short's order type chosen in red, as its side."""
    from openinterests.app import asset_page
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"direction": "short", "kind": "limit"})
    page = s.desk.asset_page("avax")
    assert '<div class="side sh">' in asset_page.panel(s.desk.asset("AVAX"))
    assert page and re.search(r"\.tb \.side\.sh button\[aria-pressed=true\]\{[^}]*var\(--oi-down\)", asset_page.CSS)


def test_a_data_row_says_its_value_on_the_right_its_detail_before_it(tmp_path, sdk_types):
    """Vincent's test, 2026-11-08: « toutes les métriques en gras sur la droite, alignées à droite […] les petites infos
    en grisé à gauche du prix »."""
    page = scene(tmp_path).desk.asset_page("avax")
    #: Funding, its rate per year before its rate per hour — in Data's detail too (framing 61, §2)
    row = re.search(r'<span class="mn">Funding</span><span class="mv">(.*?)</span></div>', page).group(1)
    assert row.index("<i>") < row.index("<b"), row


def test_leaving_never_touches_a_trade_under_way(tmp_path, sdk_types):
    """The preparation dropped on leaving — never a manual trade under way: its order on the book stays, the desk says
    it did nothing."""
    from openinterests.orders import manual
    from tests.test_asset_page import _confirmed
    s = scene(tmp_path)
    _confirmed(s)
    live = manual.live(s.root, "AVAX", s.desk.service._approval_dir)
    assert live is not None and s.desk.leave("AVAX") == {"ok": False}
    assert manual.live(s.root, "AVAX", s.desk.service._approval_dir) is not None
    assert s.desk.leave(None) == {"ok": False}


def test_a_builders_market_is_traded_here_when_its_dex_lists_it(tmp_path, sdk_types):
    """Scene S-A rehearsal, 2026-11-19 (lot H3): `scpe:SHAU`'s ticket said « Not traded on Testnet » — the listing read
    Hyperliquid's own dex only, where no `dex:COIN` ever is. A builder's market is traded here when ITS dex's listing
    names it; another name on that dex is not; that dex unread is unknown, never « not traded »."""
    s = scene(tmp_path)
    real = s.desk.service._testnet_info
    asked = []

    def info(body):
        if body.get("type") == "metaAndAssetCtxs" and body.get("dex"):
            asked.append(body["dex"])
            if body["dex"] == "gone":
                raise OSError("unread")
            return [{"universe": [{"name": f"{body['dex']}:SHAU"}, {"name": f"{body['dex']}:OLD", "isDelisted": True}]},
                    [{}, {}]]
        return real(body)
    s.desk.service._testnet_info = info
    live = s.desk._traded_here()
    assert "scpe:SHAU" in live and "AVAX" in live
    assert "scpe:NOPE" not in live and "scpe:OLD" not in live
    assert "gone:SHAU" in live                                  # unread: unknown, never « not traded »
    assert asked.count("scpe") == 1                             # one read per dex, kept


def test_a_builders_market_on_a_dex_testnet_does_not_have_is_not_traded_here(tmp_path, sdk_types):
    """Vincent, 2026-11-20 (`io:SNDK`, its page blurred for good): Testnet has no `io` dex — Hyperliquid answers its
    `meta` with a 500, read as « unknown », so the page waited for ever. A dex absent from Testnet's `perpDexs` is not
    traded here; only `perpDexs` itself unread leaves it unknown."""
    s = scene(tmp_path)
    real = s.desk.service._testnet_info
    dexes = [None, {"name": "scpe"}]

    def info(body):
        if body.get("type") == "perpDexs":
            if dexes is None:
                raise OSError("unread")
            return dexes
        if body.get("type") in ("meta", "metaAndAssetCtxs") and body.get("dex"):
            if body["dex"] == "io":
                raise OSError("HTTP Error 500")                 # Testnet's answer for a dex it does not have
            meta = {"universe": [{"name": f"{body['dex']}:SHAU"}]}
            return meta if body["type"] == "meta" else [meta, [{}]]
        return real(body)
    s.desk.service._testnet_info = info
    live = s.desk._traded_here()
    assert "io:SNDK" not in live and "scpe:SHAU" in live
    dexes = None
    assert "io:SNDK" in s.desk._traded_here()                  # Testnet's dexes unread: unknown, never « not traded »


def test_a_builders_market_has_its_dexs_maximum_leverage(tmp_path, sdk_types):
    """Scene S-A rehearsal, 2026-11-19 (lot H3): `scpe:SHAU`'s ticket said « no leverage keeps the liquidation beyond
    the stop » — its maximum leverage read in Hyperliquid's own listing, where it is not, so 0. Read on its dex: 3×."""
    s = scene(tmp_path)
    real = s.desk.service._testnet_info

    def info(body):
        if body.get("type") == "metaAndAssetCtxs" and body.get("dex") == "scpe":
            return [{"universe": [{"name": "scpe:SHAU", "szDecimals": 4, "maxLeverage": 3}]}, [{}]]
        return real(body)
    s.desk.service._testnet_info = info
    assert s.desk._max_leverage("scpe:SHAU") == 3
    assert s.desk._max_leverage("AVAX") == s.desk._max_leverage("AVAX") > 0
