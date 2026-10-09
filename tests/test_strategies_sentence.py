"""LOT 3 OF THE USABILITY MANDATE (§2.1): the strategy in one sentence — markets · when ·
direction · entry · stop · Target · size — written by the server from the document,
never by the page, on the builder and on the version pages."""
from __future__ import annotations

import copy

from openinterests.research.strategies import composition, momentum, words


def composed(**over):
    d = copy.deepcopy(momentum.version(6))
    d["selection"]["universe"] = {"markets": "all", "notional_24h_floor": "5000000"}
    d["selection"]["criteria"] = [
        {"element": "m.rsi", "params": {"window": "Daily", "n": "14"}, "comparison": "above", "values": ["70"]},
        {"element": "m.funding", "params": {"window": "now"}, "comparison": "below", "values": ["0.0001"], "enabled": False}]
    d["result"] = {"kind": "plan:composed", "template": {}, "composition": dict(composition.DEFAULTS, **over)}
    return d


def test_a_composed_long_reads_in_one_sentence():
    """Derived by hand from the exploration defaults: signal candle 4h, 1 % above its close,
    stop beyond it, Target 2 R, 1 % of the reference capital; the inactive funding is not said."""
    assert words.sentence(composed()) == (
        "Every Hyperliquid market over $5M · when RSI 14 over 70 (Daily) · Long · buy up to 1 % above "
        "the 4h signal candle's close · stop one step under the signal candle · Target 2 R · "
        "1 % of the reference capital at the worst allowed entry price")


def test_a_composed_short_says_its_side_everywhere():
    s = words.sentence(composed(direction="short", stop={"kind": "extreme_n", "n": "5"},
                                target={"kind": "level", "level": "prev_low", "period": "Weekly"}))
    assert " · Short · sell down to 1 % below the 4h signal candle's close · stop one step above the " \
           "highest high of the last 5 candles · Target the Weekly Previous Low · " in s


def test_momentum_reads_with_its_structure_and_its_target_rule():
    s = words.sentence(momentum.version(6), capital="500")
    assert s.startswith("Every Hyperliquid market over $5M · when Trend close above EMA 50 (Daily); RSI 14 55 to 75 (Daily); ")
    assert "Pullback in an uptrend (A–B–C) confirmed (4h)" in s and "A‑B‑C confirmed" not in s
    assert s.endswith(" · Long · a limit buy at Confirm, at most the maximum buy price · stop one step under C · "
                      "Target the nearest credible level at least 2 % above B · 1 % of the reference capital ($500) "
                      "at the worst allowed entry price")


def test_a_strategy_with_no_plan_says_what_it_does_instead():
    d = composed()
    d["result"] = {"kind": "watch", "template": {}}
    d["selection"]["criteria"] = []
    assert words.sentence(d) == "Every Hyperliquid market over $5M · no criterion yet · Watch"
    d["selection"]["universe"]["allow"] = ["BTC", "ETH"]
    assert words.sentence(d).startswith("BTC and ETH over $5M · ")


def test_the_sentence_is_in_the_words_the_builder_reads():
    assert words.of(composed())["sentence"] == words.sentence(composed())


def test_the_summary_reads_in_four_short_lines_the_conditions_listed_apart():
    """UX review 2026-10-09: the one-paragraph sentence is a wall for a real strategy — the same
    words in four lines (Markets · When · Trade · Size), the conditions counted and listed apart."""
    s = words.summary(momentum.version(6), capital="500")
    assert [x["label"] for x in s] == ["Markets", "When", "Trade", "Size"]
    assert s[0]["text"] == "Every Hyperliquid market over $5M"
    assert s[1]["text"] == "9 conditions, all passing" and len(s[1]["items"]) == 9
    assert s[1]["items"][0] == "Trend close above EMA 50 (Daily)"
    assert s[2]["text"].startswith("Long · a limit buy at Confirm")
    assert s[3]["text"] == "1 % of the reference capital ($500) at the worst allowed entry price"
    watch = composed(); watch["result"] = {"kind": "watch", "template": {}}; watch["selection"]["criteria"] = []
    assert [(x["label"], x["text"]) for x in words.summary(watch)] == [
        ("Markets", "Every Hyperliquid market over $5M"), ("When", "no criterion yet"), ("Trade", "Watch")]
    one = words.summary(composed())[1]
    assert one["text"] == "1 condition" and one["items"] == ["RSI 14 over 70 (Daily)"]
