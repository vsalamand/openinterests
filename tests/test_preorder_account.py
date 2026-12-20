"""THE ACCOUNT'S INPUTS TO A REVIEW (epic-pre-order-review, S1.3; technical design 2.0.0, AD-66, AT-11): the day's
counts from the ledger's two named functions, the day's net on the market from the history's one net (fees and funding
in), the position the page gave, and the fills judged « not read » when their last read is older than 00:00 UTC or than
the last entry journaled. Y1's dollars are that net less this order's worst fill."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal as D

from openinterests.app import history_figures as hf
from openinterests.market import horizon as hz
from openinterests.preorder import account as pa
from openinterests.preorder import catalogue as cm
from openinterests.preorder import facts as fx
from tests.test_preorder_facts import ticket, world

H = 3_600_000
DAY = int(datetime(2026, 12, 17, tzinfo=timezone.utc).timestamp() * 1000)
NOW = DAY + 14 * H


def fill(side, sz, t, start, *, oid, px, pnl="0", fee="0.30", coin="xyz:META"):
    signed = D(sz) if side == "B" else -D(sz)
    end = D(start) + signed
    d = ("Open Long" if signed > 0 and D(start) >= 0 else "Close Long" if D(start) > 0 else
         "Open Short" if end < 0 else "Close Short")
    return {"coin": coin, "side": side, "sz": sz, "px": px, "time": t, "startPosition": start, "dir": d, "fee": fee,
            "closedPnl": pnl, "oid": oid, "tid": oid * 10 + t % 7, "crossed": True, "feeToken": "USDC"}


#: TODAY ON META: a long opened 09:00 and closed 10:00 (+$2 closed, $0.60 of fees, $0.05 of funding paid), a second
#: opened 11:00 and still held; yesterday's trade is not today's
FILLS = [fill("B", "1", DAY - 5 * H, "0", oid=1, px="650"), fill("A", "1", DAY - 4 * H, "1", oid=2, px="652", pnl="2"),
         fill("B", "1", DAY + 9 * H, "0", oid=3, px="660"), fill("A", "1", DAY + 10 * H, "1", oid=4, px="662", pnl="2"),
         fill("B", "1", DAY + 11 * H, "0", oid=5, px="661")]
FUNDING = [{"time": DAY + 10 * H, "delta": {"type": "funding", "coin": "xyz:META", "usdc": "-0.05", "szi": "1",
                                            "fundingRate": "0.0000125"}}]


def inputs(**over):
    kw = {"fills": FILLS, "funding": FUNDING, "positions": [{"position": {"coin": "xyz:META", "szi": "1",
                                                                          "entryPx": "661", "unrealizedPnl": "-0.4"}}],
          "record": {"trades": []}, "limits": {"trades_per_day": 5}, "fills_read_ms": NOW - 60_000}
    kw.update(over)
    return pa.assemble("xyz:META", NOW, **kw)


def test_at11_the_day_s_net_is_the_history_s_one_net_and_y1_takes_it_less_the_worst_fill():
    acc = inputs()
    today = [t for t in hf.netted(FILLS, FUNDING) if t["coin"] == "xyz:META" and t["closed_ms"] >= DAY]
    assert len(today) == 1 and acc["closed_today_net"] == today[0]["net"] == D("2") - D("0.60") - D("0.05")
    order = ticket(coin="xyz:META", entry="661", stop="655", size="1")
    y1 = {f["id"]: f for f in fx.evaluate(order, world(coin="xyz:META"), acc, (hz.SWING, hz.DEFAULT), cm.load())}["Y1"]
    worst = fx.worst_fill(order)["usd"]
    assert worst == D(6) + D("0.00045") * (D(661) + D(655))
    assert y1["fired"] and y1["figures"] == {"nth": "3rd", "usd": fx.money_text(D("1.35") - worst)}


def test_the_day_s_counts_are_the_ledger_s_functions():
    acc = inputs()
    assert acc["entries_today"] == hf.entries_today(FILLS, "xyz:META", NOW) == 2
    assert acc["trades_opened_today"] == hf.trades_opened_today(FILLS, NOW) == 2
    assert acc["position"] == {"side": "long", "size": D(1), "entry": D(661), "unrealized": D("-0.4")}
    assert acc["inputs"] == {"Fills": {"state": "read"}, "History": {"state": "read"}, "Positions": {"state": "read"}}


def test_fills_read_before_00_00_or_before_the_last_entry_journaled_are_not_read():
    for acc in (inputs(fills_read_ms=DAY - 1), inputs(fills_read_ms=NOW - 60_000, journaled_ms=NOW - 30_000),
                inputs(fills=None), inputs(fills_read_ms=None)):
        assert acc["inputs"]["Fills"] == {"state": "not_read"}
        assert acc["entries_today"] is acc["trades_opened_today"] is acc["closed_today_net"] is None
    facts = {f["id"]: f for f in fx.evaluate(ticket(), world(), inputs(fills_read_ms=DAY - 1),
                                             (hz.SWING, hz.DEFAULT), cm.load())}
    assert not facts["Y1"]["read"] and facts["Y1"]["unread"] == ["Fills"]
    assert not facts["UR-4"]["read"]


def test_without_the_funding_the_day_s_net_is_unread_never_a_net_without_it():
    acc = inputs(funding=None)
    assert acc["closed_today_net"] is None and acc["entries_today"] == 2
    y1 = {f["id"]: f for f in fx.evaluate(ticket(coin="xyz:META", entry="661", stop="655"), world(coin="xyz:META"),
                                          acc, (hz.SWING, hz.DEFAULT), cm.load())}["Y1"]
    assert y1["fired"] and "usd" not in y1["figures"] and y1["unread"] == ["History"]


def test_no_position_given_is_not_read_and_flat_is_none():
    assert inputs(positions=None)["inputs"]["Positions"] == {"state": "not_read"}
    assert inputs(positions=[{"position": {"coin": "xyz:META", "szi": "0"}}])["position"] is None
    assert pa.position_of([{"position": {"coin": "ETH", "szi": "-2", "entryPx": "3000", "unrealizedPnl": "5"}}],
                          "ETH")["side"] == "short"


def test_inputs_reads_the_kept_files_and_the_page_s_reads(tmp_path, monkeypatch):
    """The kept fills with those the page gave, once each; the positions from the page's `clearinghouseState`; no read
    of Hyperliquid."""
    from openinterests.account import history, insights
    from openinterests.app import trades
    folder = tmp_path / "acct"
    (folder / "portfolio").mkdir(parents=True)
    (folder / history.FILLS_FILE).write_text(json.dumps({"rows": FILLS[:4], "read_at_ms": NOW - 120_000}))
    (folder / "portfolio" / trades.FUNDING_FILE).write_text(json.dumps({"rows": FUNDING, "read_at_ms": NOW}))
    monkeypatch.setattr(history, "folder", lambda root, net: folder)
    monkeypatch.setattr(insights, "record", lambda root, net: {"trades": []})
    given = {json.dumps({"type": "userFillsByTime", "user": "0xabc", "startTime": 0}): FILLS[3:],
             json.dumps({"type": "clearinghouseState", "user": "0xabc", "dex": "xyz"}): {
                 "assetPositions": [{"position": {"coin": "xyz:META", "szi": "1", "entryPx": "661",
                                                  "unrealizedPnl": "-0.4"}}]}}
    acc = pa.inputs(tmp_path, "mainnet", "xyz:META", given, NOW)
    assert acc["entries_today"] == 2 and acc["closed_today_net"] == D("1.35")
    assert acc["position"]["side"] == "long" and acc["inputs"]["Fills"] == {"state": "read"}
    #: NOTHING GIVEN BY THE PAGE: the kept fills alone, read two minutes ago; no position given, not read
    acc = pa.inputs(tmp_path, "mainnet", "xyz:META", {}, NOW)
    assert acc["entries_today"] == 1 and acc["inputs"]["Positions"] == {"state": "not_read"}
    #: THE PROFILE'S STYLE (S5, PO-REQ-82), from the account's own folder: None while not set, never a value it is not
    assert acc["style"] is None
    for written, read in (("intraday", "intraday"), ("swing", "swing"), ("scalp", None)):
        (folder / "profile.json").write_text(json.dumps({"style": written}))
        assert pa.inputs(tmp_path, "mainnet", "xyz:META", {}, NOW)["style"] == read


def test_fills_the_page_gave_from_an_opening_do_not_make_stale_kept_fills_read():
    """Kept fills read at 08:00, trades closed before 11:30, the page's read from 12:00: the day's fills between 08:00
    and 12:00 are unknown, « not read », never counted as none (adversarial review of 17e304b8)."""
    kept_read = DAY + 8 * H
    at_noon = [fill("B", "1", DAY + 12 * H, "0", oid=9, px="661")]
    partial = {json.dumps({"type": "userFillsByTime", "user": "0xabc", "startTime": DAY + 12 * H}): at_noon}
    rows, read_ms = pa.merged_fills(FILLS[:2], kept_read, partial, NOW)
    assert read_ms == kept_read and len(rows) == 3
    acc = inputs(fills=rows, fills_read_ms=read_ms, journaled_ms=DAY + 11 * H + 30 * 60_000)
    assert acc["inputs"]["Fills"] == {"state": "not_read"} and acc["entries_today"] is None
    #: A READ FROM BEFORE THE KEPT ONE COVERS THE GAP: read now
    whole = {json.dumps({"type": "userFillsByTime", "user": "0xabc", "startTime": kept_read - 1}): at_noon}
    assert pa.merged_fills(FILLS[:2], kept_read, whole, NOW)[1] == NOW
    #: A FULL PAGE FROM 0 (Hyperliquid's 2,000 cap) STOPS BEFORE NOW: not read
    from openinterests.account.history import FILLS_CAP
    page = [fill("B", "1", DAY - 30 * H + i, "0", oid=100 + i, px="600") for i in range(FILLS_CAP)]
    capped = {json.dumps({"type": "userFillsByTime", "user": "0xabc", "startTime": 0}): page}
    assert pa.merged_fills(FILLS[:2], kept_read, capped, NOW)[1] == kept_read


def test_another_dex_s_positions_say_nothing_of_this_market():
    """The first dex's `clearinghouseState` given, the order on xyz:META: its position is « not read », never flat."""
    main = {json.dumps({"type": "clearinghouseState", "user": "0xabc"}): {"assetPositions": []}}
    assert pa.positions_given(main, "xyz:META") is None and pa.positions_given(main, "BTC") == []
    #: AN ANSWER WITHOUT ITS POSITIONS: not seen
    assert pa.positions_given({json.dumps({"type": "clearinghouseState", "user": "0xabc"}): {}}, "BTC") is None
    xyz = {json.dumps({"type": "clearinghouseState", "user": "0xabc", "dex": "xyz"}): {
        "assetPositions": [{"position": {"coin": "xyz:META", "szi": "-1", "entryPx": "661", "unrealizedPnl": "2"}}]}}
    assert pa.position_of(pa.positions_given({**main, **xyz}, "xyz:META"), "xyz:META")["side"] == "short"


def test_a_trade_closed_after_the_funding_s_last_read_leaves_the_day_s_net_unread():
    """Funding last read at 10:00, META's trade closed at 10:00 counts; one closed at 13:59 would miss hours of funding:
    the day's net is not read (review of 17e304b8; `asset_page`'s guard)."""
    assert inputs(funding_read_ms=DAY + 10 * H)["closed_today_net"] == D("1.35")
    late = FILLS + [fill("A", "1", DAY + 14 * H - 60_000, "1", oid=6, px="663", pnl="2")]
    acc = inputs(fills=late, funding_read_ms=DAY + 10 * H)
    assert acc["closed_today_net"] is None and acc["entries_today"] == 2
