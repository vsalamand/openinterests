"""MARKETS IN COLUMNS (manual trade process mandate, revision 6, §0quinquies.1 and .4, lot 0): every market of the
capture read by one function; each column ranked by its metric, highest or lowest first; a market whose value is not
read is undetermined — never shown, kept apart from a failure; the product's default set; each row its state."""
from __future__ import annotations

import re
from decimal import Decimal as D

from openinterests.research.momentum_breakout import columns, ui

#: [open interest (contracts), mark, oracle, hourly funding, 24h notional volume]
CAP = {"t_ms": 1_793_000_000_000, "ctx": {
    "BTC": ["30000", "100000", "100000", "0.0000125", "3000000000"],
    "SUI": ["90000000", "3.4475", "3.45", "-0.000008", "400000000"],
    "WIF": ["95000000", "0.815", "0.815", "-0.000021", "73000000"],
    "JUP": ["50000000", "0.495", "0.495", "-0.000003", "20000000"]},
    "prev_day": {"BTC": "98000", "SUI": "3.3", "WIF": "0.80"}}
BEFORE = {"BTC": ["29000", "99000", "99000", "0.00001", "2500000000"],
          "SUI": ["86000000", "3.3", "3.3", "-0.00001", "400000000"],
          "WIF": ["90000000", "0.8", "0.8", "-0.00002", "40000000"]}


def text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def test_each_fact_is_its_definition_on_the_capture():
    t = columns.facts(CAP, BEFORE)
    assert t["BTC"]["oi"] == D("30000") * D("100000")
    assert t["SUI"]["oi_change"] == (D("90000000") / D("86000000") - 1) * 100
    assert t["WIF"]["volume_change"] == (D("73000000") / D("40000000") - 1) * 100
    assert t["BTC"]["price_change"] == (D("100000") / D("98000") - 1) * 100
    assert t["SUI"]["funding"] == D("-0.000008")


def test_a_value_not_read_is_none_never_zero():
    t = columns.facts(CAP, BEFORE)
    #: JUP: no capture 24 hours before, no previous day price — its changes not read
    assert t["JUP"]["oi_change"] is None and t["JUP"]["volume_change"] is None and t["JUP"]["price_change"] is None
    #: the volume of 24 hours before unchanged: 0.0, a value read
    assert t["SUI"]["volume_change"] == 0
    assert columns.facts(CAP)["BTC"]["oi_change"] is None


def test_three_statuses_failed_apart_from_unknown():
    values = {"funding": D("-1"), "volume_change": None, "oi": D("5")}
    below0 = ("funding", lambda x: x < 0)
    at_least_50 = ("volume_change", lambda x: x >= 50)
    under_3 = ("oi", lambda x: x < 3)
    #: one condition read and failed decides, whatever is unread
    assert columns.status("oi", values, [below0, at_least_50, under_3]) == "failed"
    #: none failed, one unread: undetermined, never in
    assert columns.status("oi", values, [below0, at_least_50]) == "unknown"
    assert columns.status("oi", values, [below0]) == "in"
    #: the ranking value itself unread
    assert columns.status("volume_change", values) == "unknown"


def test_a_column_ranks_by_its_metric_both_ways_and_keeps_the_unread_apart():
    t = columns.facts(CAP, BEFORE)
    rows, unknown = columns.ranked(t, "volume_change", "highest")
    assert [c for c, _ in rows] == ["WIF", "BTC", "SUI"] and unknown == ["JUP"]
    rows, _ = columns.ranked(t, "funding", "lowest")
    assert [c for c, _ in rows] == ["WIF", "SUI", "JUP", "BTC"]


def test_the_default_set_open_interest_first_each_title_its_unit_and_window():
    page = columns.board(CAP, before=BEFORE, now_ms=CAP["t_ms"] + 139_000)
    heads = re.findall(r'<span class="ctn">([^<]+)</span>.*?(?:<button type="button" class="dd">([^<]*)<|<span class="grow">)',
                       page)
    assert [x[0] for x in heads] == ["Open interest $", "Volume %", "Open interest %", "Funding rate %"]
    assert [x[1] for x in heads] == ["", "24h", "24h", "%/yr"]
    #: Funding lowest first; the others highest first
    assert page.count('aria-label="Lowest first"') == 1 and page.count('aria-label="Highest first"') == 3
    assert "Updated " in page and '>2:41<' in page


def test_the_open_interest_column_lists_every_market_by_open_interest_its_share_under():
    page = columns.board(CAP, before=BEFORE)
    first = page.split('data-col="1"')[0]
    assert re.findall(r'data-coin="([^"]+)"', first) == ["BTC", "SUI", "WIF", "JUP"]
    assert "4 markets · Hyperliquid" in text(first)
    total = sum(D(v[0]) * D(v[1]) for v in CAP["ctx"].values())
    assert columns.pct(D("30000") * D("100000") / total * 100) in first


def test_figures_as_the_market_shows_them_no_space_before_percent():
    page = columns.board(CAP, before=BEFORE)
    funding = page.split('data-col="3"')[1]
    #: −0.000021 an hour × 8 760 × 100 = −18.4% a year, the minus spelled
    assert "−18.4%" in funding and not re.search(r"\d %", text(funding))
    volume = page.split('data-col="1"')[1].split('data-col="2"')[0]
    assert "↑ 82.5%" in volume and "$73.0M" in volume


def test_fifty_rows_at_most_the_count_beside():
    ctx = {f"C{i:03d}": [str(100 + i), "1", "1", "0.00001", "1000"] for i in range(60)}
    page = columns.board({"t_ms": 1, "ctx": ctx}, specs=({"metric": "oi", "order": "highest"},))
    assert page.count('class="row cr"') == 50 and "50 of 60 · Hyperliquid" in page


def test_each_row_its_state_as_a_tag_its_trade_page_and_its_live_price():
    page = columns.board(CAP, before=BEFORE, states={"SUI": "Limit", "WIF": "Short"}, hrefs={"SUI": "/trade/7-sui"})
    sui = re.search(r'<a class="row cr" href="/trade/7-sui" data-net="main" data-coin="SUI">.*?</a>', page).group(0)
    assert '<span class="stag">Limit</span>' in sui and '<div class="sub cp" data-px>$3.4475</div>' in sui
    assert '<span class="stag sh">Short</span>' in page
    assert '<div class="row cr" data-net="main" data-coin="BTC">' in page


def test_nothing_captured_a_placeholder_and_no_row():
    page = columns.board(None)
    assert 'class="row cr"' not in page and "oi-sk" in page and "Updated" not in page


def test_market_states_position_limit_and_the_account_s_own():
    long_ = {"instrument": "SUI", "status": "open", "direction": "long", "approval": {"number": 7},
             "execution": {"state": "entered"}}
    page = ui.market_states([long_], held={"BTC": {"size": D("-0.5")}})
    assert page[0]["BTC"] == "Short"


def test_markets_is_the_columns_wide_without_a_plan_a_scan_or_watching():
    files = ui.pages([], capture=CAP, now_ms=CAP["t_ms"], held={}, before=BEFORE)
    home = files["index.html"]
    assert '<div class="page wide">' in home and home.count('<section class="rd"') == 4
    for gone in ("Last scan", "Next scan", "Watching", "RR "):
        assert gone not in home
    assert files["screener.html"] == home
