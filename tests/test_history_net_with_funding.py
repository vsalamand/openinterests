"""ONE NET AFTER FEES AND FUNDING ON THE THREE HISTORY SCREENS (epic history report, S4: HR-REQ-05, HR-REQ-105,
HR-REQ-106, HR-REQ-108; Vincent, 2026-12-16, recommendation 4 « ok je valide les cinq recommandations »): the Trade
journal, Portfolio's Trade history and the asset page's History show each trade's closed PnL − fees + funding, their
heading's ⓘ says « After fees and funding », and the R they show divides that same net. On the Testnet account's real
answers of 2026-11-09 (tests/fixtures/portfolio), and a `userFunding` page that ends inside an hour."""
from __future__ import annotations

import json
import re
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.app import asset_page
from openinterests.app import history_figures as hf
from openinterests.app import portfolio_page as pf
from openinterests.app import trades as tr
from openinterests.account import insights as I
from openinterests.app import your_trades as Y
from openinterests.app.market_page import r_text

DOC = json.loads((Path(__file__).parent / "fixtures" / "portfolio" / "testnet-2026-11-09.json").read_text())
TIP = 'data-tip="After fees and funding"'


def _paid():
    """The fixture's trades, after funding, and the one that paid the most funding."""
    before = hf.round_trips(DOC["fills"])
    after = hf.netted(DOC["fills"], DOC["funding"])
    pairs = list(zip(before, after))
    b, a = max(pairs, key=lambda p: abs(p[1]["net"] - p[0]["net"]))
    assert a["net"] != b["net"], "the fixture holds a trade that paid funding"
    return before, after, b, a


def test_a_trade_s_net_is_its_closed_pnl_less_fees_plus_the_funding_inside_it():
    before, after, b, a = _paid()
    [g] = [x for x in hf.rebuild(DOC["fills"], DOC["funding"]) if x["closed_ms"] == a["closed_ms"] and x["coin"] == a["coin"]]
    assert a["net"] == b["net"] + g["funding"] and g["funding"] != 0
    assert [{k: x[k] for k in hf.KEYS if k != "net"} for x in after] == [{k: x[k] for k in hf.KEYS if k != "net"} for x in before]


def test_no_funding_paid_leaves_the_net_as_today_and_funding_unread_leaves_the_trades_unread():
    assert hf.netted(DOC["fills"], []) == hf.round_trips(DOC["fills"])
    assert hf.netted(DOC["fills"], None) is None


def test_the_journal_shows_the_net_after_funding_under_net_and_its_i():
    _before, after, b, a = _paid()
    html = pf.journal_body(after)
    head = re.search(r'<div class="jnh" role="row">(.*?)</div>', html, re.S).group(1)
    assert 'data-sort="net">Net</button><button type="button" class="oii"' in head
    assert 'data-tip="Net\nAfter fees and funding."' in head
    assert pf._usd(a["net"], sign=True) in html and pf._usd(b["net"], sign=True) not in html


def test_trade_history_shows_the_same_net_under_net_and_its_i():
    _before, after, b, a = _paid()
    html = pf.trade_table(after, (), int(DOC["now"]))
    assert '<span role="columnheader" class="net">Net<button type="button" class="oii" aria-label="More" data-tip="Net\nAfter fees and funding.">' in html
    assert pf._usd(a["net"], sign=True) in html and pf._usd(b["net"], sign=True) not in html


def test_the_asset_s_history_shows_the_same_net_under_net_and_its_i():
    _before, after, b, a = _paid()
    rows = asset_page.history_rows(after, (), a["coin"])
    html = asset_page.history_tab(rows)
    assert f'<span class="th rinfo">Net<button type="button" class="oii" aria-label="More" {TIP}>' in html
    assert any(r["net"] == pf._usd(a["net"], sign=True) for r in rows)


def test_the_r_the_three_screens_show_divides_the_net_after_funding():
    """HR-REQ-108: one record's risk, one net — the Journal's R, the asset History's R, from the net after funding."""
    _before, after, b, a = _paid()
    risk = D("12.5")
    numbers = [(a["coin"], a["closed_ms"], 7, None, str(risk))]
    want = pf._r_text(a["net"] / risk)
    assert pf._r_text(b["net"] / risk) != want
    assert want in pf.journal_body(after, numbers)
    [row] = [r for r in asset_page.history_rows(after, numbers, a["coin"]) if r["key"] == a["closed_ms"]]
    from openinterests.app.market_page import r_text
    assert row["r"] == r_text(a["net"] / risk)


