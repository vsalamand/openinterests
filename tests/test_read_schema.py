from __future__ import annotations

from openinterests.read import read_from_dict, read_to_dict, Read, Atom

MINIMAL = {
    "meta": {
        "asset": "BTC", "timestamp": "2026-07-16T12:28Z", "lens": "auction-market",
        "cadence": "daily-pre-asia", "state_path": "data/x-state.json",
        "lexicon_version": "0.5", "datetime_display": "Jul 16, 2026, 12:28 UTC",
        "frame_note": "AMT frame",
        "dominant_block": "Auction-market holds today.",
        "promotion_check": "Options promotes on an IV inversion.",
        "change_note": "OI trimmed 3.1% in 24h.",
    },
    "bias": "Balance into the print",
    "validity": {"snapshot": "S.", "horizon": "H.", "spot_display": "Spot $64,146."},
    "verdict": {"prose": "V at 64,100.",
                "atoms": [{"value": 64100, "display": "64,100", "pointer": "structure.vp_week.poc"}]},
    "bias_check": [],
    "story": [{"prose": "P1.", "atoms": []}, {"prose": "P2.", "atoms": []}],
    "levels": [{
        "direction": "up",
        "trigger": {"value": 65450, "display": "65,450", "pointer": "levels.bull_trigger_usd"},
        "distance_pct": {"value": 2.0, "display": "2.0", "pointer": "derived.dist_up_pct"},
        "spot_ref": {"value": 64146, "display": "64,146", "pointer": "structure.spot_usd"},
        "prose_chain": "chain", "guardrail": "guard", "atoms": [],
    }],
    "visuals": [{"kind": "structure-levels", "source": ["structure.spot_usd"], "caption": "c"}],
}


def test_round_trip_dict():
    read = read_from_dict(MINIMAL)
    assert isinstance(read, Read)
    assert read.verdict.atoms[0] == Atom(64100, "64,100", "structure.vp_week.poc")
    assert read.levels[0].trigger.value == 65450
    assert read.meta.dominant_block == "Auction-market holds today."
    assert read.meta.promotion_check == "Options promotes on an IV inversion."
    assert read.bias_check == []
    assert read_to_dict(read) == MINIMAL
