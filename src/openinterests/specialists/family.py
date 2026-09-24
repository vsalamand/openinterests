"""THE SHAPE OF A FAMILY'S DECLARATION, and the one validation of its values.

A parameter is declared once — name, kind, default, bounds, unit, label, one
line of help — and the admin tool draws its form from that declaration
alone. Values travel as STRINGS (an integer as its digits, a decimal as its
exact text), so a version file, a journal line and a form field hold the
same bytes, and no binary float ever enters a plan.

`validate` is the only judge of a set of values: an unknown name, a missing
name, a value that does not parse, or a value outside its bounds is a
refusal, named, and nothing is clamped or defaulted silently.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

INT, DEC = "int", "decimal"

#: HOW AN EXIT BEHAVES AFTER ENTRY. A FIXED exit is materialised in levels
#: and dates at proposal, so a trade is carried by its own numbers whatever
#: later happens to the family's code. A RECOMPUTED exit (a trailing stop,
#: say) would need the pilot to call the family under the trade's version —
#: a capability that does not exist, so such a family cannot be activated.
FIXED, RECOMPUTED = "fixed", "recomputed"


@dataclass(frozen=True)
class Param:
    name: str
    kind: str
    default: str
    low: str
    high: str
    unit: str
    label: str
    help: str

    def parse(self, text):
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"{self.name}: empty")
        brut = text.strip()
        if self.kind == INT:
            if not brut.lstrip("-").isdigit():
                raise ValueError(f"{self.name}: {brut!r} is not a whole number")
            valeur = Decimal(int(brut))
        else:
            try:
                valeur = Decimal(brut)
            except InvalidOperation:
                raise ValueError(f"{self.name}: {brut!r} is not a number") from None
            if not valeur.is_finite():
                raise ValueError(f"{self.name}: {brut!r} is not finite")
        if not Decimal(self.low) <= valeur <= Decimal(self.high):
            raise ValueError(f"{self.name}: {brut} outside [{self.low}, {self.high}] "
                             f"{self.unit}")
        return int(valeur) if self.kind == INT else valeur


def defaults(params) -> dict:
    return {p.name: p.default for p in params}


def validate(params, values) -> "tuple[dict, list]":
    """`(parsed, refusals)`. Parsed values are `int` or `Decimal`; an empty
    refusal list means the set is complete and every value is in bounds."""
    if not isinstance(values, dict):
        return {}, ["parameters are not a mapping"]
    declares = {p.name: p for p in params}
    refus = [f"{nom}: not a parameter of this family"
             for nom in sorted(set(values) - set(declares))]
    refus += [f"{nom}: missing" for nom in sorted(set(declares) - set(values))]
    lus = {}
    for nom, p in declares.items():
        if nom in values:
            try:
                lus[nom] = p.parse(values[nom])
            except ValueError as exc:
                refus.append(str(exc))
    return lus, refus


def canonical(values: dict) -> dict:
    """The values as the version file stores them: the exact text, stripped."""
    return {k: str(v).strip() for k, v in sorted(values.items())}
