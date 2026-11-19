"""PORTFOLIO › RISK, ITS DATA (Portfolio mandate rev. 3 §1.5): `profile.json` keeps three settings — the allocated
capital (Trading capital), the tolerated drawdown (Max drawdown) and the max risk per trade (Max loss per trade) — each
with its own date, every other key kept; every read-modify-write of the file holds one lock, the desk's threads and
other processes alike."""
from __future__ import annotations

import json
import subprocess
import sys
import threading
import time

import pytest

from openinterests.research import recaps
from decimal import Decimal as D

from openinterests.research.momentum_breakout import columns
from openinterests.account import profile
from tests.account_scene import mine
from tests.conftest import SCENE_ACCOUNT

T1, T2, T3 = 1791815400000, 1791815460000, 1791815520000
LEGACY = "2026-09-01T08:00:00.000Z"


def doc(root) -> dict:
    return json.loads((mine(root) / "profile.json").read_text())


# -- the tolerated drawdown --------------------------------------------------------------------------------------

@pytest.mark.parametrize("value", ["10", "20", "12.5", "100"])
def test_the_drawdown_is_stored_as_a_percentage_of_the_capital(tmp_path, value):
    profile.write_max_drawdown(tmp_path, value, at_ms=T1)
    assert profile.read_max_drawdown(tmp_path) == D(value)
    assert doc(tmp_path) == {"max_drawdown_pct": value, "max_drawdown_at": "2026-10-12T14:30:00.000Z"}


@pytest.mark.parametrize("value", ["100.01", "0", "-1", "abc", "", "NaN", "1e10"])
def test_only_a_positive_drawdown_at_most_100_percent_is_stored(tmp_path, value):
    profile.write_max_drawdown(tmp_path, "20", at_ms=T1)
    with pytest.raises(ValueError):
        profile.write_max_drawdown(tmp_path, value, at_ms=T2)
    assert profile.read_max_drawdown(tmp_path) == D("20")                              # the one kept


@pytest.mark.parametrize("kept", [None, "150", "0", "-3", {"value": "10"}, ["20"], "x"])
def test_a_drawdown_not_set_or_not_readable_is_none_never_a_default(tmp_path, kept):
    (mine(tmp_path) / "profile.json").write_text(json.dumps({"allocated_usd": "900",
                                                       **({"max_drawdown_pct": kept} if kept else {})}))
    assert profile.read_max_drawdown(tmp_path) is None


def test_three_settings_make_the_profile_complete(tmp_path):
    assert profile.risk_steps(tmp_path) == 0
    profile.write_profile(tmp_path, "10000", at_ms=T1)
    profile.write_max_drawdown(tmp_path, "20", at_ms=T1)
    assert profile.risk_steps(tmp_path) == 2
    profile.write_risk(tmp_path, "pct", "1", at_ms=T1)
    assert profile.risk_steps(tmp_path) == 3


# -- each setting its own date -----------------------------------------------------------------------------------

def test_each_setting_keeps_its_own_date_and_the_capital_s_is_never_re_dated(tmp_path):
    profile.write_profile(tmp_path, "900", at_ms=T1)
    profile.write_risk(tmp_path, "pct", "1", at_ms=T2)
    profile.write_max_drawdown(tmp_path, "20", at_ms=T3)
    d = doc(tmp_path)
    assert (d["allocated_at"], d["risk_at"], d["max_drawdown_at"]) == (
        "2026-10-12T14:30:00.000Z", "2026-10-12T14:31:00.000Z", "2026-10-12T14:32:00.000Z")
    assert "set_at" not in d
    assert profile.allocated(tmp_path) == {"amount": "900", "set_at": "2026-10-12T14:30:00.000Z"}


def test_a_file_written_before_reads_its_one_date_and_a_later_risk_does_not_re_date_the_capital(tmp_path):
    (mine(tmp_path) / "profile.json").write_text(json.dumps({"allocated_usd": "900", "risk": {"mode": "pct", "value": "1"},
                                                       "set_at": LEGACY}))
    assert profile.allocated(tmp_path) == {"amount": "900", "set_at": LEGACY}
    profile.write_risk(tmp_path, "usd", "9", at_ms=T2)
    profile.write_max_drawdown(tmp_path, "1", at_ms=T3)
    assert profile.allocated(tmp_path) == {"amount": "900", "set_at": LEGACY}
    profile.write_profile(tmp_path, "800", at_ms=T3)
    assert profile.allocated(tmp_path) == {"amount": "800", "set_at": "2026-10-12T14:32:00.000Z"}


