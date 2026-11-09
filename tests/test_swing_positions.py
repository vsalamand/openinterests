"""WHAT I RISK · PORTFOLIO › POSITIONS (swing trader experience mandate §1, §7.1; Portfolio mandate §1.3, lot A):
« at the stops » equals the signed sum side × quantity × (stop − entry) over the positions whose stop RESTS on
Hyperliquid — read, never the plan's —; a position without one is counted apart and named; each row its size · value,
price and P&L in $; on a desktop Size · Entry · Price · Stop · Target · To the stop · P&L, « To the stop » from the price
now. The positions Hyperliquid holds without a trade of the app: « Opened outside the app », their protection read."""
from __future__ import annotations

import copy
import json
from decimal import Decimal

import pytest

from openinterests.research.momentum_breakout import trades, ui
from tests.test_momentum_markets_sides import short_position
from tests.test_momentum_trades import AAVE

D = Decimal
ADDRESS = "0xabc"
NOW = 1_792_320_000_000                                      # 2026-10-18 10:40 UTC


def long_position(coin, entry, size="10"):
    f = copy.deepcopy(AAVE)
    f["instrument"] = coin
    f["execution"] = dict(f["execution"], state="declared",
                          declared={"entry_price": entry, "size": size, "at": "2026-10-09T12:05:00.000Z"})
    f["approval"] = dict(f.get("approval") or {}, number=int(sum(map(ord, coin))))
    return f


def hyperliquid(main=None, xyz=None):
    """Testnet's two reads per DEX: `clearinghouseState` and `frontendOpenOrders`; a DEX given None fails."""
    def post(body):
        d = (main if not body.get("dex") else xyz)
        if d is None:
            raise OSError("Testnet unreachable")
        if body["type"] == "clearinghouseState":
            return {"withdrawable": d["usable"], "assetPositions": [
                {"position": {"coin": c, "szi": sz, "entryPx": px}} for c, (sz, px) in d["positions"].items()]}
        if d.get("orders_down"):
            raise OSError("frontendOpenOrders unreachable")
        return [{"coin": c, "isTrigger": True, "reduceOnly": True, "triggerPx": px, "sz": sz, "orderType": "Stop Market"}
                for c, (px, sz) in d["stops"].items()]
    return post


MAIN = {"usable": "54.04",
        "positions": {"COINA": ("10", "100"), "AVAX": ("-389", "3.4431"), "COINC": ("4", "20")},
        "stops": {"COINA": ("95", "10"), "AVAX": ("3.60", "389")}}


def scene(tmp_path, *, xyz=None, kept=None):
    if kept is not None:
        (tmp_path / trades.MARGIN_FILE).write_text(json.dumps(kept))
    b = trades.book(tmp_path, ADDRESS, coins=["COINA", "AVAX", "COINC"], now_ms=NOW, post=hyperliquid(MAIN, xyz))
    held = [long_position("COINA", "100"), short_position(), long_position("COINC", "20", "4")]
    return b, trades.positions_body(held, marks={"COINA": D("104"), "AVAX": D("3.40"), "COINC": D("21")},
                                    capture=None, book=b)


def test_at_the_stops_is_the_signed_sum_of_the_resting_stops_one_without_counted_apart(tmp_path):
    b, body = scene(tmp_path, xyz={"usable": "12", "positions": {}, "stops": {}})
    #: COINA long 10 from 100, stop 95: −50 · AVAX short 389 from 3.4431, stop 3.60: −389 × 0.1569 = −61.0341
    assert trades.at_the_stop(b["positions"]["COINA"], D("95")) == D("-50")
    assert trades.at_the_stop(b["positions"]["AVAX"], D("3.60")) == D("-61.0341")
    assert ('<div class="plh"><span>3 positions · <em class="amb">1 without a stop</em></span>'
            '<span class="neg">at the stops −$111.03</span></div>') in body
    #: no card on top any more (§1.3): Usable lives in the settings
    assert "acct" not in body and "Usable" not in body and "Long and Short" not in body


def test_each_row_says_size_value_price_and_p_and_l_in_dollars(tmp_path):
    _b, body = scene(tmp_path, xyz={"usable": "12", "positions": {}, "stops": {}})
    phone = [m for m in body.split('<a class="row"')[1:]]
    #: COINA long 10 from 100 at 104: +$40.00 · AVAX short 389 from 3.4431 at 3.40: +$16.77
    assert '<div class="sub">10 COINA · $1,040</div>' in phone[0]
    assert '<div class="px" data-px>$104.00</div><div class="fig pos" data-pnl data-tone>+$40.00</div>' in phone[0]
    assert '<div class="sub">389 AVAX · $1,323</div>' in phone[1] and "+$16.77" in phone[1]
    #: COINC without a stop: said on its line, in amber
    assert '<div class="sub">4 COINC · $84 · <em class="amb">No stop</em></div>' in phone[2]
    assert "%" not in "".join(phone)


def test_a_stop_above_a_long_s_entry_protects_a_gain(tmp_path):
    pos = {"size": D("10"), "entry": D("100")}
    assert trades.at_the_stop(pos, D("115")) == D("150") and trades.to_the_stop(pos, D("115"), D("120")) == D("-50")


def test_an_unread_main_dex_says_its_positions_not_read_never_a_sum(tmp_path):
    held = [long_position("COINA", "100")]
    b = trades.book(tmp_path, ADDRESS, coins=["COINA"], now_ms=NOW, post=hyperliquid(None, None))
    body = trades.positions_body(held, marks={"COINA": D("104")}, capture=None, book=b)
    assert '<span>1 position · <em class="amb">1 not read</em></span><span class="amb">at the stops —</span>' in body
    assert '<em class="amb">Stop unknown</em>' in body and "$0.00" not in body


