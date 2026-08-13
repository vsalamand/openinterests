"""The Hyperliquid flow collector — driven with fakes, no network, no clock.

The tests that matter assert it cannot write a number it did not earn:
an open bucket is never flushed, a re-run never duplicates a bucket, and
the instrument list comes from the shared declaration rather than a
second copy.
"""
import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))

spec = importlib.util.spec_from_file_location(
    "hlflow_collect", REPO / "deploy" / "hlflow_collect.py")
col = importlib.util.module_from_spec(spec)
spec.loader.exec_module(col)

from openinterests.intraday import instruments   # noqa: E402

T0 = 1_786_641_300


def _poster(trades, counts=None):
    """A fake HL: recentTrades returns `trades`, candleSnapshot the
    venue's own counts."""
    def post(_url, body):
        if body.get("type") == "recentTrades":
            return trades
        if body.get("type") == "candleSnapshot":
            return [{"t": w * 1000, "n": n} for w, n in (counts or {}).items()]
        raise AssertionError(body)
    return post


def _t(tid, side="B", sz=1.0, offset=0):
    return {"tid": tid, "side": side, "sz": str(sz),
            "time": (T0 + offset) * 1000}


def test_the_instrument_list_is_the_shared_declaration():
    """A second list is the twin that drifts the day an instrument is
    added — and it would drift SILENTLY, collecting nothing for a market
    the scan is already trading."""
    expected = {n for n, v in instruments.VENUE_OF.items()
                if v == "hyperliquid"}
    assert set(col._coins()) == expected
    assert expected                      # and it is not empty


def test_an_open_bucket_is_never_flushed(tmp_path, monkeypatch):
    """A bucket still filling would be written at partial coverage and
    never revisited — the resume logic never re-reads a written row, so
    a false low reading would be baked in for good."""
    monkeypatch.setattr(col, "REPO", tmp_path)
    acc = {T0: {"v": 1.0, "tb": 1.0, "seen": 1, "tids": {1}}}
    # `now` sits INSIDE the bucket: nothing may be written.
    assert col.flush("xyz:GOLD", acc, _poster([], {}), T0 + 100) == 0
    assert acc                            # and it is kept for later
    # Once the bucket has closed it is written.
    assert col.flush("xyz:GOLD", acc, _poster([], {T0: 1}), T0 + 400) == 1


def test_a_rerun_never_duplicates_a_bucket(tmp_path, monkeypatch):
    monkeypatch.setattr(col, "REPO", tmp_path)
    poster = _poster([], {T0: 1})
    for _ in range(2):
        acc = {T0: {"v": 1.0, "tb": 1.0, "seen": 1, "tids": {1}}}
        col.flush("xyz:GOLD", acc, poster, T0 + 400)
    lines = col.path_for("xyz:GOLD").read_text().strip().splitlines()
    assert len(lines) == 1


def test_a_thin_bucket_is_written_WITHOUT_its_split(tmp_path, monkeypatch):
    """The whole point of the collector: it records what it saw and
    refuses to publish a delta it cannot stand behind. The row still
    exists — the absence has to be visible, not silent."""
    monkeypatch.setattr(col, "REPO", tmp_path)
    acc = {T0: {"v": 10.0, "tb": 6.0, "seen": 10, "tids": set(range(10))}}
    col.flush("BTC", acc, _poster([], {T0: 1444}), T0 + 400)
    row = json.loads(col.path_for("BTC").read_text().strip())
    assert "tb" not in row
    assert row["coverage"] < 0.01 and row["venue_trades"] == 1444


def test_the_loop_polls_every_instrument_and_survives_a_dead_one(tmp_path,
                                                                monkeypatch):
    """One instrument failing must not stop the others — the same rule
    the asset loop in the scan already follows."""
    monkeypatch.setattr(col, "REPO", tmp_path)
    calls = []

    def post(_url, body):
        if body.get("type") == "recentTrades":
            calls.append(body["coin"])
            if body["coin"] == "HYPE":
                raise RuntimeError("boom")
            return [_t(1)]
        return []

    ticks = iter([0, 0, 6, 12])
    said = []
    summary = col.collect(seconds=5, poll_s=0, poster=post,
                          now_fn=lambda: next(ticks, 99),
                          sleeper=lambda _s: None, out=said.append)
    assert set(calls) >= set(col._coins())
    assert any("HYPE" in s for s in said)
    assert summary["HYPE"]["polls"] == 0        # the failure is not a poll
    assert summary["xyz:GOLD"]["polls"] > 0


def test_the_flow_gate_opens_on_DATA_not_on_a_venue_name(tmp_path,
                                                         monkeypatch):
    """The collector is worthless if the gate stays keyed on the venue:
    the split would be collected and never read. It opens by itself as
    coverage improves, with no constant to flip."""
    spec2 = importlib.util.spec_from_file_location(
        "scan_gate", REPO / "scripts" / "intraday_scan.py")
    scan = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(scan)
    assert scan.has_taker_flow("BTC") is True            # venue serves it
    assert scan.has_taker_flow("xyz:GOLD") is False      # nothing collected
    covered = [{"t": 1, "tb": 1.0}, {"t": 2, "tb": 2.0}]
    assert scan.has_taker_flow("xyz:GOLD", covered) is True


def test_one_uncovered_bar_closes_the_gate_for_the_whole_day(tmp_path):
    """`detect22` reads taker volume as `float(tb or 0)`, so a single
    missing bar computes delta = -volume and injects ONE fabricated
    capitulation into a percentile drawn from real ones. A partial split
    is worse than none."""
    spec2 = importlib.util.spec_from_file_location(
        "scan_gate2", REPO / "scripts" / "intraday_scan.py")
    scan = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(scan)
    mixed = [{"t": 1, "tb": 1.0}, {"t": 2}, {"t": 3, "tb": 3.0}]
    assert scan.has_taker_flow("xyz:GOLD", mixed) is False
