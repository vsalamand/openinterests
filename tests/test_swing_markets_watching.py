"""MARKETS' « WATCHING » — LOT 5 (swing trader experience mandate §2, §7.8, D3): under the tradable plans, exactly the
engine's armed configurations of the versions in service — consumed, out of their wait or another version's are
not —, each with its strategy and units, what it waits for and its candles left, its invalidation; by open interest."""
from __future__ import annotations

import json

from openinterests.research.momentum_breakout import pages, ui
from openinterests.research.strategies import armed

H = 3_600_000
NOW = 1_791_000_000_000 // (4 * H) * (4 * H)


def doc(**over):
    d = {"id": "pullback", "name": "Pullback in a trend", "version": 2,
         "selection": {"criteria": [{"element": "m.breakout_high", "role": "entry", "comparison": "closes_above",
                                     "values": [], "params": {"n": "6"}}]},
         "result": {"composition": {
        "direction": "long", "configuration": {"kind": "structure", "timeframe": "4h",
                                               "invalidation": [{"close": "below", "of": "ema", "n": "50"}]},
        "entry": {"kind": "trigger", "timeframe": "1h", "wait": "6"}}}}
    d.update(over)
    return d


def armed_file(root, d, markets, version=None):
    p = root / "recommendations" / armed.DIR / f"{d['id']}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"version": version or d["version"], "markets": markets, "pending": {}}))


def test_the_rows_are_exactly_the_armed_configurations_and_markets_reads_them_within_their_wait(tmp_path, monkeypatch):
    d = doc()
    monkeypatch.setattr(armed.cf, "read", lambda x: {"configuration": x["result"]["composition"]["configuration"],
                                                     "entry": x["result"]["composition"]["entry"], "invalidates": True})
    armed_file(tmp_path, d, {
        "AAVE": {"id": "a", "confirmed_ms": NOW - 4 * H, "until_ms": NOW + 20 * H, "consumed": False},
        "SUI": {"id": "s", "confirmed_ms": NOW - 4 * H, "until_ms": NOW + 20 * H, "consumed": True},
        "DOGE": {"id": "d", "confirmed_ms": NOW - 24 * H, "until_ms": NOW, "consumed": False}})
    assert armed.invalidation_words(d) == ["4H close under C", "4H close below EMA 50"]
    assert armed.watching(tmp_path, [doc(version=3)]) == []               # another version's file: none
    armed.write_view(tmp_path, [d])
    #: the pages read the engine's view, never a strategy document; out of its wait, a row is not shown
    got = pages._watching(tmp_path, NOW)
    assert [(w["coin"], w["strategy"], w["pair"], w["waits"], w["left"], w["invalidation"]) for w in got] == [
        ("AAVE", "Pullback in a trend", "4H → 1H", "1H close above the high of the 6 candles before",
         "5 4H candles left", ["4H close under C", "4H close below EMA 50"])]
    assert pages._watching(tmp_path, NOW + 20 * H) == []
    assert pages._watching(tmp_path / "none", NOW) == []


def test_the_section_reads_under_the_plans_by_open_interest_and_nothing_when_nothing_is_armed():
    rows = [{"coin": c, "strategy": "Pullback in a trend", "pair": "4H → 1H",
             "waits": "1H close above the high of the 6 candles before", "left": "2 4H candles left",
             "invalidation": ["4H close under C", "4H close below EMA 50"]} for c in ("SUI", "AAVE")]
    ctx = {"AAVE": ["1000", "200", "0", "0", "0"], "SUI": ["100", "3", "0", "0", "0"]}
    html = ui.watching_section(rows, ctx)
    assert html.index('data-coin="AAVE"') < html.index('data-coin="SUI"')
    assert "Watching · waiting for the entry" in html and "1H close above the high of the 6 candles before · 2 4H candles left" in html
    assert "Invalid on a 4H close under C or a 4H close below EMA 50" in html and "Pullback in a trend · 4H → 1H" in html
    assert ui.watching_section([], ctx) == ""
