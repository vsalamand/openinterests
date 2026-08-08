"""A card's geometric ratio — one implementation, used by every surface.

Three places computed it independently (the agent book, the weekly, the
page), which is the twin-drift defect `docs/SURFACES.md` was created to
catch: the same fact, rendered from three functions, drifts the first time
one of them is edited alone.
"""
from __future__ import annotations


def card_rr(card: dict) -> "float | None":
    """The gain the card is going for, per unit of the risk its stop
    defines. `None` when the geometry is incomplete — a card the book
    cannot show is a card no total may count."""
    entry = (card.get("entry_zone") or {}).get("min")
    target = (card.get("targets") or [None])[0]
    inv = card.get("invalidation")
    if entry is None or target is None or inv is None:
        return None
    risk = abs(entry - inv)
    return abs(target - entry) / risk if risk else None
