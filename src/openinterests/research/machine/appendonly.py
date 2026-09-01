"""ONE append-only guarantee, written once, used by every machine source.

THE DEFECT THIS EXISTS TO STOP RECURRING
-----------------------------------------
Review round 1 found `registry.append` validating the parts instead of the
whole: it checked the new line alone and the existing file alone, then
wrote. Round 2 found the SAME defect in `facts.append`, a file written
after that lesson — a duplicate `prior_freeze` passed the append and left
the source invalid afterwards. Re-implementing a safety property in each
new module means re-deriving it, and half of the derivations will be wrong.

So the property lives here, once, stated in one sentence:

    A source is only append-only if the append cannot make it invalid.
    Therefore: refuse unless the EXISTING state is valid AND the RESULTING
    state — existing plus the new line — is valid, and only then write.

Validating the parts can never establish that. An illegal transition and a
duplicate candidate are both properties of the PAIR, invisible in either
half. Every caller passes a `validate_entries(entries) -> [problems]` that
judges a whole list, never a single line.

A source that does not validate stops the machine and escalates to Vincent.
It does not quietly accumulate lines on top of a state nobody can trust: the
only writer of these files is this function, so a file that fails validation
was hand-edited or written by a tool that no longer exists, and the Control
Tower already refuses to render it.
"""
from __future__ import annotations

import json
from pathlib import Path


def append_validated(path, entry: dict, *, load, validate_entries,
                     error) -> dict:
    """Append `entry` iff the resulting whole file validates.

    `load(path) -> [entry]`, `validate_entries([entry]) -> [problem]`, and
    `error` is the exception type the calling module raises. Nothing is
    written on any failure — the caller's tests compare the file's bytes
    before and after to prove it.
    """
    path = Path(path)
    existing = load(path)
    dirty = validate_entries(existing)
    if dirty:
        raise error(
            "SOURCE EXISTANTE INVALIDE — aucun append n'est accepté au-dessus "
            "d'un état auquel personne ne peut se fier ; escalade Vincent : "
            + " ; ".join(dirty))
    after = validate_entries(list(existing) + [entry])
    if after:
        # The RESULTING state is what is refused, which is the only check
        # that catches a problem living in the pair: an illegal transition,
        # or a duplicate that is only a duplicate relative to what is
        # already there.
        raise error("ligne refusée — l'état résultant serait invalide : "
                    + " ; ".join(after))
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")
    return entry
