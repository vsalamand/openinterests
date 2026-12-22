"""EVERY WATCHLIST CHANGE IS LOGGED (epic agent-watchlist, story S1; AW-REQ-01 to AW-REQ-04; technical design AD-1 to AD-3,
AD-8).

Each change of an account's list is appended to `<account>/watchlist/log.jsonl`, written by the one write function
(`watchlist.change`) under the profile's lock, after the profile; its first line is the list as kept since its version;
a change left unlogged by a crash is found at the next write; and `on_list` answers whether a market was on the list at a
time, unknown before the log knows the list, never « off the list ». Nothing a person sees changes: the star answers as
before."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from openinterests.account import files as account_files
from openinterests.app import watchlist
from tests.account_scene import mine

ROOT = Path(__file__).resolve().parents[1]
V0, T1, T2 = 1_000, 2_000, 3_000
B = "0x" + "b2" * 20                                          # a second account


def _kept(root, coins, v):
    p = mine(root) / "profile.json"
    p.write_text(json.dumps({"risk": {"mode": "pct", "value": "1"},
                             "watchlist": {"coins": coins, "set_at_ms": v}}))
    return p


def _log(root) -> Path:
    return mine(root) / "watchlist" / "log.jsonl"


def _lines(root) -> list:
    return [json.loads(x) for x in _log(root).read_text().splitlines()]


def _scene(root):
    """BTC and GOLD kept at V0, no log; ENA starred at T1, GOLD unstarred at T2."""
    _kept(root, ["BTC", "GOLD"], V0)
    v = watchlist.star(root, "ENA", True, base=V0, at_ms=T1)["v"]
    return watchlist.star(root, "GOLD", False, base=v, at_ms=T2)


THREE = [
    {"id": "1000", "t_ms": T1, "v": V0, "change": "kept", "by": "user", "coins": ["BTC", "GOLD"], "since_ms": V0},
    {"id": "2000-ENA", "t_ms": T1, "v": T1, "change": "add", "by": "user", "coin": "ENA",
     "coins": ["BTC", "GOLD", "ENA"]},
    {"id": "3000-GOLD", "t_ms": T2, "v": T2, "change": "remove", "by": "user", "coin": "GOLD", "coins": ["BTC", "ENA"]},
]


def test_a_star_and_an_unstar_are_logged_after_the_list_as_kept(tmp_path):
    """AW-REQ-01, AW-REQ-02: the list as kept since its version first, then each change with the whole list after it."""
    got = _scene(tmp_path)
    assert got == {"coins": ["BTC", "ENA"], "v": T2} and watchlist.load(tmp_path) == got
    assert _lines(tmp_path) == THREE
    assert [x["v"] for x in THREE] == sorted(x["v"] for x in THREE)
    assert watchlist.entries(tmp_path) == THREE


def test_a_first_star_on_an_account_that_never_kept_a_list_starts_with_an_empty_list_and_no_version_time(tmp_path):
    """AW-REQ-02 (AD-2): no list ever kept, the first line holds the empty list, no version time."""
    watchlist.star(tmp_path, "BTC", True, base=None, at_ms=5)
    assert _lines(tmp_path) == [
        {"id": "0", "t_ms": 5, "v": None, "change": "kept", "by": "user", "coins": [], "since_ms": None},
        {"id": "5-BTC", "t_ms": 5, "v": 5, "change": "add", "by": "user", "coin": "BTC", "coins": ["BTC"]}]


def _desk(root):
    from openinterests.app.web_decide import Desk
    desk = Desk.__new__(Desk)
    desk.service = type("S", (), {"_momentum": root})()
    desk.clock = lambda: 7
    desk.listed = lambda c: True
    return desk


def test_nothing_changed_refused_or_a_period_appends_no_line_and_the_route_answers_as_before(tmp_path, monkeypatch):
    """AW-REQ-01: a star already as asked, a stale one, one on an unreadable profile, a 101st market and a period change
    leave the log as it was; the route's answers are main's, byte for byte."""
    _scene(tmp_path)
    before = _log(tmp_path).read_bytes()
    desk = _desk(tmp_path)
    assert desk.set_watchlist({"coin": "BTC", "on": True, "v": T2}) == (200, {"ok": True, "coins": ["BTC", "ENA"],
                                                                             "v": T2})
    assert desk.set_watchlist({"coin": "SOL", "on": False, "v": T2}) == (200, {"ok": True, "coins": ["BTC", "ENA"],
                                                                              "v": T2})
    assert desk.set_watchlist({"coin": "SOL", "on": True, "v": T1}) == (
        409, {"ok": False, "say": "Not saved", "stale": True, "coins": ["BTC", "ENA"], "v": T2})
    assert desk.set_watchlist({"tf": "4h"}) == (200, {"ok": True, "coins": ["BTC", "ENA"], "v": T2, "tf": "4h"})
    assert _log(tmp_path).read_bytes() == before
    p = mine(tmp_path) / "profile.json"
    kept = p.read_text()
    p.write_text("{not json")
    assert desk.set_watchlist({"coin": "SOL", "on": True, "v": T2}) == (503, {"ok": False, "say": "Not saved"})
    p.write_text(kept)
    real = Path.read_text

    def read_text(self, *a, **k):
        if str(self) == str(p):
            raise OSError("EIO")
        return real(self, *a, **k)
    with monkeypatch.context() as m:
        m.setattr(Path, "read_text", read_text)
        assert desk.set_watchlist({"coin": "SOL", "on": True, "v": T2}) == (503, {"ok": False, "say": "Not saved"})
    assert _log(tmp_path).read_bytes() == before
    #: A 101st MARKET: refused (400), nothing written
    full = [f"C{i}" for i in range(watchlist.MAX)]
    _kept(tmp_path, full, 9_000)
    watchlist.star(tmp_path, "C0", False, base=9_000, at_ms=9_500)
    v = watchlist.star(tmp_path, "C0", True, base=9_500, at_ms=9_600)["v"]
    before = _log(tmp_path).read_bytes()
    assert desk.set_watchlist({"coin": "C100", "on": True, "v": v}) == (400, {"ok": False, "say": "100 assets at most"})
    with pytest.raises(ValueError):
        watchlist.star(tmp_path, "C100", True, base=v, at_ms=9_700)
    assert _log(tmp_path).read_bytes() == before and watchlist.load(tmp_path)["v"] == v


def test_the_log_is_written_after_the_profile_inside_its_lock(tmp_path, monkeypatch):
    """AW-REQ-01 (AD-2): the profile replaced first, the lines appended after, both while the profile's lock is held."""
    from contextlib import contextmanager
    from openinterests.account import profile
    events = []
    real_locked, real_atomic, real_append = profile.locked, profile._atomic, watchlist._append

    @contextmanager
    def locked(root):
        with real_locked(root):
            events.append("lock")
            yield
            events.append("unlock")
    monkeypatch.setattr(profile, "locked", locked)
    monkeypatch.setattr(profile, "_atomic", lambda *a: (events.append("profile"), real_atomic(*a))[1])
    monkeypatch.setattr(watchlist, "_append", lambda *a: (events.append("log"), real_append(*a))[1])
    watchlist.star(tmp_path, "BTC", True, base=None, at_ms=5)
    assert events == ["lock", "profile", "log", "unlock"]


