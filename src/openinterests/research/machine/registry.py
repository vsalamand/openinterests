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

from .. import prereg as _P
from .appendonly import append_validated, parse_iso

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

#: Optional, but ANNOUNCED — so the schema stops calling them typos.
OPTIONAL = ("next_gate", "next_gate_earliest", "owner_action", "note",
            "derived_from", "verdict_kind", "corrects")

#: POURQUOI UN CANDIDAT EST TERMINAL — vocabulaire fermé, et la seule
#: chose dont les compteurs et §S2.10 ont le droit de dépendre.
#:
#: `KILLED` est le seul état terminal que §2 rende atteignable depuis
#: STRESSED, et il porte donc deux faits qui n'ont RIEN en commun :
#:
#:   - `battery_kill` : la batterie a déclenché un kill. C'est un VERDICT.
#:     Il compte dans la santé du pipeline et il déclenche §S2.10 (mort du
#:     programme si le budget de gels est épuisé) ;
#:   - `invalidation` : l'exécution du crash-test était invalide — données
#:     fausses, code non committé, seuils non conformes. La batterie n'a
#:     RIEN tranché. Ça ne compte dans aucun taux de kill et ça ne
#:     déclenche PAS §S2.10, dont la condition porte sur un kill DÉCLARÉ.
#:
#: Confondre les deux ferait tuer un programme par un bug de collecte.
#: La source de vérité ne doit jamais appeler une invalidation un verdict
#: du crash-test (décision Vincent, 2026-09-02).
VERDICT_KINDS = ("battery_kill", "invalidation")

#: §5bis.8's filiation, field for field: "ligne prereg et ligne registre
#: portent le nom et le `sha_bundle` du legacy, le hash de règle commun, et
#: le commit épinglé du code de règle". IMPORTED, never re-declared: the
#: prereg line and the registry line carry the SAME filiation, and two
#: definitions written side by side diverge — a filiation would then pass
#: one auditor and fail the other, which is how a source becomes invalid
#: after it was accepted.
DERIVED_FROM_FIELDS = _P.DERIVED_FROM_FIELDS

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


def filiation_problems(entry: dict) -> list:
    """What is wrong with this line's §5bis filiation (empty = clean or
    absent). Shared by the schema and by the Control Tower's throttle.

    A FILIATION IS A PERMISSION, SO IT IS CHECKED LIKE ONE. It buys two
    things a candidate cannot otherwise have: entry into the registry at
    FROZEN without an S1 of its own, and exemption from the §5 monthly
    freeze throttle. Both are exactly what a new hypothesis would want to
    wear as a costume. So the four fields of §5bis.8 are demanded here,
    once, and every consumer of the permission asks THIS function rather
    than testing `if entry.get("derived_from")` — a truthiness test grants
    the exemption to `{"x": 1}`.
    """
    df = entry.get("derived_from")
    if df is None:
        return []
    return _P.filiation_shape_problems(df, entry.get("candidate"))


