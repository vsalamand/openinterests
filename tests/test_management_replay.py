"""Management replay: pure arithmetic on journalled (r, mfe_r) bounds."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analysis"))

from management_replay import render_replay, replay_r  # noqa: E402


def _card(cid, r, mfe, status="target_hit", asset="BTC", timeframe="swing"):
    yield {"event": "emitted", "ts": "2026-07-30T06:30:00+00:00",
           "card_id": cid, "hash": "h" + cid,
           "card": {"card_id": cid, "created_at": "2026-07-30T06:30:00+00:00",
                    "asset": asset, "timeframe": timeframe,
                    "direction": "long", "confidence": "mod",
                    "source": {"lexicon_version": "0.6", "model_id": "m"},
                    "context": None}}
    yield {"event": "filled", "ts": "2026-07-31T10:00:00+00:00",
           "card_id": cid, "entry_ref": 100.0}
    yield {"event": "resolved", "ts": "2026-07-31T18:00:00+00:00",
           "card_id": cid, "status": status, "exit_price": 100.0 + r,
           "r": r, "entry_ref": 100.0, "mfe_r": mfe, "mae_r": min(r, -0.1)}


def _journal(tmp_path, cards):
    p = tmp_path / "cards.jsonl"
    p.write_text("\n".join(json.dumps(e) for c in cards for e in c) + "\n")
    return p


def test_stopped_card_that_reached_the_threshold_is_rescued():
    st = {"r": -1.0, "mfe_r": 0.8}
    # 50% off at +0.5R, BE: secured 0.25R, remainder exits at BE = 0.
    assert replay_r(st, 0.5, 0.5, True) == 0.25
    # BE-only at +1R: never reached, the full loss stands.
    assert replay_r(st, 1.0, 0.0, True) == -1.0


def test_winner_is_halved_by_the_partial():
    st = {"r": 2.0, "mfe_r": 2.5}
    # 50% at +1R, BE: 0.5*1 + 0.5*2 = 1.5R (down from 2R).
    assert replay_r(st, 1.0, 0.5, True) == 1.5
    assert replay_r(st, None, 0.0, False) == 2.0


def test_card_below_threshold_is_untouched():
    st = {"r": -1.0, "mfe_r": 0.3}
    assert replay_r(st, 0.5, 0.5, True) == -1.0


def test_report_counts_the_reversal_census_and_deltas(tmp_path):
    j = _journal(tmp_path, [
        _card("c1", -1.0, 0.8, status="invalidated"),
        _card("c2", 2.0, 2.5),
        _card("c3", -1.0, 0.1, status="invalidated"),
    ])
    out = render_replay(j)
    assert "Losing fills: 2/3" in out
    assert "1 reached +0.5R before dying" in out
    # ALL group, 50%@0.5R+BE: (+0.25) + (0.25+1.0=1.25) + (-1.0) = +0.50R sum
    assert "- 50% off at +0.5R, stop to BE: +0.17R avg · sum +0.50R" in out
    assert "partial fired 2/3" in out
    # Per-cohort group renders too.
    assert "## BTC · swing (n=3)" in out


def test_replay_is_deterministic(tmp_path):
    j = _journal(tmp_path, [_card("c1", -1.0, 0.8, status="invalidated")])
    assert render_replay(j) == render_replay(j)
