"""THE REVIEW AT THE PRESS UNDER A CLOSED TRADE (pre-order review S3.6, technical design 2.3.0, AD-84; the validated
mock-ups of `98-pre-order-review-s3`, Vincent 2026-12-18: « oui », and the team review's synchro, point 4): written by
the server with History, under the marked trade only; « At order », the rows shown, « Not shown » with the facts the
selection cut, how it ended; no record, no block; several entries, the opening order's review."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from html import unescape

import pytest

from openinterests.app import asset_page
from openinterests.preorder import record
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def ms(*a) -> int:
    return int(datetime(*a, tzinfo=timezone.utc).timestamp() * 1000)


OPENED, CLOSED = ms(2026, 12, 8, 15, 6, 2), ms(2026, 12, 8, 21, 49)
PRESS = ms(2026, 12, 8, 15, 6)
DRAWN = PRESS - 4_000
COIN = "xyz:META"


def fact(fid, horizon, colour, figures):
    return {"id": fid, "horizon": horizon, "colour": colour, "fired": True, "applicable": True, "read": True,
            "figures": figures, "values": {}, "unit": "", "levels": [], "unread": [], "left_kind": None}


#: PO-UJ-1'S SCENE (the mock-ups' META long of 8 Dec 15:06): three rows shown, one fact cut by the three rows, one
#: repeated by a tile and one said earlier that day — only the first is « Not shown »
LINE = {"kind": "drawn", "v": 1, "t_ms": DRAWN, "coin": COIN, "catalogue": "v0002", "session": None,
        "ticket": {"side": "long"},
        "shown": [{"id": "I2", "left": "Stop likely hit", "right": "6 lows at $656.60", "colour": "red"},
                  {"id": "D1", "left": "Shorts piling in", "right": "+$4.2M in 24h", "colour": "amber"},
                  {"id": "Y1", "left": "4th order today", "right": "−$13.95 today if stopped", "colour": "amber"}],
        "facts": [fact("I7", "swing", "amber", {"x": "0.3"}), fact("G4", "swing", "amber", {"usd": "$1.1M"}),
                  fact("D9", "swing", "amber", {"x": "1.4"})],
        "dropped": [{"id": "I7", "step": "three"}, {"id": "G4", "step": "repeat"}, {"id": "D9", "step": "already said"}]}


def trip(**k):
    t = {"coin": COIN, "side": "Long", "opened_ms": OPENED, "closed_ms": CLOSED, "net": "-8.27",
         "reviews": [{"cloid": "0xa", "at": PRESS, "drawn_t_ms": DRAWN, "catalogue": "v0002"}],
         "ended": {"kind": "stop", "ms": CLOSED}}
    t.update(k)
    return t


@pytest.fixture
def folder(tmp_path, monkeypatch):
    from openinterests.account import history
    monkeypatch.setattr(history, "folder", lambda root, net: tmp_path)
    asset_page._DRAWN.clear()
    record.append(tmp_path, {"kind": "drawn", "v": 1, "t_ms": DRAWN - 60_000, "coin": COIN, "shown": [],
                             "ticket": {"side": "long"}})       # an earlier state of the same ticket
    record.append(tmp_path, LINE)
    return tmp_path


def text(html: str) -> list:
    """The block's lines, each « left | right »."""
    out = []
    for left, right in re.findall(r'<span class="rv-l">(.*?)</span><span class="rv-r">(.*?)</span>', html):
        left = re.sub(r"<svg.*?</svg>", "✓ ", left)
        out.append(unescape(left + (f" | {right}" if right else "")))
    return out


def row(key=CLOSED):
    return {"at_ms": key, "key": key, "number": None, "coin": COIN, "day": "8 Dec", "side": "Long",
            "size": "1.506 META", "entry": "$662.27", "exit": "$657.40", "net": "−$8.27", "tone": "neg",
            "r": "−1.13R", "held": "6 h"}


def test_a_reviewed_trade_shows_at_order_the_rows_shown_the_fact_cut_and_how_it_ended(folder):
    rv = asset_page.closed_review("root", "main", [trip()], CLOSED)
    block = asset_page.review_block(rv)
    assert text(block) == ["At order | 15:06 UTC", "Stop likely hit | 6 lows at $656.60",
                           "Shorts piling in | +$4.2M in 24h", "4th order today | −$13.95 today if stopped",
                           "Not shown", "Swings wider than usual | Stop 0.3× a day", "Stopped out | 21:49 UTC"]
    #: THE ROWS IN THEIR RECORDED COLOURS; « Not shown », the times and the cut fact's figure in the quiet colour
    assert 'class="rv-row rv-red" role="listitem" data-id="I2"' in block
    assert 'class="rv-row rv-white rec" role="listitem" data-id="I7"' in block
    assert block.count('class="rv-row rv-white jt"') == 3


