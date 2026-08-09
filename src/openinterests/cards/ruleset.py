"""Ruleset versioning — the contract of docs/RULESET.md (2026-08-09).

Frozen rounds are gone (Vincent, 2026-08-09): rules may change any week,
but every card is stamped with the RULESET VERSION that produced it, so
the journal slices cleanly by version and a rule change without a bump
is the one remaining sin. Per-product versions — the two products iterate
on their own clocks (Vincent: "peut-être a-t-on des rounds par produit").

Every constant here is part of the pre-registration: changing any value
REQUIRES a version bump and a dated changelog line in docs/RULESET.md.
"""
from __future__ import annotations

#: Active ruleset per timeframe. intraday stays at 1.x (the launch ruleset)
#: until the decorrelated session product replaces it (INTRADAY-V2-PLAN).
#: swing-2.1 (2026-08-10, Vincent: "la règle n'est pas bonne… je veux
#: revoir les règles du round swing v2 pour valider"): the MANAGEMENT half
#: of swing-2.0 is SUSPENDED before its first card — the filter launches
#: alone; a validated management rule ships as swing-2.2
#: (docs/SWING-V2-RULES-REVIEW.md is the validation document).
RULESET = {"swing": "swing-2.1", "intraday": "intraday-1.0"}

#: Trade management applied by the resolver to FILLED cards of a ruleset.
#: swing-2.0 never emitted a card (suspended pre-launch); its entry stays
#: for the changelog's sake. swing-2.1 carries none.
MANAGEMENT = {
    "swing-2.0": {"partial_frac": 0.5, "partial_r": 0.5,
                  "be_after_partial": True},
}

#: Cumulative-R stop per version (pooled product cards): a version that
#: reaches this stops itself — pre-registered, no discussion needed.
VERSION_STOP_R = -15.0


def management_for(ruleset: "str | None") -> "dict | None":
    return MANAGEMENT.get(ruleset or "")


def emission_filter_reason(timeframe: str, setup_type: "str | None",
                           regime: "str | None") -> "str | None":
    """swing-2.0 emission filter: no breakout card in ranging regime —
    every round-1 breakout fill (5/5) died at the full stop, all emitted
    in ranging. Returns the human-readable reason, or None (publish).
    The filtered card is still journaled in the filtered arm and resolved
    identically: published-vs-filtered is the comparison, at full N."""
    if not (RULESET.get(timeframe) or "").startswith("swing-2"):
        return None
    if setup_type == "breakout" and regime == "ranging":
        return "breakout in ranging regime"
    return None
