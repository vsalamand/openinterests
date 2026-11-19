"""PORTFOLIO'S POSITIONS ON HYPERLIQUID'S BOOK (Portfolio mandate rev. 3 §1.3, the v9 mockups; swing trader experience
mandate, lot 2, for the book's read): each position its size, its TP/SL, its value at the price now and its P&L; a
position opened outside the app its TP and SL READ on its orders — « — » for a side without one, loading while not
read —; a DEX not read: every figure loading, never a sum, never $0. « At the stops », « Usable » and the exposure left
Positions with the v9 (Vincent, 2026-11-09); the book's functions stay for the decision's cover (`web_decide`)."""
from __future__ import annotations

import copy
import json
from decimal import Decimal

from openinterests.research.momentum_breakout import trades, ui
from tests.test_momentum_markets_sides import short_position
from tests.test_momentum_trades import AAVE
from tests.account_scene import mine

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
        if body["type"] == "userAbstraction":         # the trader's account, standard: « disabled » as read
            return "disabled"
        if body["type"] == "spotClearinghouseState":
            return {"balances": []}
        if body["type"] == "clearinghouseState":
            return {"withdrawable": d["usable"], "assetPositions": [
                {"position": {"coin": c, "szi": sz, "entryPx": px}} for c, (sz, px) in d["positions"].items()]}
        return ([{"coin": c, "isTrigger": True, "reduceOnly": True, "triggerPx": px, "sz": sz, "orderType": "Stop Market"}
                 for c, (px, sz) in d["stops"].items()]
                + [{"coin": c, "isTrigger": True, "reduceOnly": True, "triggerPx": px, "sz": sz,
                    "orderType": "Take Profit Market"} for c, (px, sz) in (d.get("tps") or {}).items()])
    return post


MAIN = {"usable": "54.04",
        "positions": {"COINA": ("10", "100"), "AVAX": ("-389", "3.4431"), "COINC": ("4", "20"),
                      "DOGE": ("-1000", "0.16"), "LINK": ("10", "15")},
        "stops": {"COINA": ("95", "10"), "AVAX": ("3.60", "389"), "DOGE": ("0.18", "1000")},
        "tps": {"DOGE": ("0.14", "1000")}}


def scene(tmp_path, *, xyz=None, kept=None):
    if kept is not None:
        (mine(tmp_path) / trades.MARGIN_FILE).write_text(json.dumps(kept))
    b = trades.book(tmp_path, ADDRESS, coins=["COINA", "AVAX", "COINC"], now_ms=NOW, post=hyperliquid(MAIN, xyz))
    held = [long_position("COINA", "100"), short_position(), long_position("COINC", "20", "4")]
    return b, trades.positions_body(held, marks={"COINA": D("104"), "AVAX": D("3.40"), "COINC": D("21"),
                                                 "DOGE": D("0.15"), "LINK": D("14")}, capture=None, book=b)


def _rows(body):
    """{coin: (lines under the name, value, P&L)} of the phone's rows."""
    import re
    out = {}
    for m in re.finditer(r'data-coin="([^"]+)" data-kind="held"[^>]*>.*?<div class="mid">.*?</div>((?:<div class="sub">.*?</div>)+)'
                         r'</div>.*?<div class="end">(.*?)</div><div class="fig[^"]*"[^>]*>([^<]*)</div>', body):
        out[m.group(1)] = (re.findall(r'<div class="sub">(.*?)</div>', m.group(2)),
                           re.sub(r"<[^>]+>", "", m.group(3)), m.group(4))
    return out


