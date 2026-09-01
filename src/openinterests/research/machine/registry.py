"""`docs/machine/REGISTRY.jsonl` — append-only, schema, legal transitions.

Spec: `docs/MACHINE-V2.md` §4.1 ("le JSONL est la vérité, le MD est une
vue") and §2 (the state machine). One line per TRANSITION, never a row that
gets updated in place: a registry you can edit proves nothing about what
was believed on the day, which is the only thing a registry is for.

THE STATE MACHINE IS THE POINT
------------------------------
    EXPLORING -> FROZEN -> STRESSED -> SHADOW -> MICRO_LIVE
        -> CHAMPION | KILLED | INDETERMINATE

"Aucune autre transition. Un retour en arrière n'existe pas : un candidat
modifié est un candidat neuf" (§2). Enforcing that in code rather than in a
paragraph closes the failure mode the spec names in §6.8: a candidate that
quietly walks back to STRESSED after a "fix" is a NEW candidate wearing the
old one's evidence. Here it is a hard error instead.

Two asymmetries are deliberate:

  - KILLED is reachable from every live status (§2: the dotted KILL arrows
    leave every stage), and CHAMPION can still be killed — S5 keeps the
    inherited V5.2 kills K3/K4/K5 (§S5.6), so a champion is a status, never
    a safe harbour;
  - INDETERMINATE is reachable ONLY from MICRO_LIVE, because it is the S4
    terminal verdict and nothing else in the machine produces it (§S4.6).

GRANDFATHERING IS A NAMED EXCEPTION, NEVER A GENERAL DEROGATION
---------------------------------------------------------------
M1-C1 is seeded directly in SHADOW, grandfathered under its own frozen
protocol (§"Hors scope"), and the machine's own registry has to hold that
truthfully. It is therefore listed BY NAME in `GRANDFATHERED`. Every other
candidate must enter at `EXPLORING`, and entering anywhere else is a hard
error, not an advisory: a challenger that appears mid-pipeline has skipped
the stages that were supposed to be able to kill it, and the whole point of
the state machine is that this cannot happen quietly.
"""
from __future__ import annotations

import json
from pathlib import Path

#: The statuses of §2, and nothing else.
STATUSES = ("EXPLORING", "FROZEN", "STRESSED", "SHADOW", "MICRO_LIVE",
            "CHAMPION", "KILLED", "INDETERMINATE")

#: The ONLY candidates allowed to enter the registry above `EXPLORING`.
#: A list of proper names, because grandfathering is an exception granted
#: to a specific candidate under a specific frozen protocol
#: (`EXPERIMENT-3-M1-PROTOCOL.md`, amended A1) — not a category anyone can
#: join by writing a note. Adding a name here is a protocol decision and
#: shows up as a diff in review.
GRANDFATHERED = ("M1-C1",)

#: Terminal: no line may follow one of these for the same candidate. A
#: candidate "reopened" after a terminal verdict is a new candidate with a
#: new T0 (§1.1) — the registry must not let the old evidence follow it.
TERMINAL = ("KILLED", "INDETERMINATE")

LEGAL_TRANSITIONS = {
    "EXPLORING": ("FROZEN", "KILLED"),
    "FROZEN": ("STRESSED", "KILLED"),
    "STRESSED": ("SHADOW", "KILLED"),
    "SHADOW": ("MICRO_LIVE", "KILLED"),
    "MICRO_LIVE": ("CHAMPION", "KILLED", "INDETERMINATE"),
    "CHAMPION": ("KILLED",),
    "KILLED": (),
    "INDETERMINATE": (),
}

#: §4.1's event vocabulary.
EVENTS = ("stage_enter", "look", "kill", "block", "note")

#: Only these events may CHANGE a candidate's status. `note` and `block`
#: are observations: a block is a hold pending review, not a stage, and
#: letting it move the status would make "BLOCK" a silent stage of its own.
STATUS_CHANGING_EVENTS = ("stage_enter", "look", "kill")

#: Required by §4.1's line shape. `owner_action` and `note` are optional;
#: everything here answers a question the Control Tower has to render.
REQUIRED = ("ts", "program", "candidate", "stage", "event", "commit",
            "sha_bundle", "capital_engaged_usd", "capital_max_loss_usd",
            "outcomes", "status")

_OUTCOMES = ("sealed", "visible")

DEFAULT_PATH = (Path(__file__).resolve().parents[4] / "docs" / "machine"
                / "REGISTRY.jsonl")


class RegistryError(Exception):
    """A write that would corrupt the registry's meaning is refused."""


