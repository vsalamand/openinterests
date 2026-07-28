from __future__ import annotations

import json
from pathlib import Path

from openinterests import levels_tracker as lt

# Snapshot at 12:00Z; 4h candles open on the 4h grid (t = open time, seconds).
SNAP = "2026-07-16T12:00Z"
T0 = 1784548800  # 2026-07-20 00:00Z (any aligned epoch works; only order matters)


def _read(up=65450, dn=63700, ts=SNAP):
    levels = []
    if up is not None:
        levels.append({"direction": "up", "trigger": {"value": up, "display": "x", "pointer": "p"}})
    if dn is not None:
        levels.append({"direction": "down", "trigger": {"value": dn, "display": "x", "pointer": "p"}})
    return {"meta": {"timestamp": ts}, "levels": levels}


def _candle(t, close, high=None, low=None):
    return {"t": t, "o": close, "h": high if high is not None else close,
            "l": low if low is not None else close, "c": close, "v": 1.0}


def _ts(offset_hours):
    return lt._parse_ts(SNAP) + offset_hours * 3600


def test_up_break_on_close_first_candle_wins():
    candles = [
        _candle(_ts(0), 65000),          # closes at +4h, below trigger
        _candle(_ts(4), 65600),          # closes at +8h ABOVE 65450 -> break
        _candle(_ts(8), 66000),
    ]
    rec = lt.evaluate(_read(), candles, until_ts=_ts(24))
    assert rec["outcome"] == "up_break"
    assert rec["break_close"] == 65600
    assert rec["follow_pct"] == round((66000 - 65600) / 65600 * 100, 2)


def test_wick_beyond_trigger_does_not_count():
    candles = [
        _candle(_ts(0), 65200, high=65900),   # wick over 65450, close below
        _candle(_ts(4), 65100),
    ]
    rec = lt.evaluate(_read(), candles, until_ts=_ts(24))
    assert rec["outcome"] == "range"
    assert rec["break_close"] is None and rec["follow_pct"] is None


def test_down_break_and_negative_follow():
    candles = [
        _candle(_ts(0), 63600),   # below 63700 -> down break
        _candle(_ts(4), 63000),
    ]
    rec = lt.evaluate(_read(), candles, until_ts=_ts(24))
    assert rec["outcome"] == "down_break"
    assert rec["break_close"] == 63600
    assert rec["follow_pct"] < 0  # continuation lower = negative signed move


def test_unclosed_last_candle_is_excluded():
    candles = [
        _candle(_ts(0), 65000),
        _candle(_ts(4), 65600),   # would break, but not yet closed at until_ts
    ]
    rec = lt.evaluate(_read(), candles, until_ts=_ts(6))  # +8h close not reached
    assert rec["outcome"] == "range"
    assert rec["candles_evaluated"] == 1


def test_candles_before_snapshot_are_ignored():
    candles = [
        _candle(_ts(-8), 66000),  # closed before the snapshot: not evaluated
        _candle(_ts(0), 65000),
    ]
    rec = lt.evaluate(_read(), candles, until_ts=_ts(24))
    assert rec["outcome"] == "range"


def test_no_closed_candles_returns_none():
    assert lt.evaluate(_read(), [], until_ts=_ts(24)) is None
    assert lt.evaluate(_read(), [_candle(_ts(0), 65000)], until_ts=_ts(2)) is None


def test_outcome_lines():
    up = {"up_trigger": 65450.0, "down_trigger": 63700.0, "outcome": "up_break",
          "break_close": 65600.0, "break_ts": "2026-07-16T20:00Z", "follow_pct": 0.61}
    assert lt.outcome_line(up) == (
        "Previous call: 65,450 up trigger broke and worked (+0.61% since).")
    dn_worked = {"up_trigger": 66500.0, "down_trigger": 64700.0, "outcome": "down_break",
                 "break_close": 64517.0, "break_ts": "x", "follow_pct": -1.87}
    assert "64,700 down trigger broke and worked (-1.87% since)" in lt.outcome_line(dn_worked)
    dn_faded = {**dn_worked, "follow_pct": 1.87}
    assert "broke and faded (+1.87% since)" in lt.outcome_line(dn_faded)
    rng = {"up_trigger": 65450.0, "down_trigger": 63700.0, "outcome": "range"}
    assert "range held" in lt.outcome_line(rng)
    assert "65,450 / 63,700" in lt.outcome_line(rng)


def test_track_appends_once_and_dedupes(tmp_path):
    briefs = tmp_path / "briefs"
    briefs.mkdir()
    (briefs / "2026-07-16-BTC.read.json").write_text(
        json.dumps(_read()), encoding="utf-8")
    state = {"series": {"candles_4h": [_candle(_ts(0), 65600)]}}
    out = tmp_path / "levels_outcomes.jsonl"

    rec = lt.track(briefs, "2026-07-17", state, _ts(24), out)
    assert rec is not None and rec["outcome"] == "up_break"
    assert len(out.read_text().splitlines()) == 1

    again = lt.track(briefs, "2026-07-17", state, _ts(24), out)
    assert again is None  # deduped
    assert len(out.read_text().splitlines()) == 1


def test_track_ignores_todays_own_read(tmp_path):
    briefs = tmp_path / "briefs"
    briefs.mkdir()
    (briefs / "2026-07-17-BTC.read.json").write_text(
        json.dumps(_read()), encoding="utf-8")  # today's, not prior
    state = {"series": {"candles_4h": [_candle(_ts(0), 65600)]}}
    assert lt.track(briefs, "2026-07-17", state, _ts(24),
                    tmp_path / "o.jsonl") is None


def test_track_handles_missing_inputs(tmp_path):
    assert lt.track(tmp_path / "nope", "2026-07-17", {}, _ts(24),
                    tmp_path / "o.jsonl") is None
