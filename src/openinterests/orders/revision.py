"""THE CAPITAL CONTRACT'S REVISION THE CODE APPLIES (framing 74, lot 4; `docs/CONTRAT-CAPITAL.md`, Vincent's alone).

R7 makes the stop of every order mandatory and pauses new entries while a position has no stop (§2.1, §2.2, §2.3,
§3.1); R8 — proposed in `docs/CONTRAT-CAPITAL.R8.proposed.md`, validated as a product decision by Vincent on 2026-11-27
(« ok », decision page v3), applied only when he writes it into the contract and its hash — makes the stop of a MANUAL
trade optional (its size typed, its leverage chosen or read, no max loss without a stop) and removes the pause.

THE ONE SWITCH (`stop_optional`): every path of lot 4B reads it, none reads the contract's text. `CONTRACT` names the
revision in force; `tests/test_contract_revision.py` holds it equal to the contract's own heading, so the PR that applies
R8 to the contract fails its CI until it changes this line too — the stop becomes optional with the contract, never
before it. The Target's being optional (lot 4A) depends on no revision: R7 never requires a Target."""
from __future__ import annotations

#: THE REVISION OF `docs/CONTRAT-CAPITAL.md` IN FORCE — its heading's « (révision R<n>) »
CONTRACT = "R7"


def number(rev: "str | None" = None) -> int:
    """« R8 » → 8."""
    return int(str(rev or CONTRACT).lstrip("R"))


def stop_optional() -> bool:
    """A MANUAL TRADE MAY ENTER WITHOUT A STOP, AND NO POSITION WITHOUT ONE PAUSES NEW ENTRIES: R8 and after."""
    return number() >= 8
