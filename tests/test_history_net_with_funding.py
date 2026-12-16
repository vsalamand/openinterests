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
    head = re.search(r'<div class="jh">(.*?)</div>', html).group(1)
    assert f'<span class="rinfo">Net<button type="button" class="oii" aria-label="More" {TIP}>' in head
    assert pf._usd(a["net"], sign=True) in html and pf._usd(b["net"], sign=True) not in html


def test_trade_history_shows_the_same_net_under_p_and_l_and_its_i():
    _before, after, b, a = _paid()
    html = pf.trade_table(after, (), int(DOC["now"]))
    assert f'<span class="rinfo">P&amp;L<button type="button" class="oii" aria-label="More" {TIP}>' in html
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
    assert want in pf.journal_table(after, numbers)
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


def test_the_history_s_r_is_the_same_from_a_kept_hourly_read_and_a_fresh_day_read():
    """The R measure (Vincent, 2026-12-16: « maximiser le R »; story 1.2's replay read −5.19 R against the served −5.18 R):
    two positions of one market the same day, read hour by hour by the cache that kept them then, or as Hyperliquid's one
    row of that day by a fresh read — the same funding for each trade, so the same R."""
    fills = [{"coin": "ZEC", "time": DAY0 + 2 * HOUR + 600_000, "side": "B", "sz": "1", "startPosition": "0", "px": "100",
              "closedPnl": "0", "fee": "0", "dir": "Open Long", "tid": 1},
             {"coin": "ZEC", "time": DAY0 + 5 * HOUR + 600_000, "side": "A", "sz": "1", "startPosition": "1", "px": "101",
              "closedPnl": "1", "fee": "0", "dir": "Close Long", "tid": 2},
             {"coin": "ZEC", "time": DAY0 + 9 * HOUR + 600_000, "side": "B", "sz": "3", "startPosition": "0", "px": "100",
              "closedPnl": "0", "fee": "0", "dir": "Open Long", "tid": 3},
             {"coin": "ZEC", "time": DAY0 + 11 * HOUR + 600_000, "side": "A", "sz": "3", "startPosition": "3", "px": "99",
              "closedPnl": "-3", "fee": "0", "dir": "Close Long", "tid": 4},
             {"coin": "ZEC", "time": DAY0 + 30 * HOUR, "side": "B", "sz": "1", "startPosition": "0", "px": "100",
              "closedPnl": "0", "fee": "0", "dir": "Open Long", "tid": 5}]
    #: the hours paid: 03, 04, 05 for the first (1 held), 10, 11 for the second (3 held), each its own rate
    hourly = [_row(DAY0 + h * HOUR + 48, "ZEC", u) for h, u in ((3, "-0.01"), (4, "-0.05"), (5, "-0.02"),
                                                               (10, "-0.30"), (11, "-0.06"))]
    hourly.append(_row(DAY0 + 31 * HOUR + 48, "ZEC", "-0.04"))          # the next day's, still open: never compacted away
    day = [_day(DAY0, "ZEC", "-0.44", 5), hourly[-1]]
    kept_cache = [(t["closed_ms"], t["funding"]) for t in hf.rebuild(fills, hourly)]
    fresh = [(t["closed_ms"], t["funding"]) for t in hf.rebuild(fills, day)]
    assert kept_cache == fresh
    assert sum(f for _c, f in fresh) == D("-0.44")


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
    #: read on later (a read older than the trade's end): the last hour read again, nothing counted twice
    again = tr.funding(tmp_path, "0xabc", until_ms=hour + 5000, now_ms=hour + 9000, read=read)
    assert len(again) == 502 and calls == [0, hour, hour]
    assert json.loads((tmp_path / tr.FUNDING_FILE).read_text())["next_ms"] == hour
