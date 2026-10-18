"""WHAT I RISK, LOT 2 · POSITIONS (swing trader experience mandate §1, §7.1): « At the stops » equals the signed sum
side × quantity × (stop − entry) over the positions whose stop RESTS on Hyperliquid — read, never the plan's —; a
position without one is counted apart and named; « Usable » is `withdrawable` per DEX, or, its read failed, the last
read and its hour in amber — never $0; each row says its « to the stop »."""
from __future__ import annotations

import copy
import json
from decimal import Decimal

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
    assert "<i>At the stops</i><b class=\"neg\">−$111.03</b>" in body
    assert "3 positions · <em class=\"amb\">1 without a stop</em>" in body
    #: each row its « to the stop », from the price now: COINA 10 × (95 − 104), AVAX −389 × (3.60 − 3.40)
    assert "−$90.00 to the stop" in body and "−$77.80 to the stop" in body
    assert '<em class="amb">no stop resting</em>' in body


def test_a_stop_above_a_long_s_entry_protects_a_gain(tmp_path):
    pos = {"size": D("10"), "entry": D("100")}
    assert trades.at_the_stop(pos, D("115")) == D("150") and trades.to_the_stop(pos, D("115"), D("120")) == D("-50")


def test_usable_is_withdrawable_per_dex_and_a_failed_read_its_last_read_in_amber_never_zero(tmp_path):
    _b, body = scene(tmp_path, xyz={"usable": "12", "positions": {}, "stops": {}})
    #: ONE LINE PER DEX, each amount named by its DEX (UX 1, Vincent 2026-10-18)
    assert ('<div class="dexl main"><span>Hyperliquid</span><b>$54.04</b></div>'
            '<div class="dexl"><span>xyz</span><b>$12.00</b></div>') in body
    _b, body = scene(tmp_path, xyz=None)                       # xyz unreadable now: its last read, named so
    assert f'<span>xyz</span><b class="amb">Last read $12.00 · {ui.paris(NOW)}</b>' in body
    (tmp_path / trades.MARGIN_FILE).unlink()
    _b, body = scene(tmp_path, xyz=None)                       # never read: not available, never $0
    assert '<span>xyz</span><b class="amb">Not available</b>' in body and "xyz $0" not in body


def test_an_unread_main_dex_says_its_positions_not_read_never_a_sum(tmp_path):
    held = [long_position("COINA", "100")]
    b = trades.book(tmp_path, ADDRESS, coins=["COINA"], now_ms=NOW, post=hyperliquid(None, None))
    body = trades.positions_body(held, marks={"COINA": D("104")}, capture=None, book=b)
    assert '<b class="amb">—</b>' in body and '<em class="amb">1 not read</em>' in body
    assert '<em class="amb">stop not read</em>' in body and "$0.00" not in body
    assert "Long and Short not read" in body


def test_the_desktop_reads_stop_at_the_stop_and_to_the_stop(tmp_path):
    _b, body = scene(tmp_path, xyz={"usable": "12", "positions": {}, "stops": {}})
    assert '<span class="col">At the stop</span><span class="col">To the stop</span>' in body
    assert '<span class="col">$95.000</span><span class="col neg">−$50.00</span><span class="col neg">−$90.00</span>' in body


def test_without_a_book_positions_reads_as_before(tmp_path):
    held = [long_position("COINA", "100")]
    assert "At the stops" not in trades.positions_body(held, marks={"COINA": D("104")}, capture=None)


def test_the_minute_s_render_reads_the_book():
    """The production render passes the read (`scripts/machine/paper.py`); without it, no read (the tests)."""
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "scripts" / "machine" / "paper.py").read_text()
    assert "read_book=mb_trades.read_book" in text



def test_the_exposure_long_and_short_is_each_side_s_value_at_the_price_now(tmp_path):
    """The mandate's « Long et Short » (UX 1 review, Vincent 2026-10-18): each side's open value at the price now."""
    _b, body = scene(tmp_path, xyz={"usable": "12", "positions": {}, "stops": {}})
    #: longs: COINA 10 × 104 + COINC 4 × 21 = 1,124 · short: AVAX 389 × 3.40 = 1,322.60
    assert '<span>Long <b>$1,124.00</b></span><span>Short <b>$1,322.60</b></span>' in body


def test_a_last_read_of_another_day_says_its_day():
    assert trades._when(NOW, NOW + 3_600_000) == ui.paris(NOW)
    assert trades._when(NOW, NOW + 2 * 86_400_000).startswith(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"))
