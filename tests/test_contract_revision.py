"""THE CODE APPLIES THE CONTRACT IN FORCE, NEVER ANOTHER (framing 74, lot 4).

`orders.revision.CONTRACT` is the one switch of what a revision changes in the code (lot 4B: the stop optional under R8).
It is held equal to the revision `docs/CONTRAT-CAPITAL.md` names in its heading — the contract Vincent alone revises,
protected by its hash (`tests/test_harness_rules.py`). The PR that applies R8 to the contract fails here until it
changes the switch too; a switch moved without the contract fails here as well: the stop is optional with the contract,
never before it."""
from __future__ import annotations

import re
from pathlib import Path

from openinterests.orders import revision

CONTRACT = Path(__file__).resolve().parents[1] / "docs" / "CONTRAT-CAPITAL.md"


def test_the_switch_is_the_revision_the_contract_names():
    head = CONTRACT.read_text(encoding="utf-8").splitlines()[0]
    named = re.search(r"\(révision (R\d+)\)", head)
    assert named, head
    assert revision.CONTRACT == named.group(1)


def test_the_stop_is_optional_from_r8_only():
    assert [revision.number(f"R{n}") >= 8 for n in (6, 7, 8, 9)] == [False, False, True, True]
