"""The asset-context capture of Momentum Breakout Swing — mandate §3bis.

Written before the module. Every expected value is read off the recorded
answer (`tests/fixtures/momentum/meta_and_asset_ctxs.json`, a real
`metaAndAssetCtxs` reply of 2026-09-29 trimmed to BTC, ETH, JUP and the
delisted MATIC) or derived by hand from the mandate's numbers: a capture
every 5 minutes, kept 7 days, open interest of D−3 read at t − 72 h within
±10 minutes.
"""
from __future__ import annotations

import gzip
import json
from decimal import Decimal
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import capture as cap
from openinterests.research.paper.market import Unavailable

FIXTURE = Path(__file__).parent / "fixtures" / "momentum" / "meta_and_asset_ctxs.json"
#: 2026-09-29 12:00:00 UTC, in milliseconds.
NOON_MS = 1_790_683_200_000
MIN_MS = 60_000
DAY_MS = 86_400_000


def answer():
    return json.loads(FIXTURE.read_text())


def read_at(t_ms, reply=None):
    return cap.read(post=lambda _body: reply if reply is not None else answer(),
                    clock=lambda: t_ms / 1000)


def test_a_capture_keeps_the_five_fields_of_every_listed_perpetual():
    capture = read_at(NOON_MS)
    assert capture["t_ms"] == NOON_MS
    assert capture["source"] == "metaAndAssetCtxs"
    assert sorted(capture["ctx"]) == ["BTC", "ETH", "JUP"]
    # openInterest, markPx, oraclePx, funding, dayNtlVlm — as served.
    assert capture["ctx"]["BTC"] == ["33976.86596", "84409.0", "84438.5",
                                     "0.0000125", "2336371258.2904014587"]
    assert capture["invalid"] == []


def test_a_delisted_perpetual_is_not_captured():
    assert "MATIC" not in read_at(NOON_MS)["ctx"]


@pytest.mark.parametrize("reply", [
    {"not": "a list"},
    [],
    [{"universe": [{"name": "BTC"}]}, []],            # lengths differ
    [{"no_universe": []}, []],
])
def test_an_answer_that_is_not_understood_is_unavailable(reply):
    with pytest.raises(Unavailable):
        read_at(NOON_MS, reply)


def test_a_failed_read_is_unavailable_not_an_empty_capture():
    def boom(_body):
        raise OSError("network down")
    with pytest.raises(Unavailable):
        cap.read(post=boom, clock=lambda: NOON_MS / 1000)


@pytest.mark.parametrize("field,value", [
    ("openInterest", "abc"), ("markPx", None), ("oraclePx", "0"),
    ("markPx", "-1"), ("dayNtlVlm", "NaN"), ("openInterest", "-3"),
])
def test_one_unreadable_value_drops_that_perpetual_only_and_names_it(field, value):
    reply = answer()
    reply[1][3][field] = value                     # JUP
    capture = read_at(NOON_MS, reply)
    assert sorted(capture["ctx"]) == ["BTC", "ETH"]
    assert capture["invalid"] == ["JUP"]


def test_a_negative_funding_rate_is_a_value_not_an_error():
    reply = answer()
    reply[1][3]["funding"] = "-0.0000431"
    assert read_at(NOON_MS, reply)["ctx"]["JUP"][3] == "-0.0000431"


def test_captures_append_to_one_file_per_utc_day(tmp_path):
    cap.append(tmp_path, read_at(NOON_MS))
    cap.append(tmp_path, read_at(NOON_MS + 5 * MIN_MS))
    cap.append(tmp_path, read_at(NOON_MS + DAY_MS))
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "asset-ctx-2026-09-29.jsonl.gz", "asset-ctx-2026-09-30.jsonl.gz"]
    with gzip.open(tmp_path / "asset-ctx-2026-09-29.jsonl.gz", "rt") as f:
        assert [json.loads(l)["t_ms"] for l in f] == [NOON_MS, NOON_MS + 5 * MIN_MS]


def test_the_window_rolls_after_seven_days(tmp_path):
    for d in range(10):
        cap.append(tmp_path, read_at(NOON_MS - d * DAY_MS))
    removed = cap.prune(tmp_path, now_ms=NOON_MS)
    # Today and the seven previous UTC days stay: 2026-09-22 .. 2026-09-29.
    assert sorted(p.name[10:20] for p in tmp_path.iterdir()) == [
        f"2026-09-{d:02d}" for d in range(22, 30)]
    assert sorted(removed) == ["asset-ctx-2026-09-20.jsonl.gz",
                               "asset-ctx-2026-09-21.jsonl.gz"]


