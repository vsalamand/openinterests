from __future__ import annotations
from datetime import datetime, timezone

from openinterests import rating


def _inputs(seq):
    it = iter(seq)
    return lambda _prompt="": next(it)


NOW = datetime(2026, 7, 16, 12, 30, tzinfo=timezone.utc)


def test_prompt_read_rating_captures_scores():
    rec = rating.prompt_read_rating(
        "2026-07-16T12:28Z", "BTC", "daily-pre-asia",
        input_fn=_inputs(["4", "5", "sharp read"]), now=NOW,
    )
    assert rec["worth_reading"] == 4
    assert rec["trust"] == 5
    assert rec["held_up"] is None
    assert rec["note"] == "sharp read"
    assert rec["ts"] == "2026-07-16T12:30Z"
    assert rec["run_id"] == "2026-07-16T12:28Z"


def test_invalid_score_reprompts_until_valid():
    rec = rating.prompt_read_rating(
        "r1", "BTC", "daily-pre-asia",
        input_fn=_inputs(["x", "9", "4", "3", ""]), now=NOW,
    )
    assert rec["worth_reading"] == 4
    assert rec["trust"] == 3
    assert rec["note"] is None


def test_blank_score_is_skipped():
    rec = rating.prompt_read_rating(
        "r1", "BTC", "daily-pre-asia", input_fn=_inputs(["", "", ""]), now=NOW,
    )
    assert rec["worth_reading"] is None and rec["trust"] is None and rec["note"] is None


def test_append_and_load_round_trip(tmp_path):
    path = tmp_path / "ratings.jsonl"
    rating.append_rating({"run_id": "r1", "worth_reading": 4, "trust": 4, "held_up": None}, path=path)
    rating.append_rating({"run_id": "r0", "held_up": 5}, path=path)
    recs = rating.load_ratings(path=path)
    assert len(recs) == 2 and recs[0]["run_id"] == "r1"


def test_rolling_summary_percentages(tmp_path):
    path = tmp_path / "ratings.jsonl"
    rating.append_rating({"ts": "2026-07-16T12:30Z", "worth_reading": 4, "trust": 4, "held_up": None}, path=path)
    rating.append_rating({"ts": "2026-07-15T12:30Z", "worth_reading": 3, "trust": 5, "held_up": None}, path=path)
    rating.append_rating({"ts": "2026-07-15T12:30Z", "worth_reading": None, "trust": None, "held_up": 4}, path=path)
    s = rating.rolling_summary(path=path, window_days=14, now=NOW)
    assert s["quality_rated"] == 2
    assert s["quality_at_target_pct"] == 50.0    # 1 of 2 meet WR>=4 & Trust>=4
    assert s["held_up_rated"] == 1
    assert s["held_up_at_target_pct"] == 100.0
