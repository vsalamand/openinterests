"""The delay record of rules-v3 recommendations and the shared read budget."""
from __future__ import annotations

from openinterests.research.momentum_breakout import delays, record as rec
from tests.momentum_v3_example import v3_fiche


def decided(**over):
    f = v3_fiche()
    f["approval"] = {"number": 4, "intention_id": "i4", "sent_at": "2026-10-02T00:01:10.000Z",
                     "not_after": "2026-10-04T00:00:00.000Z", "message_id": 9}
    f["decision"] = dict(f["decision"], choice="approved", at="2026-10-02T06:12:40.000Z")
    f.update(over)
    return f


def test_each_step_is_measured_from_the_4h_close():
    scan = {"signal_close_ms": rec.ms("2026-10-02T00:00:00.000Z"),
            "reads": {"candle_served_ms": rec.ms("2026-10-02T00:00:04.000Z")}}
    row = delays.plan_row(decided(), scan, rec.ms("2026-10-02T06:10:00.000Z"))
    assert (row["close_to_served_s"], row["close_to_detected_s"], row["close_to_written_s"],
            row["close_to_sent_s"]) == (4.0, 31.0, 31.0, 70.0)
    assert row["sent_to_opened_s"] == 6 * 3600 + 8 * 60 + 50          # 00:01:10 → 06:10:00
    assert row["opened_to_decided_s"] == 160.0 and row["decided_to_filled_s"] is None
    assert row["at_decision"] == "executable as far as recorded"


def test_a_plan_decided_after_its_entry_closed_is_counted_inexecutable():
    f = decided()
    f["entry_window"] = dict(f["entry_window"], state="invalidated",
                             closed_at="2026-10-02T03:00:00.000Z", closed_price="3.17")
    row = delays.plan_row(f, None, None)
    assert row["at_decision"] == "plan already closed" and row["closed_why"] == "invalidated"
    assert row["close_to_served_s"] is None and row["sent_to_opened_s"] is None
    s = delays.summary([row])
    assert (s["entry_closed"], s["decided_after_closure"], s["never_opened"]) == (1, 1, 1)


def test_the_heaviest_rolling_minute_of_the_shared_budget():
    lines = [{"t": 0, "w": 300, "who": "scan"}, {"t": 30, "w": 400, "who": "detect"},
             {"t": 59, "w": 100, "who": "capture"}, {"t": 61, "w": 50, "who": "scan"}]
    r = delays.reads(lines)
    assert r["peak_minute_weight"] == 800 and r["peak_at"] == 59
    assert r["by_reader"] == {"scan": 350, "detect": 400, "capture": 100} and r["total"] == 850
