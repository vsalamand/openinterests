"""PORTFOLIO ON A DESKTOP, LOT B OF THE MOCKUPS VALIDATED BY VINCENT ON 2026-11-10 (openinterests-reviews/53, § 1 and
§ 4): Positions and Open orders in tabs; a position's row its value, entry → mark, its P&L and its ROE — the one percent
of the app, Hyperliquid's (Vincent, 2026-11-10) —, its liquidation price as Hyperliquid states it, its Stop · Target; an
order's its value, entry, Stop · Target, risk and state. A phone keeps its one list."""
from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

from openinterests.research.momentum_breakout import trades, ui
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


def cols(page, coin="COINA"):
    row = re.search(rf'data-coin="{coin}" data-kind="held"[^>]*>(.*?)</a>', page, re.S).group(1)
    return [re.sub(r"<[^>]+>", " ", c).split() for c in re.findall(r'<span class="col"[^>]*>(.*?)</span>(?=<span class="col"|<div class="end")', row, re.S)]


def test_a_position_its_value_entry_to_mark_p_and_l_roe_liquidation_stop_and_target(tmp_path):
    page = body(tmp_path, lev=10, roe="0.4", liq="91.5")
    #: COINA long 10 from 100 at 104, 10× isolated: worth $1,040.00, +$40.00, the move +4 % times 10, +40.0 %; no R —
    #: it left Positions with the v9 (Vincent, 2026-11-09)
    assert cols(page) == [["$1,040.00"], ["$100.00", "→", "$104.00"], ["+$40.00", "+40.0%"], ["$91.500"],
                          ["$95.000", "·", "—"]]
    #: its size and leverage under its name on a desktop, the live ROE's leverage on its row
    assert "10 COINA · 10× isolated" in page and 'data-lev="10"' in page


def test_without_a_leverage_read_no_percent_never_the_price_s_move(tmp_path):
    page = body(tmp_path)
    assert cols(page)[2][0] == "+$40.00" and "%" not in " ".join(cols(page)[2]) and "data-lev" not in page


def test_no_liquidation_price_stated_is_a_dash(tmp_path):
    assert cols(body(tmp_path, lev=10))[3] == ["—"]


def test_positions_and_open_orders_are_a_desktop_s_tabs_with_their_counts(tmp_path):
    page = body(tmp_path, lev=10)
    assert ('<div class="otabs" role="tablist" data-tabs="ptab"><button type="button" role="tab" data-t="pos" '
            'aria-selected="true">Positions<em>1</em></button><button type="button" role="tab" data-t="ord" '
            'aria-selected="false">Open orders</button></div>') in page
    assert '<div data-ptab="pos" class="on">' in page and '<div data-ptab="ord"><div class="empty dt">No open order</div>' in page


def test_the_tab_chosen_stays_through_the_refresh_in_place():
    js = ui.LIVE_JS if hasattr(ui, "LIVE_JS") else ui.assets()["oi.js"]
    assert "pg.innerHTML=served;steps();tabs();" in js and 'sessionStorage.setItem("oi."+b.parentNode.dataset.tabs' in js


def test_the_live_percent_is_the_move_times_the_leverage():
    js = ui.assets()["oi.js"]
    assert 'lv=+b.dataset.lev;if(g&&lv){var c=(+v/b.dataset.entry-1)*100*(b.dataset.size<0?-1:1)*lv;' in js


def test_a_desktop_shows_one_tab_a_phone_every_section():
    css = ui.assets()["oi.css"]
    assert ".otabs{display:none;" in css and ".posx>[data-ptab]:not(.on){display:none}" in css
