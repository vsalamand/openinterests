from __future__ import annotations

import json
from datetime import datetime, timezone

from openinterests.weekly_report import build_report

NOW = int(datetime(2026, 7, 31, 6, 30, tzinfo=timezone.utc).timestamp())  # a Friday


def _write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def _paths(tmp_path, metrics=(), outcomes=()):
    m, o = tmp_path / "m.jsonl", tmp_path / "o.jsonl"
    _write(m, metrics); _write(o, outcomes)
    return dict(metrics_path=m, outcomes_path=o)


def test_dashboard_products_costs_and_calls(tmp_path):
    metrics = [
        # Two judged swing briefs (one legacy row without `product`).
        {"ts": "2026-07-28T06:30Z", "judge_accuracy": 5, "judge_recipe": 4,
         "judge_voice": 4, "passed": True, "cost_usd": 0.45, "attempts": 2},
        {"ts": "2026-07-29T06:30Z", "product": "swing", "judge_accuracy": 5,
         "judge_recipe": 3, "judge_voice": 3, "passed": True,
         "cost_usd": 0.42, "attempts": 1},
        # A day-trade brief and a $0 check-in.
        {"ts": "2026-07-29T13:05Z", "product": "intraday", "judge_accuracy": 4,
         "judge_recipe": 4, "judge_voice": 4, "passed": True,
         "cost_usd": 0.61, "attempts": 1},
        {"ts": "2026-07-30T06:30Z", "product": "swing", "judge_accuracy": None,
         "judge_recipe": None, "judge_voice": None, "passed": True,
         "cost_usd": 0.0, "attempts": 0, "checkin": True},
        # Out of window: must not count anywhere.
        {"ts": "2026-07-10T06:30Z", "judge_accuracy": 1, "judge_recipe": 1,
         "judge_voice": 1, "passed": False, "cost_usd": 9.0, "attempts": 3},
    ]
    outcomes = [
        {"run_id": "a", "outcome": "range", "evaluated_ts": "2026-07-28T06:30Z"},
        {"run_id": "b", "outcome": "down_break", "follow_pct": -1.87,
         "evaluated_ts": "2026-07-29T06:30Z"},
        {"run_id": "c", "outcome": "down_break", "follow_pct": 1.87,
         "evaluated_ts": "2026-07-30T06:30Z"},
    ]
    text = build_report(now_ts=NOW, **_paths(tmp_path, metrics, outcomes))
    assert "📊 System weekly ·" in text
    assert "PRODUITS" in text and "AGENT" in text and "OPS" in text
    assert "Swing: 2 brief(s) · judge 5.0/3.5/3.5" in text
    assert "Day Trade: 1 brief(s) · judge 4.0/4.0/4.0" in text
    assert "Check-ins: 1 ($0)" in text
    assert "Calls: 3 scored — 1 range held, 2 break(s): 1 worked, 1 faded" in text
    # Costs: 0.45 + 0.42 swing, 0.61 intraday; the July 10 row is excluded.
    assert "Swing $0.87" in text and "Day Trade $0.61" in text
    assert "total $1.48/sem" in text and "sous le cap" in text
    assert "Reader rating" not in text  # manual ratings retired 2026-08-03


def test_dashboard_handles_empty_files(tmp_path):
    text = build_report(now_ts=NOW, **_paths(tmp_path))
    assert "no runs this week" in text
    assert "Calls: none scored this week" in text
    assert "Cards: none yet" in text  # no cards_path -> explicit, not silent
    assert "Health check: not available this run" in text


def _mk_cards(tmp_path, created="2026-07-28T06:30:00Z",
              expiry="2026-08-02T06:30:00Z", timeframe="swing"):
    from openinterests.cards import journal
    from openinterests.cards.schema import CardSource, EntryZone, SetupCard, new_card_id

    src = CardSource(brief_id="2026-07-28T06:30Z", brief_hash="x" * 64,
                     lexicon_version="0.6", model_id="claude-opus-4-8")

    def card(direction="long", entry=64000.0, inv=63400.0, target=65900.0):
        return SetupCard(
            card_id=new_card_id(), created_at=created, source=src,
            asset="BTC", timeframe=timeframe, direction=direction,
            entry_zone=EntryZone(min=entry, max=entry), invalidation=inv,
            targets=[target], horizon_expiry=expiry, confidence="mod")

    jp = tmp_path / "cards.jsonl"
    a, b, c = card(), card(), card(direction="short", entry=61000.0,
                                   inv=61600.0, target=60300.0)
    for x in (a, b, c):
        journal.emit_event(x, "2026-07-28T06:30Z", jp)
    journal.append_event({"event": "resolved", "card_id": a.card_id,
                          "status": "target_hit", "ts": "2026-07-30T10:00:00Z",
                          "entry_ref": 64000.0, "exit_price": 65900.0,
                          "r": 3.1667}, jp)
    journal.append_event({"event": "resolved", "card_id": c.card_id,
                          "status": "no_fill", "ts": "2026-07-30T10:00:00Z",
                          "entry_ref": None, "exit_price": None, "r": None}, jp)
    return jp


def test_dashboard_agent_section_swing_and_shadow(tmp_path):
    jp = _mk_cards(tmp_path)
    sp = _mk_cards(tmp_path / "shadow")  # same shape, separate journal
    text = build_report(now_ts=NOW, cards_path=jp, shadow_path=sp,
                        **_paths(tmp_path))
    # 1 resolved fill (target_hit), 1 open, 1 no_fill excluded from W/L.
    assert "Swing: 1 fills · 1W/0L · +3.17R avg · 1 live" in text
    assert "Control (shadow): 3 card(s) · 1 filled · read at round boundary" in text


def test_dashboard_intraday_count_restart(tmp_path):
    # Intraday cards created BEFORE the 2026-08-05 geometry-freeze restart
    # leave the N=40 count (VALIDATION-intraday Protocol notes) — the
    # dashboard must not count them toward the verdict.
    jp = _mk_cards(tmp_path, created="2026-08-04T14:36:00Z",
                   expiry="2026-08-05T02:36:00Z", timeframe="intraday")
    text = build_report(now_ts=NOW, cards_path=jp, **_paths(tmp_path))
    assert "Day Trade" not in text.split("AGENT")[1].split("OPS")[0]

    jp2 = _mk_cards(tmp_path / "post", created="2026-08-05T13:00:00Z",
                    expiry="2026-08-06T01:00:00Z", timeframe="intraday")
    text = build_report(now_ts=NOW, cards_path=jp2, **_paths(tmp_path))
    assert "Day Trade: 1/40 fills toward verdict" in text


def test_dashboard_health_line_rides_ops(tmp_path):
    text = build_report(now_ts=NOW, health_line="Health check: 0 failure(s), 0 warning(s)",
                        **_paths(tmp_path))
    assert "Health check: 0 failure(s), 0 warning(s)" in text