def is_migration(entry: dict) -> bool:
    """True iff this line carries a filiation that VALIDATES.

    The distinction the whole clause rests on. `entry.get("derived_from")`
    answers "does it claim an ancestor?"; this answers "has it produced
    one?". Only the second may open a door.
    """
    return (entry.get("derived_from") is not None
            and not filiation_problems(entry))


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
    vk = entry.get("verdict_kind")
    if vk is not None and vk not in VERDICT_KINDS:
        problems.append(
            f"verdict_kind inconnu {vk!r} — les seuls motifs terminaux sont "
            f"{VERDICT_KINDS} ; un motif hors vocabulaire ne pourrait être "
            "lu par aucun compteur")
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
    if ts is not None and parse_iso(ts) is None:
        # The facts source was hardened first and this one was left behind,
        # so a registry line dated `2026-13-45` still passed as "plausible"
        # — and the Tower's clock guard, which can only compare what parses,
        # let that transition through uncompared. Same brake, same
        # direction, second source.
        problems.append(
            f"ts {ts!r} n'est pas un instant ISO analysable — un horodatage "
            "qui ne s'analyse pas échappe à la comparaison avec `as_of`")
    stage, st = entry.get("stage"), entry.get("status")
    if stage and st in STATUSES and stage != "S_" + st:
        # `stage` IS redundant with `status` by design, and checked for it.
        # The §4.1 example writes S_SHADOW alongside SHADOW; a line where
        # the two disagree is a line the Control Tower would render as a
        # stage the candidate is not in.
        problems.append(
            f"stage {stage!r} et status {st!r} divergent — la convention "
            f"§4.1 est `S_<STATUS>`, ici {'S_' + st!r}")
    problems += filiation_problems(entry)
    unknown = [k for k in entry if k not in REQUIRED + OPTIONAL]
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
    last, bundles, filiations = {}, {}, {}
    for i, e in enumerate(entries, 1):
        cand = e.get("candidate")
        st, ev = e.get("status"), e.get("event")
        if st not in STATUSES:
            continue                     # already reported by the schema

        # FILIATION IDENTITY, same protection as `sha_bundle` below. §5bis.8
        # calls the filiation auditable; an ancestry that changes under a
        # constant name is an ancestry rewritten after the fact, and it is
        # what decides both the entry point and the throttle exemption.
        df = e.get("derived_from")
        if df is not None:
            known = filiations.get(cand)
            if known is not None and known != df:
                problems.append(
                    f"ligne {i} ({cand}) : derived_from change "
                    f"({known} -> {df}) — la filiation §5bis fait partie de "
                    "l'identité du migré ; la voir bouger, c'est voir une "
                    "ascendance réécrite après coup")
            filiations.setdefault(cand, df)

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
        if ev != "kill" and st == "KILLED" and last.get(cand) != "KILLED":
            # L'exception est étroite et se lit dans la condition : un
            # `note` qui porte KILLED sur un candidat DÉJÀ tué ne PRONONCE
            # pas un verdict, il en parle. C'est l'erratum, la seule façon
            # honnête de corriger une ligne dans un journal append-only.
            # Sur un candidat encore vivant, la règle tient : un verdict de
            # mort s'écrit `kill`.
            problems.append(
                f"ligne {i} ({cand}) : statut KILLED porté par un event "
                f"{ev!r} sur un candidat qui n'était pas déjà tué — un "
                "verdict de mort s'écrit `kill`")

        prev = last.get(cand)
        if prev is None:
            # ENTRY POINT. Two exceptions, both narrow, never a general
            # derogation:
            #   - GRANDFATHERED, a list of proper names (M1-C1);
            #   - a §5bis legacy re-instantiation, which enters AT ITS
            #     FREEZE and nowhere above it. §5bis.4 declares S1 consumed
            #     by reference to the legacy trial registry and forbids
            #     replaying it, and §5bis.6 makes the freeze commit the new
            #     T0: there is no EXPLORING for it to pass through. One
            #     notch, not two — entering at STRESSED or beyond would
            #     skip the crash-test, which is the only thing that can
            #     still kill this candidate on burnt windows.
            if st == "FROZEN" and is_migration(e):
                pass
            elif st != "EXPLORING" and cand not in GRANDFATHERED:
                problems.append(
                    f"ligne {i} ({cand}) : entre le registre en {st!r} et "
                    "non EXPLORING. Seuls les candidats nommés dans "
                    f"GRANDFATHERED ({', '.join(GRANDFATHERED)}) et les "
                    "ré-instanciations legacy §5bis (en FROZEN, filiation "
                    "complète) le peuvent — un challenger qui apparaît en "
                    "cours de pipeline a sauté les stages censés pouvoir "
                    "le tuer")
            last[cand] = st
            continue
        if prev in TERMINAL:
            # UN ERRATUM EST PERMIS, ET LUI SEUL. Le registre est
            # append-only : quand une ligne déjà écrite dit une chose
            # fausse, la seule façon honnête de la corriger est d'en
            # ajouter une qui le dise — jamais de réécrire la première.
            #
            # Strictement borné : un `note` qui laisse le statut EXACTEMENT
            # où il est. Il ne peut donc pas ressusciter un candidat, ce
            # que §1.1 interdit ; il ne peut que nommer ce qui s'est passé.
            if e.get("event") == "note" and st == prev:
                last[cand] = st
                continue
            problems.append(
                f"ligne {i} ({cand}) : {prev} est TERMINAL — un candidat "
                "rouvert après un verdict est un candidat NEUF, avec son "
                "propre T0 (§1.1), jamais une ligne de plus ici. Seul un "
                "erratum (`note`, statut inchangé) est recevable")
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


