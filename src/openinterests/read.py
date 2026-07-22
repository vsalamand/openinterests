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
    )


def read_to_dict(read: Read) -> dict:
    return asdict(read)


def load_read(path) -> Read:
    return read_from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def dump_read(read: Read, path) -> None:
    Path(path).write_text(
        json.dumps(read_to_dict(read), ensure_ascii=False, indent=2), encoding="utf-8"
    )