def test_the_asset_s_history_reads_the_funding_portfolio_keeps_and_without_it_lists_the_trade_net_unknown(
        tmp_path, monkeypatch):
    from openinterests.account import history as account_history
    monkeypatch.setattr(account_history, "kept_fills", lambda root, net: DOC["fills"])
    monkeypatch.setattr(account_history, "folder", lambda root, net: tmp_path)
    _before, after, _b, a = _paid()
    #: FUNDING NOT KEPT YET: the trade in History all the same (rule 7), its net and R « — », never the net without it
    trips = asset_page.closed_of(tmp_path, a["coin"], "testnet")[0]
    assert len(trips) == len([t for t in after if t["coin"] == a["coin"]]) and all(t["net"] is None for t in trips)
    numbers = [(a["coin"], a["closed_ms"], 7, None, "12.5")]
    [row] = [r for r in asset_page.history_rows(trips, numbers, a["coin"]) if r["key"] == a["closed_ms"]]
    assert (row["net"], row["r"], row["tone"]) == ("—", "—", "")
    (tmp_path / "portfolio").mkdir()

    def kept(read_at_ms):
        (tmp_path / "portfolio" / tr.FUNDING_FILE).write_text(json.dumps({"rows": DOC["funding"], "next_ms": 0,
                                                                             "read_at_ms": read_at_ms}))
        return asset_page.closed_of(tmp_path, a["coin"], "testnet")[0]
    assert [t["net"] for t in kept(int(DOC["now"]))] == [t["net"] for t in after if t["coin"] == a["coin"]]
    #: A TRADE CLOSED AFTER THE FUNDING'S LAST READ (independent review: fills newer than the funding kept): « — »
    trips = kept(a["closed_ms"] - 1)
    assert [t["net"] for t in trips if t["closed_ms"] >= a["closed_ms"]] == [None] * len(
        [t for t in trips if t["closed_ms"] >= a["closed_ms"]])
    assert all(t["net"] is not None for t in trips if t["closed_ms"] < a["closed_ms"])


REVIEWS = Path.home() / ".cache" / "openinterests" / "reviews-repo"
KEPT = REVIEWS / "bmad" / "initiative-trading-agent" / "tickets" / "epic-history-report" / "kept"
ACCOUNT = "0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7"


@pytest.mark.skipif(not REVIEWS.is_dir(), reason=f"the private reviews clone is absent ({REVIEWS}): Vincent's kept "
                                                   "Mainnet data is read on his Mac only")
def test_on_vincent_s_kept_history_the_screens_r_is_the_journal_s_r_net_to_a_hundredth():
    """HR-REQ-27, HR-REQ-108: every product trade of 0x2e50…6ba7 the journal reconciled, its R on the three screens —
    the net after funding ÷ the risk its record keeps — within 0.01 R of the journal's `r_net`."""
    kept = {n: json.loads((KEPT / f"{n}-{ACCOUNT}.json").read_text()) for n in ("fills", "funding", "journal")}
    trades = hf.netted(kept["fills"]["rows"], kept["funding"]["rows"])
    records = [r for r in kept["journal"]["trades"].values()
               if r.get("status") == "reconciled" and r.get("r_net") is not None and r.get("risk_usd")]
    assert len(records) >= 21
    numbers = [(r["coin"], int(r["exit_ms"]), None, None, r["risk_usd"]) for r in records]
    off = []
    for r in records:
        [t] = [t for t in trades if t["coin"] == r["coin"] and t["closed_ms"] == int(r["exit_ms"])]
        if abs(pf.r_of(t, numbers) - D(r["r_net"])) > D("0.01"):
            off.append((r["coin"], r["exit_ms"], r["r_net"], pf.r_of(t, numbers)))
    assert not off, f"trades whose R on the screens is not the journal's: {off}"


DAY0 = 1_796_169_600_000                                   # 2026-12-02 00:00 UTC
HOUR = 3_600_000


def _day(t, coin, usdc, n):
    return {"time": t, "delta": {"type": "funding", "coin": coin, "usdc": usdc, "nSamples": n}}


