"""ONE ADDRESS PER OBJECT, AND THE POSITION FIRST (Vincent, 2026-10-06, SUI #17).

« Il faut revoir les URL et les slugs » — a market, a trade (the same address
from the plan to decide to the trade closed) and each order (the same address
open or filled); every former address leads to the new one, Telegram's older
links included. A trade running shows the position first, as Hyperliquid states
it — its leverage as set there, never the exposure on the account —, its
entry, stop and Target drawn and named on the chart, and the market's figures
one at a time.
"""
from __future__ import annotations

import json
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.machine.l4 import registry
from openinterests.research.momentum_breakout import market, pages, ui

DATA = Path(__file__).parent / "fixtures" / "momentum" / "web" / "data"
SUI = json.loads((DATA / "mbs-SUI-2026100508-2026100516.json").read_text())
HL = market.parse_account(json.loads((DATA / "clearinghouse-SUI.json").read_text()))
JOURNAL = json.loads((DATA / "journal-SUI.json").read_text())


def test_each_object_has_its_readable_address():
    assert ui.market_href("SUI") == "/market/sui"
    assert ui.trade_href("SUI", 17) == "/trade/17"
    assert ui.order_href("SUI", 17, 61800000001) == "/trade/17/orders/61800000001"
    assert ui.market_href("xyz:BRENTOIL") == "/market/xyz-brentoil"
    assert ui.file_of(ui.trade_href("SUI", 17)) == "trade/17/index.html"
    assert ui.page_href(SUI) == "/trade/17"


def test_every_page_resolves_its_links_from_the_root():
    page = ui.shell("x", "Screener", "<p>x</p>")
    assert '<base href="/">' in page and page.index("<base") < page.index("oi.css")


def test_a_former_address_leads_to_the_new_one():
    page = ui.redirect("/trade/17")
    assert 'http-equiv="refresh" content="0; url=/trade/17"' in page
    assert 'location.replace("/trade/17")' in page


def test_a_number_proposed_again_leads_to_its_plan_s_trade_now(tmp_path):
    """Card #5 rejected, its plan proposed again as #9: /trade/5 leads to /trade/9."""
    w = registry.Writer(tmp_path / "intentions.jsonl")
    for n in (5, 9):
        w.append({"event": "proposée", "strategy_id": "paper:momentum-breakout-swing",
                  "intention_id": f"paper-momentum-breakout-swing-{n}-20261006T0719Z",
                  "objective": f"x · plan {SUI['plan_id']}", "coin": "SUI"})
    w.close()
    numbers = pages.card_numbers(tmp_path)
    assert numbers == {5: SUI["plan_id"], 9: SUI["plan_id"]}
    f = dict(SUI, approval=dict(SUI["approval"], number=9))
    files = market.pages([f], root=None, capture=None, marks={}, scan=None, now_ms=1791277025012,
                         numbers=numbers)
    assert 'url=/trade/9"' in files["trade/5/index.html"]


def test_the_position_is_first_as_hyperliquid_states_it():
    orders = market.orders_of(JOURNAL, SUI, entry_avg="1.1987")
    page = market.running_view(SUI, candles=[], capture=None, marks={"SUI": D("1.2065")}, account=D("99.07"),
                               now_ms=1791277025012, orders=orders, history=[], hl=HL["positions"]["SUI"])
    #: THE CHART FIRST, then the trade block — its Close inside, no strategy label (2026-10-06)
    assert page.index('class="tchart"') < page.index('class="held') and 'class="fchip' not in page
    block = page[page.index('class="held'):]
    block = block[:block.index('class="bact"')]
    top = block[:block.index('class="hrs"')]
    assert "Long · 10× cross" in top and "+$1.28" in top and "+0.3R" in top
    for k, v in (("Size", "164.2 SUI · $198"), ("Entry → Mark", "$1.1987 → <span data-px>$1.2065</span>"),
                 ("TP", "$1.2923 · +$5.12 · +1.0 % <span class=\"ok\">✓</span>"), ("SL", "$1.1763 · −$3.68 · −0.7 % <span class=\"ok\">✓</span>"),
                 ("Liq. · Margin", "$0.70411 · $19.81 cross")):
        assert f"<span>{k}</span><b>{v}</b>" in block, k
    assert "<span>Funding</span>" in block and 'class="more"' not in block and "Details" not in block
    assert "2.0×" not in page and "leverage on the Testnet account" not in page
    assert "Sells the whole position" not in page                          # said at Confirm close only


