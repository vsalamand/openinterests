"""`docs/machine/MACHINE-FACTS.jsonl` — the machine-level truths that are
not candidate transitions. Append-only, validated, committed.

WHY A SECOND FILE AND NOT MORE LINES IN `REGISTRY.jsonl`
--------------------------------------------------------
`REGISTRY.jsonl` is defined by §4.1 as one line per TRANSITION of a
candidate through the V2 state machine. Three facts the Control Tower has
to show are not transitions, and forcing them into that file would corrupt
everything computed from it:

  - **freezes with no FROZEN transition in the registry** (`freeze`):
    H1, H2 (Exp1), H-R1 (Exp2), and M1-C1. The first three never entered
    the V2 state machine; M1-C1 is grandfathered and was seeded straight
    into SHADOW. Giving any of them registry lines would make them appear
    in the candidate table as V2 candidates, drag them through `current()`,
    and pollute M and the capital counters. They belong to the machine-wide
    SELECTION-PRESSURE counters (denominator, freeze throttle) and to
    nothing else;
  - **the S1 budget consumed per programme** — a property of a programme,
    not of a candidate transition;
  - **the two prose lines** the page carries (the KPI note, the pre-V2
    kill memory). Prose is still a fact somebody asserted on a date, and
    it belongs in an append-only source with a timestamp rather than being
    injected at render time by whoever runs the generator.

Same discipline as the registry: append-only, schema-validated, and the
generator refuses to draw from a file that does not validate. The
selection denominator is then COMPUTED — pre-V2 freezes plus the
candidates the registry knows — instead of being a number typed on a page,
which is what §4.2 asks of the counter it calls "l'anti-multiple-testing
rendu visible".

A `machine_note` slot may be re-asserted by a later line; the LAST one
wins. That is an append-only correction, never an edit: the superseded
sentence stays in the file, with its date, where a reviewer can see what
the page used to say.
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path

from .appendonly import append_validated

#: Pre-V2 frozen candidates (selection denominator), per-programme S1
#: budgets, and the page's prose slots.
KINDS = ("freeze", "as_of", "program_budget", "machine_note")

#: Slots a `machine_note` may fill. Closed on purpose: a note whose slot
#: the renderer does not know would be a fact silently dropped from the
#: page, which is the failure this whole file exists to prevent.
NOTE_SLOTS = ("kpi", "kill_rate")

_REQUIRED = {
    # `frozen_at` is the candidate's ACTUAL T0, distinct from `ts` (the day
    # this fact was recorded). The freeze throttle is a rolling window over
    # `frozen_at`, so conflating the two would count every historical freeze
    # as if it had happened the day someone wrote it down.
    # `frozen_at_is_upper_bound` is REQUIRED and must be a real boolean. It
    # used to be optional with absence meaning False, so a recorder who only
    # knew "frozen no later than X" and omitted the flag silently asserted
    # an exact date — and the throttle believed it.
    "freeze": ("kind", "ts", "candidate", "program", "frozen_at",
               "frozen_at_is_upper_bound", "source"),
    # THE PAGE'S OWN CLOCK, DECLARED. It answers "when was this page
    # computed?", and nothing else may answer for it — see `as_of_declared`.
    "as_of": ("kind", "ts", "as_of", "source"),
    "program_budget": ("kind", "ts", "program", "label", "trials_used",
                       "trials_budget", "days_used", "days_budget", "note"),
    "machine_note": ("kind", "ts", "slot", "text"),
}

DEFAULT_PATH = (Path(__file__).resolve().parents[4] / "docs" / "machine"
                / "MACHINE-FACTS.jsonl")


class FactsError(Exception):
    """A write that would corrupt the machine's own counters is refused."""


def parse_iso(value) -> "datetime.datetime | None":
    """The ONE timestamp parser for every machine source. None if `value`
    is not a real ISO instant.

    It exists because "starts with 20" was accepted as a date check, and
    `2026-13-45` starts with 20. A freeze whose date did not parse was then
    skipped by the throttle — silently subtracting a slot from the
    anti-multiple-testing brake, the one direction that must never fail
    quietly.
    """
    if value is None:
        return None
    txt = str(value).strip().replace("Z", "+00:00")
    try:
        d = datetime.datetime.fromisoformat(txt)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)


def load(path=DEFAULT_PATH) -> list:
    path = Path(path)
    if not path.exists():
        return []
    out = []
    for n, ln in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not ln.strip():
            continue
        try:
            out.append(json.loads(ln))
        except ValueError as e:
            raise FactsError(f"{path}:{n}: ligne JSONL illisible ({e})")
    return out