def test_the_journal_s_funding_counts_a_day_s_row_for_the_hours_the_trade_held_in_it():
    """Deferred work of S1 (high, verified on 0x2e50's MEME of 2026-12-02 15:28 → 12-03 00:13: the Journal's −$2.95,
    `funding_between` on a fresh read −$0.35): Hyperliquid serves a trade older than about a week as one row a day at
    00:00 UTC; the trade's window counts the part of the row's samples whose hour it holds — whole when it held them all."""
    from openinterests.execution import testnet
    rows = [_day(DAY0, "MEME", "-2.60", 8), _day(DAY0 + 24 * HOUR, "MEME", "-0.35", 1),
            _day(DAY0, "ETH", "-9", 24), _day(DAY0 + 48 * HOUR, "MEME", "-5", 3)]
    start, end = DAY0 + 15 * HOUR + 28 * 60_000, DAY0 + 24 * HOUR + 13 * 60_000
    assert testnet.funding_between(rows, "MEME", start, end) == D("-2.95")
    #: two positions that day, 8 samples: a trade holding 2 of its hours gets 2/8 of the row, never more than the row
    assert testnet.funding_between([_day(DAY0, "MEME", "-0.80", 8)], "MEME", DAY0 + 10 * HOUR + 1, DAY0 + 12 * HOUR) == D("-0.2")
    assert testnet.funding_between([_day(DAY0, "MEME", "-0.80", 2)], "MEME", DAY0, DAY0 + 23 * HOUR) == D("-0.80")
    #: an hourly row: as before
    assert testnet.funding_between([_row(DAY0 + 16 * HOUR + 48, "MEME", "-0.3")], "MEME", start, end) == D("-0.3")


@pytest.mark.skipif(not REVIEWS.is_dir(), reason=f"the private reviews clone is absent ({REVIEWS}): Vincent's kept "
                                                   "Mainnet data is read on his Mac only")
def test_on_vincent_s_kept_history_a_fresh_read_gives_each_trade_the_funding_its_journal_kept():
    """Every reconciled trade of 0x2e50…6ba7: its funding from a fresh read (day rows for the days older than a week),
    within a cent of what the Journal kept when it read the hourly rows — `funding_between` (the Journal's R) and the
    one reconstruction (the screens' and the history's R)."""
    from openinterests.execution import testnet
    kept = {n: json.loads((KEPT / f"{n}-{ACCOUNT}.json").read_text()) for n in ("fills", "funding", "journal")}
    rows = kept["funding"]["rows"]
    assert any(r["delta"].get("nSamples") is not None for r in rows), "the fresh read holds day rows"
    trades = hf.rebuild(kept["fills"]["rows"], rows)
    off, shared = [], 0
    for r in kept["journal"]["trades"].values():
        if r.get("status") != "reconciled" or r.get("funding_usd") is None:
            continue
        [t] = [t for t in trades if t["coin"] == r["coin"] and t["closed_ms"] == int(r["exit_ms"])]
        #: THE LIMIT: a day's row two positions shared is split by the hours (the Journal) or the size held (the
        #: history) — each hour's rate is not served any more: ZEC of 2026-12-03, −$0.02 for the −$0.04 kept
        bound = D("0.02") if t["funding_shared"] else D("0.01")
        shared += t["funding_shared"]
        for who, mine in (("journal", testnet.funding_between(rows, r["coin"], int(r["entry_ms"]), int(r["exit_ms"]))),
                          ("history", t["funding"])):
            if abs(mine - D(r["funding_usd"])) > bound:
                off.append((who, r["coin"], r["exit_ms"], r["funding_usd"], mine))
    assert not off, f"trades whose funding from a fresh read is not the journal's: {off}"
    assert shared                                                     # the limit exercised: 0x2e50 shares days


