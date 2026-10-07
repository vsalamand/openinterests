"""A STRATEGY IN THE EDITOR'S WORDS (mock-ups 10-strategy-editor, screens 2 and 13): each
criterion's label, timeframe and rule; the result and the risk in one sentence; the diff
of two versions criterion by criterion."""
from __future__ import annotations

import copy

from openinterests.research.strategies import momentum
from openinterests.research.strategies import words as w


def test_v4_reads_as_the_mock_up_s_version_screen():
    v4 = momentum.version(4)
    got = [w.criterion(c) for c in v4["selection"]["criteria"]]
    assert got == [("Trend", "Daily", "close above EMA 50"), ("RSI 14", "Daily", "55 to 75"),
                   ("ADX 14", "Daily", "over 22"), ("Strength", "Daily", "7-day change beats BTC or ETH"),
                   ("Structure", "4h", "A‑B‑C confirmed"), ("24h change", "4h", "≤ +30 %"),
                   ("7-day change", "4h", "≤ +60 %"), ("Open interest", "read", "higher than 72 h before"),
                   ("Funding", "read", "under 0.01 %/h")]
    assert w.universe(v4) == ("24h volume", "read", "over $5M · every Hyperliquid market")
    assert w.result(v4) == ("Stop one step under C · Target the nearest credible level at least 2 % above B · "
                            "buy limit leaves 2R · valid 48 h · all sold at the Target · no trailing stop")
    assert w.risk(v4, capital="500") == ("Base reference amount $500 · 1 % per plan at the buy limit · "
                                          "stop at most 10 % · 6 plans per detection · caps 1.5 % / 3 % alert only")
    assert w.KINDS[v4["result"]["kind"]] == "Plan · 4h structure long"


def test_the_kept_versions_read_too():
    v1 = momentum.version(1)
    got = {w.criterion(c) for c in v1["selection"]["criteria"]}
    assert ("Market cap", "CoinGecko", "over $50M") in got
    assert ("24h change", "Daily", "+8 % to +30 %") in got and ("Candle body", "Daily", "≥ 60 %") in got
    assert w.universe(v1)[2] == "over $5M · Hyperliquid's own market"
    assert w.result(momentum.version(3)).endswith("a third sold at the Target · trailing from +2R")
    assert "at least" not in w.result(momentum.version(3))


def test_the_diff_v3_to_v4_is_the_result_only():
    rows = w.diff(momentum.version(3), momentum.version(4))
    changed = [r for r in rows if r["change"] != "same"]
    assert [r["label"] for r in changed] == ["Result"]
    assert "at least 2 % above B" in changed[0]["after"] and "at least" not in changed[0]["before"]


def test_the_diff_names_a_changed_band_an_added_and_a_removed_criterion():
    v4 = momentum.version(4)
    v5 = copy.deepcopy(v4)
    v5["selection"]["criteria"][1]["values"] = ["50", "75"]
    v5["selection"]["criteria"].append({"element": "ctx.oi_vs_24h", "params": {}, "comparison": "rising", "values": []})
    del v5["selection"]["criteria"][2]                                   # ADX
    rows = {r["label"]: r for r in w.diff(v4, v5) if r["change"] != "same"}
    assert rows["RSI 14"] == {"change": "changed", "label": "RSI 14", "where": "Daily",
                              "before": "55 to 75", "after": "50 to 75"}
    assert rows["ADX 14"]["change"] == "removed" and rows["Open interest"]["change"] == "added"
