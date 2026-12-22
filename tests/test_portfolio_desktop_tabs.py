"""PORTFOLIO ON A DESKTOP, LOT B OF THE MOCKUPS VALIDATED BY VINCENT ON 2026-11-10 (openinterests-reviews/53, § 1 and
§ 4): Positions and Open orders in tabs; a position's row its value, entry → mark, its P&L and its ROE — the one percent
of the app, Hyperliquid's (Vincent, 2026-11-10) —, its liquidation price as Hyperliquid states it, its Stop · Target; an
order's its value, entry, Stop · Target, risk and state. A phone keeps its one list."""
from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

from openinterests.app import trades, ui
from tests.portfolio_figures import positions
from tests.test_swing_positions import ADDRESS, NOW, long_position

D = Decimal


def post(lev=None, roe=None, liq=None):
    def ask(body):
        if body.get("dex"):
            return {"withdrawable": "0", "assetPositions": []} if body["type"] == "clearinghouseState" else []
        if body["type"] == "clearinghouseState":
            p = {"coin": "COINA", "szi": "10", "entryPx": "100", "positionValue": "1040", "unrealizedPnl": "40",
                 "marginUsed": "100"}
            if lev:
                p["leverage"] = {"type": "isolated", "value": lev}
            if roe is not None:
                p["returnOnEquity"] = roe
            if liq is not None:
                p["liquidationPx"] = liq
            return {"withdrawable": "500", "assetPositions": [{"position": p}]}
        return [{"coin": "COINA", "isTrigger": True, "reduceOnly": True, "triggerPx": "95", "sz": "10",
                 "orderType": "Stop Market"}]
    return ask


def body(tmp_path, **kw):
    b = trades.book(tmp_path, ADDRESS, coins=["COINA"], now_ms=NOW, post=post(**kw))
    return trades.positions_body([long_position("COINA", "100")], marks={"COINA": D("104")}, capture=None, book=b)


def row(page, coin="COINA"):
    return positions(page)[coin]


def test_a_position_its_size_value_entry_mark_p_and_l_roe_liquidation_stop_and_target(tmp_path):
    """COINA long 10 from 100 at 104, 10x isolated: worth $1,040.00, +$40.00, the move +4 % times 10, +40.0 %; its stop would
    give -$50.00. No R: it left Positions with the v9 (Vincent, 2026-11-09)."""
    got = row(body(tmp_path, lev=10, roe="0.4", liq="91.5"))
    assert {k: got[k] for k in ("Value", "Entry", "Mark", "P&L", "Liq. price", "Target")} == {
        "Value": "$1,040.00", "Entry": "$100.00", "Mark": "$104.00", "P&L": "+$40.00 +40.0%", "Liq. price": "$91.500", "Target": ""}
    assert got["Stop"] == "10 COINA −$50.00 $95.000" and got["Size"].startswith("10 ")
    assert got["row"] == "COINA Long 10 10× isolated Momentum Breakout Swing +$40.00 +40.0%" and 'data-lev="10"' in got["attrs"]


def test_without_a_leverage_read_no_percent_never_the_price_s_move(tmp_path):
    got = row(body(tmp_path))
    assert got["P&L"] == "+$40.00" and "%" not in got["row"] and "data-lev" not in got["attrs"]


def test_no_liquidation_price_stated_is_n_a(tmp_path):
    assert row(body(tmp_path, lev=10))["Liq. price"] == "N/A"


def test_positions_and_open_orders_are_tabs_with_their_counts(tmp_path):
    page = body(tmp_path, lev=10)
    assert ('<div class="otabs" role="tablist" data-tabs="ptab"><button type="button" role="tab" data-t="pos" '
            'aria-selected="true">Positions<em>1</em></button><button type="button" role="tab" data-t="ord" '
            'aria-selected="false">Open orders</button></div>') in page
    assert '<div data-ptab="pos" class="on"><div class="pfpt"' in page and '<div class="pfnone">No open orders</div>' in page


def test_the_tab_chosen_stays_through_the_refresh_in_place():
    js = ui.LIVE_JS if hasattr(ui, "LIVE_JS") else ui.assets()["oi.js"]
    assert "pg.innerHTML=served;steps();tabs();" in js and 'sessionStorage.setItem("oi."+b.parentNode.dataset.tabs' in js


def test_the_live_percent_is_the_move_times_the_leverage():
    js = ui.assets()["oi.js"]
    assert 'lv=+b.dataset.lev;if(lv)b.querySelectorAll("[data-pct]").forEach(function(g){var c=(+v/b.dataset.entry-1)*100*(b.dataset.size<0?-1:1)*lv;' in js
