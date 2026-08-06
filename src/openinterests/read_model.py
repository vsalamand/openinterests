"""Pydantic mirror of the Read dataclasses for structured output.

No `from __future__ import annotations` here — Pydantic v2 resolves the
`list[...]` generics at runtime cleanly without it on Python 3.9.
"""
from pydantic import BaseModel, ConfigDict, field_validator

from openinterests.read import Read, read_from_dict, read_to_dict


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AtomModel(_Base):
    value: float
    display: str
    pointer: str


class MetaModel(_Base):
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


class ValidityModel(_Base):
    snapshot: str
    horizon: str
    spot_display: str


class BlockModel(_Base):
    prose: str
    atoms: list[AtomModel] = []


class LevelModel(_Base):
    direction: str
    trigger: AtomModel
    distance_pct: AtomModel
    spot_ref: AtomModel
    prose_chain: str
    guardrail: str
    atoms: list[AtomModel] = []
    first_target: "AtomModel | None" = None
    invalidation: "AtomModel | None" = None
    grade: "str | None" = None  # 'A' | 'B' | 'C' setup grade -> card confidence

    @field_validator("grade")
    @classmethod
    def _grade_ok(cls, v):
        if v is not None and v not in ("A", "B", "C"):
            raise ValueError("grade must be A, B or C")
        return v


class VisualSpecModel(_Base):
    kind: str
    source: list[str] = []
    caption: str = ""


class ReadModel(_Base):
    meta: MetaModel
    bias: str
    validity: ValidityModel
    verdict: BlockModel
    bias_check: list[BlockModel] = []
    story: list[BlockModel] = []
    levels: list[LevelModel] = []
    visuals: list[VisualSpecModel] = []
    hook: "BlockModel | None" = None


def read_from_model(model: ReadModel) -> Read:
    return read_from_dict(model.model_dump())


def read_to_model(read: Read) -> ReadModel:
    return ReadModel(**read_to_dict(read))
