"""THE HISTORY INSIGHTS ON VINCENT'S KEPT MAINNET DATA (epic history report, S1: HR-REQ-27, HR-REQ-28; OKR-1). His
account 0x2e50…6ba7's fills, funding and order history, read from Hyperliquid on 2026-12-16, and its product journal
(`journal.json`, read only from the Mainnet machine), kept in the private reviews repository — never in this public one
(`epic-history-report/kept/`). Skipped, with its reason, only where that clone is absent (CI); present but incomplete,
it fails."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

from openinterests.account import insights as I
from openinterests.app import history_figures as hf

ACCOUNT = "0x2e50af7fca1a68c990c8292b3ef8155ec76c6ba7"
REVIEWS = Path.home() / ".cache" / "openinterests" / "reviews-repo"
KEPT = REVIEWS / "bmad" / "initiative-trading-agent" / "tickets" / "epic-history-report" / "kept"
#: THE JOURNAL'S CLOSES THE MATCH COVERS, UTC days included
FROM_MS = int(datetime(2026, 11, 25, tzinfo=timezone.utc).timestamp() * 1000)
TO_MS = int(datetime(2026, 12, 12, tzinfo=timezone.utc).timestamp() * 1000) - 1

pytestmark = pytest.mark.skipif(not REVIEWS.is_dir(), reason=f"the private reviews clone is absent ({REVIEWS}): "
                                                              "Vincent's kept Mainnet data is read on his Mac only")


def _kept(name: str):
    path = KEPT / f"{name}-{ACCOUNT}.json"
    assert path.is_file(), f"the reviews clone is present but {path.name} is missing from {KEPT}"
    return json.loads(path.read_text())


@pytest.fixture(scope="module")
def kept():
    fills, funding, orders = (_kept(n)["rows"] for n in ("fills", "funding", "historical-orders"))
    journal = _kept("journal")["trades"]
    assert fills and funding and orders and journal, "a kept read is empty"
    trades = I.trades_of(fills, funding)
    assert I.stops(trades, journal, orders), "both stop sources read"
    return {"fills": fills, "funding": funding, "journal": journal, "trades": trades}


def test_each_product_trade_has_the_journal_s_r_to_a_hundredth_and_they_sum_to_minus_3_57(kept):
    """HR-REQ-27: the 21 trades of the product closed 2026-11-25 to 2026-12-11, each matched on its market and its last
    exit fill, carry the journal's `r_net` within 0.01 R; their R, each rounded to 0.01, sum to −3.57 R."""
    records = [r for r in kept["journal"].values()
               if r.get("status") == "reconciled" and FROM_MS <= int(r["exit_ms"]) <= TO_MS]
    assert len(records) == 21
    mismatches, total = [], D(0)
    for r in sorted(records, key=lambda r: int(r["exit_ms"])):
        found = [t for t in kept["trades"] if t["coin"] == r["coin"] and t["closed_ms"] == int(r["exit_ms"])]
        got = found[0]["r"] if found else None
        if got is None or abs(got - D(r["r_net"])) > D("0.01"):
            mismatches.append((r["coin"], r["exit_ms"], r["r_net"], got, found and found[0]["stop_status"]))
            continue
        total += got
    assert not mismatches, f"trades whose R is not the journal's: {mismatches}"
    assert total == D("-3.57")


def test_each_product_trade_s_funding_is_the_journal_s_unless_a_day_s_row_was_shared(kept):
    """The funding each trade is given, against the journal's (`funding_usd`, read hourly when the trade ended): to the
    cent, but where Hyperliquid has since compacted a day the market was held by several positions into one row
    (`funding_shared`: split by the size held, each hour's payment no longer served)."""
    off = []
    for r in kept["journal"].values():
        if r.get("status") != "reconciled":
            continue
        [t] = [t for t in kept["trades"] if t["coin"] == r["coin"] and t["closed_ms"] == int(r["exit_ms"])]
        if abs(t["funding"] - D(r["funding_usd"])) >= D("0.005"):
            off.append((r["coin"], r["exit_ms"], r["funding_usd"], str(t["funding"]), t["funding_shared"]))
    assert all(shared for *_x, shared in off), f"funding not the journal's, no shared day to explain it: {off}"
    assert len(off) <= 1, off                           # ZEC of 2026-12-02/03: five ZEC positions on 2026-12-03


def test_the_dollars_of_the_reads_are_the_trades_and_each_named_gap(kept):
    """HR-REQ-28, over the whole of the reads (the period 2026-11-25 to 2026-12-11 within): Σ closedPnl − Σ fee + Σ
    funding — Hyperliquid's own Trades, Fees and Funding — equal the trades' nets plus the positions cut at the start,
    those still open, spot, and the funding outside every trade, to the cent. The funding's part holds by construction
    (outside = all − the trades'); what each trade is given is checked against the journal above."""
    fills, rows, trades = kept["fills"], kept["funding"], kept["trades"]
    read = sum((D(x["closedPnl"]) - D(x["fee"]) for x in fills), D(0)) \
        + sum((D(e["delta"]["usdc"]) for e in rows if e["delta"].get("type", "funding") == "funding"), D(0))
    gaps = hf.left_out(fills)
    named = {"trades": sum((t["net_usd"] for t in trades), D(0)),
             "cut": sum(gaps["cut"].values(), D(0)), "open": sum(gaps["open"].values(), D(0)), "spot": gaps["spot"],
             "funding outside trades": sum((D(e["delta"]["usdc"]) for e in rows), D(0))
             - sum((t["funding"] for t in trades), D(0))}
    residual = read - sum(named.values(), D(0))
    assert abs(residual) < D("0.01"), (read, {k: str(v.quantize(D("0.000001"))) for k, v in named.items()}, residual)
    #: THE FILLS ALONE: every closedPnl and fee in a trade, a cut, an open position or spot — none lost, none twice
    fills_only = sum((D(x["closedPnl"]) - D(x["fee"]) for x in fills), D(0))
    assert abs(fills_only - sum((t["net"] for t in trades), D(0)) - named["cut"] - named["open"] - named["spot"]) \
        < D("0.01")
