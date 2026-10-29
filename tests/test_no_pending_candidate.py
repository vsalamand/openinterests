"""NO CANDIDATE PIN REACHES MAIN UNDECIDED (the four journeys, 2026-10-29): a visible change waiting for Vincent's
grouped validation is listed under « candidate » in its VALIDATED.json; validated, it moves into « states », refused,
the text goes back — either way the block is gone before a merge, so a pending candidate is never merged silently."""
from __future__ import annotations

import json
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"


def test_no_validated_manifest_holds_a_pending_candidate():
    pending = [str(p.relative_to(FIXTURES)) for p in sorted(FIXTURES.rglob("VALIDATED.json"))
               if "candidate" in json.loads(p.read_text())]
    assert pending == [], f"candidates awaiting Vincent's decision: {pending}"
