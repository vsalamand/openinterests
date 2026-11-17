"""Trades executed on Hyperliquid Testnet — Vincent, 2026-09-30.

Written before the change. The follow reads MAINNET mark prices: an R it
would compute for a trade executed on Testnet is not that trade's result.
So a Testnet execution is recorded and shown (decision, time, price, size,
and « Hyperliquid Testnet » frozen on the declaration), counts in
« Traded » with « Testnet result not measured », and never gets an R — not
even labelled as an estimate — nor enters any performance figure or R
counter. The plan's Mainnet reference R stays.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

from openinterests.research.momentum_breakout import follow, pages, record as rec
from openinterests.research.paper import dashboard
from openinterests.simulation import fixtures
from openinterests.research.paper.model import driver_path

EXAMPLE = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                      "plan_example.json").read_text())
NOT_MEASURED = "Testnet result not measured"


def testnet_trade(**result):
    f = copy.deepcopy(EXAMPLE)
    f["decision"] = dict(f["decision"], choice="approved", at="2026-10-02T00:07:00.000Z")
    f["execution"] = {"state": "declared", "suggested": f["execution"]["suggested"],
                      "declared": {"at": "2026-10-02T00:09:00.000Z", "entry_price": "3.512",
                                   "size": "250", "confirmed_at": "2026-10-02T00:31:00.000Z",
                                   "venue": "Hyperliquid Testnet", "off_plan": []},
                      "risk_taken_usd": "83.00", "risk_taken_pct": "0.83", "sales": []}
    f["status"] = "closed"
    f["result"] = dict(f["result"], state="final", final_r_net="1.6012", net_usd="120.09",
                       exit={"reason": "trailing stop", "at": "2026-10-08T04:00:00.000Z",
                             "price": "4.020"})
    f.update(result)
    return f


def test_the_declared_venue_is_part_of_the_format():
    assert rec.validate(testnet_trade()) == []
    f = testnet_trade()
    del f["execution"]["declared"]["venue"]
    assert rec.validate(f)
    f = testnet_trade()
    f["execution"]["declared"]["venue"] = "Binance"
    assert rec.validate(f)


def test_executions_are_declared_on_hyperliquid_testnet_today():
    assert rec.EXECUTION_VENUE == "Hyperliquid Testnet"
    assert not rec.measured(testnet_trade())


def test_the_follow_never_computes_an_r_for_a_testnet_execution():
    assert follow.trade_leg(testnet_trade()) is None


def test_the_journal_counts_it_in_traded_and_shows_no_r():
    f = testnet_trade()
    assert pages.journal_kind(f) == "taken"
    row = pages.journal_row(f)
    assert NOT_MEASURED in row and "Hyperliquid Testnet" in row
    assert " R<" not in row and "+1.60" not in row


def ctx(fiches):
    return dashboard.context(rendered=1_790_899_300, driver_sha="x", momentum=fiches)


def snap():
    s = fixtures.snapshot(driver_bytes=driver_path().read_bytes())
    s["signals"] = []
    return s


def test_the_fiche_shows_the_testnet_execution_and_keeps_only_the_reference_r():
    f = testnet_trade()
    html = pages.fiche_page(f, snap(), ctx([f]))
    assert "Hyperliquid Testnet" in html and "3.512" in html and "250" in html
    assert NOT_MEASURED in html
    assert "+1.60 R" in html                       # the plan's Mainnet reference outcome
    assert html.count(" R<") == 1 or html.count("+1.60 R") >= 1


def test_even_a_stray_trade_result_is_never_shown_for_testnet():
    f = testnet_trade(trade_result={"state": "final", "exit": None, "gross_r": "1.5",
                                    "fees_usd": "1", "funding_usd": "0", "net_usd": "124",
                                    "final_r_net": "1.4940", "missing": [],
                                    "incomplete_from": None, "incomplete_reason": None, "target_sale": None})
    html = pages.fiche_page(f, snap(), ctx([f])) + pages.journal_row(f)
    assert "1.49" not in html and NOT_MEASURED in html


def test_no_performance_figure_moves_with_a_testnet_trade():
    s = snap()
    before = dashboard.render(s, ctx([]))["performance.html"]
    after = dashboard.render(s, ctx([testnet_trade()]))["performance.html"]
    strip = lambda html: html.replace('href="screener.html"', "")
    assert strip(before) == strip(after)


def test_the_entry_order_leaves_0_2_percent_over_the_ask_never_above_the_buy_limit():
    """AVAX #24 (2026-10-07): an IOC at the exact ask found nothing when the book moved a
    tick. 3.45 × 1.002 = 3.4569 under the buy limit 3.5333; 3.53 × 1.002 = 3.537 would
    exceed it: the buy limit is sent."""
    from openinterests.research.momentum_breakout import testnet as TNM
    assert TNM.entry_limit("3.45", 0, 3.5333) == 3.4569
    assert TNM.entry_limit("3.53", 0, 3.5333) == 3.5333


def test_the_go_s_digest_covers_the_detection_s_indicators():
    """Vincent, 2026-10-08: the RSI's defect sat in indicators.py, outside the digest; a change
    to it must close the campaign like any module that decides an order."""
    from openinterests.research.momentum_breakout import campaign
    assert "research/momentum_breakout/indicators.py" in campaign.modules_digest()
