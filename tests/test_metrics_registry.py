"""THE METRICS' REGISTRY (metrics mandate, revision 3, §1.1): every metric described in one place — name, family, sheet,
unit, venues, periods, frequency, estimated periods —; Markets' columns read it; a metric without a complete sheet is
refused."""
from __future__ import annotations

import copy

import pytest

from openinterests.research.momentum_breakout import columns
from openinterests.research.momentum_breakout import metrics as reg


def test_the_registry_holds_every_metric_with_a_complete_sheet_in_one_family():
    reg.check()
    listed = [m for f in reg.FAMILIES for m in f["metrics"]]
    assert sorted(listed) == sorted(reg.REGISTRY) and len(listed) == len(set(listed))
    assert [f["name"] for f in reg.FAMILIES] == ["Activity", "Price", "Positioning", "Flows", "Risk & liquidity"]
    for m, x in reg.REGISTRY.items():
        assert all(x.get(k) for k in ("name", "venue", "freq", "desc", "sheet")), m
    #: VOLUME PERPS $ IS ESTIMATED off 24h, Hyperliquid's own figure (§1.2)
    assert reg.REGISTRY["volume_usd"]["estimated"] == ("1h", "4h", "7d")


@pytest.mark.parametrize("field", ["sheet", "venue", "freq", "family", "desc"])
def test_a_metric_without_a_complete_sheet_is_refused(field):
    bad = copy.deepcopy(reg.REGISTRY)
    bad["rsi"][field] = ""
    with pytest.raises(ValueError, match="rsi"):
        reg.check(bad)


def test_a_family_listing_a_metric_that_is_not_its_own_is_refused():
    fams = copy.deepcopy(reg.FAMILIES)
    fams[0]["metrics"] = fams[0]["metrics"] + ("rsi",)
    with pytest.raises(ValueError):
        reg.check(reg.REGISTRY, fams)


def test_markets_columns_read_the_registry():
    """One place: the column's name, windows, description and venues are the registry's; a value the asset page
    alone shows (the book's depth) is no column."""
    assert set(columns.METRICS) == {m for m, x in reg.REGISTRY.items() if x.get("column", True)}
    assert "ob_depth" not in columns.METRICS
    for m, x in columns.METRICS.items():
        r = reg.REGISTRY[m]
        assert (x["name"], x["windows"], x["desc"], x["source"]) == (r["name"], r["windows"], r["desc"], r["source"])
        assert x["sources"] == r.get("sources", (r["source"],))
    #: THE EDITOR'S CHIPS UNDER THEIR FAMILY (lot C): Volume × with the activity metrics
    assert [m for m in reg.FAMILY["activity"]["metrics"]][:4] == ["oi", "volume_usd", "volume_spot", "volume_x"]
    assert columns.METRICS["volume_x"]["family"] == "activity" and columns.METRICS["oi_change"]["short"] == "OI"
