"""THE REVIEW'S CATALOGUE BY ID AND VERSION (technical design 2.0.0, AD-62, AD-68; contract `catalogue`): the rows of the
validated `CATALOGUE.md` a version serves, each with its family, horizons, colour, words long and short and its place in
the table. S1 served the packaged `v0001.json`, S2 `v0002.json` (S1's rows unchanged and S2's flows and positioning),
S3 `v0003.json` (PRD 4.5's words: G1 « Target too close » and its R proof, T2 naming its average, PROFILE), S5
`v0004.json` (design 2.7.0, AD-99, AD-100: S5's rows, G7 and T3 recorded only, and the thresholds it packages: I1 swing
at 0.45 ATR 1h, I7 at 2.0× its Volatility), S6 and S7 serve `v0005.json` (design 2.8.0, AD-121: the profiles' I6 and
T6, I5 swing, T1's node obstacles, D10, G13, I8, G8, and the reads they need), S8 serves `v0006.json` (design 2.9.0,
AD-123: G14 and C1 in Momentum after Trend, C1 shown white, G13 shown, G4 over D2 and G13), S9 serves
`v0007.json` (design 2.10.0, AD-124: I4 in Liquidations, shown); all built by `scripts/catalogue_build.py`, each
kept so that a record naming it is read again; from S3 the night writes the person's versions and `current.json`, read first when present.

Every row's words are the table's (PO-REQ-51, PO-INV-4): `words` fills a row's slots with computed figures and adds
nothing. Pure but for reading the version's file."""
from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent / "catalogue"
PACKAGED = "v0007"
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

    def words(self, row: dict, side: str, figures: "dict | None" = None, *, left_kind: "str | None" = None,
              right_kind: "str | None" = None) -> tuple:
        """`(left, right)` of `row` on `side` (« long », « short »), its slots filled with `figures`; a right whose slots
        are not all given is empty (a rule without a past, PO-REQ-29). `left_kind`: T2's obstacle (`level`, `node`,
        `average`); `right_kind`: which of a row's proofs (v0003: G1's `market` or `r`, PROFILE's `usd` or `r`), the
        row's own when the version has none of that kind."""
        figures = figures or {}
        left = row["left"][side] if left_kind is None else row["left_by"][left_kind][side]
        try:
            left = left.format(**figures)
        except KeyError:
            left = ""
        rights = (row.get("right_by") or {}).get(right_kind) if right_kind is not None else None
        try:
            right = (rights or row["right"])[side].format(**figures)
        except KeyError:
            right = ""
        return left, right

    def threshold(self, rule: str, horizon: str, default):
        """A review's own threshold the night moved for this person (`coach.versions.MOVABLE`, `<rule>@<horizon>`), else
        the version's packaged value (`thresholds_packaged`, design 2.7.0, AD-99: from v0004), else `default`
        (`preorder.rules`')."""
        got = (self.doc.get("thresholds") or {}).get(f"{rule}@{horizon}")
        return self.packaged_threshold(rule, horizon, default) if got is None else Decimal(str(got))

    def packaged_threshold(self, rule: str, horizon: str, default):
        """The version's packaged value of `rule` for `horizon` (AD-99), else `default`: what a person's steps are
        bounded around (`coach.versions.threshold_step`'s `packaged`)."""
        got = (self.doc.get("thresholds_packaged") or {}).get(f"{rule}@{horizon}")
        return default if got is None else Decimal(str(got))

    def reads(self, source: str) -> bool:
        """Whether this version's facts read `source` (design 2.5.0, AD-94, AD-100: `reads: {predicted_funding: true}`
        from v0004); v0001 to v0003 read none, so their reviews are unchanged."""
        return bool((self.doc.get("reads") or {}).get(source))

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

    def status(self, fid: str, figures: "dict | None" = None, side: str = "long") -> tuple:
        """A status row's words on the order's `side`: alike on both sides but the tick's from v0006 (round 29,
        « ✓ Nothing against your long », « your short »)."""
        return self.words(self.any_row(fid), side, figures)


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


