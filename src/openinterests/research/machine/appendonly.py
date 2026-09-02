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

    With ONE narrow exception, added when it turned out the rule made an
    invalid file unrepairable except by hand — the very editing this module
    exists to prevent. An append onto an invalid file is accepted iff it
    STRICTLY REDUCES the set of problems: an erratum. Never a build on
    rubble; a repair, or a refusal.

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

import datetime
import json
from pathlib import Path


def parse_iso(value):
    """The ONE timestamp parser for EVERY machine source. None if `value`
    is not a real ISO instant.

    It lives here, beside the append guarantee, for the same reason that
    guarantee does: both sources need it, and a property re-derived per
    module gets half its derivations wrong. `facts` had a real parser
    while `registry` still accepted anything starting with "20" — and
    `2026-13-45` starts with 20. Every `ts` here feeds a temporal
    comparison somewhere; a string that merely looks like a date is a
    comparison waiting to be skipped, and skipping is how the §5 brake
    loses a slot without telling anyone.
    """
    if value is None:
        return None
    txt = str(value).strip().replace("Z", "+00:00")
    try:
        d = datetime.datetime.fromisoformat(txt)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)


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
    after = validate_entries(list(existing) + [entry])
    if dirty and set(after) >= set(dirty):
        # L'ERRATUM EST LA SEULE ÉCRITURE PERMISE SUR UN FICHIER INVALIDE,
        # et il doit RÉPARER.
        #
        # Le refus d'écrire au-dessus d'un état auquel personne ne se fie
        # est juste, et il créait pourtant un blocage : quand une ligne
        # déjà écrite dit une chose fausse, le registre est append-only —
        # la seule façon honnête de la corriger est d'en ajouter une, et
        # c'est précisément ce que le garde interdisait. Un fichier
        # invalide devenait irréparable autrement qu'à la main, c'est-à-dire
        # par l'édition que tout ce module existe pour empêcher.
        #
        # La règle est donc étroite : l'append passe seulement si
        # l'ensemble des problèmes DIMINUE STRICTEMENT. On ne construit
        # jamais sur des gravats — on répare, ou on est refusé. Un append
        # qui laisse les mêmes problèmes, ou en ajoute, reste bloqué comme
        # avant.
        raise error(
            "SOURCE EXISTANTE INVALIDE — aucun append n'est accepté au-dessus "
            "d'un état auquel personne ne peut se fier, sauf un ERRATUM qui "
            "réduit strictement les problèmes ; celui-ci ne les réduit pas. "
            "Escalade Vincent : " + " ; ".join(dirty))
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