def test_a_cache_read_on_after_a_week_keeps_each_day_once_and_its_late_hours(tmp_path):
    """Deferred work of S1 (independent and adversarial reviews of S4): the kept funding read on from its newest row's
    UTC day — a row of that day served late is read, and a day Hyperliquid has since compacted comes back as its one row
    at 00:00, which replaces the hours kept of it: never the day's later hours lost, never the day counted twice."""
    served = {"now": [_row(DAY0 + h * HOUR + 48, "ZEC", "-0.01") for h in range(3, 17)]}
    calls = []

    def read(address, start_ms):
        calls.append(start_ms)
        return [x for x in served["now"] if int(x["time"]) >= start_ms]
    tmp = tmp_path
    got = tr.funding(tmp, "0xabc", until_ms=DAY0 + 17 * HOUR, now_ms=DAY0 + 17 * HOUR, read=read)
    assert len(got) == 14 and json.loads((tmp / tr.FUNDING_FILE).read_text())["next_ms"] == DAY0
    #: ten days on: the day is one row of its 21 hours, and the next days hourly
    served["now"] = ([_day(DAY0, "ZEC", "-0.21", 21)]
                     + [_row(DAY0 + h * HOUR + 48, "ZEC", "-0.01") for h in range(240, 243)])
    again = tr.funding(tmp, "0xabc", until_ms=DAY0 + 243 * HOUR, now_ms=DAY0 + 243 * HOUR, read=read)
    assert calls == [0, DAY0]
    zec_day0 = [x for x in again if DAY0 <= int(x["time"]) < DAY0 + 24 * HOUR]
    assert zec_day0 == [_day(DAY0, "ZEC", "-0.21", 21)] and len(again) == 4
    from openinterests.execution import testnet
    assert testnet.funding_between(again, "ZEC", DAY0 + 2 * HOUR, DAY0 + 23 * HOUR + 30 * 60_000) == D("-0.21")


def test_a_triggered_stop_s_row_at_0_never_sets_a_trade_s_stop():
    """The R measure (Winston, reviews 3b120539): on 0x2e50's kept order history, a triggered stop's « filled » row comes
    first and says `triggerPx` 0.0 — BTC and ZEC of 2026-12-03 took a stop at 0, « stop known » with an R near 0. Its
    order is the row that carries its price; a stop whose price no row says leaves the trade's stop not known (reviews
    of S4: never « without a stop »)."""
    from openinterests.account import insights as I
    order = {"oid": 7, "coin": "ZEC", "side": "A", "orderType": "Stop Market", "timestamp": 1000, "cloid": None}
    rows = [{"order": dict(order, triggerPx="0.0"), "status": "filled", "statusTimestamp": 5000},
            {"order": dict(order, triggerPx="900.0"), "status": "triggered", "statusTimestamp": 5000},
            {"order": dict(order, triggerPx="900.0"), "status": "open", "statusTimestamp": 1000}]
    got = I.orders_by_oid(rows)[7]
    assert D(got["order"]["triggerPx"]) == D("900") and got["status"] == "filled"
    entry = {"oid": 6, "coin": "ZEC", "side": "B", "orderType": "Market", "timestamp": 2000, "triggerPx": "0.0"}
    older = {"oid": 5, "coin": "ZEC", "side": "B", "orderType": "Limit", "timestamp": 10, "triggerPx": "0.0"}
    orders = I.orders_by_oid([{"order": entry, "status": "filled", "statusTimestamp": 2000},
                              {"order": older, "status": "canceled", "statusTimestamp": 20}] + rows)
    trade = {"coin": "ZEC", "side": "Long", "opened_ms": 2000, "closed_ms": 5000, "fills": [{"oid": 6}]}
    assert I.order_stops(trade, orders, I.oldest(orders)) == [(1000, D("900"))]
    #: a stop whose price no row carries: the stop not known, never one at 0, never none
    only_zero = I.orders_by_oid([{"order": entry, "status": "filled", "statusTimestamp": 2000},
                                 {"order": older, "status": "canceled", "statusTimestamp": 20}, rows[0]])
    assert I.order_stops(trade, only_zero, I.oldest(only_zero)) is None


def _row(t, coin, usdc="-0.01"):
    return {"time": t, "delta": {"type": "funding", "coin": coin, "usdc": usdc}}


def test_a_funding_page_that_ends_inside_an_hour_loses_no_market_s_row(tmp_path):
    """Deferred work of S1, settled here: Hyperliquid's page of 500 ends inside an hour stamped for several markets;
    the next page starts at that hour, the rows already kept dropped — at that hour + 1 ms, its other markets were lost."""
    hour = 1_800_000_000_000
    first = [_row(hour - 3_600_000, f"C{i}") for i in range(498)] + [_row(hour, "BTC"), _row(hour, "ETH")]
    rest = [_row(hour, "BTC"), _row(hour, "ETH"), _row(hour, "SOL"), _row(hour, "AVAX")]
    calls = []

    def read(address, start_ms):
        calls.append(start_ms)
        return first if start_ms == 0 else [x for x in rest if x["time"] >= start_ms]
    got = tr.funding(tmp_path, "0xabc", until_ms=hour, now_ms=hour + 1000, read=read)
    at_hour = sorted(x["delta"]["coin"] for x in got if x["time"] == hour)
    assert at_hour == ["AVAX", "BTC", "ETH", "SOL"] and len(got) == 502 and calls == [0, hour]
    #: read on later (a read older than the trade's end): from the newest row's UTC day, nothing counted twice
    day = hour // 86_400_000 * 86_400_000
    assert json.loads((tmp_path / tr.FUNDING_FILE).read_text())["next_ms"] == day
    again = tr.funding(tmp_path, "0xabc", until_ms=hour + 5000, now_ms=hour + 9000, read=read)
    assert len(again) == 502 and calls == [0, hour, day]