def test_each_position_its_size_tp_sl_value_at_the_price_now_and_p_and_l(tmp_path):
    _b, body = scene(tmp_path, xyz={"usable": "12", "positions": {}, "stops": {}})
    rows = _rows(body)
    #: COINA long 10 from 100 at 104: $1,040.00, +$40.00 · AVAX short 389 from 3.4431 at 3.40: $1,322.60, +$16.77
    assert rows["COINA"][1:] == ("$1,040.00", "+$40.00") and rows["AVAX"][1:] == ("$1,322.60", "+$16.77")
    #: AN APP TRADE'S TP AND SL AS POSED (independent review of UX-P2): COINA's stop rests at 95, no Target sale rests
    assert rows["COINA"][0][0].startswith("10 COINA · <span class=\"by\">") and rows["COINA"][0][1] == "Stop · Target $95.000 · —"
    #: ONE LIST (Vincent on the real screens, 2026-11-10): the app's positions, then those opened outside it, labelled
    assert "Opened outside the app" not in body and body.index('data-coin="COINA"') < body.index('data-coin="DOGE"')
    doge = body.split('data-coin="DOGE"')[1].split("</a>")[0]
    assert '<span class="pill side short">Short</span><span class="pill tag opill">Not managed</span>' in doge
    assert "Not managed" not in body.split('data-coin="COINA"')[1].split("</a>")[0]


def test_outside_the_app_its_tp_and_sl_read_a_side_without_one_says_so(tmp_path):
    _b, body = scene(tmp_path, xyz={"usable": "12", "positions": {}, "stops": {}})
    rows = _rows(body)
    #: DOGE short 1 000 from 0.16 at 0.15: $150.00, +$10.00; its TP 0.14 and SL 0.18 rest · LINK none rests
    assert rows["DOGE"] == (["1,000 DOGE", "Stop · Target $0.18000 · $0.14000"], "$150.00", "+$10.00")
    assert rows["LINK"][0] == ["10 LINK", "Stop · Target — · —"] and rows["LINK"][2] == "−$10.00"


def test_a_stop_above_a_long_s_entry_protects_a_gain(tmp_path):
    pos = {"size": D("10"), "entry": D("100")}
    assert trades.at_the_stop(pos, D("115")) == D("150") and trades.to_the_stop(pos, D("115"), D("120")) == D("-50")


def test_an_unread_main_dex_every_figure_loading_never_a_sum(tmp_path):
    held = [long_position("COINA", "100")]
    b = trades.book(tmp_path, ADDRESS, coins=["COINA"], now_ms=NOW, post=hyperliquid(None, None))
    body = trades.positions_body(held, marks={"COINA": D("104")}, capture=None, book=b)
    assert 'data-coin="COINA"' not in body and "COINA" in body                    # its name, nothing of its figures
    assert "$0.00" not in body and "$1,040" not in body and body.count("oi-sk") >= 4
    #: WHAT IT HOLDS THERE: unknown, one loading line in the list — never « nothing »
    assert '<div class="row hold"><div class="sub blk oi-sk" aria-busy="true"></div></div>' in body


def test_a_dex_s_orders_not_read_its_positions_listed_their_tp_and_sl_loading(tmp_path):
    def post(body):
        if body["type"] == "frontendOpenOrders":
            raise OSError("orders unreadable")
        return hyperliquid(MAIN, {"usable": "12", "positions": {}, "stops": {}})(body)
    b = trades.book(tmp_path, ADDRESS, coins=["COINA"], now_ms=NOW, post=post)
    assert b["dexes"][""] == {**b["dexes"][""], "read": False, "positions": True}
    body = trades.positions_body([], marks={"DOGE": D("0.15")}, capture=None, book=b)
    assert "+$10.00" in body and 'Stop · Target <span class="oi-sk"' in body and "— · —" not in body


def test_the_desktop_reads_value_entry_mark_p_and_l_roe_liq_stop_target(tmp_path):
    """The mockups validated by Vincent on 2026-11-10 (openinterests-reviews/53, § 1): six columns."""
    _b, body = scene(tmp_path, xyz={"usable": "12", "positions": {}, "stops": {}})
    assert ('<span class="grow">Asset</span><span class="col">Value</span><span class="col">Entry → Mark</span>'
            f'<span class="col"><u title="{ui.h(trades.ROE_WORDS)}">P&amp;L (ROE %)</u></span>'
            '<span class="col">Liq. price</span><span class="col">Stop · Target</span></div>') in body
    for gone in ("At the stop", "To the stop", "at the stops", "Usable", "Long <b>", "R</span>"):
        assert gone not in body


