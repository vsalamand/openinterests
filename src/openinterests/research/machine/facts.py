"""`docs/machine/MACHINE-FACTS.jsonl` — the machine-level truths that are
not candidate transitions. Append-only, validated, committed.

WHY A SECOND FILE AND NOT MORE LINES IN `REGISTRY.jsonl`
--------------------------------------------------------
`REGISTRY.jsonl` is defined by §4.1 as one line per TRANSITION of a
candidate through the V2 state machine. Three facts the Control Tower has
to show are not transitions, and forcing them into that file would corrupt
everything computed from it:

  - **the pre-V2 frozen candidates** (H1, H2 for Exp1, H-R1 for Exp2).
    They never entered the V2 state machine — they were frozen and killed
    before it existed. Giving them registry lines would make them appear
    in the candidate table as V2 candidates, would put them through
    `current()`, and would drag dead pre-V2 hypotheses into M and into the
    capital counters. They belong to the SELECTION DENOMINATOR and to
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

import json
from pathlib import Path

#: Pre-V2 frozen candidates (selection denominator), per-programme S1
#: budgets, and the page's prose slots.
KINDS = ("prior_freeze", "program_budget", "machine_note")

#: Slots a `machine_note` may fill. Closed on purpose: a note whose slot
#: the renderer does not know would be a fact silently dropped from the
#: page, which is the failure this whole file exists to prevent.
NOTE_SLOTS = ("kpi", "kill_rate")

_REQUIRED = {
    "prior_freeze": ("kind", "ts", "candidate", "program", "verdict",
                     "source"),
    "program_budget": ("kind", "ts", "program", "label", "trials_used",
                       "trials_budget", "days_used", "days_budget", "note"),
    "machine_note": ("kind", "ts", "slot", "text"),
}

DEFAULT_PATH = (Path(__file__).resolve().parents[4] / "docs" / "machine"
                / "MACHINE-FACTS.jsonl")


class FactsError(Exception):
    """A write that would corrupt the machine's own counters is refused."""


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
    problems = [f"champ requis manquant ou vide : {k!r}"
                for k in _REQUIRED[kind]
                if entry.get(k) in (None, "")]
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
    if ts is not None and not str(ts).startswith("20"):
        problems.append(f"ts {ts!r} n'est pas un horodatage ISO plausible")
    return problems


def validate(path=DEFAULT_PATH) -> list:
    problems = []
    for i, e in enumerate(load(path), 1):
        problems += [f"ligne {i} : {p}" for p in validate_entry(e)]
    seen = set()
    for i, e in enumerate(load(path), 1):
        if e.get("kind") == "prior_freeze":
            c = e.get("candidate")
            if c in seen:
                # The denominator counts CANDIDATES, not lines. A duplicate
                # would inflate the multiple-testing penalty — the one
                # direction that is not conservative to get wrong, because
                # it makes the machine look more careful than it is.
                problems.append(
                    f"ligne {i} : {c!r} est déjà déclaré gelé — le "
                    "dénominateur compte des candidats, pas des lignes")
            seen.add(c)
    return problems


def notes(entries: list) -> dict:
    """{slot: text}, last assertion wins (append-only correction)."""
    return {e["slot"]: e["text"] for e in entries
            if e.get("kind") == "machine_note"}


def prior_freezes(entries: list) -> list:
    return [e for e in entries if e.get("kind") == "prior_freeze"]


def program_budgets(entries: list) -> dict:
    """{program: last budget line} — a later line supersedes an earlier
    one, so a programme's consumed budget is updated by appending."""
    out = {}
    for e in entries:
        if e.get("kind") == "program_budget":
            out[e["program"]] = e
    return out


def append(entry: dict, path=DEFAULT_PATH) -> dict:
    problems = validate_entry(entry)
    if problems:
        raise FactsError("ligne refusée — " + " ; ".join(problems))
    path = Path(path)
    dirty = validate(path)
    if dirty:
        raise FactsError(
            "FICHIER EXISTANT INVALIDE — aucun append au-dessus d'un état "
            "auquel personne ne peut se fier : " + " ; ".join(dirty))
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")
    return entry
