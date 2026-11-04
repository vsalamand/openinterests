"""A JOURNAL'S READ HOLDS ITS TEXT ONCE (2026-11-04). Measured on the VPS: the paper run hit its 200 MB memory limit at
each minute (`memory.peak` = 200 MB) and swapped; reading its 32 MB journal alone peaked at 246 MB for 110 MB of lines
— the bytes, their text and the text's lines held together while the lines were parsed. Each is let go once used; the
lines, their order, their checks and their verdicts are the same."""
from __future__ import annotations

import json
import tracemalloc

from openinterests.research.machine.l4 import registry


def _journal(path, n):
    prev, rows = registry.GENESIS, []
    for seq in range(n):
        line = {"event": "run", "t": 1_790_000_000 + seq, "note": "x" * 160, "seq": seq, "prev_sha256": prev}
        line["sha"] = registry._sha(line)
        prev = line["sha"]
        rows.append(json.dumps(line, sort_keys=True, ensure_ascii=False) + "\n")
    path.write_text("".join(rows))


def test_a_journal_s_read_holds_its_text_once(tmp_path):
    path = tmp_path / "paper.jsonl"
    _journal(path, 30_000)
    size = path.stat().st_size
    registry._VERIFIED.clear()
    tracemalloc.start()
    try:
        got = registry.read(path)
        held, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert got["verdict"] == registry.INTACT and len(got["lines"]) == 30_000
    assert peak - held < 1.5 * size, f"peak {peak / 1e6:.1f} MB over {held / 1e6:.1f} MB held, file {size / 1e6:.1f} MB"