def test_every_other_key_is_kept_by_every_writer(tmp_path):
    (mine(tmp_path) / "profile.json").write_text(json.dumps({
        "set_at": LEGACY, "unknown": {"a": 1},
        "markets": {"columns": [dict(c) for c in columns.DEFAULT], "phone": 0, "set_at_ms": 5},
        "notifications": {"mode": "close", "times": [], "days": ["Mon"], "excluded": [], "set_at_ms": 7}}))
    before = doc(tmp_path)
    profile.write_profile(tmp_path, "900", at_ms=T1)
    profile.write_risk(tmp_path, "pct", "1", at_ms=T1)
    profile.write_max_drawdown(tmp_path, "20", at_ms=T1)
    after = doc(tmp_path)
    assert {k: after[k] for k in before} == before
    recaps.write(tmp_path, {"mode": "close", "days": ["Tue"]}, at_ms=T2)
    columns.save_scope(tmp_path, {"tf": "4h", "types": [], "where": []}, at_ms=T3)
    last = doc(tmp_path)
    assert {k: last[k] for k in ("set_at", "unknown", "allocated_usd", "allocated_at", "risk", "risk_at", "max_drawdown_pct",
                                 "max_drawdown_at")} == {k: after[k] for k in ("set_at", "unknown", "allocated_usd",
                                 "allocated_at", "risk", "risk_at", "max_drawdown_pct", "max_drawdown_at")}
    assert last["notifications"]["days"] == ["Tue"] and last["markets"]["scope"]["tf"] == "4h"
    assert last["markets"]["columns"] == before["markets"]["columns"] and "markets_unreadable" not in last


# -- one lock --------------------------------------------------------------------------------------------------

def test_writers_of_different_settings_at_once_lose_nothing(tmp_path, monkeypatch):
    """Five writers read the file at once: without the one lock each writes back what it read, the others' change
    lost; with it, every setting is kept."""
    slow = profile._atomic

    def slow_atomic(path, d):
        time.sleep(0.15)                             # the write takes time: the others read meanwhile
        slow(path, d)
    monkeypatch.setattr(profile, "_atomic", slow_atomic)
    jobs = [lambda: profile.write_profile(tmp_path, "900", at_ms=T1),
            lambda: profile.write_risk(tmp_path, "pct", "1", at_ms=T1),
            lambda: profile.write_max_drawdown(tmp_path, "20", at_ms=T1),
            lambda: recaps.write(tmp_path, {"mode": "close"}, at_ms=T1),
            lambda: columns.save_scope(tmp_path, {"tf": "4h", "types": [], "where": []}, at_ms=T1)]
    ts = [threading.Thread(target=j) for j in jobs]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert {"allocated_usd", "risk", "max_drawdown_pct", "notifications", "markets"} <= set(doc(tmp_path))


def test_the_lock_holds_off_another_process(tmp_path):
    """The web desk and another process: a write waits while another process holds the lock."""
    held = tmp_path / "held"
    code = ("import sys, time, pathlib\n"
            "from openinterests.account import files as account_files, profile\n"
            "with account_files.account(sys.argv[3]), profile.locked(sys.argv[1]):\n"
            "    pathlib.Path(sys.argv[2]).write_text('1')\n"
            "    time.sleep(0.8)\n")
    import os
    from pathlib import Path
    src = str(Path(profile.__file__).resolve().parents[2])                 # src/, above openinterests/account/
    env = dict(os.environ, PYTHONPATH=os.pathsep.join(filter(None, [src, os.environ.get("PYTHONPATH")])))
    other = subprocess.Popen([sys.executable, "-c", code, str(tmp_path), str(held), SCENE_ACCOUNT], env=env)
    try:
        deadline = time.time() + 20
        while not held.exists():
            assert time.time() < deadline and other.poll() is None
            time.sleep(0.01)
        start = time.time()
        profile.write_max_drawdown(tmp_path, "20", at_ms=T1)
        assert time.time() - start > 0.4
    finally:
        other.wait(timeout=20)
    assert other.returncode == 0 and profile.read_max_drawdown(tmp_path) == D("20")