# -- ONE R FOR ONE TRADE (pre-order review PRD, revision 4, slice 0; coherence audit of 2026-12-18, point 2) -----------
#: The R a closed trade shows on the Trade journal and on its asset's History is the R the history judged
#: (`insights.judge`, kept in the account's record), the one « Your <coin> trades » sums. Before, the Journal and History
#: divided the net by the risk the app recorded at the press (planned quantity × |limit − stop|) and a trade made outside
#: the app had an R in the tile and none in History.

R_CLOSED = 1_796_169_600_000                                  # 2026-12-02 00:00 UTC


def _trip(coin, closed_ms, net, side="Long"):
    """A closed round trip as the Journal lists it (`history_figures.netted`)."""
    return {"coin": coin, "side": side, "closed_ms": closed_ms, "opened_ms": closed_ms - 30 * HOUR, "net": D(net),
            "fees": D("1.20"), "size": D("2"), "entry": D("100"), "exit": D("94")}


def _record(*rows):
    """The account's record as the history pass keeps its trades (`insights.kept_trades`)."""
    return json.loads(json.dumps({"last": {"status": I.COMPLETE}, "trades": [
        {"k": f"{c}@{ms - 30 * HOUR}-{ms}", "coin": c, "side": "Long", "closed_ms": ms, "net": net, "stop": stop, "r": r}
        for c, ms, net, stop, r in rows]}))


#: ETH: an app trade filled worse than its limit — its record's planned risk $10 (−1.2 R), the history judged −1.50 R
#: on the filled quantity at the average entry; SOL: made outside the app — no record of the app, judged +0.80 R; BTC:
#: an app trade the history judged « without a stop » (its stop at break even): no R, whatever its planned risk
R_ETH, R_SOL, R_BTC = (_trip("ETH", R_CLOSED, "-12.00"), _trip("SOL", R_CLOSED + HOUR, "8.00"),
                       _trip("BTC", R_CLOSED + 2 * HOUR, "-3.00"))
R_NUMBERS = [("ETH", R_CLOSED, 4, None, D("10")), ("BTC", R_CLOSED + 2 * HOUR, 5, None, D("6"))]
R_REC = _record(("ETH", R_CLOSED, "-12.00", I.STOP_KNOWN, "-1.50"),
                ("SOL", R_CLOSED + HOUR, "8.00", I.STOP_KNOWN, "0.80"),
                ("BTC", R_CLOSED + 2 * HOUR, "-3.00", I.WITHOUT_STOP, None))


def _journal_r(html: str, coin: str) -> str:
    """The R cell of `coin`'s row of the Journal's table."""
    from openinterests.app import ui
    row = next(r for r in re.findall(r'<div class="jnr".*?</div>', html) if f'href="{ui.asset_href(coin)}?closed=' in r)
    return re.findall(r'<span role="cell" class="rr[^"]*">([^<]*)</span></div>$', row)[0]


def test_a_closed_trade_has_the_r_the_history_judged_on_the_journal_on_its_history_and_in_its_tile():
    trades = pf.judged([R_ETH, R_SOL, R_BTC], R_REC)
    html = pf.journal_body(trades, R_NUMBERS)
    assert _journal_r(html, "ETH") == "−1.50R"                  # never −1.20R, the planned risk's
    assert _journal_r(html, "SOL") == "+0.80R"                  # outside the app: its R all the same
    assert _journal_r(html, "BTC") == "No stop"                       # judged without a stop: none
    for coin, want in (("ETH", "-1.50"), ("SOL", "0.80")):
        [row] = asset_page.history_rows(trades, R_NUMBERS, coin)
        assert row["r"] == r_text(D(want))
        assert pf._r_text(D(want)) in Y.asset_tile(R_REC, coin)
    [row] = asset_page.history_rows(trades, R_NUMBERS, "BTC")
    assert row["r"] == "—"


