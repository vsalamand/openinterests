import json
from pathlib import Path

from openinterests.read import load_read
from openinterests.validate import validate_read

REPO = Path(__file__).resolve().parent.parent
EXEMPLAR = REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json"


def _state_without_context():
    """Fixture state with the macro correlations and the whole stablecoins block removed."""
    full = json.loads(
        (REPO / "tests" / "fixtures" / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8")
    )
    for k in ("corr_nq", "corr_dxy"):
        full.get("macro", {}).pop(k, None)
    full.pop("stablecoins", None)
    return full


def test_context_atoms_unresolved_when_fields_absent():
    read = load_read(EXEMPLAR)  # now carries macro.corr_nq/corr_dxy + stablecoins.change_* atoms
    violations = validate_read(read, _state_without_context())
    assert violations, "expected provenance violations when macro/stablecoin fields are absent"
    joined = " ".join(violations)
    assert any(
        p in joined for p in ("macro.corr_nq", "macro.corr_dxy", "stablecoins.change_7d_pct")
    ), joined