def validate_entry(entry: dict) -> list:
    kind = entry.get("kind")
    if kind not in KINDS:
        return [f"kind inconnu {kind!r} — les seuls kinds sont {KINDS}"]
    # NB: `False` is a legitimate value for `frozen_at_is_upper_bound`, so
    # presence is tested by membership, never by truthiness.
    problems = [f"champ requis manquant ou vide : {k!r}"
                for k in _REQUIRED[kind]
                if k not in entry or entry[k] is None or entry[k] == ""]
    if kind == "freeze":
        fa = entry.get("frozen_at")
        if fa is not None and parse_iso(fa) is None:
            problems.append(
                f"frozen_at {fa!r} n'est pas un instant ISO analysable — "
                "« commence par 20 » n'est pas une date (2026-13-45 aussi)")
        ub = entry.get("frozen_at_is_upper_bound")
        if ub is not None and not isinstance(ub, bool):
            problems.append(
                f"frozen_at_is_upper_bound doit être un BOOLÉEN, pas {ub!r} "
                "— la nature d'une date de gel se déclare, elle ne se "
                "devine pas")
    if kind == "as_of":
        declared = parse_iso(entry.get("as_of"))
        asserted = parse_iso(entry.get("ts"))
        if entry.get("as_of") is not None and declared is None:
            problems.append(
                f"as_of {entry['as_of']!r} n'est pas un instant ISO "
                "analysable")
        elif declared and asserted and declared > asserted:
            # A clock may not run ahead of the hand that set it. Without
            # this, one line written today could declare the page current
            # as of next month and slide every freeze out of the §5 window
            # — no freeze expired, no time passed, brake released.
            problems.append(
                f"as_of {entry['as_of']!r} est POSTÉRIEUR à son propre ts "
                f"{entry.get('ts')!r} — on ne déclare pas l'état d'un futur "
                "qu'on n'a "
                "pas vu ; l'horloge de la page ne peut pas devancer "
                "l'instant où quelqu'un l'a écrite")
    if kind == "machine_note" and entry.get("slot") not in NOTE_SLOTS:
        problems.append(
            f"slot inconnu {entry.get('slot')!r} — une note dont le "
            f"renderer ignore le slot disparaîtrait de la page ({NOTE_SLOTS})")
    if kind == "program_budget":
        for k in ("trials_used", "trials_budget", "days_used", "days_budget"):
            v = entry.get(k)
            if v is not None and (isinstance(v, bool)
                                  or not isinstance(v, (int, float))):
                problems.append(f"{k} doit être un nombre, pas {v!r}")
    ts = entry.get("ts")
    if ts is not None and parse_iso(ts) is None:
        # "Plausible" used to mean "starts with 20", which `2026-13-45`
        # satisfies. Every ts here feeds a temporal comparison somewhere —
        # a string that only looks like a date is a comparison waiting to
        # be wrong.
        problems.append(
            f"ts {ts!r} n'est pas un instant ISO analysable — un horodatage "
            "qui ne s'analyse pas ne peut pas être comparé, donc ne peut "
            "pas garder une fenêtre")
    return problems


def validate_entries(entries: list) -> list:
    """Every problem in a WHOLE list — including those that exist only
    relative to another line, which is why `append` judges the resulting
    state instead of the new line on its own."""
    problems, seen = [], set()
    for i, e in enumerate(entries, 1):
        problems += [f"ligne {i} : {p}" for p in validate_entry(e)]
        if e.get("kind") == "freeze":
            c = e.get("candidate")
            if c in seen:
                # The denominator counts CANDIDATES, not lines. A duplicate
                # inflates the multiple-testing penalty — the one direction
                # that is not conservative to get wrong, because it makes
                # the machine look more careful than it is.
                problems.append(
                    f"ligne {i} : {c!r} est déjà déclaré gelé — le "
                    "dénominateur compte des candidats, pas des lignes")
            seen.add(c)
    return problems


def validate(path=DEFAULT_PATH) -> list:
    return validate_entries(load(path))


def notes(entries: list) -> dict:
    """{slot: text}, last assertion wins (append-only correction)."""
    return {e["slot"]: e["text"] for e in entries
            if e.get("kind") == "machine_note"}


def freezes(entries: list) -> list:
    return [e for e in entries if e.get("kind") == "freeze"]


def as_of_declared(entries: list):
    """The DECLARED page clock, parsed — or None if nobody declared one.

    WHY THIS IS A FACT AND NOT A DEDUCTION. `as_of` used to be the latest
    timestamp across every fact and registry line. That conflated two
    different questions — "when was this page computed?" and "when did
    anything last happen?" — and the conflation was reachable by the most
    innocent action available: appending a `machine_note`. A note dated
    2026-10-05 slid the rolling window past every freeze and turned the
    §5 brake from 4/2 DÉPASSÉ into 0/2 respecté, with no freeze having
    expired. A decisional quantity is declared, never inferred from
    unrelated neighbours.

    Declared as a FACT rather than a render parameter so that `--check`
    stays deterministic and reproducible: the value is committed with the
    source it describes, instead of coming from the clock of whoever runs
    the generator. Last declaration wins, like every other correction here.
    """
    last = None
    for e in entries:
        if e.get("kind") == "as_of":
            last = e
    return parse_iso(last["as_of"]) if last else None


def program_budgets(entries: list) -> dict:
    """{program: last budget line} — a later line supersedes an earlier
    one, so a programme's consumed budget is updated by appending."""
    out = {}
    for e in entries:
        if e.get("kind") == "program_budget":
            out[e["program"]] = e
    return out


def append(entry: dict, path=DEFAULT_PATH) -> dict:
    """Append iff the RESULTING WHOLE validates — shared guarantee, see
    `appendonly.append_validated`. The previous version validated the new
    line alone and the existing file alone, then wrote: a `freeze`
    duplicating a candidate already present passed it and left the source
    invalid afterwards. Same defect `registry.append` had one review
    earlier, which is exactly why the property now lives in one place.
    """
    return append_validated(path, entry, load=load,
                            validate_entries=validate_entries,
                            error=FactsError)