def test_the_desktop_reads_size_entry_price_stop_target_to_the_stop_and_p_and_l(tmp_path):
    _b, body = scene(tmp_path, xyz={"usable": "12", "positions": {}, "stops": {}})
    assert ('<span class="col">Size</span><span class="col">Entry</span><span class="col">Price</span><span class="col">'
            'Stop</span><span class="col">Target</span><span class="col">To the stop</span><span class="col">P&amp;L</span>'
            ) in body
    #: COINA: To the stop 10 × (95 − 104) = −$90.00, from the price now; AVAX −389 × (3.60 − 3.40) = −$77.80
    assert ('<span class="col">10 COINA<small>$1,040</small></span><span class="col">$100.00</span><span class="col" '
            'data-px>$104.00</span><span class="col">$95.000</span>') in body
    assert '<b class="neg" data-tostop data-tone>−$90.00</b>' in body and '>−$77.80</b>' in body
    #: in R of the initial risk, live: the stop the row carries
    assert 'data-stop="95"' in body and "<span data-tsr>" in body and "<span data-r>" in body


def test_without_a_book_positions_reads_the_records(tmp_path):
    held = [long_position("COINA", "100")]
    body = trades.positions_body(held, marks={"COINA": D("104")}, capture=None)
    assert '<div class="plh"><span>1 position</span></div>' in body and "at the stops" not in body
    assert '<div class="sub">10 COINA · $1,040</div>' in body and "+$40.00" in body


def test_no_position_says_so_never_an_empty_list():
    body = trades.positions_body([], marks={}, capture=None)
    assert '<div class="empty">No position</div>' in body and 'class="lh d"' not in body      # no column over nothing


def test_the_desktop_s_column_names_follow_the_positions_line(tmp_path):
    _b, body = scene(tmp_path, xyz={"usable": "12", "positions": {}, "stops": {}})
    assert body.index('<div class="plh"><span>3 positions') < body.index('class="lh d"') < body.index('<a class="row"')


def test_the_minute_s_render_reads_the_book():
    """The production render passes the read (`scripts/machine/paper.py`); without it, no read (the tests)."""
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "scripts" / "machine" / "paper.py").read_text()
    assert "read_book=mb_trades.read_book" in text


def test_a_last_read_of_another_day_says_its_day():
    assert trades._when(NOW, NOW + 3_600_000) == ui.paris(NOW)
    assert trades._when(NOW, NOW + 2 * 86_400_000).startswith(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"))


# -- opened outside the app (§1.3, decision 3 of §0ter) -------------------------------------------------------------

OUTSIDE = {"usable": "12", "positions": {"xyz:GOLD": ("2", "4000"), "xyz:SILVER": ("-10", "50"),
                                         "xyz:OIL": ("5", "70"), "xyz:CORN": ("3", "4")},
           "stops": {"xyz:GOLD": ("3900", "2"), "xyz:SILVER": ("52", "4")}}


def _outside(body):
    return body.split('<div class="plh"><span>Opened outside the app</span></div>')[1]


@pytest.mark.parametrize("coin, state", [("GOLD", "Protected"), ("SILVER", '<em class="amb">Partly protected</em>'),
                                         ("OIL", '<em class="amb">No stop</em>')])
def test_a_position_outside_the_app_says_its_protection_read(tmp_path, coin, state):
    _b, body = scene(tmp_path, xyz=OUTSIDE)
    row = next(r for r in _outside(body).split('<a class="row"')[1:] if f'data-coin="xyz:{coin}"' in r)
    assert f" · {state}</div>" in row and f'href="/asset/xyz-{coin.lower()}/"' in row
    #: no R, no gesture: its P&L in $ alone, no risk carried
    assert "data-risk" not in row and "data-r>" not in row and "<button" not in row


def test_its_stops_unread_say_stop_unknown_never_no_stop(tmp_path):
    _b, body = scene(tmp_path, xyz=dict(OUTSIDE, orders_down=True))
    rows = _outside(body)
    assert rows.count('<em class="amb">Stop unknown</em></div>') == 4 and "Protected" not in rows


def test_outside_the_app_only_the_positions_no_trade_of_the_app_holds(tmp_path):
    _b, body = scene(tmp_path, xyz=OUTSIDE)
    rows = _outside(body)
    assert "COINA" not in rows and "AVAX" not in rows and rows.count('<a class="row"') == 4
    #: a short's side, its size unsigned; its P&L from the price when Hyperliquid's own is not given, live after
    assert '<span class="pill side short">Short</span>' in rows and "10 SILVER · $500" in rows


def test_only_outside_positions_no_empty_line(tmp_path):
    b = trades.book(tmp_path, ADDRESS, coins=[], now_ms=NOW, post=hyperliquid(
        {"usable": "1", "positions": {"ETH": ("1", "3000")}, "stops": {}}, {"usable": "0", "positions": {}, "stops": {}}))
    body = trades.positions_body([], marks={}, capture=None, book=b)
    assert "No position" not in body and "Opened outside the app" in body and "positions" not in body


def test_a_dex_not_read_says_its_outside_positions_unknown_never_none(tmp_path):
    _b, body = scene(tmp_path, xyz=None)                       # xyz's positions unreadable
    assert '<div class="plh"><span>Opened outside the app</span><em class="amb">Not read</em></div>' in body
    _b, body = scene(tmp_path, xyz={"usable": "12", "positions": {}, "stops": {}})
    assert "Opened outside the app" not in body                # all read, nothing outside: no group
