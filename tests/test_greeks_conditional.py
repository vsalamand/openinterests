import json
from pathlib import Path

from openinterests.read import load_read
from openinterests.validate import validate_read

REPO = Path(__file__).resolve().parent.parent
EXEMPLAR = REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json"


def _state_without_greeks():
    """Fixture state with the options greek fields removed (Deribit unreachable / options absent)."""
    full = json.loads(
        (REPO / "tests" / "fixtures" / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8")
    )
    for k in ("gex_musd_1pct", "skew_7d_pts", "skew_30d_pts", "iv_front_pct", "iv_30d_pct"):
        full["options"].pop(k, None)
    return full


def test_greek_atom_unresolved_when_field_absent():
    read = load_read(EXEMPLAR)  # now carries options.gex_musd_1pct / skew / iv atoms
    violations = validate_read(read, _state_without_greeks())
    assert violations, "expected provenance violations when the options greeks are absent"
    joined = " ".join(violations)
    assert any(
        p in joined for p in ("options.gex_musd_1pct", "options.skew_7d_pts", "options.iv_front_pct")
    ), joined
