from __future__ import annotations

import json
from datetime import datetime, timezone

from openinterests.weekly_report import build_report

NOW = int(datetime(2026, 7, 31, 6, 30, tzinfo=timezone.utc).timestamp())  # a Friday


def _write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def _paths(tmp_path, metrics=(), ratings=(), outcomes=()):
    m, r, o = tmp_path / "m.jsonl", tmp_path / "r.jsonl", tmp_path / "o.jsonl"
    _write(m, metrics); _write(r, ratings); _write(o, outcomes)
    return dict(metrics_path=m, ratings_path=r, outcomes_path=o)


def test_report_aggregates_all_three_sources(tmp_path):
    metrics = [
        {"ts": "2026-07-28T06:30Z", "judge_accuracy": 5, "judge_recipe": 4,
         "judge_voice": 4, "passed": True, "cost_usd": 0.45, "attempts": 2},
        {"ts": "2026-07-29T06:30Z", "judge_accuracy": 5, "judge_recipe": 3,
         "judge_voice": 3, "passed": False, "cost_usd": 0.42, "attempts": 1},
        {"ts": "2026-07-29T10:00Z", "judge_accuracy": None, "judge_recipe": None,
         "judge_voice": None, "passed": True, "cost_usd": 0.0, "attempts": 0,
         "cached": True},
        {"ts": "2026-07-10T06:30Z", "judge_accuracy": 1, "judge_recipe": 1,
         "judge_voice": 1, "passed": False, "cost_usd": 9.0, "attempts": 3},  # out of window
    ]
    ratings = [
        {"rating": 3.5, "ts": NOW - 86400},
        {"worth_reading": 2, "trust": 4, "ts": NOW - 2 * 86400},   # legacy -> 2
        {"held_up": 4, "ts": NOW - 86400},                          # excluded
        {"rating": 5, "ts": NOW - 30 * 86400},                      # out of window
    ]
    outcomes = [
        {"run_id": "a", "outcome": "range", "evaluated_ts": "2026-07-28T06:30Z"},
        {"run_id": "b", "outcome": "down_break", "follow_pct": -1.87,
         "evaluated_ts": "2026-07-29T06:30Z"},
        {"run_id": "c", "outcome": "down_break", "follow_pct": 1.87,
         "evaluated_ts": "2026-07-30T06:30Z"},
    ]
    text = build_report(now_ts=NOW, **_paths(tmp_path, metrics, ratings, outcomes))
    assert "Weekly report ·" in text
    assert "Calls scored: 3 — 1 range held, 2 break(s): 1 worked, 1 faded" in text
    assert "Reader rating: 2.8 avg over 2 replies" in text
    assert "Judge: accuracy 5.0 · recipe 3.5 · voice 3.5 — pass 1/2" in text
    assert "Cost: $0.87 total · 3 run(s) · 1.5 gen attempts avg" in text


def test_report_handles_empty_files(tmp_path):
    text = build_report(now_ts=NOW, **_paths(tmp_path))
    assert "Calls scored: none this week" in text
    assert "no replies this week" in text
    assert "no scored runs this week" in text
    assert "Cards:" not in text  # no cards_path -> no cards line


def test_report_cards_section(tmp_path):
    from openinterests.cards import journal
    from openinterests.cards.schema import CardSource, EntryZone, SetupCard, new_card_id

    src = CardSource(brief_id="2026-07-28T06:30Z", brief_hash="x" * 64,
                     lexicon_version="0.6", model_id="claude-opus-4-8")

    def card(direction="long", entry=64000.0, inv=63400.0, target=65900.0):
        return SetupCard(
            card_id=new_card_id(), created_at="2026-07-28T06:30:00Z", source=src,
            asset="BTC", timeframe="swing", direction=direction,
            entry_zone=EntryZone(min=entry, max=entry), invalidation=inv,
            targets=[target], horizon_expiry="2026-08-02T06:30:00Z",
            confidence="mod")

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

    text = build_report(now_ts=NOW, cards_path=jp, **_paths(tmp_path))
    assert ("Cards: 3 emitted · 1 open · resolved: 1 no_fill, 1 target_hit "
            "· +3.17R avg") in text


def test_report_cards_empty_journal(tmp_path):
    text = build_report(now_ts=NOW, cards_path=tmp_path / "cards.jsonl",
                        **_paths(tmp_path))
    assert "Cards: none yet" in text