def terminal_reason(entries: list, candidate: str) -> "str | None":
    """Pourquoi ce candidat est terminal — DÉCLARÉ, jamais déduit.

    Rend `None` quand le candidat n'est pas terminal, et `"UNDECLARED"`
    quand il l'est sans qu'aucune ligne ne dise pourquoi. Ce dernier cas
    est fail-closed par construction : un motif non déclaré ne compte NI
    comme verdict de la batterie, NI comme invalidation. Il ne peut donc
    pas déclencher §S2.10 par défaut, et il se voit sur la page au lieu de
    se ranger silencieusement du côté qui arrange.
    """
    reason, terminal = None, False
    for e in entries:
        if e.get("candidate") != candidate:
            continue
        if e.get("status") in TERMINAL:
            terminal = True
        if e.get("verdict_kind"):
            reason = e["verdict_kind"]
    if not terminal:
        return None
    return reason or "UNDECLARED"


def validate_entries(entries: list) -> list:
    """Schema + transitions over a WHOLE list, one flat list of problems."""
    problems = []
    for i, e in enumerate(entries, 1):
        problems += [f"ligne {i} ({e.get('candidate')}) : {p}"
                     for p in validate_schema(e)]
    problems += validate_transitions(entries)
    # TOUT CANDIDAT TERMINAL DIT POURQUOI. Vérifié sur le FICHIER, pas sur
    # la ligne : le motif peut arriver par erratum, après coup. Ce qui est
    # interdit est qu'il n'arrive jamais — un terminal muet laisserait
    # chaque lecteur, et chaque compteur, choisir sa propre lecture.
    for cand in sorted({e.get("candidate") for e in entries
                        if e.get("candidate")}):
        if terminal_reason(entries, cand) == "UNDECLARED":
            problems.append(
                f"{cand} est TERMINAL sans `verdict_kind` déclaré — un "
                f"verdict de batterie ({VERDICT_KINDS[0]}) et une exécution "
                f"invalide ({VERDICT_KINDS[1]}) n'ont rien en commun, et "
                "seul le second ne déclenche pas §S2.10")
    return problems


def validate(path=DEFAULT_PATH) -> list:
    return validate_entries(load(path))


def current(entries: list) -> dict:
    """The last line per candidate — the state the Control Tower renders."""
    out = {}
    for e in entries:
        out[e.get("candidate")] = e
    return out


def append(entry: dict, path=DEFAULT_PATH) -> dict:
    """Append ONE transition iff the RESULTING WHOLE validates.

    The guarantee itself lives in `appendonly.append_validated`, shared
    with `facts.append`: an earlier version of each validated the parts
    (the new line alone, the existing file alone) and wrote anyway, which
    can never establish the property — an illegal transition and a
    duplicate candidate are both properties of the PAIR, invisible in
    either half. Re-deriving a safety property per module means getting
    half the derivations wrong, and this one was wrong twice.
    """
    return append_validated(path, entry, load=load,
                            validate_entries=validate_entries,
                            error=RegistryError)