def load(path=DEFAULT_PATH) -> list:
    """Every line, parsed, in file order. Blank lines are skipped; an
    unparseable line RAISES rather than being dropped — a registry that
    silently loses a transition reports a state that never existed."""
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
            raise RegistryError(f"{path}:{n}: unparseable JSONL line ({e}) — "
                                "a dropped line is a state that never was")
    return out


def validate_schema(entry: dict) -> list:
    """The problems with one line, as a list of sentences (empty = clean).

    Returned rather than raised so a whole file can be reported at once:
    fixing a registry one exception at a time invites the fixer to stop at
    the first green run.
    """
    problems = []
    for k in REQUIRED:
        if k not in entry or entry[k] is None or entry[k] == "":
            problems.append(f"champ requis manquant ou vide : {k!r}")
    st = entry.get("status")
    if st is not None and st not in STATUSES:
        problems.append(
            f"status inconnu {st!r} — les seuls statuts sont {STATUSES}")
    ev = entry.get("event")
    if ev is not None and ev not in EVENTS:
        problems.append(f"event inconnu {ev!r} — vocabulaire §4.1 : {EVENTS}")
    oc = entry.get("outcomes")
    if oc is not None and oc not in _OUTCOMES:
        problems.append(f"outcomes doit valoir {_OUTCOMES}, pas {oc!r}")
    for k in ("capital_engaged_usd", "capital_max_loss_usd"):
        v = entry.get(k)
        if v is not None and (isinstance(v, bool)
                              or not isinstance(v, (int, float))):
            problems.append(f"{k} doit être un nombre, pas {v!r}")
        elif isinstance(v, (int, float)) and not isinstance(v, bool) and v < 0:
            problems.append(f"{k} négatif ({v}) — le capital ne se déduit pas")
    ts = entry.get("ts")
    if ts is not None and not str(ts).startswith("20"):
        problems.append(f"ts {ts!r} n'est pas un horodatage ISO plausible")
    stage, st = entry.get("stage"), entry.get("status")
    if stage and st in STATUSES and stage != "S_" + st:
        # `stage` IS redundant with `status` by design, and checked for it.
        # The §4.1 example writes S_SHADOW alongside SHADOW; a line where
        # the two disagree is a line the Control Tower would render as a
        # stage the candidate is not in.
        problems.append(
            f"stage {stage!r} et status {st!r} divergent — la convention "
            f"§4.1 est `S_<STATUS>`, ici {'S_' + st!r}")
    unknown = [k for k in entry
               if k not in REQUIRED + ("next_gate", "next_gate_earliest",
                                       "owner_action", "note")]
    if unknown:
        # NOT an error: the spec's example is a shape, not a closed schema,
        # and a future stage may need a field. But an unannounced key is
        # worth seeing, because it is also what a typo looks like.
        problems.append(f"champs hors du gabarit §4.1 (typo ?) : {unknown}")
    return problems