def test_the_star_goes_through_the_one_write_function(tmp_path, monkeypatch):
    """AW-REQ-01 (AD-8): the star (Home, Markets, asset page: all through `/api/watchlist`) writes only by `change`."""
    calls = []
    real = watchlist.change
    monkeypatch.setattr(watchlist, "change", lambda *a, **k: (calls.append((a[1], k["by"])), real(*a, **k))[1])
    assert _desk(tmp_path).set_watchlist({"coin": "BTC", "on": True, "v": None})[0] == 200
    watchlist.star(tmp_path, "BTC", False, base=watchlist.load(tmp_path)["v"], at_ms=9)
    assert calls == [([{"coin": "BTC", "change": "add"}], "user"), ([{"coin": "BTC", "change": "remove"}], "user")]


def test_no_other_writer_of_the_profile_touches_the_watchlist_s_markets():
    """AW-REQ-01 (AD-8): `watchlist.py` is the only module that writes the profile's `watchlist`; in it, `change` alone
    writes its markets (`_beside` keeps the list as kept: the period, tested in `test_watchlist_90.py`, and the digest's
    opening)."""
    import ast
    writers = []
    for path in (ROOT / "src" / "openinterests").rglob("*.py"):
        text = path.read_text()
        if ("_atomic(" in text or "profile.update(" in text) and ('"watchlist"' in text or "'watchlist'" in text):
            writers.append(path.relative_to(ROOT).as_posix())
    assert writers == ["src/openinterests/app/watchlist.py"]
    tree = ast.parse((ROOT / "src/openinterests/app/watchlist.py").read_text())
    atomic_in = sorted(f.name for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)
                       for n in ast.walk(f) if isinstance(n, ast.Attribute) and n.attr == "_atomic")
    assert atomic_in == ["_beside", "change"]


