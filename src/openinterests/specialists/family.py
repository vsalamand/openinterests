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

import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

INT, DEC = "int", "decimal"

#: HOW AN EXIT BEHAVES AFTER ENTRY. A FIXED exit is materialised in levels
#: and dates at proposal, so a trade is carried by its own numbers whatever
#: later happens to the family's code. A RECOMPUTED exit (a trailing stop,
#: say) would need the pilot to call the family under the trade's version —
#: a capability that does not exist, so such a family cannot be activated.
FIXED, RECOMPUTED = "fixed", "recomputed"

# -- the minimal family contract (mandate MVP 2 tranche 2 §3) -----------------
#
# Consumed as before: FAMILY, VERSION, NAME, JOB, PARAMS, check, evaluate,
# SILENCES, MISSING, EXITS, zone_exit_reason, describe, reading, declaration.
# Added, and checked for every family by `tests/test_specialist_contract.py`:
#   DECISION_H     1 or 4: the hours the family decides at (UTC multiples)
#   EXIT_TEXTS     the words of each exit, by side: what Telegram and the
#                  dashboard show — they hold no family's text themselves
#   rule_text(v)   the readable rule, with a version's values
#   EXAMPLES       two recorded fixtures, one card and one silence
#   DOSSIER_KINDS  the dossier forms this family accepts for activation

#: The parameter that sets how long a card can be approved. Every family
#: declares it under this name: the pilot and the demonstration read it.
CARD_VALIDITY = "approval_window_min"

#: The exits a plan can end on, as the outcome engine names them, and the
#: keys a family's EXIT_TEXTS uses for them.
ENGINE_EXITS = {"stop": "stop", "take profit": "target", "exit rule": "rule_exit",
                "time stop": "time_stop"}
SIDES = {1: "long", -1: "short"}

#: The dossier forms (addendum 1 §2): a typed summary of a third-party
#: backtest, or a completed replay pass of the product's own rules.
TYPED, REPLAY = "typed", "replay"
DOSSIER_LABELS = {TYPED: "Declared backtest · third-party tool",
                  REPLAY: "Historical replay · product rules · simulated fills"}


def exit_text(module, engine_kind: str, side: int) -> str:
    """The words a family gives an exit of the outcome engine, for a side."""
    return module.EXIT_TEXTS[ENGINE_EXITS[engine_kind]][SIDES[side]]


def load_examples(family: str) -> dict:
    """The family's two recorded fixtures: `{"card": …, "silence": …}`, each
    with its decision instant, its expected verdict and its 1h candles."""
    base = Path(__file__).resolve().parent / "examples"
    return {k: json.loads((base / f"{family}-{k}.json").read_text())
            for k in ("card", "silence")}


def example_candles(example: dict) -> tuple:
    """`(candles, volumes)` of a fixture, as `evaluate` takes them."""
    bougies, volumes = {}, {}
    for t, o, h, l, c, v in example["candles"]:
        bougies[t] = tuple(Decimal(x) for x in (o, h, l, c))
        volumes[t] = Decimal(v)
    return bougies, volumes


def example_funding(example: dict) -> "dict | None":
    """`{hour: rate}` of a fixture or scenario, or `None` if it holds none."""
    if "funding" not in example:
        return None
    return {h: r for h, r in example["funding"]}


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
