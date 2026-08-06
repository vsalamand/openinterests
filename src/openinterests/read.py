from __future__ import annotations

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path


@dataclass
class Atom:
    value: float
    display: str
    pointer: str


@dataclass
class Meta:
    asset: str
    timestamp: str
    lens: str
    cadence: str
    state_path: str
    lexicon_version: str
    datetime_display: str
    frame_note: str
    dominant_block: str
    promotion_check: str
    change_note: str


@dataclass
class Validity:
    snapshot: str
    horizon: str
    spot_display: str


@dataclass
class Block:
    prose: str
    atoms: list = field(default_factory=list)  # list[Atom]


@dataclass
class Level:
    direction: str  # "up" | "down"
    trigger: Atom
    distance_pct: Atom
    spot_ref: Atom
    prose_chain: str
    guardrail: str
    atoms: list = field(default_factory=list)  # list[Atom]
    # Structured trade-plan endpoints (optional): let the renderer compute the
    # deterministic risk/reward line without parsing prose.
    first_target: "Atom | None" = None
    invalidation: "Atom | None" = None
    # Setup grade A|B|C (optional): the read's declared conviction for this
    # branch. Feeds the card's confidence field — the calibration hook.
    grade: "str | None" = None


@dataclass
class VisualSpec:
    kind: str
    source: list = field(default_factory=list)  # list[str]
    caption: str = ""


@dataclass
class Read:
    meta: Meta
    bias: str
    validity: Validity
    verdict: Block
    bias_check: list = field(default_factory=list)  # list[Block]
    story: list = field(default_factory=list)   # list[Block]
    levels: list = field(default_factory=list)  # list[Level]
    visuals: list = field(default_factory=list)  # list[VisualSpec]
    # Optional one-sentence tension opener (CDO decision 2026-08-06,
    # Vincent's go): the day's conflict staged from two state facts,
    # rendered above the Decision Box. A Block like any other — its
    # numbers gate and lint identically. None on pre-existing reads.
    hook: "Block | None" = None


def _atom(d: dict) -> Atom:
    return Atom(value=d["value"], display=d["display"], pointer=d["pointer"])


def _block(d: dict) -> Block:
    return Block(prose=d["prose"], atoms=[_atom(a) for a in d.get("atoms", [])])


def _level(d: dict) -> Level:
    return Level(
        direction=d["direction"],
        trigger=_atom(d["trigger"]),
        distance_pct=_atom(d["distance_pct"]),
        spot_ref=_atom(d["spot_ref"]),
        prose_chain=d["prose_chain"],
        guardrail=d["guardrail"],
        atoms=[_atom(a) for a in d.get("atoms", [])],
        first_target=_atom(d["first_target"]) if d.get("first_target") else None,
        invalidation=_atom(d["invalidation"]) if d.get("invalidation") else None,
        grade=(d["grade"] if d.get("grade") in ("A", "B", "C") else None),
    )


def read_from_dict(d: dict) -> Read:
    return Read(
        meta=Meta(**d["meta"]),
        bias=d["bias"],
        validity=Validity(**d["validity"]),
        verdict=_block(d["verdict"]),
        bias_check=[_block(b) for b in d.get("bias_check", [])],
        story=[_block(b) for b in d.get("story", [])],
        levels=[_level(l) for l in d.get("levels", [])],
        visuals=[VisualSpec(kind=v["kind"], source=list(v.get("source", [])),
                            caption=v.get("caption", "")) for v in d.get("visuals", [])],
        hook=_block(d["hook"]) if d.get("hook") else None,
    )


def branch_rr(lv: Level) -> "float | None":
    """First-target reward/risk ratio from the structured endpoints."""
    if lv.first_target is None or lv.invalidation is None:
        return None
    trig = float(lv.trigger.value)
    risk = abs(float(lv.invalidation.value) - trig)
    if not risk:
        return None
    return abs(float(lv.first_target.value) - trig) / risk


#: Assumed execution friction per product, in R (hypotheses documented in
#: analysis/cost_per_trade.py; FIXED for round 1 — geometry freeze
#: 2026-08-05). The 2:1 minimum is evaluated NET of it: an intraday branch
#: showing a 2.1 geometric ratio is 1.9 after the friction its own text
#: assumes — publishing that as tradable lies (panel 2026-08-05).
FRICTION_R = {"swing": 0.1, "intraday": 0.2}


def friction_for(cadence: "str | None") -> float:
    """Friction constant for a read's cadence string."""
    return FRICTION_R["swing"] if "swing" in (cadence or "") else FRICTION_R["intraday"]


def effective_grade(lv: Level, friction: float = 0.0) -> "str | None":
    """The declared grade, demoted to C when the computed R:R — net of the
    product's friction — is under the 2:1 minimum. The rubric says C in
    that case, and the deterministic number outranks the model's
    declaration (observed slip 2026-07-30: 'Setup B' on a 0.7 R:R
    branch)."""
    rr = branch_rr(lv)
    if lv.grade in ("A", "B") and rr is not None and rr - friction < 2.0:
        return "C"
    return lv.grade


def read_to_dict(read: Read) -> dict:
    d = asdict(read)
    # Optional endpoints: omit when unset so dict round-trips stay exact.
    for lv in d.get("levels", []):
        for key in ("first_target", "invalidation", "grade"):
            if lv.get(key) is None:
                lv.pop(key, None)
    if d.get("hook") is None:
        d.pop("hook", None)
    return d


def load_read(path) -> Read:
    return read_from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def dump_read(read: Read, path) -> None:
    Path(path).write_text(
        json.dumps(read_to_dict(read), ensure_ascii=False, indent=2), encoding="utf-8"
    )