def test_a_change_keeps_what_it_does_not_know_beside_the_list(tmp_path):
    """Story 8.2 (AD-1): the served write rewrote `watchlist` with its own keys alone; a key of another release, the
    agent's markets and the digest's opening now survive a star."""
    p = _kept(tmp_path, ["BTC"], V0)
    doc = json.loads(p.read_text())
    pick = {"coin": "ENA", "criterion": "results", "at_ms": 5, "reason": {"net_usd": "1.00", "trades": 1}}
    doc["watchlist"].update(agent=[pick], seen_ms=7, later="x", tf="4h")
    p.write_text(json.dumps(doc))
    assert watchlist.star(tmp_path, "SOL", True, base=V0, at_ms=T1)["coins"] == ["BTC", "SOL", "ENA"]
    assert json.loads(p.read_text())["watchlist"] == {"coins": ["BTC", "SOL"], "set_at_ms": T1, "tf": "4h",
                                                      "agent": [pick], "seen_ms": 7, "later": "x"}


def test_only_the_agent_s_pass_goes_without_a_base_and_it_gives_the_list_it_read(tmp_path):
    """Story 8.2 (AW-REQ-13): a user's change without a base stays refused once a list is kept."""
    from openinterests.app.columns import Stale
    _kept(tmp_path, ["BTC"], V0)
    add = [{"coin": "ENA", "change": "add", "criterion": "results", "reason": {}}]
    with pytest.raises(Stale):
        watchlist.change(tmp_path, add, by="user", base=None, at_ms=T1)
    with pytest.raises(ValueError):
        watchlist.change(tmp_path, add, by="agent", base=None, at_ms=T1)
    got = watchlist.change(tmp_path, add + [{"coin": "BTC", "change": "remove", "criterion": "results", "reason": {}}],
                           by="agent", base=None, at_ms=T1, read=watchlist.load(tmp_path))
    assert got["coins"] == ["BTC", "ENA"] and list(got["agent"]) == ["ENA"]           # a starred one is never removed


def test_each_account_s_log_is_in_its_own_folder_only(tmp_path):
    """AW-REQ-01: a second account's star writes its own folder's log; the first account's stays as it was."""
    _scene(tmp_path)
    before = _log(tmp_path).read_bytes()
    with account_files.account(B):
        watchlist.star(tmp_path, "SOL", True, base=None, at_ms=4_000)
        assert [x.get("coin") for x in _lines(tmp_path)] == [None, "SOL"]
        assert account_files.mine(tmp_path).name == B.lower()
    assert _log(tmp_path).read_bytes() == before
    logs = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("log.jsonl"))
    assert len(logs) == 2 and all(x.endswith("/watchlist/log.jsonl") for x in logs)


def _run(tmp_path, code: str, address: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONPATH=f"{ROOT / 'src'}:{ROOT}")
    head = ("from pathlib import Path\nfrom openinterests.account import files as account_files\n"
            "from openinterests.app import watchlist, columns\n"
            f"root = Path({str(tmp_path)!r})\n")
    body = "\n".join("    " + line for line in code.strip().splitlines())
    return subprocess.run([sys.executable, "-c", head + f"with account_files.account({address!r}):\n" + body],
                          env=env, capture_output=True, text=True, timeout=120)