def test_prune_touches_only_capture_files(tmp_path):
    (tmp_path / "notes.txt").write_text("kept")
    cap.prune(tmp_path, now_ms=NOON_MS)
    assert (tmp_path / "notes.txt").exists()


def three_days_before(offset_ms):
    """A capture of BTC at t − 72 h + offset, with a distinct open interest."""
    reply = answer()
    reply[1][0]["openInterest"] = str(30000 + offset_ms // MIN_MS)
    return read_at(NOON_MS - 3 * DAY_MS + offset_ms, reply)


def test_open_interest_of_d_minus_3_is_the_capture_closest_to_t_minus_72h(tmp_path):
    for offset in (-15, -5, 4, 12):
        cap.append(tmp_path, three_days_before(offset * MIN_MS))
    found = cap.open_interest_at(tmp_path, "BTC", NOON_MS - 3 * DAY_MS)
    assert found == (Decimal("30004"), NOON_MS - 3 * DAY_MS + 4 * MIN_MS)


def test_at_equal_distance_the_earlier_capture_is_kept(tmp_path):
    for offset in (-5, 5):
        cap.append(tmp_path, three_days_before(offset * MIN_MS))
    _, t_ms = cap.open_interest_at(tmp_path, "BTC", NOON_MS - 3 * DAY_MS)
    assert t_ms == NOON_MS - 3 * DAY_MS - 5 * MIN_MS


@pytest.mark.parametrize("offset,admitted", [(10, True), (-10, True), (11, False), (-11, False)])
def test_a_capture_is_admitted_only_within_ten_minutes(tmp_path, offset, admitted):
    cap.append(tmp_path, three_days_before(offset * MIN_MS))
    found = cap.open_interest_at(tmp_path, "BTC", NOON_MS - 3 * DAY_MS)
    assert (found is not None) is admitted


def test_a_perpetual_absent_from_the_captures_has_no_history(tmp_path):
    cap.append(tmp_path, three_days_before(0))
    assert cap.open_interest_at(tmp_path, "DOGE", NOON_MS - 3 * DAY_MS) is None


def test_a_capture_across_midnight_is_found_in_the_neighbouring_day(tmp_path):
    midnight = 1_790_640_000_000                       # 2026-09-29 00:00 UTC
    cap.append(tmp_path, read_at(midnight - 3 * MIN_MS))
    found = cap.open_interest_at(tmp_path, "ETH", midnight + 4 * MIN_MS)
    assert found == (Decimal("1175618.3924000002"), midnight - 3 * MIN_MS)


# The entry point run by the timer.

import importlib.util  # noqa: E402

_SPEC = importlib.util.spec_from_file_location(
    "momentum_capture_script",
    Path(__file__).resolve().parents[1] / "scripts" / "machine" / "momentum_capture.py")
script = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(script)


def test_the_entry_point_captures_and_rolls(tmp_path, capsys):
    rc = script.main({"OI_MOMENTUM_DIR": str(tmp_path)},
                     post=lambda _b: answer(), clock=lambda: NOON_MS / 1000)
    assert rc == 0
    assert (tmp_path / "asset-ctx-2026-09-29.jsonl.gz").exists()
    assert "3 perpetuals, 0 unreadable" in capsys.readouterr().out


def test_the_entry_point_refuses_without_its_directory():
    assert script.main({}, post=lambda _b: answer()) == 2


def test_the_entry_point_refuses_next_to_a_key(tmp_path):
    env = {"OI_MOMENTUM_DIR": str(tmp_path), "HL_PRIVATE_KEY": "0xabc"}
    assert script.main(env, post=lambda _b: answer()) == 2
    assert not any(tmp_path.iterdir())


def test_an_unavailable_answer_writes_nothing(tmp_path):
    rc = script.main({"OI_MOMENTUM_DIR": str(tmp_path)}, post=lambda _b: {"bad": 1},
                     clock=lambda: NOON_MS / 1000)
    assert rc == 1
    assert not any(tmp_path.iterdir())
