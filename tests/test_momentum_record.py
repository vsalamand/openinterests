"""The shared plan fiche — mandate §3, §3bis, §5.

The example (`tests/fixtures/momentum/plan_example.json`) is the review's
Coin A: entry 3.500, stop 3.180, reference capital $10 000, 0.75 % → 1 R
$75, size 75 / 0.32 = 234.375 rounded down to 234.37, +2 R 3.500 + 0.64 =
4.140, stop distance 0.32 / 3.5 = 9.14 %.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from openinterests.research.momentum_breakout import record as rec

EXAMPLE = json.loads((Path(__file__).parent / "fixtures" / "momentum" /
                      "plan_example.json").read_text())


def fiche(**over):
    f = copy.deepcopy(EXAMPLE)
    f.update(over)
    return f


def test_the_example_conforms():
    assert rec.validate(fiche()) == []


@pytest.mark.parametrize("key", ["tp1", "reward_to_risk", "take_profit_1", "rr_ratio"])
def test_no_forecast_ratio_or_take_profit_ladder_can_enter_a_fiche(key):
    f = fiche()
    f["execution"][key] = "1"
    assert any("forbidden" in e for e in rec.validate(f))


def test_a_target_enters_a_fiche_only_as_the_rules_v3_field():
    """Vincent, 2026-10-02: every rules-v3 plan carries a numeric Target. It
    lives in its one field; any other target-like key stays refused."""
    f = fiche()
    f["execution"]["target_price"] = "1"
    assert any("unknown field" in e for e in rec.validate(f))


def test_an_unknown_or_missing_field_is_named():
    f = fiche(extra="x")
    del f["initial_stop"]
    errors = rec.validate(f)
    assert "$.extra: unknown field" in errors and "$.initial_stop: missing" in errors


@pytest.mark.parametrize("path,value", [
    (("initial_stop",), 3.18), (("initial_stop",), "abc"), (("entry", "at"), "2026-10-02"),
    (("status",), "approved"), (("decision", "choice"), "maybe"), (("rank",), True),
    (("result", "state"), "done"),
])
def test_values_are_typed_strictly(path, value):
    f = fiche()
    target = f
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    assert rec.validate(f)


def test_instants_round_trip_with_milliseconds():
    assert rec.iso(1_790_899_231_007) == "2026-10-02T00:00:31.007Z"
    assert rec.ms("2026-10-02T00:00:31.007Z") == 1_790_899_231_007


def test_the_committed_json_schema_is_generated_from_the_same_specification():
    assert json.loads(rec.SCHEMA_PATH.read_text()) == rec.json_schema()


def test_the_store_writes_only_conforming_fiches(tmp_path):
    store = rec.Store(tmp_path)
    store.save(fiche())
    assert store.load("mbs-asia-2026-10-02-COINA") == EXAMPLE
    assert [f["plan_id"] for f in store.active()] == ["mbs-asia-2026-10-02-COINA"]
    with pytest.raises(rec.InvalidFiche):
        store.save(fiche(initial_stop="x"))


def test_a_plan_id_cannot_escape_the_store(tmp_path):
    with pytest.raises(ValueError):
        rec.Store(tmp_path).save(fiche(plan_id="../x"))


def closed(exit_at):
    f = fiche(status="closed")
    f["result"] = dict(f["result"], state="final",
                       exit={"reason": "trailing stop", "at": exit_at, "price": "4.020"})
    return f


def test_raw_follow_data_roll_after_the_outcome_the_fiche_stays(tmp_path):
    store = rec.Store(tmp_path)
    store.save(closed("2026-10-08T06:00:00.000Z"))
    folder = store.follow_dir("mbs-asia-2026-10-02-COINA")
    store.append_stream("mbs-asia-2026-10-02-COINA", [{"t": 1}], day="2026-10-08")
    (folder / "minutes.jsonl").write_text("{}\n")
    exit_ms = rec.ms("2026-10-08T06:00:00.000Z")
    assert store.prune_follow(now_ms=exit_ms + 6 * rec.DAY_MS) == []
    assert store.prune_follow(now_ms=exit_ms + 8 * rec.DAY_MS) == [
        "mbs-asia-2026-10-02-COINA/stream-2026-10-08.jsonl.gz"]
    assert store.prune_follow(now_ms=exit_ms + 31 * rec.DAY_MS) == [
        "mbs-asia-2026-10-02-COINA/minutes.jsonl"]
    assert store.load("mbs-asia-2026-10-02-COINA")["status"] == "closed"


def test_an_active_plan_keeps_its_raw_data(tmp_path):
    store = rec.Store(tmp_path)
    store.save(fiche())
    store.append_stream("mbs-asia-2026-10-02-COINA", [{"t": 1}], day="2026-10-02")
    assert store.prune_follow(now_ms=rec.ms("2026-12-01T00:00:00.000Z")) == []


def test_update_is_a_locked_read_modify_write(tmp_path):
    store = rec.Store(tmp_path)
    store.save(fiche())

    def approve(f):
        f["decision"] = dict(f["decision"], choice="approved", at="2026-10-02T00:07:10.000Z")
        return f
    store.update("mbs-asia-2026-10-02-COINA", approve)
    assert store.load("mbs-asia-2026-10-02-COINA")["decision"]["choice"] == "approved"
    with pytest.raises(rec.InvalidFiche):
        store.update("mbs-asia-2026-10-02-COINA", lambda f: dict(f, status="gone"))
    assert store.load("mbs-asia-2026-10-02-COINA")["status"] == "active"


def test_the_reference_capital_has_no_default(tmp_path):
    assert rec.read_capital(tmp_path) is None
    rec.write_capital(tmp_path, "10000", at_ms=rec.ms("2026-10-01T12:00:00.000Z"))
    assert rec.read_capital(tmp_path) == {"reference_usd": "10000",
                                          "set_at": "2026-10-01T12:00:00.000Z"}
    for bad in ("0", "-5", "NaN", "abc"):
        with pytest.raises(Exception):
            rec.write_capital(tmp_path, bad, at_ms=0)


def test_the_follow_runs_only_with_a_fresh_connected_heartbeat(tmp_path):
    now = rec.ms("2026-10-02T00:00:31.000Z")
    assert rec.follow_running(tmp_path, now_ms=now) == "reference follow not running"
    rec.write_heartbeat(tmp_path, at_ms=now - 2_000, connected=True, followed=0)
    assert rec.follow_running(tmp_path, now_ms=now) is None
    rec.write_heartbeat(tmp_path, at_ms=now, connected=False, followed=0)
    assert rec.follow_running(tmp_path, now_ms=now) == "reference follow disconnected"
    (tmp_path / "follow" / "heartbeat.json").write_text("garbage")
    assert rec.follow_running(tmp_path, now_ms=now) == "reference follow not running"


def test_a_plan_counts_as_followed_only_after_an_observation_without_interruption():
    f = fiche()
    assert not rec.followed(f)
    f["follow"] = dict(f["follow"], observations=3)
    assert rec.followed(f)
    f["follow"]["interruptions"] = [{"from": "2026-10-02T00:00:31.000Z",
                                     "to": "2026-10-02T00:00:45.000Z", "effect": "incomplete"}]
    assert not rec.followed(f)


def test_a_follow_that_died_right_after_its_heartbeat_does_not_count(tmp_path):
    """The race named by Vincent (2026-09-29): the service writes « connected »,
    then stops. Its heartbeat is still fresh, yet nothing follows: a scan must
    not issue a plan on it."""
    import subprocess
    import sys
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    now = rec.ms("2026-10-02T00:00:31.000Z")
    rec.write_heartbeat(tmp_path, at_ms=now - 1_000, connected=True, followed=0, pid=dead.pid)
    assert rec.follow_running(tmp_path, now_ms=now) == "reference follow not running"


def test_a_heartbeat_older_than_five_seconds_does_not_count(tmp_path):
    now = rec.ms("2026-10-02T00:00:31.000Z")
    rec.write_heartbeat(tmp_path, at_ms=now - 5_000, connected=True, followed=0)
    assert rec.follow_running(tmp_path, now_ms=now) is None
    rec.write_heartbeat(tmp_path, at_ms=now - 5_001, connected=True, followed=0)
    assert rec.follow_running(tmp_path, now_ms=now) == "reference follow not running"


def test_a_heartbeat_without_its_process_does_not_count(tmp_path):
    now = rec.ms("2026-10-02T00:00:31.000Z")
    (tmp_path / "follow").mkdir()
    (tmp_path / "follow" / "heartbeat.json").write_text(
        json.dumps({"at": rec.iso(now), "connected": True, "followed": 0}))
    assert rec.follow_running(tmp_path, now_ms=now) == "reference follow not running"


# -- the latest mark, for the card of a plan (Vincent, 2026-09-30) ---------------

def test_a_fresh_mark_of_a_live_follow_is_the_current_price(tmp_path):
    import os
    from decimal import Decimal
    rec.write_heartbeat(tmp_path, at_ms=10_000, connected=True, followed=1, pid=os.getpid(),
                        marks={"COINA": ("3.62", 9_000)})
    assert rec.current_mark(tmp_path, "COINA", now_ms=12_000) == (Decimal("3.62"), 9_000)
    assert rec.current_mark(tmp_path, "COINB", now_ms=12_000) is None


def test_a_mark_from_within_the_current_second_is_the_current_price(tmp_path):
    """Found on the VPS rehearsal (2026-10-01): the approval service reads
    the time to the second, the follow stamps marks to the millisecond. A
    mark received 700 ms into the current second looked 700 ms in the
    future and was refused — « Price unavailable », and in rules v3 an
    Approve refused for want of a price."""
    import os
    from decimal import Decimal
    rec.write_heartbeat(tmp_path, at_ms=12_700, connected=True, followed=1, pid=os.getpid(),
                        marks={"COINA": ("3.62", 12_700)})
    assert rec.current_mark(tmp_path, "COINA", now_ms=12_000) == (Decimal("3.62"), 12_700)
    #: More than a second ahead is not a clock read to the second: refused.
    assert rec.current_mark(tmp_path, "COINA", now_ms=11_000) is None


def test_an_old_mark_or_a_dead_follow_is_no_current_price(tmp_path):
    import os
    rec.write_heartbeat(tmp_path, at_ms=10_000, connected=True, followed=1, pid=os.getpid(),
                        marks={"COINA": ("3.62", 9_000)})
    assert rec.current_mark(tmp_path, "COINA", now_ms=9_000 + 10_001) is None
    rec.write_heartbeat(tmp_path, at_ms=10_000, connected=True, followed=1, pid=999_999_999,
                        marks={"COINA": ("3.62", 9_000)})
    assert rec.current_mark(tmp_path, "COINA", now_ms=12_000) is None
    assert rec.current_mark(tmp_path / "absent", "COINA", now_ms=12_000) is None