def test_the_chart_draws_the_position_from_what_rests_on_testnet():
    orders = market.orders_of(JOURNAL, SUI, entry_avg="1.1987")
    from openinterests.research.momentum_breakout import web
    lines = market.held_lines(web.position(SUI, D("1.2065")), orders, SUI)
    assert [(l["title"], l["price"]) for l in lines] == [("Entry", 1.1987), ("Stop", 1.1763),
                                                          ("Target", 1.2923)]


def test_the_market_is_one_strip_under_its_name_and_the_orders_one_link():
    """« Le bloc Orders n'apporte rien » — and the market's figures, « pas au niveau ou mal
    placé » in a block, are one strip under the market's name (2026-10-06)."""
    capture = json.loads((DATA / "capture-SUI.json").read_text())
    orders = market.orders_of(JOURNAL, SUI, entry_avg="1.1987")
    page = market.running_view(SUI, candles=[{"t": 1791264000000, "o": "1.19", "h": "1.21", "l": "1.18",
                                              "c": "1.2"}], capture=capture, marks={"SUI": D("1.2065")},
                               account=None, now_ms=1791277025012, orders=orders, history=[],
                               hl=HL["positions"]["SUI"])
    assert page.index('class="hrow"') < page.index('class="mstrip"') < page.index('id="oichart"')
    assert 'class="mkt"' not in page and "data-funding" in page
    assert 'class="olink"' not in page and 'class="ord"' not in page        # no orders here
    #: A TESTNET TRADE'S CHART reads Testnet's candles, as its price and position
    assert '"net":"test"' in page


def test_hyperliquid_s_own_leverage_before_the_order_never_the_exposure():
    f = json.loads((DATA.parent.parent / "web" / "data" / "mbs-AAVE-2026100308-2026100316.json").read_text())
    f["execution"] = dict(f["execution"], state="not entered", declared=None)
    f["decision"] = dict(f["decision"], choice="pending")
    page = market.plan_view(f, candles=[], capture=None, marks={"AAVE": D("182.23")}, account=D("99.07"),
                            now_ms=1791086460000, lev={"value": 10, "cross": True})
    assert '<span class="tag">Long · 10× cross</span>' in page
    bare = market.plan_view(f, candles=[], capture=None, marks={"AAVE": D("182.23")}, account=D("99.07"),
                            now_ms=1791086460000)
    assert '<span class="tag">Long</span>' in bare


def test_the_chart_names_the_important_levels_above_the_target_only():
    keys = chart_keys = __import__("openinterests.research.momentum_breakout.chart", fromlist=["x"]).key_levels(SUI, 1.1987)
    target = float(SUI["target"]["price"])
    assert keys and all(k["price"] > target for k in keys)
    assert {k["title"] for k in keys} <= {"Month high", "Swing high", "ATH", "1.0× ext.", "1.618× ext."}
    prices = [k["price"] for k in keys]
    assert all(abs(b / a - 1) >= 0.004 for a, b in zip(prices, prices[1:]))


def test_the_criteria_are_never_folded_frozen_at_detection_beside_now_dated():
    capture = json.loads((DATA / "capture-SUI.json").read_text())
    now = market.criteria_now(SUI, capture=capture, scan=None)
    assert set(now) == {"24 h volume", "24 h change", "funding"}           # what the capture reads
    card = market.criteria(SUI, now=now)
    assert "<details" not in card and "Detection" in card and "Now" in card
    assert "detected Tue 6 Oct 06:00" in card
    assert card.count('<span class="val now">—</span>') == 7                 # not read: « — »
    assert "$36.0M" in card and "$31.8M" in card                            # frozen · now


def test_every_pressable_answers_the_mouse_and_the_keyboard():
    from openinterests.research.momentum_breakout import ui
    css = market.CSS
    assert "@media(hover:hover)" in css and "a.row:hover" in css and ":focus-visible" in css