STOP_FAMILY = "Stop"


def split_stop(doc: dict) -> None:
    """Each Stop row of several horizons split into one row per horizon, same words: a person's colour moves for one
    horizon (S3, `coach.versions`)."""
    rows = []
    for row in doc["rows"]:
        if row.get("family") == STOP_FAMILY and len(row["horizons"]) > 1:
            rows += [dict(json.loads(json.dumps(row)), horizons=[h]) for h in row["horizons"]]
        else:
            rows.append(row)
    doc["rows"] = rows


#: THE STATUS ROWS, never a proposal
STATUS_IDS = frozenset((CHECKING, NOTHING, NOT_READ, NO_TARGET))
#: A READING ROW NO ANSWER COLOURS (PRD 4.6, PO-REQ-92: « never colour C1, white by its row »): never proposed, never
#: moved, white whatever his answers (round 29: never green, never « confirmed »)
NEVER_COLOURED = frozenset(("C1",))


def _decided_units(decided) -> dict:
    """`{(fact, horizon): state}` of his answers (technical design 2.6.0, AD-104): a unit `<fact>@<horizon>` (I2's
    banded units, the status rows and `NEVER_COLOURED` never), a state « shown » or « trace »; anything else never
    read."""
    out = {}
    for u, d in (decided.items() if isinstance(decided, dict) else ()):
        if not isinstance(u, str) or not isinstance(d, dict) or ":" in u or "@" not in u:
            continue
        fid, horizon = u.rsplit("@", 1)
        if d.get("state") in ("shown", "trace") and fid not in STATUS_IDS | NEVER_COLOURED and fid != "I2":
            out[(fid, horizon)] = d["state"]
    return out


def answerable(unit) -> bool:
    """A UNIT HIS ANSWER CAN MOVE: one `apply_decided` reads (adversarial review of #1792 c7225082: I2's bands are fixed
    by design, never asked, never proposed)."""
    return bool(_decided_units({unit: {"state": "shown"}}))


def split_decided(doc: dict, decided) -> None:
    """Each row of a fact Vincent answered on, of several horizons, split into one row per horizon, same words: his
    answer names one horizon (« Intraday: orange from Mar 2 »), never the other's."""
    ids = {fid for fid, _h in _decided_units(decided)}
    rows = []
    for row in doc["rows"]:
        if row["id"] in ids and len(row["horizons"]) > 1:
            rows += [dict(json.loads(json.dumps(row)), horizons=[h]) for h in row["horizons"]]
        else:
            rows.append(row)
    doc["rows"] = rows


def apply_decided(doc: dict, decided) -> None:
    """HIS ANSWERS ON THE ROWS (PO-REQ-92, PO-REQ-94; AD-104), the only moves to or from trace, never the night's own:
    each decided row set to the state his press asked for, whatever the packaged row — « shown »: a trace row shown
    amber (« orange »), a shown row's colour kept; « trace »: recorded only. Only rows amber, red or trace. Rows split
    first (`split_decided`)."""
    units = _decided_units(decided)
    for row in doc["rows"]:
        if len(row["horizons"]) != 1 or not (row.get("trace_only") or row.get("colour") in SHOWN):
            continue
        state = units.get((row["id"], row["horizons"][0]))
        if state == "shown" and row.get("trace_only"):
            row.update(trace_only=False, colour="amber")
        elif state == "trace" and not row.get("trace_only"):
            row.update(trace_only=True, colour="trace")


def _number(x) -> "Decimal | None":
    try:
        d = Decimal(str(x))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return d if d.is_finite() else None


