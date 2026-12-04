"""The legacy diagnostic workflow can only be dispatched explicitly."""
from __future__ import annotations

from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "tests.yml"


def _triggers() -> dict:
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    # YAML 1.1 reads the bare key `on` as the boolean True
    return doc.get("on", doc.get(True))


def test_diagnostics_require_manual_dispatch_regardless_of_branch():
    assert set(_triggers()) == {"workflow_dispatch"}


def test_manual_diagnostic_resolves_the_default_base():
    assert 'if [ -z "$BASE" ]; then BASE=$(git rev-parse origin/main); fi' in WORKFLOW.read_text(encoding="utf-8")