def test_the_chart_never_frames_before_its_first_candle_and_reads_more_when_short():
    from openinterests.research.momentum_breakout import chart
    assert "Math.max(0, n - shown)" in chart.DRAW_JS
    assert "p.bars.length < %d" % (chart.FRAMES[14400] + 10) in chart.SWITCH_JS


def test_the_leverage_is_read_from_hyperliquid_s_active_asset_data(monkeypatch):
    import io
    asked = []

    class Reply(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(req, timeout):
        asked.append(json.loads(req.data))
        return Reply(json.dumps({"leverage": {"type": "cross", "value": 10}}).encode())
    monkeypatch.setattr(market.urllib.request, "urlopen", urlopen)
    assert market.asset_leverage("0xabc", "SUI") == {"value": 10, "cross": True}
    assert asked == [{"type": "activeAssetData", "user": "0xabc", "coin": "SUI"}]
    assert market.asset_leverage(None, "SUI") is None and len(asked) == 1     # no account, no read


def test_levels_within_2_percent_are_one_line_the_more_important_kept():
    """DOGE #15, 2026-10-07: six levels above the Target, four within 3 %, crowded the
    chart. Two levels closer than 2 % are one line — the more important kept (all-time
    high, month high, extensions, then swing highs; the nearest the Target first) —,
    and none within 1 % of the Target, whose label it would cover."""
    from openinterests.research.momentum_breakout import chart
    f = {"target": {"price": "100"}, "initial_stop": "90",
         "levels": {"observed": [{"kind": "weekly swing high", "price": "105"},
                                 {"kind": "previous month high", "price": "105.3"},
                                 {"kind": "Hyperliquid all-time high", "price": "100.6"},
                                 {"kind": "weekly swing high", "price": "101.5"},
                                 {"kind": "weekly swing high", "price": "102.8"},
                                 {"kind": "weekly swing high", "price": "95"}],
                    "projected": {"x1": "130", "x1618": "112"}}}
    assert chart.key_levels(f, 98.0) == [{"price": 101.5, "title": "Swing high"},
                                         {"price": 105.3, "title": "Month high"},
                                         {"price": 112.0, "title": "1.618× ext."}]


def test_doge_s_six_levels_are_two():
    from openinterests.research.momentum_breakout import chart
    f = {"target": {"price": "0.098194"}, "initial_stop": "0.093789",
         "levels": {"observed": [{"kind": "weekly swing high", "price": p} for p in
                                 ("0.09985", "0.10106", "0.1044", "0.10486", "0.10744")]
                    + [{"kind": "previous month high", "price": "0.10597"}], "projected": {}}}
    assert [(k["title"], k["price"]) for k in chart.key_levels(f, 0.095)] == [
        ("Swing high", 0.09985), ("Month high", 0.10597)]


def test_no_strategy_in_an_address_and_every_former_one_leads_to_the_new():
    """Vincent, 2026-10-12: Ttttt's ALGO trade was under /momentum-breakout/. A market is /market/<coin>, a trade
    /trade/<n>; Telegram's older links lead there (the dashboard's server, before any file left at the old path)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("srv", Path(__file__).parents[1] / "scripts/machine/dashboard_server.py")
    srv = importlib.util.module_from_spec(spec); spec.loader.exec_module(srv)
    assert srv.former_address("/momentum-breakout/algo/trade/60") == "/trade/60"
    assert srv.former_address("/momentum-breakout/algo/trade/60/") == "/trade/60"
    assert srv.former_address("/momentum-breakout/sui/trade/17/orders/618") == "/trade/17/orders/618"
    assert srv.former_address("/momentum-breakout/xyz-brentoil") == "/market/xyz-brentoil"
    assert srv.former_address("/momentum-breakout/sui/?x=1") == "/market/sui"
    assert srv.former_address("/trade/60") is None and srv.former_address("/market/sui") is None
    assert srv.former_address("/momentum-breakout-swing/x") is None


def test_a_plan_s_and_a_trade_s_page_name_their_strategy_under_the_market():
    files = market.pages([SUI], root=None, capture=None, marks={}, scan=None, now_ms=1791277025012)
    page = files[ui.file_of(ui.page_href(SUI))]
    assert '<div class="sub">Momentum Breakout Swing · Hyperliquid perp</div>' in page
    assert '<div class="sub">Hyperliquid perp</div>' in market.head("ETH", None, back="index.html")
