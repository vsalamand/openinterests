"""EACH DAY FILE INDEXED ONCE FOR THE PROCESS, EACH CAPTURE READ BY ITS OWN MEMBER (2026-11-20, the served asset views:
the bases of an asset's changes — the market 1 h, 4 h, 24 h and 72 h ago — took a median 370 ms in 437 of 673 views,
every day file they span decompressed whole at each minute, outside the minute's render `memo`). A past day file never
changes; today's only grows by one gzip member per capture (`append`). The same captures, the same choice — the
closest, the earlier at equal distance, within ten minutes —, read without decompressing a whole day again."""
from __future__ import annotations

import pytest

from openinterests.market import capture as C

T0 = 1_795_132_800_000                                  # 2026-11-20 00:00 UTC
STEP = 5 * 60_000


def _cap(t: int, oi: int) -> dict:
    return {"t_ms": t, "ctx": {"AVAX": [str(oi), "10", "10", "0.0001", "1000"], "BTC": [str(oi * 7), "9", "9", "0", "5"]}}


@pytest.fixture(autouse=True)
def _fresh():
    C._INDEX.clear()
    C._DECODED.clear()
    yield
    C._INDEX.clear()
    C._DECODED.clear()


def _days(root, n: int, start: int = T0) -> None:
    for i in range(n):
        C.append(root, _cap(start + i * STEP, 100 + i))


def _wholes(monkeypatch) -> list:
    whole, real = [], C._read_day
    monkeypatch.setattr(C, "_read_day", lambda p: (whole.append(p.name), real(p))[1])
    return whole


def test_outside_a_render_a_day_file_is_decompressed_once_whatever_the_reads(tmp_path, monkeypatch):
    _days(tmp_path, 24)
    C._INDEX.clear()                                     # a reader's process, not the writer's (`append` reads the last)
    whole = _wholes(monkeypatch)
    first = C.ctx_at(tmp_path, T0 + 17 * 60_000)
    again = [C.ctx_at(tmp_path, T0 + m * 60_000) for m in (33, 61, 92, 17)]
    assert len(whole) == 1                               # indexed once; every capture then read by its own member
    assert first["AVAX"][0] == "103" and again[-1] == first


def test_the_same_choice_as_a_render_s_reads_across_two_days_and_at_the_edges(tmp_path):
    _days(tmp_path, 30, start=T0 - 15 * STEP)            # yesterday's last captures and today's first
    targets = [T0 + d for d in range(-90 * 60_000, 90 * 60_000, 37_000)] + [T0 - 16 * STEP - 10 * 60_000,
                                                                           T0 - 16 * STEP - 10 * 60_000 - 1]
    kept = [C.ctx_at(tmp_path, t) for t in targets]
    C._INDEX.clear()
    C._DECODED.clear()
    with C.memo():
        rendered = [C.ctx_at(tmp_path, t) for t in targets]
    assert kept == rendered
    assert any(k == {} for k in kept) and any(k for k in kept)      # beyond ten minutes: none, as before


def test_a_capture_appended_is_found_reading_only_what_was_added(tmp_path, monkeypatch):
    _days(tmp_path, 6)
    C.ctx_at(tmp_path, T0)
    whole = _wholes(monkeypatch)
    C.append(tmp_path, _cap(T0 + 6 * STEP, 999))
    assert C.ctx_at(tmp_path, T0 + 6 * STEP)["AVAX"][0] == "999"
    assert whole == []                                   # its new member read, never the day again


def test_a_day_file_rewritten_is_indexed_anew(tmp_path, monkeypatch):
    _days(tmp_path, 6)
    assert C.ctx_at(tmp_path, T0 + 5 * STEP)["AVAX"][0] == "105"
    path = tmp_path / f"{C.PREFIX}{C._day(T0)}{C.SUFFIX}"
    path.unlink()
    C.append(tmp_path, _cap(T0 + 5 * STEP, 555))         # shorter: another file
    whole = _wholes(monkeypatch)
    assert C.ctx_at(tmp_path, T0 + 5 * STEP)["AVAX"][0] == "555"
    assert C.ctx_at(tmp_path, T0 + 4 * STEP)["AVAX"][0] == "555"
    assert C.ctx_at(tmp_path, T0) == {}                   # the old captures gone with the old file
    assert len(whole) == 1


def test_a_capture_decoded_is_never_shared_as_a_mutable_answer(tmp_path):
    """A reader changing what it got never changes what the next reader reads."""
    _days(tmp_path, 3)
    got = C.ctx_at(tmp_path, T0)
    got["AVAX"][0] = "changed"
    got["ETH"] = ["1"]
    assert C.ctx_at(tmp_path, T0) == {"AVAX": ["100", "10", "10", "0.0001", "1000"], "BTC": ["700", "9", "9", "0", "5"]}


def test_a_day_file_caught_while_a_capture_is_written_is_read_as_before(tmp_path):
    """Its last member cut short (the capture service writing it): no index kept for that version — read as before."""
    _days(tmp_path, 3)
    path = tmp_path / f"{C.PREFIX}{C._day(T0)}{C.SUFFIX}"
    whole = path.read_bytes()
    C.append(tmp_path, _cap(T0 + 3 * STEP, 333))
    grown = path.read_bytes()
    path.write_bytes(grown[: len(whole) + (len(grown) - len(whole)) // 2])      # the new member half written
    with pytest.raises(EOFError):                        # as the reading before this change did
        C.ctx_at(tmp_path, T0 + 3 * STEP)
    path.write_bytes(grown)                              # written: read, the new capture with it
    assert C.ctx_at(tmp_path, T0 + 3 * STEP)["AVAX"][0] == "333"


def test_more_day_files_than_kept_each_read_still_answers(tmp_path):
    """Beyond the files kept, the least recently read is dropped — never the one being read (eleven roots, one day
    each: the twelfth read answers as the first)."""
    roots = [tmp_path / f"r{i:02d}" for i in range(12)]
    for i, root in enumerate(roots):
        C.append(root, _cap(T0, 10 + i))
    for i, root in enumerate(roots + roots[:2]):
        assert C.ctx_at(root, T0)["AVAX"][0] == str(10 + i % 12)
    assert len(C._INDEX) <= C._KEPT_DAYS