def test_the_block_is_written_with_history_under_the_marked_trade_on_both_layouts(folder):
    rv = asset_page.closed_review("root", "main", [trip()], CLOSED)
    hist = asset_page.history_tab([row(), row(CLOSED - 86_400_000)], chosen=CLOSED, review=rv)
    #: ONCE AFTER THE PHONE'S CARD, ONCE AFTER THE COMPUTER'S MARKED ROW, NEVER BY SCRIPT; THE TICK IN THE HTML
    assert re.search(r'<div class="hcard sel">.*?</div></div><div class="rv jrv"', hist)
    assert re.search(r'<a class="crow"[^>]*aria-current="true">.*?</a><div class="rv jrv"', hist)
    assert hist.count('class="rv jrv"') == 2
    #: NOTHING MARKED: NO BLOCK, NOT EVEN UNDER THE PHONE'S FIRST CARD
    assert "jrv" not in asset_page.history_tab([row()], chosen=None, review=rv)
    assert "[aria-current]+.jrv{background:var(--oi-raise)" in asset_page.CSS


def test_no_record_no_block(folder):
    for t in (trip(reviews=[]), {k: v for k, v in trip().items() if k not in ("reviews", "ended")}):
        assert asset_page.closed_review("root", "main", [t], CLOSED) is None
    #: ITS DRAWN LINE NOT FOUND: NO BLOCK EITHER, NEVER « Not reviewed »
    asset_page._DRAWN.clear()
    gone = trip(reviews=[{"cloid": "0xb", "at": PRESS, "drawn_t_ms": DRAWN - 1, "catalogue": "v0002"}])
    assert asset_page.closed_review("root", "main", [gone], CLOSED) is None
    assert asset_page.review_block(None) == ""
    assert "jrv" not in asset_page.history_tab([row()], chosen=CLOSED, review=None)


def test_several_entries_show_the_opening_order_s_review(folder):
    add = {"cloid": "0xc", "at": PRESS + 3_600_000, "drawn_t_ms": DRAWN - 60_000, "catalogue": "v0002"}
    rv = asset_page.closed_review("root", "main", [trip(reviews=[add, trip()["reviews"][0]])], CLOSED)
    assert rv["at_ms"] == PRESS and len(rv["rows"]) == 3
    #: AN ADD ALONE REVIEWED (its entry sent after the trade's first fill): recorded, never drawn
    assert asset_page.closed_review("root", "main", [trip(reviews=[add])], CLOSED) is None


@pytest.mark.parametrize("kind, words", [("stop", "Stopped out"), ("target", "Target hit"), ("closed", "Closed"),
                                         (None, "Closed")])
def test_how_it_ended_is_read_from_the_closing_order_s_type(folder, kind, words):
    t = trip(ended={"kind": kind, "ms": CLOSED} if kind else None)
    assert text(asset_page.review_block(asset_page.closed_review("root", "main", [t], CLOSED)))[-1] \
        == f"{words} | 21:49 UTC"


def test_nothing_flagged_and_a_trade_over_two_days_dates_both_times(folder):
    opened, closed = ms(2026, 12, 5, 13, 20, 1), ms(2026, 12, 7, 15, 12)
    line = {"kind": "drawn", "v": 1, "t_ms": opened - 9_000, "coin": COIN, "catalogue": "v0002",
            "ticket": {"side": "long"}, "facts": [], "dropped": [],
            "shown": [{"id": "NOTHING", "left": "✓ Nothing flagged", "right": "", "colour": "white"}]}
    record.append(folder, line)
    t = trip(opened_ms=opened, closed_ms=closed, ended={"kind": "target", "ms": closed},
             reviews=[{"cloid": "0xd", "at": opened - 1_000, "drawn_t_ms": opened - 9_000}])
    block = asset_page.review_block(asset_page.closed_review("root", "main", [t], closed))
    assert text(block) == ["At order | 5 Dec 13:20 UTC", "✓ Nothing flagged", "Target hit | 7 Dec 15:12 UTC"]
    assert '<span class="rv-l"><svg' in block and 'data-id="NOTHING"' in block


