"""Shadow control cards — the silent no-LLM cohort (docs/SHADOW-CARDS.md).

For every published full brief, two MECHANICAL cards derived from the
state's levels block alone: entry at one trigger, stop at the other,
target at a fixed 2R. Emitted to a SEPARATE journal, never published,
never mixed into the product cohort. At round boundaries they answer the
selection-layer question in its cleanest forward form: does the agent's
read beat bare structure?

Collection starts day one because it cannot be backfilled (2026-08-02,
Vincent: "pourquoi ne pas commencer tout de suite ?").
"""
from __future__ import annotations

from openinterests.cards import journal as journal_mod
from openinterests.cards.emit import HORIZON, _context, _norm_ts
from openinterests.cards.schema import iso, parse_iso
from openinterests.cards.schema import (
    CardSource, EntryZone, SetupCard, new_card_id)

SHADOW_MODEL_ID = "control-2R"  # not a model: the mechanical rule's name


class _ControlLevel:
    """Just enough of a Level for emit._context's snapshot fields."""

    def __init__(self, direction: str, trigger: float):
        self.direction = direction
        self.grade = None
        self.first_target = None
        self.invalidation = None

        class _Atom:
            def __init__(self, v):
                self.value = v
        self.trigger = _Atom(trigger)


def build_control_cards(state: dict, *, asset: str, timeframe: str,
                        created_iso: str, lexicon_version: str) -> list:
    """The fixed control pair (SHADOW-CARDS.md rules). [] when the state
    carries no usable trigger geometry."""
    levels = state.get("levels") or {}
    bull, bear = levels.get("bull_trigger_usd"), levels.get("bear_trigger_usd")
    if not isinstance(bull, (int, float)) or not isinstance(bear, (int, float)):
        return []
    bull, bear = float(bull), float(bear)
    if bull <= bear:
        return []
    created = parse_iso(_norm_ts(created_iso))
    source = CardSource(brief_id=_norm_ts(created_iso), brief_hash="0" * 64,
                        lexicon_version=lexicon_version,
                        model_id=SHADOW_MODEL_ID)
    out = []
    for direction, entry, stop in (("long", bull, bear), ("short", bear, bull)):
        risk = abs(entry - stop)
        target = entry + 2 * risk if direction == "long" else entry - 2 * risk
        if target <= 0:
            continue
        lv = _ControlLevel("up" if direction == "long" else "down", entry)
        out.append(SetupCard(
            card_id=new_card_id(),
            created_at=iso(created),
            source=source,
            asset=asset,
            timeframe=timeframe,
            direction=direction,
            entry_zone=EntryZone(min=entry, max=entry),
            invalidation=stop,
            targets=[round(target, 2)],
            horizon_expiry=iso(created + HORIZON[timeframe]),
            confidence="mod",
            context=_context(state, lv, 2.0),
        ))
    return out


def emit_control_cards(state: dict, *, asset: str, timeframe: str,
                       now_iso: str, lexicon_version: str,
                       shadow_path) -> int:
    """Journal the control pair, deduped against still-open shadow cards
    with the identical plan (same-day regenerations must not double-count).
    Returns the number emitted; never raises past the caller's guard."""
    cards = build_control_cards(state, asset=asset, timeframe=timeframe,
                                created_iso=now_iso,
                                lexicon_version=lexicon_version)
    if not cards:
        return 0
    jstate = journal_mod.cards_state(journal_mod.load_events(shadow_path))
    open_plans = {
        (c["timeframe"], c["direction"], c["entry_zone"]["min"],
         c["invalidation"], tuple(c["targets"]))
        for s in jstate.values() if s["status"] in ("open", "filled")
        for c in [s["card"]]
    }
    n = 0
    for card in cards:
        key = (card.timeframe, card.direction, card.entry_zone.min,
               card.invalidation, tuple(card.targets))
        if key in open_plans:
            continue
        journal_mod.emit_event(card, now_iso, shadow_path)
        n += 1
    return n