def validate_transitions(entries: list) -> list:
    """The illegal moves in a whole registry, as a list of sentences.

    Checked per candidate, in file order — the file IS the chronology,
    because it is append-only. Sorting by `ts` here would let a back-dated
    line rewrite history without touching a byte of the past.

    Four invariants, each of which a candidate could otherwise slip past:
    the ENTRY POINT (only a named grandfathered candidate starts above
    EXPLORING), the IDENTITY (`sha_bundle` never changes — §1.1: a changed
    bundle is a different candidate), the EVENT/STATUS coherence (a `kill`
    lands on KILLED, a `note`/`block` moves nothing), and the TRANSITION
    graph itself.
    """
    problems = []
    last, bundles = {}, {}
    for i, e in enumerate(entries, 1):
        cand = e.get("candidate")
        st, ev = e.get("status"), e.get("event")
        if st not in STATUSES:
            continue                     # already reported by the schema

        # IDENTITY. §1.1: the candidate IS the sha256 of its frozen bundle,
        # and "toute modification = nouveau candidat, nouveau T0, preuve
        # antérieure annulée". A bundle that changes under a constant name
        # is the single most valuable thing to forge in this file: it lets
        # a modified candidate inherit the stages the old one had passed.
        sb = e.get("sha_bundle")
        if sb:
            if cand in bundles and bundles[cand] != sb:
                problems.append(
                    f"ligne {i} ({cand}) : sha_bundle change "
                    f"({bundles[cand]} -> {sb}) — un bundle modifié est un "
                    "candidat NEUF, avec son propre T0 et sa preuve "
                    "antérieure annulée (§1.1), jamais le même nom")
            bundles.setdefault(cand, sb)

        # EVENT / STATUS coherence, checked for EVERY line — including the
        # first one and the ones that do not move the status. Folding this
        # into the transition branch (as the first version did) let a
        # `kill` event sit on a line whose status never became KILLED.
        if ev == "kill" and st != "KILLED":
            problems.append(
                f"ligne {i} ({cand}) : event `kill` mais statut {st!r} — "
                "un kill qui ne tue pas est un verdict que le registre "
                "affiche sans le porter")
        if ev != "kill" and st == "KILLED":
            problems.append(
                f"ligne {i} ({cand}) : statut KILLED porté par un event "
                f"{ev!r} — un verdict de mort s'écrit `kill`")

        prev = last.get(cand)
        if prev is None:
            # ENTRY POINT. A named exception, never a general derogation.
            if st != "EXPLORING" and cand not in GRANDFATHERED:
                problems.append(
                    f"ligne {i} ({cand}) : entre le registre en {st!r} et "
                    "non EXPLORING. Seuls les candidats nommés dans "
                    f"GRANDFATHERED ({', '.join(GRANDFATHERED)}) le "
                    "peuvent — un challenger qui apparaît en cours de "
                    "pipeline a sauté les stages censés pouvoir le tuer")
            last[cand] = st
            continue
        if prev in TERMINAL:
            problems.append(
                f"ligne {i} ({cand}) : {prev} est TERMINAL — un candidat "
                "rouvert après un verdict est un candidat NEUF, avec son "
                "propre T0 (§1.1), jamais une ligne de plus ici")
            last[cand] = st
            continue
        if st == prev:
            if ev == "stage_enter":
                problems.append(
                    f"ligne {i} ({cand}) : `stage_enter` qui n'entre dans "
                    f"aucun stage (déjà {st})")
            last[cand] = st
            continue
        if ev not in STATUS_CHANGING_EVENTS:
            problems.append(
                f"ligne {i} ({cand}) : l'event {ev!r} change le statut "
                f"{prev} -> {st} ; seuls {STATUS_CHANGING_EVENTS} le "
                "peuvent (un `block` est une mise en attente, pas un stage)")
        if st not in LEGAL_TRANSITIONS.get(prev, ()):
            problems.append(
                f"ligne {i} ({cand}) : transition ILLÉGALE {prev} -> {st}. "
                f"Depuis {prev}, seuls {LEGAL_TRANSITIONS.get(prev, ())} "
                "existent (§2) — et il n'y a pas de retour en arrière")
        last[cand] = st
    return problems


def validate(path=DEFAULT_PATH) -> list:
    """Schema + transitions over a whole file, one flat list of problems."""
    entries = load(path)
    problems = []
    for i, e in enumerate(entries, 1):
        problems += [f"ligne {i} ({e.get('candidate')}) : {p}"
                     for p in validate_schema(e)]
    return problems + validate_transitions(entries)


def current(entries: list) -> dict:
    """The last line per candidate — the state the Control Tower renders."""
    out = {}
    for e in entries:
        out[e.get("candidate")] = e
    return out


def append(entry: dict, path=DEFAULT_PATH) -> dict:
    """Append ONE validated transition. Never rewrites, never reorders.

    THE EXISTING FILE MUST BE CLEAN FIRST. An earlier version subtracted
    the problems the registry already had and rejected only the NEW ones,
    reasoning that refusing everything would leave no way forward but
    editing the past. That reasoning was wrong twice: the only writer of
    this file is `append` itself, so a registry that does not validate has
    been hand-edited or written by a tool that no longer exists — and the
    Control Tower already refuses to render it, so "keep working" was never
    on the table. A corrupted registry stops the machine and escalates to
    Vincent; it does not quietly accumulate more lines on top of a state
    nobody can trust.
    """
    problems = validate_schema(entry)
    if problems:
        raise RegistryError("ligne refusée — " + " ; ".join(problems))
    path = Path(path)
    existing = load(path)
    dirty = validate_transitions(existing)
    for i, e in enumerate(existing, 1):
        dirty += [f"ligne {i} ({e.get('candidate')}) : {p}"
                  for p in validate_schema(e)]
    if dirty:
        raise RegistryError(
            "REGISTRE EXISTANT INVALIDE — aucun append n'est accepté "
            "au-dessus d'un état auquel personne ne peut se fier ; "
            "escalade Vincent : " + " ; ".join(dirty))
    new = validate_transitions(existing + [entry])
    if new:
        raise RegistryError("transition refusée — " + " ; ".join(new))
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")
    return entry
