import json
from pathlib import Path

from openinterests.read import load_read
from openinterests.validate import validate_read

REPO = Path(__file__).resolve().parent.parent
EXEMPLAR = REPO / "exemplars" / "BTC-auction-2026-07-16-1228Z.read.json"


def _state_without_crossvenue():
    """Minimal state whose perps LACKS the cross-venue fields (Hyperliquid unreachable)."""
    full = json.loads(
        (REPO / "tests" / "fixtures" / "2026-07-16-1228Z-state.json").read_text(encoding="utf-8")
    )
    for k in ("funding_8h_pct_hl", "funding_divergence_pts", "oi_btc_hl", "oi_btc_total"):
        full["perps"].pop(k, None)
    return full


def test_crossvenue_atom_unresolved_when_field_absent():
    read = load_read(EXEMPLAR)  # carries perps.funding_8h_pct_hl / perps.oi_btc_total atoms
    violations = validate_read(read, _state_without_crossvenue())
    assert violations, "expected provenance violations when cross-venue fields are absent"
    joined = " ".join(violations)
    assert "perps.funding_8h_pct_hl" in joined or "perps.oi_btc_total" in joined, joined