def test_a_trade_the_history_has_not_judged_yet_keeps_the_r_its_record_of_the_app_says():
    """Closed since the history's last pass (the record holds other trades), its stops not read by that pass (« not
    read »: not judged), or no record: its row says the R the app recorded until a pass judges it."""
    since = pf.judged([R_ETH, R_SOL], _record(("SOL", R_CLOSED + HOUR, "8.00", I.STOP_KNOWN, "0.80")))
    assert _journal_r(pf.journal_body(since, R_NUMBERS), "ETH") == "−1.20R"
    assert _journal_r(pf.journal_body(since, R_NUMBERS), "SOL") == "+0.80R"
    unread = pf.judged([R_ETH, R_SOL], _record(("ETH", R_CLOSED, "-12.00", I.NOT_READ, None),
                                               ("SOL", R_CLOSED + HOUR, "8.00", I.NOT_READ, None)))
    assert _journal_r(pf.journal_body(unread, R_NUMBERS), "ETH") == "−1.20R"
    assert _journal_r(pf.journal_body(unread, R_NUMBERS), "SOL") == "N/A"
    assert pf.judged([R_ETH], None) == [R_ETH]


def test_portfolio_s_journal_is_served_with_the_record_s_judgment(monkeypatch):
    """The Journal served (`scope`, then `journal_body(TRADES)`) reads the account's record: the wiring, not the
    function alone."""
    monkeypatch.setattr(pf, "reads", lambda *a, **k: {"portfolio": None, "fills": {"rows": []}, "funding": [],
                                                      "spot": None, "state": None})
    monkeypatch.setattr(pf, "record_of", lambda *a, **k: R_REC)
    monkeypatch.setattr(hf, "netted", lambda fills, funding: [R_ETH, R_SOL, R_BTC])
    with pf.scope("/nowhere", "0xabc", now_ms=R_CLOSED + 3 * HOUR):
        html = pf.journal_body(pf.TRADES, R_NUMBERS)
    assert _journal_r(html, "ETH") == "−1.50R" and _journal_r(html, "SOL") == "+0.80R"


def test_a_closed_trade_s_r_on_the_journal_and_its_history_is_judge_s_on_the_same_fills(tmp_path, monkeypatch):
    """End to end: the history pass judges the trade (`insights.stops`, `judge`) and keeps it (`kept_trades`); the asset's
    History, read from the account's folder (`closed_of`), and the Journal show that R — the app's planned risk ($10:
    2 ETH limit at 99.50, stop 94.50; filled at 100) never."""
    from openinterests.account import history as account_history
    from openinterests.app import trades as tr
    monkeypatch.setattr(account_history, "folder", lambda root, net: tmp_path)
    fills = [{"coin": "ETH", "time": R_CLOSED - HOUR, "side": "B", "sz": "2", "startPosition": "0", "px": "100",
              "closedPnl": "0", "fee": "0.5", "dir": "Open Long", "tid": 1, "oid": 1},
             {"coin": "ETH", "time": R_CLOSED, "side": "A", "sz": "2", "startPosition": "2", "px": "94",
              "closedPnl": "-12", "fee": "0.5", "dir": "Close Long", "tid": 2, "oid": 2}]
    judged = I.trades_of(fills, [])
    records = {"x": {"coin": "ETH", "exit_ms": R_CLOSED, "long": True, "stop": "94.50", "at": R_CLOSED - HOUR - 1}}
    assert I.stops(judged, records, [])
    [want] = [t["r"] for t in judged]
    assert want == D("-1.18")                               # −13 ÷ (2 × |100 − 94.50|), never −13 ÷ 10
    (tmp_path / account_history.FILLS_FILE).write_text(json.dumps({"rows": fills, "read_at_ms": R_CLOSED}))
    (tmp_path / "portfolio").mkdir()
    (tmp_path / "portfolio" / tr.FUNDING_FILE).write_text(json.dumps({"rows": [], "next_ms": R_CLOSED,
                                                                        "read_at_ms": R_CLOSED}))
    (tmp_path / I.FILE).write_text(json.dumps({"last": {"status": I.COMPLETE}, "trades": I.kept_trades(judged)}))
    trips, _numbers = asset_page.closed_of(tmp_path, "ETH", "testnet")
    [row] = asset_page.history_rows(trips, R_NUMBERS, "ETH")
    assert row["r"] == r_text(want)
    assert _journal_r(pf.journal_body(trips, R_NUMBERS), "ETH") == pf._r_text(want)
