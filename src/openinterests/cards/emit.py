"""Card emission (SPEC §8.2), adapted to this pipeline.

The spec suggests extracting a JSON block produced by the LLM. This repo
already forces the trade plan through a STRUCTURED schema (Level.trigger /
first_target / invalidation atoms, provenance-checked against the facts
file), so cards are DERIVED deterministically from the gated read instead —
no second extraction, no chance of narrative/card divergence. The card is
still emitted at generation time only, validated, hashed and journaled.

Both directional branches become cards: they are conditional breakout plans,
and an untriggered side resolves `no_fill` (a tracked metric, not a failure).
"""
from __future__ import annotations

import hashlib
from datetime import timedelta

from openinterests.cards import journal as journal_mod
from openinterests.cards.schema import (
    CardSource, EntryZone, SetupCard, iso, new_card_id, parse_iso,
)

#: Horizon fixed by the pipeline, inside the validator's bounds (SPEC §4).
HORIZON = {"swing": timedelta(days=5), "intraday": timedelta(hours=12)}


def cards_from_read(read, brief_md: str, model_id: str) -> tuple:
    """Derive setup cards from a gated read. Returns (cards, errors).

    A branch missing its structured endpoints (first_target/invalidation) is
    skipped with an explicit error; a branch failing validation is rejected
    the same way. The narrative is never blocked by a bad card (SPEC §4).
    """
    cadence = read.meta.cadence or ""
    timeframe = "swing" if "swing" in cadence else "intraday"
    created = parse_iso(_norm_ts(read.meta.timestamp))
    source = CardSource(
        brief_id=read.meta.timestamp,
        brief_hash=hashlib.sha256(brief_md.encode("utf-8")).hexdigest(),
        lexicon_version=read.meta.lexicon_version,
        model_id=model_id,
    )
    cards, errors = [], []
    for lv in read.levels:
        if lv.first_target is None or lv.invalidation is None:
            errors.append(f"{lv.direction}: missing structured first_target/invalidation")
            continue
        trigger = float(lv.trigger.value)
        try:
            cards.append(SetupCard(
                card_id=new_card_id(),
                created_at=iso(created),
                source=source,
                asset=read.meta.asset,
                timeframe=timeframe,
                direction="long" if lv.direction == "up" else "short",
                entry_zone=EntryZone(min=trigger, max=trigger),
                invalidation=float(lv.invalidation.value),
                targets=[float(lv.first_target.value)],
                horizon_expiry=iso(created + HORIZON[timeframe]),
                confidence="mod",
            ))
        except ValueError as e:
            errors.append(f"{lv.direction}: {e}")
    return cards, errors


def _norm_ts(ts: str) -> str:
    """Read timestamps are minute-precision ('2026-07-28T06:30Z'); cards use seconds."""
    return ts.replace("Z", ":00Z") if ts.count(":") == 1 else ts


def emit_cards(read, brief_md: str, model_id: str, journal_path,
               now_iso: str) -> tuple:
    """Validate + journal the cards for one brief. Returns (n_emitted, errors)."""
    cards, errors = cards_from_read(read, brief_md, model_id)
    for card in cards:
        journal_mod.emit_event(card, now_iso, journal_path)
    return len(cards), errors
