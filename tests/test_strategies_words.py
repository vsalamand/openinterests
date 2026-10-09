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
                   ("Pullback in an uptrend (A–B–C)", "4h", "A‑B‑C confirmed"), ("24h change", "4h", "≤ +30 %"),
                   ("7-day change", "4h", "≤ +60 %"), ("Open interest", "read", "higher than 72 h before"),
                   ("Funding", "read", "under 0.01 %/h (≈ 87.6 % a year, indicative)")]
    assert w.universe(v4) == ("24h volume", "read", "over $5M · every Hyperliquid market")
    assert w.result(v4) == ("Stop one step under C · Target the nearest credible level at least 2 % above B · "
                            "maximum buy price leaves 2R · valid 48 h · all sold at the Target · no trailing stop")
    assert w.risk(v4, capital="500") == ("Base reference amount $500 · 1 % per plan at the maximum buy price · "
                                          "stop at most 10 % · 6 plans per detection (until 2026-10-08) · caps 1.5 % / 3 % alert only")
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


def test_a_verdict_s_value_reads_as_the_mock_ups_write_it():
    """AVAX's values at 2026-10-07 12:00 UTC, as the preview of mock-up screen 8 shows them."""
    m = "−"
    for element, value, shown in [
            ("universe", "23238105.9788600057", "$23.2M"), ("universe", "310000", "$310k"),
            ("universe", "1234567890", "$1.23B"), ("daily.rsi", "68.91815842912677485271759444", "68.9"),
            ("daily.adx", "45.05022772905801630300346297", "45.1"),
            ("4h.change_24h", "-0.0386397412361220386397412361", f"{m}3.9 %"),
            ("daily.change_7d", "0.0144", "+1.4 %"), ("daily.change_24h", "0.0001", "0.0 %"),
            ("daily.close_vs_ema", "11.615 vs 9.16193", "11.615 › EMA 9.162"),
            ("daily.close_vs_ema", "0.093699 vs 0.0884183", "0.093699 › EMA 0.088418"),
            ("daily.close_vs_ema", "9 vs 9.6", "9 ‹ EMA 10"),
            ("ctx.oi_vs_72h", "4150102.8199999998 vs 3780470.7999999998", "4.15M › 3.78M (+9.8 %)"),
            ("ctx.oi_vs_24h", "3000 vs 4000", f"3.00k ‹ 4.00k ({m}25.0 %)"),
            ("ctx.funding", "0.0000125", "0.00125 %/h (≈ 11 % a year, indicative)"), ("daily.relative_strength_7d", "ETH", "beats ETH"),
            ("daily.relative_strength_24h_7d", "none", "beats none"),
            ("daily.close_above_20d_high", "12.30", "20-day high 12.3"), ("daily.body", "0.6249", "62 % of the range"),
            ("level.key", "10.997 vs 12.019", "10.997 ‹ 12.019"), ("level.key", "12.5 vs 12.019", "12.5 › 12.019"),
            ("level.key", "12.019 vs 12.019", "12.019 = 12.019"),
            ("4h.structure_abc", "A 10.8 · B 11.74 · C 10.934", "A 10.8 · B 11.74 · C 10.934"),
            ("4h.structure_abc", None, "none")]:
        assert w.shown(element, value) == shown, element
