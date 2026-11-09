"""THE FAMILIES AVAILABLE TO THE ADMIN TOOL — one line per family.

Adding a family is writing its module and its tests, then one line here.
Nothing else in the product changes.
"""
from __future__ import annotations

from . import range_reclaim, value_pullback
from .family import FIXED

FAMILIES = {value_pullback.FAMILY: value_pullback,
            range_reclaim.FAMILY: range_reclaim}


def get(name: str):
    if name not in FAMILIES:
        raise KeyError(f"no family {name!r} (available: {sorted(FAMILIES)})")
    return FAMILIES[name]


def activation_refusal(module) -> "str | None":
    """Why a family cannot be activated, or `None`. A family that declares
    an exit recomputed during the trade needs the pilot to call its code
    under the trade's own version — a capability that does not exist yet."""
    recalculees = sorted(k for k, v in module.EXITS.items() if v != FIXED)
    if recalculees:
        return (f"{module.FAMILY} declares exits recomputed during the trade "
                f"({', '.join(recalculees)}); only fixed exits can be activated")
    return None