def _overlay(base: dict, own: dict) -> dict:
    """A PERSON'S VERSION AS SERVED: the packaged version it was built on, its words, rows, families and rules as
    packaged, with only what the night may move taken from the person's file (PO-INV-3, PO-REQ-92): the ranks, the
    review's own thresholds (above zero), the Stop family's colours outside trace and I2 (amber or red), I2's amber band
    (amber or red), and Vincent's answers to the week's question (`decided`, `apply_decided`'s two moves only).
    Anything else in the file is never read."""
    doc = json.loads(json.dumps(base))
    split_stop(doc)
    decided = own.get("decided") if isinstance(own.get("decided"), dict) else {}
    split_decided(doc, decided)
    apply_decided(doc, decided)
    by = {(r.get("id"), tuple(r.get("horizons") or ())): r for r in own.get("rows") or () if isinstance(r, dict)}
    for row in doc["rows"]:
        old = by.get((row["id"], tuple(row["horizons"])))
        if old is None or row.get("family") != STOP_FAMILY or row.get("trace_only") or row["colour"] not in SHOWN:
            continue
        if row["id"] != "I2" and old.get("colour") in SHOWN:
            row["colour"] = old["colour"]
        band = (old.get("band_colours") or {}).get("amber") if isinstance(old.get("band_colours"), dict) else None
        if row["id"] == "I2" and band in SHOWN:
            row["band_colours"] = {"amber": band}
    ranks = own.get("ranks") if isinstance(own.get("ranks"), dict) else {}
    thresholds = own.get("thresholds") if isinstance(own.get("thresholds"), dict) else {}
    doc.update(version=str(own["version"]), base=base["version"],
               ranks={k: str(v) for k, v in ((k, _number(x)) for k, x in ranks.items()) if v is not None},
               thresholds={k: str(v) for k, v in ((k, _number(x)) for k, x in thresholds.items())
                           if v is not None and v > 0})
    return doc


@lru_cache(maxsize=32)
def _own(path: str, mtime_ns: int, base: "str | None") -> "Catalogue | None":
    """A person's version, read once per write of its file, laid over the packaged version it names (`base`: the one
    it must name, None any); None when it names another base."""
    own = _read(Path(path))
    if not isinstance(own, dict) or not isinstance(own.get("version"), str) or not isinstance(own.get("base"), str):
        raise ValueError("not a person's version")
    if base is not None and own["base"] != base:
        return None
    return Catalogue(_overlay(_packaged(own["base"]).doc, own))


def _person(path: Path, base: "str | None") -> "Catalogue | None":
    """The person's version at `path`, or None: none written, or one unreadable, partial or damaged — the packaged
    version then, never a review that fails (said in the log)."""
    try:
        return _own(str(path), path.stat().st_mtime_ns, base)
    except FileNotFoundError:
        return None
    except Exception:                                   # noqa: BLE001 — a person's file never stops the review
        import logging
        logging.getLogger(__name__).exception("person's catalogue not read: %s", path)
        return None


@lru_cache(maxsize=8)
def _packaged(version: str) -> Catalogue:
    return Catalogue(_read(HERE / f"{version}.json"))


def load(version: "str | None" = None, *, person_dir=None) -> Catalogue:
    """THE CATALOGUE IN FORCE: `version` named, that one (a person's `<base>.<NNNN>` from its folder, else its packaged
    base); else the person's `current.json` when the night wrote one on the packaged version in force (S3,
    `<root>/<network>/coach/<person>/catalogue/`), else the packaged `PACKAGED` (AD-68). A person's version only moves
    weights: laid over its packaged version (`_overlay`)."""
    if version is not None:
        own = None if person_dir is None else _person(Path(person_dir) / "catalogue" / f"{version}.json", None)
        return own or _packaged(version.split(".")[0])
    #: A VERSION BUILT ON AN OLDER PACKAGED ONE is not served: the packaged version in force until the night builds on it
    current = None if person_dir is None else _person(Path(person_dir) / "catalogue" / "current.json", PACKAGED)
    return current or _packaged(PACKAGED)
