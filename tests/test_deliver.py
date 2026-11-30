"""The one delivery chain (`scripts/deliver.py`): the Mainnet gestures it prints pass the Mainnet guard as written —
the chain never needs a wrapper that would hide them from it (the escape #1573 closed)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_every_mainnet_gesture_printed_passes_the_guard_without_a_click(monkeypatch, tmp_path):
    deliver, guard = _load("deliver"), _load("mainnet_guard")
    sha = "3131a32c344beb3533700d0f80df910d428ee832"
    monkeypatch.setattr(guard, "on_main", lambda s: s == sha)
    printed = deliver.gestures(sha, Path.home() / ".cache" / "openinterests" / f"oi-{sha}.bundle")
    commands = [x for x in printed.split("\n") if x and not x.startswith(("#", "C="))]
    assert len(commands) == 3
    for c in commands:
        c = c.replace("$C", deliver.SSH)
        assert guard.reason(c, installed=lambda: True, confirmed=tmp_path / "none.json") is None, c


def test_a_commit_outside_main_is_never_installed_by_the_printed_gestures(monkeypatch, tmp_path):
    deliver, guard = _load("deliver"), _load("mainnet_guard")
    sha = "f" * 40
    monkeypatch.setattr(guard, "on_main", lambda s: False)
    printed = deliver.gestures(sha, Path("/tmp/x.bundle"))
    swap = next(x for x in printed.split("\n") if "mainnet-swap.sh" in x).replace("$C", deliver.SSH)
    assert guard.reason(swap, installed=lambda: True, confirmed=tmp_path / "none.json")