def test_round_29_the_tick_in_its_recorded_words_and_c1_under_it(folder):
    """A v0006 press: the tick as it was drawn, « ✓ Nothing against your short », and C1 white under it."""
    opened, closed = ms(2026, 12, 5, 13, 20, 1), ms(2026, 12, 5, 15, 12)
    line = {"kind": "drawn", "v": 1, "t_ms": opened - 9_000, "coin": COIN, "catalogue": "v0006",
            "ticket": {"side": "short"}, "facts": [], "dropped": [],
            "shown": [{"id": "NOTHING", "left": "✓ Nothing against your short", "right": "", "colour": "white"},
                      {"id": "C1", "left": "Bearish RSI div 4h", "right": "Higher high $655.76", "colour": "white"}]}
    record.append(folder, line)
    t = trip(opened_ms=opened, closed_ms=closed, ended={"kind": "target", "ms": closed},
             reviews=[{"cloid": "0xd", "at": opened - 1_000, "drawn_t_ms": opened - 9_000}])
    block = asset_page.review_block(asset_page.closed_review("root", "main", [t], closed))
    assert text(block) == ["At order | 13:20 UTC", "✓ Nothing against your short",
                           "Bearish RSI div 4h | Higher high $655.76", "Target hit | 15:12 UTC"]


def test_a_press_that_showed_no_row_and_no_tick_shows_neither_here(folder):
    """Review of f73c7d9a, finding 2: a fired fact only repeated by a tile (D2) showed no row and no tick at the press
    (`select`, step 9): the block never says « Nothing flagged » for it."""
    line = dict(LINE, t_ms=DRAWN - 30_000, shown=[], facts=[fact("D2", "swing", "amber", {"r": "0.1"})],
                dropped=[{"id": "D2", "step": "repeat"}])
    record.append(folder, line)
    t = trip(reviews=[{"cloid": "0xe", "at": PRESS, "drawn_t_ms": DRAWN - 30_000}])
    assert text(asset_page.review_block(asset_page.closed_review("root", "main", [t], CLOSED))) == [
        "At order | 15:06 UTC", "Stopped out | 21:49 UTC"]


def test_the_drawn_line_is_kept_only_once_its_file_was_read(folder, monkeypatch):
    """Review of f73c7d9a, finding 3: nothing kept before the read (a request reading at once found « no block »), and
    a file that could not be read kept as nothing."""
    from pathlib import Path
    real = Path.read_bytes
    seen = []

    def read(self):
        seen.append(dict(asset_page._DRAWN))
        if self.name.startswith("reviews-") and len(seen) == 1:
            raise PermissionError(self)
        return real(self)
    monkeypatch.setattr(Path, "read_bytes", read)
    assert asset_page.drawn_line(folder, COIN, DRAWN) is None and asset_page._DRAWN == {}
    assert asset_page.drawn_line(folder, COIN, DRAWN)["t_ms"] == DRAWN and seen[1] == {}
    assert asset_page.drawn_line(folder, COIN, DRAWN - 1) is None and (str(folder), COIN, DRAWN - 1) in asset_page._DRAWN


@pytest.mark.parametrize("order_type, said", [("Stop Market", "Stopped out"), ("Take Profit Limit", "Target hit"),
                                              ("Limit", "Closed")])
def test_how_it_ended_from_a_real_history_pass(order_type, said):
    """THE HISTORY PASS'S OWN WORDS (`insights.exit_of`, `kept_trades`): the last fill's order type in the kept order
    history gives the line; its constants and allowance are this page's."""
    from decimal import Decimal as D
    from openinterests.account import insights
    assert set(asset_page.ENDED) == {insights.EXIT_STOP, insights.EXIT_TARGET}
    assert asset_page.SKEW_MS == insights.SKEW_MS
    t = {"k": "x", "coin": COIN, "side": "Long", "opened_ms": PRESS + 1_000, "closed_ms": CLOSED,
         "net_usd": D("1.00"), "stop_status": "stop known", "r": D("0.5"), "fills": [{"oid": 1}, {"oid": 9}]}
    orders = insights.orders_by_oid([{"order": {"oid": 9, "timestamp": PRESS, "orderType": order_type},
                                      "status": "filled", "statusTimestamp": CLOSED}])
    t["ended"] = insights.exit_of(t, orders)
    row = dict(insights.kept_trades([t])[0], reviews=[{"at": PRESS, "drawn_t_ms": PRESS - 1}])
    trip = asset_page.with_reviews([{"coin": COIN, "closed_ms": CLOSED}], {"trades": [row]})[0]
    assert trip["opened_ms"] == PRESS + 1_000 and asset_page.opening_item(trip) is not None
    assert asset_page.ENDED.get(trip["ended"]["kind"], asset_page.CLOSED) == said
    #: AN ADD'S REVIEW ALONE, SENT AN HOUR AFTER THE FIRST FILL THE ROW KEEPS: no block
    late = dict(row, reviews=[{"at": PRESS + 3_600_000, "drawn_t_ms": PRESS + 3_599_000}])
    assert asset_page.opening_item(asset_page.with_reviews([{"coin": COIN, "closed_ms": CLOSED}],
                                                           {"trades": [late]})[0]) is None


