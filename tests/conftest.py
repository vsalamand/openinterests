"""Suite-wide guards.

NO TEST WRITES A PRODUCTION JOURNAL. The panel's token meter appends to
`data/metrics.jsonl`, and a test run put five kilobytes of fabricated
`product: "panel"` rows into it — invisible, because that file is
gitignored and lives only on the VPS in production. Two test modules
import `analysis/panel.py` by two different routes (importlib by path, and
`from analysis import panel`), so they hold two module objects: patching
one leaves the other writing for real. The redirect goes through the
environment instead, which every module object reads.
"""
from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _journals_are_scratch(tmp_path, monkeypatch):
    monkeypatch.setenv("OI_METRICS_PATH", str(tmp_path / "metrics.jsonl"))
