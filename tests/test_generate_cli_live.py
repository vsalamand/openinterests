import os
from pathlib import Path

import pytest

from openinterests.__main__ import main

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures"

pytestmark = pytest.mark.skipif(
    not os.environ.get("ANTHROPIC_API_KEY"),
    reason="live generate CLI test needs ANTHROPIC_API_KEY (opt-in)",
)


def test_live_generate_writes_brief(tmp_path):
    out = tmp_path / "brief.md"
    rc = main(
        ["generate", "--asset", "BTC", "--state", str(FIX / "2026-07-16-1228Z-state.json"),
         "--out", str(out), "--no-judge", "--effort", "medium"],
    )
    assert rc == 0
    assert out.read_text(encoding="utf-8").strip()
