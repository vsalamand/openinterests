"""Setup Card v1 — Pydantic models + emission-time validation (SPEC §4).

A card is IMMUTABLE after emission: the canonical hash taken at emission is
the proof of anteriority; any correction is a new journal event, never a
rewrite.
"""
from datetime import datetime, timezone

import hashlib
import json
import uuid

from pydantic import BaseModel, ConfigDict, model_validator

ISO = "%Y-%m-%dT%H:%M:%SZ"

#: Horizon bounds by timeframe (SPEC §4), in seconds.
HORIZON_BOUNDS = {
    "swing": (2 * 86400, 7 * 86400),
    "intraday": (4 * 3600, 24 * 3600),
}


def norm_ts(ts: str) -> str:
    """Callers pass either minute-precision ('...T06:30Z') or full-second
    timestamps; every `parse_iso` call in cards/ goes through this first
    (shared, 2026-08-09 — was duplicated in cards/emit.py and
    cards/ruleset.py, the exact stale-twin risk this project tracks)."""
    return ts.replace("Z", ":00Z") if ts.count(":") == 1 else ts


def parse_iso(ts: str) -> datetime:
    return datetime.strptime(ts, ISO).replace(tzinfo=timezone.utc)


def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime(ISO)


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class EntryZone(_Base):
    min: float
    max: float


class CardSource(_Base):
    brief_id: str
    brief_hash: str
    lexicon_version: str
    model_id: str


class SetupCard(_Base):
    card_id: str
    created_at: str
    source: CardSource
    asset: str                       # BTC | ETH
    timeframe: str                   # swing | intraday
    direction: str                   # long | short | flat
    entry_zone: "EntryZone | None"
    invalidation: "float | None"
    targets: "list[float] | None"
    horizon_expiry: str
    confidence: str                  # low | mod | high
    status: str = "open"
    # Deterministic market-context snapshot at emission (added 2026-07-30):
    # the research payload that lets the cohort analysis slice outcomes by
    # regime/flows six months from now. Free-form dict, hashed with the card,
    # never used by the resolver. Optional — pre-existing cards carry None.
    context: "dict | None" = None
    # Ruleset stamp (2026-08-09, versioned iteration): which version of the
    # rules produced this card. Hashed with the card — a rule change without
    # a bump is the one remaining measurement sin. Pre-v2 cards carry None.
    ruleset: "str | None" = None
    # Trade-management rule the RESOLVER applies after the fill (part of the
    # hashed plan of record: the prediction includes how it is managed).
    # swing-2.0: {"partial_frac": 0.5, "partial_r": 0.5,
    # "be_after_partial": true}. None = hold to target-or-stop (v1 rule).
    management: "dict | None" = None

    @model_validator(mode="after")
    def _validate(self):
        if self.asset not in ("BTC", "ETH"):
            raise ValueError(f"asset must be BTC or ETH, got {self.asset!r}")
        if self.timeframe not in HORIZON_BOUNDS:
            raise ValueError(f"timeframe must be swing or intraday, got {self.timeframe!r}")
        if self.direction not in ("long", "short", "flat"):
            raise ValueError(f"direction must be long/short/flat, got {self.direction!r}")
        if self.confidence not in ("low", "mod", "high"):
            raise ValueError(f"confidence must be low/mod/high, got {self.confidence!r}")
        if self.status != "open":
            raise ValueError("a card is always emitted with status 'open'")

        if self.direction == "flat":
            if self.entry_zone is not None or self.invalidation is not None \
                    or self.targets is not None:
                raise ValueError("flat card must carry null entry_zone/invalidation/targets")
        else:
            if self.entry_zone is None or self.invalidation is None or not self.targets:
                raise ValueError("directional card needs entry_zone, invalidation and targets")
            if not 1 <= len(self.targets) <= 2:
                raise ValueError("targets: 1 to 2 levels")
            z = self.entry_zone
            if z.min > z.max:
                raise ValueError("entry_zone.min must be <= entry_zone.max")
            if self.direction == "long":
                if not (self.invalidation < z.min <= z.max < min(self.targets)):
                    raise ValueError(
                        "long ordering violated: need invalidation < entry_zone < targets")
            else:  # short
                if not (self.invalidation > z.max >= z.min > max(self.targets)):
                    raise ValueError(
                        "short ordering violated: need targets < entry_zone < invalidation")

        lo, hi = HORIZON_BOUNDS[self.timeframe]
        span = (parse_iso(self.horizon_expiry) - parse_iso(self.created_at)).total_seconds()
        if not lo <= span <= hi:
            raise ValueError(
                f"horizon_expiry out of bounds for {self.timeframe}: "
                f"{span / 3600:.1f}h not in [{lo / 3600:.0f}h, {hi / 3600:.0f}h]")
        return self


def new_card_id() -> str:
    return str(uuid.uuid4())


def canonical_hash(card: SetupCard) -> str:
    """SHA-256 of the canonical JSON (sorted keys, compact separators)."""
    payload = json.dumps(card.model_dump(), sort_keys=True,
                         separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