def test_without_a_book_the_trade_s_own_fill_and_the_marks(tmp_path):
    held = [long_position("COINA", "100")]
    body = trades.positions_body(held, marks={"COINA": D("104")}, capture=None)
    assert _rows(body)["COINA"][1:] == ("$1,040.00", "+$40.00") and "Not managed" not in body


def test_the_minute_s_render_reads_the_book():
    """The production render passes the read (`scripts/machine/paper.py`); without it, no read (the tests)."""
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "scripts" / "machine" / "paper.py").read_text()
    assert "read_book=mb_trades.read_book" in text



def test_a_last_read_of_another_day_says_its_day():
    assert trades._when(NOW, NOW + 3_600_000) == ui.paris(NOW)
    assert trades._when(NOW, NOW + 2 * 86_400_000).startswith(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"))


def test_an_app_trade_s_stop_moved_or_never_posed_shows_what_protects_never_the_plan(tmp_path):
    """The independent review's counter-case (UX-P2): the plan's stop is 95; on Hyperliquid it was moved to 99, then
    none rests — Portfolio says what rests, as the asset's page; the Target sale, a reduce-only limit, is its TP."""
    held = [long_position("COINA", "100")]

    def body(stops, sale=None):
        def post(b):
            got = hyperliquid({"usable": "1", "positions": {"COINA": ("10", "100")}, "stops": stops}, None)(b)
            if b["type"] == "frontendOpenOrders" and sale:
                got.append({"coin": "COINA", "isTrigger": False, "reduceOnly": True, "limitPx": sale, "sz": "5",
                            "orderType": "Limit"})
            return got
        b = trades.book(tmp_path, ADDRESS, coins=["COINA"], now_ms=NOW, post=post)
        return _rows(trades.positions_body(held, marks={"COINA": D("104")}, capture=None, book=b))["COINA"][0][1]
    assert body({"COINA": ("99", "10")}, sale="112") == "Stop · Target $99.000 · $112.00"
    assert body({}) == "Stop · Target — · —"


def test_the_book_is_dated_when_it_is_read_not_when_the_market_was_captured(tmp_path):
    """SERVED a154ef66 (2026-11-13 22:06 UTC): the book read at the minute's render was dated by the market's capture
    (22:02) — Risk said the free margin « — » once that capture was 3 minutes old, and Balances said « Updated 23:02 »
    beside a spot read of the same minute. The render dates the book by its own instant."""
    from openinterests.research.momentum_breakout import portfolio_page, profile_page
    captured = NOW - 5 * 60_000                                       # the market's capture, five minutes before
    trades.pages([], root=tmp_path, capture={"t_ms": captured}, marks={}, account=None, address=ADDRESS,
                 read_book=hyperliquid(MAIN), read_ms=NOW)
    kept = json.loads((mine(tmp_path) / trades.MARGIN_FILE).read_text())
    assert kept[""]["at_ms"] == NOW
    assert profile_page.free_margin(tmp_path, now_ms=NOW) == Decimal("54.04")
    assert portfolio_page.read_at({"now_ms": NOW}, {"at_ms": NOW}) is None


def test_the_live_render_passes_its_own_instant_to_the_book_s_read():
    """The production render's instant reaches the book's read (`pages.render_live`, `rendered_ms`)."""
    from pathlib import Path
    text = (Path(__file__).resolve().parents[1] / "src" / "openinterests" / "research" / "momentum_breakout"
            / "pages.py").read_text()
    assert "read_book=read_book, read_ms=rendered_ms," in text
