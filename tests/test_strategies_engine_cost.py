"""THE ENGINE PASS'S OPEN-INTEREST LOOKUPS (measured 2026-10-15): each market's open interest 72 h and 24 h before is
read from the 5-minute captures, and each lookup decompressed a whole day file again — 2 × 106 decompressions of a
3.7 MB file per pass, about two thirds of the pass's CPU on the local fixture. Within one pass, each day file is now
decompressed once (`capture.memo`, the engine being one thread), and the pass writes exactly what it wrote before."""
from __future__ import annotations

import gzip
import json
from contextlib import nullcontext
from decimal import Decimal as D

from openinterests.research.momentum_breakout import capture
from openinterests.research.strategies import engine, preview, store
from tests.momentum_register import in_service
from tests.test_strategies_preview import CTX, NOW, contexts, read
from tests.profile_scene import allocated_at as _allocated_at

STEP, DAY = 300_000, 86_400_000


def _captures(root):
    """One capture every 5 minutes over the 4 days before the read, one gzip member each (`capture.append`'s
    format): each market's open interest rising a little every capture, its other fields as read now."""
    t0 = NOW // STEP * STEP
    for i in range(4 * 288, -1, -1):
        t = t0 - i * STEP
        ctx = {c: [str(D(v[0]) - i * 10), *v[1:]] for c, v in CTX.items()}
        capture.append(root, {"t_ms": t, "ctx": ctx})


def _root(tmp_path):
    store.seed(tmp_path)
    in_service(tmp_path)                    # Momentum's v6, as production's register begins (timeframe mandate §5, lot 6)
    _allocated_at(tmp_path, "500", "2026-10-02T10:00:00.000Z")
    _captures(tmp_path)
    return tmp_path


def _written(root) -> dict:
    d = root / engine.DIR
    return {p.name: p.read_text() for p in sorted(d.rglob("*")) if p.is_file()}


def _opened(monkeypatch) -> list:
    """Every decompression of a day file: whole (`gzip.open`, outside a memo) or kept compressed (`_read_day`)."""
    out = []
    real_open, real_day = capture.gzip.open, capture._read_day
    monkeypatch.setattr(capture.gzip, "open", lambda p, *a, **k: out.append(str(p)) or real_open(p, *a, **k))
    monkeypatch.setattr(capture, "_read_day", lambda p: out.append(str(p)) or real_day(p))
    return out


def test_each_day_file_is_decompressed_once_for_the_open_interest_lookups(tmp_path, monkeypatch):
    root = _root(tmp_path)
    opened = _opened(monkeypatch)
    out = engine.pass_close(root, now_ms=NOW, read=read, contexts=contexts)
    assert out["status"] == "done" and out["issued"] == 1               # AVAX, as the engine's own scenes
    #: three markets, two lookups each, over the day files of 72 h and 24 h before: each decompressed once
    assert len(opened) == len(set(opened)) <= 3, opened


def test_the_pass_writes_exactly_what_it_wrote_without_the_memo(tmp_path, monkeypatch):
    """THE GOLDEN EQUALITY: the same pass, its lookups decompressing every time (the code before), writes the same
    bytes — recommendations, the close's record, the rules read again."""
    with_memo = _root(tmp_path / "memo")
    engine.pass_close(with_memo, now_ms=NOW, read=read, contexts=contexts)
    without = _root(tmp_path / "plain")
    monkeypatch.setattr(capture, "memo", nullcontext)
    engine.pass_close(without, now_ms=NOW, read=read, contexts=contexts)
    a, b = _written(with_memo), _written(without)
    assert a == b and any(r.get("instrument") == "AVAX" for r in engine.recommendations(without))
    #: the lookups did read the captures: AVAX's open interest of 72 h before is a captured one
    rs, _i, _c = preview.readings(["AVAX"], root=without, now_ms=NOW, read=read, contexts=contexts, one_thread=True)
    assert rs["AVAX"].oi_d3 == (D(CTX["AVAX"][0]) - 864 * 10, NOW // STEP * STEP - 864 * STEP)


def test_the_editor_s_threads_never_enter_the_memo(tmp_path, monkeypatch):
    """`capture.memo` is process-wide: a preview in the editor's threads reads without it, as before."""
    root = _root(tmp_path)
    entered = []
    monkeypatch.setattr(capture, "memo", lambda: entered.append(1) or nullcontext())
    preview.readings(["AVAX", "SUI"], root=root, now_ms=NOW, read=read, contexts=contexts)
    assert entered == []
    preview.readings(["AVAX", "SUI"], root=root, now_ms=NOW, read=read, contexts=contexts, one_thread=True)
    assert entered == [1]