def test_a_change_lost_between_the_profile_and_the_log_is_found_at_the_next_write(tmp_path):
    """AW-REQ-02 (AD-2): the process killed after the profile and before the log line; the next star appends the list as
    kept since the kept version, then its own change."""
    _scene(tmp_path)
    got = _run(tmp_path, """
import os
watchlist._append = lambda *a, **k: os._exit(9)
watchlist.star(root, "SOL", True, base=3000, at_ms=4000)
""", account_files.named() or account_files._unnamed(tmp_path, None))
    assert got.returncode == 9, got.stderr
    assert watchlist.load(tmp_path) == {"coins": ["BTC", "ENA", "SOL"], "v": 4_000} and _lines(tmp_path) == THREE
    watchlist.star(tmp_path, "XRP", True, base=4_000, at_ms=5_000)
    assert _lines(tmp_path) == THREE + [
        {"id": "4000", "t_ms": 5_000, "v": 4_000, "change": "kept", "by": "found", "coins": ["BTC", "ENA", "SOL"],
         "since_ms": 4_000},
        {"id": "5000-XRP", "t_ms": 5_000, "v": 5_000, "change": "add", "by": "user", "coin": "XRP",
         "coins": ["BTC", "ENA", "SOL", "XRP"]}]
    assert watchlist.on_list(tmp_path, "SOL", 4_500) is True and watchlist.on_list(tmp_path, "SOL", 3_500) is False


def test_a_log_that_cannot_be_appended_keeps_the_star_s_answer_and_the_gap_is_found_next(tmp_path, monkeypatch):
    """AD-2: the profile is the list; a log that fails to append (a full disk) never turns a saved star into « Not
    saved »; the gap is reconciled at the next write."""
    _scene(tmp_path)

    def full(*a, **k):
        raise OSError("ENOSPC")
    with monkeypatch.context() as m:
        m.setattr(watchlist, "_append", full)
        assert _desk(tmp_path).set_watchlist({"coin": "SOL", "on": True, "v": T2}) == (
            200, {"ok": True, "coins": ["BTC", "ENA", "SOL"], "v": 7_000})
    assert _lines(tmp_path) == THREE
    watchlist.star(tmp_path, "XRP", True, base=7_000, at_ms=8_000)
    assert [(x["change"], x["by"], x.get("since_ms")) for x in _lines(tmp_path)[3:]] == [
        ("kept", "found", 7_000), ("add", "user", None)]


def test_a_torn_last_line_is_skipped_and_the_next_lines_start_on_a_new_line(tmp_path):
    """AW-REQ-03 (AD-2): a line cut halfway is skipped by the reader; the next append starts on a new line, every earlier
    byte kept."""
    _scene(tmp_path)
    whole = _log(tmp_path).read_bytes()
    cut = whole[:len(whole) - 30]                            # the unstar's line cut halfway, no line break
    _log(tmp_path).write_bytes(cut)
    assert watchlist.entries(tmp_path) == THREE[:2]
    watchlist.star(tmp_path, "SOL", True, base=T2, at_ms=4_000)
    after = _log(tmp_path).read_bytes()
    assert after.startswith(cut + b"\n")
    got = watchlist.entries(tmp_path)
    assert got[:2] == THREE[:2]
    assert [(x["change"], x["by"], x["coins"]) for x in got[2:]] == [
        ("kept", "found", ["BTC", "ENA"]), ("add", "user", ["BTC", "ENA", "SOL"])]
    assert got[2]["since_ms"] == T2 and after.endswith(b"\n")