def reviewed_scene(tmp_path, *, kind="target"):
    """THE MANUAL TRADE'S SCENE (the validated `asset-history` reference's): an AVAX long prepared, confirmed, filled at
    10.2 and closed at 11.99 — and its entry reviewed at the press: two rows shown, one fact cut by the family rule;
    the history pass's row with its review and how it ended. `(scene, close ms)`."""
    import json
    from openinterests.account import history, insights
    from openinterests.execution import network
    from tests.test_asset_page import kept_closed, scene
    s = scene(tmp_path)
    s.desk.prepare("AVAX", {"kind": "limit", "entry": "10.2", "stop": "10", "target": "12"})
    st = s.desk.approve_asset("AVAX")["state"]
    assert s.desk.press(st["plan_id"], "confirm", quote_at=st["quote"]["id"])["ok"]
    s.tn.cycle(dt=2)
    s.tn.cycle()
    s.fill_at("10.2")
    s.fill_at("12.1")
    at = kept_closed(s)
    opened = at - 60_000
    folder = history.folder(s.root, network.current())
    record.append(folder, {
        "kind": "drawn", "v": 1, "t_ms": opened - 30_000, "coin": "AVAX", "catalogue": "v0002",
        "ticket": {"side": "long"},
        "shown": [{"id": "I3", "left": "Stop just past lows", "right": "3 lows at $9.98", "colour": "amber"},
                  {"id": "D1", "left": "Shorts piling in", "right": "+$1.2M in 24h", "colour": "amber"}],
        "facts": [fact("I1", "swing", "amber", {"x": "0.4"})], "dropped": [{"id": "I1", "step": "family"}]})
    item = {"cloid": "0x1", "oids": [1], "at": opened - 5_000, "drawn_t_ms": opened - 30_000, "catalogue": "v0002"}
    (folder / insights.FILE).write_text(json.dumps({"last": {"status": "complete"}, "trades": [
        {"k": "AVAX@1", "coin": "AVAX", "side": "Long", "closed_ms": at, "net": "446.00", "stop": "stop known",
         "r": "1.78", "reviews": [item], "review": "reviewed", "exit": {"kind": kind, "ms": at}}]}))
    asset_page._DRAWN.clear()
    return s, at


def test_the_served_page_and_each_refresh_write_the_block_under_the_marked_trade(tmp_path, sdk_types):
    """The page the Trade journal opens (`?closed=`) and the account's view that refreshes History both carry the block,
    from the account's own files; the same page without the address marks nothing and shows none."""
    s, at = reviewed_scene(tmp_path)
    view = s.desk.asset_view("AVAX", closed=str(at), trade=None, idea=None, ideas=True)
    hist = view["panes"]["History"]
    assert hist.count('class="rv jrv"') == 2
    assert text(hist.split('<div class="pcmp">', 1)[1]) == [
        f"At order | {asset_page._utc(at - 65_000, False)}",
        "Stop just past lows | 3 lows at $9.98", "Shorts piling in | +$1.2M in 24h", "Not shown",
        "Stop too tight | 0.4× an hour's move", f"Target hit | {asset_page._utc(at, False)}"]
    page = s.desk.asset_page("avax", None, None, None, str(at))
    assert page.count('class="rv jrv"') == 2
    assert "jrv" not in s.desk.asset_view("AVAX", closed=None, trade=None, idea=None, ideas=True)["panes"]["History"]


def test_the_record_s_reviews_and_end_ride_on_the_trips_matched_by_market_and_close():
    rec = {"trades": [{"k": "a", "coin": COIN, "closed_ms": CLOSED, "reviews": [{"at": PRESS}],
                       "exit": {"kind": "stop", "ms": CLOSED}},
                      {"k": "b", "coin": "BTC", "closed_ms": CLOSED, "reviews": []}]}
    got = asset_page.with_reviews([{"coin": COIN, "closed_ms": CLOSED, "exit": "657.40"},
                                   {"coin": COIN, "closed_ms": CLOSED + 1}], rec)
    assert got[0]["reviews"] == [{"at": PRESS}] and got[0]["ended"]["kind"] == "stop" and got[0]["exit"] == "657.40"
    assert "reviews" not in got[1]
    assert asset_page.with_reviews([{"coin": COIN, "closed_ms": CLOSED}], None) == [{"coin": COIN, "closed_ms": CLOSED}]
