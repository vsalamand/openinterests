"""A REGISTRY VERIFIED ONCE PER PROCESS, THEN BY ITS NEW LINES (Vincent, 2026-11-04; profiled on the VPS: the paper
pilot's journal, about 19,600 lines, was read and its whole chain verified 19 times a minute — 372,804 fingerprints,
the larger part of the 12 s of processor each run took, and growing every day). The bytes already verified are
recognised by their digest: identical, only the lines after them are read and verified, chained from the last one;
any change in them — a line altered, even at the same length, the file cut — verifies everything again."""
from __future__ import annotations

from openinterests.research.machine.l4 import registry


def _counting_sha(monkeypatch):
    calls = {"n": 0}
    sha = registry._sha
    def counted(line):
        calls["n"] += 1
        return sha(line)
    monkeypatch.setattr(registry, "_sha", counted)
    return calls


def _journal(tmp_path, n):
    path = tmp_path / "journal.jsonl"
    w = registry.Writer(path)
    for i in range(n):
        w.append({"event": "tick", "i": i})
    return path, w


def test_an_unchanged_registry_read_again_verifies_nothing_again(tmp_path, monkeypatch):
    path, _w = _journal(tmp_path, 50)
    first = registry.read(path)
    calls = _counting_sha(monkeypatch)
    again = registry.read(path)
    assert again["verdict"] == registry.INTACT and again["lines"] == first["lines"] and calls["n"] == 0


def test_lines_appended_are_the_only_ones_verified(tmp_path, monkeypatch):
    path, w = _journal(tmp_path, 50)
    registry.read(path)
    w.append({"event": "tick", "i": 50})
    w.append({"event": "tick", "i": 51})
    calls = _counting_sha(monkeypatch)
    got = registry.read(path)
    #: the fifty before never again: only what the writer's own appends had not verified (at most the two new)
    assert got["verdict"] == registry.INTACT and len(got["lines"]) == 52 and 1 <= calls["n"] <= 2
    assert [l["seq"] for l in got["lines"]] == list(range(52))


def test_an_old_line_altered_at_the_same_length_is_still_caught(tmp_path):
    path, _w = _journal(tmp_path, 50)
    assert registry.read(path)["verdict"] == registry.INTACT
    raw = path.read_bytes()
    altered = raw.replace(b'"i": 7,', b'"i": 8,', 1) if b'"i": 7,' in raw else raw.replace(b'"i":7,', b'"i":8,', 1)
    assert altered != raw and len(altered) == len(raw)
    path.write_bytes(altered)
    got = registry.read(path)
    assert got["verdict"] == registry.INDETERMINE and "empreinte" in got["why"]


def test_a_file_cut_short_is_read_again_in_full(tmp_path):
    path, _w = _journal(tmp_path, 20)
    assert len(registry.read(path)["lines"]) == 20
    lines = path.read_bytes().splitlines(keepends=True)
    path.write_bytes(b"".join(lines[:12]))
    got = registry.read(path)
    assert got["verdict"] == registry.INTACT and len(got["lines"]) == 12


def test_the_writer_appends_on_the_verified_chain(tmp_path, monkeypatch):
    path, w = _journal(tmp_path, 30)
    calls = _counting_sha(monkeypatch)
    w.append({"event": "tick", "i": 30})
    assert calls["n"] <= 2                                      # the new line's own, not the thirty before
    assert registry.read(path)["verdict"] == registry.INTACT
