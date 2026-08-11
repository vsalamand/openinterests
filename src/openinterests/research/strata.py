"""The stratification invariant — R-01 and R-02 turned into a build failure.

The bug this exists to make impossible: `detect_sweep_reclaim` tagged every
setup `grade: B` (flow-confirmed) or `grade: C` (unconfirmed), the two
populations behaved in opposite directions (+0.38R vs -0.36R at n=23/62),
and the instrument that judged the family pooled them into one number
(-0.166R) without ever reading the field. A real setup family died of
arithmetic. Every test was green, because nothing compared what the
producer EMITTED against what the aggregate REPORTED.

So that is the invariant, in one sentence: **an aggregate must account for
every categorical axis its own rows carry.** Not "should" — `check` returns
violations and `assert_stratified` raises, so a caller that loses an axis
fails a test rather than publishing a confident number.

Three rules, each a distinct failure the register already paid for:

1. **No axis may vanish.** A field present on the rows and absent from the
   aggregate is R-01 exactly.
2. **No value may vanish.** An axis broken down into some of its values is
   worse than none — it reads complete.
3. **Counts must reconcile.** Sub-population counts summing to less (or
   more) than the population means rows were silently dropped or
   double-counted; `unknown` is an explicit bucket, never an implicit drop.

Rule 1 is enforced by DISCOVERY, not by a declaration list. A registry of
known axes only guards the axes someone remembered to register — and the
whole point is that nobody registered `grade`. `categorical_axes` infers
the axes from the rows themselves, so a NEW axis a detector starts emitting
is covered the day it appears, without an edit here.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence

#: An axis with more distinct values than this is an identifier or a
#: measurement, not a stratum — `card_id` and `entry` must not be demanded
#: of every aggregate. The bar is deliberately generous: a genuine axis
#: (grade, arm, regime, family, session) has a handful of values, and
#: over-reporting an axis costs a line while under-reporting one costs a
#: family.
MAX_AXIS_CARDINALITY = 12

#: An axis missing from most rows is an optional annotation, not a stratum
#: the aggregate must reproduce. Measured on KEY PRESENCE, never on
#: non-None values: a field the producer sets on every row and leaves None
#: half the time is exactly the axis worth reporting (an unlabeled regime
#: is a finding), and scoring it on values would drop it from discovery
#: for being too often unknown — the silent loss this module exists to
#: prevent, reintroduced inside the prevention.
MIN_AXIS_COVERAGE = 0.8

#: The bucket a None/absent value lands in. Named, because the alternative
#: — dropping those rows — is rule 3's failure, and it is the one that
#: makes an aggregate quietly smaller than its population.
UNKNOWN = "unknown"


class StratificationError(AssertionError):
    """An aggregate does not account for its own population."""


def is_categorical(value) -> bool:
    """Booleans count: `confirmed: true/false` is exactly the axis shape
    that killed T1. Numbers do not — a continuous field has no strata
    until someone buckets it, and bucketing is a decision, not an
    inference."""
    return isinstance(value, (str, bool)) or value is None


def categorical_axes(rows: Sequence[dict]) -> list:
    """The axes these rows carry, discovered rather than declared.

    A field qualifies when it is categorical on every row that has it,
    covers at least `MIN_AXIS_COVERAGE` of the population, and holds at
    most `MAX_AXIS_CARDINALITY` distinct values. Sorted for a stable
    error message.
    """
    if not rows:
        return []
    seen: dict = {}
    for row in rows:
        for key, value in row.items():
            if not is_categorical(value):
                seen[key] = None      # poisoned: not a categorical axis
                continue
            if key in seen and seen[key] is None:
                continue
            seen.setdefault(key, set())
            if value is not None:
                seen[key].add(value)
    out = []
    for key, values in seen.items():
        if values is None or not values:
            continue
        covered = sum(1 for r in rows if key in r)
        if covered / len(rows) < MIN_AXIS_COVERAGE:
            continue
        if len(values) > MAX_AXIS_CARDINALITY:
            continue
        out.append(key)
    return sorted(out)


def breakdown(rows: Sequence[dict], axis: str) -> dict:
    """{value: count} over `rows`, with None folded into `UNKNOWN`.

    Build aggregates with this rather than by hand: an aggregate that is
    correct by construction cannot violate rules 2 and 3, and the invariant
    is then guarding the hand-written ones.
    """
    out: dict = {}
    for row in rows:
        value = row.get(axis)
        key = UNKNOWN if value is None else value
        out[key] = out.get(key, 0) + 1
    return out


def check(rows: Sequence[dict], aggregate: dict,
          axes: "Iterable[str] | None" = None) -> list:
    """Return the violations; an empty list means the aggregate is honest.

    `aggregate` maps axis -> {value: count}. `axes` defaults to the axes
    discovered on the rows — pass it explicitly only to narrow the check,
    never to make a failing aggregate pass.
    """
    if not rows:
        return []
    wanted = list(axes) if axes is not None else categorical_axes(rows)
    violations: list = []
    for axis in wanted:
        truth = breakdown(rows, axis)
        reported = aggregate.get(axis)
        if reported is None:
            violations.append(
                f"axis {axis!r} is carried by the rows "
                f"({len(truth)} values: {', '.join(map(str, sorted(truth, key=str)))}) "
                f"and absent from the aggregate — this is the R-01 failure")
            continue
        for value, count in sorted(truth.items(), key=lambda kv: str(kv[0])):
            if value not in reported:
                violations.append(
                    f"axis {axis!r}: value {value!r} (n={count}) is missing "
                    "from the aggregate — a partial breakdown reads complete")
            elif reported[value] != count:
                violations.append(
                    f"axis {axis!r}: value {value!r} counted "
                    f"{reported[value]} in the aggregate, {count} in the "
                    "population")
        for value in reported:
            if value not in truth:
                violations.append(
                    f"axis {axis!r}: value {value!r} is in the aggregate and "
                    "not in the population")
        total = sum(reported.values())
        if total != len(rows):
            violations.append(
                f"axis {axis!r}: sub-populations sum to {total}, population "
                f"is {len(rows)} — {abs(total - len(rows))} row(s) "
                f"{'dropped' if total < len(rows) else 'double-counted'}")
    return violations


def assert_stratified(rows: Sequence[dict], aggregate: dict,
                      axes: "Iterable[str] | None" = None,
                      what: str = "aggregate") -> None:
    """Raise `StratificationError` listing every violation at once.

    All of them, not the first: a caller that has lost two axes should
    learn that in one run, the way the T1 diagnosis needed both the grade
    split AND the per-regime detail to be legible.
    """
    violations = check(rows, aggregate, axes)
    if violations:
        raise StratificationError(
            f"{what} does not account for its population:\n  - "
            + "\n  - ".join(violations))