def test_two_processes_starring_at_once_log_every_change_whole_and_in_version_order(tmp_path):
    """AW-REQ-03: the profile's lock serialises two processes; every line whole, versions rising, none lost."""
    who = account_files.named() or account_files._unnamed(tmp_path, None)
    code = """
import sys, time
for coin in COINS:
    while True:
        v = watchlist.load(root)["v"]
        try:
            watchlist.star(root, coin, True, base=v, at_ms=int(time.time() * 1000))
            break
        except columns.Stale:
            continue
"""
    procs = []
    for tag in ("A", "B"):
        env = dict(os.environ, PYTHONPATH=f"{ROOT / 'src'}:{ROOT}")
        script = ("from pathlib import Path\nfrom openinterests.account import files as account_files\n"
                  "from openinterests.app import watchlist, columns\n"
                  f"root = Path({str(tmp_path)!r})\nCOINS = [{', '.join(repr(f'{tag}{i}') for i in range(20))}]\n"
                  f"with account_files.account({who!r}):\n"
                  + "\n".join("    " + line for line in code.strip().splitlines()))
        procs.append(subprocess.Popen([sys.executable, "-c", script], env=env, stderr=subprocess.PIPE, text=True))
    for p in procs:
        assert p.wait(timeout=120) == 0, p.stderr.read()
    raw = _log(tmp_path).read_text()
    assert raw.endswith("\n")
    lines = [json.loads(x) for x in raw.splitlines()]          # every line whole: each one parses
    assert lines[0]["change"] == "kept" and lines[0]["coins"] == []
    changes = lines[1:]
    assert len(changes) == 40 and all(x["change"] == "add" for x in changes)
    vs = [x["v"] for x in changes]
    assert vs == sorted(vs) and len(set(vs)) == 40
    for i, x in enumerate(changes):                            # each line's list is the one before it plus its coin
        assert x["coins"] == [y["coin"] for y in changes[:i + 1]]
    assert sorted(x["coin"] for x in changes) == sorted([f"A{i}" for i in range(20)] + [f"B{i}" for i in range(20)])


def test_on_the_list_at_a_time_is_answered_from_the_line_in_force(tmp_path):
    """AW-REQ-04 (AD-3): unknown before the first line in force; the kept line from its version, others from their time."""
    for t, gold, ena in ((500, None, None), (1_500, True, False), (2_500, True, True), (3_500, False, True)):
        assert watchlist.at(THREE, None, t) == (None if gold is None else [c for c in ("BTC", "GOLD", "ENA")
                                                                             if (c != "GOLD" or gold)
                                                                             and (c != "ENA" or ena)])
    _scene(tmp_path)
    for t, gold, ena in ((500, None, None), (1_500, True, False), (3_500, False, True)):
        assert watchlist.on_list(tmp_path, "GOLD", t) is gold and watchlist.on_list(tmp_path, "ENA", t) is ena


def test_without_a_log_the_kept_list_answers_from_its_version_and_nothing_is_written(tmp_path):
    """AW-REQ-04 (AD-3): no log, the kept list since its version time; before it unknown; a read writes nothing."""
    _kept(tmp_path, ["BTC"], V0)
    files = sorted(p.as_posix() for p in tmp_path.rglob("*"))
    assert watchlist.on_list(tmp_path, "BTC", 500) is None and watchlist.on_list(tmp_path, "ENA", 500) is None
    assert watchlist.on_list(tmp_path, "BTC", 1_500) is True and watchlist.on_list(tmp_path, "ENA", 1_500) is False
    assert sorted(p.as_posix() for p in tmp_path.rglob("*")) == files
    #: NEVER STARRED, NO LOG: unknown, never « off the list »
    with account_files.account(B):
        assert watchlist.on_list(tmp_path, "BTC", 1_500) is None
    assert sorted(p.as_posix() for p in tmp_path.rglob("*")) == files


def test_a_kept_list_newer_than_the_log_answers_from_its_version():
    """AW-REQ-04 (AD-3): a change not yet in the log (an earlier release's star, a crash) stands from its version."""
    kept = {"coins": ["BTC", "ENA", "SOL"], "v": 4_000}
    assert watchlist.at(THREE, kept, 3_500) == ["BTC", "ENA"]
    assert watchlist.at(THREE, kept, 4_000) == ["BTC", "ENA", "SOL"]
    assert watchlist.at(THREE, {"coins": ["BTC", "ENA"], "v": T2}, 3_500) == ["BTC", "ENA"]
    assert watchlist.at([], kept, 3_999) is None and watchlist.at([], {"coins": [], "v": None}, 9_999) is None
