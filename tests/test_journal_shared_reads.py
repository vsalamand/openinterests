"""A DISPLAY PARSES EACH JOURNAL ONCE (2026-11-17, Testnet: BTC's view with an open Long parsed the trader's two journals
11 times — 267 kB and 65 kB, ~7 000 lines —, the largest part of its ~100 ms on the VPS; the ticket waits for it).
Within a display's scope (`Service.display_reads`) a journal unchanged since it was parsed — same size, same date —
serves again; a line appended parses it afresh; outside the scope — a press — every read is a full one."""
from __future__ import annotations

import collections
import json

from openinterests.research.momentum_breakout import market
from tests.test_asset_page import _confirmed, scene
from tests.test_wiring_frontier import sdk_types  # noqa: F401 — the Cloid seam


def _counting(monkeypatch):
    seen = collections.Counter()
    fresh = market._read_lines

    def counted(path):
        seen[str(path)] += 1
        return fresh(path)
    monkeypatch.setattr(market, "_read_lines", counted)
    return seen


def test_within_a_display_an_unchanged_journal_is_parsed_once(tmp_path, monkeypatch):
    path = tmp_path / "trades.jsonl"
    path.write_text(json.dumps({"event": "a"}) + "\n")
    seen = _counting(monkeypatch)
    with market.shared_lines():
        first, again = market.read_lines(path), market.read_lines(path)
        assert first == again == [{"event": "a"}] and seen[str(path)] == 1
        first.append({"event": "mine"})                                  # a caller's list is its own
        assert market.read_lines(path) == [{"event": "a"}]
        with path.open("a") as fh:                                       # changed: parsed afresh
            fh.write(json.dumps({"event": "b"}) + "\n")
        assert market.read_lines(path) == [{"event": "a"}, {"event": "b"}] and seen[str(path)] == 2
    market.read_lines(path)
    market.read_lines(path)
    assert seen[str(path)] == 4                                          # outside a display, every read is full


def test_an_absent_journal_is_empty_in_a_display_and_parsed_once_it_exists(tmp_path):
    path = tmp_path / "journal.jsonl"
    with market.shared_lines():
        assert market.read_lines(path) == []
        path.write_text(json.dumps({"event": "a"}) + "\n")
        assert market.read_lines(path) == [{"event": "a"}]


def test_a_position_s_view_parses_each_journal_once(tmp_path, monkeypatch, sdk_types):
    s = scene(tmp_path)
    _confirmed(s)
    s.fill_at("10.2")
    seen = _counting(monkeypatch)
    s.desk.asset_view("AVAX")
    assert seen and max(seen.values()) == 1, dict(seen)

