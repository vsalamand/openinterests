"""THE MARKET VIEW OF THE FROZEN UX (Vincent, 2026-10-05; reviews 09-screener-home,
boards 07, 08, 09, 10, 12, 13, 14): a plan to decide, a trade running, or the standard
view of a market — its bases written, its worst case at the buy limit, its orders from
the executor's journal, its order history."""
from __future__ import annotations

import copy
import json
from decimal import Decimal as D
from pathlib import Path

from openinterests.research.momentum_breakout import chart, market, ui
from openinterests.research.momentum_breakout.record import ms

DATA = Path(__file__).parent / "fixtures" / "momentum" / "web" / "data"
AAVE = json.loads((DATA / "mbs-AAVE-2026100308-2026100316.json").read_text())
SCAN = json.loads((DATA / "scan-h4-2026-10-04T08.json").read_text())
SUN_0601 = ms("2026-10-04T04:01:00.000Z")
SUN_1000 = ms("2026-10-04T08:00:00.000Z")
CAPTURE = {"t_ms": SUN_1000, "ctx": {"AAVE": ["476447.7", "182.3", "182.35", "0.0000010624", "10488289.26"],
                                     "BTC": ["37787.77", "86130.0", "86154", "0.0000125", "2055427596.4"]},
           "prev_day": {"AAVE": "179.52"}}
#: The executor's journal of AAVE #3 as written on the VPS (2026-10-04), the key fields.
JOURNAL = [
    {"boundary": 3, "cloid": "0xca", "coin": "AAVE", "event": "target", "intent": "open", "qty": 0.5, "t": 1791093877},
    {"cloid": "0xca", "coin": "AAVE", "event": "ack", "oid": 61797978783, "t": 1791093878},
    {"cloid": "0xca", "coin": "AAVE", "event": "fill", "qty": 0.5, "t": 1791093878, "total": 0.5},
    {"cloid": "0xca", "coin": "AAVE", "event": "reconciled", "t": 1791093880},
    {"boundary": 3001, "cloid": "0xda", "coin": "AAVE", "event": "target", "intent": "protect", "qty": 0.5,
     "t": 1791093880},
    {"cloid": "0xda", "coin": "AAVE", "event": "ack", "oid": 61797981097, "t": 1791093881},
    {"cloid": "0xda", "coin": "AAVE", "event": "stop", "t": 1791093881, "trigger_px": 177.91},
    {"boundary": 3500, "cloid": "0x72", "coin": "AAVE", "event": "target", "intent": "take_profit", "qty": 0.16,
     "t": 1791093881},
    {"cloid": "0x72", "coin": "AAVE", "event": "ack", "oid": 61797982549, "t": 1791093882},
]
EXIT = [{"cloid": "0x72", "coin": "AAVE", "event": "reconciled", "t": 1791148826},
        {"cloid": "0xda", "coin": "AAVE", "event": "fill", "qty": 0.5, "t": 1791148826, "total": 0.5}]


def before_the_trade():
    f = copy.deepcopy(AAVE)
    f["decision"] = dict(f["decision"], choice="pending", at=None)
    f["execution"] = dict(f["execution"], state="not entered", declared=None)
    return f


def test_a_plan_to_decide_is_the_trade_block_with_approve_inside():
    """ONE TEMPLATE BEFORE AND AFTER THE ORDER (Vincent, 2026-10-06): the side, the entry,
    the size, the TP on the third sold there and the SL — both on the reference capital —,
    a short validity, Approve inside the block; no worst-case row, no countdown, no Reject."""
    page = market.plan_view(before_the_trade(), candles=[], capture=CAPTURE, marks={"AAVE": D("182.23")},
                            account=D("99.92"), now_ms=SUN_0601, history=[])
    block = page[page.index('class="held plan'):page.index("Why this plan")]
    assert '<span class="tag">Long</span>' in block and "valid until Tue 06:00" in block
    for k, v in (("Entry", "$182.23"), ("Size", "1.15 AAVE · $210"),
                 ("TP", "$207.77 · +$29.37 · +5.9 %"), ("SL", "$177.91 · −$4.97 · −1.0 %")):
        assert f"<span>{k}</span><b>{v}</b>" in block, k
    assert 'class="bact"' in block and 'id="oidecide"' in block
    assert "At the buy limit" not in page and " left</div>" not in page and "Order history" not in page
    assert "Risk and reward in %" not in page and "×" not in block.split("</span>")[0]
    assert "⅓" not in block and "<small>" not in block and 'class="fchip' not in page    # no sub-line, no strategy label


def test_without_the_account_s_value_no_leverage_is_shown():
    page = market.plan_view(before_the_trade(), candles=[], capture=CAPTURE, marks={"AAVE": D("182.23")},
                            account=None, now_ms=SUN_0601, history=[])
    assert '<span class="tag">Long</span>' in page and "leverage on" not in page


def test_a_plan_testnet_cannot_execute_is_grey_and_decided_by_the_desk_only():
    f = before_the_trade()
    page = market.plan_view(f, candles=[], capture=CAPTURE, marks={}, account=D("99.92"),
                            now_ms=SUN_0601, history=[])
    assert '<div class="held plan off">' in page and 'id="oidecide"' in page


