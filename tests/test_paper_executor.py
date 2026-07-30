"""Paper executor — synthetic-candle policy comparison (no network)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "paper_executor", REPO / "analysis" / "paper_executor.py")
pe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pe)

from openinterests.cards import journal
from openinterests.cards.schema import CardSource, EntryZone, SetupCard, new_card_id

H = 3600
T0 = 1785223800  # 2026-07-28T07:30Z, one hour after created_at

SRC = dict(brief_id="2026-07-28T06:30Z", brief_hash="x" * 64,
           lexicon_version="0.6", model_id="claude-opus-4-8")


def _card(direction="long", entry=64000.0, inv=63400.0, targets=(65900.0,)):
    return SetupCard(
        card_id=new_card_id(), created_at="2026-07-28T06:30:00Z",
        source=CardSource(**SRC), asset="BTC", timeframe="swing",
        direction=direction, entry_zone=EntryZone(min=entry, max=entry),
        invalidation=inv, targets=list(targets),
        horizon_expiry="2026-08-02T06:30:00Z", confidence="mod")


def _candle(t, low, high, close=None):
    return {"t": t, "o": 0.0, "h": high, "l": low,
            "c": close if close is not None else (low + high) / 2}


def test_retest_fill_beats_touch_on_pullback_then_target():
    # Breakout touches 64,000, pulls back through it (63,900 low), rallies to
    # target: retest0 enters maker at 64,000 (cheaper), touch enters taker.
    card = _card().model_dump()
    candles = [
        _candle(T0, 63950, 64050),          # first touch of the trigger
        _candle(T0 + H, 63900, 64100),      # trades back through -> retest fill
        _candle(T0 + 2 * H, 64800, 65950),  # target
    ]
    touch = pe.simulate_policy(card, candles, "touch")
    retest = pe.simulate_policy(card, candles, "retest0")
    assert touch["status"] == retest["status"] == "target_hit"
    # Same entry price, cheaper fees -> retest nets more.
    assert retest["r_net"] > touch["r_net"]

    # retest38's limit (64,000 - 0.382*600 = 63,770.8) never trades -> no_fill.
    deep = pe.simulate_policy(card, candles, "retest38")
    assert deep["status"] == "no_fill"


def test_runaway_breakout_pays_touch_and_starves_retest():
    card = _card().model_dump()
    candles = [
        _candle(T0, 63950, 64100),          # touch, then never looks back
        _candle(T0 + H, 64500, 65950),      # straight to target
    ]
    assert pe.simulate_policy(card, candles, "touch")["status"] == "target_hit"
    assert pe.simulate_policy(card, candles, "retest0")["status"] == "no_fill"


def test_resting_retest_limit_fills_into_the_dump():
    # A long's retest limit always sits ABOVE the invalidation, so a candle
    # that reaches the stop traded through the limit first: the resting order
    # fills on the way down and dies at -1R (same-candle conservative rule).
    # This is the realistic downside of limit entries — no free cancellation.
    card = _card().model_dump()
    candles = [
        _candle(T0, 63950, 64050),          # touch arms the retest limit
        _candle(T0 + H, 64010, 64300),      # holds above the limit
        _candle(T0 + 2 * H, 63300, 64005),  # dump through limit AND inv
    ]
    r = pe.simulate_policy(card, candles, "retest0")
    assert r["status"] == "invalidated" and r["r_gross"] == -1.0
    t = pe.simulate_policy(card, candles, "touch")
    assert t["status"] == "invalidated" and t["r_gross"] == -1.0
    # Price never touching the trigger at all, straight to inv -> no_fill.
    dead = pe.simulate_policy(card, [_candle(T0, 63300, 63900)], "retest0")
    assert dead["status"] == "no_fill"


def test_run_reports_per_signal_expectancy(tmp_path):
    jp = tmp_path / "cards.jsonl"
    card = _card()
    journal.emit_event(card, "2026-07-28T06:30Z", jp)
    journal.append_event({"event": "filled", "card_id": card.card_id,
                          "ts": "2026-07-28T08:30:00Z", "entry_ref": 64000.0}, jp)
    candles = [_candle(T0, 63950, 64050), _candle(T0 + H, 63900, 64100),
               _candle(T0 + 2 * H, 64800, 65950)]

    def fetcher(coin, interval, s, e, **kw):
        return candles

    md = pe.run(jp, fetcher=fetcher, now_ts=T0 + 10 * H)
    assert "## touch" in md and "## retest0" in md and "## retest38" in md
    assert "per-signal expectancy" in md
    assert "fills 1/1" in md          # touch and retest0 fill
    assert "fills 0/1" in md          # retest38 starves


def test_morning_policy_prices_the_overnight_drift():
    # Trigger touches at 22:30 UTC; the reader wakes at 06:30. Price drifted
    # to 64,600 by then: the morning entry carries less R:R than the touch.
    card = _card().model_dump()
    t_touch = 1785277800  # 2026-07-28T22:30:00Z
    t_wake = 1785306600   # 2026-07-29T06:30:00Z
    candles = [
        {"t": t_touch, "o": 63950.0, "h": 64100.0, "l": 63950.0, "c": 64050.0},
        {"t": t_touch + 4 * H, "o": 64200.0, "h": 64500.0, "l": 64100.0, "c": 64400.0},
        {"t": t_wake, "o": 64600.0, "h": 64700.0, "l": 64500.0, "c": 64650.0},
        {"t": t_wake + H, "o": 64700.0, "h": 65950.0, "l": 64600.0, "c": 65900.0},
    ]
    touch = pe.simulate_policy(card, candles, "touch")
    morning = pe.simulate_policy(card, candles, "morning")
    assert touch["status"] == morning["status"] == "target_hit"
    assert morning["entry"] == 64600.0
    # Same target, worse entry, bigger risk denominator -> lower realized R.
    assert morning["r_net"] < touch["r_net"]


def test_morning_policy_misses_the_move_that_runs_overnight():
    # Target trades before 06:30: the sleeping reader never enters.
    card = _card().model_dump()
    t_touch = 1785277800  # 22:30Z
    candles = [
        {"t": t_touch, "o": 63950.0, "h": 64100.0, "l": 63950.0, "c": 64050.0},
        {"t": t_touch + 2 * H, "o": 64500.0, "h": 65950.0, "l": 64400.0, "c": 65900.0},
    ]
    assert pe.simulate_policy(card, candles, "morning")["status"] == "no_fill"
