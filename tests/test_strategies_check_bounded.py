"""THE BUILDER'S CHECK, ONE AT A TIME FOR THE MACHINE (plan A6, lot 6, simplified 2026-11-17).

« Check » (`/api/strategies/ideas-preview`) judges a simple strategy on every market the facts pass keeps. With every
account able to ask it, the editor runs one at a time for the whole machine: a second asked meanwhile, from any
account, is refused at once with its reason — never queued, never run beside the first —, as the composed preview
already is (`strategy_editor.previewer`). The next one asked after it runs."""
from __future__ import annotations

import importlib.util
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _editor():
    spec = importlib.util.spec_from_file_location("strategy_editor", ROOT / "scripts" / "machine" / "strategy_editor.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_second_check_meanwhile_is_refused_at_once_and_the_next_one_runs(tmp_path):
    se = _editor()
    from openinterests.research.strategies import editor as ed
    started, release, ran = threading.Event(), threading.Event(), []

    def slow(body, now_ms):
        ran.append(body["who"])
        started.set()
        release.wait(5)
        return {"ok": body["who"]}
    check = se.checker(tmp_path, check=slow)
    first = threading.Thread(target=lambda: check({"who": "A"}))
    first.start()
    assert started.wait(5)
    with pytest.raises(ed.Refused, match="^Check busy · try again in a moment$"):
        check({"who": "B"})
    release.set()
    first.join(5)
    assert check({"who": "C"}) == {"ok": "C"} and ran == ["A", "C"]


def test_a_check_that_fails_frees_its_place(tmp_path):
    se = _editor()

    def broken(body, now_ms):
        raise RuntimeError("no data")
    check = se.checker(tmp_path, check=broken)
    for _ in range(2):
        with pytest.raises(RuntimeError):
            check({})
