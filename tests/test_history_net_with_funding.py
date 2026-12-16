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
    (tmp_path / "portfolio" / tr.FUNDING_FILE).write_text(json.dumps({"rows": DOC["funding"], "next_ms": 0,
                                                                         "read_at_ms": 1}))
    trips = asset_page.closed_of(tmp_path, a["coin"], "testnet")[0]
    assert [t["net"] for t in trips] == [t["net"] for t in after if t["coin"] == a["coin"]]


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
    #: read on later: the last hour read again, nothing counted twice
    again = tr.funding(tmp_path, "0xabc", until_ms=hour + 10, now_ms=hour + 9000, read=read)
    assert len(again) == 502 and calls[-1] == hour
