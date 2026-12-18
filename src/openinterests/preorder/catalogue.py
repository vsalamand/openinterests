"""THE REVIEW'S CATALOGUE BY ID AND VERSION (technical design 2.0.0, AD-62, AD-68; contract `catalogue`): the rows of the
validated `CATALOGUE.md` a version serves, each with its family, horizons, colour, words long and short and its place in
the table. S1 served the packaged `v0001.json`, S2 serves `v0002.json` (S1's rows unchanged and S2's flows and
positioning; both built by `scripts/catalogue_build.py`, `v0001` kept so that a record naming it is read again); from S3
the night writes the person's versions and `current.json`, read first when present.

Every row's words are the table's (PO-REQ-51, PO-INV-4): `words` fills a row's slots with computed figures and adds
nothing. Pure but for reading the version's file."""
from __future__ import annotations

import json
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent / "catalogue"
PACKAGED = "v0002"
#: THE STATUS ROWS' IDS (contract `catalogue.status`)
CHECKING, NOTHING, NOT_READ, NO_TARGET = "CHECKING", "NOTHING", "NOT-READ", "NO-TARGET"
SHOWN = ("red", "amber")


class Catalogue:
    """ONE VERSION: its rows by `(id, horizon)`, the families' order, the selection's rules."""

    def __init__(self, doc: dict):
        self.doc = doc
        self.version = doc["version"]
        self.families = tuple(doc["families"])
        self.combined = {k: tuple(v) for k, v in (doc.get("combined") or {}).items()}
        self.repeats = frozenset(doc.get("repeats") or ())
        self.levels = dict(doc.get("levels") or {})
        self.max_chars = int(doc.get("max_chars") or 40)
        self.rows = tuple(doc["rows"])
        self._by = {(r["id"], h): r for r in self.rows for h in r["horizons"]}

    @property
    def ids(self) -> tuple:
        """The ids of the version, once each, in the table's order."""
        seen = []
        for r in sorted(self.rows, key=lambda r: r["order"]):
            if r["id"] not in seen:
                seen.append(r["id"])
        return tuple(seen)

    def row(self, fid: str, horizon: str) -> "dict | None":
        """The row of `fid` for `horizon`; None when the fact has no row in that horizon (not applicable there)."""
        return self._by.get((fid, horizon))

    def any_row(self, fid: str) -> "dict | None":
        return next((r for r in self.rows if r["id"] == fid), None)

    def family_rank(self, family: str) -> int:
        return self.families.index(family) if family in self.families else len(self.families)

    def level_name(self, kind: str, n: int = 0) -> str:
        """A level's short name on a row (PO-REQ-14): a key level by its period, a pivot by its kind, equal ones by their
        count."""
        return self.levels[kind].format(n=n)

    def words(self, row: dict, side: str, figures: "dict | None" = None, *, left_kind: "str | None" = None) -> tuple:
        """`(left, right)` of `row` on `side` (« long », « short »), its slots filled with `figures`; a right whose slots
        are not all given is empty (a rule without a past, PO-REQ-29). `left_kind`: T2's obstacle (`level`, `node`,
        `average`)."""
        figures = figures or {}
        left = row["left"][side] if left_kind is None else row["left_by"][left_kind][side]
        try:
            left = left.format(**figures)
        except KeyError:
            left = ""
        try:
            right = row["right"][side].format(**figures)
        except KeyError:
            right = ""
        return left, right

    def threshold(self, rule: str, horizon: str, default):
        """A review's own threshold the night moved for this person (`coach.versions.MOVABLE`, `<rule>@<horizon>`), else
        `default` (`preorder.rules`')."""
        got = (self.doc.get("thresholds") or {}).get(f"{rule}@{horizon}")
        return default if got is None else Decimal(str(got))

    def band_colour(self, fid: str, horizon: str, band: str) -> str:
        """The colour a band of `fid` is shown in (I2's amber band may turn red, its red band never moves): the band's
        own unless the night moved it."""
        if band == "red":
            return band
        return ((self.row(fid, horizon) or {}).get("band_colours") or {}).get(band, band)

    def rank(self, fid: str, horizon: str, band: "str | None" = None) -> Decimal:
        """A fact's effect kept for this person (`coach.effects.unit`'s key), 0 when none: the selection's order after the
        colour, lower is costlier (PO-REQ-12)."""
        ranks = self.doc.get("ranks") or {}
        unit = f"{fid}:{band}@{horizon}" if fid == "I2" and band in SHOWN else f"{fid}@{horizon}"
        got = ranks.get(unit)
        return Decimal(0) if got is None else Decimal(str(got))

    def status(self, fid: str, figures: "dict | None" = None) -> tuple:
        """A status row's words (both sides alike)."""
        return self.words(self.any_row(fid), "long", figures)


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=32)
def _own(path: str, mtime_ns: int) -> Catalogue:
    """A person's version, read once per write of its file."""
    return Catalogue(_read(Path(path)))


def _person(path: Path) -> "Catalogue | None":
    try:
        return _own(str(path), path.stat().st_mtime_ns)
    except FileNotFoundError:
        return None


@lru_cache(maxsize=8)
def _packaged(version: str) -> Catalogue:
    return Catalogue(_read(HERE / f"{version}.json"))


def load(version: "str | None" = None, *, person_dir=None) -> Catalogue:
    """THE CATALOGUE IN FORCE: `version` named, the packaged one of that name; else the person's `current.json` when the
    night wrote one (S3, `<root>/coach/<person>/catalogue/`), else the packaged `PACKAGED` (AD-68)."""
    if version is not None:
        own = None if person_dir is None else _person(Path(person_dir) / "catalogue" / f"{version}.json")
        return own or _packaged(version)
    current = None if person_dir is None else _person(Path(person_dir) / "catalogue" / "current.json")
    #: A VERSION BUILT ON AN OLDER PACKAGED ONE is not served: the packaged version in force until the night builds on it
    if current is not None and current.doc.get("base") == PACKAGED:
        return current
    return _packaged(PACKAGED)