def test_a_trade_running_shows_its_state_its_orders_and_reads_only_its_strategy():
    orders = market.orders_of(JOURNAL, AAVE, entry_avg="181.57")
    assert [(o["title"], o["status"]) for o in orders] == [
        ("Buy 0.5", "Filled $181.57"), ("Stop · sell 0.5", "Open"), ("Take profit · sell 0.16", "Open")]
    assert orders[1]["kind"] == "Stop market · trigger $177.91" and orders[2]["kind"] == "Limit · $207.77"
    page = market.running_view(AAVE, candles=[], capture=CAPTURE, marks={"AAVE": D("182.565")},
                               account=D("99.92"), now_ms=SUN_1000, orders=orders, history=[])
    #: THE POSITION FIRST, merged (2026-10-06): no « Position open » block apart, no exposure
    #: called leverage; Hyperliquid unread here, so its own figures say « — »
    assert page.index('class="held') < page.index('id="oichart"') if 'id="oichart"' in page else True
    assert "since" not in page and "+$0.50" in page and "+0.3R" in page
    assert "0.9×" not in page and '<span>Liq. · Margin</span><b>—</b>' in page and '<span class="tag">Long</span>' in page
    #: NO ORDERS ON THE TRADE'S PAGE (2026-10-06: « supprimer ça ne sert à rien »); Close
    #: position at the bottom of the trade block, not held at the bottom of the screen
    assert 'class="fchip' not in page and 'class="olink"' not in page and 'class="ord"' not in page
    block = page[page.index('data-kind="held"'):page.index("Why this plan")]
    assert 'class="bact"' in block and 'id="oidecide"' in block and 'class="dock"' not in page


def test_at_the_exit_the_stop_fills_and_the_target_sale_is_cancelled():
    orders = market.orders_of(JOURNAL + EXIT, AAVE, entry_avg="181.57")
    assert [o["status"] for o in orders] == ["Filled $181.57", "Filled", "Cancelled"]


def test_the_market_bar_reads_the_capture():
    bar = market.stats("AAVE", CAPTURE, now_ms=SUN_1000 + 30 * 60_000)
    assert "182.35" in bar and "+1.55 %" in bar and "$10.5M" in bar and "$86.9M" in bar
    assert "0.0001 %" in bar and "00:30:00" in bar
    assert market.stats("ETH", CAPTURE, now_ms=SUN_1000) == ""


def test_a_market_without_a_plan_says_what_the_last_scan_said():
    scan = dict(SCAN, without_structure=["BTC"])
    page = market.standard_view("BTC", candles=[], capture=CAPTURE, scan=scan, now_ms=SUN_1000, history=[])
    assert "No plan now" in page and "Daily criteria met at the 10:00 scan · no 4h structure yet." in page
    assert '"entry":null' in page and 'src="lwc.js"' in page


def test_a_plan_not_taken_shows_its_reference_outcome_marked_incomplete():
    f = before_the_trade()
    f.update(status="closed", size_ref="1.47", initial_stop="102.03", instrument="xyz:BRENTOIL")
    f["entry_window"] = dict(f["entry_window"], triggered_price="102.34")
    f["result"] = {"state": "incomplete", "exit": {"price": "102.26", "at": "2026-10-05T00:00:07.727Z"}}
    pnl, r, incomplete = market.reference_outcome(f)
    assert (round(pnl, 2), r, incomplete) == (D("-0.12"), D("-0.3"), True)
    rows = market.history_rows([f], "xyz:BRENTOIL", summary={}, closes={}, now_ms=SUN_1000)
    assert rows[0]["title"].endswith("· Not taken") and rows[0]["result"] == "−$0.12"
    assert rows[0]["r"] == "−0.3R · incomplete" and "href" not in rows[0]


def test_a_closed_trade_is_in_its_market_s_history_and_opens_its_page():
    summary = {AAVE["approval"]["intention_id"]: {"closed": {"outcome": "stop", "pnl_usd": "-1.96",
                                                             "r": "-1.07"}}}
    closes = {AAVE["approval"]["intention_id"]: 1791148828004}
    rows = market.history_rows([AAVE], "AAVE", summary=summary, closes=closes, now_ms=SUN_1000)
    assert rows[0]["title"] == "#3 · Close long" and rows[0]["when"] == "Sun 4 Oct 23:20"
    assert rows[0]["result"] == "−$1.96" and rows[0]["r"] == "−1.1R"
    assert rows[0]["href"] == "/momentum-breakout/aave/trade/3"


def test_every_plan_and_every_market_has_its_page_and_the_library_is_served_once(tmp_path):
    ended = before_the_trade()
    ended.update(plan_id="mbs-AAVE-old", status="closed")
    files = market.pages([before_the_trade(), ended], root=None, capture=CAPTURE, marks={"AAVE": D("182.23")},
                         scan=SCAN, now_ms=SUN_0601, account=D("99.92"))
    assert "TradingView Lightweight Charts" in files[chart.LIBRARY_FILE]
    assert {"momentum-breakout/aave/index.html", "momentum-breakout/btc/index.html"} <= set(files)
    assert files["momentum-breakout/aave/index.html"] == files["momentum-breakout/aave/trade/3/index.html"]
    #: THE FORMER ADDRESSES lead to the new ones
    assert 'url=/momentum-breakout/aave/trade/3"' in files[f"plan-{AAVE['plan_id']}.html"]
    assert 'url=/momentum-breakout/btc"' in files["market-BTC.html"]
    assert 'id="oidecide"' in files["momentum-breakout/aave/index.html"]  # the plan to decide is AAVE's view now
    assert all("TradingView Lightweight Charts" not in page for name, page in files.items() if name.endswith(".html"))


def test_the_search_opens_each_market_s_page():
    body = ui.search_body([], capture=CAPTURE)
    assert 'href="/momentum-breakout/btc"' in body and 'href="/momentum-breakout/aave"' in body
