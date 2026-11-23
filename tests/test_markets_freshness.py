"""MARKETS' FRESHNESS, READ ONLY (framing 67, compromise 1: the background's one ceiling slows the hourly pass — on
Testnet to 61 a minute while a signed asset page is open). What the pass wrote (`markets-facts.json`) says the age of
the newest and the oldest market's data and the coverage; samples taken over time say whether the lag is stable or
growing across passes. Run on the VPS before and while a signed asset page is open:
`python3 scripts/machine/markets_facts.py --freshness --every 300 --times 24`."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from openinterests.market import candles as cd
from openinterests.market import markets_facts as mf

H = 3_600_000
NOW = 1_800_000_000_000


def test_the_freshness_of_what_the_pass_wrote():
    doc = {"t_ms": NOW - H, "complete": False, "universe": 4, "pending": ["D"], "late": [],
           "at": {"A": NOW - 30_000, "B": NOW - H - 60_000, "C": NOW - 3 * H, "X": NOW - 10_000}}
    got = mf.freshness(doc, now_ms=NOW, listed=["A", "B", "C", "D"])
    assert got == {"pass_ms": NOW - H, "complete": False, "listed": 4, "with_data": 3, "coverage": 0.75, "fresh": 2,
                   "pending": 1, "late": 0, "newest_s": 30, "oldest_s": 3 * 3600}
    assert mf.freshness(doc, now_ms=NOW)["listed"] == 4 and mf.freshness({}, now_ms=NOW)["oldest_s"] is None


@pytest.mark.parametrize("lags,said", (
    ([3600, 3700, 3650], "stable"),
    ([3600, 4600, 5800], "growing"),
    ([7200, 5400, 3600], "shrinking"),
    ([3600], "one pass seen"),
))
def test_the_lag_across_passes_is_what_each_pass_caught_up_to(lags, said):
    """Per pass, the smallest age of its oldest market over the samples taken during it."""
    samples = []
    for i, lag in enumerate(lags):
        samples += [{"pass_ms": i * H, "oldest_s": lag + 900}, {"pass_ms": i * H, "oldest_s": lag}]
    assert mf.lag_trend(samples) == said


def _script():
    spec = importlib.util.spec_from_file_location(
        "markets_facts_script", Path(__file__).parents[1] / "scripts" / "machine" / "markets_facts.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_probe_says_a_line_a_sample_and_the_trend_writing_nothing(tmp_path, monkeypatch):
    """Its line: the pass, the coverage against the latest capture, the ages, the background's minute against its
    ceiling and whether a signed asset page is open, the pass's reads in the last hour; then the trend. Nothing
    written (the folder's files as they were)."""
    from openinterests.market import capture
    monkeypatch.setenv("OI_NETWORK", "testnet")
    now = NOW / 1000
    capture.append(tmp_path, {"t_ms": NOW - 60_000, "ctx": {c: ["1", "1", "1", "0", "1"] for c in "ABCD"},
                              "prev_day": {}})
    (tmp_path / mf.FILE).write_text(json.dumps({"t_ms": NOW - H, "complete": True, "universe": 4, "pending": [],
                                                "late": [], "at": {"A": NOW - 30_000, "B": NOW - 2 * H}}))
    reads = tmp_path / "reads"
    reads.mkdir()
    (reads / "window.json").write_text(json.dumps([[now - 10, 21, "markets-facts"], [now - 5, 20, "capture"],
                                                   [now - 5, 30, "pages"]]))
    day = __import__("time").strftime("%Y-%m-%d", __import__("time").gmtime(now))
    (reads / f"reads-{day}.jsonl").write_text("".join(json.dumps({"t": now - k * 60, "w": 21, "who": "markets-facts"})
                                                      + "\n" for k in range(70)))
    cd.touch_present(reads, now - 5)
    before = {p.name: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    said, clock = [], iter([now, now + 3600])
    assert _script().freshness(tmp_path, every=3600, times=2, clock=lambda: next(clock), sleep=lambda s: None,
                               say=said.append) == 0
    assert {p.name: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before
    first = said[0]
    for part in ("markets 2/4 with data (50%)", "newest 30 s", "oldest 2 h 00 min", f"background 41/{cd.BACKGROUND_SHARE['testnet'][1]} a minute",
                 "(signed asset page open)", "pass read 1260 in the last hour", "complete"):
        assert part in first, (part, first)
    assert said[-1] == "lag across passes: one pass seen" and len(said) == 3
